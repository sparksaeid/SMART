"""Runtime patch for MetaTrader5's IPC handshake under Wine.

Vendored from https://github.com/blueTheEnigma/wine-mt5-ipc-patch (MIT).
Import this **before** MetaTrader5's ``initialize``; it hooks ``ReadFile`` in the
extension's IAT and rewrites the 12-byte opcode 0x6D status reply from
"initializing" (1) to "ready" (2), which is the Wine IPC deadlock described in
that project's README.

The IAT RVAs below are for ``_core.cp311-win_amd64.pyd`` from terminal build
6230/6231. A future MetaTrader5 package that moves them must re-derive them;
the patch fails softly (returns False) and the bridge behaves as before.
"""

from __future__ import annotations

import ctypes
import importlib
import sys
from ctypes import wintypes
from typing import Any

_CALLBACKS: list[Any] = []


def apply_ipc_patch() -> bool:
    if getattr(ctypes, "WinDLL", None) is None:
        return False
    try:
        WinDLL = getattr(ctypes, "WinDLL")
        winfunctype = getattr(ctypes, "WINFUNCTYPE")
        kernel32 = WinDLL("kernel32", use_last_error=True)
        get_module_handle = kernel32.GetModuleHandleW
        get_module_handle.argtypes = [wintypes.LPCWSTR]
        get_module_handle.restype = wintypes.HMODULE

        importlib.import_module("MetaTrader5")

        module = get_module_handle("_core.cp311-win_amd64.pyd")
        if not module:
            module = get_module_handle("_core")
        if not module:
            return False

        write_iat_rva = 0x140F0
        read_iat_rva = 0x140F8
        create_iat_rva = 0x140B8

        virtual_protect = kernel32.VirtualProtect
        virtual_protect.argtypes = [
            ctypes.c_void_p,
            ctypes.c_size_t,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
        ]
        virtual_protect.restype = wintypes.BOOL

        page_execute_readwrite = 0x40

        write_file_proto = winfunctype(
            wintypes.BOOL,
            wintypes.HANDLE,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
            ctypes.c_void_p,
        )
        read_file_proto = winfunctype(
            wintypes.BOOL,
            wintypes.HANDLE,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
            ctypes.c_void_p,
        )
        create_file_proto = winfunctype(
            wintypes.HANDLE,
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        )

        original_write = ctypes.c_uint64.from_address(module + write_iat_rva).value
        original_read = ctypes.c_uint64.from_address(module + read_iat_rva).value
        original_create = ctypes.c_uint64.from_address(module + create_iat_rva).value

        real_write_file = write_file_proto(original_write)
        real_read_file = read_file_proto(original_read)
        real_create_file = create_file_proto(original_create)

        pipe_handles: set[int] = set()

        def patched_create_file(
            name: Any,
            access: Any,
            share: Any,
            security: Any,
            disposition: Any,
            flags: Any,
            template: Any,
        ) -> Any:
            handle = real_create_file(name, access, share, security, disposition, flags, template)
            if name and "pipe" in str(name).lower() and handle and handle != -1:
                pipe_handles.add(handle)
            return handle

        def patched_write_file(
            handle: Any,
            buffer: Any,
            count: Any,
            written: Any,
            overlapped: Any,
        ) -> Any:
            return real_write_file(handle, buffer, count, written, overlapped)

        def patched_read_file(
            handle: Any,
            buffer: Any,
            count: Any,
            read: Any,
            overlapped: Any,
        ) -> Any:
            result = real_read_file(handle, buffer, count, read, overlapped)
            if handle in pipe_handles and result:
                read_value = read.contents.value if read else 0
                if read_value == 12:
                    data = (ctypes.c_uint8 * 12).from_address(buffer)
                    if data[0] == 0x6D:
                        data[8] = 0x02
            return result

        callbacks = [
            create_file_proto(patched_create_file),
            write_file_proto(patched_write_file),
            read_file_proto(patched_read_file),
        ]
        _CALLBACKS[:] = callbacks

        old_protection = wintypes.DWORD()
        for rva, callback in zip(
            (create_iat_rva, write_iat_rva, read_iat_rva),
            callbacks,
            strict=True,
        ):
            pointer = module + rva
            virtual_protect(
                pointer,
                8,
                page_execute_readwrite,
                ctypes.byref(old_protection),
            )
            ctypes.c_uint64.from_address(pointer).value = (
                ctypes.cast(callback, ctypes.c_void_p).value or 0
            )
            virtual_protect(pointer, 8, old_protection.value, ctypes.byref(old_protection))
        return True
    except Exception as exc:  # pragma: no cover - only on a misconfigured prefix
        sys.stderr.write(f"Failed to apply Wine IPC patch: {exc}\n")
        return False
