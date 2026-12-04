import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0012" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0012_" + name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

FACTS = {
    "budget_lines": [
        {"category": "food", "budget": 9000, "spent_before": 3200},
        {"category": "cleaning", "budget": 600, "spent_before": 150},
        {"category": "utilities", "budget": 1200, "spent_before": 900},
    ],
    "approvers": [{"name": "Dana Ruiz", "limit": 2500}, {"name": "Lee Chao", "limit": 500}],
    "transactions": [
        {"ref": "INV-101", "category": "food", "amount": 1800, "approver": "Dana Ruiz"},
        {"ref": "INV-102", "category": "cleaning", "amount": 480, "approver": "Lee Chao"},
        {"ref": "INV-103", "category": "utilities", "amount": 350, "approver": "Lee Chao"},
        {"ref": "INV-104", "category": "marketing", "amount": 220, "approver": "Dana Ruiz"},
        {"ref": "INV-105", "category": "food", "amount": 3100, "approver": "None"},
    ],
    "overtime_after_hours": 40,
    "overtime_multiplier": 1.5,
    "payroll_budget": 2000,
    "payroll": [
        {"employee": "Ana Torres", "hours": 44, "rate": 15, "paid": 690},
        {"employee": "Ben Okafor", "hours": 38, "rate": 14.5, "paid": 560},
    ],
}

INPUT = (
    "Harbor Grill weekly packet. INV-101 INV-102 INV-103 INV-104 INV-105. "
    "Ana Torres 44 15.00 690.00. Ben Okafor 38 14.50 560.00."
)


class TestS0012(unittest.TestCase):
    def setUp(self):
        self.expected = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def test_answer_values(self):
        decs = [t["decision"] for t in self.expected["transactions"]]
        self.assertEqual(decs, ["ok", "over_budget", "over_budget", "unbudgeted", "unauthorized"])
        food = self.expected["budget_lines"][0]
        self.assertAlmostEqual(food["total_spent"], 8100.0)
        self.assertAlmostEqual(self.expected["budget_lines"][1]["remaining"], -30.0)
        self.assertEqual([p["status"] for p in self.expected["payroll"]], ["correct", "overpaid"])
        self.assertAlmostEqual(self.expected["payroll_total_paid"], 1250.0)
        self.assertEqual(self.expected["payroll_status"], "within_budget")

    def test_valid_passes(self):
        out = json.dumps(self.expected)
        self.assertEqual(check.check_grade(self.case, out), [])

    def test_fenced_valid_passes(self):
        out = "```json" + chr(10) + json.dumps(self.expected) + chr(10) + "```"
        self.assertEqual(check.check_grade(self.case, out), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, json.dumps(self.expected) + " done"))

    def test_wrong_decision_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["transactions"][0]["decision"] = "unauthorized"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad["payroll_status"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_field_x_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["transactions"][0]["ref"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_number_as_string_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["payroll_total_paid"] = "1250.0"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_small_number_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["budget_lines"][0]["total_spent"] = 8100.01
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["note"] = "ok"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_runtime_status_consistency(self):
        bad = copy.deepcopy(self.expected)
        bad["budget_lines"][1]["status"] = "within_budget"
        fixes = check.check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(any("over_budget" in f for f in fixes))

    def test_runtime_ref_copy(self):
        bad = copy.deepcopy(self.expected)
        bad["transactions"][0]["ref"] = "inv-101"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
