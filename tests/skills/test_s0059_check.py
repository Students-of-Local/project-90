import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0059" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0059_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Riverbend District water use reading is 4.2 mgd. The limit is 5.0 mgd.",
    "expected": {
        "area": "Riverbend District",
        "metric": "use",
        "reading": 4.2,
        "unit": "mgd",
        "status": "within_limit",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0059Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fence_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_string_reading_fails(self):
        bad = dict(CASE["expected"], reading="4.2")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], status="exceeds_limit")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_area_fails(self):
        bad = dict(CASE["expected"], area="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="junk")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
