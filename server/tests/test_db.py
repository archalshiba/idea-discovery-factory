"""Schema and connection-layer tests."""
from __future__ import annotations

from pathlib import Path

from discovery_bank import db as bank_db


def test_schema_creates_all_five_tables(conn):
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'"
    ).fetchall()
    tables = {row["name"] for row in rows}
    for table in bank_db.BANK_TABLES:
        assert table in tables, f"missing table: {table}"


def test_foreign_keys_are_enforced(conn):
    value = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    assert value == 1


def test_embedded_schema_matches_canonical_file():
    if not bank_db.SCHEMA_PATH.is_file():
        import pytest

        pytest.skip("repository layout not present (installed package)")
    canonical = bank_db.SCHEMA_PATH.read_text(encoding="utf-8")
    assert canonical.strip() == bank_db.FALLBACK_SCHEMA.strip(), (
        "bank/schema.sql and the embedded fallback in db.py have drifted; "
        "update both together"
    )


def test_default_bank_path_env_override(tmp_path, monkeypatch):
    target = tmp_path / "custom" / "bank.db"
    monkeypatch.setenv("DISCOVERY_BANK_DB", str(target))
    assert bank_db.default_bank_path() == target


def test_init_schema_is_idempotent(conn):
    bank_db.init_schema(conn)
    bank_db.init_schema(conn)
    rows = conn.execute(
        "SELECT COUNT(*) AS n FROM sqlite_master WHERE type = 'table'"
    ).fetchone()
    assert rows["n"] >= len(bank_db.BANK_TABLES)


def test_init_schema_migrates_legacy_discoveries_table(tmp_path):
    legacy_path = tmp_path / "legacy.db"
    legacy = bank_db.connect(legacy_path)
    legacy.executescript(
        """
        CREATE TABLE pain_clusters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            label TEXT NOT NULL UNIQUE
        );
        CREATE TABLE discoveries (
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
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        INSERT INTO discoveries
            (title, one_liner, discovery_path, target_user, mechanism,
             impact_score, feasibility_score, novelty_level, total_score,
             evidence_count, verdict, morphological_vector)
        VALUES
            ('Legacy row', 'legacy one liner', 'pain-mining', 'legacy users',
             'legacy mechanism', 85, 80, 5, 83, 55, 'banked', '{}');
        """
    )
    legacy.commit()
    legacy.close()

    conn = bank_db.connect(legacy_path)
    bank_db.init_schema(conn)  # must add the column in place, data intact
    columns = [
        row["name"] for row in conn.execute("PRAGMA table_info(discoveries)")
    ]
    assert "successor_of" in columns
    row = conn.execute(
        "SELECT title, verdict, successor_of FROM discoveries WHERE id = 1"
    ).fetchone()
    assert row["title"] == "Legacy row"
    assert row["verdict"] == "banked"
    assert row["successor_of"] is None

    bank_db.init_schema(conn)  # idempotent: second call applies nothing
    migrations = conn.execute(
        "SELECT COUNT(*) AS n FROM run_ledger WHERE tool = 'init_schema'"
    ).fetchone()["n"]
    assert migrations == 1  # logged once, not on every call
    conn.close()
