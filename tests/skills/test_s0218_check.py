import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0218" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0218_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Project Harbor Upgrade status record.",
    "expected": {
        "project": "Harbor Upgrade",
        "milestones": [
            {"name": "Design sign-off", "status": "on_time", "delivered_count": 3},
            {"name": "Integration test", "status": "late", "delivered_count": 1},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0218Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_status_fails(self):
        bad = json.dumps({
            "project": "Harbor Upgrade",
            "milestones": [
                {"name": "Design sign-off", "status": "late", "delivered_count": 3},
                {"name": "Integration test", "status": "late", "delivered_count": 1},
            ],
        })
        self.assertTrue(check_grade(CASE, bad))

    def test_string_count_fails(self):
        bad = json.dumps({
            "project": "Harbor Upgrade",
            "milestones": [
                {"name": "Design sign-off", "status": "on_time", "delivered_count": "3"},
                {"name": "Integration test", "status": "late", "delivered_count": 1},
            ],
        })
        self.assertTrue(check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = json.dumps({**CASE["expected"], "note": "x"})
        self.assertTrue(check_runtime(CASE["input"], bad))

    def test_dropped_milestone_fails(self):
        bad = json.dumps({"project": "Harbor Upgrade", "milestones": CASE["expected"]["milestones"][:1]})
        self.assertTrue(check_grade(CASE, bad))


if __name__ == "__main__":
    unittest.main()
