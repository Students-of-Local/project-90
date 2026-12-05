import importlib.util
import json
import unittest
from pathlib import Path


checker_path = Path(__file__).resolve().parents[2] / "skills" / "s0819" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0819_check", checker_path)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

answer_path = Path(__file__).resolve().parents[2] / "skills" / "s0819" / "scripts" / "answer.py"
ans_spec = importlib.util.spec_from_file_location("s0819_answer", answer_path)
ans_module = importlib.util.module_from_spec(ans_spec)
ans_spec.loader.exec_module(ans_module)


class TestS0819Checker(unittest.TestCase):
    def setUp(self):
        self.facts = {
            "office_id": "CLINIC-401",
            "as_of_date": "2025-10-15",
            "patients": [
                {
                    "patient_id": "P-101",
                    "patient_name": "Eleanor Vance",
                    "last_visit_date": "2025-04-15",
                    "periodontal_status": "healthy",
                    "caries_risk": "low",
                    "preferred_contact": "sms",
                    "scheduled_appointment": "no",
                },
                {
                    "patient_id": "P-102",
                    "patient_name": "Marcus Brody",
                    "last_visit_date": "2025-06-30",
                    "periodontal_status": "perio_maintenance",
                    "caries_risk": "high",
                    "preferred_contact": "call",
                    "scheduled_appointment": "yes",
                },
            ],
        }
        self.expected = ans_module.answer(self.facts)
        self.case = {
            "input": self.facts,
            "expected": self.expected,
        }

    def test_valid_output(self):
        output_str = json.dumps(self.expected)
        res_runtime = checker.check_runtime(self.case["input"], output_str)
        self.assertEqual(res_runtime, [])
        res_grade = checker.check_grade(self.case, output_str)
        self.assertEqual(res_grade, [])

    def test_missing_field(self):
        bad = dict(self.expected)
        del bad["total_patients"]
        self.assertTrue(checker.check_grade(self.case, json.dumps(bad)))

    def test_first_text_field_altered(self):
        bad = dict(self.expected)
        bad["office_id"] = "x"
        self.assertTrue(checker.check_grade(self.case, json.dumps(bad)))

    def test_type_change(self):
        bad = dict(self.expected)
        bad["total_patients"] = str(bad["total_patients"])
        self.assertTrue(checker.check_grade(self.case, json.dumps(bad)))

    def test_numeric_field_altered(self):
        bad = dict(self.expected)
        bad["immediate_contact_count"] = bad["immediate_contact_count"] + 1
        self.assertTrue(checker.check_grade(self.case, json.dumps(bad)))

    def test_empty_output(self):
        self.assertTrue(checker.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(checker.check_grade(self.case, json.dumps(self.expected) + "junk"))

    def test_leap_year_capping(self):
        facts = {
            "office_id": "LEAP-CLINIC",
            "as_of_date": "2024-03-01",
            "patients": [
                {
                    "patient_id": "P-LEAP",
                    "patient_name": "Theodora Crain",
                    "last_visit_date": "2023-08-31",
                    "periodontal_status": "healthy",
                    "caries_risk": "low",
                    "preferred_contact": "sms",
                    "scheduled_appointment": "no",
                }
            ],
        }
        ans = ans_module.answer(facts)
        # 2023-08-31 + 6 months -> 2024-02-29 (2024 is leap year)
        self.assertEqual(ans["patients"][0]["due_date"], "2024-02-29")


if __name__ == "__main__":
    unittest.main()
