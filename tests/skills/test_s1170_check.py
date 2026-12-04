import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1170" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1170_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

GOOD = {"assignments": [{"staff_member": "Ilse Varga", "duty": "Quarterly invoice filing", "shift": "morning", "deadline": "2026-04-10", "priority": "high"}], "schedule_hours_total": 6}


class TestS1170Check(unittest.TestCase):
    def setUp(self):
        self.case = {"input": "brief", "expected": GOOD}

    def test_valid_output_passes(self):
        self.assertEqual(check_grade(self.case, json.dumps(GOOD)), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(self.case, "```json\n" + json.dumps(GOOD) + "\n```"))

    def test_wrong_shift_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["assignments"][0]["shift"] = "AM"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_hours_total_fails(self):
        bad = dict(GOOD, schedule_hours_total="6")
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_changed_name_fails(self):
        bad = json.loads(json.dumps(GOOD))
        bad["assignments"][0]["staff_member"] = "ilse varga"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_runtime_flags_bad_deadline(self):
        bad = json.loads(json.dumps(GOOD))
        bad["assignments"][0]["deadline"] = "April 10"
        self.assertTrue(check_runtime("brief", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
