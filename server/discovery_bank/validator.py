"""Independent machine validation - the second, code-only opinion.

The constitution (article 9) forbids banking a discovery on an agent's
claim alone. Before any verdict is written, this module recomputes every
deterministic number from the raw inputs and cross-checks it against the
bank's own records. Any disagreement aborts the write. The redundancy is
deliberate: it is defense in depth against arithmetic bugs, prompt drift
and manual database edits.
"""
from __future__ import annotations

from . import scoring


def validate_candidate(
    conn,
    *,
    claimed_total: int,
    impact: int,
    feasibility: int,
    novelty_level: int,
    evidence_count: int,
    pain_cluster_id,
) -> dict:
    """Recompute the deterministic numbers and compare with the claims.

    Returns {"valid": bool, "discrepancies": [str, ...]}.
    """
    discrepancies = []

    recomputed_total = scoring.compute_total(impact, feasibility, novelty_level)
    if recomputed_total != int(claimed_total):
        discrepancies.append(
            f"total_score: claimed {claimed_total}, recomputed {recomputed_total}"
        )

    if pain_cluster_id is None:
        discrepancies.append(
            "pain_cluster: no linked cluster; every idea must trace back to a "
            "cluster created by record_evidence"
        )
    else:
        row = conn.execute(
            "SELECT frequency FROM pain_clusters WHERE id = ?",
            (int(pain_cluster_id),),
        ).fetchone()
        if row is None:
            discrepancies.append(f"pain_cluster: id {pain_cluster_id} not found")
        elif int(row["frequency"]) != int(evidence_count):
            discrepancies.append(
                f"evidence_count: claimed {evidence_count}, "
                f"cluster holds {row['frequency']}"
            )

    return {"valid": not discrepancies, "discrepancies": discrepancies}
