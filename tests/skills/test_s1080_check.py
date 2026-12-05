import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1080" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1080_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

CASE = {
    "input": "Customer: Harbor Supply Co. Principal 12000, annual rate 6 percent, term 24 months, payments made 6, status current.",
    "expected": {
        "customer_name": "Harbor Supply Co",
        "outstanding_balance": 9335.17,
        "payments_remaining": 18,
        "status": "current",
    },
}


class TestS1080Check(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_wrong_balance_fails(self):
        bad = dict(CASE["expected"], outstanding_balance=9000.00)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], status="late")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], payments_remaining="18")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "not json"))


if __name__ == "__main__":
    unittest.main()
