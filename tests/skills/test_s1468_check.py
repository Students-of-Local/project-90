import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1468" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1468_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Driver Alvin Corrow, Unit 14, week of March 9, 58.5 on-duty hours, service due, last serviced 2026-01-20.",
    "expected": {
        "driver": "Alvin Corrow",
        "vehicle": "Unit 14",
        "period": "Week of March 9",
        "total_hours": 58.5,
        "hours_status": "within",
        "service_status": "due",
        "last_service_date": "2026-01-20",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1468Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_hours_status_fails(self):
        bad = dict(CASE["expected"], hours_status="exceeds")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], total_hours="58.5")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_date_fails(self):
        bad = dict(CASE["expected"], last_service_date="2026-01-21")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails_runtime(self):
        bad = dict(CASE["expected"], note="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_non_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "not json"))


if __name__ == "__main__":
    unittest.main()
