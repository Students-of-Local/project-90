import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0218" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "project_name": "Harbor Supply Co Portal Upgrade",
    "report_date": "2026-03-10",
    "items": [
        {"item_type": "milestone", "name": "Kickoff complete", "due_date": "2026-01-15", "finished_date": "2026-01-15", "percent_complete": 100},
        {"item_type": "deliverable", "name": "Requirements Document", "due_date": "2026-02-20", "finished_date": "2026-02-27", "percent_complete": 100},
        {"item_type": "milestone", "name": "Vendor contract signed", "due_date": "2026-02-27", "finished_date": "none", "percent_complete": 60},
        {"item_type": "deliverable", "name": "Test Plan", "due_date": "2026-03-14", "finished_date": "none", "percent_complete": 30},
        {"item_type": "milestone", "name": "Design review", "due_date": "2026-03-16", "finished_date": "none", "percent_complete": 80},
        {"item_type": "deliverable", "name": "User Training Guide", "due_date": "2026-04-30", "finished_date": "none", "percent_complete": 10},
    ],
}

TEXT = """Harbor Supply Co Portal Upgrade - Milestone & Deliverable Tracker
Report date: 2026-03-10
Type | Item | Owner | Due | Finished | % Done
Milestone | Kickoff complete | R. Vale | 2026-01-15 | 2026-01-15 | 100%
Deliverable | Requirements Document | T. Okoro | 2026-02-20 | 2026-02-27 | 100%
Milestone | Vendor contract signed | R. Vale | 2026-02-27 | - | 60%
Deliverable | Test Plan | M. Lind | 2026-03-14 | - | 30%
Milestone | Design review | T. Okoro | 2026-03-16 | - | 80%
Deliverable | User Training Guide | M. Lind | 2026-04-30 | - | 10%
"""

EXPECTED = ans.answer(FACTS)
CASE = {"input": TEXT, "expected": EXPECTED}


class S0218Test(unittest.TestCase):
    def test_answer_values(self):
        st = [i["status"] for i in EXPECTED["items"]]
        self.assertEqual(st, ["done_on_time", "done_late", "overdue", "at_risk", "due_soon", "upcoming"])
        self.assertEqual([i["days_late"] for i in EXPECTED["items"]], [0, 7, 11, 0, 0, 0])
        self.assertEqual(EXPECTED["overall"], "amber")

    def test_cross_year(self):
        facts = {
            "project_name": "Northgate Clinic Intake System",
            "report_date": "2026-12-28",
            "items": [
                {"item_type": "milestone", "name": "Security audit passed", "due_date": "2026-12-20", "finished_date": "none", "percent_complete": 40},
                {"item_type": "milestone", "name": "Go-live readiness", "due_date": "2027-01-03", "finished_date": "none", "percent_complete": 70},
            ],
        }
        out = ans.answer(facts)
        self.assertEqual(out["items"][0]["days_late"], 8)
        self.assertEqual(out["items"][1]["status"], "due_soon")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_runtime(TEXT, json.dumps(EXPECTED)), [])

    def test_float_whole_ok(self):
        out = copy.deepcopy(EXPECTED)
        out["items"][1]["days_late"] = 7.0
        self.assertEqual(check.check_grade(CASE, json.dumps(out)), [])

    def test_wrong_status_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["items"][4]["status"] = "upcoming"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_days_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["items"][2]["days_late"] = 10
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(EXPECTED)
        del bad["overall"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_text_x_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["project"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad["items"][0]["name"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["overdue_count"] = "1"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad["items"][1]["days_late"] = "7"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad["overdue_count"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_char_change_fails(self):
        bad = copy.deepcopy(EXPECTED)
        bad["items"][3]["name"] = "Test Plan2"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = copy.deepcopy(EXPECTED)
        bad["items"][0]["name"] = "kickoff complete"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " junk"))
        self.assertTrue(check.check_grade(CASE, ""))
        self.assertTrue(check.check_grade(CASE, "{}"))

    def test_runtime_consistency_fixes(self):
        bad = copy.deepcopy(EXPECTED)
        bad["overdue_count"] = 3
        fixes = check.check_runtime(TEXT, json.dumps(bad))
        self.assertTrue(any(f.startswith("FIX:") for f in fixes))
        bad = copy.deepcopy(EXPECTED)
        bad["items"][1]["days_late"] = 0
        self.assertTrue(check.check_runtime(TEXT, json.dumps(bad)))

    def test_reordered_items_fail(self):
        bad = copy.deepcopy(EXPECTED)
        bad["items"][0], bad["items"][1] = bad["items"][1], bad["items"][0]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
