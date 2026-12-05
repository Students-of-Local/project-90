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


def _queue_command(args: argparse.Namespace, action, *, grader=None, credits: bool = False, land: bool = False) -> int:
    from p90.factory.credits import CreditsEmitter, stop_all
    from p90.factory.land import PrLander
    from p90.factory.lanes import ConfigError
    from p90.factory.ledger import LedgerError
    from p90.factory.queue import WEBHOOK_DEADLINE_SECONDS, Queue, QueueError
    from p90.factory.sample import SampleEmitter

    queue = Queue(grader=grader)
    emitter = CreditsEmitter(queue) if credits else None  # the board's credits, while the work runs
    dial = SampleEmitter(queue) if credits else None  # the sample dial and the stage strip, likewise
    lander = PrLander(queue) if land else None  # auto-syncs and merges green certified family PRs
    try:
        if emitter:
            emitter.start()
        if dial:
            dial.start()
        if lander:
            lander.start()
        action(queue)
    except ConfigError as error:
        print(f"factory {args.factory_cmd}: {error}", file=sys.stderr)
        return 2
    except (QueueError, LedgerError) as error:
        print(f"factory {args.factory_cmd}: {error}", file=sys.stderr)
        return 1
    finally:
        stop_all(*(poster for poster in (emitter, dial, lander) if poster))  # all signalled, then one shared deadline
        flush = getattr(queue.progress, "flush", None)
        if flush:
            flush(WEBHOOK_DEADLINE_SECONDS)  # a silent hub delays the exit by at most this
    return 0


def _print_families(queue, rows: list[dict]) -> None:
    """One line per family; FACTORY is the short P90-Factory commit of its latest stage commit."""
    from p90.factory.queue import short_factory

    rows = _with_factory(queue, rows)
    print(f"{'FAMILY':28s} {'STAGE':10s} {'LANE':11s} {'TRIES':>5s} {'FACTORY':12s} PARKED")
    for row in rows:
        print(
            f"{row['id']:28s} {row['stage']:10s} {row['lane_last_used'] or '-':11s} "
            f"{row['attempts']:5d} {short_factory(row['factory_commit']):12s} {row['parked_reason']}".rstrip()
        )


def _with_factory(queue, rows: list[dict]) -> list[dict]:
    """The rows, each with `factory_commit`: the full P90-Factory value, "" when its commit has none."""
    factories = queue.factory_commits(rows)
    return [{**row, "factory_commit": factories[row["id"]]} for row in rows]


def _seeds(value: str) -> tuple[int, ...]:
    return tuple(int(seed) for seed in value.split(","))


def _cmd_add(args: argparse.Namespace) -> int:
    def add(queue) -> None:
        queue.add(args.family, seeds=args.seeds, base=args.base)
        _print_families(queue, queue.rows())

    return _queue_command(args, add)


def _cmd_queue_status(args: argparse.Namespace) -> int:
    def show(queue) -> None:
        from p90.factory.daemon import paused_line

        from p90.factory.queue import heldout_only_line

        for line in (paused_line(queue.directory), heldout_only_line(queue.directory)):
            if line:  # stderr under --json, so stdout stays JSON
                print(line, file=sys.stderr if args.json else sys.stdout)
        rows = queue.rows()
        print(json.dumps(_with_factory(queue, rows), indent=2)) if args.json else _print_families(queue, rows)

    return _queue_command(args, show)


def _cmd_retry(args: argparse.Namespace) -> int:
    def retry(queue) -> None:
        from p90.factory.queue import MAX_RETRIES

        number, stage = queue.retry(args.family, args.reason)
        print(f"retried {args.family} at {stage} (retry {number} of {MAX_RETRIES})")

    return _queue_command(args, retry)


def _cmd_rewind(args: argparse.Namespace) -> int:
    def rewind(queue) -> None:
        commit = queue.rewind(args.family, args.reason)
        print(f"rewound {args.family} to claimed at {commit[:12]}")

    return _queue_command(args, rewind)


def _cmd_prune(args: argparse.Namespace) -> int:
    def prune(queue) -> None:
        for family_id, result in queue.prune_all(dry_run=args.dry_run):
            print(f"{family_id}: {result}")

    return _queue_command(args, prune)


def _load(kind: str, spec: str):
    module, _, name = spec.partition(":")
    if not (module and name):
        raise LookupError(f"{kind} must be module:function")
    try:
        return getattr(importlib.import_module(module), name)
    except (ImportError, AttributeError) as error:
        raise LookupError(f"cannot load {kind} {spec}: {type(error).__name__}") from None


def _runner_and_grader(args: argparse.Namespace):
    if not args.runner:
        print(f"factory {args.factory_cmd}: pass --runner module:function (or set P90_FACTORY_RUNNER)", file=sys.stderr)
        return None
    try:
        # Without a grader, families stop before the held-out stage with a parked reason.
        return _load("runner", args.runner), _load("grader", args.grader) if args.grader else None
    except LookupError as error:
        print(f"factory {args.factory_cmd}: {error}", file=sys.stderr)
        return None


def _cmd_resume(args: argparse.Namespace) -> int:
    loaded = _runner_and_grader(args)
    if loaded is None:
        return 2
    runner, grader = loaded
    if args.loop:
        if args.family:
            print("factory resume: --loop works on every family; drop --family", file=sys.stderr)
            return 2
        return _queue_command(args, lambda queue: _print_families(queue, queue.run(runner)), grader=grader, credits=True)
    return _queue_command(
        args, lambda queue: _print_families(queue, queue.resume(runner, args.family)), grader=grader, credits=True,
    )


def _cmd_daemon(args: argparse.Namespace) -> int:
    import logging

    from p90.factory.daemon import Daemon, read_floors, start_paused

    loaded = _runner_and_grader(args)
    if loaded is None:
        return 2
    try:
        read_floors(os.environ)  # read again by the daemon; a bad value stops here, before any work
    except ValueError as error:
        print(f"factory daemon: {error}", file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")

    def serve(queue) -> None:
        if args.start_paused:
            start_paused(queue.directory, queue.ledger.redact)
        Daemon(queue, loaded[0]).serve()

    return _queue_command(args, serve, grader=loaded[1], credits=True, land=True)


def _cmd_land(args: argparse.Namespace) -> int:
    import logging

    from p90.factory.land import land_once

    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")
    try:
        results = land_once(max_steps=args.max_steps)
    except RuntimeError as error:
        print(f"factory land: {error}", file=sys.stderr)
        return 1
    for res in results:
        label = f"PR #{res.pr} ({res.family_id})" if res.pr is not None else "queue"
        suffix = f": {res.detail}" if res.detail else ""
        print(f"{res.action} {label}{suffix}")
    return 0


def _cmd_pause(args: argparse.Namespace) -> int:
    from p90.factory.daemon import pause
    from p90.factory.lanes import ConfigError
    from p90.factory.ledger import Ledger, state_dir

    try:
        redact = Ledger().redact
    except ConfigError as error:  # without the lanes config the reason cannot be redacted
        print(f"factory pause: {error}", file=sys.stderr)
        return 2
    pause(state_dir(), args.reason or "paused by hand", redact)
    print("paused")
    return 0


def _cmd_unpause(args: argparse.Namespace) -> int:
    from p90.factory.daemon import unpause
    from p90.factory.ledger import state_dir

    print("unpaused" if unpause(state_dir()) else "not paused")
    return 0


def _cmd_heldout_only(args: argparse.Namespace) -> int:
    from p90.factory.ledger import state_dir
    from p90.factory.queue import QueueError, clear_heldout_only, heldout_only_line, write_heldout_only

    directory = state_dir()
    if args.clear:
        clear_heldout_only(directory)
    elif args.set is not None:
        try:
            write_heldout_only(directory, args.set.split(","))
        except QueueError as error:
            print(f"factory heldout-only: {error}", file=sys.stderr)
            return 2
    print(heldout_only_line(directory))
    return 0


def _runner_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--runner", default=os.environ.get("P90_FACTORY_RUNNER"), help="module:function taking a StageContext")
    parser.add_argument(
        "--grader", default=os.environ.get("P90_FACTORY_GRADER"),
        help="module:function taking a GradeContext; runs the held-out, certified and pr stages, never the runner",
    )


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
    _runner_options(resume)
    resume.add_argument("--family")
    resume.add_argument(
        "--loop", action="store_true", help="keep going, sleeping while every lane is closed, until done or stuck",
    )
    resume.set_defaults(func=_cmd_resume)
    daemon = commands.add_parser("daemon", help="Run the queue forever, honoring the pause switch, until SIGTERM")
    _runner_options(daemon)
    daemon.add_argument("--start-paused", action="store_true", help="pause the first boot with reason 'installed'")
    daemon.set_defaults(func=_cmd_daemon)
    retry = commands.add_parser(
        "retry", help="Requeue a family that failed before held-out grading or at the certified stage, with a logged reason (at most 2)",
    )
    retry.add_argument("family")
    retry.add_argument("--reason", required=True, help="one printable line, 1 to 200 characters, kept in retries.jsonl; run under pass-cli run so it is checked "
                       "for credential values")
    retry.set_defaults(func=_cmd_retry)
    rewind = commands.add_parser(
        "rewind", help="Send a family before held-out grading back to claimed, so spec, generator and dev_eval run "
                       "again, with a logged reason",
    )
    rewind.add_argument("family")
    rewind.add_argument("--reason", required=True, help="one printable line, 1 to 200 characters, kept in rewinds.jsonl; "
                        "run under pass-cli run so it is checked for credential values")
    rewind.set_defaults(func=_cmd_rewind)
    prune = commands.add_parser(
        "prune", help="Remove the worktrees of done, failed and held families (branches stay; a rerun rebuilds them)",
    )
    prune.add_argument("--dry-run", action="store_true", help="list what would be pruned and delete nothing")
    prune.set_defaults(func=_cmd_prune)
    pause = commands.add_parser("pause", help="Stop the daemon starting new stages")
    pause.add_argument("--reason", help="posted to the public live feed (first 120 characters): no case text")
    pause.set_defaults(func=_cmd_pause)
    commands.add_parser("unpause", help="Let the daemon start stages again").set_defaults(func=_cmd_unpause)
    only = commands.add_parser(
        "heldout-only", help="Show or set the families that may start held-out grading (no flag: show the list)",
    )
    choice = only.add_mutually_exclusive_group()
    choice.add_argument("--set", metavar="IDS", help="comma-separated family ids; every other family waits at dev_eval, "
                        "and a listed one must also be built on the factory floor")
    choice.add_argument("--clear", action="store_true",
                        help="remove the list: every family built on the factory floor or later may start held-out")
    only.set_defaults(func=_cmd_heldout_only)
    land = commands.add_parser(
        "land", help="Refresh or merge the oldest certified factory/family-* PR (FIFO, under host lock)",
    )
    land.add_argument("--max-steps", type=int, default=5, help="maximum merges/refreshes per invocation")
    land.set_defaults(func=_cmd_land)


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
    _register_factory(sub)
