"""Conservative matching rules for inventory items and CPSC recalls."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

MODEL_TOKEN = re.compile(r"[A-Za-z0-9]+(?:[-._/][A-Za-z0-9]+)*")


@dataclass(frozen=True)
class MatchEvidence:
    match_type: str
    score: float
    reason: str


def normalize_identifier(value: object) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return "".join(character for character in text if character.isalnum())


def normalize_text(value: object) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return " ".join(
        "".join(character if character.isalnum() else " " for character in text).split()
    )


def _brand_aligned(item: Mapping[str, Any], recall: Mapping[str, Any]) -> bool:
    brand = normalize_text(item.get("brand"))
    if not brand:
        return False

    products = recall.get("products", [])
    searchable = [recall.get("title", ""), *recall.get("manufacturers", [])]
    for product in products:
        searchable.extend((product.get("name", ""), product.get("description", "")))
    haystack = normalize_text(" ".join(str(value) for value in searchable))
    return f" {brand} " in f" {haystack} "


def _model_matches(model: str, products: list[Mapping[str, Any]]) -> bool:
    wanted = normalize_identifier(model)
    if not wanted:
        return False

    for product in products:
        recall_model = str(product.get("model", ""))
        identifiers = {normalize_identifier(token) for token in MODEL_TOKEN.findall(recall_model)}
        identifiers.add(normalize_identifier(recall_model))
        if wanted in identifiers:
            return True
    return False


def match_item(item: Mapping[str, Any], recall: Mapping[str, Any]) -> MatchEvidence | None:
    """Return the strongest evidence for one item/recall pair."""

    item_upc = normalize_identifier(item.get("upc"))
    recall_upcs = {normalize_identifier(value) for value in recall.get("upcs", [])}
    if item_upc and item_upc in recall_upcs:
        return MatchEvidence("exact", 1.0, f"UPC exact match: {item_upc}")

    products = list(recall.get("products", []))
    item_model = str(item.get("model", ""))
    brand_aligned = _brand_aligned(item, recall)
    if _model_matches(item_model, products):
        if brand_aligned:
            return MatchEvidence("exact", 0.98, f"Model and brand match: {item_model}")
        return MatchEvidence(
            "candidate", 0.85, f"Model matches but brand needs review: {item_model}"
        )

    item_name = normalize_text(item.get("name"))
    if not brand_aligned or not item_name:
        return None
    similarities = [
        SequenceMatcher(None, item_name, normalize_text(product.get("name"))).ratio()
        for product in products
        if normalize_text(product.get("name"))
    ]
    score = max(similarities, default=0.0)
    if score >= 0.72:
        return MatchEvidence(
            "candidate", round(score, 4), f"Brand aligned; product-name similarity {score:.2f}"
        )
    return None
