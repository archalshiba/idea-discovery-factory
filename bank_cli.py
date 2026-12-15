#!/usr/bin/env python3
"""Deterministic CLI for the Discovery Bank: market snapshots and ledger reports.

The MCP surface deliberately stays at the four gate tools; snapshots and
ledger reports are archival/reporting utilities, so they run as plain CLI
subcommands that agents can invoke from any runtime (opencode, bash, CI).

Usage:
    python3 bank_cli.py snapshot add "topic" '{"curve": "rising"}'
    python3 bank_cli.py snapshot list [--topic TEXT] [--limit 50]
    python3 bank_cli.py ledger [--by run_id|phase|agent|tool]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "server"))

from discovery_bank import tools
from discovery_bank.db import connect, default_bank_path, init_schema


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Discovery Bank CLI (market snapshots + token ledger)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    snap = sub.add_parser("snapshot", help="market snapshot archive")
    snap_sub = snap.add_subparsers(dest="action", required=True)
    snap_add = snap_sub.add_parser("add", help="store a snapshot")
    snap_add.add_argument("topic")
    snap_add.add_argument("payload")
    snap_add.add_argument("--date", default=None)
    snap_add.add_argument("--run-id", default="")
    snap_add.add_argument("--agent", default="")
    snap_list = snap_sub.add_parser("list", help="list snapshots")
    snap_list.add_argument("--topic", default=None)
    snap_list.add_argument("--limit", type=int, default=50)

    ledger = sub.add_parser("ledger", help="token economy report")
    ledger.add_argument(
        "--by", default="run_id", choices=["run_id", "phase", "agent", "tool"]
    )

    args = parser.parse_args(argv)
    conn = connect(default_bank_path())
    try:
        init_schema(conn)
        if args.command == "snapshot":
            if args.action == "add":
                result = tools.record_market_snapshot(
                    conn,
                    args.topic,
                    args.payload,
                    snapshot_date=args.date,
                    run_id=args.run_id,
                    agent=args.agent,
                )
            else:
                result = tools.list_market_snapshots(
                    conn, topic=args.topic, limit=args.limit
                )
        else:
            result = tools.ledger_report(conn, group_by=args.by)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
