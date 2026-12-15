"""Tests for the independent machine validator."""
from __future__ import annotations

from discovery_bank import tools, validator


def _seed_cluster(conn, label="legal document chaos", frequency=50):
    return tools.record_evidence(conn, label, frequency=frequency)


def test_validation_passes_on_consistent_claim(conn):
    cluster = _seed_cluster(conn)
    result = validator.validate_candidate(
        conn,
        claimed_total=83,
        impact=85,
        feasibility=80,
        novelty_level=5,
        evidence_count=cluster["frequency"],
        pain_cluster_id=cluster["pain_cluster_id"],
    )
    assert result["valid"] is True
    assert result["discrepancies"] == []


def test_validation_catches_wrong_total(conn):
    cluster = _seed_cluster(conn)
    result = validator.validate_candidate(
        conn,
        claimed_total=90,  # true value is 83
        impact=85,
        feasibility=80,
        novelty_level=5,
        evidence_count=cluster["frequency"],
        pain_cluster_id=cluster["pain_cluster_id"],
    )
    assert result["valid"] is False
    assert any("total_score" in item for item in result["discrepancies"])


def test_validation_catches_missing_cluster(conn):
    result = validator.validate_candidate(
        conn,
        claimed_total=83,
        impact=85,
        feasibility=80,
        novelty_level=5,
        evidence_count=50,
        pain_cluster_id=9999,
    )
    assert result["valid"] is False
    assert any("not found" in item for item in result["discrepancies"])


def test_validation_catches_evidence_mismatch(conn):
    cluster = _seed_cluster(conn)
    result = validator.validate_candidate(
        conn,
        claimed_total=83,
        impact=85,
        feasibility=80,
        novelty_level=5,
        evidence_count=cluster["frequency"] + 1,
        pain_cluster_id=cluster["pain_cluster_id"],
    )
    assert result["valid"] is False
    assert any("evidence_count" in item for item in result["discrepancies"])
