import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0055" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "subject_id": "S-1042",
    "baseline_date": "2026-03-02",
    "closed_dates": ["2026-03-16"],
    "visits": [
        {"name": "Week 2 Visit", "visit_type": "clinic_visit", "target_day": 14,
         "window_before": 2, "window_after": 2, "stay_nights": 0},
        {"name": "Biopsy Procedure", "visit_type": "procedure", "target_day": 28,
         "window_before": 3, "window_after": 3, "stay_nights": 0},
        {"name": "Inpatient PK Stay", "visit_type": "inpatient_stay", "target_day": 33,
         "window_before": 1, "window_after": 1, "stay_nights": 3},
    ],
}
INPUT = ("Subject: S-1042 Baseline (Day 0): 2026-03-02\nClinic closed: 2026-03-16\n"
         "Week 2 Visit | clinic visit | 14 | -2/+2\nBiopsy Procedure | procedure | 28 | -3/+3\n"
         "Inpatient PK Stay | inpatient stay | 33 | -1/+1 | 3")


class TestS0055(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        v = self.expected["visits"]
        self.assertEqual(v[0]["scheduled_date"], "2026-03-17")
        self.assertEqual(v[0]["status"], "moved_within_window")
        self.assertEqual(v[1]["status"], "on_target")
        self.assertEqual(v[2]["end_date"], "2026-04-07")
        self.assertEqual(self.expected["unplaced_count"], 0)

    def test_backward_and_none(self):
        f = {"subject_id": "S-1", "baseline_date": "2026-04-04", "closed_dates": [],
             "visits": [{"name": "A Visit", "visit_type": "clinic_visit", "target_day": 0,
                         "window_before": 1, "window_after": 0, "stay_nights": 0},
                        {"name": "B Visit", "visit_type": "procedure", "target_day": 0,
                         "window_before": 0, "window_after": 0, "stay_nights": 0}]}
        r = ans.answer(f)
        self.assertEqual(r["visits"][0]["scheduled_date"], "2026-04-03")
        self.assertEqual(r["visits"][1]["status"], "no_open_day")
        self.assertEqual(r["unplaced_count"], 1)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " done"))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["visits"][0]["status"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_date_fails(self):
        bad = json.loads(self.good)
        bad["visits"][1]["scheduled_date"] = "2026-03-31"
        bad["visits"][1]["end_date"] = "2026-03-31"
        bad["visits"][1]["status"] = "moved_within_window"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_weekend_flagged_at_runtime(self):
        bad = json.loads(self.good)
        bad["visits"][0]["scheduled_date"] = "2026-03-14"
        bad["visits"][0]["end_date"] = "2026-03-14"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(self.good)
        bad["unplaced_count"] = "0"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad["unplaced_count"] = False
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = json.loads(self.good)
        bad["subject_id"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = json.loads(self.good)
        bad["visits"][2]["end_date"] = "2026-04-08"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
