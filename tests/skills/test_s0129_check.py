import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0129" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS_1 = {
    "taxpayer_name": "Dana Whitfield",
    "filing_status": "head_of_household",
    "dependent_child_ages": [9, 4],
    "documents": [
        {"doc_type": "w2_wages", "issuer": "Brightwater Dental Group", "amount": 52000},
        {"doc_type": "business_income", "issuer": "Harbor Supply Co", "amount": 6200},
        {"doc_type": "business_expense", "issuer": "Corner Stationery", "amount": 900},
        {"doc_type": "interest_income", "issuer": "Lakeview Credit Union", "amount": 410},
        {"doc_type": "dividend_income", "issuer": "Northgate Brokerage", "amount": 1350},
        {"doc_type": "mortgage_interest", "issuer": "Summit Home Loans", "amount": 9800},
        {"doc_type": "property_tax", "issuer": "Marlow County", "amount": 4300},
        {"doc_type": "state_income_tax", "issuer": "State Revenue Dept", "amount": 3900},
        {"doc_type": "charitable_gift", "issuer": "Riverside Food Bank", "amount": 1500},
        {"doc_type": "childcare_expense", "issuer": "Little Oaks Learning", "amount": 4800},
    ],
}
FACTS_2 = {
    "taxpayer_name": "Omar Castellanos",
    "filing_status": "single",
    "dependent_child_ages": [],
    "documents": [
        {"doc_type": "w2_wages", "issuer": "Pinecrest Logistics", "amount": 71000},
        {"doc_type": "stock_sale", "issuer": "Eastfield Brokerage", "amount": 12400},
        {"doc_type": "tuition_paid", "issuer": "Calder Community College", "amount": 5200},
        {"doc_type": "rental_income", "issuer": "Unit 2B tenant", "amount": 14400},
        {"doc_type": "rental_expense", "issuer": "Reliable Plumbing", "amount": 3100},
        {"doc_type": "mortgage_interest", "issuer": "Summit Home Loans", "amount": 14000},
        {"doc_type": "property_tax", "issuer": "Marlow County", "amount": 8000},
        {"doc_type": "state_income_tax", "issuer": "State Revenue Dept", "amount": 5000},
        {"doc_type": "charitable_gift", "issuer": "Open Library Fund", "amount": 2000},
    ],
}


def make_case(facts):
    return {"input": "folder text", "expected": ans.answer(facts)}


class TestS0129(unittest.TestCase):
    def test_answers_match_worked_examples(self):
        self.assertEqual(
            ans.answer(FACTS_1),
            {
                "interest_and_dividends_total": 1760,
                "business_net_profit": 5300,
                "itemized_deductions_total": 19500,
                "forms_needed": ["Form 1040", "Form 2441", "Schedule 1", "Schedule 8812",
                                 "Schedule B", "Schedule C", "Schedule SE"],
            },
        )
        self.assertEqual(
            ans.answer(FACTS_2)["forms_needed"],
            ["Form 1040", "Form 8863", "Form 8949", "Schedule 1", "Schedule A",
             "Schedule D", "Schedule E"],
        )
        self.assertEqual(ans.answer(FACTS_2)["itemized_deductions_total"], 26000)

    def test_valid_passes(self):
        for facts in (FACTS_1, FACTS_2):
            case = make_case(facts)
            out = json.dumps(case["expected"])
            self.assertEqual(check.check_grade(case, out), [])
            self.assertEqual(check.check_runtime(case["input"], out), [])

    def test_whole_float_passes(self):
        case = make_case(FACTS_1)
        bad = dict(case["expected"])
        bad["business_net_profit"] = 5300.0
        self.assertEqual(check.check_grade(case, json.dumps(bad)), [])

    def test_bad_outputs_fail(self):
        case = make_case(FACTS_1)
        exp = case["expected"]
        bads = []
        for k in exp:
            d = dict(exp)
            del d[k]
            bads.append(json.dumps(d))
        d = dict(exp); d["business_net_profit"] = "5300"; bads.append(json.dumps(d))
        d = dict(exp); d["business_net_profit"] = 5301; bads.append(json.dumps(d))
        d = dict(exp); d["business_net_profit"] = 5300.4; bads.append(json.dumps(d))
        d = dict(exp); d["interest_and_dividends_total"] = True; bads.append(json.dumps(d))
        d = dict(exp); d["forms_needed"] = ["x"]; bads.append(json.dumps(d))
        d = dict(exp); d["forms_needed"] = exp["forms_needed"] + ["Schedule A"]; bads.append(json.dumps(d))
        d = dict(exp); d["forms_needed"] = list(reversed(exp["forms_needed"])); bads.append(json.dumps(d))
        d = dict(exp); d["forms_needed"] = exp["forms_needed"][:-1]; bads.append(json.dumps(d))
        d = dict(exp); d["extra"] = 1; bads.append(json.dumps(d))
        bads.append(json.dumps(exp) + " junk")
        bads.append("")
        bads.append("{}")
        for bad in bads:
            self.assertTrue(check.check_grade(case, bad), bad)

    def test_threshold_edges(self):
        facts = {
            "taxpayer_name": "Lena Okoro",
            "filing_status": "single",
            "dependent_child_ages": [17],
            "documents": [
                {"doc_type": "interest_income", "issuer": "Lakeview Credit Union", "amount": 1500},
                {"doc_type": "business_income", "issuer": "Harbor Supply Co", "amount": 1000},
                {"doc_type": "business_expense", "issuer": "Corner Stationery", "amount": 601},
                {"doc_type": "unemployment_comp", "issuer": "State Labor Dept", "amount": 900},
            ],
        }
        out = ans.answer(facts)
        self.assertEqual(out["forms_needed"], ["Form 1040", "Schedule 1", "Schedule C"])
        self.assertEqual(out["business_net_profit"], 399)


if __name__ == "__main__":
    unittest.main()
