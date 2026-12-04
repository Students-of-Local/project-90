"""A stop never cuts held-out grading short: it waits for a protected stage (heldout, certified, pr) to finish."""
from __future__ import annotations

import fcntl
import os
import signal
import threading
import time

from p90.factory import daemon as d
from p90.factory.queue import QUEUE_STAGES, STAGES, STOPPED_REASON, HeldoutFailed, Stopping
from tests.test_factory_queue import QueueHarness, grade, write_cases

AUTHOR_STAGES = tuple(stage for stage in STAGES[1:] if stage not in QUEUE_STAGES)


class GracefulStopCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.started: list[tuple[str, str]] = []
        self.events: list[tuple[str, str, str, str]] = []
        self.ran: list[tuple[str, str]] = []  # (family, stage) for every runner and grader call
        self.queue.progress = self.record
        self.waits: list[float] = []

    def record(self, event: dict) -> None:
        if event["event"] == "factory.stage":
            self.events.append((event["family_id"], event["stage"], event["status"], event["reason"]))
            if event["status"] == "started":
                self.started.append((event["family_id"], event["stage"]))

    def daemon(self, runner) -> d.Daemon:
        daemon = d.Daemon(self.queue, runner, env={d.DISK_ENV: "0", d.MEMORY_ENV: "0"}, meminfo=self.root / "none")

        def wait(seconds: float) -> bool:
            self.waits.append(seconds)
            if not daemon.stopped.is_set():
                raise AssertionError("the daemon kept running after the pass")
            return True

        daemon.wait = wait
        return daemon

    def sigterm(self, daemon: d.Daemon, count: int = 1) -> None:
        """Send SIGTERM to this process `count` times, each after the handler ran for the one before."""
        for _ in range(count):
            handled = len(self.deferred_lines())
            os.kill(os.getpid(), signal.SIGTERM)
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline and not (daemon.stopped.is_set() and len(self.deferred_lines()) > handled):
                time.sleep(0.01)

    def deferred_lines(self) -> list[str]:
        return [r.getMessage() for r in getattr(self, "logs", []) if r.getMessage().startswith("stop deferred")]

    def runner(self, ctx) -> None:
        self.assertIsNone(self.queue.protected)  # author stages are never protected
        self.ran.append((ctx.family_id, ctx.stage))
        write_cases(ctx)

    def serve(self, daemon: d.Daemon) -> list:
        """Run the daemon, keeping every p90.factory log record in `self.logs` as it is written."""
        with self.assertLogs("p90.factory", level="INFO") as captured:
            self.logs = captured.records
            daemon.serve()
        return captured.records

    def grader_signalling_at(self, target: str, daemon_box: list, *, count: int = 1, then: BaseException | None = None):
        def grader(ctx) -> None:
            self.ran.append((ctx.family_id, ctx.stage))
            self.assertEqual(self.queue.protected, (ctx.stage, ctx.family_id))
            if ctx.stage == target and ctx.family_id == "f1":
                self.sigterm(daemon_box[0], count)
                self.assertTrue(daemon_box[0].stopped.is_set())
                if then is not None:
                    raise then
            grade(ctx)  # the stage runs to its normal end after the deferred stop
        return grader

    def deferred_stop_at(self, target: str, *, count: int = 1, then: BaseException | None = None) -> list:
        box: list[d.Daemon] = []
        self.queue.grader = self.grader_signalling_at(target, box, count=count, then=then)
        box.append(self.daemon(self.runner))
        records = self.serve(box[0])
        self.assertIsNone(self.queue.protected)
        return records

    def assert_deferred(self, records, target: str, count: int = 1) -> None:
        warnings = [r.getMessage() for r in records if r.levelname == "WARNING"]
        self.assertEqual(warnings, [f"stop deferred until the {target} stage of f1 finishes"] * count)
        self.assertEqual(records[-1].getMessage(), "factory daemon stopped")
        self.assertEqual(self.waits, [d.IDLE_SECONDS])  # one pass, then the stop ends the loop
        upto = STAGES[1:STAGES.index(target) + 1]
        self.assertEqual(self.started, [("f1", stage) for stage in upto])  # no further stage starts
        self.assertEqual(self.ran, [("f1", stage) for stage in upto])
        self.assertNotIn("stopped", [event[2] for event in self.events])

    # Case 1
    def test_case1_a_signal_during_heldout_is_deferred_and_the_stage_finishes(self) -> None:
        self.queue.add("f1")
        records = self.deferred_stop_at("heldout")
        self.assert_deferred(records, "heldout")
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]), ("heldout", "queued", 0, ""))
        self.assertNotEqual(row["parked_reason"], STOPPED_REASON)
        self.assertIn(("f1", "heldout", "advanced", ""), self.events)

    # Case 2
    def test_case2_a_signal_during_certified_is_deferred_and_the_stage_finishes(self) -> None:
        self.queue.add("f1")
        self.assert_deferred(self.deferred_stop_at("certified"), "certified")
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]), ("certified", "queued", 0, ""))
        self.assertIn(("f1", "certified", "advanced", ""), self.events)

    def test_case2_a_signal_during_pr_is_deferred_and_the_stage_finishes(self) -> None:
        self.queue.add("f1")
        self.assert_deferred(self.deferred_stop_at("pr"), "pr")
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]), ("pr", "done", 0, ""))
        self.assertIn(("f1", "pr", "advanced", ""), self.events)

    # Case 3
    def test_case3_a_signal_during_spec_stops_at_once_and_gives_the_try_back(self) -> None:
        self.queue.add("f1")
        box: list[d.Daemon] = []

        def runner(ctx) -> None:
            self.runner(ctx)
            if ctx.stage == "spec":
                os.kill(os.getpid(), signal.SIGTERM)
                time.sleep(5)  # the handler's Stopping cuts this short
                self.fail("the stop did not cut the author stage short")

        box.append(self.daemon(runner))
        records = self.serve(box[0])
        self.assertEqual([r.getMessage() for r in records if r.levelname == "WARNING"], [])
        self.assertEqual(records[-1].getMessage(), "factory daemon stopped")
        self.assertEqual(self.waits, [])  # Stopping ended serve from inside the pass
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]),
                         ("claimed", "queued", 0, STOPPED_REASON))
        self.assertEqual(self.events[-1], ("f1", "spec", "stopped", "try given back"))
        self.assertEqual(self.ran, [("f1", "spec")])

    def test_case3_a_direct_signal_in_every_author_stage_raises_stopping(self) -> None:
        daemon = self.daemon(self.runner)
        for stage in AUTHOR_STAGES:
            with self.subTest(stage=stage):
                daemon.stopped.clear()
                daemon._in_pass = True
                self.assertIsNone(self.queue.protected)
                with self.assertRaises(Stopping):
                    daemon._on_signal(signal.SIGTERM, None)

    # Case 4
    def test_case4_two_signals_during_heldout_are_both_deferred(self) -> None:
        self.queue.add("f1")
        records = self.deferred_stop_at("heldout", count=2)
        self.assert_deferred(records, "heldout", count=2)
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]), ("heldout", "queued", 0, ""))

    # Case 5
    def test_case5_heldout_failed_after_the_signal_fails_the_family_as_without_it(self) -> None:
        self.queue.add("f1")
        self.queue.add("f2")
        verdict = "held-out: 2 of 30 trials failed"
        records = self.deferred_stop_at("heldout", then=HeldoutFailed(verdict))
        self.assertEqual([r.getMessage() for r in records if r.levelname == "WARNING"],
                         ["stop deferred until the heldout stage of f1 finishes"])
        self.assertEqual(records[-1].getMessage(), "factory daemon stopped")
        self.assertEqual(self.started, [("f1", stage) for stage in STAGES[1:STAGES.index("heldout") + 1]])
        signalled = self.family()
        self.assertEqual(self.queue.row("f2")["stage"], "claimed")  # the stop held: f2 never started

        def failing(ctx) -> None:  # the same failure with no signal, for the control
            self.ran.append((ctx.family_id, ctx.stage))
            if ctx.stage == "heldout":
                raise HeldoutFailed(verdict)
            grade(ctx)

        self.queue.grader = failing
        self.queue.resume(self.runner, "f2")
        control = self.queue.row("f2")
        fields = ("stage", "status", "attempts", "parked_reason")
        self.assertEqual([signalled[f] for f in fields], [control[f] for f in fields])
        self.assertEqual(signalled["status"], "failed")
        self.assertEqual(signalled["parked_reason"], verdict)

    # Case 6
    def test_case6_a_signal_while_idle_stops_as_today(self) -> None:
        self.queue.add("f1")
        self.queue.grader = grade
        daemon = d.Daemon(self.queue, self.runner, env={d.DISK_ENV: "0", d.MEMORY_ENV: "0"}, meminfo=self.root / "none")
        real_wait = daemon.wait

        def wait(seconds: float) -> bool:
            self.waits.append(seconds)
            self.assertFalse(daemon._in_pass)
            os.kill(os.getpid(), signal.SIGTERM)  # idle: the handler only sets the flag
            return real_wait(seconds)

        daemon.wait = wait
        started = time.monotonic()
        records = self.serve(daemon)
        self.assertLess(time.monotonic() - started, 30)
        self.assertEqual([r.getMessage() for r in records if r.levelname == "WARNING"], [])
        self.assertEqual(records[-1].getMessage(), "factory daemon stopped")
        self.assertEqual((self.waits, self.family()["stage"], self.family()["status"]), ([d.IDLE_SECONDS], "pr", "done"))

    # Case 7
    def test_case7_after_a_deferred_heldout_stop_a_family_queued_at_spec_never_starts(self) -> None:
        self.queue.add("f1")
        self.queue.add("f2")  # its next stage is spec
        records = self.deferred_stop_at("heldout")
        self.assert_deferred(records, "heldout")
        self.assertNotIn("f2", {family for family, _ in self.started})
        f2 = self.queue.row("f2")
        self.assertEqual((f2["stage"], f2["status"], f2["attempts"]), ("claimed", "queued", 0))

    # Review round 1: the protected window is the held-out lock through the commit
    def test_a_stop_while_waiting_for_the_heldout_lock_stops_at_once(self) -> None:
        self.queue.add("f1")
        folder = self.queue.directory / "locks"
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        held = os.open(folder / "heldout.lock", os.O_RDWR | os.O_CREAT, 0o600)
        fcntl.flock(held, fcntl.LOCK_EX)  # another worker is grading
        released = threading.Event()

        def release() -> None:
            if not released.is_set():
                released.set()
                os.close(held)

        self.addCleanup(release)
        threading.Timer(5, release).start()  # a deferred stop would block here: fail, don't hang
        real_lock = self.queue._lock

        def lock(name, *, wait):
            if name == "heldout":
                self.assertIsNone(self.queue.protected)  # waiting is not grading
                threading.Timer(0.2, os.kill, (os.getpid(), signal.SIGTERM)).start()
            return real_lock(name, wait=wait)

        self.queue._lock = lock
        self.queue.grader = self.grader_signalling_at("never", [])
        records = self.serve(self.daemon(self.runner))
        self.assertFalse(released.is_set(), "the stop waited for the other worker's lock")
        self.assertEqual([r.getMessage() for r in records if r.levelname == "WARNING"], [])
        self.assertEqual(records[-1].getMessage(), "factory daemon stopped")
        self.assertEqual(self.waits, [])  # Stopping ended serve from inside the pass
        self.assertNotIn(("f1", "heldout"), self.ran)  # the grader never ran
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]),
                         ("dev_eval", "queued", 1, STOPPED_REASON))
        self.assertEqual(self.events[-1], ("f1", "heldout", "stopped", "try kept"))
        self.assertIsNone(self.queue.protected)

    def test_a_signal_after_grading_before_the_commit_is_deferred(self) -> None:
        self.queue.add("f1")
        box: list[d.Daemon] = []
        self.queue.grader = self.grader_signalling_at("never", box)
        real_commit = self.queue._commit

        def commit(worktree, family_id, stage, parent):
            if stage == "heldout":
                self.assertEqual(self.queue.protected, ("heldout", "f1"))  # still set after the grader returned
                self.sigterm(box[0])
            return real_commit(worktree, family_id, stage, parent)

        self.queue._commit = commit
        box.append(self.daemon(self.runner))
        records = self.serve(box[0])
        self.assertIsNone(self.queue.protected)
        self.assert_deferred(records, "heldout")
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]), ("heldout", "queued", 0, ""))
