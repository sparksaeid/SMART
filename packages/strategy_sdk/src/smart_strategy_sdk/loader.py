"""Load a versioned strategy directory after verifying its content hash."""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import sys
import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import ModuleType
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from smart_strategy_sdk.strategy import Strategy

_MANIFEST = "manifest.json"
_EXCLUDED_DIRS = frozenset({"__pycache__", ".pytest_cache", ".mypy_cache"})
_EXCLUDED_FILES = frozenset({".DS_Store", "Thumbs.db"})
_IMPORT_LOCK = threading.Lock()


class StrategyLoadError(RuntimeError):
    """Base error for a strategy that cannot be loaded."""


class StrategyManifestError(StrategyLoadError):
    """The manifest is missing or invalid."""


class StrategyHashError(StrategyLoadError):
    """The directory content does not match the manifest hash."""


class StrategyManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    name: str = Field(min_length=1)
    version: str = Field(pattern=r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
    engine: str = Field(min_length=1)
    entrypoint: str = Field(pattern=r"^[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*:[A-Za-z_]\w*$")
    content_hash: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    created_at: datetime
    changelog: str = Field(min_length=1)
    changelog_fa: str | None = None


@dataclass(frozen=True, slots=True)
class LoadedStrategy:
    manifest: StrategyManifest
    strategy: type[Strategy]
    directory: Path


def compute_content_hash(directory: str | Path) -> str:
    """Hash sorted relative paths and bytes, excluding the manifest and caches."""
    root = Path(directory)
    if not root.is_dir():
        raise StrategyLoadError(f"strategy directory not found: {root}")
    digest = hashlib.sha256()
    for path in _content_files(root):
        relative = path.relative_to(root).as_posix().encode("utf-8")
        digest.update(relative)
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return f"sha256:{digest.hexdigest()}"


def load_strategy(directory: str | Path) -> LoadedStrategy:
    """Verify the manifest hash, import the entrypoint and check its identity."""
    root = Path(directory).resolve()
    manifest = _read_manifest(root)
    # shortcut: engine range is published metadata; runner checks arrive in P5/P9.
    actual = compute_content_hash(root)
    if actual != manifest.content_hash:
        raise StrategyHashError(
            f"content hash mismatch for {manifest.key} {manifest.version}: "
            f"manifest {manifest.content_hash}, actual {actual}"
        )
    strategy = _import_entrypoint(root, manifest)
    if not issubclass(strategy, Strategy):
        raise StrategyLoadError(f"{manifest.entrypoint} is not a Strategy")
    if strategy.key != manifest.key or strategy.version != manifest.version:
        raise StrategyLoadError(
            f"entrypoint identity {strategy.key} {strategy.version} does not match "
            f"{manifest.key} {manifest.version}"
        )
    return LoadedStrategy(manifest=manifest, strategy=strategy, directory=root)


def _content_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if _EXCLUDED_DIRS.intersection(relative.parts):
            continue
        if path.name in _EXCLUDED_FILES or path.suffix in {".pyc", ".pyo"}:
            continue
        if relative.as_posix() == _MANIFEST:
            continue
        files.append(path)
    return sorted(files, key=lambda item: item.relative_to(root).as_posix())


def _read_manifest(root: Path) -> StrategyManifest:
    path = root / _MANIFEST
    if not path.is_file():
        raise StrategyManifestError(f"missing manifest: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StrategyManifestError(f"invalid manifest JSON: {exc}") from exc
    try:
        manifest = StrategyManifest.model_validate(payload)
    except ValidationError as exc:
        raise StrategyManifestError(f"invalid manifest fields: {exc}") from exc
    for name in filter(None, (manifest.changelog, manifest.changelog_fa)):
        candidate = (root / name).resolve()
        if not candidate.is_relative_to(root) or not candidate.is_file():
            raise StrategyManifestError(f"changelog not found: {name}")
    return manifest


def _import_entrypoint(root: Path, manifest: StrategyManifest) -> type[Strategy]:
    module_name, class_name = manifest.entrypoint.split(":")
    source = root / f"{module_name.replace('.', '/')}.py"
    if not source.is_file():
        raise StrategyLoadError(f"entrypoint module not found: {source}")
    unique = f"_smart_{manifest.key}_{manifest.version}_{uuid4().hex}"
    sibling_names = {path.stem for path in root.glob("*.py")}
    saved: dict[str, ModuleType] = {}
    # shortcut: flat sibling modules share bare names; isolate them per load and revisit in P9.
    with _IMPORT_LOCK:
        for name in sibling_names:
            existing = sys.modules.pop(name, None)
            if existing is not None:
                saved[name] = existing
        sys.path.insert(0, str(root))
        importlib.invalidate_caches()
        try:
            module = _execute_module(unique, source)
        finally:
            sys.path.remove(str(root))
            for name in sibling_names:
                sys.modules.pop(name, None)
            sys.modules.update(saved)
    value = getattr(module, class_name, None)
    if not isinstance(value, type):
        raise StrategyLoadError(f"{manifest.entrypoint} does not name a class")
    return value


def _execute_module(unique: str, source: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(unique, source)
    if spec is None or spec.loader is None:
        raise StrategyLoadError(f"cannot import strategy module: {source}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[unique] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(unique, None)
        raise
    return module
