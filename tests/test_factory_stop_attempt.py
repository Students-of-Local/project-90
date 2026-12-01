"""A stage that a stop abandons gives its try back; a failure or a kill keeps it (issue #131)."""
from __future__ import annotations

from p90.factory.queue import QueueError, Stopping
from tests.test_factory_queue import QueueHarness, grade, stage_file, write_cases


class StopKeepsAttempt(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.ran: list[str] = []
        self.queue.add("f1")

    def runner(self, ctx) -> None:
        self.ran.append(ctx.stage)
        write_cases(ctx)
        stage_file(ctx, f"seeds {ctx.seeds}")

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

    def where(self) -> tuple:
        row = self.family()
        return row["stage"], row["status"], row["attempts"]

    def test_a_stop_in_the_runner_gives_the_try_back_and_the_stage_runs_again(self) -> None:
        runner = self.raising_at("spec", ValueError("bad output"), Stopping())
        self.queue.resume(runner)  # a real failure first, so the given-back count is not just zero
        self.assertEqual(self.where(), ("claimed", "queued", 1))
        with self.assertRaises(Stopping):
            self.queue.resume(runner)
        self.assertEqual(self.where(), ("claimed", "queued", 1))
        self.assertFalse((self.state_dir_worktree() / "half-written.txt").exists())  # the guard's restore ran
        self.queue.resume(runner)
        self.assertEqual((self.where(), self.ran[:3]), (("pr", "done", 0), ["spec", "spec", "spec"]))

    def test_a_stop_while_grading_heldout_gives_the_try_back(self) -> None:
        stops = [Stopping()]

        def grader(ctx) -> None:
            if ctx.stage == "heldout" and stops:
                raise stops.pop()
            grade(ctx)

        self.queue.grader = grader
        with self.assertRaises(Stopping):
            self.queue.resume(self.runner)
        self.assertEqual(self.where(), ("dev_eval", "queued", 0))
        self.queue.resume(self.runner)
        self.assertEqual(self.where(), ("pr", "done", 0))

    def test_a_stage_that_fails_on_its_own_keeps_the_try(self) -> None:
        self.queue.resume(self.raising_at("spec", QueueError("stage refused")))
        self.assertEqual(self.where(), ("claimed", "queued", 1))
        self.assertEqual(self.family()["parked_reason"], "stage refused")

    def test_a_row_left_running_by_a_kill_keeps_the_try(self) -> None:
        self.queue._update("f1", status="running", attempts=1)  # what a kill mid-stage leaves: no handler ran
        opens = iter([True])  # open for the family, closed before its stage
        self.queue.resume(self.runner, gate=lambda: next(opens, False))
        self.assertEqual((self.where(), self.ran), (("claimed", "queued", 1), []))

    def state_dir_worktree(self):
        return self.state / "worktrees" / "f1"
