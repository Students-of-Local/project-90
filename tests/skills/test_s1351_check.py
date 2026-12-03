import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1351" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1351_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

GOOD = {
    "customer_name": "Maya Ortiz",
    "service_type": "repair",
    "scheduled_day": "tuesday",
    "scheduled_hour": 9,
    "work_order_status": "opened",
    "house_requisition_count": 2,
    "stock_order_count": 1,
}

CASE = {"input": "x", "expected": GOOD}


class S1351CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_fences_fail(self):
        self.assertTrue(check_runtime("x", "```json\n" + json.dumps(GOOD) + "\n```"))

    def test_wrong_day_case_fails(self):
        bad = dict(GOOD, scheduled_day="Tuesday")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_hour_fails(self):
        bad = dict(GOOD, scheduled_hour="9")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_count_fails(self):
        bad = dict(GOOD, stock_order_count=2)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
