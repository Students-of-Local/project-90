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
    "assignment_topic": "textile_science",
    "earliest_year": 2016,
    "max_pages": 40,
    "items": [
        {"title": "Fiber Finishing and Wrinkle Resistance", "author": "Okafor, N.", "year": 2019, "source_type": "journal_article", "topic": "textile_science", "pages": 22},
        {"title": "Fashion Fabrics Now", "author": "Lindqvist, P.", "year": 2021, "source_type": "magazine", "topic": "textile_science", "pages": 8},
        {"title": "Dye Uptake in Blended Fibers", "author": "Abara, T.", "year": 2012, "source_type": "monograph", "topic": "textile_science", "pages": 30},
        {"title": "Fiber Finishing and Wrinkle Resistance", "author": "Okafor, N.", "year": 2019, "source_type": "journal_article", "topic": "textile_science", "pages": 22},
        {"title": "Child Sleep Habits", "author": "Moreno, R.", "year": 2020, "source_type": "journal_article", "topic": "child_development", "pages": 15},
        {"title": "Textile Recycling Standards", "author": "Harbor Textile Council", "year": 2018, "source_type": "government_report", "topic": "textile_science", "pages": 64},
        {"title": "Seam Strength Testing", "author": "Brandt, K.", "year": 2017, "source_type": "monograph", "topic": "textile_science", "pages": 38},
    ],
}
INPUT = "\n".join(i["title"] for i in FACTS["items"])


class TestS0678(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_answer_values(self):
        decs = [e["decision"] for e in self.expected["entries"]]
        self.assertEqual(decs, ["include", "not_specialized", "too_old", "duplicate", "wrong_topic", "too_long", "include"])
        self.assertEqual([e["position"] for e in self.expected["entries"]], [2, 0, 0, 0, 0, 0, 1])
        self.assertEqual(self.expected["included_count"], 2)

    def test_valid_passes(self):
        out = json.dumps(self.expected)
        self.assertEqual(check.check_grade(self.case, out), [])
        self.assertEqual(check.check_runtime(INPUT, out), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + out + "\n```"), [])

    def test_empty_and_junk(self):
        out = json.dumps(self.expected)
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, out + " junk"))
        self.assertTrue(check.check_grade(self.case, "not json"))

    def test_wrong_decision(self):
        bad = json.loads(json.dumps(self.expected))
        bad["entries"][1]["decision"] = "include"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(json.dumps(self.expected))
        bad["entries"][2]["decision"] = "too_long"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_position(self):
        bad = json.loads(json.dumps(self.expected))
        bad["entries"][0]["position"] = 1
        bad["entries"][6]["position"] = 2
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_title_changed(self):
        bad = json.loads(json.dumps(self.expected))
        bad["entries"][0]["title"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(json.dumps(self.expected))
        bad["entries"][6]["title"] = "Seam Strength Testin"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_types_and_missing(self):
        bad = json.loads(json.dumps(self.expected))
        bad["included_count"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(json.dumps(self.expected))
        bad["entries"][0]["position"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(json.dumps(self.expected))
        del bad["included_count"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(json.dumps(self.expected))
        del bad["entries"][0]["decision"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_entry(self):
        bad = json.loads(json.dumps(self.expected))
        bad["entries"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_whole_float_ok(self):
        out = json.dumps(self.expected).replace('"included_count": 2', '"included_count": 2.0')
        self.assertEqual(check.check_grade(self.case, out), [])


if __name__ == "__main__":
    unittest.main()
