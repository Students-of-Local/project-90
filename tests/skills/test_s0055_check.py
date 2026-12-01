import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0055" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

INPUT = (
    "Study ALPHA-12. Subject S-101 enrolled on Day 0 = 2026-03-02. Clinic visits that fall on a weekend "
    "move to the next Monday; inpatient stays are not moved. Visits: Week 1 Visit, day 7, clinic visit. "
    "Week 2 Visit, day 12, clinic visit. Overnight Stay, day 19, inpatient stay. Final Visit, day 27, clinic visit."
)
FACTS = {
    "study_code": "ALPHA-12",
    "subject_id": "S-101",
    "day0": "2026-03-02",
    "weekend_rule": "next_monday",
    "visits": [
        {"name": "Week 1 Visit", "day": 7, "visit_type": "clinic_visit"},
        {"name": "Week 2 Visit", "day": 12, "visit_type": "clinic_visit"},
        {"name": "Overnight Stay", "day": 19, "visit_type": "inpatient_stay"},
        {"name": "Final Visit", "day": 27, "visit_type": "clinic_visit"},
    ],
}
EXPECTED = {
    "study_code": "ALPHA-12",
    "subject_id": "S-101",
    "visits": [
        {"name": "Week 1 Visit", "date": "2026-03-09"},
        {"name": "Week 2 Visit", "date": "2026-03-16"},
        {"name": "Overnight Stay", "date": "2026-03-21"},
        {"name": "Final Visit", "date": "2026-03-30"},
    ],
}
CASE = {"input": INPUT, "expected": EXPECTED}


def dump(o):
    return json.dumps(o)


class TestS0055(unittest.TestCase):
    def test_answer_matches_hand_work(self):
        self.assertEqual(answer_mod.answer(FACTS), EXPECTED)

    def test_previous_friday(self):
        f = dict(FACTS)
        f["weekend_rule"] = "previous_friday"
        got = [v["date"] for v in answer_mod.answer(f)["visits"]]
        self.assertEqual(got, ["2026-03-09", "2026-03-13", "2026-03-21", "2026-03-27"])

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, dump(EXPECTED)), [])
        self.assertEqual(check_runtime(INPUT, dump(EXPECTED)), [])

    def test_fenced_passes(self):
        self.assertEqual(check_grade(CASE, "```json\n" + dump(EXPECTED) + "\n```"), [])

    def test_empty_and_junk(self):
        self.assertTrue(check_grade(CASE, ""))
        self.assertTrue(check_grade(CASE, dump(EXPECTED) + " junk"))
        self.assertTrue(check_grade(CASE, "not json"))

    def test_weekend_not_moved(self):
        bad = json.loads(dump(EXPECTED))
        bad["visits"][1]["date"] = "2026-03-14"
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_inpatient_moved(self):
        bad = json.loads(dump(EXPECTED))
        bad["visits"][2]["date"] = "2026-03-23"
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_one_char_and_x(self):
        bad = json.loads(dump(EXPECTED))
        bad["visits"][0]["date"] = "2026-03-08"
        self.assertTrue(check_grade(CASE, dump(bad)))
        bad = json.loads(dump(EXPECTED))
        bad["study_code"] = "x"
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_missing_and_types(self):
        bad = json.loads(dump(EXPECTED))
        del bad["subject_id"]
        self.assertTrue(check_grade(CASE, dump(bad)))
        bad = json.loads(dump(EXPECTED))
        bad["visits"] = "none"
        self.assertTrue(check_grade(CASE, dump(bad)))
        bad = json.loads(dump(EXPECTED))
        bad["visits"][0]["date"] = 20260309
        self.assertTrue(check_grade(CASE, dump(bad)))

    def test_extra_key_and_bad_date(self):
        bad = json.loads(dump(EXPECTED))
        bad["note"] = "hi"
        self.assertTrue(check_grade(CASE, dump(bad)))
        bad = json.loads(dump(EXPECTED))
        bad["visits"][0]["date"] = "2026-02-30"
        self.assertTrue(check_runtime(INPUT, dump(bad)))

    def test_wrong_count_and_order(self):
        bad = json.loads(dump(EXPECTED))
        bad["visits"] = bad["visits"][:3]
        self.assertTrue(check_grade(CASE, dump(bad)))
        bad = json.loads(dump(EXPECTED))
        bad["visits"].reverse()
        self.assertTrue(check_grade(CASE, dump(bad)))


if __name__ == "__main__":
    unittest.main()
