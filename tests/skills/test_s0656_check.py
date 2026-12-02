import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0656" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

INPUT = (
    "Course note: labor economics seminar, published in 2012 or later.\n"
    "R-101 | Alvarez | Wage Floors | 2015 | labor economics | journal article | available\n"
    "R-102 | Brandt | Labor Markets | 2018 | labor economics | textbook | available\n"
    "R-107 | Alvarez | Minimum Pay | 2013 | labor economics | monograph | available\n"
    "R-104 | Okafor | Gig Work | 2020 | labor economics | conference paper | available\n"
)

FACTS = {
    "course_topic": "labor economics",
    "min_year": 2012,
    "records": [
        {"record_id": "R-101", "author_surname": "Alvarez", "title": "Wage Floors", "year": 2015,
         "subject": "labor economics", "format": "peer_reviewed_article", "status": "available"},
        {"record_id": "R-102", "author_surname": "Brandt", "title": "Labor Markets", "year": 2018,
         "subject": "labor economics", "format": "textbook", "status": "available"},
        {"record_id": "R-107", "author_surname": "Alvarez", "title": "Minimum Pay", "year": 2013,
         "subject": "labor economics", "format": "monograph", "status": "available"},
        {"record_id": "R-104", "author_surname": "Okafor", "title": "Gig Work", "year": 2020,
         "subject": "labor economics", "format": "conference_paper", "status": "available"},
    ],
}

EXPECTED = {"entries": [
    {"record_id": "R-101", "decision": "include", "position": 2},
    {"record_id": "R-102", "decision": "exclude", "position": 0},
    {"record_id": "R-107", "decision": "include", "position": 1},
    {"record_id": "R-104", "decision": "include", "position": 3},
]}

CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0656(unittest.TestCase):
    def test_answer_matches_expected(self):
        self.assertEqual(answer_mod.answer(FACTS), EXPECTED)

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_fenced_valid_passes(self):
        self.assertEqual(check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps(EXPECTED) + " done"))

    def test_wrong_decision_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][1]["decision"] = "include"
        bad["entries"][1]["position"] = 4
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_order_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][0]["position"] = 1
        bad["entries"][2]["position"] = 2
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_position_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][0]["position"] = "2"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bool_position_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][1]["position"] = False
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_id_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][0]["record_id"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad["entries"][0]["decision"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_entry_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"].pop()
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_top_type_fails(self):
        self.assertTrue(check_grade(CASE, json.dumps([1, 2])))


if __name__ == "__main__":
    unittest.main()
