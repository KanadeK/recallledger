"""SQLite persistence for inventory, recalls, matches, and reviews."""

from __future__ import annotations

import csv
from datetime import date, datetime, timezone
from pathlib import Path
import sqlite3

from recallledger.errors import RecallLedgerError


INVENTORY_FIELDS = (
    "item_id",
    "brand",
    "name",
    "model",
    "upc",
    "serial",
    "purchase_date",
    "notes",
)
REQUIRED_INVENTORY_FIELDS = {"item_id", "brand", "name"}


def connect_database(path: str | Path, *, create: bool = False) -> sqlite3.Connection:
    database_path = Path(path)
    if not create and not database_path.is_file():
        raise RecallLedgerError(
            f"database does not exist: {database_path}. Run 'recallledger init' first."
        )
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database(connection: sqlite3.Connection) -> None:
    with connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS inventory_items (
                item_id TEXT PRIMARY KEY,
                brand TEXT NOT NULL,
                name TEXT NOT NULL,
                model TEXT NOT NULL DEFAULT '',
                upc TEXT NOT NULL DEFAULT '',
                serial TEXT NOT NULL DEFAULT '',
                purchase_date TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            )
            """
        )


def import_inventory_csv(connection: sqlite3.Connection, path: str | Path) -> int:
    with Path(path).open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        headers = set(reader.fieldnames or [])
        missing = REQUIRED_INVENTORY_FIELDS - headers
        if missing:
            raise RecallLedgerError(
                f"inventory CSV is missing required columns: {', '.join(sorted(missing))}"
            )
        unknown = headers - set(INVENTORY_FIELDS)
        if unknown:
            raise RecallLedgerError(
                f"inventory CSV has unknown columns: {', '.join(sorted(unknown))}"
            )

        rows = []
        for line_number, row in enumerate(reader, start=2):
            values = {field: (row.get(field) or "").strip() for field in INVENTORY_FIELDS}
            if not any(values.values()):
                continue
            empty_required = [field for field in REQUIRED_INVENTORY_FIELDS if not values[field]]
            if empty_required:
                raise RecallLedgerError(
                    f"inventory CSV row {line_number} has empty required fields: "
                    f"{', '.join(sorted(empty_required))}"
                )
            if values["purchase_date"]:
                try:
                    date.fromisoformat(values["purchase_date"])
                except ValueError as error:
                    raise RecallLedgerError(
                        f"inventory CSV row {line_number} purchase_date must be YYYY-MM-DD"
                    ) from error
            rows.append((*[values[field] for field in INVENTORY_FIELDS], _utc_now()))

    with connection:
        connection.executemany(
            """
            INSERT INTO inventory_items (
                item_id, brand, name, model, upc, serial, purchase_date, notes, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(item_id) DO UPDATE SET
                brand = excluded.brand,
                name = excluded.name,
                model = excluded.model,
                upc = excluded.upc,
                serial = excluded.serial,
                purchase_date = excluded.purchase_date,
                notes = excluded.notes,
                updated_at = excluded.updated_at
            """,
            rows,
        )
    return len(rows)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
