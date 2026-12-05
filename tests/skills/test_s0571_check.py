import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0571" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0571_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

EXPECTED = {
    "client_name": "Doran Quist",
    "report_date": "2026-02-11",
    "presenting_concern": "persistent low mood",
    "assessment_score": 1018,
    "risk_level": "moderate",
    "session_count": 6,
    "paperwork": [
        {"form_name": "Informed Consent", "status": "complete"},
        {"form_name": "Release of Information", "status": "pending"},
        {"form_name": "Treatment Plan", "status": "missing"},
    ],
}
CASE = {"input": "packet", "expected": EXPECTED}


class TestS0571(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_score_fails(self):
        bad = dict(EXPECTED, assessment_score="1018")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = dict(EXPECTED, paperwork=[{"form_name": "Informed Consent", "status": "signed"}])
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
