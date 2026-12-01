import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0012" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0012_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "budget 1000; T1 supplies 200 authorized; T2 utilities 150 not authorized",
    "expected": {
        "transactions": [
            {"id": "T1", "category": "supplies", "amount": 200, "authorized": True, "within_budget": True},
            {"id": "T2", "category": "utilities", "amount": 150, "authorized": False, "within_budget": True},
        ],
        "total_spent": 350,
    },
}


class TestS0012(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, json.dumps(CASE["expected"])), [])

    def test_string_authorized_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["transactions"][0]["authorized"] = "true"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["total_spent"] = 351
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
