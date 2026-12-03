import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0648" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "assignment_topic": "international_relations",
    "min_year": 2005,
    "max_pages": 60,
    "items": [
        {"title": "Sanctions and Compliance", "author_surname": "Okafor", "year": 2019, "kind": "journal_article", "topic": "international_relations", "pages": 38},
        {"title": "Alliances Before the Cold War", "author_surname": "Lindqvist", "year": 2001, "kind": "book", "topic": "international_relations", "pages": 240},
        {"title": "Why Summits Matter", "author_surname": "Brandt", "year": 2021, "kind": "blog_post", "topic": "international_relations", "pages": 3},
        {"title": "Aid and Leverage", "author_surname": "Mbeki-Rao", "year": 2016, "kind": "book_chapter", "topic": "international_relations", "pages": 85},
        {"title": "Coalition Cabinets", "author_surname": "Abara", "year": 2010, "kind": "book_chapter", "topic": "comparative_politics", "pages": 30},
        {"title": "sanctions and compliance", "author_surname": "Okafor", "year": 2019, "kind": "journal_article", "topic": "international_relations", "pages": 38},
        {"title": "Trade Blocs in Practice", "author_surname": "van Dijk", "year": 2005, "kind": "book", "topic": "international_relations", "pages": 60},
    ],
}

INPUT = (
    "READING LIST REQUEST - International Relations. 2005 or later, no more than 60 pages.\n"
    "Okafor, Lindqvist, Brandt, Mbeki-Rao, Abara, Okafor, van Dijk"
)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        decisions = [e["decision"] for e in self.expected["items"]]
        self.assertEqual(decisions, ["include", "too_old", "not_scholarly", "too_long", "wrong_topic", "duplicate", "include"])
        self.assertEqual(self.expected["items"][0]["rank"], 1)
        self.assertEqual(self.expected["items"][6]["rank"], 2)
        self.assertEqual(self.expected["total_pages"], 98)
        self.assertEqual(self.expected["included_count"], 2)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_dropped_field_fails(self):
        bad = dict(self.expected)
        del bad["total_pages"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = json.loads(self.good)
        bad["items"][1]["decision"] = "too_long"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_rank_fails(self):
        bad = json.loads(self.good)
        bad["items"][0]["rank"], bad["items"][6]["rank"] = 2, 1
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(self.good)
        bad["total_pages"] = "98"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["included_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_total_off_by_one_fails(self):
        bad = json.loads(self.good)
        bad["total_pages"] = 97
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_surname_changed_fails(self):
        bad = json.loads(self.good)
        bad["items"][6]["author_surname"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_float_whole_ok(self):
        ok = json.loads(self.good)
        ok["total_pages"] = 98.0
        self.assertEqual(check.check_grade(self.case, json.dumps(ok)), [])

    def test_dropping_excluded_item_fails(self):
        bad = json.loads(self.good)
        bad["items"] = [e for e in bad["items"] if e["decision"] == "include"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_no_included(self):
        facts = {"assignment_topic": "public_policy", "min_year": 2010, "max_pages": 45,
                 "items": [{"title": "A", "author_surname": "Abara", "year": 2012, "kind": "journal_article", "topic": "american_politics", "pages": 22}]}
        exp = ans.answer(facts)
        self.assertEqual(exp["included_count"], 0)
        self.assertEqual(exp["total_pages"], 0)
        case = {"input": "Abara", "expected": exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])


if __name__ == "__main__":
    unittest.main()
