"""Bump the product version across pyprojects, the web package and __version__ files."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
PYPROJECT_RE = re.compile(r'^version = "[^"]+"', re.MULTILINE)
PACKAGE_RE = re.compile(r'("version": ")[^"]+(")', re.MULTILINE)
INIT_RE = re.compile(r'^__version__ = "[^"]+"', re.MULTILINE)


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not VERSION_RE.fullmatch(argv[1]):
        print("usage: python scripts/bump_version.py X.Y.Z", file=sys.stderr)
        return 2
    version = argv[1]
    changed: list[str] = []

    pyprojects = [ROOT / "pyproject.toml"]
    pyprojects += sorted((ROOT / "apps").glob("*/pyproject.toml"))
    pyprojects += sorted((ROOT / "packages").glob("*/pyproject.toml"))
    for path in pyprojects:
        text = path.read_text(encoding="utf-8")
        updated = PYPROJECT_RE.sub(f'version = "{version}"', text, count=1)
        if updated != text:
            path.write_text(updated, encoding="utf-8")
            changed.append(str(path.relative_to(ROOT)))

    package = ROOT / "apps/web/package.json"
    text = package.read_text(encoding="utf-8")
    updated = PACKAGE_RE.sub(rf"\g<1>{version}\g<2>", text, count=1)
    if updated != text:
        package.write_text(updated, encoding="utf-8")
        changed.append(str(package.relative_to(ROOT)))

    initials = sorted((ROOT / "apps").glob("*/src/*/__init__.py"))
    initials += sorted((ROOT / "packages").glob("*/src/*/__init__.py"))
    for path in initials:
        text = path.read_text(encoding="utf-8")
        updated = INIT_RE.sub(f'__version__ = "{version}"', text, count=1)
        if updated != text:
            path.write_text(updated, encoding="utf-8")
            changed.append(str(path.relative_to(ROOT)))

    print(f"bumped {len(changed)} files to {version}")
    for changed_path in changed:
        print(f"  {changed_path}")
    print(
        "next: uv lock; npm --prefix apps/web install --package-lock-only; "
        "update CHANGELOG.md and docs/releases/X.Y.Z.md; run CI; tag vX.Y.Z"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
