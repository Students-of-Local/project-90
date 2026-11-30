"""`p90 lanes ...` commands. Imports stay inside the handlers so other commands never pay for them."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone


def _money(value) -> str:
    return "-" if value is None else f"{value:.4f}"


def _cmd_status(args: argparse.Namespace) -> int:
    from p90.factory.lanes import load_lanes
    from p90.factory.ledger import Ledger, lane_status

    rows = lane_status(load_lanes(), Ledger(), datetime.now(timezone.utc))
    if args.json:
        print(json.dumps(rows, indent=2, default=str))
        return 0
    print(f"{'LANE':12s} {'KIND':13s} {'SPENT':>10s} {'HELD':>9s} {'REMAINING':>10s} {'STATE':10s} REASON")
    for row in rows:
        print(
            f"{row['lane']:12s} {row['kind']:13s} {_money(row['spent']):>10s} {_money(row['held']):>9s} "
            f"{_money(row['remaining']):>10s} {row['state']:10s} {row['reason']}".rstrip()
        )
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    from p90.factory.ledger import Ledger
    from p90.factory.outcomes import report

    rows = report(Ledger())
    if args.json:
        print(json.dumps(rows, indent=2, default=str))
        return 0
    print(f"{'MODEL':36s} {'TRIES':>5s} {'FAILED':>6s} {'STAGES':>6s} {'COST':>10s} {'COST/STAGE':>10s}")
    for row in rows:
        print(
            f"{row['model']:36s} {row['attempts']:5d} {row['failed']:6d} {row['stages_passed']:6d} "
            f"{_money(row['cost_usd']):>10s} {_money(row['cost_per_passed_stage']):>10s}"
        )
    return 0


def _cmd_smoke(args: argparse.Namespace) -> int:
    from p90.factory.router import RouteError, Router

    try:
        result = Router().smoke(args.lane)
    except RouteError as error:
        print(f"smoke {args.lane}: {error}", file=sys.stderr)
        return 1
    print(
        f"smoke {result.lane}: ok, model {result.model}, tokens in {result.tokens_in} out {result.tokens_out} "
        f"thinking {result.tokens_thinking}, cost ${result.cost_usd:.8f}"
    )
    return 0


def register(sub: argparse._SubParsersAction) -> None:
    lanes = sub.add_parser("lanes", help="Factory spend lanes")
    commands = lanes.add_subparsers(dest="lanes_cmd", required=True)
    status = commands.add_parser("status", help="Spent, remaining and state of every lane (never prints a key)")
    status.add_argument("--json", action="store_true")
    status.set_defaults(func=_cmd_status)
    report = commands.add_parser("report", help="Cost per gate-passing stage for each model")
    report.add_argument("--json", action="store_true")
    report.set_defaults(func=_cmd_report)
    smoke = commands.add_parser("smoke", help="One live call (16 output tokens) on a lane's cheapest model")
    smoke.add_argument("lane")
    smoke.set_defaults(func=_cmd_smoke)
