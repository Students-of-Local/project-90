import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0851" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0851", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Facility: Harbor View Clinic. 14 access records, 0 UNAUTHORIZED. Encryption: full.",
    "expected": {
        "facility": "Harbor View Clinic",
        "records_reviewed": 14,
        "unauthorized_access_events": 0,
        "encryption_status": "encrypted",
        "confidentiality_maintained": "yes",
        "remediation_required": "none",
    },
}


class TestS0851(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(CASE["expected"])), [])

    def test_wrong_yes_fails(self):
        bad = dict(CASE["expected"], confidentiality_maintained="no")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = dict(CASE["expected"], records_reviewed="14")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_or_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
