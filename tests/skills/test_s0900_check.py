import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0900" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0900_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Log: Floor Watch\n- 20:15 | Blackjack Table 4 | Seat 2 patron | Requested a second drink",
    "expected": {
        "log_title": "Floor Watch",
        "entries": [
            {"time": "20:15", "location": "Blackjack Table 4", "subject": "Seat 2 patron", "activity": "Requested a second drink"}
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0900Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_runtime(CASE["input"], GOOD), [])
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))
        self.assertTrue(check_grade(CASE, ""))

    def test_missing_field_fails(self):
        bad = json.dumps({"log_title": "Floor Watch", "entries": [{"time": "20:15", "location": "Blackjack Table 4", "subject": "Seat 2 patron"}]})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_value_fails(self):
        bad = json.dumps({"log_title": "Floor Watch", "entries": [{"time": "20:15", "location": "blackjack table 4", "subject": "Seat 2 patron", "activity": "Requested a second drink"}]})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_type_fails(self):
        bad = json.dumps({"log_title": "Floor Watch", "entries": [{"time": 2015, "location": "Blackjack Table 4", "subject": "Seat 2 patron", "activity": "Requested a second drink"}]})
        self.assertTrue(check_grade(CASE, bad))

    def test_extra_junk_fails(self):
        self.assertTrue(check_grade(CASE, GOOD + "x"))


if __name__ == "__main__":
    unittest.main()
