"""MCP stdio server exposing the four gate tools of the Discovery Bank.

Run from the repository root:
    python3 bank_server.py
or as a module (after `pip install -e ./server`):
    python3 -m discovery_bank.server

The server reads DISCOVERY_BANK_DB as a path override; by default the bank
lives at bank/discovery_bank.db inside the repository checkout.
"""
from __future__ import annotations

import json
from contextlib import contextmanager

from mcp.server.fastmcp import FastMCP

from . import tools
from .db import connect, default_bank_path, init_schema

mcp = FastMCP("discovery-bank")


@contextmanager
def _bank():
    conn = connect(default_bank_path())
    try:
        init_schema(conn)
        yield conn
    finally:
        conn.close()


def _dump(result) -> str:
    return json.dumps(result, ensure_ascii=False, indent=2, default=str)


@mcp.tool()
def record_evidence(
    pain_label: str,
    description: str = "",
    severity: int = 5,
    source_ref: str = "",
    frequency: int = 1,
    run_id: str = "",
    agent: str = "",
) -> str:
    """Tool 1 of 4 - record quantified evidence sightings for a pain cluster.

    Creates or updates the cluster, keeps the highest severity ever seen,
    de-duplicates source references, and reports whether the evidence gate
    (>= 50 sightings) is met. Every candidate idea must trace back to a
    cluster created here.
    """
    with _bank() as conn:
        return _dump(
            tools.record_evidence(
                conn, pain_label, description, severity, source_ref,
                frequency, run_id, agent,
            )
        )


@mcp.tool()
def check_duplicate_idea(title: str, one_liner: str, morphological_vector: str) -> str:
    """Tool 2 of 4 - screen a candidate against the bank before scoring.

    morphological_vector is a JSON object with five fields: audience,
    mechanism, business_model, channel, moat. Flags text similarity >= 0.60
    or >= 3 shared morphological fields with any non-rejected discovery.
    """
    with _bank() as conn:
        return _dump(
            tools.check_duplicate_idea(conn, title, one_liner, morphological_vector)
        )


@mcp.tool()
def score_candidate(
    title: str,
    one_liner: str,
    discovery_path: str,
    pain_label: str,
    target_user: str,
    mechanism: str,
    impact: int,
    feasibility: int,
    novelty_level: int,
    morphological_vector: str,
    run_id: str = "",
    agent: str = "",
    rescore_discovery_id: int = 0,
    successor_of: int = 0,
    scoring_rationale: str = "",
) -> str:
    """Tool 3 of 4 - run the full deterministic gate pipeline.

    discovery_path must be one of: pain-mining, cross-domain-arbitrage,
    trend-convergence, underserved-edge, constraint-flip, dormant-revival.
    Gates: evidence >= 50 cluster sightings, novelty >= N4, weighted total
    >= 80/100 (impact 40%, feasibility 35%, novelty 25%). Returns one of:
    banked, needs_evidence, transform, rejected, blocked_duplicate,
    blocked_path_balance - each with a required next_action.

    rescore_discovery_id updates a PENDING row in place (the
    needs_evidence path). successor_of submits a surgical variant as a NEW
    independent row whose duplicate-screen exemption covers only its own
    parent (the transform path). scoring_rationale carries the rubric
    anchors declared before scoring (docs/scoring-rubric.md) and is logged
    to the run ledger.
    """
    with _bank() as conn:
        return _dump(
            tools.score_candidate(
                conn, title, one_liner, discovery_path, pain_label, target_user,
                mechanism, impact, feasibility, novelty_level,
                morphological_vector, run_id, agent, rescore_discovery_id,
                successor_of, scoring_rationale,
            )
        )


@mcp.tool()
def archive_rejection(
    discovery_id: int,
    reason: str,
    autopsy: str = "",
    salvaged_core: str = "",
    run_id: str = "",
    agent: str = "",
) -> str:
    """Tool 4 of 4 - archive a discovery to the graveyard.

    With salvaged_core the row is marked 'transformed' and the core insight
    is stored for the successor candidate; without it the row is marked
    'rejected'. Every rejection must end with an autopsy lesson.
    """
    with _bank() as conn:
        return _dump(
            tools.archive_rejection(
                conn, discovery_id, reason, autopsy, salvaged_core or None,
                run_id, agent,
            )
        )


def main() -> None:
    conn = connect(default_bank_path())
    try:
        init_schema(conn)
    finally:
        conn.close()
    mcp.run()


if __name__ == "__main__":
    main()
