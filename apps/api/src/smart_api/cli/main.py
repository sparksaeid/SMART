"""smartctl command line entrypoint."""

from __future__ import annotations

import argparse
import sys

from smart_api.cli.strategy import PublishError, publish_strategy


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="smartctl")
    commands = parser.add_subparsers(dest="command", required=True)
    strategy = commands.add_parser("strategy", help="strategy catalog commands")
    actions = strategy.add_subparsers(dest="action", required=True)
    publish = actions.add_parser("publish", help="publish a verified strategy version")
    publish.add_argument("key")
    publish.add_argument("version")
    args = parser.parse_args(argv)

    try:
        result = publish_strategy(args.key, args.version)
    except PublishError as exc:
        print(f"smartctl: {exc}", file=sys.stderr)
        return 1
    print(f"published {result.key} {result.version} ({result.content_hash})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
