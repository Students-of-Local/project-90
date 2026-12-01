"""Rule 5 of research/PILOT-DIAGNOSIS.md "Factory change": the fixer sees dev rows only.

Fix prompts show the failing dev rows in full. Validation failures appear only as a count per FIX line, with the
case's input, expected and output values masked, so no validation row reaches the author (case 15).
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from p90.factory.author import FIX_ROWS, Author, fix_rows, leaves, mask
from tests.factory_family_fixtures import context, reply
from tests.test_factory_grader import SKILL, SKILL_MD_PATH, Harness

VALIDATION = f"{SKILL}/evals/validation.jsonl"
HAIKU = "claude-haiku-5-5"
FIXED = "---\nname: demo-fam\ndescription: fixed\n---\n\n# Fixed\n\nname is a string.\n"


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def output_for(case_id: str) -> str:
    """A student output with values no dev or validation row holds, so a leak of it is visible."""
    return json.dumps({"name": f"out{case_id.replace('-', '')}", "count": int(f"{ord(case_id[0])}{case_id[2:].replace('-', '')}")})


class FixPrompt(Harness):
    """dev_eval on the harness spec commit: dev rows d-10-0..2 and d-11-0..2, validation rows v-10-0 and v-11-0."""

    def run_fix(self, failing: set[str], log=None) -> str:
        """One failing evaluation, one fix, one clean evaluation; returns the fix prompt."""
        runs = [failing, set()]
        dev_rows = jsonl(self.worktree / SKILL / "evals" / "dev.jsonl")

        def evaluate(root, sid, model, sandbox=None):
            failing_now = runs.pop(0) if runs else set()
            cases = [*jsonl(root / SKILL / "evals" / "dev.jsonl"), *jsonl(root / VALIDATION)]
            trials = [{"case_id": c["id"], "seed": 1, "grade_passed": c["id"] not in failing_now,
                       "final_output": output_for(c["id"]),
                       "grade_log": (log or (lambda case: "FIX: name must be str."))(c)} for c in cases]
            return {"summary": {"failures": len(failing_now)}, "trials": trials}

        self.router.replies = [(reply({SKILL_MD_PATH: FIXED}), HAIKU)]
        Author(router=self.router, model="student-1", state=self.state, evaluate=evaluate)(
            context(self.worktree, "dev_eval"))
        self.assertEqual(len(self.router.calls), 1)
        self.assertEqual(len(dev_rows), 6)
        return self.router.calls[0]["prompt"]

    def validation_strings(self) -> list[str]:
        """Every validation input, expected and output, whole and as each leaf value, as it could be quoted."""
        found = []
        for case in jsonl(self.worktree / VALIDATION):
            output = output_for(case["id"])
            for value in (case["input"], case["expected"], json.loads(output)):
                found += [json.dumps(value), *(leaf for leaf in leaves(value) if len(leaf) > 2)]
            found += [output, case["id"]]
        return found

    def test_case_15_two_dev_and_two_validation_failures(self) -> None:
        prompt = self.run_fix({"d-10-0", "d-11-0", "v-10-0", "v-11-0"})
        dev = {row["id"]: row for row in jsonl(self.worktree / SKILL / "evals" / "dev.jsonl")}
        for case_id in ("d-10-0", "d-11-0"):
            self.assertIn(f"### {case_id} (seed 1)", prompt)
            self.assertIn("input: " + json.dumps(dev[case_id]["input"]), prompt)
            self.assertIn("expected: " + json.dumps(dev[case_id]["expected"]), prompt)
            self.assertIn("student output: " + output_for(case_id), prompt)
        self.assertNotIn("d-10-1", prompt)  # a passing dev row is not shown
        self.assertIn("### validation: 2 failures", prompt)
        self.assertIn("- 2x FIX: name must be str.", prompt)
        for text in self.validation_strings():
            self.assertNotIn(text, prompt)

    def test_no_validation_value_in_the_prompt_even_when_the_checker_quotes_it(self) -> None:
        def quoting(case: dict) -> str:
            output = output_for(case["id"])
            return "\n".join([
                f"FIX: expected {json.dumps(case['expected'])}, got {output}.",
                f"FIX: name should be {case['expected']['name']}, not {json.loads(output)['name']}.",
                f"FIX: read the input {case['input']!r} again.",
                f"FIX: case {case['id']} count is {json.loads(output)['count']}.",
            ])

        prompt = self.run_fix({"d-10-0", "v-10-0", "v-11-0"}, log=quoting)
        for text in self.validation_strings():
            self.assertNotIn(text, prompt)
        # the masked lines still group across the two validation cases
        self.assertIn("- 2x FIX: name should be <hidden>, not <hidden>.", prompt)
        self.assertIn("- 2x FIX: case <hidden> count is <hidden>.", prompt)
        self.assertIn("FIX: case d-10-0 count is 100100.", prompt)
        # the dev row's own values stay in full
        self.assertIn("FIX: name should be item10x0, not outd100.", prompt)

    def test_only_validation_failures_show_no_rows(self) -> None:
        prompt = self.run_fix({"v-11-0"})
        self.assertNotIn("### d-", prompt)
        self.assertNotIn("### v-", prompt)
        self.assertIn("### validation: 1 failure\n", prompt)
        for text in self.validation_strings():
            self.assertNotIn(text, prompt)


class FixRows(unittest.TestCase):
    DEV = {f"d-{k}": {"id": f"d-{k}", "input": f"in {k}", "expected": {"n": k}} for k in range(12)}
    HIDDEN = {f"v-{k}": {"id": f"v-{k}", "input": f"secret {k}", "expected": {"n": 900 + k}} for k in range(3)}

    def trial(self, case_id: str, log: str = "FIX: n must be int.") -> dict:
        return {"case_id": case_id, "seed": 1, "final_output": '{"n": "x"}', "grade_log": log}

    def shown(self, text: str) -> list[str]:
        return [line.split()[1] for line in text.splitlines() if line.startswith("### ")]

    def test_dev_rows_fill_every_slot_and_validation_is_counted(self) -> None:
        failing = [self.trial(f"v-{k}") for k in range(3)] + [self.trial(f"d-{k}") for k in range(12)]
        text = fix_rows(failing, self.DEV, self.HIDDEN)
        self.assertEqual(self.shown(text), [f"d-{k}" for k in range(FIX_ROWS)] + ["validation:"])
        self.assertIn("### validation: 3 failures", text)
        self.assertIn("- 3x FIX: n must be int.", text)
        self.assertNotIn("secret", text)

    def test_few_dev_failures_keep_their_order(self) -> None:
        text = fix_rows([self.trial("d-3"), self.trial("d-1")], self.DEV, self.HIDDEN)
        self.assertEqual(self.shown(text), ["d-3", "d-1"])
        self.assertNotIn("validation", text)

    def test_a_trial_outside_the_dev_rows_is_counted_not_shown(self) -> None:
        for case_id in ("v-0", "x-unknown", "v-not-in-hidden"):
            with self.subTest(case_id=case_id):
                text = fix_rows([self.trial(case_id)], self.DEV, self.HIDDEN)
                self.assertEqual(self.shown(text), ["validation:"])
                self.assertNotIn(case_id, text)

    def test_counts_are_per_fix_line_and_a_trial_without_one_is_counted(self) -> None:
        failing = [self.trial("v-0", "FIX: a.\nFIX: b."), self.trial("v-1", "FIX: a."), self.trial("v-2", "crash")]
        text = fix_rows(failing, self.DEV, self.HIDDEN)
        self.assertIn("### validation: 3 failures", text)
        self.assertIn("- 2x FIX: a.", text)
        self.assertIn("- 1x FIX: b.", text)
        self.assertIn("- 1x (no FIX line)", text)


class Mask(unittest.TestCase):
    CASE = {"input": "pay 1,200 to Ann Lee", "expected": {"payee": "Ann Lee", "amount": 1200, "ok": True}}

    def test_case_values_are_masked_as_whole_tokens(self) -> None:
        line = "FIX: payee must be Ann Lee and amount 1200, not 12000 or 1200.5; got Bob."
        self.assertEqual(mask(line, self.CASE, '{"payee": "Bob"}'),
                         "FIX: payee must be <hidden> and amount <hidden>, not 12000 or 1200.5; got <hidden>.")

    def test_a_line_without_case_values_is_unchanged(self) -> None:
        line = "FIX: amount must be a number, not a string."
        self.assertEqual(mask(line, self.CASE, "not json"), line)

    def test_true_false_and_null_are_not_case_values(self) -> None:
        self.assertEqual(leaves({"a": [True, None, 0, "x"]}), ["0", "x"])


if __name__ == "__main__":
    unittest.main()
