"""The four gate tools of the Discovery Bank, as plain functions.

Design rules (Factory Constitution, docs/CONSTITUTION.md):
- Exploration lives in the calling agent; every decision that is stored in
  the bank is computed here, deterministically, from the bank's own data.
- Every call is logged to run_ledger with estimated token counts, which is
  what makes the token economy measurable.
- Agents never write SQL: tests call these functions directly, production
  callers reach them over MCP through server.py.

The MCP surface is exactly four gate tools: record_evidence,
check_duplicate_idea, score_candidate, archive_rejection. Market snapshots
and ledger reports are archival/reporting utilities (record_market_snapshot,
list_market_snapshots, ledger_report) exposed through bank_cli.py on
purpose; promoting them to MCP tools requires a constitution amendment.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date

from . import diversity, scoring, validator

# The six canonical discovery paths (docs/ARCHITECTURE.md).
VALID_PATHS = (
    "pain-mining",
    "cross-domain-arbitrage",
    "trend-convergence",
    "underserved-edge",
    "constraint-flip",
    "dormant-revival",
)

# How a scoring verdict maps onto the stored verdict vocabulary.
STORED_VERDICT = {
    "banked": "banked",
    "needs_evidence": "pending",
    "transform": "pending",
    "rejected": "rejected",
}


def _log(conn, run_id, phase, agent, tool, outcome, payload) -> None:
    """Append one run_ledger row with estimated token counts."""
    tokens_in = max(
        1, len(json.dumps(payload, ensure_ascii=False, default=str)) // 4
    )
    tokens_out = max(1, len(str(outcome)) // 4)
    conn.execute(
        "INSERT INTO run_ledger "
        "(run_id, phase, agent, tool, tokens_in, tokens_out, outcome) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            str(run_id or "unattributed"),
            phase,
            str(agent or tool),
            tool,
            tokens_in,
            tokens_out,
            str(outcome),
        ),
    )


# ---------------------------------------------------------------------------
# Gate tool 1: record_evidence
# ---------------------------------------------------------------------------

def record_evidence(
    conn,
    pain_label,
    description="",
    severity=5,
    source_ref="",
    frequency=1,
    run_id="",
    agent="",
):
    """Record quantified pain evidence; create or update the cluster.

    Keeps the highest severity ever seen, de-duplicates source references
    and reports whether the evidence gate (>= 50 sightings) is met.
    """
    label = str(pain_label or "").strip()
    if not label:
        raise ValueError("pain_label must not be empty")
    severity = min(10, max(1, int(severity)))
    frequency = max(1, int(frequency))

    row = conn.execute(
        "SELECT id, frequency, severity, source_refs FROM pain_clusters "
        "WHERE label = ?",
        (label,),
    ).fetchone()
    if row is None:
        cursor = conn.execute(
            "INSERT INTO pain_clusters "
            "(label, description, frequency, severity, source_refs) "
            "VALUES (?, ?, ?, ?, ?)",
            (label, str(description or ""), 0, severity, "[]"),
        )
        cluster_id = cursor.lastrowid
        old_frequency = 0
        old_severity = severity
        refs = []
    else:
        cluster_id = row["id"]
        old_frequency = row["frequency"]
        old_severity = row["severity"]
        try:
            refs = json.loads(row["source_refs"] or "[]")
        except json.JSONDecodeError:
            refs = []
        if not isinstance(refs, list):
            refs = []

    ref = str(source_ref or "").strip()
    if ref and ref not in refs:
        refs.append(ref)

    new_frequency = old_frequency + frequency
    new_severity = max(old_severity, severity)
    conn.execute(
        "UPDATE pain_clusters SET frequency = ?, severity = ?, source_refs = ? "
        "WHERE id = ?",
        (new_frequency, new_severity, json.dumps(refs, ensure_ascii=False), cluster_id),
    )
    _log(
        conn,
        run_id,
        "evidence",
        agent,
        "record_evidence",
        f"cluster {cluster_id} +{frequency} sightings -> {new_frequency}",
        {"pain_label": label, "frequency": frequency, "source_ref": ref},
    )
    conn.commit()
    return {
        "pain_cluster_id": cluster_id,
        "label": label,
        "frequency": new_frequency,
        "severity": new_severity,
        "evidence_floor": scoring.EVIDENCE_FLOOR,
        "evidence_gate": (
            "met" if new_frequency >= scoring.EVIDENCE_FLOOR else "below_floor"
        ),
    }


# ---------------------------------------------------------------------------
# Gate tool 2: check_duplicate_idea
# ---------------------------------------------------------------------------

def check_duplicate_idea(conn, title, one_liner, morphological_vector):
    """Screen a candidate against every non-rejected discovery.

    Flags text similarity >= 0.60 (Jaccard over word sets of title plus
    one_liner) or >= 3 shared morphological fields.
    """
    candidate_vector = diversity.normalize_vector(morphological_vector)
    text = f"{title} {one_liner}"

    best = None
    rows = conn.execute(
        "SELECT id, title, one_liner, morphological_vector, verdict "
        "FROM discoveries WHERE verdict <> 'rejected'"
    ).fetchall()
    for row in rows:
        similarity = diversity.text_similarity(
            f"{row['title']} {row['one_liner']}", text
        )
        shared = diversity.shared_fields(row["morphological_vector"], candidate_vector)
        text_hit = similarity >= diversity.TEXT_SIMILARITY_LIMIT
        morphological_hit = len(shared) >= diversity.NEAR_DUPLICATE_SHARED_FIELDS
        if not (text_hit or morphological_hit):
            continue
        kinds = [
            kind
            for kind, hit in (("text", text_hit), ("morphological", morphological_hit))
            if hit
        ]
        entry = {
            "discovery_id": row["id"],
            "title": row["title"],
            "verdict": row["verdict"],
            "similarity": round(similarity, 3),
            "shared_fields": shared,
            "kinds": kinds,
        }
        if (
            best is None
            or entry["similarity"] > best["similarity"]
            or len(entry["shared_fields"]) > len(best["shared_fields"])
        ):
            best = entry

    return {
        "duplicate": best is not None,
        "collision": best,
        "text_similarity_limit": diversity.TEXT_SIMILARITY_LIMIT,
        "shared_fields_limit": diversity.NEAR_DUPLICATE_SHARED_FIELDS,
    }


# ---------------------------------------------------------------------------
# Gate tool 3: score_candidate
# ---------------------------------------------------------------------------

def score_candidate(
    conn,
    title,
    one_liner,
    discovery_path,
    pain_label,
    target_user,
    mechanism,
    impact,
    feasibility,
    novelty_level,
    morphological_vector,
    run_id="",
    agent="",
    rescore_discovery_id=0,
):
    """Run the full deterministic gate pipeline for one candidate.

    Pipeline: duplicate screen -> pain cluster lookup -> weighted total ->
    path balance -> independent validation -> verdict -> write.

    rescore_discovery_id lets a pending row be re-scored in place (for
    example after mining more evidence); it only unlocks when the duplicate
    collision is exactly that pending row.
    """
    title = str(title or "").strip()
    one_liner = str(one_liner or "").strip()
    if not title or not one_liner:
        raise ValueError("title and one_liner are required")
    if discovery_path not in VALID_PATHS:
        raise ValueError(f"discovery_path must be one of {VALID_PATHS}")

    impact = int(impact)
    feasibility = int(feasibility)
    novelty_level = int(novelty_level)
    scoring.assert_scores(impact, feasibility, novelty_level)

    candidate_vector = diversity.normalize_vector(morphological_vector)

    duplicate = check_duplicate_idea(conn, title, one_liner, candidate_vector)
    rescore = False
    if duplicate["duplicate"]:
        colliding_id = duplicate["collision"]["discovery_id"]
        if (
            rescore_discovery_id
            and colliding_id == int(rescore_discovery_id)
            and duplicate["collision"]["verdict"] == "pending"
        ):
            rescore = True
        else:
            _log(
                conn,
                run_id,
                "duplicate_screen",
                agent,
                "score_candidate",
                f"blocked: duplicates discovery {colliding_id}",
                {"title": title},
            )
            conn.commit()
            return {
                "discovery_id": colliding_id,
                "verdict": "blocked_duplicate",
                "duplicate": duplicate,
                "next_action": (
                    "Merge with the colliding discovery or differentiate it. "
                    "If you are re-scoring that pending row, call again with "
                    "rescore_discovery_id set to its id."
                ),
            }

    cluster = conn.execute(
        "SELECT id, frequency FROM pain_clusters WHERE label = ?",
        (str(pain_label or "").strip(),),
    ).fetchone()
    if cluster is None:
        raise ValueError(
            f"pain_label {pain_label!r} has no cluster; every candidate must "
            "trace back to a pain cluster created by record_evidence"
        )
    pain_cluster_id = cluster["id"]
    evidence_count = cluster["frequency"]

    total = scoring.compute_total(impact, feasibility, novelty_level)

    if not rescore:
        existing_paths = [
            row["discovery_path"]
            for row in conn.execute(
                "SELECT discovery_path FROM discoveries WHERE verdict <> 'rejected'"
            ).fetchall()
        ]
        if diversity.path_share_blocked(existing_paths, discovery_path):
            _log(
                conn,
                run_id,
                "score",
                agent,
                "score_candidate",
                f"blocked: path balance for {discovery_path}",
                {"discovery_path": discovery_path},
            )
            conn.commit()
            return {
                "verdict": "blocked_path_balance",
                "discovery_path": discovery_path,
                "max_path_share": diversity.MAX_PATH_SHARE,
                "next_action": (
                    "This path would exceed its share of the bank. Forge the "
                    "next candidate from a different discovery path."
                ),
            }

    check = validator.validate_candidate(
        conn,
        claimed_total=total,
        impact=impact,
        feasibility=feasibility,
        novelty_level=novelty_level,
        evidence_count=evidence_count,
        pain_cluster_id=pain_cluster_id,
    )
    if not check["valid"]:
        raise RuntimeError(
            "independent validation failed: " + "; ".join(check["discrepancies"])
        )

    decision = scoring.verdict(total, novelty_level, evidence_count, impact)
    stored_verdict = STORED_VERDICT[decision]
    vector_json = json.dumps(candidate_vector, ensure_ascii=False)

    payload = (
        title,
        one_liner,
        discovery_path,
        pain_cluster_id,
        str(target_user or "").strip(),
        str(mechanism or "").strip(),
        impact,
        feasibility,
        novelty_level,
        total,
        evidence_count,
        stored_verdict,
        vector_json,
    )
    if rescore:
        conn.execute(
            "UPDATE discoveries SET title = ?, one_liner = ?, discovery_path = ?, "
            "pain_cluster_id = ?, target_user = ?, mechanism = ?, "
            "impact_score = ?, feasibility_score = ?, novelty_level = ?, "
            "total_score = ?, evidence_count = ?, verdict = ?, "
            "morphological_vector = ?, updated_at = datetime('now') "
            "WHERE id = ?",
            payload + (int(rescore_discovery_id),),
        )
        discovery_id = int(rescore_discovery_id)
    else:
        cursor = conn.execute(
            "INSERT INTO discoveries "
            "(title, one_liner, discovery_path, pain_cluster_id, target_user, "
            "mechanism, impact_score, feasibility_score, novelty_level, "
            "total_score, evidence_count, verdict, morphological_vector) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            payload,
        )
        discovery_id = cursor.lastrowid

    if decision == scoring.VERDICT_REJECTED:
        reason = "+".join(scoring.failed_gates(total, novelty_level, evidence_count))
        conn.execute(
            "INSERT INTO graveyard (discovery_id, reason, autopsy, killed_by) "
            "VALUES (?, ?, ?, ?)",
            (
                discovery_id,
                reason,
                f"auto: failed gates {reason}",
                "score_candidate",
            ),
        )

    _log(
        conn,
        run_id,
        "score",
        agent,
        "score_candidate",
        f"discovery {discovery_id} -> {decision} (total {total})",
        {"title": title, "impact": impact, "feasibility": feasibility,
         "novelty_level": novelty_level, "rescore": rescore},
    )
    conn.commit()
    return {
        "discovery_id": discovery_id,
        "verdict": decision,
        "stored_verdict": stored_verdict,
        "total_score": total,
        "impact": impact,
        "feasibility": feasibility,
        "novelty_level": novelty_level,
        "evidence_count": evidence_count,
        "pain_cluster_id": pain_cluster_id,
        "failed_gates": scoring.failed_gates(total, novelty_level, evidence_count),
        "thresholds": {
            "total_floor": scoring.TOTAL_FLOOR,
            "novelty_floor": scoring.NOVELTY_FLOOR,
            "evidence_floor": scoring.EVIDENCE_FLOOR,
        },
        "weights": scoring.WEIGHTS,
        "next_action": scoring.NEXT_ACTIONS[decision],
        "transform_directive": scoring.TRANSFORM_DIRECTIVES.get(decision),
    }


# ---------------------------------------------------------------------------
# Gate tool 4: archive_rejection
# ---------------------------------------------------------------------------

def archive_rejection(
    conn,
    discovery_id,
    reason,
    autopsy="",
    salvaged_core=None,
    run_id="",
    agent="",
):
    """Archive a discovery to the graveyard, optionally salvaging its core.

    With salvaged_core the original row is marked 'transformed' (it did not
    die, it evolved) and the salvage note is stored for the successor
    candidate; without it the row is marked 'rejected'.
    """
    discovery_id = int(discovery_id)
    row = conn.execute(
        "SELECT id, title, verdict FROM discoveries WHERE id = ?",
        (discovery_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"discovery {discovery_id} does not exist")

    reason = str(reason or "").strip()
    if not reason:
        raise ValueError("reason is required")

    salvaged = str(salvaged_core).strip() if salvaged_core else None
    new_verdict = "transformed" if salvaged else "rejected"

    existing = conn.execute(
        "SELECT id FROM graveyard WHERE discovery_id = ?", (discovery_id,)
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE graveyard SET reason = ?, autopsy = ?, killed_by = ?, "
            "salvaged_core = ? WHERE discovery_id = ?",
            (reason, str(autopsy or ""), "archive_rejection", salvaged, discovery_id),
        )
    else:
        conn.execute(
            "INSERT INTO graveyard "
            "(discovery_id, reason, autopsy, killed_by, salvaged_core) "
            "VALUES (?, ?, ?, ?, ?)",
            (discovery_id, reason, str(autopsy or ""), "archive_rejection", salvaged),
        )
    conn.execute(
        "UPDATE discoveries SET verdict = ?, updated_at = datetime('now') "
        "WHERE id = ?",
        (new_verdict, discovery_id),
    )
    _log(
        conn,
        run_id,
        "graveyard",
        agent,
        "archive_rejection",
        f"discovery {discovery_id} -> {new_verdict}",
        {"discovery_id": discovery_id, "reason": reason},
    )
    conn.commit()
    if salvaged:
        next_action = (
            "Forge the successor candidate now: keep the salvaged core, "
            "replace only the failing dimension, submit via score_candidate."
        )
    else:
        next_action = (
            "Record the autopsy lesson in the graveyard row and move on; "
            "graveyard knowledge feeds future runs."
        )
    return {
        "discovery_id": discovery_id,
        "verdict": new_verdict,
        "reason": reason,
        "salvaged_core": salvaged,
        "next_action": next_action,
    }


# ---------------------------------------------------------------------------
# Archival / reporting utilities (CLI surface, not MCP gate tools)
# ---------------------------------------------------------------------------

def record_market_snapshot(
    conn, topic, payload, snapshot_date=None, run_id="", agent=""
):
    """Freeze a market context snapshot as validated JSON."""
    topic = str(topic or "").strip()
    if not topic:
        raise ValueError("topic must not be empty")
    if isinstance(payload, (dict, list)):
        payload_text = json.dumps(payload, ensure_ascii=False)
    else:
        payload_text = str(payload)
        json.loads(payload_text)  # raises ValueError on invalid JSON
    snap_date = str(snapshot_date or date.today().isoformat())
    cursor = conn.execute(
        "INSERT INTO market_snapshots (topic, snapshot_date, payload) "
        "VALUES (?, ?, ?)",
        (topic, snap_date, payload_text),
    )
    _log(
        conn,
        run_id,
        "snapshot",
        agent,
        "record_market_snapshot",
        f"snapshot {cursor.lastrowid} topic {topic}",
        {"topic": topic},
    )
    conn.commit()
    return {
        "snapshot_id": cursor.lastrowid,
        "topic": topic,
        "snapshot_date": snap_date,
    }


def list_market_snapshots(conn, topic=None, limit=50):
    """List stored market snapshots (newest first, without payloads)."""
    limit = max(1, min(500, int(limit)))
    if topic:
        rows = conn.execute(
            "SELECT id, topic, snapshot_date, created_at FROM market_snapshots "
            "WHERE topic = ? ORDER BY id DESC LIMIT ?",
            (str(topic), limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, topic, snapshot_date, created_at FROM market_snapshots "
            "ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return {
        "snapshots": [
            {key: row[key] for key in row.keys()} for row in rows
        ]
    }


def ledger_report(conn, group_by="run_id"):
    """Token economy report: calls and estimated tokens per bucket."""
    allowed = {"run_id", "phase", "agent", "tool"}
    if group_by not in allowed:
        raise ValueError(f"group_by must be one of {sorted(allowed)}")
    rows = conn.execute(
        f"SELECT {group_by} AS bucket, COUNT(*) AS calls, "
        f"SUM(tokens_in) AS tokens_in, SUM(tokens_out) AS tokens_out, "
        f"SUM(tokens_in + tokens_out) AS tokens_total "
        f"FROM run_ledger GROUP BY {group_by} ORDER BY tokens_total DESC"
    ).fetchall()
    return {
        "group_by": group_by,
        "entries": [{key: row[key] for key in row.keys()} for row in rows],
    }
