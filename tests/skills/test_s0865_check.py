import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0865" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0865_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Monthly report for 2024-03-07: 12 rabbits. Weighed rabbits. Logged feed.",
    "expected": {
        "record_type": "report",
        "date": "2024-03-07",
        "animal_count": 12,
        "entries": ["Weighed rabbits", "Logged feed"],
    },
}
GOOD = json.dumps(CASE["expected"])


class TestS0865(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_string_count_fails(self):
        bad = dict(CASE["expected"], animal_count="12")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_entry_fails(self):
        bad = dict(CASE["expected"], entries=["x", "Logged feed"])
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
