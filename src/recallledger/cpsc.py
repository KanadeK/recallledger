"""CPSC Recalls API boundary.

Official API documentation:
https://www.cpsc.gov/Recalls/CPSC-Recalls-Application-Program-Interface-API-Information
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from recallledger.errors import RecallLedgerError

CPSC_RECALL_ENDPOINT = "https://www.saferproducts.gov/RestWebServices/Recall"
USER_AGENT = "RecallLedger/0.1 (+https://github.com/KanadeK/recallledger)"


def build_recall_url(since: str) -> str:
    try:
        parsed = date.fromisoformat(since)
    except ValueError as error:
        raise RecallLedgerError("sync date must be YYYY-MM-DD") from error
    if parsed.isoformat() != since:
        raise RecallLedgerError("sync date must be YYYY-MM-DD")
    return f"{CPSC_RECALL_ENDPOINT}?{urlencode({'format': 'json', 'LastPublishDateStart': since})}"


def parse_recall_records(payload: object) -> list[dict]:
    if not isinstance(payload, list):
        raise RecallLedgerError("CPSC response must be a JSON array")

    records = []
    for index, raw in enumerate(payload):
        if not isinstance(raw, dict):
            raise RecallLedgerError(f"CPSC record {index} must be a JSON object")
        for field, expected_type in (
            ("RecallID", int),
            ("RecallNumber", str),
            ("RecallDate", str),
            ("LastPublishDate", str),
            ("Title", str),
            ("URL", str),
        ):
            if type(raw.get(field)) is not expected_type:
                raise RecallLedgerError(
                    f"CPSC record {index} field {field} must be {expected_type.__name__}"
                )

        products = []
        for product in _collection(raw, "Products", index):
            if not isinstance(product, dict):
                raise RecallLedgerError(f"CPSC record {index} Products entries must be objects")
            products.append(
                {
                    "name": _text(product, "Name", index),
                    "description": _text(product, "Description", index),
                    "model": _text(product, "Model", index),
                }
            )

        records.append(
            {
                "recall_id": raw["RecallID"],
                "recall_number": raw["RecallNumber"],
                "recall_date": _api_date(raw, "RecallDate", index),
                "last_publish_date": _api_date(raw, "LastPublishDate", index),
                "title": raw["Title"],
                "description": _text(raw, "Description", index),
                "url": raw["URL"],
                "products": products,
                "upcs": _names(raw, "ProductUPCs", "UPC", index),
                "manufacturers": _names(raw, "Manufacturers", "Name", index),
                "hazards": _names(raw, "Hazards", "Name", index),
                "remedies": _names(raw, "Remedies", "Name", index),
                "raw": raw,
            }
        )
    return records


def load_recall_file(path: str | Path) -> list[dict]:
    with Path(path).open("r", encoding="utf-8") as source:
        try:
            payload = json.load(source)
        except json.JSONDecodeError as error:
            raise RecallLedgerError(
                f"recall file is not valid JSON at line {error.lineno}, column {error.colno}"
            ) from error
    return parse_recall_records(payload)


def fetch_recall_records(since: str, *, timeout: float = 30) -> list[dict]:
    request = Request(
        build_recall_url(since),
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            try:
                payload = json.load(response)
            except json.JSONDecodeError as error:
                raise RecallLedgerError("CPSC returned invalid JSON") from error
    except (URLError, TimeoutError) as error:
        raise RecallLedgerError(
            f"CPSC request failed: {error.reason if isinstance(error, URLError) else error}"
        ) from error
    return parse_recall_records(payload)


def _collection(record: dict, field: str, index: int) -> list:
    value = record.get(field, [])
    if value is None:
        return []
    if not isinstance(value, list):
        raise RecallLedgerError(f"CPSC record {index} field {field} must be an array")
    return value


def _names(record: dict, field: str, name_field: str, index: int) -> list[str]:
    values = []
    for entry in _collection(record, field, index):
        if not isinstance(entry, dict):
            raise RecallLedgerError(f"CPSC record {index} {field} entries must be objects")
        value = _text(entry, name_field, index)
        if value:
            values.append(value)
    return values


def _text(record: dict, field: str, index: int) -> str:
    value = record.get(field, "")
    if value is None:
        return ""
    if not isinstance(value, str):
        raise RecallLedgerError(f"CPSC record {index} field {field} must be text")
    return value


def _api_date(record: dict, field: str, index: int) -> str:
    value = _text(record, field, index)
    try:
        parsed = date.fromisoformat(value[:10])
    except ValueError as error:
        raise RecallLedgerError(f"CPSC record {index} field {field} has an invalid date") from error
    if parsed.isoformat() != value[:10]:
        raise RecallLedgerError(f"CPSC record {index} field {field} has an invalid date")
    return value
