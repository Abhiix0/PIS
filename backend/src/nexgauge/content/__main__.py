"""Validate or explicitly import reviewed NexGauge content."""

from __future__ import annotations

import argparse
import sys

from nexgauge.content.bank import sync_bank, validate_all
from nexgauge.core.db import get_session_factory


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m nexgauge.content")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate", help="validate all version 1.0 question bank drafts")
    sync = commands.add_parser("sync", help="import a reviewed and active bank version")
    sync.add_argument("--module", required=True, choices=("PF", "BE", "DB", "SE"))
    args = parser.parse_args()
    try:
        if args.command == "validate":
            banks = validate_all()
            count = sum(len(bank["items"]) for bank in banks)
            print(f"Validated {count} draft items across 4 modules.")
            for bank in banks:
                print(
                    f"{bank['module_key']}: {len(bank['items'])} items; "
                    "approval state retained in source."
                )
            return 0
        factory = get_session_factory()
        with factory.begin() as db:
            count = sync_bank(db, args.module)
        print(f"Imported or verified {count} reviewed {args.module} assessment items.")
        return 0
    except (ValueError, RuntimeError) as exc:
        print(f"Content command failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
