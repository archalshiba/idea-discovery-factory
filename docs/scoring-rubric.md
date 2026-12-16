# Scoring rubric (v1)

The constitution (article 5) fixes the arithmetic: impact 40%, feasibility
35%, novelty 25%, banking at **>= 80**. What the arithmetic cannot see is
where the raw numbers come from. This rubric anchors every agent-judged
input so scores stay calibrated across runs, comparable between agents, and
hard to nudge over a threshold by feel (the first six banked discoveries
all scored exactly 81; that must not happen again).

## The protocol (binding, enforced by SKILL.md)

1. **State the inputs first.** Before calling `score_candidate`, write down
   the evidence you are leaning on: pain cluster id, sighting count,
   number of distinct sources, and the market snapshot date.
2. **Pick the band, not the number.** Choose the anchor band below for
   each dimension and quote it with a one-line justification. The exact
   number may sit anywhere inside the chosen band. Never choose a band
   after computing what total it produces.
3. **Pass the declaration on.** Submit the same text as
   `scoring_rationale`; the tool stores it verbatim in the run ledger next
   to the verdict, so every score is auditable against the band it
   claimed.

## Impact (0-100)

The breadth and depth of the pain removed, judged from the cluster's own
evidence - never from how exciting the product sounds.

| Band | Anchor |
| --- | --- |
| 90-100 | Systemic pain for a whole profession or industry; cluster >= 500 sightings across >= 5 independent sources; the status quo costs victims days per month or carries legal/financial risk. |
| 80-89 | Severe, recurring pain for an entire segment; cluster >= 200 sightings; workarounds exist but are expensive and hated. |
| 70-79 | Real, recurring pain for a defined segment; cluster >= 100 sightings; tolerated workarounds exist. (70 is also the surgical floor - below it, single-gate failures die.) |
| 60-69 | Intermittent pain or a niche segment; cluster 50-99 sightings (the evidence floor is met, nothing more). |
| 40-59 | Mild annoyance; thin or anecdotal evidence. |
| 0-39 | Cosmetic or speculative; no quantified pain behind it. |

## Feasibility (0-100)

How cheaply and surely a small team can ship a working version.

| Band | Anchor |
| --- | --- |
| 90-100 | Two engineers, <= 4 weeks, public APIs only, no third-party permission; the deterministic core already exists somewhere. |
| 80-89 | <= 8 weeks, or one ordinary external dependency with a fallback path. |
| 70-79 | <= 16 weeks, or one hard integration (payments, app-store policy, hardware) with a plan B. |
| 60-69 | 16-26 weeks, or dependent on a partner's goodwill or an unpublished API. |
| 40-59 | Research-grade uncertainty; a prototype might work. |
| 0-39 | Needs new infrastructure, certification or regulatory approval. |

## Novelty (N0-N6)

How far the mechanism has already spread (constitution, article 4). The
novelty input is the N-level, not a 0-100 number; the scaler maps
N-level * 100 / 6.

| Level | Anchor |
| --- | --- |
| N0 | Exists everywhere; any user can name three vendors. |
| N1 | Standard inside the target market (a crowded category). |
| N2 | Present in the target market but rare, niche or distrusted. |
| N3 | Absent from the target market; established only directly adjacent to it (an import that feels familiar). |
| N4 | **New to the target market** - nothing in the target market ships it; proof exists only in a far domain. (Banking floor.) |
| N5 | New to the target market and to all its adjacencies; a recombination no vendor near this space ships. |
| N6 | Paradigm shift - no market, near or far, has shipped this class of solution. |

## Worked example

Declared in the open, before any tool call:

```text
inputs: cluster 12 (1,840 sightings, 6 sources), snapshot 2026-12-10
impact 86 (band 80-89: whole-segment recurring pain, 1,840 sightings)
feasibility 70 (band 70-79: one hard payments integration, plan B exists)
novelty N4 (new to the target market; proven only in freight logistics)
```

The same text goes in as `scoring_rationale`. The tool then computes
0.40 * 86 + 0.35 * 70 + 0.25 * (4 * 100 / 6) = 75.6 -> **76**, the total
gate fails by 4, and because impact >= 70 and exactly one gate fails, the
verdict is `transform`. Because the declaration happened first and is
ledgered, the verdict - whatever it is - is trustworthy.
