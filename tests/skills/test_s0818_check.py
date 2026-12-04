import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0818" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0818_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "clinic": "Harbor Animal Clinic",
    "appointments": [{"client": "Dana Whitfield", "date": "2026-03-02", "status": "completed"}],
    "payments_total": 120.5,
    "payments": [{"client": "Dana Whitfield", "amount": 120.5, "method": "card"}],
    "budget_remaining": 1799.25,
    "record_count": 2,
}
CASE = {"input": "", "expected": EXPECTED}


class TestS0818Check(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_clinic_fails(self):
        bad = dict(EXPECTED, clinic="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, payments_total="120.5")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = dict(EXPECTED, appointments=[{"client": "Dana Whitfield", "date": "03/02/2026", "status": "completed"}])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bool_count_fails(self):
        bad = dict(EXPECTED, record_count=True)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_runtime_flags_bad_json(self):
        self.assertTrue(check_runtime("", "not json"))


if __name__ == "__main__":
    unittest.main()
