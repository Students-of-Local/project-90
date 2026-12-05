import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1261" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1261_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "Customer Harbor Supply Co. Standard criteria. Late 90+ days: 0. Missed: 1. Utilization 42%. History 60 months. Derogatory marks: 0.",
    "expected": {"customer_name": "Harbor Supply Co.", "decision": "approve", "reason": "meets_standard"},
}


class TestS1261Check(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_decision_fails(self):
        bad = json.dumps({"customer_name": "Harbor Supply Co.", "decision": "deny", "reason": "meets_standard"})
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_reason_fails(self):
        bad = json.dumps({"customer_name": "Harbor Supply Co.", "decision": "deny", "reason": "utilization_too_high"})
        self.assertTrue(check_grade(CASE, bad))

    def test_name_case_changed_fails(self):
        bad = json.dumps({"customer_name": "harbor supply co.", "decision": "approve", "reason": "meets_standard"})
        self.assertTrue(check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = json.dumps({"customer_name": "Harbor Supply Co.", "decision": "approve", "reason": "meets_standard", "note": "x"})
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
