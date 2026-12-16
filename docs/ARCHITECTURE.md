# Architecture

How the Idea Discovery Factory is organized: 14 agents, 10 workstations,
6 discovery paths, one deterministic core, one bank.

## The separation that defines everything

```
        EXPLORATION (LLM agents)                DETERMINISTIC (code)
  search . read . cluster . forge . argue   |   score . dedup . validate . write
        14 agents, zero write access        |   server/discovery_bank, zero LLM calls
                                             |
                          MCP stdio (4 gate tools)
                                                 |
                                       Discovery Bank (SQLite, 5 tables)
```

Agents never write to the bank directly; the tools never call a model.
The MCP boundary is the constitution's enforcement line (article 2).

## The six discovery paths

| Path | Trigger | Example shape |
| --- | --- | --- |
| `pain-mining` | A cluster of >= 50 quantified complaints about the same friction | A tool that removes a repeatedly-quantified annoyance |
| `cross-domain-arbitrage` | A mechanism proven in field A, unknown in field B | "X for Y" where X is a mature mechanism, not a buzzword |
| `trend-convergence` | Two rising curves whose intersection is newly possible | Cheap capability A meets newly-common behavior B |
| `underserved-edge` | Power or edge users over-served by mainstream tools | A mainstream tool's most demanding 5%, served properly |
| `constraint-flip` | A hard constraint turned into the core feature | The limitation everyone works around becomes the product |
| `dormant-revival` | Abandoned technology made newly viable by a fresh curve | Old, proven idea whose blocker has just disappeared |

## The ten workstations

| # | Workstation | Owner agents | Input | Output | Tool |
| --- | --- | --- | --- | --- | --- |
| W1 | Signal Intake | Scout | Raw sources | Candidate signals worth mining | - |
| W2 | Pain Clustering | Pain Miner, Cluster Analyst | Signals | Stable pain clusters with counts | `record_evidence` |
| W3 | Market Snapshot | Market Cartographer | Market scans | Frozen context (dated JSON) | `bank_cli.py snapshot add` |
| W4 | Idea Forging | Forge Master + 6 Path Agents | Clusters + snapshots | 1-3 shaped candidates | - |
| W5 | Duplicate Screen | Forge Master, Sceptic | A shaped candidate | Clean / blocked verdict | `check_duplicate_idea` |
| W6 | Evidence Quantification | Pain Miner | Cluster + sources | Frequency >= 50 or honest gap | `record_evidence` |
| W7 | Scoring Desk | Forge Master, Sceptic | Clean candidate | Machine verdict + next action | `score_candidate` |
| W8 | Independent Validation | (machine only) | Raw scores | Agreement or abort | inside `score_candidate` |
| W9 | Verdict and Surgery | Surgeon | Verdict | Bank / pending / graveyard / successor (independent row via `successor_of`) | `score_candidate`, `archive_rejection` |
| W10 | Graveyard and Ledger | Archivist | Run remains | Autopsies + token report | `archive_rejection`, `bank_cli.py ledger` |

## The 14 agents

| # | Agent | Workstations | Mandate |
| --- | --- | --- | --- |
| 1 | Scout | W1 | Find raw signals and sources worth mining |
| 2 | Pain Miner | W2, W6 | Extract and quantify pain sightings; feed `record_evidence` |
| 3 | Cluster Analyst | W2 | Merge sightings into stable, labeled clusters |
| 4 | Market Cartographer | W3 | Freeze market context as dated snapshots |
| 5 | Forge Master | W4, W5, W7 | Forge candidates, run screens, submit to scoring |
| 6 | Pain Path Agent | W4 | Specialist for `pain-mining` |
| 7 | Cross-Domain Path Agent | W4 | Specialist for `cross-domain-arbitrage` |
| 8 | Trend Path Agent | W4 | Specialist for `trend-convergence` |
| 9 | Edge Path Agent | W4 | Specialist for `underserved-edge` |
| 10 | Constraint Path Agent | W4 | Specialist for `constraint-flip` |
| 11 | Revival Path Agent | W4 | Specialist for `dormant-revival` |
| 12 | Sceptic | W5, W7 | Standing hostile court: challenge duplicates and scores before submission |
| 13 | Surgeon | W9 | Perform surgical transformations on single-gate failures |
| 14 | Archivist | W10 | Graveyard autopsies and ledger accounting |

In Phase A (opencode CLI) one runtime agent plays all roles; the role split
is a protocol, enforced by `SKILL.md`, not a process pool. The Sceptic is
the institutionalized descendant of the hostile-court method: every
candidate must survive adversarial review before `score_candidate` is
called.

## The deterministic core

| Module | Responsibility | Key constants |
| --- | --- | --- |
| `scoring.py` | Gates, weights, verdicts | evidence 50, novelty N4, total 80; 40/35/25 |
| `diversity.py` | Duplicate + path-balance rules | similarity 0.60; 3 shared fields; 40% cap |
| `validator.py` | Independent recompute before any write | must agree, else abort |
| `db.py` | Five-table SQLite layer | canonical `bank/schema.sql` |
| `tools.py` | The four gate tools + snapshot/ledger/state/cluster utilities | MCP surface stays at four tools |
| `server.py` | FastMCP stdio server | registered by `opencode.json` |

## The bank (SQLite, five tables)

| Table | What it holds | Written by |
| --- | --- | --- |
| `pain_clusters` | Labeled pain, frequency, severity, source refs | `record_evidence` |
| `discoveries` | Candidates with raw scores, totals, verdicts, morphological vectors | `score_candidate` |
| `graveyard` | Rejections and transformations: reason, killer, autopsy, salvaged core | `score_candidate`, `archive_rejection` |
| `market_snapshots` | Dated market context as validated JSON | `bank_cli.py snapshot add` |
| `run_ledger` | Every tool call: run, phase, agent, tool, tokens in/out, outcome | all tools |

## Token economy

Token counts in the ledger are deterministic estimates (payload length / 4),
not vendor metering; their purpose is comparability: runs, phases, agents
and tools can be ranked by cost, and the self-evolution roadmap (Phase D)
optimizes against exactly these numbers.

## Data flow of one run

```
sources -> record_evidence (xN) -> pain_clusters (frequency >= 50)
        -> snapshot add -> market_snapshots
        -> forge (agent) -> check_duplicate_idea
        -> score_candidate -> [duplicate screen -> gates -> path balance
           -> validator -> verdict] -> discoveries (+ graveyard on reject)
        -> archive_rejection / rescore / successor_of transforms
        -> bank_cli.py state + ledger --by phase -> closing report
```
