import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0158" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0158_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

EXPECTED = {"record_id": "REC-0412", "shipment_ref": "SHP-77310", "event_date": "2026-03-04",
            "status": "stored", "quantity": 36, "notes": "Pallets placed in bay C2"}
CASE = {"input": "stub", "expected": EXPECTED}


def _good():
    return json.dumps(EXPECTED)


class TestS0158(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, _good()), [])

    def test_fenced_fails(self):
        self.assertTrue(chk.check_grade(CASE, "```json\n" + _good() + "\n```"))

    def test_quantity_string_fails(self):
        bad = dict(EXPECTED, quantity="36")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_bad_status_fails(self):
        bad = dict(EXPECTED, status="shipped")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = dict(EXPECTED, event_date="2026-02-30")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_notes_changed_fails(self):
        bad = dict(EXPECTED, notes="x")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
