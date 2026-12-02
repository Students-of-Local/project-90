import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0076" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0076_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE = {
    "input": "Site: Harbor Supply Co. Project: demolition. Permits: demolition 1,200; air quality 450. Due 2026-03-14.",
    "expected": {
        "site_name": "Harbor Supply Co",
        "project_type": "demolition",
        "permits": [
            {"permit_type": "demolition", "fee_dollars": 1200},
            {"permit_type": "air_quality", "fee_dollars": 450},
        ],
        "total_fee_dollars": 1650,
        "submission_deadline": "2026-03-14",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0076Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_fence_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_fee_dollars=1600)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_site_name_case_fails(self):
        bad = dict(CASE["expected"], site_name="harbor supply co")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = dict(CASE["expected"], submission_deadline="03/14/2026")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
