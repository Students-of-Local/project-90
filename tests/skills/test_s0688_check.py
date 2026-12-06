from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

CHECK_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0688" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0688_check", CHECK_PATH)
s0688_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s0688_check)
check_runtime = s0688_check.check_runtime
check_grade = s0688_check.check_grade

ANSWER_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0688" / "scripts" / "answer.py"
ans_spec = importlib.util.spec_from_file_location("s0688_answer", ANSWER_PATH)
s0688_answer = importlib.util.module_from_spec(ans_spec)
ans_spec.loader.exec_module(s0688_answer)
answer = s0688_answer.answer


class TestS0688Check(unittest.TestCase):
    def setUp(self):
        self.facts = {
            "course_id": "CTE-WELD-201",
            "program_type": "industrial_trades",
            "required_hours": 150.0,
            "skills_required": 12,
            "students": [
                {
                    "student_id": "STU-9021",
                    "student_name": "Marcus Vance",
                    "attended_hours": 145.0,
                    "make_up_hours": 10.0,
                    "make_up_approved": "yes",
                    "skills_assessed": 12,
                    "competency_score_pct": 88.5,
                    "safety_agreement_on_file": "yes",
                    "parent_consent_on_file": "yes",
                },
                {
                    "student_id": "STU-9022",
                    "student_name": "Elena Rostova",
                    "attended_hours": 120.0,
                    "make_up_hours": 5.0,
                    "make_up_approved": "no",
                    "skills_assessed": 10,
                    "competency_score_pct": 74.0,
                    "safety_agreement_on_file": "yes",
                    "parent_consent_on_file": "no",
                }
            ]
        }
        self.expected = answer(self.facts)
        self.case = {
            "input": "dummy input representation",
            "facts": self.facts,
            "expected": self.expected
        }

    def test_pass_valid(self):
        valid_output = json.dumps(self.expected)
        self.assertEqual(check_runtime(self.case["input"], valid_output), [])
        self.assertEqual(check_grade(self.case, valid_output), [])

    def test_fail_empty(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_fail_dropped_field(self):
        bad = json.loads(json.dumps(self.expected))
        del bad["course_id"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_fail_text_tampered(self):
        bad = json.loads(json.dumps(self.expected))
        bad["course_id"] = "CTE-WELD-999"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_fail_number_changed(self):
        bad = json.loads(json.dumps(self.expected))
        bad["audited_roster"][0]["attendance_rate_pct"] = 99.9
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_fail_type_change(self):
        bad = json.loads(json.dumps(self.expected))
        bad["summary"]["total_enrolled"] = "2"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
