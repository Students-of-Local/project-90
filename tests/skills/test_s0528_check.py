import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0528" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0528_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": {},
    "expected": {
        "title": "Pilot Housing Panel",
        "table": [
            {"category": "responded", "count": 40, "percent": 80.0},
            {"category": "declined", "count": 10, "percent": 20.0},
            {"category": "unreachable", "count": 0, "percent": 0.0},
        ],
    },
}

GOOD = {
    "title": "Pilot Housing Panel",
    "table": [
        {"category": "responded", "count": 40, "percent": 80.0},
        {"category": "declined", "count": 10, "percent": 20.0},
        {"category": "unreachable", "count": 0, "percent": 0.0},
    ],
    "summary": "Response rate was computed from the packet counts.",
}


class TestS0528Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_wrong_count_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["table"][0]["count"] = 41
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["table"][0]["count"] = "40"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_title_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["title"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps(GOOD) + " extra"))

    def test_runtime_flags_bad_order(self):
        bad = json.loads(json.dumps(GOOD))
        bad["table"].reverse()
        self.assertTrue(check_runtime({}, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
