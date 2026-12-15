# discovery-bank (server package)

The deterministic core and MCP server of the Idea Discovery Factory.

- `discovery_bank/db.py` - SQLite layer (five tables)
- `discovery_bank/scoring.py` - gate arithmetic (thresholds, weights, verdicts)
- `discovery_bank/validator.py` - independent machine validation
- `discovery_bank/diversity.py` - morphological diversity and duplicate rules
- `discovery_bank/tools.py` - the four gate tools as plain functions
- `discovery_bank/server.py` - FastMCP stdio server

## Install

```bash
pip install -e "./[dev]"     # from this directory
# or from the repository root:
pip install -e "./server[dev]"
```

## Run

```bash
python3 -m discovery_bank.server   # stdio MCP server
pytest tests -q                    # 54 tests
```

The bank file location: `DISCOVERY_BANK_DB` env var, else
`bank/discovery_bank.db` in the repository checkout, else the working
directory. See the repository root README for the full picture.
