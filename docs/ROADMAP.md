# Roadmap

Phase A is delivered in this drop. Phases B-D were deliberately excluded
from the adopted plan's scope and are listed here as commitments, not
features.

## Phase A - opencode CLI runtime (delivered)

- Deterministic core + five-table SQLite bank, 54 passing tests, CI
- FastMCP stdio server with exactly four gate tools, registered via
  `opencode.json`
- `SKILL.md` run protocol, `AGENTS.md` contribution rules, full docs
- Dependency policy: `mcp` pinned to `>=1.2.0,<2` (mcp 2.x renamed
  `FastMCP` to `MCPServer`); migrating to the 2.x SDK is queued behind
  runtime compatibility checks

## Phase B - GitHub and agent-driven updates

- Create the GitHub repository (English only) and push this tree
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
