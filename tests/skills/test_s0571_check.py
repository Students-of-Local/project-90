import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0571" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0571_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "client_id": "CL-40721",
    "report_period_start": "2026-01-05",
    "report_period_end": "2026-02-06",
    "sessions_attended": 5,
    "sessions_missed": 1,
    "diagnosis_status": "active",
    "treatment_status": "on_track",
    "paperwork_entries": [
        {"form_type": "progress_note", "status": "complete", "due_date": "2026-02-06"},
        {"form_type": "billing_record", "status": "overdue", "due_date": "2026-01-31"},
    ],
}
CASE = {"input": "record text", "expected": EXPECTED}


class TestS0571(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_attended_fails(self):
        bad = dict(EXPECTED, sessions_attended=6)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_client_id_fails(self):
        bad = dict(EXPECTED, client_id="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_enum_fails(self):
        bad = dict(EXPECTED, diagnosis_status="maybe")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))

    def test_dropped_form_fails(self):
        bad = dict(EXPECTED, paperwork_entries=EXPECTED["paperwork_entries"][:1])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
