# Execution Plan (adopted) - status report

The founder adopted this plan after the adversarial-court critique and the
grill-me interrogation session. This document is the implementation record:
every milestone, its acceptance criteria, its tests and its status in the
initial drop.

## Milestones

| ID | Milestone | Acceptance criteria | Tests | Status |
| --- | --- | --- | --- | --- |
| M0 | Repository scaffold | English-only tree, license, gitignore, CI file | - | Done |
| M1 | Bank schema + SQLite layer | Five tables, FK enforcement, idempotent init, schema-sync guard | `test_db.py` (5 tests) | Done |
| M2 | Scoring core | Weights 40/35/25, floors 80/N4/50, full verdict vocabulary incl. surgical transform | `test_scoring.py` (12 tests) | Done |
| M3 | Diversity engine | Jaccard 0.60, 3-shared-fields rule, 40% path cap with 5-item threshold | `test_diversity.py` (11 tests) | Done |
| M4 | Independent validator | Recompute + cross-check, abort on any discrepancy | `test_validator.py` (4 tests) | Done |
| M5 | The four gate tools | Full pipelines: evidence upsert, duplicate screen, score+rescore, archive+salvage; ledger on every call | `test_tools.py` (20 tests) | Done |
| M6 | MCP server + launchers | FastMCP stdio server exposing exactly the four tools; root launchers `bank_server.py` / `bank_cli.py` | `test_server.py` (2 tests) + stdio smoke check | Done |
| M7 | Skill, agent guide, docs | `SKILL.md`, `AGENTS.md`, README, CONSTITUTION, ARCHITECTURE, ROADMAP, `opencode.json` | review | Done |

## Test totals

- 54 pytest tests, all passing (Python 3.12 in the build sandbox; CI adds 3.10)
- Smoke: in-process tool listing and full stdio MCP handshake both expose
  exactly `record_evidence`, `check_duplicate_idea`, `score_candidate`,
  `archive_rejection`; a full gate cycle banks a discovery at total 83/100.

## Implementation decisions taken during the drop

These are engineering decisions inside the adopted plan's boundaries, listed
for full transparency:

1. **`rescore_discovery_id` parameter** on `score_candidate`. The plan's
   `needs_evidence` loop requires re-scoring the same candidate after mining
   more evidence; without this parameter the duplicate screen would block
   its own pending row. Rescoring updates the row in place (no duplicates).
2. **Snapshots and ledger are CLI, not MCP tools.** The adopted plan fixes
   the MCP surface at exactly four gate tools; market snapshots and token
   reports are archival/reporting, so they run through `bank_cli.py`.
   Promoting them would need a constitution amendment.
3. **Root launchers.** `bank_server.py` and `bank_cli.py` live at the
   repository root so `opencode.json` can start the server without
   installing the package first (zero-install runtime).
4. **Canonical English labels.** The 14 agent names, 10 workstation names
   and 6 path names are now fixed in English (`docs/ARCHITECTURE.md`) per
   the repository language policy.

## Out of scope for this drop (by plan)

- GitHub repository creation and push (Phase B)
- Agent-driven autonomous updates of the bank from runtime sessions (Phase B)
- Runtime adapters beyond opencode CLI (Phase C)
- Self-evolving bank research loops (Phase D)

See `docs/ROADMAP.md`.
