import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0315" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0315_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

GOOD = {"deliverable": "Sprint 4 Test Report", "submitted": True, "on_time": True,
        "quality_criteria_passed": 4, "quality_criteria_total": 4, "meets_quality_standards": True}
CASE = {"input": "x", "expected": dict(GOOD)}


class TestS0315Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_missing_key_fails(self):
        bad = dict(GOOD)
        del bad["on_time"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_boolean_fails(self):
        bad = dict(GOOD, submitted="true")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_value_fails(self):
        bad = dict(GOOD, meets_quality_standards=False)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_extra_key_fails(self):
        bad = dict(GOOD, notes="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
