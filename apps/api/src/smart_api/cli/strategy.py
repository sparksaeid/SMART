"""Publish a verified strategy version into the catalog."""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from smart_strategy_sdk import LoadedStrategy, export_params_schema, load_strategy
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from smart_api.models.strategy import Strategy, StrategyVersion
from smart_api.repositories.strategies import StrategyVersionRepository

KEY_RE = re.compile(r"^[a-z][a-z0-9_]*$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
ENGINE_RE = re.compile(r">=\s*(\d+\.\d+\.\d+)")
CHECK_COMMAND = (
    sys.executable,
    "-m",
    "pytest",
    "tests/unit/strategies",
    "tests/golden",
    "-q",
)


class PublishError(RuntimeError):
    """The version cannot be published safely."""


@dataclass(frozen=True, slots=True)
class PublishResult:
    key: str
    version: str
    content_hash: str
    version_id: UUID
    created: bool


def publish_strategy(
    key: str,
    version: str,
    *,
    directory: Path | None = None,
    database_url: str | None = None,
    check_dirty: bool = True,
    run_checks: bool = True,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> PublishResult:
    if not KEY_RE.fullmatch(key):
        raise PublishError(f"invalid strategy key: {key}")
    if not VERSION_RE.fullmatch(version):
        raise PublishError(f"invalid strategy version: {version}")
    root = directory or Path("packages/strategies") / key / f"v{version.replace('.', '_')}"
    if check_dirty:
        _ensure_clean(root)
    if run_checks:
        _run_checks(runner)
    loaded = _load(root, key, version)
    url = database_url or os.environ.get("SMART_DATABASE_URL")
    if not url:
        raise PublishError("SMART_DATABASE_URL is not set")
    return asyncio.run(_publish(loaded, root, url))


def _ensure_clean(root: Path) -> None:
    git = shutil.which("git")
    if git is None:
        raise PublishError("git is not installed")
    completed = subprocess.run(  # noqa: S603 - fixed arguments and validated path
        [git, "-C", str(root), "status", "--porcelain", "--untracked-files=all", "--", "."],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise PublishError(f"{root} is not inside a git repository")
    if completed.stdout.strip():
        raise PublishError(f"uncommitted changes under {root}:\n{completed.stdout.strip()}")


def _run_checks(runner: Callable[..., subprocess.CompletedProcess[str]]) -> None:
    completed = runner(list(CHECK_COMMAND), capture_output=True, text=True)
    if completed.returncode != 0:
        output = f"{completed.stdout}\n{completed.stderr}"[-2000:]
        raise PublishError(f"strategy checks failed:\n{output}")


def _load(root: Path, key: str, version: str) -> LoadedStrategy:
    try:
        loaded = load_strategy(root)
    except Exception as exc:
        raise PublishError(str(exc)) from exc
    if loaded.manifest.key != key or loaded.manifest.version != version:
        raise PublishError(
            f"manifest identity {loaded.manifest.key} {loaded.manifest.version} "
            f"does not match {key} {version}"
        )
    return loaded


async def _publish(loaded: LoadedStrategy, root: Path, url: str) -> PublishResult:
    manifest = loaded.manifest
    engine = create_async_engine(url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            strategy = await session.scalar(select(Strategy).where(Strategy.key == manifest.key))
            if strategy is None:
                strategy = Strategy(key=manifest.key, name=manifest.name)
                session.add(strategy)
                await session.flush()
            existing = await session.scalar(
                select(StrategyVersion).where(
                    StrategyVersion.strategy_id == strategy.id,
                    StrategyVersion.version == manifest.version,
                )
            )
            if existing is not None and existing.content_hash != manifest.content_hash:
                raise PublishError(
                    f"{manifest.key} {manifest.version} is stored with a different content hash"
                )
            created = existing is None
            if existing is None:
                existing = StrategyVersion(
                    strategy_id=strategy.id,
                    version=manifest.version,
                    changelog_en=_changelog(root, manifest.changelog),
                    changelog_fa=_changelog(root, manifest.changelog_fa or manifest.changelog),
                    params_schema=export_params_schema(loaded.strategy.Params),
                    defaults=loaded.strategy.Params().model_dump(),
                    min_engine_version=_min_engine(manifest.engine),
                    content_hash=manifest.content_hash,
                )
                session.add(existing)
                await session.flush()
            if existing.status != "published":
                await StrategyVersionRepository(session).publish(existing.id)
            return PublishResult(
                key=manifest.key,
                version=manifest.version,
                content_hash=manifest.content_hash,
                version_id=existing.id,
                created=created,
            )
    finally:
        await engine.dispose()


def _changelog(root: Path, name: str) -> str:
    return (root / name).read_text(encoding="utf-8").strip()


def _min_engine(engine: str) -> str:
    match = ENGINE_RE.search(engine)
    if match is None:
        raise PublishError(f"engine range has no minimum version: {engine}")
    return match.group(1)
