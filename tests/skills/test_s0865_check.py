import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0865" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0865_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

CASE = {
    "input": "Register for Animal Care Unit A lists 14 animals. 12 records are marked filed. 2 records are marked unsigned.",
    "expected": {
        "unit": "Animal Care Unit A",
        "total_animals": 14,
        "records_filed": 12,
        "records_missing_signature": 2,
        "report_status": "incomplete",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0865Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], report_status="complete")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = dict(CASE["expected"], total_animals="14")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_unit_fails(self):
        bad = dict(CASE["expected"], unit="animal care unit a")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], note="x")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
