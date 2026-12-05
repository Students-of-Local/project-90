import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0943" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = _load("check")
ans = _load("answer")
check_grade = chk.check_grade
check_runtime = chk.check_runtime

FACTS = {
    "schedule_date": "2026-07-18",
    "facility_name": "Harbor Lanes Bowling Alley",
    "facility_type": "bowling_alley",
    "open_hour": 10,
    "close_hour": 22,
    "max_hours": 3,
    "existing_bookings": [
        {"holder": "Senior League", "start_hour": 10, "end_hour": 13},
        {"holder": "Youth Night", "start_hour": 18, "end_hour": 20},
    ],
    "requests": [
        {"request_id": "R-101", "group_name": "Maple Street Church", "start_hour": 12, "hours": 2},
        {"request_id": "R-102", "group_name": "Dunn Family", "start_hour": 13, "hours": 2},
        {"request_id": "R-103", "group_name": "Oak Co Staff", "start_hour": 14, "hours": 3},
        {"request_id": "R-104", "group_name": "Lee Scouts", "start_hour": 20, "hours": 3},
        {"request_id": "R-105", "group_name": "Ridge Club", "start_hour": 15, "hours": 4},
        {"request_id": "R-106", "group_name": "Pat Team", "start_hour": 15, "hours": 3},
    ],
}

INPUT = (
    "Facility: Harbor Lanes Bowling Alley\nDate: 2026-07-18\nHours: open 10:00, close 22:00. Longest booking: 3 hours.\n"
    "Already booked:\n- Senior League 10:00-13:00\n- Youth Night 18:00-20:00\n"
    "R-101 | Maple Street Church | 12:00 | 2 hrs\nR-102 | Dunn Family | 13:00 | 2 hrs\n"
    "R-103 | Oak Co Staff | 14:00 | 3 hrs\nR-104 | Lee Scouts | 20:00 | 3 hrs\n"
    "R-105 | Ridge Club | 15:00 | 4 hrs\nR-106 | Pat Team | 15:00 | 3 hrs\n"
)


class TestS0943(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        d = [x["decision"] for x in self.expected["decisions"]]
        self.assertEqual(d, ["rejected_conflict", "confirmed", "rejected_conflict",
                             "rejected_outside_hours", "rejected_over_limit", "confirmed"])
        self.assertEqual(self.expected["free_hours_left"], 2)
        self.assertEqual([x["end_hour"] for x in self.expected["decisions"]], [14, 15, 17, 23, 19, 18])

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, self.good), [])
        self.assertEqual(check_runtime(INPUT, self.good), [])

    def test_fenced_and_whole_float_pass(self):
        self.assertEqual(check_grade(self.case, "```json\n" + self.good + "\n```"), [])
        o = copy.deepcopy(self.expected)
        o["free_hours_left"] = 2.0
        self.assertEqual(check_grade(self.case, json.dumps(o)), [])

    def test_empty_and_junk(self):
        self.assertTrue(check_grade(self.case, ""))
        self.assertTrue(check_grade(self.case, self.good + " x"))
        self.assertTrue(check_grade(self.case, "not json"))

    def test_dropped_field(self):
        o = copy.deepcopy(self.expected)
        del o["free_hours_left"]
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        del o["decisions"][0]["end_hour"]
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_first_text_field_x(self):
        o = copy.deepcopy(self.expected)
        o["schedule_date"] = "x"
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_wrong_types(self):
        o = copy.deepcopy(self.expected)
        o["free_hours_left"] = "2"
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["decisions"][1]["end_hour"] = True
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["decisions"] = "none"
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_wrong_values(self):
        o = copy.deepcopy(self.expected)
        o["decisions"][1]["decision"] = "rejected_conflict"
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["decisions"][0]["end_hour"] = 15
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["facility_name"] = "Harbor Lanes Bowling Alle"
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["facility_type"] = "tennis_court"
        self.assertTrue(check_grade(self.case, json.dumps(o)))
        o = copy.deepcopy(self.expected)
        o["decisions"].reverse()
        self.assertTrue(check_grade(self.case, json.dumps(o)))

    def test_touching_and_edges(self):
        f = {
            "schedule_date": "2026-05-02", "facility_name": "Cedar Hollow Softball Diamond",
            "facility_type": "softball_diamond", "open_hour": 8, "close_hour": 20, "max_hours": 2,
            "existing_bookings": [{"holder": "Rec League Game", "start_hour": 9, "end_hour": 11}],
            "requests": [
                {"request_id": "SB-7", "group_name": "Fire Dept Team", "start_hour": 7, "hours": 2},
                {"request_id": "SB-8", "group_name": "Mills Family", "start_hour": 11, "hours": 2},
                {"request_id": "SB-9", "group_name": "Nash Crew", "start_hour": 18, "hours": 2},
            ],
        }
        a = ans.answer(f)
        self.assertEqual([x["decision"] for x in a["decisions"]],
                         ["rejected_outside_hours", "confirmed", "confirmed"])
        self.assertEqual(a["free_hours_left"], 12 - 2 - 4)


if __name__ == "__main__":
    unittest.main()
