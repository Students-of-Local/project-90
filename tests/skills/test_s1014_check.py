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

CASE = {
    "input": "Harbor Supply Co, bought 1,200 units, realized 500.00, unrealized -75.50.",
    "expected": {"positions": [{"instrument": "Harbor Supply Co", "side": "long", "quantity": 1200, "realized_pnl": 500.0, "unrealized_pnl": -75.5}]},
}


class TestS1014(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_quantity_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["positions"][0]["quantity"] = 1201
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_quantity_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["positions"][0]["quantity"] = "1200"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_instrument_case_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["positions"][0]["instrument"] = "harbor supply co"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n{}\n```"))


if __name__ == "__main__":
    unittest.main()
