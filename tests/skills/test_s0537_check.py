import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0537" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0537_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "locus Quillon Locus L7, AA 120, AB 60, BB 20",
    "expected": {
        "locus": "Quillon Locus L7",
        "allele_a_frequency": 0.6,
        "allele_b_frequency": 0.4,
        "chi_square": 0.0,
        "degrees_of_freedom": 1,
        "equilibrium_rejected": "no",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0537Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_allele_frequency_fails(self):
        bad = dict(CASE["expected"], allele_a_frequency=0.5)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_degrees_of_freedom_fails(self):
        bad = dict(CASE["expected"], degrees_of_freedom="1")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_equilibrium_fails(self):
        bad = dict(CASE["expected"], equilibrium_rejected="yes")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails_runtime(self):
        bad = {k: v for k, v in CASE["expected"].items() if k != "chi_square"}
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
