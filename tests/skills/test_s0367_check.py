import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0367" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0367_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

EXPECTED = {
    "client": "Harbor Supply Co",
    "test_window_end": "2026-02-11",
    "tester_count": 3,
    "findings": [
        {"finding_id": "PT-0412", "title": "Default credentials on admin console", "severity": "critical", "asset": "ledger-api.internal", "status": "open", "cvss_score": 9.8, "repro_steps_count": 4, "retested": "no"},
        {"finding_id": "PT-0415", "title": "Verbose stack traces in error responses", "severity": "low", "asset": "portal.harborsupply.example", "status": "remediated", "cvss_score": 3.1, "repro_steps_count": 2, "retested": "yes"},
    ],
    "open_count": 1,
    "critical_or_high_count": 1,
}
CASE = {"input": "engagement log", "expected": EXPECTED}


class TestS0367(unittest.TestCase):
    def good(self):
        return json.dumps(EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, self.good()), [])

    def test_fenced_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + self.good() + "\n```"))

    def test_wrong_client_fails(self):
        bad = dict(EXPECTED, client="Harbor Supply")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = dict(EXPECTED, open_count="1")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_wrong_severity_fails(self):
        bad = json.loads(self.good())
        bad["findings"][1]["severity"] = "medium"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_dropped_finding_fails(self):
        bad = json.loads(self.good())
        bad["findings"] = bad["findings"][:1]
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
