import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0537" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0537_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXPECTED = {
    "variant_id": "rs4821001",
    "minor_allele_freq_cases": 0.25,
    "minor_allele_freq_controls": 0.15,
    "odds_ratio": 1.8889,
    "ci_lower": 1.2,
    "ci_upper": 2.97,
    "chi_square": 10.0,
    "significant_at_0_05": "yes",
}
CASE = {"input": "facts", "expected": EXPECTED}


class TestS0537Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_variant_fails(self):
        bad = dict(EXPECTED, variant_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_significance_fails(self):
        bad = dict(EXPECTED, significant_at_0_05="no")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, odds_ratio="1.8889")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = dict(EXPECTED)
        del bad["chi_square"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
