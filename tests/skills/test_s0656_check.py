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
    "course_code": "SOC 410",
    "min_year": 2012,
    "max_entries": 2,
    "sources": [
        {"author": "Okafor, N.", "title": "Housing Debt in Mid-Sized Cities", "year": 2019, "format": "book", "level": "specialized", "availability": "in_library"},
        {"author": "Baptiste, R.", "title": "Eviction Courts and Tenants", "year": 2016, "format": "journal_article", "level": "specialized", "availability": "in_library"},
        {"author": "Lindqvist, A.", "title": "Sociology Basics", "year": 2021, "format": "book", "level": "introductory", "availability": "in_library"},
        {"author": "Haddad, S.", "title": "Rent Stress Panel Study", "year": 2009, "format": "report", "level": "specialized", "availability": "in_library"},
        {"author": "Cole, J.", "title": "Rental Blog Roundup", "year": 2022, "format": "website", "level": "specialized", "availability": "in_library"},
        {"author": "Ibarra, P.", "title": "Tenant Union Records", "year": 2015, "format": "report", "level": "specialized", "availability": "not_held"},
        {"author": "Mensah, T.", "title": "Neighborhood Wealth Gaps", "year": 2018, "format": "journal_article", "level": "specialized", "availability": "in_library"},
    ],
}

INPUT = (
    "Course SOC 410 - outside reading list. Published 2012 or later. Maximum 2 readings.\n"
    "1. Okafor, N. | Housing Debt in Mid-Sized Cities | 2019 | book | specialized | in library\n"
    "2. Baptiste, R. | Eviction Courts and Tenants | 2016 | journal article | specialized | in library\n"
    "3. Lindqvist, A. | Sociology Basics | 2021 | book | introductory | in library\n"
    "4. Haddad, S. | Rent Stress Panel Study | 2009 | report | advanced | in library\n"
    "5. Cole, J. | Rental Blog Roundup | 2022 | website | specialized | available online\n"
    "6. Ibarra, P. | Tenant Union Records | 2015 | report | specialized | not held\n"
    "7. Mensah, T. | Neighborhood Wealth Gaps | 2018 | journal article | research-level | in library\n"
)

EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class TestS0656(unittest.TestCase):
    def test_expected_values(self):
        decs = [e["decision"] for e in EXPECTED["entries"]]
        self.assertEqual(decs, ["exclude_limit", "include", "exclude_level", "exclude_year",
                                "exclude_format", "exclude_unavailable", "include"])
        self.assertEqual([e["position"] for e in EXPECTED["entries"]], [0, 1, 0, 0, 0, 0, 2])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(EXPECTED)), [])

    def test_whole_float_position_ok(self):
        good = json.loads(json.dumps(EXPECTED))
        good["entries"][1]["position"] = 1.0
        self.assertEqual(check.check_grade(CASE, json.dumps(good)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " done"))

    def test_dropped_field_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad["course"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][0]["decision"] = "include"
        bad["entries"][0]["position"] = 3
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_position_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][1]["position"] = 2
        bad["entries"][6]["position"] = 1
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_position_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][1]["position"] = "1"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_text_changed_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][0]["title"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad2 = json.loads(json.dumps(EXPECTED))
        bad2["course"] = "SOC 411"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad2)))

    def test_dropped_entry_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"].pop()
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"))

    def test_runtime_alphabetical(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["entries"][1]["position"] = 2
        bad["entries"][6]["position"] = 1
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
