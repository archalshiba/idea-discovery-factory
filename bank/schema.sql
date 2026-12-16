-- Idea Discovery Factory - Discovery Bank schema (SQLite)
-- Canonical definition of the five tables.
-- server/discovery_bank/db.py loads this file when the repository layout
-- is present and falls back to an embedded copy otherwise;
-- server/tests/test_db.py asserts both copies stay identical.

CREATE TABLE IF NOT EXISTS pain_clusters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    frequency INTEGER NOT NULL DEFAULT 0 CHECK (frequency >= 0),
    severity INTEGER NOT NULL DEFAULT 1 CHECK (severity BETWEEN 1 AND 10),
    source_refs TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'retired')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS discoveries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    one_liner TEXT NOT NULL,
    discovery_path TEXT NOT NULL,
    pain_cluster_id INTEGER REFERENCES pain_clusters (id),
    target_user TEXT NOT NULL,
    mechanism TEXT NOT NULL,
    impact_score INTEGER NOT NULL CHECK (impact_score BETWEEN 0 AND 100),
    feasibility_score INTEGER NOT NULL CHECK (feasibility_score BETWEEN 0 AND 100),
    novelty_level INTEGER NOT NULL CHECK (novelty_level BETWEEN 0 AND 6),
    total_score INTEGER NOT NULL CHECK (total_score BETWEEN 0 AND 100),
    evidence_count INTEGER NOT NULL DEFAULT 0,
    verdict TEXT NOT NULL CHECK (verdict IN ('pending', 'banked', 'rejected', 'transformed')),
    morphological_vector TEXT NOT NULL,
    successor_of INTEGER REFERENCES discoveries (id),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS graveyard (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    discovery_id INTEGER NOT NULL REFERENCES discoveries (id),
    reason TEXT NOT NULL,
    autopsy TEXT NOT NULL DEFAULT '',
    killed_by TEXT NOT NULL,
    salvaged_core TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS market_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL,
    snapshot_date TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS run_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    phase TEXT NOT NULL,
    agent TEXT NOT NULL,
    tool TEXT NOT NULL DEFAULT '',
    tokens_in INTEGER NOT NULL DEFAULT 0,
    tokens_out INTEGER NOT NULL DEFAULT 0,
    outcome TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_discoveries_path ON discoveries (discovery_path);
CREATE INDEX IF NOT EXISTS idx_discoveries_verdict ON discoveries (verdict);
CREATE INDEX IF NOT EXISTS idx_discoveries_successor ON discoveries (successor_of);
CREATE INDEX IF NOT EXISTS idx_run_ledger_run ON run_ledger (run_id);
