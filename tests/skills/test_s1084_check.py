import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1084" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1084_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CASE = {
    "input": "Customer Harbor Supply Co ...",
    "expected": {
        "addressee": "Harbor Supply Co",
        "account_number": "AC-5521",
        "statement_date": "2026-01-15",
        "discrepancy_kind": "overcharge",
        "discrepancy_amount": 88.4,
        "outstanding_total": 405.1,
        "outstanding_items": [
            {"reference": "INV-40", "amount": 310.0},
            {"reference": "INV-41", "amount": 95.1},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class S1084CheckTests(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_kind_fails(self):
        bad = json.loads(GOOD)
        bad["discrepancy_kind"] = "undercharge"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_total_fails(self):
        bad = json.loads(GOOD)
        bad["outstanding_total"] = 405.0
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = json.loads(GOOD)
        bad["statement_date"] = "01/15/2026"
        self.assertTrue(mod.check_runtime(CASE["input"], json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(mod.check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
