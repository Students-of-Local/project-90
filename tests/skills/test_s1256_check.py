import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1256" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1256_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

CASE = {
    "input": "...",
    "expected": {
        "office": "Brindle County Clerk Office",
        "review_date": "2026-03-10",
        "items": [
            {"reference": "CR-4410", "follow_up_state": "overdue"},
            {"reference": "CR-4411", "follow_up_state": "closed"},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1256(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_state_fails(self):
        bad = json.loads(GOOD)
        bad["items"][0]["follow_up_state"] = "on_track"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_item_fails(self):
        bad = json.loads(GOOD)
        bad["items"].pop()
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "not json"))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
