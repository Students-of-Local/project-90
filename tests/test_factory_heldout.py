"""Held-out isolation: authors never see, read or commit the blind cases (A2-r1 #44 F5)."""
from __future__ import annotations

import dataclasses
import fcntl
import json
import os
import stat
from pathlib import Path

from p90.factory.queue import STAGES, StageContext
from tests.test_factory_queue import QueueHarness

CASES = [
    {"input": "the first blind input for grading", "expected": "blind answer number one"},
    {"input": "the second blind input for grading", "expected": "blind answer number two"},
]


class HeldoutCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.contexts: list[StageContext] = []
        self.graded: list = []
        self.queue.progress = lambda event: None
        self.queue.grader = self.grade

    def author(self, ctx: StageContext) -> None:
        self.contexts.append(ctx)
        (ctx.worktree / f"{ctx.stage}.txt").write_text(ctx.stage)
        if ctx.stage == "generator":
            ctx.write_heldout(CASES)

    def grade(self, ctx) -> None:
        fd = os.open(self.state / "locks" / "heldout.lock", os.O_RDWR)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            locked = False
        except BlockingIOError:
            locked = True
        finally:
            os.close(fd)
        cases = [json.loads(line) for line in ctx.heldout.read_text().splitlines()]
        self.graded.append((ctx.family_id, ctx.seeds, cases, locked))
        (ctx.worktree / "heldout-results.json").write_text('{"passed": 2, "failed": 0}')

    def branch_history(self, family_id: str) -> str:
        branch = f"factory/family-{family_id}"
        return self.git(self.origin, "log", "-p", "--format=%H", f"main..{branch}")

    def test_heldout_stage_is_graded_by_the_queue_never_the_author(self) -> None:
        self.queue.add("f1", seeds=(4, 5))
        self.queue.resume(self.author)
        self.assertEqual(self.family()["stage"], "pr")
        self.assertEqual([ctx.stage for ctx in self.contexts], [s for s in STAGES[1:] if s != "heldout"])
        self.assertEqual(self.graded, [("f1", (4, 5), CASES, True)])
        stored = self.state / "heldout" / "f1.jsonl"
        self.assertEqual(stat.S_IMODE(stored.stat().st_mode), 0o600)
        history = self.branch_history("f1")
        self.assertIn("heldout-results.json", history)
        self.assertNotIn("heldout.jsonl", history)
        self.assertNotIn("blind answer number one", history)
        self.assertFalse(any(Path(root).name == "heldout.jsonl" or "heldout.jsonl" in files
                             for root, _, files in os.walk(self.state / "worktrees")))

    def test_only_the_generator_gets_a_writer_and_no_stage_gets_a_path(self) -> None:
        self.queue.add("f1")
        self.queue.resume(self.author)
        for ctx in self.contexts:
            with self.subTest(stage=ctx.stage):
                self.assertEqual(ctx.write_heldout is None, ctx.stage != "generator")
                plain = [v for v in dataclasses.astuple(ctx) if not callable(v)]
                self.assertFalse(any("heldout" in str(value) for value in plain), plain)

    def test_an_author_stage_that_commits_heldout_cases_is_refused(self) -> None:
        line = json.dumps(CASES[0])
        leaks = {
            "a-spec-file": ("spec", "skills/x/evals/heldout.jsonl", "{}"),
            "a-dev-file": ("dev_eval", "skills/x/evals/heldout.jsonl", line),
            "a-copied-line": ("dev_eval", "skills/x/evals/dev.jsonl", line),
            "a-late-file": ("certified", "skills/x/evals/heldout.jsonl", line),
        }
        for family_id, (stage, path, text) in leaks.items():
            with self.subTest(family_id):
                def leaky(ctx, stage=stage, path=path, text=text) -> None:
                    self.author(ctx)
                    if ctx.stage == stage:
                        (ctx.worktree / path).parent.mkdir(parents=True, exist_ok=True)
                        (ctx.worktree / path).write_text(text + "\n")

                self.queue.add(family_id)
                self.queue.resume(leaky, family_id)
                row = self.queue.row(family_id)
                self.assertEqual(row["stage"], STAGES[STAGES.index(stage) - 1])
                self.assertIn("held-out", row["parked_reason"])
                self.assertNotIn("blind answer", self.branch_history(family_id))
                self.assertFalse((self.state / "worktrees" / family_id / path).exists())

    def test_the_grader_may_place_the_cases_for_certify(self) -> None:
        def grade(ctx) -> None:
            self.grade(ctx)
            target = ctx.worktree / "skills" / "x" / "evals" / "heldout.jsonl"
            target.parent.mkdir(parents=True)
            target.write_text(ctx.heldout.read_text())

        self.queue.grader = grade
        self.queue.add("f1")
        self.queue.resume(self.author)
        self.assertEqual(self.family()["stage"], "pr")
        self.assertIn("blind answer number one", self.branch_history("f1"))

    def test_no_grader_or_no_cases_parks_before_grading(self) -> None:
        self.queue.grader = None
        self.queue.add("f1")
        self.queue.resume(self.author)
        self.assertEqual((self.family()["stage"], self.family()["parked_reason"]), ("dev_eval", "no held-out grader is set"))
        self.queue.grader = self.grade
        self.queue.add("f2")
        self.queue.resume(lambda ctx: (ctx.worktree / f"{ctx.stage}.txt").write_text(ctx.stage), "f2")
        self.assertEqual(self.queue.row("f2")["parked_reason"], "the generator wrote no held-out cases")
        self.assertEqual(self.graded, [])
