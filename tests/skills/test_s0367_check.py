import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0367" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0367_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

EXPECTED = {
    "title": "SQL injection in login form",
    "host": "portal.example.test",
    "severity": "high",
    "cvss_score": 8.1,
    "status": "open",
    "evidence": "Single quote in username returned database error.",
    "remediation": "Use parameterized queries.",
}
CASE = {"input": "unused", "expected": EXPECTED}


class TestS0367(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_severity_fails(self):
        bad = dict(EXPECTED, severity="low")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_score_fails(self):
        bad = dict(EXPECTED, cvss_score="8.1")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = dict(EXPECTED)
        del bad["remediation"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
