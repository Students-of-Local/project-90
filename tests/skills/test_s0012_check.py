import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0012" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0012_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Department: Harbor Supply Co. Appropriation: 233,000. Payroll: 141,500.",
    "expected": {
        "department": "Harbor Supply Co",
        "payroll_remaining": 91500,
        "transactions": [
            {"payee": "Riverside Produce", "authorized": "yes", "budget_line": "within"},
            {"payee": "Oakgate Linens", "authorized": "no", "budget_line": "over"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0012Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_remaining_fails(self):
        bad = dict(CASE["expected"], payroll_remaining=91501)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_department_case_fails(self):
        bad = dict(CASE["expected"], department="harbor supply co")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_budget_line_flipped_fails(self):
        bad = json.loads(GOOD)
        bad["transactions"][0]["budget_line"] = "over"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["payroll_remaining"] = "91500"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_prose_wrapper_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "Here: " + GOOD))


if __name__ == "__main__":
    unittest.main()
