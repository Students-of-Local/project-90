import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0617" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0617_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Branch: Harbor Branch",
    "expected": {
        "branch": "Harbor Branch",
        "checkouts": 42,
        "returns": 39,
        "overdue_items": 3,
        "items_in_repair": 2,
        "equipment_loans": 5,
        "status": "open",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0617(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_string_count_fails(self):
        bad = json.loads(GOOD)
        bad["checkouts"] = "42"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(GOOD)
        bad["status"] = "closed"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_fenced_fails_runtime(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))


if __name__ == "__main__":
    unittest.main()
