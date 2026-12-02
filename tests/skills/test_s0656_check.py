import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0656" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "course": "Urban Transit Planning 410",
    "topic": "policy",
    "min_year": 2010,
    "max_pages": 40,
    "entries": [
        {"id": "R1", "author_surname": "Okafor", "title": "Fare Policy and Ridership", "year": 2015, "format": "journal_article", "subject": "policy", "pages": 28},
        {"id": "R2", "author_surname": "Lindqvist", "title": "Transit Governance Today", "year": 2008, "format": "monograph", "subject": "policy", "pages": 35},
        {"id": "R3", "author_surname": "Brandt", "title": "Intro to Urban Planning", "year": 2018, "format": "textbook", "subject": "policy", "pages": 30},
        {"id": "R4", "author_surname": "Mwangi", "title": "Bus Lane Case Notes", "year": 2019, "format": "conference_paper", "subject": "case_study", "pages": 12},
        {"id": "R5", "author_surname": "Abbott", "title": "Subsidy Design Review", "year": 2012, "format": "monograph", "subject": "policy", "pages": 55},
        {"id": "R6", "author_surname": "Okafor", "title": "fare policy and ridership", "year": 2015, "format": "journal_article", "subject": "policy", "pages": 28},
        {"id": "R7", "author_surname": "Chen", "title": "Congestion Pricing Rules", "year": 2021, "format": "conference_paper", "subject": "policy", "pages": 14},
        {"id": "R8", "author_surname": "Abbott", "title": "Funding Formulas", "year": 2016, "format": "journal_article", "subject": "policy", "pages": 22},
    ],
}

INPUT = (
    "Memo: Course Urban Transit Planning 410. Focus: policy. 2010 or later, at most 40 pages.\n"
    + "\n".join("%s | %s | %s | %d | %s | %s | %d pp" % (e["id"], e["author_surname"], e["title"], e["year"], e["format"], e["subject"], e["pages"]) for e in FACTS["entries"])
)


class TestS0656(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_answer_values(self):
        e = self.expected
        self.assertEqual([x["decision"] for x in e["entries"]],
                         ["include", "too_old", "not_specialized", "off_topic", "too_long", "duplicate", "include", "include"])
        self.assertEqual([x["position"] for x in e["entries"]], [3, 0, 0, 0, 0, 0, 2, 1])
        self.assertEqual(e["included_count"], 3)
        self.assertEqual(e["total_pages"], 64)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.expected)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(self.expected)), [])

    def test_wrong_decision_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][1]["decision"] = "too_long"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_position_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][0]["position"], bad["entries"][7]["position"] = 1, 3
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad["total_pages"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_field_x_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["course"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][0]["position"] = "3"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad2 = copy.deepcopy(self.expected)
        bad2["included_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad2)))

    def test_one_char_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["total_pages"] = 65
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad2 = copy.deepcopy(self.expected)
        bad2["entries"][2]["id"] = "R9"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad2)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + " extra"))
        self.assertTrue(check.check_grade(self.case, ""))

    def test_runtime_consistency(self):
        bad = copy.deepcopy(self.expected)
        bad["entries"][1]["position"] = 2
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
