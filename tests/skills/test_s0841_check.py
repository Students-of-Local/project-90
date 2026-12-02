import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0841" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0841_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

EXPECTED = {
    "patient_name": "Harbor Supply Co",
    "record_id": "MR-20417",
    "entries": [
        {"date": "2026-01-08", "condition": "Lower back pain", "treatment": "Physical therapy, 6 sessions", "status": "improving"},
    ],
}
CASE = {"input": "", "expected": EXPECTED}


class TestS0841Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][0]["status"] = "stable"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_record_id_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["record_id"] = "MR-20418"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
