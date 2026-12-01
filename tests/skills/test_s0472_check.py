import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0472" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0472_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Report Relay Bench: 4 passed, 1 failed, 1 awaiting.",
    "expected": {
        "report_title": "Relay Bench",
        "total": 6,
        "chart": [
            {"category": "ok", "count": 4, "percent": 66.67},
            {"category": "fault", "count": 1, "percent": 16.67},
            {"category": "pending", "count": 1, "percent": 16.67},
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0472(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_fenced_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total=7)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_title_changed_fails(self):
        bad = dict(CASE["expected"], report_title="x")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = json.loads(GOOD)
        bad["chart"][0]["count"] = "4"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
