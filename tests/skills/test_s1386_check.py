import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1386" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1386_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

MATCH_CASE = {
    "input": "Part BRK-4410. Length 120.0 mm plus or minus 0.05. Diameter 25.0 mm. Program G21 length 120.0 diameter 25.0.",
    "expected": {"part_number": "BRK-4410", "verdict": "match", "discrepancies": []},
}
MISMATCH_CASE = {
    "input": "Part SHF-0712. Length 300.0 mm plus or minus 0.1. Diameter 40.0 mm. Program G21 length 299.4 diameter 40.0.",
    "expected": {
        "part_number": "SHF-0712",
        "verdict": "mismatch",
        "discrepancies": [{"field": "length", "specified": 300.0, "programmed": 299.4}],
    },
}


class TestS1386Check(unittest.TestCase):
    def test_valid_match_passes(self):
        out = '{"part_number": "BRK-4410", "verdict": "match", "discrepancies": []}'
        self.assertEqual(check_grade(MATCH_CASE, out), [])

    def test_valid_mismatch_passes(self):
        out = ('{"part_number": "SHF-0712", "verdict": "mismatch", "discrepancies": '
               '[{"field": "length", "specified": 300.0, "programmed": 299.4}]}')
        self.assertEqual(check_grade(MISMATCH_CASE, out), [])

    def test_wrong_verdict_fails(self):
        out = '{"part_number": "SHF-0712", "verdict": "match", "discrepancies": []}'
        self.assertTrue(check_grade(MISMATCH_CASE, out))

    def test_missing_discrepancy_fails(self):
        out = '{"part_number": "SHF-0712", "verdict": "mismatch", "discrepancies": [{"field": "length", "specified": 300.0, "programmed": 300.0}]}'
        self.assertTrue(check_grade(MISMATCH_CASE, out))

    def test_wrong_part_number_fails(self):
        out = '{"part_number": "shf-0712", "verdict": "mismatch", "discrepancies": [{"field": "length", "specified": 300.0, "programmed": 299.4}]}'
        self.assertTrue(check_grade(MISMATCH_CASE, out))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(MATCH_CASE, ""))

    def test_wrong_type_fails(self):
        out = '{"part_number": "BRK-4410", "verdict": "match", "discrepancies": "none"}'
        self.assertTrue(check_grade(MATCH_CASE, out))


if __name__ == "__main__":
    unittest.main()
