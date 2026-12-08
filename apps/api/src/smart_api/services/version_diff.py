"""Latest-compatible update discovery and parameter diffs."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal
from uuid import UUID

from smart_strategy_sdk.versioning import parse_semver

from smart_api.models.strategy import StrategyVersion

ChangeKind = Literal["added", "removed", "changed"]


@dataclass(frozen=True, slots=True)
class ParamChange:
    key: str
    kind: ChangeKind
    old_key: str | None
    old: Any = None
    new: Any = None


@dataclass(frozen=True, slots=True)
class UpdateCard:
    available: bool
    breaking: bool
    current_version: str
    latest_version: str | None
    changelog_en: str
    changelog_fa: str
    changes: tuple[ParamChange, ...]
    reason: str
    latest_version_id: UUID | None = None


def diff_params(
    old_schema: Mapping[str, Any],
    old_defaults: Mapping[str, Any],
    new_schema: Mapping[str, Any],
    new_defaults: Mapping[str, Any],
) -> tuple[ParamChange, ...]:
    old_props = old_schema.get("properties") or {}
    new_props = new_schema.get("properties") or {}
    changes: list[ParamChange] = []
    used_old: set[str] = set()
    for key in sorted(new_props):
        prop = new_props[key] or {}
        old_key = prop.get("x-renamed-from") if isinstance(prop, Mapping) else None
        if old_key and old_key in old_props:
            used_old.add(str(old_key))
            if old_defaults.get(old_key) != new_defaults.get(key):
                changes.append(
                    ParamChange(
                        key=key,
                        kind="changed",
                        old_key=str(old_key),
                        old=old_defaults.get(old_key),
                        new=new_defaults.get(key),
                    )
                )
            continue
        if key not in old_props:
            changes.append(
                ParamChange(key=key, kind="added", old_key=None, new=new_defaults.get(key))
            )
            continue
        used_old.add(key)
        if old_defaults.get(key) != new_defaults.get(key):
            changes.append(
                ParamChange(
                    key=key,
                    kind="changed",
                    old_key=key,
                    old=old_defaults.get(key),
                    new=new_defaults.get(key),
                )
            )
    for key in sorted(set(old_props) - used_old):
        changes.append(ParamChange(key=key, kind="removed", old_key=key, old=old_defaults.get(key)))
    return tuple(changes)


def latest_compatible(
    versions: Sequence[StrategyVersion],
    *,
    current: str,
    engine_version: str,
) -> StrategyVersion | None:
    current_semver = parse_semver(current)
    candidates = [
        version
        for version in versions
        if version.status == "published"
        and version.version != current
        and parse_semver(version.version) > current_semver
        and parse_semver(version.version).major == current_semver.major
        and parse_semver(version.min_engine_version) <= parse_semver(engine_version)
    ]
    return max(candidates, key=lambda version: parse_semver(version.version), default=None)


def build_update(
    current: StrategyVersion,
    candidate: StrategyVersion,
    *,
    engine_version: str,
) -> UpdateCard:
    current_semver = parse_semver(current.version)
    candidate_semver = parse_semver(candidate.version)
    compatible = (
        candidate.status == "published"
        and candidate_semver > current_semver
        and candidate_semver.major == current_semver.major
        and parse_semver(candidate.min_engine_version) <= parse_semver(engine_version)
    )
    breaking = candidate_semver.major != current_semver.major
    return UpdateCard(
        available=compatible,
        breaking=breaking,
        current_version=current.version,
        latest_version=candidate.version,
        changelog_en=candidate.changelog_en,
        changelog_fa=candidate.changelog_fa,
        changes=diff_params(
            current.params_schema,
            current.defaults,
            candidate.params_schema,
            candidate.defaults,
        ),
        reason=(
            "compatible"
            if compatible
            else "breaking version"
            if breaking
            else "incompatible or older"
        ),
        latest_version_id=candidate.id,
    )
