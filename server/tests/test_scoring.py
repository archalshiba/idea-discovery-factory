"""Pure arithmetic tests for the constitutional gates."""
from __future__ import annotations

import pytest

from discovery_bank import scoring


def test_novelty_scaled_bounds():
    assert scoring.novelty_scaled(0) == 0.0
    assert scoring.novelty_scaled(6) == 100.0
    assert scoring.novelty_scaled(3) == 50.0


def test_total_perfect_scores():
    assert scoring.compute_total(100, 100, 6) == 100


def test_total_weighted_formula():
    # 0.40*80 + 0.35*70 + 0.25*(4*100/6) = 32 + 24.5 + 16.667 = 73.167 -> 73
    assert scoring.compute_total(80, 70, 4) == 73


def test_total_high_novelty_candidate():
    # 0.40*85 + 0.35*80 + 0.25*(5*100/6) = 34 + 28 + 20.833 = 82.833 -> 83
    assert scoring.compute_total(85, 80, 5) == 83


def test_failed_gates_all_pass():
    assert scoring.failed_gates(total=83, novelty_level=5, evidence_count=50) == []


def test_failed_gates_each_dimension():
    assert scoring.failed_gates(83, 5, 49) == ["evidence"]
    assert scoring.failed_gates(83, 3, 50) == ["novelty"]
    assert scoring.failed_gates(79, 5, 50) == ["total"]
    assert scoring.failed_gates(46, 2, 50) == ["novelty", "total"]
    assert scoring.failed_gates(40, 2, 10) == ["evidence", "novelty", "total"]


def test_verdict_banked():
    assert scoring.verdict(83, 5, 50, impact=85) == scoring.VERDICT_BANKED


def test_verdict_needs_evidence_single_failure():
    assert scoring.verdict(83, 5, 30, impact=85) == scoring.VERDICT_NEEDS_EVIDENCE


def test_verdict_transform_when_single_gate_and_strong_impact():
    # Only the total gate fails, impact >= 70 -> surgical transformation.
    total = scoring.compute_total(75, 60, 6)  # 30 + 21 + 25 = 76 < 80
    assert total == 76
    assert scoring.verdict(total, 6, 50, impact=75) == scoring.VERDICT_TRANSFORM


def test_verdict_rejected_when_single_gate_but_weak_impact():
    # Only novelty fails, but impact < 70 -> straight to the graveyard.
    assert scoring.verdict(85, 3, 50, impact=60) == scoring.VERDICT_REJECTED


def test_verdict_rejected_on_two_failures_even_with_strong_impact():
    assert scoring.verdict(46, 2, 50, impact=90) == scoring.VERDICT_REJECTED


def test_assert_scores_rejects_out_of_range():
    with pytest.raises(ValueError):
        scoring.assert_scores(101, 50, 4)
    with pytest.raises(ValueError):
        scoring.assert_scores(50, -1, 4)
    with pytest.raises(ValueError):
        scoring.assert_scores(50, 50, 7)
    scoring.assert_scores(0, 0, 0)
    scoring.assert_scores(100, 100, 6)
