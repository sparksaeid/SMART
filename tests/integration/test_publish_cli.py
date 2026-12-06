"""Publish CLI: verified rows, idempotency, mismatch and dirty-tree guards."""

# ruff: noqa: RUF001 - Persian fixture text is intentional.

from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from smart_api.cli.strategy import PublishError, _run_checks, publish_strategy
from smart_api.models.audit import AuditLog
from smart_api.models.strategy import Strategy, StrategyVersion
from smart_strategy_sdk import compute_content_hash
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

PARAMS = """from pydantic import Field
from smart_strategy_sdk import StrategyParams


class Params(StrategyParams):
    lookback: int = Field(
        default={default},
        ge=1,
        le=100,
        json_schema_extra={{
            "ui": "number",
            "i18n": {{
                "en": {{"title": "Lookback", "description": "Bars."}},
                "fa": {{"title": "بازه", "description": "کندل‌ها."}},
            }},
        }},
    )
"""

STRATEGY = """from params import Params
from smart_strategy_sdk import Context, Intent, Nothing, Strategy


class Stub(Strategy):
    key = {key!r}
    version = "1.0.0"
    Params = Params
    timeframes = ["M15"]
    warmup_bars = 1

    def on_bar(self, ctx: Context) -> list[Intent]:
        return [Nothing()]
"""


def database_url() -> str:
    url = os.environ.get("SMART_DATABASE_URL")
    if not url:
        pytest.skip("SMART_DATABASE_URL is not set; start compose Postgres and export it")
    return url


def upgrade(url: str) -> None:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


def git(*args: str, cwd: Path) -> None:
    executable = shutil.which("git")
    if executable is None:
        pytest.skip("git is not installed")
    subprocess.run([executable, *args], cwd=cwd, check=True)  # noqa: S603


def write_stub(base: Path, key: str, *, default: int = 20) -> Path:
    root = base / key
    root.mkdir(parents=True)
    (root / "params.py").write_text(PARAMS.format(default=default), encoding="utf-8", newline="\n")
    (root / "strategy.py").write_text(STRATEGY.format(key=key), encoding="utf-8", newline="\n")
    (root / "CHANGELOG.md").write_text(
        "# Stub\n\n## 1.0.0\n\n- Initial.\n", encoding="utf-8", newline="\n"
    )
    (root / "CHANGELOG.fa.md").write_text(
        "# تغییرات\n\n## 1.0.0\n\n- انتشار آزمایشی.\n", encoding="utf-8", newline="\n"
    )
    manifest = {
        "key": key,
        "name": "Stub",
        "version": "1.0.0",
        "engine": ">=1.0.0,<2.0.0",
        "entrypoint": "strategy:Stub",
        "content_hash": compute_content_hash(root),
        "created_at": "2026-12-06T00:00:00Z",
        "changelog": "CHANGELOG.md",
        "changelog_fa": "CHANGELOG.fa.md",
    }
    (root / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return root


async def fetch(url: str, key: str) -> tuple[StrategyVersion, AuditLog | None]:
    engine = create_async_engine(url, poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with session_factory() as session:
            version = await session.scalar(
                select(StrategyVersion).join(Strategy).where(Strategy.key == key)
            )
            assert version is not None
            audit = await session.scalar(
                select(AuditLog).where(
                    AuditLog.action == "strategy.publish",
                    AuditLog.entity_id == str(version.id),
                )
            )
            return version, audit
    finally:
        await engine.dispose()


def test_publish_creates_published_version_and_audit(tmp_path: Path) -> None:
    url = database_url()
    upgrade(url)
    key = f"test_{uuid4().hex[:8]}"
    root = write_stub(tmp_path, key)

    result = publish_strategy(
        key,
        "1.0.0",
        directory=root,
        database_url=url,
        check_dirty=False,
        run_checks=False,
    )
    version, audit = asyncio.run(fetch(url, key))

    assert result.created is True
    assert version.status == "published"
    assert version.published_at is not None
    assert version.changelog_fa.startswith("# تغییرات")
    assert version.params_schema["properties"]["lookback"]["x-ui"] == "number"
    assert version.defaults["lookback"] == 20
    assert version.min_engine_version == "1.0.0"
    assert audit is not None
    assert audit.diff["version"] == "1.0.0"


def test_publish_is_idempotent_for_the_same_hash(tmp_path: Path) -> None:
    url = database_url()
    upgrade(url)
    key = f"test_{uuid4().hex[:8]}"
    root = write_stub(tmp_path, key)

    first = publish_strategy(
        key,
        "1.0.0",
        directory=root,
        database_url=url,
        check_dirty=False,
        run_checks=False,
    )
    second = publish_strategy(
        key,
        "1.0.0",
        directory=root,
        database_url=url,
        check_dirty=False,
        run_checks=False,
    )

    assert first.created is True
    assert second.created is False
    assert second.version_id == first.version_id


def test_same_version_with_a_different_hash_is_rejected(tmp_path: Path) -> None:
    url = database_url()
    upgrade(url)
    key = f"test_{uuid4().hex[:8]}"
    publish_strategy(
        key,
        "1.0.0",
        directory=write_stub(tmp_path / "first", key),
        database_url=url,
        check_dirty=False,
        run_checks=False,
    )

    with pytest.raises(PublishError, match="different content hash"):
        publish_strategy(
            key,
            "1.0.0",
            directory=write_stub(tmp_path / "second", key, default=21),
            database_url=url,
            check_dirty=False,
            run_checks=False,
        )


def test_dirty_strategy_directory_is_rejected(tmp_path: Path) -> None:
    key = f"test_{uuid4().hex[:8]}"
    root = write_stub(tmp_path, key)
    git("init", "-q", cwd=root)
    git("add", ".", cwd=root)
    git(
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.com",
        "commit",
        "-qm",
        "init",
        cwd=root,
    )
    strategy = root / "strategy.py"
    strategy.write_text(strategy.read_text(encoding="utf-8") + "\n# dirty\n", encoding="utf-8")

    with pytest.raises(PublishError, match="uncommitted changes"):
        publish_strategy(key, "1.0.0", directory=root, check_dirty=True, run_checks=False)


def test_failed_checks_block_publish() -> None:
    failed = subprocess.CompletedProcess(args=[], returncode=1, stdout="boom", stderr="")

    with pytest.raises(PublishError, match="strategy checks failed"):
        _run_checks(lambda *args, **kwargs: failed)
