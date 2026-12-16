#!/usr/bin/env python3
"""Deterministic CLI for the Discovery Bank.

The MCP surface deliberately stays at the four gate tools; snapshots,
ledger reports, bank state and pain-cluster maintenance are
archival/reporting/maintenance utilities, so they run as plain CLI
subcommands that agents can invoke from any runtime (opencode, bash, CI).

Usage:
    python3 bank_cli.py state
    python3 bank_cli.py snapshot add "topic" '{"curve": "rising"}'
    python3 bank_cli.py snapshot list [--topic TEXT] [--limit 50]
    python3 bank_cli.py ledger [--by run_id|phase|agent|tool]
    python3 bank_cli.py cluster delete <id> --confirm <id>
    python3 bank_cli.py cluster retire <id> --confirm <id> [--reason TEXT]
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
        description=(
            "Discovery Bank CLI (bank state, cluster maintenance, "
            "market snapshots, token ledger)"
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)

    state = sub.add_parser(
        "state",
        help=(
            "read-only view of the whole bank (no data writes; a first "
            "call on a legacy bank may migrate its schema)"
        ),
    )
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

    cluster = sub.add_parser("cluster", help="pain cluster maintenance")
    cluster_sub = cluster.add_subparsers(dest="action", required=True)
    cluster_delete = cluster_sub.add_parser(
        "delete", help="hard-delete an unreferenced cluster (scratch residue)"
    )
    cluster_delete.add_argument("cluster_id", type=int)
    cluster_delete.add_argument(
        "--confirm", required=True, help="must equal the cluster id"
    )
    cluster_delete.add_argument("--run-id", default="")
    cluster_delete.add_argument("--agent", default="")
    cluster_retire = cluster_sub.add_parser(
        "retire", help="retire a cluster (stops backing new evidence)"
    )
    cluster_retire.add_argument("cluster_id", type=int)
    cluster_retire.add_argument(
        "--confirm", required=True, help="must equal the cluster id"
    )
    cluster_retire.add_argument("--reason", default="")
    cluster_retire.add_argument("--run-id", default="")
    cluster_retire.add_argument("--agent", default="")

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
        elif args.command == "state":
            result = tools.bank_state(conn)
        elif args.command == "cluster":
            if args.action == "delete":
                result = tools.delete_pain_cluster(
                    conn,
                    args.cluster_id,
                    args.confirm,
                    run_id=args.run_id,
                    agent=args.agent,
                )
            else:
                result = tools.retire_pain_cluster(
                    conn,
                    args.cluster_id,
                    args.confirm,
                    reason=args.reason,
                    run_id=args.run_id,
                    agent=args.agent,
                )
        else:
            result = tools.ledger_report(conn, group_by=args.by)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
