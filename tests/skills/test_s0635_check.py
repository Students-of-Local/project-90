import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0635" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "assignment_topic": "oceanography",
    "earliest_year": 2008,
    "max_pages": 60,
    "sources": [
        {"author": "Okafor, N.", "title": "Thermohaline Circulation in a Warming Atlantic", "year": 2015, "pages": 38, "topic": "oceanography", "format": "journal_article"},
        {"author": "Lindqvist, P.", "title": "Deep Currents of the Southern Ocean", "year": 2009, "pages": 210, "topic": "oceanography", "format": "textbook"},
        {"author": "Brandt Weather Service", "title": "Storm Track Notes", "year": 2019, "pages": 12, "topic": "meteorology", "format": "website"},
        {"author": "Tanaka, R.", "title": "Tracer Studies of Gyre Transport", "year": 2003, "pages": 25, "topic": "oceanography", "format": "journal_article"},
        {"author": "Valdez, M.", "title": "Ocean Circulation Slides", "year": 2012, "pages": 30, "topic": "oceanography", "format": "conference_abstract"},
        {"author": "Ruiz, A.", "title": "Overturning Cells and Heat Budgets", "year": 2011, "pages": 60, "topic": "oceanography", "format": "book_chapter"},
    ],
}


def make_input(facts):
    lines = ["READING LIST REQUEST", "Topic: %s. Earliest %d. Max %d pages." % (facts["assignment_topic"], facts["earliest_year"], facts["max_pages"])]
    for s in facts["sources"]:
        lines.append("%s (%d). %s. %s, %d pp." % (s["author"], s["year"], s["title"], s["format"], s["pages"]))
    return "\n".join(lines)


class T(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": make_input(FACTS), "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        d = [e["decision"] for e in self.expected["entries"]]
        self.assertEqual(d, ["include", "exclude_length", "exclude_topic", "exclude_old", "exclude_format", "include"])
        self.assertEqual([e["reading_order"] for e in self.expected["entries"]], [2, 0, 0, 0, 0, 1])
        self.assertEqual(self.expected["included_count"], 2)

    def test_good_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_bad_fail(self):
        e = json.loads(self.good)
        bads = []
        d = json.loads(self.good); d["entries"][0]["decision"] = "exclude_old"; bads.append(json.dumps(d))
        d = json.loads(self.good); d["entries"][0]["reading_order"] = 1; d["entries"][5]["reading_order"] = 2; bads.append(json.dumps(d))
        d = json.loads(self.good); d["entries"][0]["year"] = "2015"; bads.append(json.dumps(d))
        d = json.loads(self.good); d["entries"][1]["title"] = "x"; bads.append(json.dumps(d))
        d = json.loads(self.good); del d["included_count"]; bads.append(json.dumps(d))
        d = json.loads(self.good); d["entries"].pop(); bads.append(json.dumps(d))
        d = json.loads(self.good); d["included_count"] = True; bads.append(json.dumps(d))
        bads.append(self.good + " junk")
        bads.append(self.good.replace("Okafor", "Okafox"))
        bads.append("")
        bads.append("{}")
        for b in bads:
            self.assertTrue(check.check_grade(self.case, b), b[:80])
        self.assertTrue(e)

    def test_runtime_hints(self):
        d = json.loads(self.good)
        d["entries"][0]["reading_order"] = 1
        fx = check.check_runtime(self.case["input"], json.dumps(d))
        self.assertTrue(any(f.startswith("FIX:") for f in fx))

    def test_examples_run(self):
        m = json.loads((ROOT.parent / "manifest.json").read_text(encoding="utf-8"))
        for f in m["facts_examples"]:
            out = ans.answer(f)
            self.assertEqual(out["included_count"], sum(1 for e in out["entries"] if e["decision"] == "include"))


if __name__ == "__main__":
    unittest.main()
