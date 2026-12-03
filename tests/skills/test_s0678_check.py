import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0678" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

FACTS = {
    "course_topic": "nutrition",
    "min_year": 2012,
    "max_pages": 40,
    "items": [
        {"author": "Okafor, N.", "title": "Whole Grains and Satiety", "year": 2018, "type": "journal_article", "topic": "nutrition", "pages": 22},
        {"author": "Brandt, L.", "title": "Dyeing with Plant Fibers", "year": 2016, "type": "book", "topic": "textiles", "pages": 120},
        {"author": "Lindqvist, A.", "title": "Foundations of Nutrition", "year": 2019, "type": "textbook", "topic": "nutrition", "pages": 480},
        {"author": "Adeyemi, R.", "title": "School Meal Trends", "year": 2009, "type": "report", "topic": "nutrition", "pages": 30},
        {"author": "Harbor Valley Extension Service", "title": "Feeding Toddlers", "year": 2021, "type": "report", "topic": "nutrition", "pages": 64},
        {"author": "Brandt, K.", "title": "Plant Proteins in Diets", "year": 2020, "type": "book", "topic": "nutrition", "pages": 38},
    ],
}

INPUT = (
    "FCS 214 Outside Reading Packet\nAssignment topic: nutrition. 2012 or later. Max 40 pages.\n"
    + "\n".join(
        f"{i}) {it['author']} | {it['title']} | {it['year']} | {it['type']} | {it['topic']} | {it['pages']} pp"
        for i, it in enumerate(FACTS["items"], 1)
    )
)


class TestS0678(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        decs = [e["decision"] for e in self.expected["entries"]]
        self.assertEqual(decs, ["include", "skip_wrong_topic", "skip_course_textbook",
                                "skip_too_old", "skip_too_long", "include"])
        self.assertEqual([e["rank"] for e in self.expected["entries"]], [2, 0, 0, 0, 0, 1])
        self.assertEqual(self.expected["included_count"], 2)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["included_count"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_changed_fails(self):
        bad = json.loads(self.good)
        bad["entries"][0]["author"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = json.loads(self.good)
        bad["entries"][3]["decision"] = "include"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_rank_fails(self):
        bad = json.loads(self.good)
        bad["entries"][0]["rank"], bad["entries"][5]["rank"] = 1, 2
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(self.good)
        bad["included_count"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["entries"][0]["rank"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_char_change_fails(self):
        bad = json.loads(self.good)
        bad["entries"][4]["title"] = "Feeding Toddler"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_reordered_fails(self):
        bad = json.loads(self.good)
        bad["entries"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_boundaries(self):
        facts = json.loads(json.dumps(FACTS))
        facts["items"][3]["year"] = 2012
        facts["items"][4]["pages"] = 40
        out = answer_mod.answer(facts)
        self.assertEqual(out["included_count"], 4)


if __name__ == "__main__":
    unittest.main()
