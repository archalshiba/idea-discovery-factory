"""End-to-end tests for the four gate tools (plain-function level)."""
from __future__ import annotations

import json

import pytest

from discovery_bank import tools


VECTOR = {
    "audience": "solo lawyers",
    "mechanism": "document linting",
    "business_model": "subscription",
    "channel": "linkedin",
    "moat": "proprietary corpus",
}

ALT_VECTOR = {
    "audience": "pig farmers",
    "mechanism": "iot sensors",
    "business_model": "hardware margin",
    "channel": "co-ops",
    "moat": "installed base",
}


def _candidate(**overrides):
    payload = {
        "title": "LintLaw: linting for legal documents",
        "one_liner": "Contract drafting tools warn lawyers about risky clauses "
                     "the way linters warn programmers about buggy code.",
        "discovery_path": "pain-mining",
        "pain_label": "legal document chaos",
        "target_user": "solo lawyers in small firms",
        "mechanism": "static analysis over clause libraries",
        "impact": 85,
        "feasibility": 80,
        "novelty_level": 5,
        "morphological_vector": json.dumps(VECTOR),
        "run_id": "run-test",
        "agent": "forge-master",
    }
    payload.update(overrides)
    return payload


# ---------------------------------------------------------------------------
# record_evidence
# ---------------------------------------------------------------------------

def test_record_evidence_creates_cluster_and_reports_gate(conn):
    result = tools.record_evidence(
        conn, "legal document chaos", frequency=30, source_ref="reddit-thread-1"
    )
    assert result["frequency"] == 30
    assert result["evidence_gate"] == "below_floor"

    result = tools.record_evidence(
        conn, "legal document chaos", frequency=25, source_ref="reddit-thread-2"
    )
    assert result["frequency"] == 55
    assert result["evidence_gate"] == "met"
    assert result["pain_cluster_id"] == 1

    row = conn.execute(
        "SELECT frequency, source_refs FROM pain_clusters WHERE id = 1"
    ).fetchone()
    refs = json.loads(row["source_refs"])
    assert row["frequency"] == 55
    assert refs == ["reddit-thread-1", "reddit-thread-2"]


def test_record_evidence_keeps_max_severity_and_dedupes_refs(conn):
    tools.record_evidence(conn, "pain x", severity=8, source_ref="a")
    result = tools.record_evidence(conn, "pain x", severity=4, source_ref="a")
    assert result["severity"] == 8
    refs = json.loads(
        conn.execute("SELECT source_refs FROM pain_clusters WHERE label = 'pain x'")
        .fetchone()["source_refs"]
    )
    assert refs == ["a"]


def test_record_evidence_rejects_empty_label(conn):
    with pytest.raises(ValueError):
        tools.record_evidence(conn, "   ")


# ---------------------------------------------------------------------------
# check_duplicate_idea
# ---------------------------------------------------------------------------

def test_check_duplicate_idea_text_hit(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    first = tools.score_candidate(conn, **_candidate())
    assert first["verdict"] == "banked"

    screen = tools.check_duplicate_idea(
        conn,
        _candidate()["title"],
        _candidate()["one_liner"],
        json.dumps(ALT_VECTOR),  # different vector, same text
    )
    assert screen["duplicate"] is True
    assert "text" in screen["collision"]["kinds"]


def test_check_duplicate_idea_morphological_hit(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    tools.score_candidate(conn, **_candidate())

    screen = tools.check_duplicate_idea(
        conn,
        "Totally different title about farming sensors",
        "A completely different one liner for pig farms.",
        json.dumps(VECTOR),  # same vector, different text
    )
    assert screen["duplicate"] is True
    assert "morphological" in screen["collision"]["kinds"]
    assert len(screen["collision"]["shared_fields"]) == 5


def test_check_duplicate_idea_clean_candidate(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    tools.score_candidate(conn, **_candidate())

    screen = tools.check_duplicate_idea(
        conn,
        "Sensor co-ops for pig farmers",
        "IoT weight sensors sold through farming co-ops.",
        json.dumps(ALT_VECTOR),
    )
    assert screen["duplicate"] is False
    assert screen["collision"] is None


# ---------------------------------------------------------------------------
# score_candidate: verdicts
# ---------------------------------------------------------------------------

def test_score_candidate_banked(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    result = tools.score_candidate(conn, **_candidate())
    assert result["verdict"] == "banked"
    assert result["total_score"] == 83
    assert result["failed_gates"] == []
    row = conn.execute(
        "SELECT verdict, evidence_count, pain_cluster_id FROM discoveries "
        "WHERE id = ?",
        (result["discovery_id"],),
    ).fetchone()
    assert row["verdict"] == "banked"
    assert row["evidence_count"] == 55


def test_score_candidate_needs_evidence_then_rescore(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=30)
    first = tools.score_candidate(conn, **_candidate())
    assert first["verdict"] == "needs_evidence"
    assert first["stored_verdict"] == "pending"
    assert first["failed_gates"] == ["evidence"]

    tools.record_evidence(conn, "legal document chaos", frequency=30)
    second = tools.score_candidate(
        conn, **_candidate(), rescore_discovery_id=first["discovery_id"]
    )
    assert second["verdict"] == "banked"
    assert second["discovery_id"] == first["discovery_id"]

    count = conn.execute("SELECT COUNT(*) AS n FROM discoveries").fetchone()["n"]
    assert count == 1  # rescore updated in place, no duplicate row


def test_score_candidate_transform_directive(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    result = tools.score_candidate(
        conn,
        **_candidate(impact=75, feasibility=60, novelty_level=6),
    )
    assert result["total_score"] == 76
    assert result["verdict"] == "transform"
    assert result["stored_verdict"] == "pending"
    assert result["transform_directive"] is not None
    assert "business_model" in result["transform_directive"]


def test_score_candidate_rejected_writes_graveyard(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    result = tools.score_candidate(
        conn,
        **_candidate(impact=50, feasibility=50, novelty_level=2),
    )
    assert result["verdict"] == "rejected"
    assert result["total_score"] == 46
    row = conn.execute(
        "SELECT reason, killed_by FROM graveyard WHERE discovery_id = ?",
        (result["discovery_id"],),
    ).fetchone()
    assert row["reason"] == "novelty+total"
    assert row["killed_by"] == "score_candidate"


def test_score_candidate_requires_existing_pain_cluster(conn):
    with pytest.raises(ValueError, match="pain_label"):
        tools.score_candidate(
            conn, **_candidate(pain_label="no such cluster")
        )


def test_score_candidate_rejects_unknown_path(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    with pytest.raises(ValueError, match="discovery_path"):
        tools.score_candidate(
            conn, **_candidate(discovery_path="vibes")
        )


def test_score_candidate_blocked_duplicate(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    tools.score_candidate(conn, **_candidate())
    blocked = tools.score_candidate(conn, **_candidate())
    assert blocked["verdict"] == "blocked_duplicate"
    count = conn.execute("SELECT COUNT(*) AS n FROM discoveries").fetchone()["n"]
    assert count == 1


def test_score_candidate_blocked_path_balance(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    # Seed five banked discoveries from one path with distinct vectors.
    for index in range(5):
        vector = {
            "audience": f"seed audience {index}",
            "mechanism": f"seed mechanism {index}",
            "business_model": f"seed model {index}",
            "channel": f"seed channel {index}",
            "moat": f"seed moat {index}",
        }
        conn.execute(
            "INSERT INTO discoveries "
            "(title, one_liner, discovery_path, target_user, mechanism, "
            "impact_score, feasibility_score, novelty_level, total_score, "
            "evidence_count, verdict, morphological_vector) "
            "VALUES (?, ?, ?, ?, ?, 85, 80, 5, 83, 55, 'banked', ?)",
            (
                f"Seed idea {index}",
                f"Seed one liner {index}",
                "pain-mining",
                "seed users",
                f"seed mechanism {index}",
                json.dumps(vector),
            ),
        )
    conn.commit()

    blocked = tools.score_candidate(conn, **_candidate())
    assert blocked["verdict"] == "blocked_path_balance"

    other = tools.score_candidate(
        conn,
        **_candidate(
            discovery_path="trend-convergence",
            title="Converging curves of LLM contracts",
            one_liner="Two rising curves make contract linting newly viable now.",
            morphological_vector=json.dumps(ALT_VECTOR),
        ),
    )
    assert other["verdict"] != "blocked_path_balance"


# ---------------------------------------------------------------------------
# archive_rejection
# ---------------------------------------------------------------------------

def test_archive_rejection_without_salvage(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    banked = tools.score_candidate(conn, **_candidate())
    result = tools.archive_rejection(
        conn,
        banked["discovery_id"],
        reason="market pull weaker than assumed",
        autopsy="Lawyers do not trust automated clause warnings yet.",
    )
    assert result["verdict"] == "rejected"
    row = conn.execute(
        "SELECT verdict FROM discoveries WHERE id = ?", (banked["discovery_id"],)
    ).fetchone()
    assert row["verdict"] == "rejected"
    grave = conn.execute(
        "SELECT salvaged_core FROM graveyard WHERE discovery_id = ?",
        (banked["discovery_id"],),
    ).fetchone()
    assert grave["salvaged_core"] is None


def test_archive_rejection_with_salvage_marks_transformed(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    banked = tools.score_candidate(conn, **_candidate())
    result = tools.archive_rejection(
        conn,
        banked["discovery_id"],
        reason="subscription fatigue in legal tech",
        salvaged_core="clause-level linting engine for document assembly tools",
    )
    assert result["verdict"] == "transformed"
    grave = conn.execute(
        "SELECT salvaged_core FROM graveyard WHERE discovery_id = ?",
        (banked["discovery_id"],),
    ).fetchone()
    assert grave["salvaged_core"] == (
        "clause-level linting engine for document assembly tools"
    )


def test_archive_rejection_unknown_discovery(conn):
    with pytest.raises(ValueError):
        tools.archive_rejection(conn, 4242, reason="ghost")


# ---------------------------------------------------------------------------
# snapshots and ledger (CLI utilities)
# ---------------------------------------------------------------------------

def test_market_snapshot_roundtrip(conn):
    added = tools.record_market_snapshot(
        conn, "legal tech spend", '{"trend": "rising", "cagr": 0.19}'
    )
    assert added["snapshot_id"] == 1
    listing = tools.list_market_snapshots(conn, topic="legal tech spend")
    assert listing["snapshots"][0]["topic"] == "legal tech spend"


def test_market_snapshot_rejects_invalid_json(conn):
    with pytest.raises(ValueError):
        tools.record_market_snapshot(conn, "topic", "{not json}")


def test_ledger_records_every_tool_call(conn):
    tools.record_evidence(
        conn, "legal document chaos", frequency=55, run_id="run-test"
    )
    tools.score_candidate(conn, **_candidate())
    report = tools.ledger_report(conn, group_by="run_id")
    entry = report["entries"][0]
    assert entry["bucket"] == "run-test"
    assert entry["calls"] >= 2
    assert entry["tokens_in"] > 0
    assert entry["tokens_total"] == entry["tokens_in"] + entry["tokens_out"]
    by_phase = tools.ledger_report(conn, group_by="phase")
    phases = {item["bucket"] for item in by_phase["entries"]}
    assert "evidence" in phases
    assert "score" in phases
