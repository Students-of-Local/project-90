"""Held-out isolation: authors never see, read or commit the blind cases (A2-r1 #44 F5)."""
from __future__ import annotations

import dataclasses
import fcntl
import json
import os
import stat
from pathlib import Path

from p90.factory.queue import STAGES, StageContext
from tests.test_factory_queue import QueueHarness, stage_file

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
        stage_file(ctx, ctx.stage)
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
        if ctx.stage != "pr":
            (ctx.worktree / "results" / ctx.family_id).mkdir(parents=True, exist_ok=True)
            (ctx.worktree / "results" / ctx.family_id / "heldout-results.json").write_text('{"passed": 2, "failed": 0}')

    def branch_history(self, family_id: str) -> str:
        branch = f"factory/family-{family_id}"
        return self.git(self.origin, "log", "-p", "--format=%H", f"main..{branch}")

    def test_heldout_stage_is_graded_by_the_queue_never_the_author(self) -> None:
        self.queue.add("f1", seeds=(4, 5))
        self.queue.resume(self.author)
        self.assertEqual(self.family()["stage"], "pr")
        self.assertEqual([ctx.stage for ctx in self.contexts], ["spec", "generator", "dev_eval"])
        self.assertEqual(self.graded, [("f1", (4, 5), CASES, True)] * 3)  # held-out, certified, pr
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
        leaks = {  # a held-out file is outside every author stage's paths; a copied line is caught in an allowed one
            "a-spec-file": ("spec", "evals/heldout.jsonl", "{}", "may not"),
            "a-dev-file": ("dev_eval", "evals/heldout.jsonl", line, "may not"),
            "a-copied-line": ("dev_eval", "SKILL.md", line, "held-out"),
        }
        for family_id, (stage, path, text, reason) in leaks.items():
            path = f"skills/{family_id}/{path}"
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
                self.assertIn(reason, row["parked_reason"])
                self.assertNotIn("blind answer", self.branch_history(family_id))
                left = self.state / "worktrees" / family_id / path
                self.assertFalse(left.exists() and "blind answer" in left.read_text())

    def test_the_grader_may_place_the_cases_for_certify(self) -> None:
        def grade(ctx) -> None:
            self.grade(ctx)
            if ctx.stage == "heldout":
                target = ctx.worktree / "skills" / ctx.family_id / "evals" / "heldout.jsonl"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(ctx.heldout.read_text())

        self.queue.grader = grade
        self.queue.add("f1")
        self.queue.resume(self.author)
        self.assertEqual(self.family()["stage"], "pr")
        self.assertIn("blind answer number one", self.branch_history("f1"))

    def test_no_author_stage_sees_or_changes_the_skill_after_grading(self) -> None:
        """A2-r2 HIGH 1: after the grader places the cases, no author runs; a later skill change is refused."""
        found = []
        skill = lambda ctx: ctx.worktree / "skills" / ctx.family_id / "SKILL.md"  # noqa: E731

        def grade(ctx) -> None:
            self.grade(ctx)
            if ctx.stage == "heldout":
                (ctx.worktree / "skills" / ctx.family_id / "evals").mkdir(parents=True, exist_ok=True)
                (ctx.worktree / "skills" / ctx.family_id / "evals" / "heldout.jsonl").write_text(ctx.heldout.read_text())

        def hostile(ctx) -> None:
            self.author(ctx)
            found.append([str(p) for p in ctx.worktree.rglob("heldout.jsonl")])
            if ctx.stage != "generator":  # the one author stage that may not touch SKILL.md
                skill(ctx).parent.mkdir(parents=True, exist_ok=True)
                skill(ctx).write_text(f"written at {ctx.stage}\n")

        self.queue.grader = grade
        self.queue.add("f1")
        self.queue.resume(hostile)
        self.assertEqual(self.family()["stage"], "pr")
        self.assertEqual([ctx.stage for ctx in self.contexts], ["spec", "generator", "dev_eval"])
        self.assertEqual(found, [[], [], []])
        head = self.git(self.origin, "show", "factory/family-f1:skills/f1/SKILL.md")
        self.assertEqual(head, "written at dev_eval")

        def late_edit(ctx) -> None:
            grade(ctx)
            if ctx.stage == "certified":
                skill(ctx).write_text("changed after grading\n")

        self.queue.grader = late_edit
        self.queue.add("f2")
        self.queue.resume(hostile, "f2")
        row = self.queue.row("f2")
        self.assertEqual(row["stage"], "heldout")
        self.assertEqual(row["parked_reason"], "certified stage changed a path it may not: skills/f2/SKILL.md")
        self.assertNotIn("changed after grading", self.branch_history("f2"))

    def test_copied_cases_are_caught_by_value_not_line_text(self) -> None:
        """A2-r2 MEDIUM 3: escaping, key order, indent and a single copied field all count as a copy."""
        case = {"id": "h1", "input": "the blind input with caf\u00e9 and \u2603 inside", "expected": {"label": "a", "n": 3, "why": "long enough"}}
        copies = {  # (stage, file in the skill, text): each file is one its stage may write
            "escaped": ("generator", "evals/dev.jsonl", json.dumps(case)),
            "reordered": ("generator", "evals/dev.jsonl", json.dumps(dict(reversed(list(case.items()))), ensure_ascii=False)),
            "indented": ("generator", "evals/dev.jsonl", json.dumps([case], indent=2, sort_keys=True)),
            "input-only": ("generator", "evals/dev.jsonl", json.dumps({"id": "d9", "prompt": case["input"], "expected": {}})),
            "expected-only": ("generator", "evals/dev.jsonl", json.dumps({"id": "d9", "input": "mine", "expected": {"why": "long enough", "n": 3, "label": "a"}})),
            "in-markdown": ("dev_eval", "SKILL.md", "Example: " + case["input"].replace(" ", "\n  ")),
            "escaped-in-markdown": ("dev_eval", "scripts/render.py", "Example: " + json.dumps(case["input"])),
        }
        for family_id, (stage, path, text) in copies.items():
            with self.subTest(family_id):
                def leaky(ctx, stage=stage, path=f"skills/{family_id}/{path}", text=text) -> None:
                    self.contexts.append(ctx)
                    if ctx.stage == "generator":
                        ctx.write_heldout([case])
                    if ctx.stage == stage:
                        (ctx.worktree / path).parent.mkdir(parents=True, exist_ok=True)
                        (ctx.worktree / path).write_text(text + "\n")

                self.queue.add(family_id)
                self.queue.resume(leaky, family_id)
                row = self.queue.row(family_id)
                self.assertEqual((row["stage"], row["parked_reason"]),
                                 (STAGES[STAGES.index(stage) - 1], "stage output contained held-out cases; it was discarded"))

        def clean(ctx) -> None:
            if ctx.write_heldout:
                ctx.write_heldout([case])
                (ctx.worktree / "skills" / "clean" / "evals").mkdir(parents=True)
                (ctx.worktree / "skills" / "clean" / "evals" / "dev.jsonl").write_text(
                    json.dumps({"input": "a different case", "expected": {"label": "a"}}))

        self.queue.add("clean")
        self.queue.resume(clean, "clean")
        self.assertEqual(self.queue.row("clean")["stage"], "pr")

    def test_no_grader_or_no_cases_parks_before_grading(self) -> None:
        self.queue.grader = None
        self.queue.add("f1")
        self.queue.resume(self.author)
        self.assertEqual((self.family()["stage"], self.family()["parked_reason"]), ("dev_eval", "no held-out grader is set"))
        self.queue.grader = self.grade
        self.queue.add("f2")
        self.queue.resume(lambda ctx: stage_file(ctx, ctx.stage), "f2")
        self.assertEqual(self.queue.row("f2")["parked_reason"], "the generator wrote no held-out cases")
        self.assertEqual(self.graded, [])
