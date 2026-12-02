import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0617" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0617", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

EXPECTED = {
    "library": "Northside Branch",
    "period": "2026-02",
    "categories": [
        {"category": "book", "checkouts": 14, "overdue": 3},
        {"category": "equipment", "checkouts": 5, "overdue": 0},
    ],
    "total_checkouts": 19,
    "total_overdue": 3,
    "overdue_rate_percent": 15.8,
}
CASE = {"input": "log", "expected": EXPECTED}


class TestS0617(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_total_fails(self):
        bad = dict(EXPECTED, total_checkouts=20)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, total_overdue="3")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
