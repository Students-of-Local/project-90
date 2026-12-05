import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1273" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1273_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

GOOD = {
    "employer": "Harbor Supply Co", "quarter": "Q2", "federal_withholding": 21830,
    "fica_employee": 13733.25, "fica_employer": 13733.25, "total_federal_deposit": 49296.5,
    "futa_liability": 252, "state_unemployment_liability": 1647,
    "state_return_status": "filed on time", "federal_return_status": "late",
    "federal_due_date": "2026-07-31", "state_due_date": "2026-07-31",
}
CASE = {"input": {}, "expected": GOOD}


class S1273CheckTests(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, json.dumps(GOOD)), [])

    def test_wrong_amount_fails(self):
        bad = dict(GOOD, futa_liability=253)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(GOOD, federal_withholding="21830")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(GOOD, state_return_status="late")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
