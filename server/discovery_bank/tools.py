"""The four gate tools of the Discovery Bank, as plain functions.

Design rules (Factory Constitution, docs/CONSTITUTION.md):
- Exploration lives in the calling agent; every decision that is stored in
  the bank is computed here, deterministically, from the bank's own data.
- Every call is logged to run_ledger with estimated token counts, which is
  what makes the token economy measurable.
- Agents never write SQL: tests call these functions directly, production
  callers reach them over MCP through server.py.

The MCP surface is exactly four gate tools: record_evidence,
check_duplicate_idea, score_candidate, archive_rejection. Market snapshots,
bank state, ledger reports and pain-cluster maintenance are utilities
(record_market_snapshot, list_market_snapshots, ledger_report, bank_state,
delete_pain_cluster, retire_pain_cluster) exposed through bank_cli.py on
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
        "SELECT id, frequency, severity, status, source_refs FROM pain_clusters "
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
        if row["status"] != "active":
            raise ValueError(
                f"pain cluster {row['id']} ({label!r}) is retired; record "
                "this evidence under a fresh, accurately-labeled cluster"
            )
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

def _find_collisions(conn, title, one_liner, candidate_vector):
    """All near-duplicate collisions between a candidate and the bank.

    A collision is text similarity >= 0.60 (Jaccard over word sets of
    title plus one_liner) or >= 3 shared morphological fields with any
    non-rejected discovery.
    """
    text = f"{title} {one_liner}"
    collisions = []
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
        collisions.append(
            {
                "discovery_id": row["id"],
                "title": row["title"],
                "verdict": row["verdict"],
                "similarity": round(similarity, 3),
                "shared_fields": shared,
                "kinds": kinds,
            }
        )
    return collisions


def _best_collision(collisions):
    """The strongest collision by similarity, then by shared field count."""
    best = None
    for entry in collisions:
        if (
            best is None
            or entry["similarity"] > best["similarity"]
            or len(entry["shared_fields"]) > len(best["shared_fields"])
        ):
            best = entry
    return best


def check_duplicate_idea(conn, title, one_liner, morphological_vector):
    """Screen a candidate against every non-rejected discovery.

    Flags text similarity >= 0.60 (Jaccard over word sets of title plus
    one_liner) or >= 3 shared morphological fields. Returns the strongest
    collision plus the full collision list.
    """
    candidate_vector = diversity.normalize_vector(morphological_vector)
    collisions = _find_collisions(conn, title, one_liner, candidate_vector)
    best = _best_collision(collisions)
    return {
        "duplicate": best is not None,
        "collision": best,
        "collisions": collisions,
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
    successor_of=0,
    scoring_rationale="",
):
    """Run the full deterministic gate pipeline for one candidate.

    Pipeline: duplicate screen -> pain cluster lookup -> weighted total ->
    path balance -> independent validation -> verdict -> write.

    rescore_discovery_id updates a PENDING row in place (the
    needs_evidence path): the target must exist, must be pending, and the
    candidate must collide with no other discovery.

    successor_of submits a surgical variant as a NEW, independent row
    whose parent is the named discovery (the transform path). The variant
    is exempt from the duplicate screen against its own parent only; any
    other collision still blocks. The parent must be pending, or carry a
    salvaged core in the graveyard.

    scoring_rationale records the rubric anchors declared before scoring
    (docs/scoring-rubric.md) and is written to the run ledger.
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

    rationale = str(scoring_rationale or "").strip()
    rescore_id = int(rescore_discovery_id or 0)
    successor_id = int(successor_of or 0)
    if rescore_id and successor_id:
        raise ValueError(
            "rescore_discovery_id and successor_of are mutually exclusive: "
            "rescore updates a pending row in place, successor_of inserts a "
            "new variant row"
        )

    if rescore_id:
        target = conn.execute(
            "SELECT id, verdict FROM discoveries WHERE id = ?", (rescore_id,)
        ).fetchone()
        if target is None:
            raise ValueError(
                f"rescore target discovery {rescore_id} does not exist"
            )
        if target["verdict"] != "pending":
            raise ValueError(
                f"only pending rows can be rescored in place; discovery "
                f"{rescore_id} is '{target['verdict']}' (use successor_of "
                "for variants of a dead or banked idea)"
            )

    if successor_id:
        parent = conn.execute(
            "SELECT id, verdict FROM discoveries WHERE id = ?", (successor_id,)
        ).fetchone()
        if parent is None:
            raise ValueError(
                f"successor parent discovery {successor_id} does not exist"
            )
        if parent["verdict"] == "banked":
            raise ValueError(
                f"discovery {successor_id} is banked; a banked discovery "
                "cannot have a successor - differentiate the candidate "
                "instead"
            )
        if parent["verdict"] != "pending":
            grave = conn.execute(
                "SELECT salvaged_core FROM graveyard WHERE discovery_id = ?",
                (successor_id,),
            ).fetchone()
            if grave is None or not str(grave["salvaged_core"] or "").strip():
                raise ValueError(
                    f"parent discovery {successor_id} has no salvaged core "
                    "in the graveyard; successors of dead discoveries must "
                    "trace to a salvaged core"
                )

    candidate_vector = diversity.normalize_vector(morphological_vector)

    collisions = _find_collisions(conn, title, one_liner, candidate_vector)
    if rescore_id:
        exempt = rescore_id
    elif successor_id:
        exempt = successor_id
    else:
        exempt = 0
    others = [entry for entry in collisions if entry["discovery_id"] != exempt]
    if others:
        best = _best_collision(others)
        _log(
            conn,
            run_id,
            "duplicate_screen",
            agent,
            "score_candidate",
            f"blocked: duplicates discovery {best['discovery_id']}",
            {"title": title},
        )
        conn.commit()
        next_action = (
            "Merge with the colliding discovery or differentiate it. "
            "If you are re-scoring that pending row, call again with "
            "rescore_discovery_id set to its id."
        )
        if successor_id:
            next_action += (
                " Note: a successor (successor_of) is exempt from the "
                "duplicate screen against its own parent only; this "
                "collision is a different discovery."
            )
        return {
            "discovery_id": best["discovery_id"],
            "verdict": "blocked_duplicate",
            "duplicate": {
                "duplicate": True,
                "collision": best,
                "collisions": others,
                "text_similarity_limit": diversity.TEXT_SIMILARITY_LIMIT,
                "shared_fields_limit": diversity.NEAR_DUPLICATE_SHARED_FIELDS,
            },
            "next_action": next_action,
        }

    cluster = conn.execute(
        "SELECT id, frequency, status FROM pain_clusters WHERE label = ?",
        (str(pain_label or "").strip(),),
    ).fetchone()
    if cluster is None:
        raise ValueError(
            f"pain_label {pain_label!r} has no cluster; every candidate must "
            "trace back to a pain cluster created by record_evidence"
        )
    if cluster["status"] != "active":
        raise ValueError(
            f"pain cluster {cluster['id']} ({pain_label!r}) is retired; "
            "candidates must trace to active evidence"
        )
    pain_cluster_id = cluster["id"]
    evidence_count = cluster["frequency"]

    total = scoring.compute_total(impact, feasibility, novelty_level)

    if not rescore_id:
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
    if rescore_id:
        conn.execute(
            "UPDATE discoveries SET title = ?, one_liner = ?, discovery_path = ?, "
            "pain_cluster_id = ?, target_user = ?, mechanism = ?, "
            "impact_score = ?, feasibility_score = ?, novelty_level = ?, "
            "total_score = ?, evidence_count = ?, verdict = ?, "
            "morphological_vector = ?, updated_at = datetime('now') "
            "WHERE id = ?",
            payload + (rescore_id,),
        )
        discovery_id = rescore_id
    else:
        cursor = conn.execute(
            "INSERT INTO discoveries "
            "(title, one_liner, discovery_path, pain_cluster_id, target_user, "
            "mechanism, impact_score, feasibility_score, novelty_level, "
            "total_score, evidence_count, verdict, morphological_vector, "
            "successor_of) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            payload + (successor_id or None,),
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

    outcome = f"discovery {discovery_id} -> {decision} (total {total})"
    if rationale:
        outcome += f" | rubric: {rationale}"
    _log(
        conn,
        run_id,
        "score",
        agent,
        "score_candidate",
        outcome,
        {"title": title, "impact": impact, "feasibility": feasibility,
         "novelty_level": novelty_level, "rescore": bool(rescore_id),
         "successor_of": successor_id or None},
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
        "successor_of": successor_id or None,
        "scoring_rationale": rationale or None,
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
    candidate; without it the row is marked 'rejected'. A successor is a
    separate row (successor_of) and is never touched here. The returned
    next_action is always terminal: it never asks the caller to forge or
    resubmit anything.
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
    successor = conn.execute(
        "SELECT id, verdict FROM discoveries WHERE successor_of = ? "
        "ORDER BY id LIMIT 1",
        (discovery_id,),
    ).fetchone()
    conn.commit()
    if salvaged and successor is not None:
        next_action = (
            f"Transformation recorded: the successor is discovery "
            f"{successor['id']} (verdict '{successor['verdict']}'), an "
            "independent row that keeps its own verdict. Nothing further is "
            "required on the parent. Close the run with "
            "`python3 bank_cli.py ledger --by phase`."
        )
    elif salvaged:
        next_action = (
            f"Salvaged core recorded in the graveyard. If a successor is "
            f"ever forged from it, submit it with successor_of = "
            f"{discovery_id} in a future run; nothing is required now. "
            "Close the run with `python3 bank_cli.py ledger --by phase`."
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
        "successor_id": successor["id"] if successor else None,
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


# ---------------------------------------------------------------------------
# Bank state and pain-cluster maintenance (CLI surface, read-only or guarded)
# ---------------------------------------------------------------------------

def bank_state(conn):
    """Read-only state of the whole bank (never writes).

    One JSON-serializable snapshot: discovery counts by verdict, the banked
    list, successor lineages, graveyard summary with salvaged cores, pain
    clusters (with an unreferenced flag that surfaces setup/scratch
    residue), market snapshots, ledger totals and the path-balance view.
    """
    by_verdict = {
        verdict: 0
        for verdict in ("pending", "banked", "rejected", "transformed")
    }
    for row in conn.execute(
        "SELECT verdict, COUNT(*) AS n FROM discoveries GROUP BY verdict"
    ).fetchall():
        by_verdict[row["verdict"]] = row["n"]

    banked = [
        {
            "id": row["id"],
            "title": row["title"],
            "discovery_path": row["discovery_path"],
            "total_score": row["total_score"],
            "evidence_count": row["evidence_count"],
            "successor_of": row["successor_of"],
        }
        for row in conn.execute(
            "SELECT id, title, discovery_path, total_score, evidence_count, "
            "successor_of FROM discoveries WHERE verdict = 'banked' ORDER BY id"
        ).fetchall()
    ]

    lineages = [
        {
            "parent_id": row["successor_of"],
            "successor_id": row["id"],
            "successor_verdict": row["verdict"],
        }
        for row in conn.execute(
            "SELECT id, successor_of, verdict FROM discoveries "
            "WHERE successor_of IS NOT NULL ORDER BY id"
        ).fetchall()
    ]

    grave_rows = conn.execute(
        "SELECT discovery_id, reason, salvaged_core FROM graveyard ORDER BY id"
    ).fetchall()
    graveyard = {
        "total": len(grave_rows),
        "with_salvaged_core": [
            {
                "discovery_id": row["discovery_id"],
                "salvaged_core": row["salvaged_core"],
            }
            for row in grave_rows
            if str(row["salvaged_core"] or "").strip()
        ],
    }

    clusters = []
    for row in conn.execute(
        "SELECT p.id, p.label, p.frequency, p.severity, p.status, "
        "COUNT(d.id) AS linked_discoveries "
        "FROM pain_clusters p LEFT JOIN discoveries d "
        "ON d.pain_cluster_id = p.id "
        "GROUP BY p.id ORDER BY p.id"
    ).fetchall():
        clusters.append(
            {
                "id": row["id"],
                "label": row["label"],
                "frequency": row["frequency"],
                "severity": row["severity"],
                "status": row["status"],
                "evidence_gate": (
                    "met"
                    if row["frequency"] >= scoring.EVIDENCE_FLOOR
                    else "below_floor"
                ),
                "linked_discoveries": row["linked_discoveries"],
                "unreferenced": row["linked_discoveries"] == 0,
            }
        )
    by_status = {}
    for cluster in clusters:
        by_status[cluster["status"]] = by_status.get(cluster["status"], 0) + 1

    snapshot_count = conn.execute(
        "SELECT COUNT(*) AS n FROM market_snapshots"
    ).fetchone()["n"]
    latest = conn.execute(
        "SELECT id, topic, snapshot_date FROM market_snapshots "
        "ORDER BY id DESC LIMIT 1"
    ).fetchone()

    ledger_row = conn.execute(
        "SELECT COUNT(*) AS entries, COUNT(DISTINCT run_id) AS runs, "
        "SUM(tokens_in + tokens_out) AS tokens_total FROM run_ledger"
    ).fetchone()

    path_rows = conn.execute(
        "SELECT discovery_path, COUNT(*) AS n FROM discoveries "
        "WHERE verdict <> 'rejected' GROUP BY discovery_path ORDER BY n DESC"
    ).fetchall()
    bank_size = sum(row["n"] for row in path_rows)
    paths = {
        row["discovery_path"]: {
            "count": row["n"],
            "share": round(row["n"] / bank_size, 3) if bank_size else 0.0,
        }
        for row in path_rows
    }

    return {
        "discoveries": {
            "total": sum(by_verdict.values()),
            "by_verdict": by_verdict,
            "banked": banked,
        },
        "lineages": lineages,
        "graveyard": graveyard,
        "pain_clusters": {
            "total": len(clusters),
            "by_status": by_status,
            "clusters": clusters,
        },
        "market_snapshots": {
            "total": snapshot_count,
            "latest": (
                {key: latest[key] for key in latest.keys()} if latest else None
            ),
        },
        "ledger": {
            "entries": ledger_row["entries"],
            "runs": ledger_row["runs"],
            "tokens_total": ledger_row["tokens_total"] or 0,
        },
        "path_balance": {
            "bank_size": bank_size,
            "paths": paths,
            "max_path_share": diversity.MAX_PATH_SHARE,
            "cap_active": bank_size >= diversity.MIN_BANK_FOR_PATH_CAP,
        },
    }


def _confirm_cluster_id(cluster_id, confirm) -> None:
    """Refuse destructive cluster maintenance without a typed confirmation."""
    if str(confirm).strip() != str(int(cluster_id)):
        raise ValueError(
            f"refusing to touch cluster {cluster_id}: pass --confirm "
            f"{cluster_id} to acknowledge the change"
        )


def delete_pain_cluster(conn, cluster_id, confirm, run_id="", agent=""):
    """Hard-delete an unreferenced pain cluster (setup/scratch residue).

    Guards: the id must be re-typed in `confirm`, and no discovery row may
    reference the cluster. The label and sighting count stay in the ledger
    entry, so the deletion remains auditable after the row is gone.
    """
    cluster_id = int(cluster_id)
    _confirm_cluster_id(cluster_id, confirm)
    row = conn.execute(
        "SELECT label, frequency FROM pain_clusters WHERE id = ?",
        (cluster_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"pain cluster {cluster_id} does not exist")
    linked = conn.execute(
        "SELECT COUNT(*) AS n FROM discoveries WHERE pain_cluster_id = ?",
        (cluster_id,),
    ).fetchone()["n"]
    if linked:
        raise ValueError(
            f"pain cluster {cluster_id} ({row['label']!r}) backs {linked} "
            "discovery row(s) and cannot be deleted; retire it instead if "
            "it must leave the active pool"
        )
    conn.execute("DELETE FROM pain_clusters WHERE id = ?", (cluster_id,))
    _log(
        conn,
        run_id,
        "maintenance",
        agent,
        "delete_pain_cluster",
        f"cluster {cluster_id} ({row['label']}) deleted; "
        f"{row['frequency']} sightings removed",
        {"cluster_id": cluster_id, "label": row["label"]},
    )
    conn.commit()
    return {
        "deleted": True,
        "cluster_id": cluster_id,
        "label": row["label"],
        "sightings_removed": row["frequency"],
    }


def retire_pain_cluster(
    conn, cluster_id, confirm, reason="", run_id="", agent=""
):
    """Retire a pain cluster: it stays in the bank but stops backing evidence.

    Retired clusters refuse record_evidence and score_candidate and are
    excluded from the active pool in bank state; the row itself and its
    history are preserved.
    """
    cluster_id = int(cluster_id)
    _confirm_cluster_id(cluster_id, confirm)
    row = conn.execute(
        "SELECT label, status FROM pain_clusters WHERE id = ?",
        (cluster_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"pain cluster {cluster_id} does not exist")
    if row["status"] != "active":
        raise ValueError(f"pain cluster {cluster_id} is already retired")
    conn.execute(
        "UPDATE pain_clusters SET status = 'retired' WHERE id = ?",
        (cluster_id,),
    )
    _log(
        conn,
        run_id,
        "maintenance",
        agent,
        "retire_pain_cluster",
        f"cluster {cluster_id} ({row['label']}) retired"
        + (f": {reason}" if reason else ""),
        {"cluster_id": cluster_id, "reason": reason},
    )
    conn.commit()
    return {
        "retired": True,
        "cluster_id": cluster_id,
        "label": row["label"],
    }
