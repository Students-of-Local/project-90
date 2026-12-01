"""Rule 5 of research/PILOT-DIAGNOSIS.md "Factory change": the fixer sees dev rows only (cases 19, 20, 31, 32).

Fix prompts show the failing dev rows in full. A failing validation case shows none of its input, expected, output
or FIX text: it adds 1 to the count on each dev line whose masked form its masked FIX lines all match, or else it
goes into the bare count "validation: N other failures".
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from p90.factory.author import FIX_ROWS, Author, fix_rows, mask_fix
from tests.factory_family_fixtures import context, reply
from tests.test_factory_grader import SKILL, SKILL_MD_PATH, Harness

VALIDATION = f"{SKILL}/evals/validation.jsonl"
HAIKU = "claude-haiku-5-5"
FIXED = "---\nname: demo-fam\ndescription: fixed\n---\n\n# Fixed\n\nname is a string.\n"
COUNT = " (validation cases failing on this line: {})"


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def output_for(case_id: str) -> str:
    """A student output with values no dev or validation row holds, so a leak of it is visible."""
    return json.dumps({"name": f"out{case_id.replace('-', '')}", "count": int(f"{ord(case_id[0])}{case_id[2:].replace('-', '')}")})


class FixPrompt(Harness):
    """dev_eval on the harness spec commit: dev rows d-10-0..2 and d-11-0..2, validation rows v-10-0 and v-11-0."""

    def run_fix(self, failing: set[str], log) -> str:
        """One failing evaluation and one fix; returns the fix prompt. `log(case)` is the case's checker output."""
        runs = [failing]

        def evaluate(root, sid, model, sandbox=None, first_seed=1):
            failing_now = runs.pop(0) if runs else set()
            cases = [*jsonl(root / SKILL / "evals" / "dev.jsonl"), *jsonl(root / VALIDATION)]
            trials = [{"case_id": c["id"], "seed": 1, "grade_passed": c["id"] not in failing_now,
                       "final_output": output_for(c["id"]), "grade_log": log(c)} for c in cases]
            return {"summary": {"failures": len(failing_now)}, "trials": trials}

        self.router.replies = [(reply({SKILL_MD_PATH: FIXED}), HAIKU)]
        Author(router=self.router, model="student-1", state=self.state, evaluate=evaluate)(
            context(self.worktree, "dev_eval"))
        self.assertEqual(len(self.router.calls), 1)
        return self.router.calls[0]["prompt"]

    def assert_no_validation_text(self, prompt: str, logs=None) -> None:
        """No validation id, input, expected or output, whole or as any value inside it, and no FIX text."""
        for case in jsonl(self.worktree / VALIDATION):
            output = json.loads(output_for(case["id"]))
            texts = [case["id"], case["input"], json.dumps(case["expected"]), json.dumps(output),
                     case["expected"]["name"], output["name"], str(output["count"])]
            texts += [line for line in (logs(case) if logs else "").splitlines()]
            for text in texts:
                self.assertNotIn(text, prompt)

    def test_case_19_validation_lines_that_match_dev_lines_are_counted_there(self) -> None:
        def log(case):
            return f"FIX: name must be '{case['expected']['name']}', not '{json.loads(output_for(case['id']))['name']}'."

        prompt = self.run_fix({"d-10-0", "d-11-0", "v-10-0", "v-11-0"}, log)
        dev = {row["id"]: row for row in jsonl(self.worktree / SKILL / "evals" / "dev.jsonl")}
        for case_id in ("d-10-0", "d-11-0"):
            self.assertIn(f"### {case_id} (seed 1)", prompt)
            self.assertIn("input: " + json.dumps(dev[case_id]["input"]), prompt)
            self.assertIn("expected: " + json.dumps(dev[case_id]["expected"]), prompt)
            self.assertIn("checker: " + log(dev[case_id]) + COUNT.format(2), prompt)
        self.assertNotRegex(prompt, r"\nvalidation: \d+ other failures")
        self.assert_no_validation_text(prompt, log)

    def test_case_20_an_unmatched_validation_line_is_a_bare_count(self) -> None:
        def log(case):
            if case["id"].startswith("v-"):
                return "FIX: formula must be 'fulfilled / attempted'"
            return "FIX: name must be str."

        prompt = self.run_fix({"d-10-0", "v-10-0"}, log)
        self.assertIn("\nvalidation: 1 other failures", prompt)
        self.assertIn("checker: FIX: name must be str.\n", prompt)  # no count on the dev line
        for text in ("fulfilled / attempted", "formula must"):
            self.assertNotIn(text, prompt)
        self.assert_no_validation_text(prompt, log)

    def test_case_31_quoted_values_differ_and_still_match(self) -> None:
        def log(case):
            return "FIX: must be 'YANKEE'" if case["id"].startswith("v-") else "FIX: must be 'XRAY'"

        prompt = self.run_fix({"d-10-0", "v-11-0"}, log)
        self.assertIn("checker: FIX: must be 'XRAY'" + COUNT.format(1), prompt)
        self.assertNotIn("YANKEE", prompt)
        self.assertNotRegex(prompt, r"\nvalidation: \d+ other failures")

    def test_case_32_one_matching_and_one_other_line_is_unmatched(self) -> None:
        def log(case):
            if case["id"] == "v-10-0":
                return "FIX: name must be str.\nFIX: count must be under 'LIMA'."
            return "FIX: name must be str."

        prompt = self.run_fix({"d-10-0", "v-10-0"}, log)
        self.assertIn("\nvalidation: 1 other failures", prompt)
        self.assertIn("checker: FIX: name must be str.\n", prompt)  # the matching line gets no count
        for text in ("LIMA", "count must be under"):
            self.assertNotIn(text, prompt)

    def test_only_validation_failures_show_no_rows(self) -> None:
        prompt = self.run_fix({"v-10-0", "v-11-0"}, lambda case: f"FIX: name is {case['id']}.")
        self.assertNotIn("### ", prompt)
        self.assertIn("\nvalidation: 2 other failures", prompt)
        self.assertNotIn("name is", prompt)
        self.assert_no_validation_text(prompt)


class FixRows(unittest.TestCase):
    DEV = {f"d-{k}": {"id": f"d-{k}", "input": f"in {k}", "expected": {"n": k}} for k in range(12)}

    def trial(self, case_id: str, log: str = "FIX: n must be int.", seed: int = 1) -> dict:
        return {"case_id": case_id, "seed": seed, "final_output": '{"n": "x"}', "grade_log": log}

    def shown(self, text: str) -> list[str]:
        return [line.split()[1] for line in text.splitlines() if line.startswith("### ")]

    def test_a_validation_case_counts_once_however_many_seeds_fail(self) -> None:
        failing = [self.trial("d-0"), *(self.trial("v-0", seed=s) for s in (1, 2, 3)), self.trial("v-1", seed=2)]
        self.assertIn("FIX: n must be int." + COUNT.format(2), fix_rows(failing, self.DEV))
        failing = [*(self.trial("v-0", "FIX: other 'A'", seed=s) for s in (1, 2, 3))]
        self.assertEqual(fix_rows(failing, self.DEV), "validation: 1 other failures")

    def test_a_case_s_lines_are_pooled_across_its_seeds(self) -> None:
        failing = [self.trial("d-0", "FIX: a 1."), self.trial("v-0", "FIX: a 2.", 1), self.trial("v-0", "FIX: b.", 2)]
        self.assertIn("validation: 1 other failures", fix_rows(failing, self.DEV))  # its b line matches no dev line

    def test_dev_rows_fill_the_slots_and_a_match_must_be_shown(self) -> None:
        failing = [self.trial(f"d-{k}") for k in range(FIX_ROWS)] + [self.trial("d-11", "FIX: late 'z'.")]
        failing += [self.trial("v-0"), self.trial("v-1", "FIX: late 'q'.")]
        text = fix_rows(failing, self.DEV)
        self.assertEqual(self.shown(text), [f"d-{k}" for k in range(FIX_ROWS)])
        self.assertEqual(text.count(COUNT.format(1)), FIX_ROWS)  # v-0 matches the line every shown row prints
        self.assertTrue(text.endswith("validation: 1 other failures"))  # v-1 matches only d-11, which is not shown

    def test_a_validation_case_with_no_fix_line_is_other(self) -> None:
        text = fix_rows([self.trial("d-0", "crash"), self.trial("v-0", "crash")], self.DEV)
        self.assertIn("checker: (no FIX line)", text)
        self.assertTrue(text.endswith("validation: 1 other failures"))

    def test_an_id_outside_the_dev_rows_is_never_shown(self) -> None:
        for case_id in ("v-0", "x-unknown", "v-3"):
            with self.subTest(case_id=case_id):
                text = fix_rows([self.trial(case_id, f"FIX: {case_id}")], self.DEV)
                self.assertEqual(text, "validation: 1 other failures")

    def test_few_dev_failures_keep_their_order(self) -> None:
        self.assertEqual(self.shown(fix_rows([self.trial("d-3"), self.trial("d-1")], self.DEV)), ["d-3", "d-1"])


class MaskFix(unittest.TestCase):
    def test_digits_and_quoted_spans(self) -> None:
        cases = {
            "FIX: total 1,234.50 must be 'abc'.": 'FIX: total 0,0.0 must be "...".',
            "FIX: 'a' and \"b c\" and 'd'": 'FIX: "..." and "..." and "..."',  # the shortest span each time
            "FIX: line 12 of 'it''s'": 'FIX: line 0 of "...""..."',
            "FIX: name must be str.": "FIX: name must be str.",
            "FIX: an 'unclosed quote 7": "FIX: an 'unclosed quote 0",
        }
        for line, masked in cases.items():
            with self.subTest(line=line):
                self.assertEqual(mask_fix(line), masked)

    def test_different_values_of_one_rule_share_a_form(self) -> None:
        self.assertEqual(mask_fix("FIX: total must be 13.75, got '12'"), mask_fix("FIX: total must be 9.1, got 'x y'"))
        self.assertNotEqual(mask_fix("FIX: total must be 13.75"), mask_fix("FIX: tax must be 13.75"))


if __name__ == "__main__":
    unittest.main()
