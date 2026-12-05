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
    "course_title": "GEOS 340 Climate and Ocean Systems",
    "assignment": {"unit_1_subject": "atmosphere", "unit_2_subject": "oceans",
                   "earliest_year": 2010, "max_pages": 40},
    "items": [
        {"author": "Okafor, L. M.", "year": 2016, "title": "Jet Stream Variability Under Warming",
         "venue": "Journal of Climate Dynamics", "subject": "atmosphere",
         "source_type": "journal_article", "access": "open_access", "pages": 28},
        {"author": "Lindqvist, P.", "year": 2012, "title": "Deep Water Formation in the Nordic Seas",
         "venue": "Marine Press", "subject": "oceans", "source_type": "monograph",
         "access": "library_licensed", "pages": 312},
        {"author": "Brandvold, S.", "year": 2018, "title": "Jet stream variability under warming",
         "venue": "Climate Digest", "subject": "atmosphere", "source_type": "news_article",
         "access": "open_access", "pages": 4},
        {"author": "Teague, R.", "year": 2008, "title": "Mixed Layer Heat Budgets",
         "venue": "Ocean Agency", "subject": "oceans", "source_type": "technical_report",
         "access": "open_access", "pages": 55},
        {"author": "Haddad, N.", "year": 2019, "title": "Storm Tracks Explained",
         "venue": "Weather Notebook", "subject": "atmosphere", "source_type": "web_page",
         "access": "open_access", "pages": 3},
        {"author": "Mwangi, T.", "year": 2020, "title": "Monsoon Onset Records",
         "venue": "Basin Data Center", "subject": "hydrology", "source_type": "dataset",
         "access": "open_access", "pages": 6},
        {"author": "Vance, K.", "year": 2014, "title": "Tropical Cyclone Intensity Trends",
         "venue": "National Weather Agency", "subject": "atmosphere",
         "source_type": "technical_report", "access": "open_access", "pages": 44},
        {"author": "Ibarra, C.", "year": 2015, "title": "Eddy Heat Transport in the Southern Ocean",
         "venue": "Journal of Ocean Fluids", "subject": "oceans",
         "source_type": "journal_article", "access": "not_available", "pages": 22},
    ],
}


def _input_text():
    lines = ["Request: %s. Unit A atmospheric science, Unit B physical oceanography." % FACTS["course_title"]]
    for n, it in enumerate(FACTS["items"], 1):
        lines.append("%d. %s (%d). %s. %s. %d pp." % (n, it["author"], it["year"], it["title"],
                                                      it["venue"], it["pages"]))
    return "\n".join(lines)


class BibliographyCheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": _input_text(), "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        decisions = [e["decision"] for e in self.expected["entries"]]
        self.assertEqual(decisions, ["include_required", "include_supplementary", "exclude_duplicate",
                                     "exclude_too_old", "exclude_not_specialized", "exclude_off_topic",
                                     "include_supplementary", "exclude_unavailable"])
        self.assertEqual([e["position"] for e in self.expected["entries"]], [1, 3, 0, 0, 0, 0, 2, 0])
        self.assertEqual(self.expected["required_pages"], 28)
        self.assertEqual(self.expected["included_count"], 3)

    def test_good_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(self.case["input"], self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["required_pages"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = json.loads(self.good)
        bad["entries"][6]["decision"] = "include_required"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_position_fails(self):
        bad = json.loads(self.good)
        bad["entries"][0]["position"], bad["entries"][6]["position"] = 2, 1
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = json.loads(self.good)
        bad["included_count"] = "3"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["entries"][0]["year"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_change_fails(self):
        bad = json.loads(self.good)
        bad["entries"][0]["title"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["entries"][1]["author"] = "Lindqvist, Q."
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_missed_duplicate_fails_runtime(self):
        bad = json.loads(self.good)
        bad["entries"][2]["decision"] = "exclude_not_specialized"
        self.assertTrue(check.check_runtime(self.case["input"], json.dumps(bad)))

    def test_equal_limit_boundary(self):
        facts = json.loads(json.dumps(FACTS))
        facts["items"][6]["pages"] = 40
        out = ans.answer(facts)
        self.assertEqual(out["entries"][6]["decision"], "include_required")
        self.assertEqual(out["required_pages"], 68)


if __name__ == "__main__":
    unittest.main()
