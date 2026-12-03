import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0936" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0936", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "facts",
    "expected": {
        "worker": "Dana Pellerin",
        "total_hours": 24.5,
        "overtime_hours": 4.5,
        "items": [{"item": "Volleyballs", "on_hand": 4, "status": "low"}],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0936(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_wrong_hours_fails(self):
        bad = dict(CASE["expected"], total_hours=25.5)
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"])
        bad["items"] = [{"item": "Volleyballs", "on_hand": 4, "status": "ok"}]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
