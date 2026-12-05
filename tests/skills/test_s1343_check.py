import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1343" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1343_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "batch",
    "expected": {
        "shop": "Harrowgate Clockworks",
        "counts_by_type": {"wristwatch": 1, "pocket watch": 0, "mantel clock": 0, "wall clock": 1, "grandfather clock": 0},
        "repairs": [
            {"ticket_no": "WR-81003", "timepiece_type": "wristwatch", "model_no": "TQ-7", "serial_no": "0045210", "work_performed": "battery replacement", "charge_dollars": 24.5},
            {"ticket_no": "WR-81004", "timepiece_type": "wall clock", "model_no": "HR-12", "serial_no": "W9913", "work_performed": "cleaning and oiling", "charge_dollars": 1250.0},
        ],
    },
}

GOOD = {
    "shop": "Harrowgate Clockworks",
    "counts_by_type": {"wristwatch": 1, "pocket watch": 0, "mantel clock": 0, "wall clock": 1, "grandfather clock": 0},
    "repairs": CASE["expected"]["repairs"],
}


def _dump(obj):
    return json.dumps(obj)


class S1343CheckTests(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _dump(GOOD)), [])

    def test_wrong_charge_fails(self):
        bad = json.loads(_dump(GOOD))
        bad["repairs"][1]["charge_dollars"] = 1250.1
        self.assertTrue(check_grade(CASE, _dump(bad)))

    def test_string_charge_fails(self):
        bad = json.loads(_dump(GOOD))
        bad["repairs"][0]["charge_dollars"] = "24.5"
        self.assertTrue(check_grade(CASE, _dump(bad)))

    def test_wrong_serial_fails(self):
        bad = json.loads(_dump(GOOD))
        bad["repairs"][0]["serial_no"] = "45210"
        self.assertTrue(check_grade(CASE, _dump(bad)))

    def test_wrong_type_enum_fails(self):
        bad = json.loads(_dump(GOOD))
        bad["repairs"][0]["timepiece_type"] = "pocket watch"
        self.assertTrue(check_grade(CASE, _dump(bad)))

    def test_miscounted_fails(self):
        bad = json.loads(_dump(GOOD))
        bad["counts_by_type"]["wall clock"] = 2
        self.assertTrue(check_grade(CASE, _dump(bad)))

    def test_dropped_item_fails(self):
        bad = json.loads(_dump(GOOD))
        bad["repairs"] = bad["repairs"][:1]
        self.assertTrue(check_grade(CASE, _dump(bad)))

    def test_extra_prose_fails(self):
        self.assertTrue(check_grade(CASE, "Here is the record:\n" + _dump(GOOD)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
