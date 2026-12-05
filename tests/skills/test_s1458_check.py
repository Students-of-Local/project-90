import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1458" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1458_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "...",
    "expected": {
        "driver": "Marlow Greaves",
        "vehicle": "Unit 14",
        "total_hours": 18.75,
        "total_cargo_kg": 1650.5,
        "billed_total": 896.4,
        "noncompliant_count": 1,
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1458(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_hours_fails(self):
        bad = dict(CASE["expected"], total_hours=19.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], billed_total="896.4")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_count_fails(self):
        bad = dict(CASE["expected"], noncompliant_count=2)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
