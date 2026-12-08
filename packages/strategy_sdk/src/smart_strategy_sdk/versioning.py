"""SemVer parsing, compatibility and publish rules for strategy versions."""

from __future__ import annotations

import re
from dataclasses import dataclass

SEMVER_RE = re.compile(
    r"^(?P<major>0|[1-9]\d*)\.(?P<minor>0|[1-9]\d*)\.(?P<patch>0|[1-9]\d*)"
    r"(?:-(?P<pre>[0-9A-Za-z.-]+))?$"
)
HASH_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


class VersioningError(ValueError):
    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field


@dataclass(frozen=True, slots=True)
class SemVer:
    major: int
    minor: int
    patch: int
    prerelease: str = ""

    def __str__(self) -> str:
        base = f"{self.major}.{self.minor}.{self.patch}"
        return f"{base}-{self.prerelease}" if self.prerelease else base

    def __lt__(self, other: SemVer) -> bool:
        return _compare(self, other) < 0

    def __le__(self, other: SemVer) -> bool:
        return _compare(self, other) <= 0


@dataclass(frozen=True, slots=True)
class VersionCompatibility:
    compatible: bool
    breaking: bool
    reason: str


def _compare(left: SemVer, right: SemVer) -> int:
    core_left = (left.major, left.minor, left.patch)
    core_right = (right.major, right.minor, right.patch)
    if core_left != core_right:
        return -1 if core_left < core_right else 1
    if left.prerelease == right.prerelease:
        return 0
    if not left.prerelease:
        return 1
    if not right.prerelease:
        return -1
    left_parts = left.prerelease.split(".")
    right_parts = right.prerelease.split(".")
    for lpart, rpart in zip(left_parts, right_parts, strict=False):
        if lpart == rpart:
            continue
        if lpart.isdigit() and rpart.isdigit():
            return -1 if int(lpart) < int(rpart) else 1
        if lpart.isdigit() != rpart.isdigit():
            return -1 if lpart.isdigit() else 1
        return -1 if lpart < rpart else 1
    if len(left_parts) == len(right_parts):
        return 0
    return -1 if len(left_parts) < len(right_parts) else 1


def parse_semver(value: str) -> SemVer:
    match = SEMVER_RE.fullmatch(str(value).strip())
    if match is None:
        raise VersioningError("version", "must be a SemVer MAJOR.MINOR.PATCH value")
    return SemVer(
        int(match.group("major")),
        int(match.group("minor")),
        int(match.group("patch")),
        match.group("pre") or "",
    )


def check_publish(
    *,
    version: str,
    content_hash: str,
    min_engine_version: str,
    engine_version: str,
    previous: str | None = None,
) -> VersionCompatibility:
    candidate = parse_semver(version)
    parse_semver(min_engine_version)
    parse_semver(engine_version)
    if not HASH_RE.fullmatch(content_hash):
        raise VersioningError("content_hash", "must be a sha256:<64 hex> digest")
    if parse_semver(engine_version) < parse_semver(min_engine_version):
        raise VersioningError("min_engine_version", "engine is older than the required version")
    if previous is None:
        return VersionCompatibility(True, candidate.major != 1, "initial version")
    current = parse_semver(previous)
    if candidate <= current:
        raise VersioningError("version", "must be greater than the previous version")
    breaking = candidate.major != current.major
    return VersionCompatibility(
        True,
        breaking,
        "major version change" if breaking else "backward-compatible version",
    )


def is_compatible_update(
    current: str,
    candidate: str,
    *,
    engine_version: str,
    min_engine_version: str,
) -> VersionCompatibility:
    old = parse_semver(current)
    new = parse_semver(candidate)
    parse_semver(engine_version)
    parse_semver(min_engine_version)
    if new <= old:
        return VersionCompatibility(False, False, "candidate is not newer")
    if new.major != old.major:
        return VersionCompatibility(False, True, "major version change requires explicit upgrade")
    if parse_semver(engine_version) < parse_semver(min_engine_version):
        return VersionCompatibility(False, False, "engine is too old")
    return VersionCompatibility(True, False, "backward-compatible update")
