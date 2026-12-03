import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0593" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0593_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

EXPECTED = {"recommendation": "ACCEPT", "claim_id": "CLM-1204", "basis": "regulation", "reason": "meets_all_criteria"}
CASE = {"input": "claim CLM-1204", "expected": EXPECTED}


class TestS0593(unittest.TestCase):
    def test_valid_passes(self):
        out = '{"recommendation": "ACCEPT", "claim_id": "CLM-1204", "basis": "regulation", "reason": "meets_all_criteria"}'
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_wrong_recommendation_fails(self):
        bad = '{"recommendation": "REJECT", "claim_id": "CLM-1204", "basis": "regulation", "reason": "meets_all_criteria"}'
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_claim_id_fails(self):
        bad = '{"recommendation": "ACCEPT", "claim_id": "x", "basis": "regulation", "reason": "meets_all_criteria"}'
        self.assertTrue(check.check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = '{"recommendation": "ACCEPT", "claim_id": "CLM-1204", "basis": "regulation", "reason": "meets_all_criteria", "note": "x"}'
        self.assertTrue(check.check_runtime(CASE["input"], bad))

    def test_fenced_output_fails(self):
        bad = '```json\n{"recommendation": "ACCEPT"}\n```'
        self.assertTrue(check.check_runtime(CASE["input"], bad))


if __name__ == "__main__":
    unittest.main()
