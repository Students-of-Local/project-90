import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0315" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANS = _load("answer")

FACTS = {
    "project_name": "Harbor Supply Co Portal Upgrade",
    "submission_date": "2025-03-14",
    "min_pass_rate_percent": 95,
    "max_major_defects": 2,
    "deliverables": [
        {"name": "Data Migration Plan", "due_date": "2025-03-10", "critical_open": 0, "major_open": 1,
         "tests_passed": 190, "tests_total": 200, "signoff": "signed"},
        {"name": "User Guide", "due_date": "2025-03-14", "critical_open": 1, "major_open": 0,
         "tests_passed": 50, "tests_total": 50, "signoff": "pending"},
        {"name": "Load Test Report", "due_date": "2025-02-27", "critical_open": 0, "major_open": 3,
         "tests_passed": 88, "tests_total": 120, "signoff": "rejected"},
    ],
}

INPUT = (
    "PROJECT: Harbor Supply Co Portal Upgrade\n"
    "Quality standard QS-4: critical defects open must be 0; major defects open at most 2; "
    "test pass rate at least 95%; sponsor sign-off required.\n"
    "Planned submission date: 2025-03-14\n"
    "D1 | Data Migration Plan | due 2025-03-10 | critical 0 | major 1 | tests 190/200 | Signed off\n"
    "D2 | User Guide | due 2025-03-14 | critical 1 | major 0 | tests 50/50 | Sign-off pending\n"
    "D3 | Load Test Report | due 2025-02-27 | critical 0 | major 3 | tests 88/120 | Sign-off rejected\n"
)


class S0315Test(unittest.TestCase):
    def setUp(self):
        self.expected = ANS.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        r = self.expected
        self.assertEqual(r["results"][0]["decision"], "submit")
        self.assertEqual(r["results"][0]["pass_rate_percent"], 95.0)
        self.assertEqual(r["results"][0]["days_late"], 4)
        self.assertEqual(r["results"][1]["failed_checks"], ["critical_defects", "signoff"])
        self.assertEqual(r["results"][1]["timing"], "on_time")
        self.assertEqual(r["results"][2]["failed_checks"], ["major_defects", "pass_rate", "signoff"])
        self.assertEqual(r["results"][2]["pass_rate_percent"], 73.3)
        self.assertEqual(r["results"][2]["days_late"], 15)
        self.assertEqual(r["batch_status"], "partial")

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, self.good), [])
        self.assertEqual(CHECK.check_runtime(INPUT, self.good), [])

    def test_integer_valued_rate_accepted(self):
        e = copy.deepcopy(self.expected)
        e["results"][0]["pass_rate_percent"] = 95
        self.assertEqual(CHECK.check_grade(self.case, json.dumps(e)), [])

    def test_empty(self):
        self.assertTrue(CHECK.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(CHECK.check_grade(self.case, self.good + " extra"))

    def test_fenced(self):
        self.assertTrue(CHECK.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_dropped_field(self):
        e = copy.deepcopy(self.expected)
        del e["batch_status"]
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(e)))
        e = copy.deepcopy(self.expected)
        del e["results"][0]["days_late"]
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(e)))

    def test_first_text_x(self):
        e = copy.deepcopy(self.expected)
        e["project"] = "x"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(e)))

    def test_type_changes(self):
        e = copy.deepcopy(self.expected)
        e["submitted_count"] = "1"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(e)))
        e = copy.deepcopy(self.expected)
        e["results"][0]["pass_rate_percent"] = "95.0"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(e)))
        e = copy.deepcopy(self.expected)
        e["held_count"] = True
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(e)))

    def test_one_char_change(self):
        e = copy.deepcopy(self.expected)
        e["results"][2]["pass_rate_percent"] = 73.2
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(e)))
        e = copy.deepcopy(self.expected)
        e["results"][1]["name"] = "User Guid"
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(e)))

    def test_wrong_decision_consistent_counts(self):
        e = copy.deepcopy(self.expected)
        e["results"][1]["decision"] = "submit"
        e["results"][1]["failed_checks"] = []
        e["submitted_count"] = 2
        e["held_count"] = 1
        self.assertTrue(CHECK.check_grade(self.case, json.dumps(e)))

    def test_runtime_consistency(self):
        e = copy.deepcopy(self.expected)
        e["results"][0]["timing"] = "on_time"
        self.assertTrue(CHECK.check_runtime(INPUT, json.dumps(e)))
        e = copy.deepcopy(self.expected)
        e["results"][2]["failed_checks"] = ["signoff", "pass_rate"]
        self.assertTrue(CHECK.check_runtime(INPUT, json.dumps(e)))

    def test_boundaries_in_answer(self):
        facts = copy.deepcopy(FACTS)
        facts["deliverables"] = [
            {"name": "Edge", "due_date": "2025-03-14", "critical_open": 0, "major_open": 2,
             "tests_passed": 949, "tests_total": 1000, "signoff": "signed"}]
        r = ANS.answer(facts)
        self.assertEqual(r["results"][0]["failed_checks"], ["pass_rate"])
        self.assertEqual(r["batch_status"], "none_submitted")


if __name__ == "__main__":
    unittest.main()
