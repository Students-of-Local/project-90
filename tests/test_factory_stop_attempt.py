"""A stop at an author stage always gives its try back; a held-out stop, a failure or a kill keeps it."""
from __future__ import annotations

import json
import shutil

from p90.factory.author import protocol
from p90.factory.family import family_sha256
from p90.factory.grade import Grader
from p90.factory.queue import MAX_ATTEMPTS, STOPPED_REASON, QueueError, Stopping
from p90.factory.router import LaneExhausted
from tests.factory_family_fixtures import FAMILY_ID, MANIFEST, ROOT, family, skill_files
from tests.test_factory_queue import QueueHarness, no_auto_rewinds, stage_file, write_cases


class StopHarness(QueueHarness):
    FID = "f1"

    def setUp(self) -> None:
        super().setUp()
        self.ran: list[str] = []
        self.events: list[tuple[str, str, str]] = []
        self.queue.progress = lambda event: self.events.append(
            (event.get("stage"), event.get("status"), event.get("reason"))) if event["event"] == "factory.stage" else None

    def runner(self, ctx) -> None:
        self.ran.append(ctx.stage)
        write_cases(ctx)
        stage_file(ctx, f"seeds {ctx.seeds}")

    def where(self) -> tuple:
        row = self.queue.row(self.FID)
        return row["stage"], row["status"], row["attempts"]

    def worktree(self):
        return self.state / "worktrees" / self.FID


class StopKeepsAttempt(StopHarness):
    def setUp(self) -> None:
        super().setUp()
        self.queue.add("f1")

    def raising_at(self, stage: str, *errors: BaseException):
        """A runner that raises the next of `errors` each time it reaches `stage`, then runs normally."""
        left = list(errors)

        def runner(ctx) -> None:
            if ctx.stage == stage and left:
                self.ran.append(ctx.stage)
                stage_file(ctx, "half written")
                (ctx.worktree / "half-written.txt").write_text("partial")
                raise left.pop(0)
            self.runner(ctx)
        return runner

    def test_a_stop_in_the_runner_gives_the_try_back_and_the_stage_runs_again(self) -> None:
        runner = self.raising_at("spec", ValueError("bad output"), Stopping())
        self.queue.resume(runner)  # a real failure first, so the given-back count is not just zero
        self.assertEqual(self.where(), ("claimed", "queued", 1))
        with self.assertRaises(Stopping):
            self.queue.resume(runner)
        self.assertEqual(self.where(), ("claimed", "queued", 1))
        self.assertEqual((self.family()["parked_reason"], self.events[-1]), (STOPPED_REASON, ("spec", "stopped", "try given back")))
        self.assertFalse((self.worktree() / "half-written.txt").exists())  # the guard's restore ran
        self.queue.resume(runner)
        self.assertEqual((self.where(), self.ran[:3]), (("pr", "done", 0), ["spec", "spec", "spec"]))

    def test_repeated_stops_at_an_author_stage_never_consume_tries_or_fail(self) -> None:
        stops = MAX_ATTEMPTS + 2
        runner = self.raising_at("generator", *[Stopping() for _ in range(stops)])
        for _ in range(stops):
            with self.assertRaises(Stopping):
                self.queue.resume(runner)
            self.assertEqual(self.where(), ("spec", "queued", 0))
            self.assertEqual(self.family()["parked_reason"], STOPPED_REASON)
        self.assertEqual(self.ran.count("generator"), stops)
        self.assertEqual([e[2] for e in self.events if e[1] == "stopped"], ["try given back"] * stops)
        # After any number of mid-stage stops, the family still runs and finishes cleanly.
        self.queue.resume(runner)
        self.assertEqual(self.where(), ("pr", "done", 0))

    @no_auto_rewinds
    def test_repeated_stops_preserve_full_real_tries_and_real_failures_still_fail_at_max(self) -> None:
        errors = [
            Stopping(), Stopping(), Stopping(), Stopping(),
            QueueError("gate failed 1"),
            Stopping(), Stopping(),
            QueueError("gate failed 2"),
            Stopping(),
            QueueError("gate failed 3"),
        ]
        expected_attempts = [0, 0, 0, 0, 1, 1, 1, 2, 2, MAX_ATTEMPTS]
        runner = self.raising_at("generator", *errors)
        for idx, (err, attempts) in enumerate(zip(errors, expected_attempts)):
            if isinstance(err, Stopping):
                with self.assertRaises(Stopping):
                    self.queue.resume(runner)
                self.assertEqual(self.where(), ("spec", "queued", attempts))
            else:
                self.queue.resume(runner)
                status = "failed" if idx == len(errors) - 1 else "queued"
                self.assertEqual(self.where(), ("spec", status, attempts))
        self.assertEqual([e[2] for e in self.events if e[1] == "stopped"], ["try given back"] * 7)

    def test_a_stop_after_a_finished_try_is_free_again(self) -> None:
        runner = self.raising_at("spec", Stopping(), ValueError("bad output"), Stopping())
        for expected in (0, 1, 1):
            try:
                self.queue.resume(runner)
            except Stopping:
                pass
            self.assertEqual(self.where(), ("claimed", "queued", expected))

    def test_a_stop_between_counting_and_starting_the_stage_gives_the_try_back(self) -> None:
        emit = self.queue._emit

        def stop_on_start(family_id, stage, status, reason=""):
            if status == "started":
                raise Stopping
            emit(family_id, stage, status, reason)

        self.queue._emit = stop_on_start
        with self.assertRaises(Stopping):
            self.queue.resume(self.runner)
        self.assertEqual((self.where(), self.ran), (("claimed", "queued", 0), []))
        self.queue._emit = emit
        self.queue.resume(self.runner)
        self.assertEqual(self.where(), ("pr", "done", 0))

    def test_a_stop_after_the_commit_gives_the_try_back_and_advances_on_the_committed_stage(self) -> None:
        commit = self.queue._commit

        def commit_then_stop(worktree, family_id, stage, parent):
            commit(worktree, family_id, stage, parent)
            if stage == "spec":
                raise Stopping

        self.queue._commit = commit_then_stop
        with self.assertRaises(Stopping):
            self.queue.resume(self.runner)
        self.assertEqual((self.where(), self.ran), (("claimed", "queued", 0), ["spec"]))
        self.queue._commit = commit
        self.queue.resume(self.runner)
        self.assertEqual(self.where(), ("pr", "done", 0))
        self.assertEqual(self.ran.count("spec"), 1)  # the committed spec was pushed, not run again

    def test_a_stage_that_fails_on_its_own_keeps_the_try(self) -> None:
        self.queue.resume(self.raising_at("spec", QueueError("stage refused")))
        self.assertEqual(self.where(), ("claimed", "queued", 1))
        self.assertEqual(self.family()["parked_reason"], "stage refused")

    def test_a_row_left_running_by_a_kill_keeps_the_try(self) -> None:
        self.queue._update("f1", status="running", attempts=1)  # what a kill mid-stage leaves: no handler ran
        opens = iter([True])  # open for the family, closed before its stage
        self.queue.resume(self.runner, gate=lambda: next(opens, False))
        self.assertEqual((self.where(), self.ran), (("claimed", "queued", 1), []))


def made_up_rows(word: str) -> list[dict]:
    """Cases for this test only; the held-out ones go to its own temp state dir."""
    return [{"id": f"{word}-{s}-{k}", "sample_no": s, "input": f"name: {word}{s}x{k}; count: {k}",
             "expected": {"name": f"{word}{s}x{k}", "count": k}} for s in (10, 11) for k in range(5)]


class HeldoutStopWithTheRealGrader(StopHarness):
    """The production Grader logs the blind attempt in the state dir before the student sees a case, so a stop
    there can never be given back: the rerun of the unchanged skill fails the family."""
    FID = FAMILY_ID

    def setUp(self) -> None:
        super().setUp()
        self.fam = family(2)
        (self.repo / "factory" / "families").mkdir(parents=True)
        (self.repo / "factory" / "families" / f"{FAMILY_ID}.json").write_text(json.dumps(self.fam, indent=2))
        shutil.copytree(ROOT / "skills" / "_template", self.repo / "skills" / "_template")
        self.git(self.repo, "add", "-A")
        self.git(self.repo, "commit", "-q", "-m", "family file")
        self.git(self.repo, "push", "-q", "origin", "HEAD:main")
        self.queue.add(FAMILY_ID)
        self.evaluated: list[str] = []
        self.queue.grader = Grader(evaluate=self.evaluate, certify=None, state=self.state, model="student-1")

    def runner(self, ctx) -> None:
        self.ran.append(ctx.stage)
        if ctx.stage == "spec":
            manifest = {**MANIFEST, "onet_task_ids": [t["task_id"] for t in self.fam["tasks"]]}
            files = skill_files(**{f"skills/{FAMILY_ID}/manifest.json": json.dumps(manifest)})
            record = protocol(self.fam, family_sha256(ctx.worktree, FAMILY_ID), "student-1")
            files[f"skills/{FAMILY_ID}/protocol.json"] = json.dumps(record, indent=2) + "\n"
            for name, content in files.items():
                (ctx.worktree / name).parent.mkdir(parents=True, exist_ok=True)
                (ctx.worktree / name).write_text(content)
        elif ctx.stage == "generator":
            dev = ctx.worktree / "skills" / FAMILY_ID / "evals" / "dev.jsonl"
            dev.parent.mkdir(parents=True, exist_ok=True)
            dev.write_text("".join(json.dumps(row) + "\n" for row in made_up_rows("devword")))
            ctx.write_heldout(made_up_rows("blindword"))

    def evaluate(self, sid, mode, root, model) -> dict:
        self.evaluated.append(mode)
        raise Stopping  # the student is mid-run when the stop lands

    def test_a_stop_while_the_real_grader_runs_keeps_the_try_and_the_rerun_fails_the_family(self) -> None:
        with self.assertRaises(Stopping):
            self.queue.resume(self.runner)
        self.assertEqual((self.where(), self.evaluated), (("dev_eval", "queued", 1), ["bare"]))
        self.assertEqual(self.events[-1], ("heldout", "stopped", "try kept"))
        attempt = json.loads((self.state / "factory" / "heldout" / FAMILY_ID / "attempt-1.json").read_text())
        self.assertEqual(attempt["status"], "error")  # the blind attempt was used before the stop
        self.queue.resume(self.runner)
        row = self.queue.row(FAMILY_ID)
        self.assertEqual((row["status"], row["parked_reason"], self.evaluated),
                         ("failed", "held-out rerun of an unchanged skill", ["bare"]))


class StopAfterTheStage(StopHarness):
    """Review r2 of #134: stops and kills after the stage committed, and stops alternating with lane waits."""

    def setUp(self) -> None:
        super().setUp()
        self.queue.add("f1")
        self.git = self.queue._git

    def push_raises(self, error: BaseException) -> None:
        fired: list[int] = []

        def git(*args, **kwargs):
            if args[0] == "push" and not fired:
                fired.append(1)
                raise error
            return self.git(*args, **kwargs)
        self.queue._git = git

    def third_try(self, error: BaseException):
        runner = StopKeepsAttempt.raising_at(self, "spec", ValueError("a"), ValueError("b"))
        self.queue.resume(runner)
        self.queue.resume(runner)
        self.push_raises(error)
        with self.assertRaises(type(error)):
            self.queue.resume(runner)
        self.queue._git = self.git
        return runner

    def test_a_stop_in_the_push_on_the_last_try_pushes_on_the_next_pass(self) -> None:
        runner = self.third_try(Stopping())
        self.assertEqual(self.where(), ("claimed", "queued", MAX_ATTEMPTS))
        self.assertEqual(self.events[-1], ("spec", "stopped", "stage committed; push left"))
        self.queue.resume(runner)
        self.assertNotEqual(self.where()[0], "claimed")
        self.assertNotEqual(self.where()[1], "failed")
        self.assertEqual(self.ran.count("spec"), 3)  # the committed stage is pushed, not run again

    def test_a_kill_after_the_commit_on_the_last_try_does_not_fail_the_family(self) -> None:
        runner = self.third_try(SystemExit(9))  # no handler runs, as with a kill
        self.assertEqual(self.where(), ("claimed", "running", MAX_ATTEMPTS))
        self.queue.resume(runner)
        self.assertNotEqual(self.where()[0], "claimed")
        self.assertNotEqual(self.where()[1], "failed")
        self.assertEqual(self.ran.count("spec"), 3)

    def test_stops_alternating_with_lane_waits_never_use_up_tries(self) -> None:
        errors = [Stopping(), LaneExhausted("lane-a", "out")] * (MAX_ATTEMPTS + 1) + [Stopping()]
        runner = StopKeepsAttempt.raising_at(self, "spec", *errors)
        for _ in errors:
            try:
                self.queue.resume(runner)
            except Stopping:
                pass
            self.assertEqual(self.where(), ("claimed", "queued", 0))
        stopped = [reason for stage, status, reason in self.events if status == "stopped"]
        self.assertEqual(stopped, ["try given back"] * (MAX_ATTEMPTS + 2))
        self.queue.resume(runner)
        self.assertEqual(self.where(), ("pr", "done", 0))
