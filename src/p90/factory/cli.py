"""`p90 lanes ...` commands. Imports stay inside the handlers so other commands never pay for them."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone


def _money(value) -> str:
    return "-" if value is None else f"{value:.6f}"


def _cmd_status(args: argparse.Namespace) -> int:
    from p90.factory.lanes import load_lanes
    from p90.factory.ledger import Ledger, lane_status

    cfg = load_lanes()
    rows = lane_status(cfg, Ledger(cfg=cfg), datetime.now(timezone.utc))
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
    print(f"{'FAMILY':28s} {'CALLS':>5s} {'PASSED':>6s} {'SPENT':>10s} {'PER STAGE':>10s} MODELS")
    for row in rows:
        print(
            f"{row['family_id']:28s} {row['calls']:5d} {row['stages_passed']:6d} {_money(row['spent_usd']):>10s} "
            f"{_money(row['cost_per_passed_stage']):>10s} {', '.join(row['models'])}"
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


def _cmd_reconcile(args: argparse.Namespace) -> int:
    from decimal import Decimal, InvalidOperation

    from p90.factory.lanes import load_lanes
    from p90.factory.ledger import Ledger, LedgerError

    ledger = Ledger(cfg=load_lanes())
    if not args.hold:
        print(f"{'HOLD':32s} {'LANE':12s} {'MODEL':24s} {'WORST':>10s} {'FAMILY':16s} {'STAGE':10s} TAKEN")
        for hold_id, hold in sorted(ledger.state()["holds"].items(), key=lambda item: item[1]["ts"]):
            print(
                f"{hold_id:32s} {hold['lane']:12s} {hold['model']:24s} {_money(Decimal(hold['usd'])):>10s} "
                f"{hold.get('family_id', ''):16s} {hold.get('stage', ''):10s} {hold['ts']}"
            )
        return 0
    try:
        cost = None if args.cost is None else Decimal(args.cost)
        if cost is not None and not (cost.is_finite() and cost >= 0):
            raise InvalidOperation
    except InvalidOperation:
        print("lanes reconcile: --cost must be a dollar amount of zero or more", file=sys.stderr)
        return 2
    try:
        charged = ledger.reconcile(args.hold, args.reason or "", cost)
    except LedgerError as error:
        print(f"lanes reconcile: {error}", file=sys.stderr)
        return 1
    print(f"reconciled {args.hold}" if charged else f"{args.hold} was already recorded; hold dropped, nothing charged")
    return 0


def register(sub: argparse._SubParsersAction) -> None:
    lanes = sub.add_parser("lanes", help="Factory spend lanes")
    commands = lanes.add_subparsers(dest="lanes_cmd", required=True)
    status = commands.add_parser("status", help="Spent, remaining and state of every lane (never prints a key)")
    status.add_argument("--json", action="store_true")
    status.set_defaults(func=_cmd_status)
    report = commands.add_parser("report", help="Ledger spend per family and per stage that passed the gates")
    report.add_argument("--json", action="store_true")
    report.set_defaults(func=_cmd_report)
    smoke = commands.add_parser("smoke", help="One live call (16 output tokens) on a lane's cheapest model")
    smoke.add_argument("lane")
    smoke.set_defaults(func=_cmd_smoke)
    reconcile = commands.add_parser(
        "reconcile", help="List kept holds, or charge one by hand with a reason (the worst case unless --cost)"
    )
    reconcile.add_argument("hold", nargs="?")
    reconcile.add_argument("--reason")
    reconcile.add_argument("--cost", help="what the provider console shows, in USD")
    reconcile.set_defaults(func=_cmd_reconcile)
