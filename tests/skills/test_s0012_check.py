import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0012" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "budget_lines": [
        {"category": "Food Cost", "budget": 12000, "spent_to_date": 9400},
        {"category": "Supplies", "budget": 2500, "spent_to_date": 2300},
        {"category": "Equipment Repair", "budget": 1000, "spent_to_date": 1150},
    ],
    "approvers": [{"name": "Maria Ortiz", "limit": 5000}, {"name": "Sam Lund", "limit": 500}],
    "transactions": [
        {"ref": "INV-101", "vendor": "Harbor Supply Co", "category": "Food Cost", "amount": 2100, "approved_by": "Maria Ortiz"},
        {"ref": "INV-102", "vendor": "Quick Fix LLC", "category": "Equipment Repair", "amount": 400, "approved_by": "Sam Lund"},
        {"ref": "INV-103", "vendor": "Delta Paper", "category": "Supplies", "amount": 150, "approved_by": "NONE"},
        {"ref": "INV-104", "vendor": "Linen Works", "category": "Laundry", "amount": 300, "approved_by": "Sam Lund"},
    ],
    "payroll_budget": 1800,
    "payroll": [
        {"employee": "Ann Cole", "hours_paid": 42.5, "scheduled_hours": 40, "gross_pay": 765},
        {"employee": "Ben Ruiz", "hours_paid": 30, "scheduled_hours": 32, "gross_pay": 480},
        {"employee": "Cy Day", "hours_paid": 38, "scheduled_hours": 36, "gross_pay": 570},
    ],
}

TEXT = (
    "Riverbend Grill month-end packet\nBudget: Food Cost 12,000.00 / 9,400.00; Supplies 2,500.00 / 2,300.00; "
    "Equipment Repair 1,000.00 / 1,150.00\nLimits: Maria Ortiz 5,000; Sam Lund 500\n"
    "INV-101 Harbor Supply Co Food Cost 2,100.00 Maria Ortiz\nINV-102 Quick Fix LLC Equipment Repair 400.00 Sam Lund\n"
    "INV-103 Delta Paper Supplies 150.00 NONE\nINV-104 Linen Works Laundry 300.00 Sam Lund\n"
    "Payroll budget 1,800.00: Ann Cole 42.5 40 765.00; Ben Ruiz 30 32 480.00; Cy Day 38 36 570.00"
)


def make_case():
    return {"input": TEXT, "expected": ans.answer(FACTS)}


class TestS0012(unittest.TestCase):
    def test_expected_values(self):
        exp = ans.answer(FACTS)
        self.assertEqual([b["status"] for b in exp["budget_lines"]], ["on_track", "near_limit", "over_budget"])
        self.assertEqual([t["decision"] for t in exp["transactions"]],
                         ["ok", "unbudgeted", "unauthorized", "unbudgeted"])
        self.assertEqual(exp["payroll_total"], 1815)
        self.assertEqual(exp["payroll_status"], "payroll_over")

    def test_valid_passes(self):
        case = make_case()
        self.assertEqual(check.check_grade(case, json.dumps(case["expected"])), [])
        fenced = "```json\n" + json.dumps(case["expected"]) + "\n```"
        self.assertEqual(check.check_grade(case, fenced), [])

    def test_whole_float_ok(self):
        case = make_case()
        out = copy.deepcopy(case["expected"])
        out["payroll_total"] = 1815.0
        self.assertEqual(check.check_grade(case, json.dumps(out)), [])

    def test_bad_outputs_fail(self):
        case = make_case()
        good = case["expected"]
        bads = []
        d = copy.deepcopy(good); del d["payroll_total"]; bads.append(json.dumps(d))
        d = copy.deepcopy(good); d["budget_lines"][0]["category"] = "x"; bads.append(json.dumps(d))
        d = copy.deepcopy(good); d["budget_lines"][0]["remaining"] = "2600"; bads.append(json.dumps(d))
        d = copy.deepcopy(good); d["budget_lines"][0]["remaining"] = 2601; bads.append(json.dumps(d))
        d = copy.deepcopy(good); d["transactions"][1]["decision"] = "ok"; bads.append(json.dumps(d))
        d = copy.deepcopy(good); d["payroll"][0]["excess_hours"] = 2.0; bads.append(json.dumps(d))
        d = copy.deepcopy(good); d["payroll_status"] = "payroll_within"; bads.append(json.dumps(d))
        d = copy.deepcopy(good); d["payroll_total"] = True; bads.append(json.dumps(d))
        bads.append(json.dumps(good) + " done")
        bads.append("")
        bads.append("{}")
        for bad in bads:
            self.assertTrue(check_grade_wrap(case, bad), bad[:80])

    def test_runtime_flags_inconsistent(self):
        case = make_case()
        d = copy.deepcopy(case["expected"])
        d["budget_lines"][2]["status"] = "on_track"
        self.assertTrue(check.check_runtime(case["input"], json.dumps(d)))


def check_grade_wrap(case, bad):
    return check.check_grade(case, bad)


if __name__ == "__main__":
    unittest.main()
