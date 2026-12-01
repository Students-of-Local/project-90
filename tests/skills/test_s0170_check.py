import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0170" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0170_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

CASE_INPUT = "Report 'Ops Review' 2025-Q1. Drills target 4 actual 4. Budget 100 spend 90. Accomplishment: Trained staff."
EXPECTED = {
    "report_title": "Ops Review",
    "period": "2025-Q1",
    "objectives": [{"name": "Drills", "target": 4, "actual": 4, "status": "met"}],
    "financial_summary": {"budget": 100, "spend": 90, "variance": 10},
    "accomplishments": ["Trained staff"],
    "overall_status": "on_track",
}
CASE = {"input": CASE_INPUT, "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class S0170CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_runtime(CASE_INPUT, GOOD), [])
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE_INPUT, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(CASE_INPUT, "```json\n" + GOOD + "\n```"))

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED)
        bad["objectives"] = [dict(EXPECTED["objectives"][0], status="not_met")]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_number_as_string_fails(self):
        bad = json.loads(GOOD)
        bad["financial_summary"]["budget"] = "100"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_variance_fails(self):
        bad = json.loads(GOOD)
        bad["financial_summary"]["variance"] = 11
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = json.loads(GOOD)
        bad["notes"] = "x"
        self.assertTrue(check_runtime(CASE_INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
