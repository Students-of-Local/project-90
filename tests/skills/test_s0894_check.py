import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0894" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0894_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Report RPT-1032 has 5 claims.",
    "expected": {
        "report_id": "RPT-1032",
        "overall_status": "partially_validated",
        "validated_claims": 3,
        "contradicted_claims": 1,
        "unverified_claims": 1,
    },
}


class TestS0894Check(unittest.TestCase):
    def test_valid_output_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, good), [])

    def test_wrong_status_fails(self):
        bad = json.dumps({**CASE["expected"], "overall_status": "validated"})
        self.assertTrue(check_grade(CASE, bad))

    def test_string_count_fails(self):
        bad = json.dumps({**CASE["expected"], "validated_claims": "3"})
        self.assertTrue(check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = json.dumps({**CASE["expected"], "notes": "x"})
        self.assertTrue(check_runtime(CASE["input"], bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
