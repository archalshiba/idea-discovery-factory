#!/usr/bin/env python3
"""Launcher for the Discovery Bank MCP server (stdio transport).

Lets opencode (or any MCP client) start the server from the repository
root without installing the package first:
    python3 bank_server.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "server"))

from discovery_bank.server import main

if __name__ == "__main__":
    main()
