import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0052" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0052_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "Study PRT-0412 (USD). Site Payments budgeted 45,000, disbursed 43,000. Lab Services budgeted 12,000, disbursed 12,000.",
    "expected": {
        "study_id": "PRT-0412",
        "currency": "USD",
        "categories": [
            {"name": "Site Payments", "budgeted": 45000, "disbursed": 43000, "variance": -2000, "status": "under"},
            {"name": "Lab Services", "budgeted": 12000, "disbursed": 12000, "variance": 0, "status": "within"},
        ],
        "total_budgeted": 57000,
        "total_disbursed": 55000,
        "total_variance": -2000,
    },
}


class TestS0052Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(CASE["expected"])), [])

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["categories"][1]["status"] = "over"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(json.dumps(CASE["expected"]))
        bad["total_variance"] = "-2000"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
