import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0685" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "student_id": "20417-B",
    "review_date": "2025-10-06",
    "follow_up_days": 30,
    "items": [
        {"field": "Home address", "requirement": "law", "file_entry": "412 Larkspur Lane",
         "file_entry_date": "2025-08-20", "source_type": "family_form",
         "source_value": "88 Harbor Street Apt 4", "source_date": "2025-09-30"},
        {"field": "Immunization record", "requirement": "law", "file_entry": "[blank]",
         "file_entry_date": "[blank]", "source_type": "official_document",
         "source_value": "Up to date", "source_date": "2025-09-15"},
        {"field": "Birth date", "requirement": "district_policy", "file_entry": "2015-03-12",
         "file_entry_date": "2025-08-20", "source_type": "official_document",
         "source_value": "2015-03-21", "source_date": "2025-08-01"},
        {"field": "Emergency contact phone", "requirement": "regulation", "file_entry": "[blank]",
         "file_entry_date": "[blank]", "source_type": "none", "source_value": "[none]",
         "source_date": "[none]"},
        {"field": "Allergy note", "requirement": "district_policy", "file_entry": "Peanuts",
         "file_entry_date": "2025-08-20", "source_type": "informal_note",
         "source_value": "also shellfish", "source_date": "2025-09-22"},
        {"field": "Bus number", "requirement": "optional", "file_entry": "[blank]",
         "file_entry_date": "[blank]", "source_type": "none", "source_value": "[none]",
         "source_date": "[none]"},
        {"field": "Guardian name", "requirement": "district_policy", "file_entry": "Priya Nair",
         "file_entry_date": "2025-08-20", "source_type": "family_form",
         "source_value": "priya nair", "source_date": "2025-09-10"},
    ],
    "requests": [
        {"request_label": "R-1 Transcript copy for Pinecrest Academy", "requester": "new_school",
         "consent": "no_consent"},
        {"request_label": "R-2 Progress report for Dana's aunt", "requester": "outside_party",
         "consent": "no_consent"},
    ],
}

INPUT = """STUDENT RECORDS REVIEW - Harbor View Elementary
Student ID: 20417-B    Review date: 2025-10-06
District policy: families have 30 days to return missing or disputed items.
1. Home address (required by state law)
   File: 412 Larkspur Lane, entered 2025-08-20
   Received: parent form dated 2025-09-30: 88 Harbor Street Apt 4
2. Immunization record (required by state law)
3. Birth date (district policy)
4. Emergency contact phone (administrative regulation)
5. Allergy note (district policy)
6. Bus number (optional)
7. Guardian name (district policy)
R-1 Transcript copy for Pinecrest Academy
R-2 Progress report for Dana's aunt
"""


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        acts = [i["action"] for i in self.expected["items"]]
        self.assertEqual(acts, ["update_entry", "add_entry", "correct_error", "request_missing",
                                "verify_before_change", "leave_blank", "no_change"])
        self.assertEqual(self.expected["follow_up_due"], "2025-11-05")
        self.assertEqual(self.expected["open_follow_ups"], 2)
        self.assertEqual([r["decision"] for r in self.expected["requests"]],
                         ["release_and_log", "deny"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_wrong_action_fails(self):
        bad = json.loads(self.good)
        bad["items"][0]["action"] = "correct_error"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_decision_fails(self):
        bad = json.loads(self.good)
        bad["requests"][1]["decision"] = "release"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_date_fails(self):
        bad = json.loads(self.good)
        bad["follow_up_due"] = "2025-11-06"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = json.loads(self.good)
        del bad["file_status"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = json.loads(self.good)
        bad["student_id"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = json.loads(self.good)
        bad["open_follow_ups"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["open_follow_ups"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_count_fails(self):
        bad = json.loads(self.good)
        bad["open_follow_ups"] = 3
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_char_change_fails(self):
        bad = self.good.replace("Home address", "Home addresz")
        self.assertTrue(check.check_grade(self.case, bad))

    def test_junk_and_empty_fail(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_dropped_item_fails(self):
        bad = json.loads(self.good)
        bad["items"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
