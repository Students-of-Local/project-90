import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1014" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1014_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "account_id": "ACCT-4471",
    "positions": [
        {"symbol": "HRBR", "quantity": 120, "unrealized_gain": 660.0, "realized_gain": 310.0, "total_result": 970.0}
    ],
}
CASE = {"input": "stmt", "expected": EXPECTED}


class TestS1014(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_total_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["positions"][0]["total_result"] = 971.0
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_position_fails(self):
        bad = {"account_id": "ACCT-4471", "positions": []}
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_quantity_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["positions"][0]["quantity"] = "120"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
