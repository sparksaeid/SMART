"""Check that relative Markdown links point at files or directories in the repository."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".git", ".venv", ".specify", "node_modules", "vendor", "dist", "test-results"}
LINK = re.compile(r"!?\[[^\]]*]\(([^)]+)\)")
EXTERNAL = ("http://", "https://", "mailto:", "tel:", "#")


def targets(text: str) -> list[str]:
    found: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for raw in LINK.findall(line):
            target = raw.strip().split(" ", 1)[0].strip("<>")
            if target and not target.startswith(EXTERNAL):
                found.append(target)
    return found


def check(path: Path) -> list[str]:
    problems: list[str] = []
    for target in targets(path.read_text(encoding="utf-8")):
        clean = unquote(target.split("#", 1)[0])
        if not clean:
            continue
        resolved = (ROOT / clean.lstrip("/")) if clean.startswith("/") else path.parent / clean
        if not resolved.exists():
            problems.append(f"{path.relative_to(ROOT)}: missing {target}")
    return problems


def main() -> int:
    files = [
        path
        for path in ROOT.rglob("*.md")
        if not any(part in SKIP for part in path.relative_to(ROOT).parts)
    ]
    problems: list[str] = []
    for path in sorted(files):
        problems.extend(check(path))
    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        print(f"docs links: {len(problems)} missing", file=sys.stderr)
        return 1
    print(f"docs links ok ({len(files)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
