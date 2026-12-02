from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

CHECKER_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0315" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check_mod", CHECKER_PATH)
assert spec and spec.loader
check_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_mod)

ANSWER_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0315" / "scripts" / "answer.py"
ans_spec = importlib.util.spec_from_file_location("answer_mod", ANSWER_PATH)
assert ans_spec and ans_spec.loader
answer_mod = importlib.util.module_from_spec(ans_spec)
ans_spec.loader.exec_module(answer_mod)


class TestS0315Checker(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = {
            "project_id": "PRJ-101",
            "deliverable_id": "DEL-202",
            "min_pass_rate_pct": 95.0,
            "actual_pass_rate_pct": 98.5,
            "max_critical_defects": 0,
            "actual_critical_defects": 0,
        }
        self.expected = answer_mod.answer(self.facts)
        self.case = {
            "input": "Project: PRJ-101, Deliverable: DEL-202, actual pass rate: 98.5%, critical defects: 0",
            "facts": self.facts,
            "expected": self.expected,
        }

    def test_valid_output_passes(self) -> None:
        out_str = json.dumps(self.expected)
        runtime_errs = check_mod.check_runtime(self.case["input"], out_str)
        self.assertEqual(runtime_errs, [])
        grade_errs = check_mod.check_grade(self.case, out_str)
        self.assertEqual(grade_errs, [])

    def test_rejected_and_resubmit_scenarios(self) -> None:
        # Test REVISE_AND_RESUBMIT
        f_revise = dict(self.facts, actual_pass_rate_pct=92.0, actual_critical_defects=0)
        exp_revise = answer_mod.answer(f_revise)
        self.assertEqual(exp_revise["submission_decision"], "REVISE_AND_RESUBMIT")
        self.assertFalse(exp_revise["meets_quality_standards"])

        # Test REJECTED
        f_reject = dict(self.facts, actual_pass_rate_pct=99.0, actual_critical_defects=1)
        exp_reject = answer_mod.answer(f_reject)
        self.assertEqual(exp_reject["submission_decision"], "REJECTED")
        self.assertFalse(exp_reject["meets_quality_standards"])

    def test_empty_output_fails(self) -> None:
        self.assertTrue(check_mod.check_grade(self.case, ""))

    def test_missing_field_fails(self) -> None:
        bad = dict(self.expected)
        del bad["submission_decision"]
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_first_text_field_wrong_fails(self) -> None:
        bad = dict(self.expected, project_id="x")
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self) -> None:
        bad = dict(self.expected, meets_quality_standards="true")
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

        bad2 = dict(self.expected, critical_defects_count=True)
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad2)))

    def test_one_character_number_change_fails(self) -> None:
        bad = dict(self.expected, test_pass_rate_pct=98.4)
        self.assertTrue(check_mod.check_grade(self.case, json.dumps(bad)))

    def test_junk_appended_fails(self) -> None:
        bad_str = json.dumps(self.expected) + "\nextra junk"
        self.assertTrue(check_mod.check_grade(self.case, bad_str))


if __name__ == "__main__":
    unittest.main()
