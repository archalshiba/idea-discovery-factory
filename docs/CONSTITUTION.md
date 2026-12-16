# Factory Constitution (v2, English rendering)

The binding law of the Idea Discovery Factory. Every agent run, every tool
call and every code change must comply. Amendments require a written
proposal, a hostile-court review and an update to the test suite.

## Article 1 - One discovery per run

A run succeeds when exactly one discovery is banked. A run that ends with
zero banked discoveries must end with graveyard knowledge: rejections are
assets, not failures.

## Article 2 - Exploration proposes, code disposes

Agents explore: they search sources, cluster pain, forge candidates and
argue. Code decides: scores, duplicates, diversity, verdicts and writes are
computed by the deterministic core (`server/discovery_bank/`). No agent may
compute a verdict by hand, and no agent may write to the bank except through
the four gate tools.

## Article 3 - The evidence gate

No idea exists without quantified pain. A candidate can only be scored
against a pain cluster, and can only be banked when that cluster holds at
least **50 recorded sightings** (`record_evidence`). Evidence below the
floor yields `needs_evidence`, never a banked row.

## Article 4 - The novelty floor

Novelty is rated on the N0-N6 scale: N0 exists everywhere, N3 new to the
adjacent market, **N4 new to the target market**, N6 paradigm shift. Nothing
below **N4** may be banked.

## Article 5 - The total threshold

The weighted total is fixed: **impact 40%, feasibility 35%, novelty 25%**,
on a 0-100 scale. Banking requires **>= 80**. Weights change only by
constitutional amendment with tests. Score inputs are calibrated against
the written rubric (`docs/scoring-rubric.md`): agents declare their
evidence inputs and anchor bands before every scoring call, and the
declaration is logged to the ledger via `scoring_rationale`.

## Article 6 - No duplicates

A candidate is a near-duplicate when its title plus one-liner has Jaccard
similarity **>= 0.60** with any non-rejected discovery, or when it shares
**>= 3 of the 5 morphological fields** (audience, mechanism, business_model,
channel, moat). Near-duplicates are blocked, not banked.

## Article 7 - Morphological diversity

Once the bank holds 5 or more non-rejected discoveries, no single discovery
path may exceed **40%** of the bank. When a path is saturated, the factory
must explore a different path.

## Article 8 - Surgical transformation

A candidate that fails exactly one gate while its impact is **>= 70** does
not die; it earns surgery. Replace only the failing dimension (novelty ->
mechanism; total -> business_model), keep the audience and the core
insight, and submit the variant through `score_candidate` with
`successor_of` set to the parent's id: the successor is a new, independent
row whose duplicate exemption covers only its own parent. Then archive
the parent with `archive_rejection` plus `salvaged_core`. Parent and
successor never share a row - archiving the parent can never destroy the
successor. Successors of already-dead discoveries must trace to a salvaged
core in the graveyard.

## Article 9 - Independent validation

Before any verdict is written, the validator recomputes every deterministic
number from raw inputs and cross-checks it against the bank's own records.
Any disagreement aborts the write. The redundancy is deliberate defense in
depth against arithmetic bugs, prompt drift and manual database edits.

## Article 10 - The graveyard is an asset

Every rejection is archived with a reason, a killer (which gate killed it)
and an autopsy lesson. Graveyard rows feed future runs; mining them is a
first-class discovery path for improvement, not an apology.

## Article 11 - The ledger sees everything

Every tool call is logged to `run_ledger` with the run id, phase, agent,
tool, estimated tokens in and out, and the outcome. Token economy reports
(`bank_cli.py ledger`) are part of every run's closing report.

## Article 12 - Language policy

The repository and everything inside the bank are **English only**. The
founder receives reports in Arabic outside the repository (chat-delivered
documents); the two artifact classes never mix.

## Article 13 - Runtime scope

Phase A targets opencode CLI exclusively. Adapters for other runtimes
(Claude Code, Codex, Cursor, Antigravity) are roadmap work, not feature
creep; each adapter must preserve this constitution unchanged.
