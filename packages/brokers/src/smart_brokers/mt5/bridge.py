"""JSON-lines bridge server; runs in the Wine Python next to the MT5 terminal."""

from __future__ import annotations

import faulthandler
import importlib
import json
import logging
import os
import socket
import sys
import threading
from collections.abc import Callable
from datetime import datetime
from typing import Any, TextIO

PROTOCOL_VERSION = 1
LOGGER = logging.getLogger("smart.mt5.bridge")


class BridgeProtocolError(ValueError):
    """The request does not match the bridge protocol."""


def jsonable(value: Any) -> Any:
    """Convert vendor namedtuples/containers into JSON-safe primitives."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    as_dict = getattr(value, "_asdict", None)
    if callable(as_dict):
        return {key: jsonable(item) for key, item in as_dict().items()}
    names = getattr(getattr(value, "dtype", None), "names", None)
    if names:
        if getattr(value, "shape", None) == ():
            return {name: jsonable(value[name]) for name in names}
        return [{name: jsonable(row[name]) for name in names} for row in value]
    as_list = getattr(value, "tolist", None)
    if callable(as_list):
        return jsonable(as_list())
    if isinstance(value, (list, tuple)):
        return [jsonable(item) for item in value]
    if hasattr(value, "__dict__"):
        return {key: jsonable(item) for key, item in vars(value).items()}
    return str(value)


def _scrub(message: str, secret: str) -> str:
    return message.replace(secret, "***") if secret else message


def error_payload(exc: Exception, *, secret: str = "") -> dict[str, Any]:
    payload: dict[str, Any] = {
        "type": type(exc).__name__,
        "message": _scrub(str(exc), secret),
    }
    for name in ("symbol", "position_id"):
        value = getattr(exc, name, None)
        if value is not None:
            payload[name] = value
    return payload


class BridgeServer:
    def __init__(self, mt5: Any, *, shared: bool = False) -> None:
        self._mt5 = mt5
        self._shared = shared
        self._stopped = False
        self._password = ""
        self._initialized = False
        self._lock = threading.Lock()

    @property
    def stopped(self) -> bool:
        return self._stopped

    def handle(self, request: Any) -> dict[str, Any]:
        if not isinstance(request, dict):
            return self._failure(None, BridgeProtocolError("request must be an object"))
        request_id = request.get("id")
        method = request.get("method")
        params = request.get("params", {})
        if not isinstance(method, str) or not isinstance(params, dict):
            return self._failure(
                request_id,
                BridgeProtocolError("method and params are required"),
            )
        try:
            with self._lock:
                result = self._dispatch(method, params)
        except Exception as exc:
            return self._failure(request_id, exc)
        return {"id": request_id, "ok": True, "result": jsonable(result)}

    def _failure(self, request_id: Any, exc: Exception) -> dict[str, Any]:
        return {
            "id": request_id,
            "ok": False,
            "error": error_payload(exc, secret=self._password),
        }

    def _dispatch(self, method: str, params: dict[str, Any]) -> Any:
        handlers: dict[str, Callable[[dict[str, Any]], Any]] = {
            "initialize": self._initialize,
            "last_error": self._last_error,
            "account_info": self._account_info,
            "positions_get": self._positions_get,
            "history_deals_get": self._history_deals_get,
            "copy_rates_range": self._copy_rates_range,
            "symbol_info": self._symbol_info,
            "symbol_info_tick": self._symbol_info_tick,
            "symbol_select": self._symbol_select,
            "shutdown": self._shutdown,
        }
        handler = handlers.get(method)
        if handler is None:
            raise BridgeProtocolError(f"unknown bridge method: {method}")
        return handler(params)

    def _initialize(self, params: dict[str, Any]) -> bool:
        if self._initialized:
            try:
                if self._mt5.account_info() is not None:
                    return True
            except Exception:
                LOGGER.exception("terminal health check failed")
            self._initialized = False
        self._password = str(params.get("password", ""))
        result = bool(
            self._mt5.initialize(
                path=params.get("path") or None,
                login=int(params["login"]),
                password=self._password,
                server=str(params["server"]),
                timeout=int(params.get("timeout", 30_000)),
                portable=bool(params.get("portable", True)),
            )
        )
        self._initialized = result
        return result

    def _last_error(self, _params: dict[str, Any]) -> tuple[int, str]:
        code, message = self._mt5.last_error()
        return int(code), str(message)

    def _account_info(self, _params: dict[str, Any]) -> Any:
        return self._mt5.account_info()

    def _positions_get(self, _params: dict[str, Any]) -> Any:
        return self._mt5.positions_get()

    def _history_deals_get(self, params: dict[str, Any]) -> Any:
        start = datetime.fromisoformat(str(params["start"]))
        end = datetime.fromisoformat(str(params["end"]))
        return self._mt5.history_deals_get(start, end)

    def _copy_rates_range(self, params: dict[str, Any]) -> Any:
        start = datetime.fromisoformat(str(params["start"]))
        end = datetime.fromisoformat(str(params["end"]))
        return self._mt5.copy_rates_range(
            str(params["symbol"]),
            int(params["timeframe"]),
            start,
            end,
        )

    def _symbol_info(self, params: dict[str, Any]) -> Any:
        return self._mt5.symbol_info(str(params["symbol"]))

    def _symbol_info_tick(self, params: dict[str, Any]) -> Any:
        return self._mt5.symbol_info_tick(str(params["symbol"]))

    def _symbol_select(self, params: dict[str, Any]) -> bool:
        return bool(self._mt5.symbol_select(str(params["symbol"]), bool(params["enable"])))

    def _shutdown(self, _params: dict[str, Any]) -> None:
        if self._shared:
            # A client disconnect must not log out the shared terminal.
            return None
        self._mt5.shutdown()
        self._initialized = False
        self._stopped = True
        return None


def serve(reader: TextIO, writer: TextIO, server: BridgeServer) -> None:
    for line in reader:
        if not line.strip():
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            response = server.handle(None)
        else:
            response = server.handle(request)
        writer.write(json.dumps(response, separators=(",", ":")) + "\n")
        writer.flush()
        if server.stopped:
            break


def serve_socket(host: str, port: int, mt5: Any) -> None:
    server = BridgeServer(mt5, shared=True)
    with socket.create_server((host, port)) as listener:
        LOGGER.info("bridge listening on %s:%s", host, port)
        while not server.stopped:
            connection, address = listener.accept()
            LOGGER.info("bridge client connected from %s", address)
            thread = threading.Thread(
                target=_serve_client,
                args=(connection, server),
                name=f"bridge-{address[0]}:{address[1]}",
                daemon=True,
            )
            thread.start()


def _serve_client(connection: socket.socket, server: BridgeServer) -> None:
    with connection:
        reader = connection.makefile("r", encoding="utf-8", newline="\n")
        writer = connection.makefile("w", encoding="utf-8", newline="\n")
        try:
            serve(reader, writer, server)
        except (ConnectionError, OSError):
            pass
        except Exception:
            LOGGER.exception("bridge client failed")
        finally:
            reader.close()
            writer.close()
            LOGGER.info("bridge client disconnected")


def main() -> int:
    faulthandler.enable()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        stream=sys.stderr,
    )
    port = os.environ.get("SMART_BRIDGE_PORT")
    if not port:
        print("SMART_BRIDGE_PORT is required", file=sys.stderr)
        return 2
    patch: Any = None
    try:
        from smart_brokers.mt5.wine_patch import apply_ipc_patch
    except ImportError:
        try:
            patch = importlib.import_module("wine_patch").apply_ipc_patch
        except (ImportError, AttributeError):
            patch = None
    else:
        patch = apply_ipc_patch
    if patch is not None:
        patch()
    try:
        mt5 = importlib.import_module("MetaTrader5")
    except ModuleNotFoundError:
        print("MetaTrader5 is not available in this interpreter", file=sys.stderr)
        return 2
    serve_socket(os.environ.get("SMART_BRIDGE_HOST", "127.0.0.1"), int(port), mt5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
