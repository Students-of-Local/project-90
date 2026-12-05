import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0635" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "assignment": {"subfield": "oceanography", "max_level": "intermediate", "earliest_year": 2010, "max_pages": 40},
    "items": [
        {"authors": "Hallberg, K.; Osei, M.", "year": 2016, "title": "Eddy Heat Transport in the Southern Ocean",
         "venue": "Deep Sea Review", "identifier": "10.5555/dsr.2016.014", "source_type": "review_article",
         "subfield": "oceanography", "level": "intermediate", "pages": 32, "access": "open_access"},
        {"authors": "Brandt, L.", "year": 2008, "title": "Thermohaline Circulation Basics", "venue": "Marine Notes",
         "identifier": "10.5555/mn.2008.003", "source_type": "journal_article", "subfield": "oceanography",
         "level": "introductory", "pages": 18, "access": "library_licensed"},
        {"authors": "Cheung, J.", "year": 2014, "title": "Mixed Layer Dynamics", "venue": "Ocean Process Papers",
         "identifier": "10.5555/opp.2014.090", "source_type": "journal_article", "subfield": "oceanography",
         "level": "intermediate", "pages": 27, "access": "library_licensed"},
        {"authors": "Hallberg, K.; Osei, M.", "year": 2016, "title": "Eddy Heat Transport in the Southern Ocean",
         "venue": "Deep Sea Review", "identifier": "10.5555/DSR.2016.014", "source_type": "review_article",
         "subfield": "oceanography", "level": "intermediate", "pages": 32, "access": "open_access"},
        {"authors": "Adeyemi, R.", "year": 2021, "title": "Coastal Upwelling Observations", "venue": "Pacific Marine Survey",
         "identifier": "PMS-TR-0457", "source_type": "agency_report", "subfield": "oceanography",
         "level": "introductory", "pages": 24, "access": "paywalled"},
    ],
}


def _input_text(facts):
    lines = ["Memo: oceanography reading, 200-level, 2010 or later, max 40 pages."]
    for i, it in enumerate(facts["items"], 1):
        lines.append(f"{i}) {it['authors']} ({it['year']}). {it['title']}. {it['venue']}. ID {it['identifier']}.")
    return "\n".join(lines)


EXPECTED = ans.answer(FACTS)
CASE = {"input": _input_text(FACTS), "expected": EXPECTED}


class BibliographyCheckTests(unittest.TestCase):
    def test_expected_values(self):
        reasons = [e["reason"] for e in EXPECTED["entries"]]
        self.assertEqual(reasons, ["none", "too_old", "none", "duplicate", "not_accessible"])
        orders = [e["order"] for e in EXPECTED["entries"]]
        self.assertEqual(orders, [2, 0, 1, 0, 0])
        self.assertEqual(EXPECTED["total_pages"], 59)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(CASE["input"], json.dumps(EXPECTED)), [])

    def test_float_whole_number_ok(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["total_pages"] = 59.0
        self.assertEqual(check.check_grade(CASE, json.dumps(bad)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " x"))

    def test_fence_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"))

    def test_dropped_field_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad["entries"][0]["venue"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        del bad["total_pages"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_first_text_field_x_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][0]["authors"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][0]["year"] = "2016"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["included_count"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_char_change_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][2]["title"] = "Mixed Layer Dynamic"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["total_pages"] = 60
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_reason_or_order_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][3]["reason"] = "off_topic"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][0]["order"], bad["entries"][2]["order"] = 1, 2
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_reordered_entries_fail(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"].reverse()
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_runtime_inconsistency(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][1]["decision"] = "include"
        self.assertTrue(check.check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
