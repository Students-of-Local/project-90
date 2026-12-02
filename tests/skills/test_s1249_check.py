import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1249" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1249_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "applicant_name": "Dana Whitfield",
    "documents_complete": "incomplete",
    "fee_status": "paid_in_full",
    "age_requirement_met": True,
    "prior_revocation_clear": True,
    "qualified": False,
}
CASE = {"input": "application text", "expected": EXPECTED}


def _out(**overrides):
    d = dict(EXPECTED)
    d.update(overrides)
    return json.dumps(d)


class TestS1249Check(unittest.TestCase):
    def test_correct_output_passes(self):
        self.assertEqual(check_grade(CASE, _out()), [])

    def test_wrong_qualified_fails(self):
        self.assertTrue(check_grade(CASE, _out(qualified=True)))

    def test_string_boolean_fails(self):
        self.assertTrue(check_grade(CASE, _out(age_requirement_met="true")))

    def test_wrong_name_fails(self):
        self.assertTrue(check_grade(CASE, _out(applicant_name="dana whitfield")))

    def test_extra_text_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + _out() + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
