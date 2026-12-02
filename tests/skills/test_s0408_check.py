import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0408" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0408_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE_EXPECTED = {"assignments": [{"job": "Job-A", "worker": "Lena", "machine": "M1", "hours": 12, "start_week": 2}]}
CASE = {"input": "Jobs: Job-A needs 12 hours.", "expected": CASE_EXPECTED}


class TestS0408(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(CASE_EXPECTED)), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_wrong_start_week_fails(self):
        bad = json.loads(json.dumps(CASE_EXPECTED))
        bad["assignments"][0]["start_week"] = 3
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_hours_fails(self):
        bad = json.loads(json.dumps(CASE_EXPECTED))
        bad["assignments"][0]["hours"] = "12"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = json.loads(json.dumps(CASE_EXPECTED))
        bad["note"] = "x"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
