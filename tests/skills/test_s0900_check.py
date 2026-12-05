import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0900" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0900_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "notes",
    "expected": {
        "subject": "Table 7 seat 3",
        "area": "High Limit Room",
        "observer": "Dana Whitcomb",
        "log": [
            {"time": "14:05", "location": "Table 7", "activity": "Subject placed chips on the pass line"},
            {"time": "14:12", "location": "Cashier cage", "activity": "Subject exchanged chips for cash"},
        ],
    },
}


class TestS0900Check(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_dropped_entry_fails(self):
        obj = json.loads(self.good())
        obj["log"] = obj["log"][:1]
        self.assertTrue(check_grade(CASE, json.dumps(obj)))

    def test_changed_activity_fails(self):
        obj = json.loads(self.good())
        obj["log"][0]["activity"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(obj)))

    def test_invalid_json_fails(self):
        self.assertTrue(check_grade(CASE, "not json"))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
