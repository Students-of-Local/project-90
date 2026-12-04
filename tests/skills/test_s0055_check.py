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
answer_mod = _load("answer")

FACTS = {
    "subject_id": "S-1043",
    "baseline_date": "2026-03-02",
    "site_closed_dates": ["2026-03-16", "2026-03-30"],
    "subject_unavailable_dates": ["2026-03-09"],
    "visits": [
        {"visit_name": "Week 2 Clinic Visit", "visit_type": "outpatient_visit", "target_day": 14, "window_before": 2, "window_after": 2, "stay_nights": 0},
        {"visit_name": "Biopsy Procedure", "visit_type": "procedure", "target_day": 21, "window_before": 0, "window_after": 3, "stay_nights": 0},
        {"visit_name": "Inpatient Dosing Stay", "visit_type": "inpatient_stay", "target_day": 7, "window_before": 1, "window_after": 1, "stay_nights": 3},
        {"visit_name": "Day 28 Visit", "visit_type": "outpatient_visit", "target_day": 28, "window_before": 0, "window_after": 0, "stay_nights": 0},
    ],
}

INPUT = (
    "Subject: S-1043 Baseline (Day 0): 2026-03-02\n"
    "Week 2 Clinic Visit | Outpatient | 14 | -2/+2 | 0\n"
    "Biopsy Procedure | Procedure | 21 | -0/+3 | 0\n"
    "Inpatient Dosing Stay | Inpatient | 7 | -1/+1 | 3\n"
    "Day 28 Visit | Outpatient | 28 | 0 | 0\n"
)


class S0055Test(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        v = self.expected["visits"]
        self.assertEqual(v[0]["scheduled_date"], "2026-03-17")
        self.assertEqual(v[1]["scheduled_date"], "2026-03-23")
        self.assertEqual(v[2]["scheduled_date"], "2026-03-08")
        self.assertEqual(v[2]["end_date"], "2026-03-11")
        self.assertEqual(v[3]["status"], "needs_review")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_wrong_date_fails(self):
        bad = json.loads(self.good)
        bad["visits"][0]["scheduled_date"] = "2026-03-14"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_weekend_flagged_at_runtime(self):
        bad = json.loads(self.good)
        bad["visits"][0]["scheduled_date"] = "2026-03-15"
        bad["visits"][0]["end_date"] = "2026-03-15"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(self.good)
        bad["visits"][3]["status"] = "scheduled"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["visits"][1]["end_date"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = json.loads(self.good)
        bad["subject_id"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(self.good)
        bad["visits"] = "none"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(check.check_grade(self.case, self.good + " junk"))
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_one_char_change_fails(self):
        bad = self.good.replace("2026-03-23", "2026-03-22")
        self.assertTrue(check.check_grade(self.case, bad))

    def test_second_example_runs(self):
        facts = {
            "subject_id": "K-2207",
            "baseline_date": "2026-05-04",
            "site_closed_dates": ["2026-05-25"],
            "subject_unavailable_dates": ["2026-05-14", "2026-06-03"],
            "visits": [
                {"visit_name": "Screening Infusion Procedure", "visit_type": "procedure", "target_day": 10, "window_before": 1, "window_after": 1, "stay_nights": 0},
                {"visit_name": "Overnight PK Stay", "visit_type": "inpatient_stay", "target_day": 30, "window_before": 0, "window_after": 2, "stay_nights": 2},
            ],
        }
        out = answer_mod.answer(facts)
        self.assertEqual(out["visits"][0]["scheduled_date"], "2026-05-13")
        self.assertEqual(out["visits"][1]["scheduled_date"], "2026-06-04")
        self.assertEqual(out["visits"][1]["end_date"], "2026-06-06")


if __name__ == "__main__":
    unittest.main()
