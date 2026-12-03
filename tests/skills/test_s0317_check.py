import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0317" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0317_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Feature Harbor Trade Route is high priority.",
    "expected": {
        "feature_name": "Harbor Trade Route",
        "priority": "high",
        "test_specifications": [
            {
                "test_id": "TC-01",
                "name": "Route creates on valid ports",
                "precondition": "Two owned ports within 5 tiles",
                "action": "Select port A then port B",
                "expected_result": "Trade route appears in route list",
            }
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0317Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_priority_fails(self):
        bad = json.dumps({**CASE["expected"], "priority": "low"})
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_changed_name_fails(self):
        exp = json.loads(GOOD)
        exp["test_specifications"][0]["name"] = "x"
        self.assertTrue(mod.check_grade(CASE, json.dumps(exp)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_not_json_fails(self):
        self.assertTrue(mod.check_grade(CASE, "not json"))


if __name__ == "__main__":
    unittest.main()
