import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECK_PATH = ROOT / "skills" / "s1468" / "scripts" / "check.py"
ANSWER_PATH = ROOT / "skills" / "s1468" / "scripts" / "answer.py"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("s1468_check", CHECK_PATH)
answer_mod = _load("s1468_answer", ANSWER_PATH)

FACTS = {
    "driver_name": "Marisol Quintero",
    "log_date": "2026-03-14",
    "vehicle_unit": "Unit 214",
    "regulations": {"max_driving_hours": 11, "max_on_duty_hours": 14, "min_off_duty_hours": 10, "cycle_limit_hours": 60, "cycle_hours_used_before": 20},
    "duty_events": [
        {"start": "2026-03-14T00:00:00Z", "end": "2026-03-14T02:00:00Z", "duty_status": "off_duty"},
        {"start": "2026-03-14T02:00:00Z", "end": "2026-03-14T04:30:00Z", "duty_status": "driving"},
        {"start": "2026-03-14T04:30:00Z", "end": "2026-03-14T05:00:00Z", "duty_status": "on_duty_not_driving"},
        {"start": "2026-03-14T05:00:00Z", "end": "2026-03-14T07:00:00Z", "duty_status": "off_duty"},
        {"start": "2026-03-14T07:00:00Z", "end": "2026-03-14T09:00:00Z", "duty_status": "driving"},
        {"start": "2026-03-14T09:00:00Z", "end": "2026-03-14T10:00:00Z", "duty_status": "on_duty_not_driving"},
        {"start": "2026-03-14T10:00:00Z", "end": "2026-03-14T20:00:00Z", "duty_status": "off_duty"},
    ],
    "service_records": [
        {"service_type": "oil_change", "last_service_odometer": 100000, "interval_miles": 25000, "current_odometer": 110000, "last_service_date": "2026-01-01", "interval_days": 180, "current_date": "2026-03-14"},
        {"service_type": "tire_rotation", "last_service_odometer": 110000, "interval_miles": 10000, "current_odometer": 118000, "last_service_date": "2026-02-01", "interval_days": 90, "current_date": "2026-03-14"},
        {"service_type": "brake_inspection", "last_service_odometer": 90000, "interval_miles": 30000, "current_odometer": 121000, "last_service_date": "2025-11-01", "interval_days": 120, "current_date": "2026-03-14"},
    ],
}


class S1468CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": FACTS, "expected": self.expected}
        self.valid = json.dumps(self.expected)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.valid), [])

    def test_missing_field_fails(self):
        bad = dict(self.expected)
        bad.pop("cycle_hours_after")
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_field_x_fails(self):
        bad = dict(self.expected)
        bad["log_date"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(self.expected)
        bad["total_driving_hours"] = "4.5"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_character_change_fails(self):
        bad = dict(self.expected)
        bad["cycle_hours_after"] = self.expected["cycle_hours_after"] + 0.1
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_junk_appended_fails(self):
        bad = dict(self.expected)
        bad["junk"] = 1
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))


if __name__ == "__main__":
    unittest.main()
