# Bank State

The verified closing state of the live Discovery Bank, recorded after
cycle 12 (2026-12-17) so the repository reflects what the factory
actually banked. The bank itself is a local SQLite file
(`bank/discovery_bank.db`, git-ignored by design); this file is its
git-visible summary and the anchor for the Phase B bank-delta sync.

## Closing state (cycle 12; run stopped by machine order)

| Field | Value |
| --- | --- |
| Discoveries | 12 (11 `banked` + 1 `transform`) |
| Lineage | 7 -> 8 (surgical transform; the only one so far) |
| Pain clusters | 11 |
| Market snapshots | 12 |
| Graveyard | 1 entry (the salvaged core of discovery 7) |
| Ledger | 100 entries / 14 runs / 8,473 estimated tokens |
| Path balance | 6 paths x 2 discoveries (share 0.167 each; the 40% cap active and satisfied) |

## Token economy at close

| Phase | Tokens | Share | Calls |
| --- | --- | --- | --- |
| evidence | 4,093 | 48.3% | 72 |
| score | 4,049 | 47.8% | 13 |
| snapshot | 250 | 2.9% | 12 |
| graveyard | 51 | 0.6% | 1 |
| maintenance | 30 | 0.4% | 2 |

Every cycle adds exactly +8 ledger entries and +1 run (6 evidence
calls, 1 snapshot, 1 score). Token counts are deterministic estimates
(payload length / 4), kept for comparability, not billing.

## Run integrity notes (documented; none is a deviation)

- The runs counter reads 14 against 12 cycles. The two extra runs are
  most plausibly the legacy-bank schema-migration maintenance run and
  the 7 -> 8 transform run; import gap 6 below will confirm the exact
  split.
- Snapshots 11 and 12 carry the executor machine's true clock date
  under the pre-declared date rule (the only permitted deviation from
  verbatim execution, declared in the run rubrics before execution);
  snapshot 10 keeps its originally declared date.

## Import gaps (live on the founder's machine; pending first export)

1. Identities and details of discoveries 1-10 (ten rows: nine banked
   plus the transform successor 8)
2. Literal cycle reports 1-10
3. Snapshot subjects 1-9
4. The absent cluster id in the 1-10 range and why
5. The live `discovery_bank.db` file itself
6. The exact breakdown of the 14 runs against 12 cycles

## Publication policy

Only aggregate metrics are published here. The contents of individual
discoveries (titles, one-liners, mechanisms) stay off the public
repository until the founder sets the bank's visibility policy; they
are recorded in the founder's private project archive.
