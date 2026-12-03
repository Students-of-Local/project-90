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
    "course_focus": "oceanography",
    "min_year": 2005,
    "weekly_page_limit": 120,
    "semester_weeks": 14,
    "items": [
        {"author": "Okafor", "title": "Coastal Upwelling Dynamics", "year": 2012, "pages": 38,
         "material_type": "journal_article", "subject": "oceanography"},
        {"author": "Lindqvist", "title": "Deep Water Formation", "year": 2001, "pages": 210,
         "material_type": "monograph", "subject": "oceanography"},
        {"author": "Brandt", "title": "Introduction to the Oceans", "year": 2019, "pages": 400,
         "material_type": "textbook", "subject": "oceanography"},
        {"author": "Delgado", "title": "Storm Track Shifts", "year": 2016, "pages": 60,
         "material_type": "technical_report", "subject": "atmospheric_science"},
        {"author": "Van Der Berg", "title": "Sea Ice Thickness Trends", "year": 2008, "pages": 95,
         "material_type": "technical_report", "subject": "oceanography"},
        {"author": "Okafor", "title": "coastal upwelling dynamics", "year": 2013, "pages": 38,
         "material_type": "journal_article", "subject": "oceanography"},
    ],
}


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": "course notes and candidate list", "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual([i["decision"] for i in e["items"]],
                         ["include", "skip_too_old", "skip_not_specialized", "skip_off_topic",
                          "include", "skip_duplicate"])
        self.assertEqual([i["week"] for i in e["items"]], [1, 0, 0, 0, 2, 0])
        self.assertEqual(e["weeks_needed"], 2)
        self.assertEqual(e["semester_fit"], "fits")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])

    def test_fence_ok(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["weeks_needed"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = json.loads(self.good)
        bad["items"][1]["decision"] = "skip_off_topic"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_title_case_changed_fails(self):
        bad = json.loads(self.good)
        bad["items"][5]["title"] = "Coastal Upwelling Dynamics"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = json.loads(self.good)
        bad["items"][0]["author"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(self.good)
        bad["included_count"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["items"][0]["rank"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_rank_swap_fails(self):
        bad = json.loads(self.good)
        bad["items"][0]["rank"] = 2
        bad["items"][4]["rank"] = 1
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_reordered_items_fail(self):
        bad = json.loads(self.good)
        bad["items"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_runtime_inconsistent(self):
        bad = json.loads(self.good)
        bad["included_count"] = 3
        self.assertTrue(check.check_runtime("x", json.dumps(bad)))

    def test_page_limit_equal_fits(self):
        facts = json.loads(json.dumps(FACTS))
        facts["weekly_page_limit"] = 133
        out = ans.answer(facts)
        self.assertEqual(out["weeks_needed"], 1)

    def test_too_long(self):
        facts = json.loads(json.dumps(FACTS))
        facts["semester_weeks"] = 1
        self.assertEqual(ans.answer(facts)["semester_fit"], "too_long")


if __name__ == "__main__":
    unittest.main()
