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


# ---------------------------------------------------------------------------
# transform flow: independent successor rows (issue #2)
# ---------------------------------------------------------------------------

def test_transform_flow_successor_is_independent_row(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    parent = tools.score_candidate(
        conn, **_candidate(impact=75, feasibility=60, novelty_level=6)
    )
    assert parent["verdict"] == "transform"
    assert parent["stored_verdict"] == "pending"

    variant_vector = dict(VECTOR)
    variant_vector["business_model"] = "usage-based pricing"
    successor = tools.score_candidate(
        conn,
        **_candidate(
            title="LintLaw metered: linting per clause",
            one_liner="Contract linting priced per clause checked.",
            feasibility=80,
            morphological_vector=json.dumps(variant_vector),
        ),
        successor_of=parent["discovery_id"],
        scoring_rationale=(
            "impact 75 (band 70-89: real recurring pain, 55 sightings); "
            "feasibility 80 (band 80-89: public APIs); novelty N5"
        ),
    )
    assert successor["verdict"] == "banked"
    assert successor["discovery_id"] != parent["discovery_id"]
    assert successor["successor_of"] == parent["discovery_id"]

    parent_row = conn.execute(
        "SELECT verdict FROM discoveries WHERE id = ?", (parent["discovery_id"],)
    ).fetchone()
    successor_row = conn.execute(
        "SELECT verdict, successor_of FROM discoveries WHERE id = ?",
        (successor["discovery_id"],),
    ).fetchone()
    assert parent_row["verdict"] == "pending"  # parent untouched by the variant
    assert successor_row["verdict"] == "banked"
    assert successor_row["successor_of"] == parent["discovery_id"]

    archived = tools.archive_rejection(
        conn,
        parent["discovery_id"],
        reason="total gate missed by 4 points",
        salvaged_core="clause-level linting engine",
    )
    assert archived["verdict"] == "transformed"
    assert archived["successor_id"] == successor["discovery_id"]
    assert "ledger" in archived["next_action"]

    # the cycle-7 bug: archiving the parent must never touch the successor
    successor_after = conn.execute(
        "SELECT verdict FROM discoveries WHERE id = ?",
        (successor["discovery_id"],),
    ).fetchone()
    assert successor_after["verdict"] == "banked"


def test_successor_still_blocked_against_other_collisions(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    banked = tools.score_candidate(conn, **_candidate())
    assert banked["verdict"] == "banked"

    parent_vector = {
        "audience": "notaries",
        "mechanism": "session replay",
        "business_model": "per-closing fee",
        "channel": "county clerks",
        "moat": "notary network",
    }
    parent = tools.score_candidate(
        conn,
        **_candidate(
            title="NotaryReplay: replay for notary sessions",
            one_liner="Recorded notary sessions replayed for dispute evidence.",
            impact=75,
            feasibility=60,
            novelty_level=6,
            morphological_vector=json.dumps(parent_vector),
        ),
    )
    assert parent["verdict"] == "transform"

    variant_vector = dict(parent_vector)
    variant_vector["business_model"] = "flat annual fee"
    blocked = tools.score_candidate(
        conn,
        **_candidate(
            # same text as the banked discovery -> collides with it too
            impact=75,
            feasibility=80,
            novelty_level=6,
            morphological_vector=json.dumps(variant_vector),
        ),
        successor_of=parent["discovery_id"],
    )
    assert blocked["verdict"] == "blocked_duplicate"
    assert blocked["discovery_id"] == banked["discovery_id"]
    assert "own parent only" in blocked["next_action"]


def test_successor_parent_must_exist_and_cannot_be_banked(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    with pytest.raises(ValueError, match="does not exist"):
        tools.score_candidate(conn, **_candidate(), successor_of=4242)

    banked = tools.score_candidate(conn, **_candidate())
    with pytest.raises(ValueError, match="banked"):
        tools.score_candidate(
            conn,
            **_candidate(
                title="A different colliding idea",
                morphological_vector=json.dumps(ALT_VECTOR),
            ),
            successor_of=banked["discovery_id"],
        )


def test_successor_of_dead_parent_requires_salvaged_core(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    dead = tools.score_candidate(
        conn, **_candidate(impact=50, feasibility=50, novelty_level=2)
    )
    assert dead["verdict"] == "rejected"

    variant_vector = dict(VECTOR)
    variant_vector["business_model"] = "usage-based pricing"
    revival = _candidate(
        title="Dead idea revived at a metered price",
        impact=75,
        feasibility=80,
        novelty_level=6,
        morphological_vector=json.dumps(variant_vector),
    )
    with pytest.raises(ValueError, match="salvaged core"):
        tools.score_candidate(
            conn, **revival, successor_of=dead["discovery_id"]
        )

    tools.archive_rejection(
        conn,
        dead["discovery_id"],
        reason="weak impact and novelty",
        salvaged_core="clause library as a data asset",
    )
    revived = tools.score_candidate(
        conn, **revival, successor_of=dead["discovery_id"]
    )
    assert revived["verdict"] == "banked"
    assert revived["successor_of"] == dead["discovery_id"]


def test_rescore_requires_existing_pending_row(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    banked = tools.score_candidate(conn, **_candidate())
    with pytest.raises(ValueError, match="does not exist"):
        tools.score_candidate(conn, **_candidate(), rescore_discovery_id=4242)
    with pytest.raises(ValueError, match="pending"):
        tools.score_candidate(
            conn,
            **_candidate(
                title="LintLaw with a changed title",
                morphological_vector=json.dumps(ALT_VECTOR),
            ),
            rescore_discovery_id=banked["discovery_id"],
        )
    with pytest.raises(ValueError, match="mutually exclusive"):
        tools.score_candidate(
            conn,
            **_candidate(),
            rescore_discovery_id=banked["discovery_id"],
            successor_of=banked["discovery_id"],
        )


def test_archive_salvage_without_successor_is_terminal(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    banked = tools.score_candidate(conn, **_candidate())
    result = tools.archive_rejection(
        conn,
        banked["discovery_id"],
        reason="subscription fatigue in legal tech",
        salvaged_core="clause-level linting engine",
    )
    assert result["successor_id"] is None
    assert "Forge the successor" not in result["next_action"]
    assert "future run" in result["next_action"]
    assert "ledger" in result["next_action"]


def test_scoring_rationale_is_ledgered(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    rationale = (
        "impact 85 (band 80-89: segment-wide pain); "
        "feasibility 80 (band 80-89: public APIs only); "
        "novelty N5 (no vendor near this space)"
    )
    result = tools.score_candidate(
        conn, **_candidate(), scoring_rationale=rationale
    )
    assert result["scoring_rationale"] == rationale
    row = conn.execute(
        "SELECT outcome FROM run_ledger WHERE tool = 'score_candidate' "
        "ORDER BY id DESC LIMIT 1"
    ).fetchone()
    assert "rubric:" in row["outcome"]
    assert "band 80-89" in row["outcome"]


# ---------------------------------------------------------------------------
# bank state and cluster maintenance (CLI surface, issue #2)
# ---------------------------------------------------------------------------

def test_bank_state_reports_the_whole_bank(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    tools.record_evidence(conn, "orphan scratch pain", frequency=3)
    banked = tools.score_candidate(conn, **_candidate())

    parent = tools.score_candidate(
        conn,
        **_candidate(
            title="NotaryReplay: replay for notary sessions",
            one_liner="Recorded notary sessions replayed for dispute evidence.",
            impact=75,
            feasibility=60,
            novelty_level=6,
            morphological_vector=json.dumps(ALT_VECTOR),
        ),
    )
    successor = tools.score_candidate(
        conn,
        **_candidate(
            title="NotaryReplay flat: notary session replay",
            one_liner=(
                "Recorded notary sessions replayed for dispute evidence at "
                "a flat annual fee."
            ),
            impact=75,
            feasibility=80,
            novelty_level=6,
            morphological_vector=json.dumps(ALT_VECTOR),
        ),
        successor_of=parent["discovery_id"],
    )
    tools.archive_rejection(
        conn,
        parent["discovery_id"],
        reason="total gate missed",
        salvaged_core="session replay engine",
    )
    tools.record_market_snapshot(conn, "legal tech spend", '{"trend": "rising"}')

    state = tools.bank_state(conn)
    assert state["discoveries"]["by_verdict"]["banked"] == 2
    assert state["discoveries"]["by_verdict"]["transformed"] == 1
    banked_ids = {item["id"] for item in state["discoveries"]["banked"]}
    assert {banked["discovery_id"], successor["discovery_id"]} <= banked_ids
    assert state["lineages"] == [
        {
            "parent_id": parent["discovery_id"],
            "successor_id": successor["discovery_id"],
            "successor_verdict": "banked",
        }
    ]
    assert state["graveyard"]["total"] == 1
    assert (
        state["graveyard"]["with_salvaged_core"][0]["discovery_id"]
        == parent["discovery_id"]
    )

    labels = {cluster["label"]: cluster for cluster in state["pain_clusters"]["clusters"]}
    assert labels["orphan scratch pain"]["unreferenced"] is True
    assert labels["orphan scratch pain"]["evidence_gate"] == "below_floor"
    assert labels["legal document chaos"]["linked_discoveries"] == 3
    assert labels["legal document chaos"]["unreferenced"] is False

    assert state["market_snapshots"]["total"] == 1
    assert state["market_snapshots"]["latest"]["topic"] == "legal tech spend"
    assert state["ledger"]["entries"] >= 5
    assert state["ledger"]["runs"] >= 1
    assert state["path_balance"]["bank_size"] == 3
    assert state["path_balance"]["paths"]["pain-mining"]["count"] == 3
    assert state["path_balance"]["cap_active"] is False


def test_delete_pain_cluster_guarded_and_ledgered(conn):
    created = tools.record_evidence(
        conn, "SETUP_SANITY_CHECK_scratch", frequency=2, run_id="run-test"
    )
    cluster_id = created["pain_cluster_id"]

    with pytest.raises(ValueError, match="confirm"):
        tools.delete_pain_cluster(conn, cluster_id, confirm=None)
    with pytest.raises(ValueError, match="confirm"):
        tools.delete_pain_cluster(conn, cluster_id, confirm=str(cluster_id + 1))

    result = tools.delete_pain_cluster(
        conn, cluster_id, confirm=str(cluster_id), run_id="run-test"
    )
    assert result["deleted"] is True
    assert result["sightings_removed"] == 2
    remaining = conn.execute(
        "SELECT COUNT(*) AS n FROM pain_clusters WHERE id = ?", (cluster_id,)
    ).fetchone()["n"]
    assert remaining == 0
    ledger = conn.execute(
        "SELECT outcome FROM run_ledger WHERE tool = 'delete_pain_cluster'"
    ).fetchall()
    assert "SETUP_SANITY_CHECK_scratch" in ledger[0]["outcome"]


def test_delete_pain_cluster_refuses_referenced_cluster(conn):
    tools.record_evidence(conn, "legal document chaos", frequency=55)
    banked = tools.score_candidate(conn, **_candidate())
    row = conn.execute(
        "SELECT pain_cluster_id FROM discoveries WHERE id = ?",
        (banked["discovery_id"],),
    ).fetchone()
    with pytest.raises(ValueError, match="backs"):
        tools.delete_pain_cluster(conn, row["pain_cluster_id"], confirm="1")


def test_retire_pain_cluster_blocks_evidence_and_scoring(conn):
    created = tools.record_evidence(conn, "dying pain", frequency=60)
    cluster_id = created["pain_cluster_id"]

    with pytest.raises(ValueError, match="confirm"):
        tools.retire_pain_cluster(conn, cluster_id, confirm="")

    result = tools.retire_pain_cluster(
        conn,
        cluster_id,
        confirm=str(cluster_id),
        reason="merged into another cluster",
    )
    assert result["retired"] is True

    with pytest.raises(ValueError, match="retired"):
        tools.record_evidence(conn, "dying pain", frequency=5)
    with pytest.raises(ValueError, match="retired"):
        tools.score_candidate(conn, **_candidate(pain_label="dying pain"))
    with pytest.raises(ValueError, match="already retired"):
        tools.retire_pain_cluster(conn, cluster_id, confirm=str(cluster_id))

    state = tools.bank_state(conn)
    cluster = next(
        item
        for item in state["pain_clusters"]["clusters"]
        if item["id"] == cluster_id
    )
    assert cluster["status"] == "retired"
    assert state["pain_clusters"]["by_status"]["retired"] == 1
