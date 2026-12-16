# AGENTS.md - rules for coding agents working in this repository

You may be running under opencode CLI, Claude Code, Codex, Cursor or
Antigravity. The rules below are runtime-independent and binding.

## Language policy

This repository is **English only**. No file - code, docs, commit messages,
branch names, bank data - may be created in another language. Founder-facing
reports in other languages are delivered in chat and never committed here.

## Two artifact classes (never mix)

- **Project files:** everything in this repository, destined for GitHub.
- **Founder files:** reports, decks and analyses delivered in chat, living
  outside this repository.

If a task produces both, build the repository artifact first, then write the
founder artifact outside the tree.

## Working on the code

- Python >= 3.10. Install for development:
  `pip install -e "./server[dev]"`.
- Before any commit, run `pytest server/tests -q`; all tests must pass.
  CI enforces the same suite on Python 3.10 and 3.12.
- `bank/schema.sql` is the canonical schema; `discovery_bank/db.py` embeds a
  fallback copy, and `test_db.py` asserts they stay identical. Change both
  together or the suite fails by design. `init_schema` auto-migrates legacy
  banks in place (currently: `discoveries.successor_of`) before the schema
  script runs; the migration is idempotent and ledgered once.
- Never commit `bank/discovery_bank.db` or any `*.db` file (gitignored).
- The deterministic core (`scoring.py`, `diversity.py`, `validator.py`,
  `tools.py`) must contain no LLM calls, no network calls and no randomness.
  Exploration belongs to the calling agent, never to this package.
- Thresholds (80 / N4 / 50 / 0.60 / 3 fields / 40%) are constitutional
  constants. Changing them requires an amendment note in
  `docs/CONSTITUTION.md` plus updated tests in the same commit.

## MCP surface

Exactly four gate tools: `record_evidence`, `check_duplicate_idea`,
`score_candidate`, `archive_rejection`. Snapshots, ledger reports, bank
state and pain-cluster maintenance are CLI utilities (`bank_cli.py`) on
purpose. Do not widen the MCP surface without amending the constitution.
Adding optional parameters to an existing gate tool (for example
`successor_of` and `scoring_rationale` on `score_candidate`) is not a
widening; adding a fifth tool is.

## Runtime (Phase A: opencode CLI)

`opencode.json` registers the local MCP server via `python3 bank_server.py`
from the repository root. The only runtime dependency is `mcp` v1
(`pip install "mcp<2"`). The pin is deliberate: mcp 2.x renamed `FastMCP`
to `MCPServer` and breaks this server. Other runtimes are Phase C work; do
not add their config files yet.

## Commit style

- Imperative, English, one line: "Add path-balance gate to score_candidate".
- Never commit secrets, tokens or environment files.
