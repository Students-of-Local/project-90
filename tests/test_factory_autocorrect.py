"""The queue corrects its own writer failures: cases 1 to 13 of the self-correction spec."""
from __future__ import annotations

import builtins
import contextlib
import dataclasses
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from p90 import attempts
from p90.cli import main
from p90.factory.author import Author
from p90.factory.ledger import STATE_ENV
from p90.factory.queue import (
    ANSWER_KEY_CAUSE, AUTO_CAUSE, COVERAGE_REBUILD_CAUSE, OLDER_SPEC_CAUSE, DeterministicGate, HeldoutFailed, Queue, QueueError, board_event, failure_class, feedback_block,
)
from p90.factory.router import LaneExhausted, NoOpenLane
from p90.honesty import FIXES
from tests.factory_family_fixtures import FakeRouter, context, make_worktree, spec_commit, test_sandbox
from tests.test_factory_grader import SKILL_MD_PATH
from tests.test_factory_queue import TEST_CASES, QueueHarness, no_auto_rewinds, stage_file, write_cases
from tests.test_factory_renderer_wiring import FIXED_MD, Wiring
from tests.test_factory_router import CFG, FAKE

AUDIT = "dev eval gate failed: checker audit: HONESTY_RUNTIME_LEAKS_EXPECTED (scripts/check.py)"
MISS = "dev 3 failures (1 dev, 2 validation) after 3 fix rounds"
MISS_HINT = ("The last skill still failed 1 dev and 2 validation rows after 3 fix rounds; make the rules in SKILL.md "
             "cover the row layouts and edge cases the dev rows show.")
NEVER_RETRIED = "a family that failed at held-out grading or later is never retried"


class Killed(BaseException):
    """A kill: nothing in the queue catches it."""


def failing(stage: str, error: BaseException, seen: list | None = None):
    """A runner that builds every stage, then raises `error` at `stage`; `seen` gets each stage's context."""
    def run(ctx) -> None:
        if seen is not None:
            seen.append(ctx)
        stage_file(ctx, ctx.stage)
        write_cases(ctx)
        if ctx.stage == stage:
            raise error
    return run


def grader(error: BaseException, *, begun: str = ""):
    """A held-out grader that raises `error`, after recording an eval attempt as the real one does when `begun` names
    where: "file" (its attempt file in the state directory) or "log" (a start in the worktree's attempt log)."""
    def grade(ctx) -> None:
        if begun == "file":
            folder = ctx.heldout.parent.parent / "factory" / "heldout" / ctx.family_id
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "attempt-1.json").write_text("{}")
        if begun == "log":
            attempts._append(ctx.worktree, {"event": "start", "skill": ctx.family_id, "command": "eval", "utc": "x"})
        raise error
    return grade


@contextlib.contextmanager
def opened_paths():
    """Every path opened while the block runs."""
    seen: list[str] = []

    def watch(real):
        def opened(path, *args, **kw):
            seen.append(str(path))
            return real(path, *args, **kw)
        return opened
    with mock.patch("builtins.open", watch(builtins.open)), mock.patch("io.open", watch(io.open)), \
            mock.patch("os.open", watch(os.open)):
        yield seen


class AutoCorrectCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.events: list[dict] = []
        self.queue.progress = self.events.append
        self.queue.add("f1")
        os.environ[STATE_ENV] = str(self.state)
        patcher = mock.patch("p90.factory.queue.repo_root", return_value=self.repo)
        patcher.start()
        self.addCleanup(patcher.stop)

    def lines(self, name: str) -> list[dict]:
        path = self.state / name
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def where(self) -> tuple:
        row = self.family()
        return row["stage"], row["status"], row["attempts"]

    def resume(self, runner, times: int = 1) -> None:
        for _ in range(times):
            self.queue.resume(runner)

    def status(self) -> str:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["factory", "status"]), 0)
        return out.getvalue()

    def notes(self, status: str) -> list[str]:
        return [e["note"] for e in self.events if e.get("status") == status and e.get("note")]

    def to_heldout(self) -> None:
        """Build f1 through dev_eval, so its next stage is held-out grading."""
        self.queue.resume(failing("heldout", AssertionError()), "f1", gate=iter([True] * 4 + [False] * 9).__next__)
        self.assertEqual(self.where(), ("dev_eval", "queued", 0))

    def test_case_1_a_writer_failure_is_rewound_once_its_tries_are_spent(self) -> None:
        self.resume(failing("spec", QueueError("gate answer failed: row 4")), 3)
        self.assertEqual(self.where(), ("claimed", "queued", 0))
        [line] = self.lines("rewinds.jsonl")
        self.assertEqual((line["cause"], line["reason"], line["failure_class"]),
                         ("auto", "auto: spec: gate answer failed: row 4", "writer"))
        note = "spec failed: gate answer failed: row 4; rewound automatically (1 of 2), building again"
        self.assertEqual(self.family()["parked_reason"], note)
        self.assertIn(note, self.status())
        self.assertEqual(self.notes("rewound"), [note])

    def test_case_2_after_two_automatic_rewinds_it_parks_for_a_person(self) -> None:
        self.resume(failing("spec", QueueError("gate answer failed: row 4")), 9)
        self.assertEqual(self.where(), ("claimed", "failed", 3))
        self.assertEqual(len(self.lines("rewinds.jsonl")), 2)
        self.assertTrue(self.family()["parked_reason"].endswith("; parked after 2 automatic rewinds until a person acts"))
        self.assertIn("parked after 2 automatic rewinds until a person acts", self.status())
        self.assertEqual(self.notes("failed"), [
            "spec failed: gate answer failed: row 4; parked after 2 automatic rewinds until a person acts"])

    def test_case_3_a_checker_audit_is_rewound_at_once(self) -> None:
        seen: list = []
        self.resume(failing("dev_eval", DeterministicGate(AUDIT), seen))
        self.assertEqual([ctx.stage for ctx in seen], ["spec", "generator", "dev_eval"])  # no second try
        self.assertEqual(self.where(), ("claimed", "queued", 0))
        self.assertEqual(self.lines("rewinds.jsonl")[0]["failed_stage"], "dev_eval")

    def test_case_4_a_dev_miss_is_rewound(self) -> None:
        self.resume(failing("dev_eval", QueueError(MISS)), 3)
        self.assertEqual(self.where(), ("claimed", "queued", 0))
        self.assertEqual(self.lines("rewinds.jsonl")[0]["failure_class"], "dev_miss")

    def test_case_5_a_second_dev_miss_parks(self) -> None:
        self.resume(failing("dev_eval", QueueError(MISS)), 6)
        self.assertEqual(self.where(), ("generator", "failed", 3))
        self.assertEqual([line["failure_class"] for line in self.lines("rewinds.jsonl")], ["dev_miss"])
        self.assertIn("parked after 1 automatic rewinds until a person acts", self.family()["parked_reason"])

    def test_case_6_a_held_out_verdict_is_never_rewound_or_retried(self) -> None:
        reason = "held-out: 2 failures of 30 trials"
        for begun in (False, True):
            self.assertEqual(failure_class("heldout", reason, eval_begun=begun), "verdict")
        self.to_heldout()
        self.queue.grader = grader(HeldoutFailed(reason), begun="file")
        self.resume(failing("x", AssertionError()))
        self.assertEqual((self.where(), self.family()["parked_reason"]), (("dev_eval", "failed", 1), reason))
        with self.assertRaisesRegex(QueueError, NEVER_RETRIED):
            self.queue.retry("f1", "try again")
        self.assertEqual((self.lines("rewinds.jsonl"), self.lines("retries.jsonl"), self.notes("failed")), ([], [], []))

    def test_case_7_protocol_changed_before_any_attempt_is_retried_once_then_by_hand(self) -> None:
        self.to_heldout()
        self.queue.grader = grader(QueueError("protocol changed"))
        self.resume(failing("x", AssertionError()), 3)
        self.assertEqual(self.where(), ("dev_eval", "queued", 0))
        [line] = self.lines("retries.jsonl")
        self.assertEqual((line["cause"], line["reason"], line["stage"]), ("auto", "auto: heldout: protocol changed", "heldout"))
        self.assertIn("retried automatically (1 of 1)", self.family()["parked_reason"])
        self.resume(failing("x", AssertionError()), 3)
        self.assertEqual(self.where(), ("dev_eval", "failed", 3))
        self.assertEqual(self.queue.retry("f1", "student server back"), (1, "heldout"))  # the auto retry is not counted
        self.assertEqual(self.where(), ("dev_eval", "queued", 0))

    def test_case_8_protocol_changed_after_an_eval_attempt_is_a_verdict(self) -> None:
        self.to_heldout()
        for begun in ("file", "log"):
            with self.subTest(begun=begun):
                self.queue._update("f1", status="queued", attempts=0, parked_reason="")
                self.queue.grader = grader(QueueError("protocol changed"), begun=begun)
                self.resume(failing("x", AssertionError()), 3)
                self.assertEqual(self.where(), ("dev_eval", "failed", 3))
                with self.assertRaisesRegex(QueueError, NEVER_RETRIED):
                    self.queue.retry("f1", "try again")
                self.assertEqual(self.lines("retries.jsonl"), [])
                (self.state / "factory" / "heldout" / "f1" / "attempt-1.json").unlink(missing_ok=True)

    def test_case_9_a_missing_family_file_parks_for_a_person(self) -> None:
        reason = "family file factory/families/s0027.json is missing"
        self.resume(failing("spec", QueueError(reason)), 3)
        self.assertEqual(self.where(), ("claimed", "failed", 3))
        self.assertEqual(self.lines("rewinds.jsonl"), [])
        self.assertIn("needs a family file", self.status())
        self.assertEqual(self.notes("failed"), [f"spec failed: {reason}; needs a family file; parked until a person acts"])

    def test_case_10_a_lane_or_credit_wait_spends_no_try_and_is_not_rewound(self) -> None:
        for error in (NoOpenLane("draft", []), LaneExhausted("claude-2", "credit")):
            with self.subTest(error=type(error).__name__):
                self.resume(failing("spec", error), 5)
                self.assertEqual(self.where(), ("claimed", "queued", 0))
        self.assertEqual(self.lines("rewinds.jsonl"), [])

    def test_case_11_a_restart_counts_the_budget_from_the_log(self) -> None:
        self.resume(failing("spec", QueueError("gate scan failed")), 3)
        for count, status in ((2, "queued"), (2, "failed")):
            # killed after the third try was counted, before the queue acted on it; then a new process
            self.queue._update("f1", status="running", attempts=3, parked_reason="gate scan failed")
            self.queue = Queue(self.repo, self.state, cfg=CFG, env=FAKE, grader=self.queue.grader)
            self.queue.progress = self.events.append
            self.resume(failing("spec", AssertionError("no stage runs")))
            self.assertEqual((len(self.lines("rewinds.jsonl")), self.family()["status"]), (count, status))


    def test_case_3_the_next_writers_get_the_audit_and_its_fix(self) -> None:
        self.resume(failing("dev_eval", DeterministicGate(AUDIT)))
        seen: list = []
        self.resume(failing("dev_eval", QueueError("other"), seen))
        block = f"An earlier build of this family failed: {AUDIT}.\n{FIXES['HONESTY_RUNTIME_LEAKS_EXPECTED']}\n" \
                "Write this build so that does not happen again."
        self.assertEqual([(ctx.stage, ctx.feedback) for ctx in seen[:2]], [("spec", block), ("generator", block)])

    def test_dev_coverage_case_10_a_coverage_gate_rewinds_with_its_reason_and_hint(self) -> None:
        reason = "dev coverage: narrower: The cases only total one invoice; the task reconciles ledgers."
        seen: list = []
        self.resume(failing("dev_eval", DeterministicGate(reason), seen))
        self.assertEqual([ctx.stage for ctx in seen], ["spec", "generator", "dev_eval"])  # no second try
        self.assertEqual(self.where(), ("claimed", "queued", 0))
        [line] = self.lines("rewinds.jsonl")
        self.assertEqual((line["cause"], line["failure_class"], line["failed_stage"]), ("auto", "writer", "dev_eval"))
        self.assertIn("rewound automatically (1 of 2)", self.family()["parked_reason"])
        seen = []
        self.resume(failing("dev_eval", QueueError("other"), seen))
        hint = ("A coverage checker from another model family read each task statement with the dev and validation "
                "cases and judged them narrower. Write the facts schema, the facts examples and the generators so the "
                "cases do every action the statement names, on realistic and varied work documents a worker in that "
                "occupation gets, not a narrower or easier part of it.")
        block = f"An earlier build of this family failed: {reason}.\n{hint}\nWrite this build so that does not happen again."
        self.assertEqual(feedback_block(reason), block)
        self.assertEqual([(ctx.stage, ctx.feedback) for ctx in seen[:2]], [("spec", block), ("generator", block)])
        self.assertIn("judged them different.", feedback_block("dev coverage: different: Another task."))

    def test_case_4_the_generator_gets_the_dev_miss_hint(self) -> None:
        self.resume(failing("dev_eval", QueueError(MISS)), 3)
        seen: list = []
        self.resume(failing("dev_eval", QueueError(MISS), seen))
        self.assertEqual((seen[1].stage, seen[1].feedback), ("generator", f"An earlier build of this family failed: "
                         f"{MISS}.\n{MISS_HINT}\nWrite this build so that does not happen again."))

    def test_case_12_a_held_out_gate_reason_reaches_the_prompt_alone(self) -> None:
        reason = "held-out gate answer failed: row 3"
        self.resume(failing("generator", QueueError(reason)), 3)
        self.assertTrue((self.state / "heldout" / "f1.jsonl").exists())  # the store the prompt never reads
        with opened_paths() as seen:
            feedback = {stage: self.queue._feedback("f1", stage) for stage in ("spec", "generator")}
        self.assertEqual(feedback, dict.fromkeys(("spec", "generator"), feedback_block(reason)))
        self.assertEqual(feedback_block(reason), f"An earlier build of this family failed: {reason}.\n"
                         "Write this build so that does not happen again.")
        self.assertNotIn(TEST_CASES[0]["input"], feedback["spec"])
        self.assertEqual([path for path in seen if "heldout" in path], [])
        self.assertTrue(any(path.endswith("rewinds.jsonl") for path in seen))

    def test_case_13_no_automatic_rewind_means_no_feedback(self) -> None:
        self.assertEqual((self.queue._feedback("f1", "spec"), self.queue._feedback("f1", "generator")), ("", ""))
        self.queue.rewind("f1", "hand rewind")
        self.resume(failing("spec", QueueError("gate scan failed")), 3)  # an automatic rewind before a hand one
        self.queue.rewind("f1", "hand rewind")
        self.assertEqual((self.queue._feedback("f1", "spec"), self.queue._feedback("f1", "generator")), ("", ""))

    def test_a_damaged_rewinds_log_gives_no_feedback_and_the_spec_still_runs(self) -> None:
        self.resume(failing("spec", QueueError("gate scan failed")), 3)  # an automatic rewind
        with (self.state / "rewinds.jsonl").open("a") as log:
            log.write("not json\n")
        seen: list = []
        self.resume(failing("spec", QueueError("other"), seen))
        self.assertEqual([(ctx.stage, ctx.feedback) for ctx in seen], [("spec", "")])
        self.assertEqual(self.where(), ("claimed", "queued", 1))  # a normal counted try, not a failed stage

    def test_a_rewind_for_another_cause_clears_the_feedback(self) -> None:
        for cause in (ANSWER_KEY_CAUSE, OLDER_SPEC_CAUSE, COVERAGE_REBUILD_CAUSE):
            with self.subTest(cause=cause):
                self.queue._rewind("f1", self.family(), "auto: spec: gate scan failed", cause=AUTO_CAUSE,
                                   extra={"failure_class": "writer", "failed_stage": "spec"})
                self.assertEqual(self.queue._feedback("f1", "spec"), feedback_block("gate scan failed"))
                self.queue._rewind("f1", self.family(), "another cause", cause=cause)
                self.assertEqual(self.queue._feedback("f1", "spec"), "")

    def test_a_spec_failure_is_not_told_to_the_generator(self) -> None:
        self.resume(failing("spec", QueueError("reply not parseable")), 3)
        self.assertEqual((self.queue._feedback("f1", "spec") != "", self.queue._feedback("f1", "generator")), (True, ""))

    def test_a_later_round_checker_audit_is_a_counted_try(self) -> None:
        self.resume(failing("dev_eval", QueueError(AUDIT)))  # what dev_eval raises for a finding after a fix round
        self.assertEqual(self.where(), ("generator", "queued", 1))
        self.assertEqual(self.lines("rewinds.jsonl"), [])

    def test_an_automatic_rewind_is_logged_before_the_row_moves(self) -> None:
        runner = failing("spec", QueueError("gate scan failed"))
        self.resume(runner, 2)
        update = self.queue._update

        def killed_on_the_move(family_id: str, **fields) -> None:
            if fields.get("stage") == "claimed":
                raise Killed()
            update(family_id, **fields)
        with mock.patch.object(self.queue, "_update", killed_on_the_move), self.assertRaises(Killed):
            self.resume(runner)
        self.assertEqual((self.queue._auto_used("f1", "writer"), self.where()[0], self.where()[2]), (1, "claimed", 3))
        self.queue = Queue(self.repo, self.state, cfg=CFG, env=FAKE, grader=self.queue.grader)  # a new process
        self.resume(runner)
        self.assertEqual((len(self.lines("rewinds.jsonl")), self.where()), (2, ("claimed", "queued", 0)))
        self.resume(runner, 3)  # the logged rewind counted: the budget of 2 is spent
        self.assertEqual((len(self.lines("rewinds.jsonl")), self.where()), (2, ("claimed", "failed", 3)))

    def test_an_unwritable_log_fails_the_family_instead_of_escaping(self) -> None:
        append = self.queue._append_log

        def full_disk(name: str, line: str) -> None:
            if name in ("rewinds.jsonl", "retries.jsonl"):
                raise OSError("no space left")
            append(name, line)
        with mock.patch.object(self.queue, "_append_log", full_disk):
            self.resume(failing("spec", QueueError("gate scan failed")), 3)
        self.assertEqual((self.where(), self.lines("rewinds.jsonl")), (("claimed", "failed", 3), []))

    def test_an_unwritable_log_fails_an_infra_retry_instead_of_escaping(self) -> None:
        self.to_heldout()
        self.queue.grader = grader(QueueError("protocol changed"))
        with mock.patch.object(self.queue, "_append_log", mock.Mock(side_effect=OSError("no space left"))):
            self.resume(failing("x", AssertionError()), 3)
        self.assertEqual((self.where(), self.lines("retries.jsonl")), (("dev_eval", "failed", 3), []))

    @no_auto_rewinds
    def test_a_failed_gate_says_one_try(self) -> None:
        self.resume(failing("dev_eval", DeterministicGate(AUDIT)))
        self.assertEqual(self.where(), ("generator", "failed", 1))
        [event] = [e for e in self.events if e["status"] == "failed"]
        self.assertEqual(event["reason"], f"1 try: {AUDIT}")
        self.assertTrue(board_event(event)["note"].startswith(f"f1 dev_eval failed (1 try: {AUDIT}); parked"))


class CheckerAuditRounds(Wiring):
    """Only a round 0 checker audit finding is a DeterministicGate; after a fix round it is a normal try."""
    FINDING = "HONESTY_CHECKER_ACCEPT_INVALID (scripts/check.py)"

    def test_a_round_0_finding_is_a_deterministic_gate(self) -> None:
        self.checker_audit.side_effect = [self.FINDING]
        with self.assertRaises(DeterministicGate):
            self.run_dev([], {SKILL_MD_PATH: FIXED_MD})

    def test_a_round_1_finding_after_the_fixer_is_a_normal_try(self) -> None:
        self.checker_audit.side_effect = [None, self.FINDING]
        with self.assertRaisesRegex(QueueError, f"^dev eval gate failed: checker audit: {re.escape(self.FINDING)}$") as caught:
            self.run_dev([1], {SKILL_MD_PATH: FIXED_MD})
        self.assertNotIsInstance(caught.exception, DeterministicGate)
        self.assertEqual((self.results, self.router.replies), ([], []))  # round 0 ran and the fixer replied


class FailureClass(unittest.TestCase):
    def test_classes(self) -> None:
        for stage, reason, begun, kind in (
            ("spec", "reply truncated at max_tokens", False, "writer"),
            ("dev_eval", AUDIT, False, "writer"),
            ("dev_eval", MISS, False, "dev_miss"),
            ("spec", "family file factory/families/s0027.json is missing", False, "missing_family"),
            ("heldout", "protocol changed", False, "preheldout_infra"),
            ("heldout", "protocol changed; parked after 1 automatic retries until a person acts", False, "preheldout_infra"),
            ("heldout", "protocol changed", True, "verdict"),
            ("heldout", "OSError", False, "other"),
            ("certified", "coverage reply not parseable", True, "verdict"),
            ("dev_eval", "attempt limit", False, "verdict"),
        ):
            with self.subTest(stage=stage, reason=reason):
                self.assertEqual(failure_class(stage, reason, eval_begun=begun), kind)
        self.assertEqual(failure_class("heldout", "protocol changed"), "verdict")  # unknown counts as begun


class AuthorPrompts(unittest.TestCase):
    """The block is added to the spec and generator A prompts, and nothing else changes."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.worktree = make_worktree(self.root)

    def prompt(self, stage: str, feedback: str) -> str:
        router = FakeRouter(Path(tempfile.mkdtemp(dir=self.root)), [("no json here", "claude-haiku-5-5")])
        ctx = dataclasses.replace(context(self.worktree, stage, lambda rows: 0), feedback=feedback)
        with self.assertRaisesRegex(QueueError, "reply not parseable"):
            Author(router=router, sandbox=test_sandbox, model="student-1", state=self.root / "state")(ctx)
        return router.calls[0]["prompt"]

    def test_cases_3_4_13_the_block_is_appended_and_absent_without_a_rewind(self) -> None:
        for stage, block in (("spec", feedback_block(AUDIT)), ("generator", feedback_block(MISS))):
            if stage == "generator":
                spec_commit(self.worktree)
            with self.subTest(stage=stage):
                plain = self.prompt(stage, "")
                self.assertEqual(self.prompt(stage, block), f"{plain}\n\n{block}\n")
                self.assertNotIn("An earlier build", plain)
                self.assertEqual(plain, self.prompt(stage, ""))


class StartedCount(unittest.TestCase):
    def test_counts_starts_by_skill_and_command(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(attempts.started(root, "f1", "eval"), 0)
            for record in ({"event": "start", "command": "eval"}, {"event": "end", "command": "eval"},
                           {"event": "start", "command": "certify"}):
                attempts._append(root, {"skill": "f1", "utc": "x", **record})
            attempts._append(root, {"skill": "f2", "utc": "x", "event": "start", "command": "eval"})
            self.assertEqual((attempts.started(root, "f1", "eval"), attempts.started(root, "f1", "certify")), (1, 1))


if __name__ == "__main__":
    unittest.main()
