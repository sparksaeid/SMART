"""Keep the Spec Kit constitution mirror in sync with the canonical file.

Canonical: specs/000-constitution/constitution.md
Mirror:    .specify/memory/constitution.md (read by Spec Kit commands)

Usage:
    python scripts/sync_constitution.py          # write the mirror
    python scripts/sync_constitution.py --check  # fail if the mirror is stale
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / "specs" / "000-constitution" / "constitution.md"
MIRROR = ROOT / ".specify" / "memory" / "constitution.md"
HEADER = (
    "<!-- GENERATED FILE - DO NOT EDIT.\n"
    "     Source: specs/000-constitution/constitution.md\n"
    "     Regenerate: python scripts/sync_constitution.py -->\n\n"
)


def expected() -> str:
    return HEADER + CANONICAL.read_text(encoding="utf-8")


def main() -> int:
    if not CANONICAL.exists():
        print(f"error: canonical constitution not found: {CANONICAL}", file=sys.stderr)
        return 1

    content = expected()
    check_only = "--check" in sys.argv[1:]

    if check_only:
        current = MIRROR.read_text(encoding="utf-8") if MIRROR.exists() else ""
        if current != content:
            print(
                "error: .specify/memory/constitution.md is stale; "
                "run python scripts/sync_constitution.py",
                file=sys.stderr,
            )
            return 1
        print("constitution mirror is in sync")
        return 0

    MIRROR.parent.mkdir(parents=True, exist_ok=True)
    MIRROR.write_text(content, encoding="utf-8", newline="\n")
    print(f"wrote {MIRROR.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
