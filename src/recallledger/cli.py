"""Command-line interface for RecallLedger."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path

from recallledger import __version__
from recallledger.cpsc import fetch_recall_records, load_recall_file
from recallledger.db import (
    connect_database,
    import_inventory_csv,
    initialize_database,
    latest_publish_date,
    list_active_matches,
    recompute_matches,
    review_match,
    upsert_recalls,
)
from recallledger.errors import RecallLedgerError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="recallledger",
        description="Match a local household inventory against official CPSC recalls.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    init_parser = commands.add_parser("init", help="Initialize a local SQLite ledger.")
    _add_database_argument(init_parser)
    init_parser.set_defaults(handler=_run_init)

    import_parser = commands.add_parser("import", help="Import or update inventory CSV rows.")
    import_parser.add_argument("file", type=Path, help="Inventory CSV path.")
    _add_database_argument(import_parser)
    import_parser.set_defaults(handler=_run_import)

    sync_parser = commands.add_parser("sync", help="Import official CPSC recall records.")
    source = sync_parser.add_mutually_exclusive_group()
    source.add_argument("--file", type=Path, help="Read an official-shaped JSON file.")
    source.add_argument("--since", help="Fetch records published on or after YYYY-MM-DD.")
    _add_database_argument(sync_parser)
    sync_parser.set_defaults(handler=_run_sync)

    check_parser = commands.add_parser("check", help="Recompute and list active matches.")
    check_parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    _add_database_argument(check_parser)
    check_parser.set_defaults(handler=_run_check)

    review_parser = commands.add_parser("review", help="Record a decision for an active match.")
    review_parser.add_argument("match_id", type=int)
    review_parser.add_argument(
        "--status", choices=("confirmed", "ignored", "resolved"), required=True
    )
    _add_database_argument(review_parser)
    review_parser.set_defaults(handler=_run_review)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    try:
        arguments.handler(arguments)
    except (RecallLedgerError, OSError, sqlite3.Error, UnicodeError) as error:
        print(f"error: {_terminal_text(error)}", file=sys.stderr)
        return 1
    return 0


def _add_database_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--db", type=Path, default=Path("recallledger.db"), help="SQLite database path."
    )


def _run_init(arguments: argparse.Namespace) -> None:
    with closing(connect_database(arguments.db, create=True)) as connection:
        initialize_database(connection)
    print(f"Initialized ledger: {_terminal_text(arguments.db)}")


def _run_import(arguments: argparse.Namespace) -> None:
    with closing(connect_database(arguments.db)) as connection:
        imported = import_inventory_csv(connection, arguments.file)
    print(f"Imported {imported} inventory item(s) from {_terminal_text(arguments.file)}")


def _run_sync(arguments: argparse.Namespace) -> None:
    with closing(connect_database(arguments.db)) as connection:
        if arguments.file:
            records = load_recall_file(arguments.file)
            source = str(arguments.file)
        else:
            since = arguments.since or latest_publish_date(connection)
            if since is None:
                raise RecallLedgerError(
                    "the first network sync requires --since YYYY-MM-DD to bound the request"
                )
            records = fetch_recall_records(since)
            source = f"CPSC LastPublishDateStart={since}"
        synced = upsert_recalls(connection, records)
    print(f"Synced {synced} recall record(s) from {_terminal_text(source)}")


def _run_check(arguments: argparse.Namespace) -> None:
    with closing(connect_database(arguments.db)) as connection:
        recompute_matches(connection)
        matches = list_active_matches(connection)
    if arguments.json:
        print(json.dumps(matches, ensure_ascii=False, indent=2))
        return
    if not matches:
        print("No active recall matches.")
        return
    print(f"Found {len(matches)} active recall match(es):")
    for match in matches:
        print(f"\n[{match['match_id']}] {match['match_type'].upper()} / {match['review_status']}")
        print(
            f"Item: {_terminal_text(match['item_id'])} — "
            f"{_terminal_text(match['brand'])} {_terminal_text(match['item_name'])}"
        )
        print(
            f"Recall: {_terminal_text(match['recall_number'])} — "
            f"{_terminal_text(match['recall_title'])}"
        )
        print(f"Evidence: {_terminal_text(match['reason'])}")
        print(f"Official notice: {_terminal_text(match['url'])}")


def _run_review(arguments: argparse.Namespace) -> None:
    with closing(connect_database(arguments.db)) as connection:
        review_match(connection, arguments.match_id, arguments.status)
    print(f"Match {arguments.match_id} marked {arguments.status}")


def _terminal_text(value: object) -> str:
    return "".join(
        character if character.isprintable() else f"\\u{ord(character):04x}"
        for character in str(value)
    )
