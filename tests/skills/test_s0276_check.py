import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0276" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0276_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "change_id": "CR-2041",
    "tests_run": 48,
    "tests_failed": 3,
    "open_defects": 1,
    "ready_for_implementation": False,
    "test_date": "2026-02-11",
}
CASE = {"input": "x", "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS0276Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_runtime(CASE["input"], GOOD), [])
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_readiness_fails(self):
        bad = dict(EXPECTED, ready_for_implementation=True)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, tests_run="48")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_change_id_fails(self):
        bad = dict(EXPECTED, change_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_markdown_fence_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
