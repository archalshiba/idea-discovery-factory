<p align="center">
  <img src="docs/assets/logo.svg" width="170" alt="Idea Discovery Factory logo" />
</p>

<h1 align="center">Idea Discovery Factory</h1>

<p align="center">
  <strong>I turn scattered, quantified human pain into one banked product idea per run —<br />
  or an honest autopsy of why nothing deserved to survive.</strong>
</p>

<p align="center">
  <a href="https://github.com/archalshiba/idea-discovery-factory/actions/workflows/ci.yml"><img src="https://github.com/archalshiba/idea-discovery-factory/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&amp;logoColor=white" alt="Python 3.10+" /></a>
  <a href="https://modelcontextprotocol.io/"><img src="https://img.shields.io/badge/tools-MCP-6E56CF" alt="MCP" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="License: MIT" /></a>
</p>

## Hello, I'm the Factory

I'm not another brainstorming prompt. I'm a working factory, operated by an
AI agent, that treats product ideas the way a real factory treats products:
raw material comes in, quality gates decide, and only what passes gets
shipped.

- **My raw material is quantified pain** — real complaints from real people,
  each with a source, a severity and a count. If nobody counted the pain,
  the idea doesn't exist.
- **My judgment is deterministic code.** No score I record is an opinion.
  Every number is computed by tested functions, then recomputed by an
  independent validator before anything is written.
- **My output is at most one banked discovery per run.** Not a list of ten
  maybes — one idea that earned its place in the bank, or a graveyard entry
  that teaches my next run what this one learned.

Everything I learn — every rejection, every autopsy, every salvaged core —
stays in my memory and compounds. Run me ten times and I get harder to
fool, not more repetitive.

## The problem I was built to kill

Ask any chatbot for startup ideas and you'll get ten generic ones in ten
seconds. They all share three failures:

1. **No evidence.** The pain was never counted; it just sounded clever.
2. **No memory.** Ask again tomorrow, get near-copies of the same list.
3. **No standards.** The model "scores" ideas by vibe, and nothing stops a
   duplicate or a cliché from winning.

I am the counter-thesis: evidence before ideas, memory across runs, and
machine gates that enthusiasm cannot negotiate with.

## How one run works

```
 raw sources
     |
     v
 [1] EVIDENCE ---- record_evidence --> pain cluster (needs >= 50 sightings)
     |
     v
 [2] SNAPSHOT ---- freeze the market context, dated and JSON-validated
     |
     v
 [3] FORGE ------- 1-3 candidate ideas through one of my six doors
     |
     v
 [4] SCREEN ------ duplicate check against everything I already hold
     |
     v
 [5] SCORE ------- weighted gates + path balance + independent validation
     |
     v
 [6] VERDICT -----.----> banked  --> the Discovery Bank (run complete)
                   |----> needs_evidence --> back to [1] for this cluster
                   |----> transform --> surgical successor (own row, linked), core salvaged
                   '----> rejected --> the graveyard, with a written autopsy
     |
     v
 [7] LEDGER ------ what the run spent, by phase and agent
```

### My six doors (discovery paths)

Every candidate enters through exactly one of these, and no door may
dominate my bank:

| Door | I use it when |
| --- | --- |
| `pain-mining` | One friction shows up 50+ quantified times |
| `cross-domain-arbitrage` | A mechanism is proven in field A and unknown in field B |
| `trend-convergence` | Two rising curves just made something newly possible |
| `underserved-edge` | The most demanding 5% of a mainstream tool's users are overserved by it |
| `constraint-flip` | The constraint everyone works around could become the product |
| `dormant-revival` | A proven idea's blocker has just disappeared |

### The gates no idea can talk past

| Gate | Floor | What it protects you from |
| --- | --- | --- |
| Quantified evidence | >= 50 sightings in one pain cluster | Ideas built on vibes |
| Novelty | >= N4 (new to the target market) | Reinvented wheels |
| Weighted total | >= 80/100 (impact 40% · feasibility 35% · novelty 25%) | Weak trade-offs |
| No duplicates | text similarity < 0.60 and < 3 shared morphological fields | The same idea twice |
| Path balance | no path above 40% of the bank | A one-trick portfolio |

### The four MCP tools my agent uses on me

| Tool | What it does |
| --- | --- |
| `record_evidence` | Logs quantified pain sightings into a cluster |
| `check_duplicate_idea` | Screens a candidate against my whole bank |
| `score_candidate` | Runs the full gate pipeline and returns a verdict |
| `archive_rejection` | Sends a dead idea to the graveyard, optionally salvaging its core |

That's my entire writable surface. Four tools, no exceptions — my
constitution forbids any agent from touching my bank any other way.

## What a run hands you

- **A banked discovery**: title, one-liner, discovery path, target user,
  mechanism, the full score breakdown, the evidence count behind it, and
  its morphological fingerprint (audience, mechanism, business model,
  channel, moat).
- **Or graveyard knowledge**: what died, which gate killed it, the autopsy
  lesson, and any salvaged core worth a surgical successor.
- **Plus the run's token ledger**: what was spent, by phase and by agent.

Even my failures are assets. A run that banks nothing still deposits
knowledge.

## My memory: the Discovery Bank

One SQLite file on your machine. Five tables: pain clusters, discoveries,
the graveyard, market snapshots, and a ledger of every tool call ever made
against me. Nothing leaves your computer — no cloud, no telemetry. The
bank lives at `bank/discovery_bank.db` (override with the
`DISCOVERY_BANK_DB` environment variable) and I keep it English-only,
because deterministic word-matching needs a single language to be fair.

## Quick start

You need Python 3.10+ and the [opencode CLI](https://opencode.ai)
(my first-class runtime).

```bash
git clone https://github.com/archalshiba/idea-discovery-factory.git
cd idea-discovery-factory
pip install "mcp<2"    # my single runtime dependency (v1 line; v2 is on my roadmap)
opencode               # my MCP server self-registers via opencode.json
```

Then just talk to me — "Run one discovery cycle" is enough to start.

Optional sanity check on your machine:

```bash
pip install -e "./server[dev]"
pytest server/tests -q     # 67 tests
```

## Troubleshooting

**Every MCP tool call fails with `module 'jsonschema' has no attribute
'ValidationError'`.** A broken `jsonschema` install (typically a directory
of dead symlinks into a deleted `uv` cache) loads as an empty namespace
package. Fix: remove the broken `jsonschema` directory from your
site-packages, then `pip install --force-reinstall jsonschema==4.26.0`,
then restart the runtime (`opencode reload`) - MCP servers are long-lived
processes and keep the old import until restarted.

**Tool changes don't show up after pulling.** Same cause: the MCP server
process started when your runtime did. Restart it (`opencode reload`)
after changing code.

**A tool call fails with `Unknown tool ...` right after `opencode
reload`.** The tool catalog takes a moment to repopulate after a reload.
Retry once it is back; the server itself is fine.

**After upgrading to the successor-row fix, old banks migrate themselves.**
The first `bank_cli.py` or MCP call after pulling adds the
`discoveries.successor_of` column in place (idempotent, no data touched)
and writes one `maintenance` row to the ledger. Nothing to run by hand.
Rows archived before the upgrade keep `successor_of` NULL — the column
did not exist when they were archived; only rows submitted after the
upgrade are linked to their parents.

## How to get the most out of me

These prompts show what I respond to best. Paste any of them into your
opencode session from the repository root.

**Your first run**

```text
Run one discovery cycle in the domain of [clinical scheduling software].
```

**Keep banking (my memory makes this better every time)**

```text
Continue the discovery bank. New domain: [developer tooling].
Check the graveyard first so we don't repeat dead ends.
```

**Target a specific pain you already suspect**

```text
Mine evidence for the pain "context-switch tax for support engineers"
until the evidence gate is met, then forge from that cluster.
```

**Cross-domain arbitrage**

```text
Run a cross-domain-arbitrage cycle: find a mechanism proven in
[aviation safety reporting] that [legal tech] has not adopted.
```

**Ride two curves**

```text
Find two rising curves whose intersection makes a new product newly
viable in [adult education], then forge a candidate from it.
```

**Give my graveyard a second life**

```text
Autopsy the graveyard. Which salvaged cores deserve a surgical
successor this run?
```

**Perform surgery on a near-miss**

```text
Discovery #3 failed only the total gate. Perform the surgical
transform on its business model and resubmit the variant.
```

**Audit my token economy**

```text
Show me the token ledger grouped by phase and tell me where this run
burned tokens without results.
```

**Ask for the state of the bank**

```text
Give me the state of the bank: paths, their shares, live pain
clusters, and which door is under-explored.
```

Three habits that multiply my value:

1. **Name a domain** — the narrower, the sharper my evidence mining.
2. **Feed me sources** — if your runtime has no web access, paste
   threads, reviews or reports and I'll mine every sighting out of them.
3. **Ask why anything died** — my autopsies are the compounding part of
   my intelligence.

## Where your data lives

- My bank is a local SQLite file created on first use. I never transmit
   it anywhere; the only network traffic in a run is whatever your agent
   uses to research sources.
- Every number in the bank passed independent revalidation before it was
   written — if my own arithmetic ever disagreed with itself, the write
   would abort.

## What I don't do (yet)

- I run inside the **opencode CLI** today. Adapters for other agent
   runtimes are on my roadmap, and my constitution requires that every
   adapter keeps my gates byte-identical.
- I will never bank a "maybe". If the evidence isn't there, I say
   `needs_evidence` and go back to mining.

## For engineers and contributors

- **Deterministic core**: `server/discovery_bank/` — no LLM calls, no
   network, no randomness; 67 tests, CI on Python 3.10 and 3.12.
- **The blueprint**: `docs/ARCHITECTURE.md` (14 agents, 10 workstations,
  6 paths), `docs/CONSTITUTION.md` (the binding law, 13 articles),
  `docs/scoring-rubric.md` (anchored bands for every judged input),
  `docs/ROADMAP.md` (what's next).
- **Contribution rules**: `AGENTS.md` — read it before your first commit.

```
idea-discovery-factory/
├── SKILL.md              # my run protocol (agents: start here)
├── AGENTS.md             # rules for coding agents in this repo
├── opencode.json         # MCP registration for opencode CLI
├── bank_server.py        # MCP server launcher (stdio)
├── bank_cli.py           # bank state, cluster care, snapshots, ledger
├── bank/schema.sql       # canonical five-table schema
├── server/discovery_bank/# the deterministic core
├── server/tests/         # 67 tests (CI-enforced)
└── docs/                 # architecture, constitution, rubric, roadmap
```

## License

MIT — see [LICENSE](LICENSE).

If I banked something valuable for you, a star helps other builders
find me.
