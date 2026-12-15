"""Resume, parking and progress events."""
from __future__ import annotations

import json
import logging
import os
import signal
import subprocess
import sys
import threading
import time
import unittest
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import p90
from p90.factory.ledger import Ledger
from p90.factory.providers import ProviderError, classify
from p90.factory.queue import MAX_ATTEMPTS, REPLY_LOST_RECHECK_SECONDS, STAGES, Queue, QueueError, WebhookProgress
from p90.factory.router import Candidate, NoOpenLane, Router
from tests.test_factory_queue import KEY, QueueHarness, grade, no_auto_rewinds, stage_file, write_cases
from tests.test_factory_router import CFG, CREDIT_A, CREDIT_B, CREDIT_CASCADE, FAKE, HAIKU, NOW, OK
from tests.test_webhook import _RecordingServer, _SlowServer

PATH = os.pathsep.join((str(Path(p90.__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1])))
ONE_LANE = {"draft": ((Candidate(CREDIT_A, HAIKU),),)}
AUTHOR_STAGES = ("spec", "generator", "dev_eval")  # the queue grades, certifies and opens the PR itself
KILLED_RUNNER = """
import os, signal, sys
from p90.factory.ledger import Ledger
from p90.factory.queue import Queue
from tests.test_factory_queue import stage_file, write_cases
from tests.test_factory_resume import paid_call

def runner(ctx):
    write_cases(ctx)
    stage_file(ctx, f"seeds {ctx.seeds}")
    if ctx.stage == "dev_eval":
        paid_call(Ledger(sys.argv[2]), sys.argv[3], ctx)
        (ctx.worktree / "half-written.txt").write_text("partial")
        os.kill(os.getpid(), signal.SIGKILL)

queue = Queue(sys.argv[1], sys.argv[2])
queue.factory_commit = queue.heldout_floor = sys.argv[4]  # the harness's stamp and floor, as in the parent
queue.resume(runner)
"""


def paid_call(ledger: Ledger, log: str, ctx) -> None:
    """One recorded call through the router, with every provider call written to `log`."""
    def caller(*args, **kwargs):
        with open(log, "a") as handle:
            handle.write("call\n")
        return OK

    router = Router(CFG, ONE_LANE, ledger, env=FAKE, caller=caller, now=lambda: NOW)
    router.route("draft", f"evaluate with seeds {ctx.seeds}", 50, family_id=ctx.family_id, stage=ctx.stage)


class ResumeCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.events: list = []
        self.ran: list = []
        self.queue.progress = self.events.append

    def runner(self, ctx) -> None:
        self.ran.append((ctx.stage, ctx.seeds))
        write_cases(ctx)
        stage_file(ctx, f"seeds {ctx.seeds}")

    def test_each_stage_is_committed_and_pushed_before_the_row_moves(self) -> None:
        self.queue.add("f1", seeds=(7, 8))
        self.assertEqual((self.family()["stage"], self.family()["last_commit"]), ("claimed", self.remote_head()))
        seen = []

        def runner(ctx) -> None:
            seen.append((ctx.stage, self.family()["last_commit"] == self.remote_head()))
            self.runner(ctx)

        self.queue.resume(runner)
        self.assertEqual(seen, [(stage, True) for stage in AUTHOR_STAGES])
        self.assertEqual((self.family()["stage"], self.family()["last_commit"]), ("pr", self.remote_head()))
        self.assertEqual(self.git(self.origin, "rev-list", "--count", "main..factory/family-f1"), "7")
        self.assertEqual([e["stage"] for e in self.events if e["status"] == "advanced"], list(STAGES))
        # A2-r1 #46 F10: every stage says it started before its runner runs.
        statuses = [(e["stage"], e["status"]) for e in self.events if e["stage"] != "claimed"]
        self.assertEqual(statuses, [(stage, status) for stage in STAGES[1:] for status in ("started", "advanced")])
        credit_a = self.events[-1]["lanes"][0]
        self.assertEqual((credit_a["lane"], credit_a["spent"], credit_a["remaining"]), (CREDIT_A, "0", "190.00"))

    def test_exhausted_lane_parks_the_family_and_resume_uses_the_next(self) -> None:
        def submit(lane, model, prompt, **kwargs):
            if lane.id == CREDIT_A:
                raise classify(lane, 400, "Your credit balance is too low")
            return "batch"

        router = Router(
            CFG, CREDIT_CASCADE, ledger=self.queue.ledger, env=FAKE, caller=lambda *a, **k: OK, now=lambda: NOW,
            batch=(submit, lambda *a, **k: OK), batch_wait=0,
        )

        def runner(ctx) -> None:
            self.ran.append((ctx.stage, ctx.seeds))
            write_cases(ctx)
            if ctx.stage == "spec":
                router.route("draft", "write it", 50, family_id=ctx.family_id, stage=ctx.stage)

        self.queue.add("f1")
        self.queue.resume(runner)
        # A closed lane is not the stage's fault, so the try is given back.
        self.assertEqual((self.family()["stage"], self.family()["attempts"]), ("claimed", 0))
        self.assertIn(f"lane {CREDIT_A} exhausted", self.family()["parked_reason"])
        self.assertEqual(self.events[-1]["status"], "parked")
        self.queue.resume(runner)
        self.assertEqual((self.family()["stage"], self.family()["lane_last_used"]), ("pr", CREDIT_B))
        self.assertEqual(self.ran[:2], [("spec", (0, 1, 2))] * 2)

    def test_killed_during_dev_eval_reruns_it_from_the_last_commit(self) -> None:
        """A2-r1 #44 F4 and F7: the killed run paid for a call; the rerun gets that reply back."""
        self.queue.add("f1", seeds=(5,))
        self.queue.ledger.append(lane=CREDIT_A, model="m", mode="standard", cost_usd=Decimal("1.25"), family_id="f1")
        log = str(self.root / "provider-calls.log")
        done = subprocess.run(
            [sys.executable, "-c", KILLED_RUNNER, str(self.repo), str(self.state), log, self.start],
            env={**os.environ, "PYTHONPATH": PATH}, timeout=120,
        )
        self.assertEqual(done.returncode, -signal.SIGKILL)
        row = self.family()
        self.assertEqual((row["stage"], row["last_commit"]), ("generator", self.remote_head()))
        worktree = self.state / "worktrees" / "f1"
        self.assertTrue((worktree / "half-written.txt").exists())
        index_lock = worktree / self.git(worktree, "rev-parse", "--git-path", "index.lock")
        index_lock.touch()

        paid = Ledger(self.state).spent(CREDIT_A)
        self.assertGreater(paid, Decimal("1.25"))

        def runner(ctx) -> None:
            if ctx.stage == "dev_eval":
                self.assertFalse((ctx.worktree / "half-written.txt").exists())
                self.assertEqual(self.git(ctx.worktree, "rev-parse", "HEAD"), row["last_commit"])
                paid_call(self.queue.ledger, log, ctx)
            self.runner(ctx)

        self.queue.resume(runner)
        self.assertEqual(self.family()["stage"], "pr", self.family()["parked_reason"])
        self.assertEqual(self.ran[0], ("dev_eval", (5,)))
        self.assertEqual(Path(log).read_text().count("call"), 1)
        self.assertEqual(Ledger(self.state).spent(CREDIT_A), paid)

    def test_a_hold_left_by_a_dead_process_is_charged_at_its_worst_case(self) -> None:
        """A2-r1 #44 F4: the call may have been billed before the kill, so it is never just dropped."""
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait()
        ledger, lane = self.queue.ledger, CFG.lanes[CREDIT_A]
        holds = {}
        for name, meta in (("orphan", {}), ("live", {}), ("batch", {"request_key": "k"})):
            holds[name], _ = ledger.reserve(lane, HAIKU, Decimal("0.40"), now=NOW, family_id="f1", stage="spec", **meta)
        ledger.annotate_hold(holds["orphan"], pid=child.pid)
        ledger.annotate_hold(holds["batch"], pid=child.pid)
        ledger.annotate_hold(holds["live"], pid=os.getppid())
        self.queue.add("f1")
        self.queue.resume(self.runner)
        self.assertEqual(set(ledger.state()["holds"]), {holds["live"], holds["batch"]})
        [row] = ledger.records()
        self.assertEqual((row["hold_id"], Decimal(str(row["cost_usd"])), row["note"][:11]), (holds["orphan"], Decimal("0.4"), "reconciled:"))

    @no_auto_rewinds
    def test_a_stage_that_keeps_failing_is_marked_failed(self) -> None:
        """A2-r1 #44 F6: a try limit, a failed status that resume skips, and counts."""
        def closed(ctx) -> None:
            raise NoOpenLane("draft", [])

        def broken(ctx) -> None:
            self.ran.append(ctx.stage)
            raise ValueError("bad output")

        self.queue.add("f1")
        for _ in range(MAX_ATTEMPTS + 2):
            self.queue.resume(closed)  # a closed lane never uses up a try
        self.assertEqual((self.family()["status"], self.family()["attempts"]), ("queued", 0))
        for _ in range(MAX_ATTEMPTS + 1):
            self.queue.resume(broken)
        self.assertEqual((self.family()["status"], self.ran), ("failed", ["spec"] * MAX_ATTEMPTS))
        self.assertEqual(self.events[-1]["status"], "failed")
        self.assertEqual(self.queue.counts(), {"queued": 0, "running": 0, "done": 0, "failed": 1})

    def test_run_sleeps_until_the_earliest_reset_and_posts_parked(self) -> None:
        """A2-r1 #44 F3: every lane closed means no call, a parked event, and a sleep until the reset."""
        clock = [NOW]
        slept: list[float] = []
        self.queue.now = lambda: clock[0]
        router = Router(CFG, ONE_LANE, self.queue.ledger, env=FAKE, caller=lambda *a, **k: OK, now=lambda: clock[0])

        def runner(ctx) -> None:
            write_cases(ctx)
            if ctx.stage == "spec":
                router.route("draft", "write it", 50, family_id=ctx.family_id, stage=ctx.stage)

        def sleep(seconds: float) -> None:
            slept.append(seconds)
            clock[0] += timedelta(seconds=seconds)

        self.queue.ledger.park(CREDIT_A, NOW + timedelta(hours=2), "usage limit")
        self.queue.add("f1")
        rows = self.queue.run(runner, sleep=sleep)
        self.assertEqual((rows[0]["status"], slept), ("done", [7200.0]))
        parked = [e for e in self.events if e["event"] == "factory.queue"]
        self.assertEqual([(e["status"], e["until"]) for e in parked], [("parked", (NOW + timedelta(hours=2)).isoformat())])
        self.queue.add("f2")
        self.queue.ledger.mark_exhausted(CREDIT_A, "credit balance too low")
        rows = self.queue.run(runner, sleep=sleep)
        self.assertEqual(([r["status"] for r in rows], slept, self.events[-1]["until"]), (["done", "queued"], [7200.0], None))

    def test_a_lost_reply_is_a_failed_try_and_never_bought_again_at_once(self) -> None:
        """A2-r2 M1: the hold stays for reconcile, and the stage waits before it pays again."""
        clock, slept, calls = [NOW], [], []
        self.queue.now = lambda: clock[0]
        two_lanes = {"draft": ((Candidate(CREDIT_A, HAIKU), Candidate(CREDIT_B, "gemini-3.8-flash")),)}

        def caller(lane, *args, **kwargs):
            calls.append((lane.id, clock[0]))
            if len(calls) == 1:
                raise ProviderError("timeout", "no reply in time", maybe_billed=True)
            return OK

        router = Router(CFG, two_lanes, self.queue.ledger, env=FAKE, caller=caller, now=lambda: clock[0])

        def runner(ctx) -> None:
            write_cases(ctx)
            if ctx.stage == "spec":
                router.route("draft", "write it", 50, family_id=ctx.family_id, stage=ctx.stage)

        def sleep(seconds: float) -> None:
            slept.append(seconds)
            clock[0] += timedelta(seconds=seconds)

        self.queue.add("f1")
        rows = self.queue.resume(runner)
        self.assertEqual((rows[0]["stage"], rows[0]["attempts"]), ("claimed", 1))
        self.assertIn("reply lost", rows[0]["parked_reason"])
        self.queue.resume(runner)  # straight away: nothing is sent
        self.assertEqual(calls, [(CREDIT_A, NOW)])
        self.assertEqual(len(self.queue.ledger.state()["holds"]), 1)
        rows = self.queue.run(runner, sleep=sleep)
        self.assertEqual((rows[0]["status"], slept), ("done", [float(REPLY_LOST_RECHECK_SECONDS)]))
        self.assertEqual([lane for lane, _ in calls], [CREDIT_A, CREDIT_A])
        self.assertEqual(calls[1][1], NOW + timedelta(seconds=REPLY_LOST_RECHECK_SECONDS))

    def test_stop_after_the_commit_does_not_rerun_the_stage(self) -> None:
        self.queue.add("f1")
        hidden = self.origin.with_name("hidden.git")

        def offline(ctx) -> None:
            self.runner(ctx)
            self.origin.rename(hidden)

        self.queue.resume(offline)
        self.assertEqual((self.family()["stage"], self.family()["parked_reason"][:15]), ("claimed", "git push failed"))
        hidden.rename(self.origin)
        self.queue.resume(self.runner)
        self.assertEqual([stage for stage, _ in self.ran], list(AUTHOR_STAGES))
        self.assertEqual(self.family()["stage"], "pr")
        with self.assertRaises(QueueError):
            self.queue.resume(self.runner, "no-such-family")

    def test_stage_changes_reach_the_webhook_with_lane_amounts(self) -> None:
        queue = Queue(self.repo, self.state, cfg=CFG, env=FAKE, grader=grade)
        queue.ledger.append(lane=CREDIT_A, model="m", mode="standard", cost_usd=Decimal("1.5"))

        def parks_once(ctx) -> None:
            if ctx.stage == "spec" and not self.ran:
                self.ran.append(ctx.stage)
                raise QueueError(f"lane {CREDIT_A} exhausted: credit")
            self.runner(ctx)

        with _RecordingServer() as hub:
            os.environ.update(P90_WEBHOOK_TOKEN="fixture-not-real", P90_WEBHOOK_URL=hub.url)
            queue.add("f1")
            queue.resume(parks_once)
            queue.resume(parks_once)
            self.assertTrue(queue.progress.flush(10))
        bodies = [request["body"] for request in hub.requests if request["body"]["status"] != "started"]
        self.assertEqual([body["stage"] for body in bodies], [
            "claimed", "blocked", "authoring", "authoring", "dev_eval", "heldout_eval", "certified", "pr_open",
        ])
        self.assertEqual({body["group_id"] for body in bodies}, {"f1"})
        self.assertIn(f"f1 spec refused: lane {CREDIT_A} exhausted: credit; trying again (try 1 of 3)", bodies[1]["note"])
        self.assertIn(f"{CREDIT_A} spent 1.5 left 188.50", bodies[1]["note"])
        self.assertIn("cerebras spent 0 left no cap", bodies[1]["note"])
        for value in FAKE.values():
            self.assertNotIn(value, json.dumps(bodies))

    def test_an_unreachable_webhook_is_logged_and_the_work_goes_on(self) -> None:
        os.environ.update(P90_WEBHOOK_TOKEN="fixture-not-real", P90_WEBHOOK_URL="http://127.0.0.1:9/hook")
        queue = Queue(self.repo, self.state, cfg=CFG, env=FAKE, grader=grade)
        with self.assertLogs("p90.factory", logging.WARNING) as logs:
            queue.add("f1")
            self.assertTrue(queue.progress.flush(10))
        self.assertEqual(queue.row("f1")["stage"], "claimed")
        self.assertIn("progress event not sent: request_failed", logs.output[0])
        self.assertNotIn("fixture-not-real", "".join(logs.output))

    def test_a_silent_hub_never_holds_up_the_work(self) -> None:
        """A2-r1 #46 F1: sends run in the background; a full backlog drops events instead of waiting."""
        with _SlowServer() as hub:
            os.environ.update(P90_WEBHOOK_TOKEN="fixture-not-real", P90_WEBHOOK_URL=hub.url)
            queue = Queue(self.repo, self.state, cfg=CFG, env=FAKE, grader=grade)
            # Time only caller-side webhook work. Runner and Git latency vary with CI load.
            progress = queue.progress
            elapsed = 0.0

            def timed_progress(event):
                nonlocal elapsed
                start = time.monotonic()
                progress(event)
                elapsed += time.monotonic() - start

            queue.progress = timed_progress
            queue.add("f1")
            self.assertTrue(hub.received.wait(6), "no webhook reached the silent hub")
            queue.resume(self.runner)
            self.assertEqual(queue.row("f1")["stage"], "pr")
            self.assertLess(elapsed, 6)
            self.assertFalse(progress.flush(0), "no outstanding send while the hub is silent")
            hub.stop.set()
            self.assertTrue(progress.flush(10))

    def test_a_full_backlog_drops_events_and_says_so(self) -> None:
        gate, sent = threading.Event(), []

        def send(payload, **kwargs):
            gate.wait(10)
            sent.append(payload)
            return {"sent": True}

        progress = WebhookProgress(send, backlog=2)
        event = {"event": "factory.stage", "family_id": "f1", "stage": "spec", "status": "started", "reason": "", "lanes": []}
        with self.assertLogs("p90.factory", logging.WARNING) as logs:
            progress(event)
            while progress.events.qsize():  # the sender holds the first one
                time.sleep(0.01)
            for _ in range(3):
                progress(event)
        gate.set()
        self.assertTrue(progress.flush(5))
        self.assertEqual((len(sent), logs.output), (3, ["WARNING:p90.factory:progress event dropped: the webhook is behind"]))

    def test_no_key_value_reaches_the_queue_the_remote_or_the_logs(self) -> None:
        def writes_key(ctx) -> None:
            stage_file(ctx, f"token {KEY}")
            self.git(ctx.worktree, "add", "-A")
            self.git(ctx.worktree, "commit", "-q", "-m", "runner's own commit")

        def raises_key(ctx) -> None:
            raise ValueError(KEY)

        def bad_hook(event) -> None:
            raise RuntimeError(KEY)

        self.queue.add("f1")
        with self.assertLogs("p90.factory", logging.WARNING) as logs:
            self.queue.progress = bad_hook
            self.queue.resume(writes_key)
            self.assertIn("credential", self.family()["parked_reason"])
            self.queue.resume(raises_key)
        self.assertEqual((self.family()["stage"], self.family()["parked_reason"]), ("claimed", "ValueError"))
        seen = "\n".join(logs.output) + self.git(self.origin, "log", "--all", "-p")
        seen += "".join(
            path.read_bytes().decode("latin-1") for path in self.state.rglob("*") if path.is_file()
        )
        self.assertNotIn(KEY, seen)


if __name__ == "__main__":
    unittest.main()
