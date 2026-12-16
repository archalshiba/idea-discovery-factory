"""Deterministic scoring gates for the Idea Discovery Factory.

Everything in this module is pure computation: no LLM, no prompts, no I/O.
This is the deterministic half of the exploration / computation separation
mandated by the factory constitution (docs/CONSTITUTION.md, article 2).
"""
from __future__ import annotations

# Constitutional constants (docs/CONSTITUTION.md, articles 3-5).
NOVELTY_MIN = 0
NOVELTY_MAX = 6
NOVELTY_FLOOR = 4          # N4: minimum novelty level for banking
TOTAL_FLOOR = 80           # out of 100
EVIDENCE_FLOOR = 50        # quantified sightings required in one pain cluster

WEIGHT_IMPACT = 0.40
WEIGHT_FEASIBILITY = 0.35
WEIGHT_NOVELTY = 0.25
WEIGHTS = {
    "impact": WEIGHT_IMPACT,
    "feasibility": WEIGHT_FEASIBILITY,
    "novelty": WEIGHT_NOVELTY,
}

# Surgical transformation is earned, not given: only strong-impact ideas
# with exactly one failing dimension qualify (constitution, article 8).
SURGICAL_IMPACT_FLOOR = 70

VERDICT_BANKED = "banked"
VERDICT_NEEDS_EVIDENCE = "needs_evidence"
VERDICT_TRANSFORM = "transform"
VERDICT_REJECTED = "rejected"

TRANSFORM_DIRECTIVES = {
    VERDICT_TRANSFORM: (
        "Failing gate -> dimension to replace: novelty -> 'mechanism', "
        "total -> 'business_model'. Keep audience and the core insight fixed."
    )
}

NEXT_ACTIONS = {
    VERDICT_BANKED: (
        "Stop the run and report the banked discovery. The run is complete."
    ),
    VERDICT_NEEDS_EVIDENCE: (
        "Mine more quantified sightings for the linked pain cluster with "
        "record_evidence, then rescore this candidate with rescore_discovery_id."
    ),
    VERDICT_TRANSFORM: (
        "Do not discard. Surgically replace only the failing dimension, keep "
        "the core insight, submit the variant via score_candidate with "
        "successor_of set to this row's id, then archive the parent with "
        "archive_rejection and salvaged_core."
    ),
    VERDICT_REJECTED: (
        "Archiving is automatic. Write the autopsy lesson and move to the "
        "next candidate."
    ),
}


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def assert_scores(impact: int, feasibility: int, novelty_level: int) -> None:
    """Validate raw score inputs; raise ValueError on any out-of-range value."""
    checks = (
        ("impact", impact, 0, 100),
        ("feasibility", feasibility, 0, 100),
        ("novelty_level", novelty_level, NOVELTY_MIN, NOVELTY_MAX),
    )
    for name, value, low, high in checks:
        if not isinstance(value, int) or not low <= value <= high:
            raise ValueError(
                f"{name} must be an integer between {low} and {high}, got {value!r}"
            )


def novelty_scaled(level: int) -> float:
    """Map the N0-N6 novelty scale onto 0-100."""
    level = clamp(int(level), NOVELTY_MIN, NOVELTY_MAX)
    return level * 100.0 / NOVELTY_MAX


def compute_total(impact: int, feasibility: int, novelty_level: int) -> int:
    """Weighted total: impact 40% + feasibility 35% + novelty 25% (0-100)."""
    impact = clamp(int(impact), 0, 100)
    feasibility = clamp(int(feasibility), 0, 100)
    total = (
        WEIGHT_IMPACT * impact
        + WEIGHT_FEASIBILITY * feasibility
        + WEIGHT_NOVELTY * novelty_scaled(novelty_level)
    )
    return int(round(total))


def failed_gates(total: int, novelty_level: int, evidence_count: int) -> list:
    """Return the list of constitutional gates the candidate fails."""
    failures = []
    if evidence_count < EVIDENCE_FLOOR:
        failures.append("evidence")
    if novelty_level < NOVELTY_FLOOR:
        failures.append("novelty")
    if total < TOTAL_FLOOR:
        failures.append("total")
    return failures


def verdict(total: int, novelty_level: int, evidence_count: int, impact: int) -> str:
    """Map gate results to the verdict vocabulary.

    - no failures                     -> banked
    - only evidence fails             -> needs_evidence (pending, not dead)
    - exactly one failure, impact>=70 -> transform (surgical candidate)
    - anything else                   -> rejected (graveyard)
    """
    failures = failed_gates(total, novelty_level, evidence_count)
    if not failures:
        return VERDICT_BANKED
    if failures == ["evidence"]:
        return VERDICT_NEEDS_EVIDENCE
    if len(failures) == 1 and impact >= SURGICAL_IMPACT_FLOOR:
        return VERDICT_TRANSFORM
    return VERDICT_REJECTED
