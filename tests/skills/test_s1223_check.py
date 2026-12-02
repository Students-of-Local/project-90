import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1223" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1223_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

GOOD = {
    "employee_name": "Dana", "employee_id": "E-40217", "pay_type": "hourly",
    "annual_pay": 54340.0, "filing_status": "married", "allowances": 2,
    "health_plan": "family", "retirement_pct": 4.0,
    "direct_deposit_account": "Harbor Supply Co", "start_date": "2026-03-02",
}


class T(unittest.TestCase):
    def setUp(self):
        self.case = {"input": "x", "expected": GOOD}

    def test_good_passes(self):
        self.assertEqual(chk.check_grade(self.case, json.dumps(GOOD)), [])

    def test_bad_name_fails(self):
        bad = dict(GOOD, employee_name="x")
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_bad_type_fails(self):
        bad = dict(GOOD, allowances="2")
        self.assertTrue(chk.check_grade(self.case, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(chk.check_grade(self.case, "nope"))


if __name__ == "__main__":
    unittest.main()
