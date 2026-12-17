# Roadmap

Phase A is delivered, field-verified, and closed: twelve full discovery
cycles ran against the factory between 2026-12-15 and 2026-12-17. The
post-run review of cycles 1-7 became v0.2.0 (issue #2, PR #3), verified
on the live bank on 2026-12-16; cycle 8 re-forged the PromiseLedger
salvaged core as the independent successor discovery 8 (via
`successor_of`), and cycles 9-12 completed the bank to its designed
stop - the scoring machine's terminal order fired at cycle 12 ("Stop
the run and report the banked discovery. The run is complete."). The
verified closing state of the live bank is recorded in
`docs/BANK-STATE.md`. Phases B-D remain deliberate commitments, not
features.

## Phase A - opencode CLI runtime (delivered, v0.1.0 -> v0.2.0, closed at cycle 12)

- Deterministic core + five-table SQLite bank, 67 passing tests, CI on
  Python 3.10 and 3.12
- FastMCP stdio server with exactly four gate tools, registered via
  `opencode.json`
- `SKILL.md` run protocol, `AGENTS.md` contribution rules, full docs
  (architecture, constitution, scoring rubric, this file)
- Dependency policy: `mcp` pinned to `>=1.2.0,<2` (mcp 2.x renamed
  `FastMCP` to `MCPServer`); migrating to the 2.x SDK is queued behind
  runtime compatibility checks
- v0.2.0 hardening (from the 7-cycle review): independent successor rows
  (`successor_of`), terminal archive `next_action`, anchored scoring
  rubric with ledgered rationale, `bank_cli.py state`, guarded cluster
  delete/retire, automatic legacy-bank migration
- Field record at close: 12 discoveries (11 `banked` + 1 `transform`,
  lineage 7 -> 8), 11 pain clusters, 12 market snapshots, 1 graveyard
  entry, 100 ledger entries over 14 runs, 8,473 estimated tokens, all
  six paths balanced at two discoveries each (share 0.167; the 40%
  cap active and satisfied). Details: `docs/BANK-STATE.md`

## Next up (approved order, updated 2026-12-18)

1. **Embody the 14 agents** (founder-directed 2026-12-18). Today one
   runtime agent plays all fourteen roles as a protocol inside
   `SKILL.md`. Materialize the roster from `docs/ARCHITECTURE.md` as
   real runtime agents - exploration changes hands, judgment does not:
   - E1 Write the fourteen agent cards plus one run-orchestrator card
     (`agents/`): identity, workstation, mission, inputs, outputs,
     allowed MCP tool calls, refusal conditions, handoff contract,
     token discipline
   - E2 Materialize them as opencode subagents (`.opencode/agent/`,
     one markdown file per agent); the orchestrator is the only
     primary agent and the only one that talks to the founder
   - E3 Rewrite `SKILL.md` as the orchestrator's dispatch protocol
     (W1-W10 handoffs, context isolation) with a documented collapse
     path back to today's single-agent protocol for runtimes without
     subagent support
   - E4 Verify: a static card lint (required fields, tool whitelists),
     then one field cycle with the embodied roster. Acceptance: gate
     outcomes byte-identical, per-agent token accounting live in the
     ledger (its `agent` column finally earns its name), closing
     report unchanged in shape
   - E5 Update ARCHITECTURE / AGENTS / this file; amend the
     constitution only if any article text changes (proposal +
     hostile court + tests in the same commit)
2. `bank_cli.py ledger` per-bucket tool visibility (#4)
3. **Bank-delta sync** (completes Phase B): a `bank_cli.py export`
   command so every run lands its bank delta (discoveries, graveyard,
   ledger summary) in git via `docs/BANK-STATE.md`; branch protection
   (CI must pass before merge); the one-screen run-report convention.
   The first export also closes the six import gaps listed in
   `docs/BANK-STATE.md` (the details of discoveries 1-10 live only on
   the founder's machine)

## Phase B - GitHub and agent-driven updates

- Create the GitHub repository (English only) and push this tree -
  delivered; CI green on Python 3.10 and 3.12
- Branch protection: CI must pass before merge
- Runtime agents commit their own bank deltas (discoveries, graveyard,
  ledger) at the end of each run, so the bank's history lives in git -
  seeded by `docs/BANK-STATE.md`; tooling is Next up, item 3
- A tiny `run report` convention: each run appends to a ledger summary
  the founder can read in one screen

## Phase C - other runtimes

Adapters only; the constitution and the deterministic core do not change:

- Claude Code: skills directory + MCP registration
- Codex: AGENTS.md conventions + MCP config
- Cursor: rules file + MCP config
- Google Antigravity: follow its agent/MCP surface when stable

## Phase D - self-evolving bank

The deferred deep-analysis work, built on the ledger the factory already
writes:

- Multi-round cross-domain search loops driven by graveyard autopsies
- User-research feedback loop: real-world signals about banked discoveries
  flow back as new evidence
- Token economy optimization: rank runs/phases/agents by ledger cost and
  reshape the protocol where tokens are burned without banked outcomes
- Graveyard mining as a first-class improvement path (constitution, art. 10)
