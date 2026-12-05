import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0537" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0537_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "study Harbor Valley Cohort ...",
    "expected": {
        "study": "Harbor Valley Cohort",
        "allelic_odds_ratio": 0.838,
        "ci_low": 0.671,
        "ci_high": 1.047,
        "hwe_p_value_within_limit": "yes",
    },
}


class TestS0537(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, self.good()), [])

    def test_wrong_study_fails(self):
        bad = dict(CASE["expected"], study="x")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_flag_fails(self):
        bad = dict(CASE["expected"], hwe_p_value_within_limit="no")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_number_fails(self):
        bad = dict(CASE["expected"], allelic_odds_ratio=0.9)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(mod.check_grade(CASE, "not json"))


if __name__ == "__main__":
    unittest.main()
