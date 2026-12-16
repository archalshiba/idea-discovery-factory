# Roadmap

Phase A is delivered and field-verified: seven full discovery cycles ran
against the factory, and their post-run review became v0.2.0 (issue #2,
PR #3), verified on the live bank on 2026-12-16. Phases B-D remain
deliberate commitments, not features.

## Phase A - opencode CLI runtime (delivered, v0.1.0 -> v0.2.0)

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

## Next up (approved order)

1. Cycle 8: re-forge the PromiseLedger salvaged core as a genuinely new
   candidate — differentiated morphological vector, rubric-declared
   score, submitted via `successor_of`
2. Materialize the multi-agent architecture (14 agents, 10 workstations)
   from `docs/ARCHITECTURE.md` into the run protocol
3. `bank_cli.py ledger` per-bucket tool visibility (#4)

## Phase B - GitHub and agent-driven updates

- Create the GitHub repository (English only) and push this tree —
  delivered; CI green on Python 3.10 and 3.12
- Branch protection: CI must pass before merge
- Runtime agents commit their own bank deltas (discoveries, graveyard,
  ledger) at the end of each run, so the bank's history lives in git
- A tiny `run report` convention: each run appends to a ledger summary the
  founder can read in one screen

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
