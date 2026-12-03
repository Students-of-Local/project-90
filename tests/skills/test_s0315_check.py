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


check = _load("check")
ans = _load("answer")

FACTS = {
    "project_name": "Harbor Supply Co Portal Upgrade",
    "recipient": "Harbor Supply Co PMO",
    "min_pass_rate_percent": 95,
    "max_major_defects": 2,
    "deliverables": [
        {"name": "Data Migration Scripts", "tests_run": 200, "tests_passed": 192, "critical_defects": 0, "major_defects": 1, "signoff": "approved", "documentation": "complete"},
        {"name": "User Guide", "tests_run": 40, "tests_passed": 40, "critical_defects": 0, "major_defects": 0, "signoff": "pending", "documentation": "complete"},
        {"name": "API Gateway Build", "tests_run": 150, "tests_passed": 135, "critical_defects": 0, "major_defects": 0, "signoff": "approved", "documentation": "complete"},
        {"name": "Reporting Module", "tests_run": 80, "tests_passed": 80, "critical_defects": 1, "major_defects": 0, "signoff": "approved", "documentation": "complete"},
        {"name": "Exact Edge", "tests_run": 20, "tests_passed": 19, "critical_defects": 0, "major_defects": 2, "signoff": "approved", "documentation": "complete"},
        {"name": "Runbook", "tests_run": 10, "tests_passed": 10, "critical_defects": 0, "major_defects": 3, "signoff": "approved", "documentation": "complete"},
        {"name": "Training Deck", "tests_run": 10, "tests_passed": 10, "critical_defects": 0, "major_defects": 0, "signoff": "approved", "documentation": "incomplete"},
    ],
}

INPUT = (
    "Project: Harbor Supply Co Portal Upgrade\nSubmit to: Harbor Supply Co PMO\n"
    "Data Migration Scripts / User Guide / API Gateway Build / Reporting Module / "
    "Exact Edge / Runbook / Training Deck"
)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        reasons = [r["reason"] for r in self.expected["deliverables"]]
        self.assertEqual(reasons, ["meets_standards", "signoff_not_approved", "pass_rate_below_minimum", "critical_defects_open", "meets_standards", "major_defects_over_limit", "documentation_incomplete"])
        self.assertEqual(self.expected["package_status"], "submit_partial")
        self.assertEqual(self.expected["submitted_count"], 2)
        self.assertEqual(self.expected["held_count"], 5)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty_and_junk(self):
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, self.good + " done"))
        self.assertTrue(check.check_grade(self.case, "not json"))

    def test_dropped_field(self):
        bad = dict(self.expected)
        del bad["package_status"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_decision(self):
        bad = json.loads(self.good)
        bad["deliverables"][1]["decision"] = "submit"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_reason_consistent(self):
        bad = json.loads(self.good)
        bad["deliverables"][1]["reason"] = "critical_defects_open"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change(self):
        bad = json.loads(self.good)
        bad["submitted_count"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["submitted_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_changes(self):
        bad = json.loads(self.good)
        bad["project_name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["recipient"] = "Harbor Supply Co PMO."
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_order_and_missing_rows(self):
        bad = json.loads(self.good)
        bad["deliverables"].reverse()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(self.good)
        bad["deliverables"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_status_inconsistent_runtime(self):
        bad = json.loads(self.good)
        bad["package_status"] = "submit_all"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_all_held_and_all_submit(self):
        facts = {
            "project_name": "Quillon Billing Rollout",
            "recipient": "Quillon Steering Committee",
            "min_pass_rate_percent": 92.5,
            "max_major_defects": 3,
            "deliverables": [
                {"name": "Billing Engine v2", "tests_run": 400, "tests_passed": 370, "critical_defects": 0, "major_defects": 3, "signoff": "approved", "documentation": "complete"}
            ],
        }
        out = ans.answer(facts)
        self.assertEqual(out["package_status"], "submit_all")
        facts["deliverables"][0]["signoff"] = "rejected"
        out = ans.answer(facts)
        self.assertEqual(out["package_status"], "hold_all")
        case = {"input": "Project: Quillon Billing Rollout Submit to: Quillon Steering Committee Billing Engine v2", "expected": out}
        self.assertEqual(check.check_grade(case, json.dumps(out)), [])


if __name__ == "__main__":
    unittest.main()
