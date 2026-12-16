"""discovery_bank - the deterministic core of the Idea Discovery Factory.

Package layout:
- db.py        SQLite layer (five tables; canonical schema in bank/schema.sql)
- scoring.py   pure gate arithmetic (thresholds, weights, verdicts)
- validator.py independent machine validation before any bank write
- diversity.py morphological diversity and duplicate detection rules
- tools.py     the four gate tools as plain functions (+ snapshot/ledger helpers)
- server.py    MCP stdio server exposing the four gate tools
"""

__version__ = "0.2.0"
