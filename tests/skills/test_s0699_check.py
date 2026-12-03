import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0699" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0699_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

GOOD = {
    "student_id": "PS-40217",
    "iep_status": "current",
    "consent_status": "on_file",
    "service_log_status": "complete",
    "record_complete": False,
}
CASE = {"input": "x", "expected": dict(GOOD)}


class TestS0699Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_wrong_id_fails(self):
        bad = dict(GOOD, student_id="ps-40217")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_boolean_fails(self):
        bad = dict(GOOD, record_complete="false")
        self.assertTrue(check_runtime("x", json.dumps(bad)))

    def test_wrong_iep_status_fails(self):
        bad = dict(GOOD, iep_status="overdue")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check_runtime("x", "not json"))

    def test_extra_key_fails(self):
        bad = dict(GOOD, note="x")
        self.assertTrue(check_runtime("x", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
