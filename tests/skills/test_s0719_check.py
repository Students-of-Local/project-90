import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0719" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = (
    "Harbor Point Broadcast Center - Equipment Fault Log, 14 May\n"
    "Policy: a repair is MAJOR if it is sent to a vendor, needs a replacement unit, or is estimated at $1,500 or more.\n"
    "Row 1 | Studio B Vision Mixer (AT-2231) | Supervisor: Marisol Vance | out of service | send to vendor | est $4,200 | next booked in 2 days\n"
    "Row 2 | Edit Suite 3 Monitor | Supervisor: Ken Oduya | in service | clean and adjust | est $90 | next booked in 6 days\n"
    "Row 3 | Camera 4 Tripod Head | Supervisor: Dana Whitlock | intermittent | swap part in house | est $1,800 | next booked in 9 days\n"
    "Row 4 | Truck Rack Fan | Supervisor: Dana Whitlock | in service | no repair needed | est $0 | next booked in 12 days\n"
)

FACTS = {
    "facility": "Harbor Point Broadcast Center",
    "major_threshold": 1500,
    "items": [
        {"equipment": "Studio B Vision Mixer", "supervisor": "Marisol Vance", "condition": "failed", "repair_type": "vendor_service", "estimated_cost": 4200, "days_until_needed": 2},
        {"equipment": "Edit Suite 3 Monitor", "supervisor": "Ken Oduya", "condition": "working", "repair_type": "cleaning_adjustment", "estimated_cost": 90, "days_until_needed": 6},
        {"equipment": "Camera 4 Tripod Head", "supervisor": "Dana Whitlock", "condition": "degraded", "repair_type": "part_swap", "estimated_cost": 1800, "days_until_needed": 9},
        {"equipment": "Truck Rack Fan", "supervisor": "Dana Whitlock", "condition": "working", "repair_type": "none", "estimated_cost": 0, "days_until_needed": 12},
    ],
}

EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0719(unittest.TestCase):
    def test_expected_values(self):
        self.assertEqual(EXPECTED["major_count"], 2)
        self.assertEqual([n["notice"] for n in EXPECTED["notices"]],
                         ["call_now", "log_only", "email_today", "log_only"])
        self.assertEqual(EXPECTED["notices"][2]["reason"], "over_threshold")

    def test_valid_passes(self):
        out = json.dumps(EXPECTED)
        self.assertEqual(check.check_runtime(INPUT, out), [])
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_threshold_equal_is_major(self):
        f = copy.deepcopy(FACTS)
        f["items"][1]["estimated_cost"] = 1500
        self.assertEqual(ans.answer(f)["notices"][1]["repair_class"], "major")

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " done"))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad["major_count"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        del bad["notices"][0]["notice"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["facility"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_types_fail(self):
        bad = copy.deepcopy(EXPECTED)
        bad["notices"][0]["estimated_cost"] = "4200"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad["major_count"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad["notices"] = "none"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["notices"][1]["supervisor"] = "Ken Oduyа".replace("а", "b")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad["notices"][0]["estimated_cost"] = 4201
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["notices"][2]["notice"] = "call_now"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad["notices"][2]["repair_class"] = "minor"
        bad["notices"][2]["reason"] = "not_major"
        bad["notices"][2]["notice"] = "log_only"
        bad["major_count"] = 1
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_dropped_row_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["notices"].pop()
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_whole_float_ok(self):
        out = json.dumps(EXPECTED).replace("4200", "4200.0")
        self.assertEqual(check.check_grade(CASE, out), [])


if __name__ == "__main__":
    unittest.main()
