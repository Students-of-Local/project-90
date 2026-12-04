import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0076" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0076_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

GOOD = {
    "site_name": "Quillon Yard",
    "applicant": "Harbor Supply Co",
    "permit_type": "demolition",
    "total_fee_usd": 570.0,
    "area_sqft": 8200,
    "submission_status": "ready_to_submit",
}
CASE = {"input": "x", "expected": GOOD}


class T(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_wrong_fee_fails(self):
        bad = dict(GOOD, total_fee_usd=571.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_name_case_fails(self):
        bad = dict(GOOD, applicant="harbor supply co")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_permit_type_fails(self):
        bad = dict(GOOD, permit_type="tear down")
        self.assertTrue(check_runtime(None, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(GOOD, notes="x")
        self.assertTrue(check_runtime(None, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check_runtime(None, "not json"))


if __name__ == "__main__":
    unittest.main()
