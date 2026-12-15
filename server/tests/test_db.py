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
