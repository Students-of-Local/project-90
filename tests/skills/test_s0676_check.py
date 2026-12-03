import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0676" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "unit": "metaphysics",
    "page_limit": 300,
    "earliest_year": 1980,
    "candidates": [
        {"author": "Halvorsen", "title": "Time and Particulars", "year": 2004, "pages": 210, "topic": "metaphysics", "format": "monograph", "availability": "on_shelf"},
        {"author": "Brandt", "title": "Causation Revisited", "year": 1998, "pages": 40, "topic": "metaphysics", "format": "journal_article", "availability": "interlibrary_loan"},
        {"author": "Ng", "title": "Introduction to Moral Thought", "year": 2010, "pages": 120, "topic": "ethics", "format": "textbook", "availability": "on_shelf"},
        {"author": "Pell", "title": "Modal Worlds", "year": 1975, "pages": 90, "topic": "metaphysics", "format": "monograph", "availability": "on_shelf"},
        {"author": "Okoye", "title": "Persons and Identity", "year": 2011, "pages": 70, "topic": "metaphysics", "format": "anthology_chapter", "availability": "on_shelf"},
        {"author": "Vance", "title": "Substance and Form", "year": 2001, "pages": 80, "topic": "metaphysics", "format": "monograph", "availability": "not_available"},
        {"author": "Dunmore", "title": "Essence Without Gods", "year": 2015, "pages": 45, "topic": "metaphysics", "format": "journal_article", "availability": "on_shelf"},
        {"author": "Reyes", "title": "Being: An Encyclopedia Note", "year": 2012, "pages": 5, "topic": "metaphysics", "format": "encyclopedia_entry", "availability": "on_shelf"},
    ],
}
INPUT = "\n".join(c["title"] for c in FACTS["candidates"])
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0676(unittest.TestCase):
    def test_expected_values(self):
        decs = [i["decision"] for i in EXPECTED["items"]]
        self.assertEqual(decs, ["include", "include", "wrong_topic", "too_old", "over_budget", "unavailable", "include", "general_source"])
        self.assertEqual([i["position"] for i in EXPECTED["items"]], [3, 1, 0, 0, 0, 0, 2, 0])
        self.assertEqual(EXPECTED["total_pages"], 295)
        self.assertEqual(EXPECTED["included_count"], 3)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_bad_outputs_fail(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad.pop("total_pages")
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["items"][0]["title"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["items"][3]["decision"] = "unavailable"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["items"][0]["position"] = "3"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["items"][0]["position"], bad["items"][1]["position"] = 1, 3
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["total_pages"] = 296
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["included_count"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " junk"))
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED)[:-2] + "3}"))
        self.assertTrue(check.check_grade(CASE, ""))

    def test_runtime_fix_lines(self):
        fixes = check.check_runtime(INPUT, "not json")
        self.assertTrue(fixes and fixes[0].startswith("FIX:"))


if __name__ == "__main__":
    unittest.main()
