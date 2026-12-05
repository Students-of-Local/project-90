import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0699" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0699_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "student_id": "PS-4471",
    "record_status": "incomplete",
    "element_checks": [
        {"element": "enrollment_date", "status": "present"},
        {"element": "consent_date", "status": "missing"},
        {"element": "iep_date", "status": "present"},
        {"element": "service_minutes", "status": "inconsistent"},
        {"element": "attendance_days", "status": "present"},
        {"element": "guardian_notice_date", "status": "missing"},
    ],
    "entry_corrections": [{"entry": "Attendance days", "correct_value": "38"}],
    "follow_up_actions": [
        {"action": "obtain_consent"},
        {"action": "record_service_minutes"},
        {"action": "send_guardian_notice"},
        {"action": "correct_entry"},
    ],
}
CASE = {"input": "packet", "expected": EXPECTED}


class S0699CheckTest(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_dropped_correction_fails(self):
        bad = dict(EXPECTED, entry_corrections=[])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["element_checks"][1]["status"] = "present"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_for_id_type_fails(self):
        bad = dict(EXPECTED, student_id=123)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime("packet", ""))

    def test_extra_key_fails(self):
        bad = dict(EXPECTED, note="x")
        self.assertTrue(check_runtime("packet", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
