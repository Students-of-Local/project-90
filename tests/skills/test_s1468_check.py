import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1468" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1468_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade


EXPECTED = {
    "driver": "Alex Morrow",
    "vehicle": "TRK-220",
    "period_start": "2026-03-02",
    "period_end": "2026-03-06",
    "on_duty_hours": 39.0,
    "driving_hours": 30.33,
    "service_log": [
        {"date": "2026-03-03", "kind": "preventive_maintenance", "status": "closed"},
        {"date": "2026-03-05", "kind": "repair", "status": "open"},
    ],
}
CASE = {"input": "unused", "expected": EXPECTED}


class TestS1468Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["service_log"][1]["status"] = "closed"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_event_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["service_log"].pop()
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_hours_as_string_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["on_duty_hours"] = "39.0"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_name_case_changed_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["driver"] = "alex morrow"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"))


if __name__ == "__main__":
    unittest.main()
