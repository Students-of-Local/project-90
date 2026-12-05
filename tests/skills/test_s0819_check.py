from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

CHECKER_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0819" / "scripts" / "check.py"
ANSWER_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0819" / "scripts" / "answer.py"

spec = importlib.util.spec_from_file_location("check", CHECKER_PATH)
check_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_mod)
check_runtime = check_mod.check_runtime
check_grade = check_mod.check_grade

ans_spec = importlib.util.spec_from_file_location("answer", ANSWER_PATH)
ans_mod = importlib.util.module_from_spec(ans_spec)
ans_spec.loader.exec_module(ans_mod)
answer_fn = ans_mod.answer


class TestS0819Checker(unittest.TestCase):
    def setUp(self) -> None:
        self.facts = {
            "clinic_name": "Apex Family Dental Care",
            "as_of_date": "2026-06-01",
            "patients": [
                {
                    "patient_id": "PT-4091",
                    "patient_name": "Eleanor Vance",
                    "last_visit_date": "2026-03-01",
                    "clinical_category": "perio_maintenance",
                    "preferred_contact": "phone",
                },
                {
                    "patient_id": "PT-8104",
                    "patient_name": "Marcus Brody",
                    "last_visit_date": "2025-11-15",
                    "clinical_category": "routine_adult",
                    "preferred_contact": "email",
                },
            ],
        }
        self.expected = answer_fn(self.facts)
        self.case = {
            "input": self.facts,
            "expected": self.expected,
        }

    def test_valid_output_passes(self) -> None:
        out_str = json.dumps(self.expected)
        runtime_res = check_runtime(self.case["input"], out_str)
        self.assertEqual(runtime_res, [])
        grade_res = check_grade(self.case, out_str)
        self.assertEqual(grade_res, [])

    def test_empty_output_fails(self) -> None:
        self.assertTrue(check_runtime(self.case["input"], ""))
        self.assertTrue(check_grade(self.case, ""))

    def test_missing_field_fails(self) -> None:
        bad = dict(self.expected)
        del bad["clinic_name"]
        bad_str = json.dumps(bad)
        self.assertTrue(check_grade(self.case, bad_str))

    def test_text_field_altered_fails(self) -> None:
        bad = dict(self.expected)
        bad["clinic_name"] = "x"
        bad_str = json.dumps(bad)
        self.assertTrue(check_grade(self.case, bad_str))

    def test_type_change_fails(self) -> None:
        bad = dict(self.expected)
        bad["overdue_count"] = "1"
        bad_str = json.dumps(bad)
        self.assertTrue(check_grade(self.case, bad_str))

    def test_one_char_changed_fails(self) -> None:
        bad = json.loads(json.dumps(self.expected))
        bad["patients"][0]["recall_due_date"] = "2026-06-02"
        bad_str = json.dumps(bad)
        self.assertTrue(check_grade(self.case, bad_str))

    def test_runtime_leaks_no_expected(self) -> None:
        # Verify runtime check does not leak expected values
        bad_output = json.dumps({"clinic_name": 123})
        fixes = check_runtime(self.case["input"], bad_output)
        self.assertTrue(len(fixes) > 0)
        for fix in fixes:
            self.assertNotIn("Apex Family Dental Care", fix)
            self.assertNotIn("Eleanor Vance", fix)


if __name__ == "__main__":
    unittest.main()
