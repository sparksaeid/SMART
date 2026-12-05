"""Check Persian/English key parity, empty values and interpolation placeholders."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parents[1]
LOCALES = ROOT / "apps/web/src/locales"
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def flatten(data: dict[str, object], prefix: str = "") -> dict[str, str]:
    result: dict[str, str] = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            result.update(flatten(cast(dict[str, object], value), path))
        elif isinstance(value, str):
            result[path] = value
        else:
            raise ValueError(f"{path}: expected a string or object, got {type(value).__name__}")
    return result


def load(language: str) -> dict[str, str]:
    path = LOCALES / f"{language}.json"
    if not path.exists():
        raise FileNotFoundError(path)
    return flatten(cast(dict[str, object], json.loads(path.read_text(encoding="utf-8"))))


def placeholders(value: str) -> set[str]:
    return set(PLACEHOLDER.findall(value))


def main() -> int:
    try:
        en = load("en")
        fa = load("fa")
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"i18n error: {exc}", file=sys.stderr)
        return 1

    errors: list[str] = []
    for key in sorted(set(en) - set(fa)):
        errors.append(f"fa is missing: {key}")
    for key in sorted(set(fa) - set(en)):
        errors.append(f"en is missing: {key}")
    for key in sorted(set(en) & set(fa)):
        if not en[key].strip():
            errors.append(f"en is empty: {key}")
        if not fa[key].strip():
            errors.append(f"fa is empty: {key}")
        if placeholders(en[key]) != placeholders(fa[key]):
            errors.append(
                f"placeholder mismatch: {key} "
                f"(en={sorted(placeholders(en[key]))}, fa={sorted(placeholders(fa[key]))})"
            )

    if errors:
        for error in errors:
            print(f"i18n error: {error}", file=sys.stderr)
        return 1

    print(f"i18n keys ok ({len(en)} keys)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
