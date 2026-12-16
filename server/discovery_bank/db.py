"""SQLite layer for the Discovery Bank.

The canonical schema lives in bank/schema.sql at the repository root.
A byte-identical fallback copy is embedded below so the package also works
when the repository layout is absent (for example after a non-editable
pip install); server/tests/test_db.py asserts the two copies never drift.
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = REPO_ROOT / "bank" / "schema.sql"

BANK_TABLES = (
    "pain_clusters",
    "discoveries",
    "graveyard",
    "market_snapshots",
    "run_ledger",
)

FALLBACK_SCHEMA = """-- Idea Discovery Factory - Discovery Bank schema (SQLite)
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
"""


def load_schema() -> str:
    """Return the canonical schema SQL, falling back to the embedded copy."""
    if SCHEMA_PATH.is_file():
        return SCHEMA_PATH.read_text(encoding="utf-8")
    return FALLBACK_SCHEMA


def connect(path) -> sqlite3.Connection:
    """Open the bank with sane defaults (rows as mappings, FKs enforced)."""
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    """Create all five tables, then migrate legacy banks in place.

    Fresh banks get the current schema directly. Banks created by an older
    version (for example before ``discoveries.successor_of`` existed) are
    migrated with ALTER TABLE before the schema script runs, so indexes on
    the new column can be created in the same pass. The migration is
    idempotent and is logged to ``run_ledger`` once, the first time it
    fires.
    """
    applied = _migrate(conn)
    conn.executescript(load_schema())
    if applied:
        conn.execute(
            "INSERT INTO run_ledger "
            "(run_id, phase, agent, tool, tokens_in, tokens_out, outcome) "
            "VALUES ('system', 'maintenance', 'bank', 'init_schema', 0, 0, ?)",
            ("migrated: " + ", ".join(applied),),
        )
    conn.commit()


def _migrate(conn: sqlite3.Connection) -> list:
    """Idempotent in-place migrations for banks from older versions."""
    applied = []
    columns = [
        row["name"] for row in conn.execute("PRAGMA table_info(discoveries)")
    ]
    if columns and "successor_of" not in columns:
        conn.execute(
            "ALTER TABLE discoveries ADD COLUMN successor_of INTEGER "
            "REFERENCES discoveries (id)"
        )
        applied.append("discoveries.successor_of")
    return applied


def default_bank_path() -> Path:
    """Resolve where the bank file lives.

    Priority: DISCOVERY_BANK_DB env var, then bank/discovery_bank.db inside
    the repository checkout, then the current working directory.
    """
    env = os.environ.get("DISCOVERY_BANK_DB")
    if env:
        return Path(env)
    candidate = REPO_ROOT / "bank" / "discovery_bank.db"
    try:
        candidate.parent.mkdir(parents=True, exist_ok=True)
        return candidate
    except OSError:
        return Path.cwd() / "discovery_bank.db"
