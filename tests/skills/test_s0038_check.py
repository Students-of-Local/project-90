import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0038" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0038_" + name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANS = _load("answer")

SINGLE = [{"over": 0, "base": 0, "rate_pct": 0}, {"over": 600, "base": 0, "rate_pct": 10},
          {"over": 1500, "base": 90, "rate_pct": 12}, {"over": 3000, "base": 270, "rate_pct": 22}]
MARRIED = [{"over": 0, "base": 0, "rate_pct": 0}, {"over": 1000, "base": 0, "rate_pct": 10},
           {"over": 2500, "base": 150, "rate_pct": 12}, {"over": 4500, "base": 390, "rate_pct": 22}]

F1 = {"employee_name": "Marisol Quenby", "filing_status": "single", "regular_pay": 2400.00,
      "overtime_pay": 150.00, "retirement_type": "traditional", "retirement_pct": 5,
      "health_premium": 120.00, "state_rate_pct": 3, "ytd_ss_wages": 12000.00,
      "ss_wage_base": 168600.00, "garnishment": 75.00, "union_dues": 25.00,
      "single_brackets": SINGLE, "married_brackets": MARRIED}
F2 = {"employee_name": "Tavian Brooks", "filing_status": "married", "regular_pay": 3000.00,
      "overtime_pay": 0, "retirement_type": "roth", "retirement_pct": 10,
      "health_premium": 100.00, "state_rate_pct": 4, "ytd_ss_wages": 167000.00,
      "ss_wage_base": 168600.00, "garnishment": 0, "union_dues": 0,
      "single_brackets": SINGLE, "married_brackets": MARRIED}
F3 = dict(F2, ytd_ss_wages=170000.00, filing_status="single", retirement_type="traditional")


def make_case(facts):
    return {"input": "Register for " + facts["employee_name"], "expected": ANS.answer(facts)}


class TestS0038(unittest.TestCase):
    def test_answer_values(self):
        a = ANS.answer(F1)
        self.assertEqual(a["net_pay"], 1761.22)
        self.assertEqual(a["state_withholding"], 69.08)
        self.assertEqual(a["medicare"], 35.24)
        self.assertEqual(a["federal_deposit"], 558.10)
        b = ANS.answer(F2)
        self.assertEqual(b["social_security_status"], "partial")
        self.assertEqual(b["social_security"], 99.20)
        self.assertEqual(b["net_pay"], 2144.75)
        self.assertEqual(b["federal_deposit"], 480.50)
        c = ANS.answer(F3)
        self.assertEqual(c["social_security_status"], "none")
        self.assertEqual(c["social_security"], 0.0)

    def test_valid_pass(self):
        for f in (F1, F2, F3):
            case = make_case(f)
            self.assertEqual(CHECK.check_grade(case, json.dumps(case["expected"])), [])
            self.assertEqual(CHECK.check_runtime(case["input"], json.dumps(case["expected"])), [])

    def test_scratch_and_fence_pass(self):
        case = make_case(F1)
        text = "W1 gross = 2550.00" + chr(10) + "W2 deferral = 127.50" + chr(10) + json.dumps(case["expected"], indent=1)
        self.assertEqual(CHECK.check_grade(case, text), [])
        fenced = "```json" + chr(10) + json.dumps(case["expected"]) + chr(10) + "```"
        self.assertEqual(CHECK.check_grade(case, fenced), [])

    def test_bad_outputs_fail(self):
        case = make_case(F1)
        good = dict(case["expected"])
        bads = []
        dropped = dict(good)
        del dropped["net_pay"]
        bads.append(json.dumps(dropped))
        x = dict(good)
        x["employee_name"] = "x"
        bads.append(json.dumps(x))
        t = dict(good)
        t["net_pay"] = "1761.22"
        bads.append(json.dumps(t))
        b = dict(good)
        b["gross_pay"] = True
        bads.append(json.dumps(b))
        w = dict(good)
        w["federal_withholding"] = 186.31
        bads.append(json.dumps(w))
        s = dict(good)
        s["social_security_status"] = "partial"
        bads.append(json.dumps(s))
        e = dict(good)
        e["surprise"] = 1
        bads.append(json.dumps(e))
        bads.append(json.dumps(good) + " extra")
        bads.append(json.dumps(good) + chr(10) + "done")
        bads.append("")
        bads.append("no json here")
        for bad in bads:
            self.assertTrue(CHECK.check_grade(case, bad), bad)

    def test_consistent_but_wrong_fails_grade(self):
        case = make_case(F1)
        g = dict(case["expected"])
        g["federal_withholding"] = 190.30
        g["total_deductions"] = round(g["total_deductions"] + 4.0, 2)
        g["net_pay"] = round(g["gross_pay"] - g["total_deductions"], 2)
        g["federal_deposit"] = round(g["federal_deposit"] + 4.0, 2)
        self.assertEqual(CHECK.check_runtime(case["input"], json.dumps(g)), [])
        self.assertTrue(CHECK.check_grade(case, json.dumps(g)))

    def test_runtime_fix_lines(self):
        case = make_case(F1)
        g = dict(case["expected"])
        g["net_pay"] = 1000.0
        fixes = CHECK.check_runtime(case["input"], json.dumps(g))
        self.assertTrue(fixes and fixes[0].startswith("FIX:"))


if __name__ == "__main__":
    unittest.main()
