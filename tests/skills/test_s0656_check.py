import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0656" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0656_" + name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = """Course: EDU 540 Assessment in Higher Education
Unit 4 topic: assessment. Outside readings: scholarly only, published 2010 or later.
Search export:
1. Okafor, N. (2014). Rubrics That Work. Journal article. Subject: assessment.
2. Lindqvist, P. (2008). Grading Without Bias. Book. Subject: assessment.
3. Brightwell, A. (2019). Ten Quiz Tricks. Blog post. Subject: assessment.
4. Van Der Meer, K. (2016). Portfolio Review Methods. Book chapter. Subject: assessment.
5. Okafor, N. (2014). Rubrics That Work. Journal article. Subject: assessment.
6. Haddad, R. (2020). Flipped Lectures. Journal article. Subject: instructional technology.
"""

FACTS = {
    "course_code": "EDU 540",
    "unit_topic_area": "assessment",
    "earliest_year": 2010,
    "sources": [
        {"author_surname": "Okafor", "title": "Rubrics That Work", "year": 2014, "source_type": "journal_article", "topic_area": "assessment"},
        {"author_surname": "Lindqvist", "title": "Grading Without Bias", "year": 2008, "source_type": "book", "topic_area": "assessment"},
        {"author_surname": "Brightwell", "title": "Ten Quiz Tricks", "year": 2019, "source_type": "magazine_or_blog", "topic_area": "assessment"},
        {"author_surname": "Van Der Meer", "title": "Portfolio Review Methods", "year": 2016, "source_type": "book_chapter", "topic_area": "assessment"},
        {"author_surname": "Okafor", "title": "Rubrics That Work", "year": 2014, "source_type": "journal_article", "topic_area": "assessment"},
        {"author_surname": "Haddad", "title": "Flipped Lectures", "year": 2020, "source_type": "journal_article", "topic_area": "instructional_technology"},
    ],
}


class TestS0656(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected["entries"]
        self.assertEqual([x["decision"] for x in e], ["include", "exclude_year", "exclude_type", "include", "exclude_duplicate", "exclude_topic"])
        self.assertEqual([x["position"] for x in e], [1, 0, 0, 2, 0, 0])

    def test_good_passes(self):
        self.assertEqual(check.check_runtime(INPUT, self.good), [])
        self.assertEqual(check.check_grade(self.case, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_wrong_decision_fails(self):
        bad = json.loads(self.good)
        bad["entries"][1]["decision"] = "exclude_type"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_swapped_positions_fail(self):
        bad = json.loads(self.good)
        bad["entries"][0]["position"] = 2
        bad["entries"][3]["position"] = 1
        self.assertEqual(check.check_runtime(INPUT, json.dumps(bad)), [])
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_position_string_fails(self):
        bad = json.loads(self.good)
        bad["entries"][0]["position"] = "1"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["entries"][0]["assignment"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_title_x_fails(self):
        bad = json.loads(self.good)
        bad["entries"][0]["title"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_course_changed_fails(self):
        bad = json.loads(self.good)
        bad["course"] = "EDU 541"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_runtime(self):
        bad = json.loads(self.good)
        bad["entries"][1]["assignment"] = "required"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_second_example_sorting(self):
        facts = {
            "course_code": "HIED 612",
            "unit_topic_area": "learning_theory",
            "earliest_year": 2005,
            "sources": [
                {"author_surname": "de la Cruz", "title": "Adult Learners and Memory: A Review", "year": 2005, "source_type": "government_report", "topic_area": "learning_theory"},
                {"author_surname": "Abara", "title": "Motivation in Lecture Halls", "year": 2012, "source_type": "book", "topic_area": "learning_theory"},
                {"author_surname": "Nguyen", "title": "Scaffolding Seminar Talk", "year": 2018, "source_type": "book_chapter", "topic_area": "learning_theory"},
            ],
        }
        out = ans.answer(facts)
        self.assertEqual([e["position"] for e in out["entries"]], [2, 1, 3])
        self.assertEqual([e["assignment"] for e in out["entries"]], ["recommended", "recommended", "required"])


if __name__ == "__main__":
    unittest.main()
