"""Tests for morphological diversity and duplicate detection rules."""
from __future__ import annotations

import pytest

from discovery_bank import diversity


def test_normalize_vector_from_dict():
    vector = diversity.normalize_vector(
        {"audience": " Solo Lawyers ", "mechanism": "Linting"}
    )
    assert vector["audience"] == "solo lawyers"
    assert vector["mechanism"] == "linting"
    assert vector["business_model"] == ""
    assert set(vector.keys()) == set(diversity.FIELDS)


def test_normalize_vector_from_json_string():
    vector = diversity.normalize_vector('{"audience": "lawyers", "bogus": 1}')
    assert vector["audience"] == "lawyers"
    assert "bogus" not in vector


def test_normalize_vector_rejects_invalid_json():
    with pytest.raises(ValueError):
        diversity.normalize_vector("{not json")


def test_text_similarity_identical_and_disjoint():
    assert diversity.text_similarity("AI coach", "AI coach") == 1.0
    assert diversity.text_similarity("AI coach", "Blockchain escrow") == 0.0


def test_text_similarity_partial_overlap():
    # {ai, writing, coach, for, lawyers} vs {ai, coach, for, lawyers}: 4/5
    value = diversity.text_similarity(
        "AI writing coach for lawyers", "AI coach for lawyers"
    )
    assert value == pytest.approx(0.8)


VECTOR_A = {
    "audience": "solo lawyers",
    "mechanism": "document linting",
    "business_model": "subscription",
    "channel": "linkedin",
    "moat": "proprietary corpus",
}
VECTOR_B = {
    "audience": "solo lawyers",
    "mechanism": "document linting",
    "business_model": "subscription",
    "channel": "app marketplace",
    "moat": "network effects",
}
VECTOR_C = {
    "audience": "pig farmers",
    "mechanism": "iot sensors",
    "business_model": "hardware margin",
    "channel": "co-ops",
    "moat": "installed base",
}


def test_shared_field_count_three_is_near_duplicate():
    assert diversity.shared_field_count(VECTOR_A, VECTOR_B) == 3
    assert diversity.is_near_duplicate(VECTOR_A, VECTOR_B)


def test_shared_field_count_below_threshold():
    assert diversity.shared_field_count(VECTOR_A, VECTOR_C) == 0
    assert not diversity.is_near_duplicate(VECTOR_A, VECTOR_C)


def test_empty_fields_never_count_as_shared():
    a = {"audience": "", "mechanism": "linting"}
    b = {"audience": "", "mechanism": "linting"}
    assert diversity.shared_fields(a, b) == ["mechanism"]


def test_path_share_blocked_when_dominant():
    existing = ["pain-mining"] * 5
    assert diversity.path_share_blocked(existing, "pain-mining")


def test_path_share_allowed_when_balanced():
    existing = [
        "pain-mining",
        "trend-convergence",
        "underserved-edge",
        "constraint-flip",
        "dormant-revival",
    ]
    assert not diversity.path_share_blocked(existing, "pain-mining")


def test_path_share_cap_not_applied_to_small_bank():
    assert not diversity.path_share_blocked(["pain-mining"] * 4, "pain-mining")
