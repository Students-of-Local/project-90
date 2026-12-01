import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0124" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0124_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "A retailer with inventory above $10 million uses the cash method.",
    "expected": {
        "appropriate": False,
        "compliant": False,
        "methods_reviewed": ["cash method"],
        "provisions_cited": [],
        "rationale": "A retailer above the threshold may not use the cash method for purchases and sales.",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0124Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_string_boolean_fails(self):
        bad = dict(CASE["expected"], appropriate="false")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_flipped_boolean_fails(self):
        bad = dict(CASE["expected"], compliant=True)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_method_fails(self):
        bad = dict(CASE["expected"], methods_reviewed=["accrual method"])
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(CASE["expected"], extra="x")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = {k: v for k, v in CASE["expected"].items() if k != "rationale"}
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_junk_appended_fails(self):
        self.assertTrue(chk.check_grade(CASE, GOOD + " extra"))

    def test_altered_rationale_fails(self):
        bad = dict(CASE["expected"], rationale="x")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
