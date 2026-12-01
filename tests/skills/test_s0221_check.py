import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0221" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0221_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "report_title": "Q3 Inventory Audit",
    "total_findings": 2,
    "total_amount": 1280.5,
    "by_severity": [
        {"severity": "high", "count": 4, "amount": 1200.5},
        {"severity": "medium", "count": 0, "amount": 0},
        {"severity": "low", "count": 2, "amount": 80},
    ],
}
CASE = {"input": "...", "expected": EXPECTED}


def _good():
    return json.dumps(EXPECTED)


class TestS0221Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _good()), [])

    def test_not_json_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + _good() + "\n```"))

    def test_missing_key_fails(self):
        bad = dict(EXPECTED)
        del bad["total_amount"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_title_fails(self):
        bad = dict(EXPECTED, report_title="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(_good())
        bad["total_findings"] = "2"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_amount_fails(self):
        bad = json.loads(_good())
        bad["by_severity"][0]["amount"] = 1200.51
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_runtime_reports_fix(self):
        self.assertTrue(check_runtime(CASE["input"], "not json"))


if __name__ == "__main__":
    unittest.main()
