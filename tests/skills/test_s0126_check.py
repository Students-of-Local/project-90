import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0126" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0126_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Harbor Supply Co balance sheet ...",
    "expected": {
        "institution": "Harbor Supply Co",
        "assets_equal_liabilities_plus_equity": True,
        "net_operating_income": 40000,
        "loans_documented": 12,
        "loans_missing_documentation": 0,
        "documentation_status": "complete",
    },
}

GOOD = json.dumps({
    "institution": "Harbor Supply Co",
    "assets_equal_liabilities_plus_equity": True,
    "net_operating_income": 40000,
    "loans_documented": 12,
    "loans_missing_documentation": 0,
    "documentation_status": "complete",
})


class TestS0126Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_institution_fails(self):
        bad = json.loads(GOOD)
        bad["institution"] = "harbor supply co"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_boolean_as_string_fails(self):
        bad = json.loads(GOOD)
        bad["assets_equal_liabilities_plus_equity"] = "true"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_net_income_fails(self):
        bad = json.loads(GOOD)
        bad["net_operating_income"] = 40001
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_float_count_fails(self):
        bad = json.loads(GOOD)
        bad["loans_documented"] = 12.5
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_status_enum_fails(self):
        bad = json.loads(GOOD)
        bad["documentation_status"] = "partial"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
