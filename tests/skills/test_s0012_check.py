import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0012" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0012", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": {},
    "expected": {
        "transactions": [
            {"id": "T1", "category": "supplies", "amount": 1200, "authorized": True, "within_budget": True},
            {"id": "T2", "category": "equipment", "amount": 800, "authorized": False, "within_budget": True},
        ],
        "total_over_budget": 0,
    },
}


class TestS0012Check(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_string_authorized_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["transactions"][0]["authorized"] = "true"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_amount_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["transactions"][0]["amount"] = 1201
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
