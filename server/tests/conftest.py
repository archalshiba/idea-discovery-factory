"""Shared fixtures: every test gets a fresh, fully-migrated bank."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from discovery_bank import db as bank_db


@pytest.fixture()
def conn(tmp_path):
    connection = bank_db.connect(tmp_path / "bank.db")
    bank_db.init_schema(connection)
    yield connection
    connection.close()
