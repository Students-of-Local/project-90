import importlib.util
import unittest
from pathlib import Path

_path = Path(__file__).resolve().parents[2] / "skills" / "s0571" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0571_check", _path)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Client C-0412. Attended 9 of 12 scheduled sessions. Consent signed. Intake complete.",
    "expected": {
        "client_id": "C-0412",
        "attendance_rate": 75.0,
        "consent_form": "signed",
        "intake_status": "complete",
        "paperwork_complete": True,
    },
}

GOOD = '{"client_id": "C-0412", "attendance_rate": 75.0, "consent_form": "signed", "intake_status": "complete", "paperwork_complete": true}'


class TestS0571Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_string_rate_fails(self):
        bad = GOOD.replace("75.0", "\"75.0\"")
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_consent_fails(self):
        bad = GOOD.replace("signed", "missing")
        self.assertTrue(check.check_grade(CASE, bad))

    def test_string_bool_fails(self):
        bad = GOOD.replace("true", "\"true\"")
        self.assertTrue(check.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
