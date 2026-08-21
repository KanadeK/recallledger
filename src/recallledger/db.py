"""SQLite persistence for inventory, recalls, matches, and reviews."""

from __future__ import annotations

import csv
import json
import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path

from recallledger.errors import RecallLedgerError
from recallledger.matching import match_item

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
        connection.executescript(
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
            );

            CREATE TABLE IF NOT EXISTS recalls (
                recall_id INTEGER PRIMARY KEY,
                recall_number TEXT NOT NULL,
                recall_date TEXT NOT NULL,
                last_publish_date TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                url TEXT NOT NULL,
                products_json TEXT NOT NULL,
                upcs_json TEXT NOT NULL,
                manufacturers_json TEXT NOT NULL,
                hazards_json TEXT NOT NULL,
                remedies_json TEXT NOT NULL,
                raw_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS matches (
                match_id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id TEXT NOT NULL REFERENCES inventory_items(item_id) ON DELETE CASCADE,
                recall_id INTEGER NOT NULL REFERENCES recalls(recall_id) ON DELETE CASCADE,
                match_type TEXT NOT NULL CHECK (match_type IN ('exact', 'candidate')),
                score REAL NOT NULL,
                reason TEXT NOT NULL,
                review_status TEXT NOT NULL DEFAULT 'unreviewed'
                    CHECK (review_status IN ('unreviewed', 'confirmed', 'ignored', 'resolved')),
                active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
                updated_at TEXT NOT NULL,
                UNIQUE (item_id, recall_id)
            );

            PRAGMA user_version = 1;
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
                    if (
                        date.fromisoformat(values["purchase_date"]).isoformat()
                        != values["purchase_date"]
                    ):
                        raise ValueError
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


def upsert_recalls(connection: sqlite3.Connection, recalls: list[dict]) -> int:
    now = _utc_now()
    rows = [
        (
            recall["recall_id"],
            recall["recall_number"],
            recall["recall_date"],
            recall["last_publish_date"],
            recall["title"],
            recall["description"],
            recall["url"],
            json.dumps(recall["products"], ensure_ascii=False, separators=(",", ":")),
            json.dumps(recall["upcs"], ensure_ascii=False, separators=(",", ":")),
            json.dumps(recall["manufacturers"], ensure_ascii=False, separators=(",", ":")),
            json.dumps(recall["hazards"], ensure_ascii=False, separators=(",", ":")),
            json.dumps(recall["remedies"], ensure_ascii=False, separators=(",", ":")),
            json.dumps(recall["raw"], ensure_ascii=False, separators=(",", ":")),
            now,
        )
        for recall in recalls
    ]
    with connection:
        connection.executemany(
            """
            INSERT INTO recalls (
                recall_id, recall_number, recall_date, last_publish_date, title,
                description, url, products_json, upcs_json, manufacturers_json,
                hazards_json, remedies_json, raw_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(recall_id) DO UPDATE SET
                recall_number = excluded.recall_number,
                recall_date = excluded.recall_date,
                last_publish_date = excluded.last_publish_date,
                title = excluded.title,
                description = excluded.description,
                url = excluded.url,
                products_json = excluded.products_json,
                upcs_json = excluded.upcs_json,
                manufacturers_json = excluded.manufacturers_json,
                hazards_json = excluded.hazards_json,
                remedies_json = excluded.remedies_json,
                raw_json = excluded.raw_json,
                updated_at = excluded.updated_at
            """,
            rows,
        )
    return len(rows)


def latest_publish_date(connection: sqlite3.Connection) -> str | None:
    row = connection.execute(
        "SELECT MAX(substr(last_publish_date, 1, 10)) AS latest FROM recalls"
    ).fetchone()
    return row["latest"]


def recompute_matches(connection: sqlite3.Connection) -> int:
    items = [dict(row) for row in connection.execute("SELECT * FROM inventory_items")]
    recall_rows = connection.execute(
        """
        SELECT recall_id, recall_number, title, url, products_json, upcs_json,
               manufacturers_json
        FROM recalls
        """
    ).fetchall()
    recalls = [
        {
            "recall_id": row["recall_id"],
            "recall_number": row["recall_number"],
            "title": row["title"],
            "url": row["url"],
            "products": json.loads(row["products_json"]),
            "upcs": json.loads(row["upcs_json"]),
            "manufacturers": json.loads(row["manufacturers_json"]),
        }
        for row in recall_rows
    ]

    active_count = 0
    now = _utc_now()
    with connection:
        connection.execute("UPDATE matches SET active = 0")
        for item in items:
            for recall in recalls:
                evidence = match_item(item, recall)
                if evidence is None:
                    continue
                active_count += 1
                connection.execute(
                    """
                    INSERT INTO matches (
                        item_id, recall_id, match_type, score, reason, active, updated_at
                    ) VALUES (?, ?, ?, ?, ?, 1, ?)
                    ON CONFLICT(item_id, recall_id) DO UPDATE SET
                        match_type = excluded.match_type,
                        score = excluded.score,
                        reason = excluded.reason,
                        active = 1,
                        updated_at = excluded.updated_at
                    """,
                    (
                        item["item_id"],
                        recall["recall_id"],
                        evidence.match_type,
                        evidence.score,
                        evidence.reason,
                        now,
                    ),
                )
    return active_count


def list_active_matches(connection: sqlite3.Connection) -> list[dict]:
    rows = connection.execute(
        """
        SELECT m.match_id, m.item_id, i.name AS item_name, i.brand,
               m.recall_id, r.recall_number, r.title AS recall_title, r.url,
               m.match_type, m.score, m.reason, m.review_status
        FROM matches AS m
        JOIN inventory_items AS i ON i.item_id = m.item_id
        JOIN recalls AS r ON r.recall_id = m.recall_id
        WHERE m.active = 1
        ORDER BY
            CASE m.review_status WHEN 'unreviewed' THEN 0 ELSE 1 END,
            CASE m.match_type WHEN 'exact' THEN 0 ELSE 1 END,
            m.match_id
        """
    ).fetchall()
    return [dict(row) for row in rows]


def review_match(connection: sqlite3.Connection, match_id: int, status: str) -> None:
    allowed = {"confirmed", "ignored", "resolved"}
    if status not in allowed:
        raise RecallLedgerError(f"review status must be one of: {', '.join(sorted(allowed))}")
    with connection:
        cursor = connection.execute(
            """
            UPDATE matches
            SET review_status = ?, updated_at = ?
            WHERE match_id = ? AND active = 1
            """,
            (status, _utc_now(), match_id),
        )
    if cursor.rowcount != 1:
        raise RecallLedgerError(f"active match not found: {match_id}")


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
