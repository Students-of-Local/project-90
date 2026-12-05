import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1483" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1483_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "irrelevant",
    "expected": {
        "aircraft": "Harbor Freighter 300",
        "compartments": [
            {"name": "Compartment A1", "total_kg": 2650.5, "status": "within_limit"},
            {"name": "Compartment B2", "total_kg": 3001.0, "status": "over_limit"},
        ],
    },
}


def good():
    return json.dumps(CASE["expected"])


class S1483CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, good()), [])

    def test_wrong_total_fails(self):
        bad = json.loads(good())
        bad["compartments"][0]["total_kg"] = 2650.6
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(good())
        bad["compartments"][1]["status"] = "within_limit"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(good())
        bad["compartments"][0]["total_kg"] = "2650.5"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_name_changed_fails(self):
        bad = json.loads(good())
        bad["compartments"][0]["name"] = "compartment A1"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
