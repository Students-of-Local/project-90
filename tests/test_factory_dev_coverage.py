"""dev_eval's early coverage check: RUBRIC.md item 9b's checker on the dev and validation cases (cases 1 to 9, 11).

Case 10, the queue's rewind with the checker's reason, is in tests/test_factory_autocorrect.py.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from unittest import mock

from p90.factory.author import DEV_COVERAGE_ENV, Author
from p90.factory.grade import COVERAGE_MAX_TOKENS, COVERAGE_RESPONSE_SCHEMA
from p90.factory.queue import DeterministicGate, QueueError
from tests.factory_family_fixtures import FAMILY_ID, ROOT, context
from tests.test_factory_grader import SKILL, Harness

CHECKER = "grok-4.7-medium"  # the harness spec author is non-xAI (Claude)
SYSTEM = (ROOT / "research/frame/COVERAGE.md").read_text().split("<!-- coverage:begin -->\n")[1] \
    .split("<!-- coverage:end -->")[0].strip()


def verdict(task_id: str, word: str, reason: str = "one sentence", model: str = CHECKER) -> tuple[str, str]:
    return json.dumps({"task_id": task_id, "verdict": word, "reason": reason}), model


class DevCoverage(Harness):
    """dev_eval on the harness spec commit, with a student that passes every case."""

    def setUp(self) -> None:
        super().setUp()
        os.environ.pop(DEV_COVERAGE_ENV, None)
        self.evaluations = 0

    def evaluate(self, root: Path, sid: str, model: str, sandbox=None, first_seed=1) -> dict:
        self.evaluations += 1
        cases = [json.loads(line) for split in ("dev", "validation")
                 for line in (root / SKILL / "evals" / f"{split}.jsonl").read_text().splitlines()]
        trials = [{"case_id": c["id"], "seed": 1, "grade_passed": True, "final_output": "{}", "grade_log": ""}
                  for c in cases]
        return {"summary": {"failures": 0}, "trials": trials}

    def author(self) -> Author:
        return Author(router=self.router, model="student-1", state=self.state, evaluate=self.evaluate)

    def run_dev(self, *replies: tuple[str, str]) -> None:
        self.router.replies = list(replies)
        self.author()(context(self.worktree, "dev_eval"))

    def lines(self, split: str, sample: int) -> list[str]:
        text = (self.worktree / SKILL / "evals" / f"{split}.jsonl").read_text()
        return [line for line in text.splitlines() if json.loads(line)["sample_no"] == sample]

    def tasks(self) -> list[str]:
        return [t["task_id"] for t in self.fam["tasks"]]

    def files(self) -> dict[str, bytes]:
        return {p.relative_to(self.worktree).as_posix(): p.read_bytes() for p in self.worktree.rglob("*")
                if p.is_file() and ".git" not in p.relative_to(self.worktree).parts}


class OneTask(DevCoverage):
    SAMPLES = {10: 5}

    def test_case_1_represents_runs_the_evaluation_as_today(self) -> None:
        self.run_dev(verdict(self.tasks()[0], "represents"))
        self.assertEqual((self.evaluations, len(self.router.calls)), (2, 1))
        [call] = self.router.calls
        self.assertEqual((call["kind"], call["stage"], call["max_tokens"], call["response_schema"]),
                         ("coverage_grok", "dev_coverage", COVERAGE_MAX_TOKENS, COVERAGE_RESPONSE_SCHEMA))
        prompt = call["prompt"]
        self.assertTrue(prompt.startswith(SYSTEM + "\n"))
        self.assertIn(self.fam["tasks"][0]["statement"], prompt)
        cases = prompt.split("\nHeld-out cases:\n")[1].split("\n")
        self.assertEqual(cases, [*self.lines("dev", 10), *self.lines("validation", 10)])  # dev first, as committed
        for marker in ('"d-11-', '"v-11-', '"h-', "# Demo", "check_grade"):
            self.assertNotIn(marker, prompt)

    def test_case_2_narrower_is_a_deterministic_gate_before_any_evaluation(self) -> None:
        with self.assertRaises(DeterministicGate) as caught:
            self.run_dev(verdict(self.tasks()[0], "narrower", "The cases only copy one field."))
        self.assertEqual(str(caught.exception), "dev coverage: narrower: The cases only copy one field.")
        self.assertEqual((self.evaluations, len(self.router.calls)), (0, 1))  # no evaluation, no fix round

    def test_case_3_different_is_a_deterministic_gate(self) -> None:
        with self.assertRaises(DeterministicGate) as caught:
            self.run_dev(verdict(self.tasks()[0], "different", "Another task."))
        self.assertEqual(str(caught.exception), "dev coverage: different: Another task.")
        self.assertEqual((self.evaluations, len(self.router.calls)), (0, 1))

    def test_case_5_an_unparseable_reply_skips_the_check_and_drops_the_stored_reply(self) -> None:
        with mock.patch("p90.factory.author.record_outcome") as recorded, self.assertLogs("p90.factory", "WARNING") as logs:
            self.run_dev(("not json at all", CHECKER))
        self.assertEqual(self.evaluations, 2)  # dev_eval went on: no gate, no counted try
        recorded.assert_any_call(mock.ANY, FAMILY_ID, "dev_coverage", CHECKER, False)
        self.assertTrue(any("dev coverage skipped: coverage reply not parseable" in line for line in logs.output))

    def test_case_6_a_reply_from_another_model_skips_the_check(self) -> None:
        with mock.patch("p90.factory.author.record_outcome") as recorded, self.assertLogs("p90.factory", "WARNING") as logs:
            self.run_dev(verdict(self.tasks()[0], "narrower", model="baidu/ernie-5.5-flash-preview:free"))
        self.assertEqual(self.evaluations, 2)  # a narrower verdict from the wrong model gates nothing
        recorded.assert_any_call(mock.ANY, FAMILY_ID, "dev_coverage", "baidu/ernie-5.5-flash-preview:free", False)
        self.assertTrue(any(f"coverage checker must be {CHECKER}" in line for line in logs.output))

    def test_a_failed_outcome_makes_the_router_ask_again(self) -> None:
        """Rule: the stored reply is dropped, so a second try is not served the same bad reply."""
        from p90.factory.outcomes import record_outcome
        calls = []
        self.state_ledger = getattr(self.author(), "ledger")
        real = type(self.state_ledger).forget_replies

        def forget(ledger, family_id, stage, model):
            calls.append((stage, model))
            return real(ledger, family_id, stage, model)

        with mock.patch.object(type(self.state_ledger), "forget_replies", forget):
            record_outcome(self.state_ledger, FAMILY_ID, "dev_coverage", CHECKER, False)
        self.assertEqual(calls, [("dev_coverage", CHECKER)])

    def test_case_7_the_switch_turns_it_off(self) -> None:
        os.environ[DEV_COVERAGE_ENV] = "0"
        self.run_dev()
        self.assertEqual((self.evaluations, self.router.calls), (2, []))
        for value in ("1", "", "off"):  # only "0" turns it off
            os.environ[DEV_COVERAGE_ENV] = value
            self.router.calls = []
            self.run_dev(verdict(self.tasks()[0], "represents"))
            self.assertEqual(len(self.router.calls), 1)

    def test_case_8_it_writes_nothing(self) -> None:
        for word in ("represents", "narrower"):
            before = self.files()
            self.router.replies = [verdict(self.tasks()[0], word)]
            try:
                self.author().dev_coverage(context(self.worktree, "dev_eval"))
            except DeterministicGate:
                self.assertEqual(word, "narrower")
            self.assertEqual(self.files(), before)
            self.assertFalse((self.worktree / "research/frame/coverage").exists())
            self.assertFalse((self.state / "factory" / "heldout" / FAMILY_ID / "coverage.jsonl").exists())

    def test_case_11_the_reason_is_one_line_of_at_most_200_characters(self) -> None:
        reason = "First line\nsecond line " + "x" * 250
        with self.assertRaises(DeterministicGate) as caught:
            self.run_dev(verdict(self.tasks()[0], "narrower", reason))
        expected = ("First line second line " + "x" * 250)[:200]
        self.assertEqual(str(caught.exception), f"dev coverage: narrower: {expected}")

    def test_it_logs_one_line_per_task(self) -> None:
        with self.assertLogs("p90.factory", "INFO") as logs:
            self.run_dev(verdict(self.tasks()[0], "represents"))
        self.assertIn(f"INFO:p90.factory:family {FAMILY_ID}: dev coverage {self.tasks()[0]}: represents", logs.output)


class TwoTasks(DevCoverage):
    def test_case_4_the_first_task_not_represented_names_the_gate(self) -> None:
        first, second = self.tasks()
        with self.assertRaises(DeterministicGate) as caught:
            self.run_dev(verdict(first, "represents"), verdict(second, "narrower", "Only totals."))
        self.assertEqual(str(caught.exception), "dev coverage: narrower: Only totals.")
        self.assertEqual((self.evaluations, len(self.router.calls)), (0, 2))
        for call, task, sample, other in zip(self.router.calls, (first, second), (10, 11), (11, 10)):
            self.assertIn(f"Task ID: {task}\n", call["prompt"])
            for line in (*self.lines("dev", sample), *self.lines("validation", sample)):
                self.assertIn(line, call["prompt"])
            for line in (*self.lines("dev", other), *self.lines("validation", other)):
                self.assertNotIn(line, call["prompt"])


class BindingPromptPinned(Harness):
    def test_case_9_the_binding_prompt_is_byte_for_byte_as_before(self) -> None:
        shutil.copy(self.heldout, self.worktree / SKILL / "evals" / "heldout.jsonl")
        onet = self.worktree / "research/frame/onet"
        onet.mkdir(parents=True)
        (onet / "task_statements.csv").write_text("Task ID,Title\n2503,File Clerks\n")
        self.router.replies = [verdict(t["task_id"], "represents") for t in self.fam["tasks"]]
        self.grade("certified")
        held = (self.worktree / SKILL / "evals" / "heldout.jsonl").read_text().splitlines()
        expected = (
            SYSTEM + "\n\n---\n\nTask ID: 2503\nOccupation: File Clerks (O*NET-SOC 43-9061.00)\n"
            "Task statement: Record item number 0 with its name and count in a log.\n\nHeld-out cases:\n"
            + "\n".join(line for line in held if json.loads(line)["sample_no"] == 10)
        )
        self.assertEqual(self.router.calls[0]["prompt"], expected)
        self.assertIn("Occupation: unknown (O*NET-SOC 43-9061.00)", self.router.calls[1]["prompt"])


if __name__ == "__main__":
    import unittest

    unittest.main()
