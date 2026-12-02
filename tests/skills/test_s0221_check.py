from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

CHECK_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0221" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("check_s0221", CHECK_PATH)
check_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_mod)
check_grade = check_mod.check_grade
check_runtime = check_mod.check_runtime

ANSWER_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0221" / "scripts" / "answer.py"
spec_ans = importlib.util.spec_from_file_location("answer_s0221", ANSWER_PATH)
ans_mod = importlib.util.module_from_spec(spec_ans)
spec_ans.loader.exec_module(ans_mod)
answer = ans_mod.answer


class TestS0221Check(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = {
            "audit_id": "AUD-2026-001",
            "engagement_name": "Procure-to-Pay Internal Controls",
            "finding_date": "2026-03-15",
            "recorded_amount": 150000.0,
            "audited_amount": 132000.0,
            "control_deficiency_type": "operating_ineffectiveness",
            "remediation_window": "immediate_30_days",
        }
        self.expected = answer(self.facts)
        self.case = {
            "input": self.facts,
            "expected": self.expected,
        }

    def test_valid_output_passes(self) -> None:
        valid_json = json.dumps(self.expected)
        self.assertEqual(check_runtime(self.case["input"], valid_json), [])
        self.assertEqual(check_grade(self.case, valid_json), [])

    def test_empty_output_fails(self) -> None:
        self.assertTrue(check_grade(self.case, ""))

    def test_dropped_field_fails(self) -> None:
        bad = dict(self.expected)
        del bad["severity_classification"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self) -> None:
        bad = dict(self.expected)
        bad["variance_amount"] = str(bad["variance_amount"])
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_one_char_change_fails(self) -> None:
        bad = dict(self.expected)
        bad["audit_id"] = "AUD-2026-002"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_numeric_slight_change_fails(self) -> None:
        bad = dict(self.expected)
        bad["variance_amount"] = float(bad["variance_amount"]) + 0.05
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_first_text_field_set_to_x_fails(self) -> None:
        bad = dict(self.expected)
        bad["audit_id"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_junk_appended_fails(self) -> None:
        bad_str = json.dumps(self.expected) + "junk"
        self.assertTrue(check_grade(self.case, bad_str))


if __name__ == "__main__":
    unittest.main()
