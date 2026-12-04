import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0367" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0367_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "client_name": "Harbor Supply Co",
    "target_name": "Quillon Portal",
    "tester_name": "Dara Okonkwo",
    "test_end_date": "2026-02-20",
    "severity_counts": {"critical": 1, "high": 0, "medium": 0, "low": 0, "informational": 1},
    "findings": [
        {"title": "SQL injection in login form", "severity": "critical", "cvss_score": 9.8, "status": "open", "remediation_due_date": "2026-03-07"},
        {"title": "Verbose stack traces on 500 errors", "severity": "informational", "cvss_score": 3.1, "status": "remediated", "remediation_due_date": "2026-08-19"},
    ],
}
CASE = {"input": "x", "expected": EXPECTED}
GOOD = json.dumps(EXPECTED)


class TestS0367Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_runtime("x", GOOD), [])
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_due_date_fails(self):
        bad = json.loads(GOOD)
        bad["findings"][0]["remediation_due_date"] = "2026-03-06"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_severity_count_fails(self):
        bad = json.loads(GOOD)
        bad["severity_counts"]["critical"] = 2
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_client_fails(self):
        bad = json.loads(GOOD)
        bad["client_name"] = "harbor supply co"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime("x", "```json\n" + GOOD + "\n```"))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime("x", ""))


if __name__ == "__main__":
    unittest.main()
