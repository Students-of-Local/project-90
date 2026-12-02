import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0170" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0170_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Period: Q1 2026\nHarbor Supply Co cost reduction: target 50000, actual 47000",
    "expected": {
        "period": "Q1 2026",
        "items": [
            {"name": "Harbor Supply Co cost reduction", "category": "financial",
             "target": 50000, "actual": 47000, "status": "missed"}
        ],
        "overall": "missed",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0170Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["items"][0]["status"] = "met"
        bad["overall"] = "met"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_changed_name_fails(self):
        bad = json.loads(GOOD)
        bad["items"][0]["name"] = "x"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["items"][0]["target"] = "50000"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(mod.check_grade(CASE, GOOD + " extra"))


if __name__ == "__main__":
    unittest.main()
