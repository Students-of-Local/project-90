import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0066" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0066_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Brochure for Harbor Growth Fund.",
    "expected": {
        "fund_name": "Harbor Growth Fund",
        "compliant": "no",
        "missing_elements": ["risk_disclosure", "performance_disclaimer"],
        "excess_return_pct": 3.5,
    },
}


class TestS0066(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, self.good()), [])

    def test_wrong_compliant_fails(self):
        bad = dict(CASE["expected"], compliant="yes")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_missing_element_dropped_fails(self):
        bad = dict(CASE["expected"], missing_elements=["risk_disclosure"])
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_excess_fails(self):
        bad = dict(CASE["expected"], excess_return_pct=2.0)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_fund_name_changed_fails(self):
        bad = dict(CASE["expected"], fund_name="harbor growth fund")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
