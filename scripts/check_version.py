"""Check that every workspace package and app reports the same product version."""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION_RE = re.compile(r'^__version__ = "([^"]+)"', re.MULTILINE)


def main() -> int:
    versions: dict[str, str] = {}
    pyprojects = [ROOT / "pyproject.toml"]
    pyprojects += sorted((ROOT / "apps").glob("*/pyproject.toml"))
    pyprojects += sorted((ROOT / "packages").glob("*/pyproject.toml"))
    for path in pyprojects:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        versions[str(path.relative_to(ROOT))] = data["project"]["version"]

    web = json.loads((ROOT / "apps/web/package.json").read_text(encoding="utf-8"))
    versions["apps/web/package.json"] = web["version"]

    initials = sorted((ROOT / "apps").glob("*/src/*/__init__.py"))
    initials += sorted((ROOT / "packages").glob("*/src/*/__init__.py"))
    for path in initials:
        match = VERSION_RE.search(path.read_text(encoding="utf-8"))
        if match:
            versions[str(path.relative_to(ROOT))] = match.group(1)

    unique = set(versions.values())
    if len(unique) != 1:
        print("version mismatch:", file=sys.stderr)
        for name, value in sorted(versions.items()):
            print(f"  {name}: {value}", file=sys.stderr)
        return 1
    print(f"version {unique.pop()} consistent across {len(versions)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
