import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1319" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1319_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

GOOD = {"record_id": "RO-40213", "customer": "Harbor Supply Co", "labor_hours": 1.5,
        "labor_total": 127.5, "parts_total": 85.0, "expense_total": 19.25,
        "tax_total": 17.6, "grand_total": 249.35, "status": "billable"}
CASE = {"input": "packet", "expected": GOOD}


class TestS1319(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_wrong_total_fails(self):
        bad = dict(GOOD, grand_total=250.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(GOOD, status="warranty")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(GOOD, labor_hours="1.5")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
