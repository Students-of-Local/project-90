"""`p90 lanes ...` and `p90 factory ...` commands. Imports stay inside the handlers so other commands never pay for them."""
from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from datetime import datetime, timezone


def _money(value) -> str:
    return "-" if value is None else f"{value:.6f}"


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


def _queue_command(args: argparse.Namespace, action) -> int:
    from p90.factory.ledger import LedgerError
    from p90.factory.queue import Queue, QueueError

    try:
        action(Queue())
    except (QueueError, LedgerError) as error:
        print(f"factory {args.factory_cmd}: {error}", file=sys.stderr)
        return 1
    return 0


def _print_families(rows: list[dict]) -> None:
    print(f"{'FAMILY':28s} {'STAGE':10s} {'LANE':11s} {'TRIES':>5s} PARKED")
    for row in rows:
        print(
            f"{row['id']:28s} {row['stage']:10s} {row['lane_last_used'] or '-':11s} "
            f"{row['attempts']:5d} {row['parked_reason']}".rstrip()
        )


def _seeds(value: str) -> tuple[int, ...]:
    return tuple(int(seed) for seed in value.split(","))


def _cmd_add(args: argparse.Namespace) -> int:
    def add(queue) -> None:
        queue.add(args.family, seeds=args.seeds, base=args.base)
        _print_families(queue.rows())

    return _queue_command(args, add)


def _cmd_queue_status(args: argparse.Namespace) -> int:
    def show(queue) -> None:
        rows = queue.rows()
        print(json.dumps(rows, indent=2)) if args.json else _print_families(rows)

    return _queue_command(args, show)


def _cmd_resume(args: argparse.Namespace) -> int:
    module, _, name = (args.runner or "").partition(":")
    if not (module and name):
        print("factory resume: pass --runner module:function (or set P90_FACTORY_RUNNER)", file=sys.stderr)
        return 2
    runner = getattr(importlib.import_module(module), name)
    return _queue_command(args, lambda queue: _print_families(queue.resume(runner, args.family)))


def _register_factory(sub: argparse._SubParsersAction) -> None:
    factory = sub.add_parser("factory", help="Resumable family work queue")
    commands = factory.add_subparsers(dest="factory_cmd", required=True)
    add = commands.add_parser("add", help="Claim a family: create and push its branch")
    add.add_argument("family")
    add.add_argument("--seeds", type=_seeds, default="0,1,2")
    add.add_argument("--base", default="origin/main")
    add.set_defaults(func=_cmd_add)
    status = commands.add_parser("status", help="Stage and parked reason of every family")
    status.add_argument("--json", action="store_true")
    status.set_defaults(func=_cmd_queue_status)
    resume = commands.add_parser("resume", help="Continue every unfinished family from its last finished stage")
    resume.add_argument("--runner", default=os.environ.get("P90_FACTORY_RUNNER"), help="module:function taking a StageContext")
    resume.add_argument("--family")
    resume.set_defaults(func=_cmd_resume)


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
    _register_factory(sub)
