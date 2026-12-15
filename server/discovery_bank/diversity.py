"""Morphological diversity constraints and duplicate detection.

The constitution (articles 6-7) requires the bank to stay diverse:
- no near-duplicates (text similarity or shared morphological fields)
- no single discovery path dominating the bank once it grows

All functions are pure; the only state is passed in by the caller.
"""
from __future__ import annotations

import json
import re

# The five morphological dimensions every candidate must declare.
FIELDS = ("audience", "mechanism", "business_model", "channel", "moat")

# Duplicate thresholds (constitution, article 6).
NEAR_DUPLICATE_SHARED_FIELDS = 3   # >= 3 shared fields = near-duplicate
TEXT_SIMILARITY_LIMIT = 0.60       # Jaccard over word sets

# Path balance (constitution, article 7): once the bank holds at least
# MIN_BANK_FOR_PATH_CAP non-rejected discoveries, no path may exceed
# MAX_PATH_SHARE of the bank.
MIN_BANK_FOR_PATH_CAP = 5
MAX_PATH_SHARE = 0.40


def normalize_value(value) -> str:
    """Lowercase, collapse whitespace, treat None as empty."""
    return " ".join(str(value or "").strip().lower().split())


def normalize_vector(vector) -> dict:
    """Accept a dict or a JSON string; always return all five fields."""
    if isinstance(vector, str):
        text = vector.strip()
        if not text:
            vector = {}
        else:
            try:
                vector = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError(
                    "morphological_vector is not valid JSON: " + str(exc)
                ) from exc
    if not isinstance(vector, dict):
        raise ValueError(
            "morphological_vector must be a JSON object with the fields: "
            + ", ".join(FIELDS)
        )
    return {field: normalize_value(vector.get(field, "")) for field in FIELDS}


def tokenize(text) -> set:
    return set(re.findall(r"[a-z0-9]+", str(text).lower()))


def text_similarity(a, b) -> float:
    """Jaccard similarity over the word sets of both texts (0.0 - 1.0)."""
    words_a = tokenize(a)
    words_b = tokenize(b)
    if not words_a and not words_b:
        return 1.0
    if not words_a or not words_b:
        return 0.0
    return len(words_a & words_b) / len(words_a | words_b)


def shared_fields(a, b) -> list:
    """Names of fields that are non-empty and equal in both vectors."""
    vec_a = normalize_vector(a)
    vec_b = normalize_vector(b)
    return [
        field
        for field in FIELDS
        if vec_a[field] and vec_b[field] and vec_a[field] == vec_b[field]
    ]


def shared_field_count(a, b) -> int:
    return len(shared_fields(a, b))


def is_near_duplicate(a, b) -> bool:
    return shared_field_count(a, b) >= NEAR_DUPLICATE_SHARED_FIELDS


def path_share_blocked(existing_paths: list, candidate_path: str) -> bool:
    """Would adding candidate_path push its share above MAX_PATH_SHARE?

    The cap only applies once the bank holds MIN_BANK_FOR_PATH_CAP or more
    non-rejected discoveries, so the first handful of discoveries is never
    blocked regardless of path.
    """
    if len(existing_paths) < MIN_BANK_FOR_PATH_CAP:
        return False
    same = sum(1 for path in existing_paths if path == candidate_path)
    return (same + 1) / (len(existing_paths) + 1) > MAX_PATH_SHARE
