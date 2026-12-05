import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0981" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0981", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "Harbor View Lot 4, parcel HV-204-55, measured 12.5 ppm against a limit of 15.0 ppm.",
    "expected": {"property_name": "Harbor View Lot 4", "parcel_id": "HV-204-55", "compliance_status": "met", "margin": 2.5},
}


class TestS0981Check(unittest.TestCase):
    def test_valid_output_passes(self):
        good = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, good), [])

    def test_wrong_status_fails(self):
        bad = json.dumps({**CASE["expected"], "compliance_status": "not_met"})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_margin_fails(self):
        bad = json.dumps({**CASE["expected"], "margin": 2.6})
        self.assertTrue(check_grade(CASE, bad))

    def test_changed_name_fails(self):
        bad = json.dumps({**CASE["expected"], "property_name": "x"})
        self.assertTrue(check_grade(CASE, bad))

    def test_fenced_output_fails(self):
        bad = "```json\n" + json.dumps(CASE["expected"]) + "\n```"
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
