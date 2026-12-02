import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0882" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0882_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

CASE = {
    "input": "Applicant Maren Ostby, fishing license, resident. Fee paid 25.0, fee required 25.0.",
    "expected": {
        "applicant_name": "Maren Ostby",
        "license_type": "fishing",
        "decision": "issue",
        "document_number": "FL-7741",
        "fee_balance_dollars": 0.0,
    },
}

GOOD = '{"applicant_name": "Maren Ostby", "license_type": "fishing", "decision": "issue", "document_number": "FL-7741", "fee_balance_dollars": 0.0}'


class TestS0882(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_decision_fails(self):
        bad = GOOD.replace('"issue"', '"deny"')
        self.assertTrue(check_grade(CASE, bad))

    def test_name_case_changed_fails(self):
        bad = GOOD.replace("Maren Ostby", "MAREN OSTBY")
        self.assertTrue(check_grade(CASE, bad))

    def test_fee_wrong_fails(self):
        bad = GOOD.replace("0.0", "5.0")
        self.assertTrue(check_grade(CASE, bad))

    def test_fenced_output_fails_runtime(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
