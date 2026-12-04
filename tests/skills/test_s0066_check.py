import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0066" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "fund_name": "Harbor Ridge Capital Fund LP",
    "document_type": "offering_memorandum",
    "management_fee_pct": 2.0,
    "sections": [
        {"heading": "Investment Strategy", "section_type": "other"},
        {"heading": "Risk Factors", "section_type": "risk_factors"},
        {"heading": "Fees and Expenses", "section_type": "fees_and_expenses"},
        {"heading": "Redemption Terms", "section_type": "redemption_terms"},
    ],
    "fee_statements": [{"ref": "Page 2", "stated_fee_pct": 1.5}, {"ref": "Page 9", "stated_fee_pct": 2.0}],
    "performance_claims": [
        {"ref": "Slide 3", "basis": "gross_of_fees", "period_months": 18, "disclaimer": "present"},
        {"ref": "Slide 5", "basis": "net_of_fees", "period_months": 6, "disclaimer": "present"},
        {"ref": "Slide 6", "basis": "net_of_fees", "period_months": 24, "disclaimer": "absent"},
        {"ref": "Slide 7", "basis": "net_of_fees", "period_months": 12, "disclaimer": "present"},
    ],
    "statements": [
        {"ref": "Para 4.1", "kind": "guarantee", "caveat": "without_caveat"},
        {"ref": "Para 4.2", "kind": "projection", "caveat": "with_caveat"},
        {"ref": "Para 4.3", "kind": "testimonial", "caveat": "without_caveat"},
        {"ref": "Para 4.4", "kind": "projection", "caveat": "without_caveat"},
    ],
}
TEXT = chr(10).join([
    "Harbor Ridge Capital Fund LP - Private Placement Memorandum",
    "Fee schedule: management fee 2% per year.",
    "Contents: Investment Strategy; Risk Factors; Fees and Expenses; Redemption Terms",
    "Page 2 annual fee 1.5%. Page 9 annual fee 2%.",
    "Slide 3 Slide 5 Slide 6 Slide 7",
    "Para 4.1 Para 4.2 Para 4.3 Para 4.4",
])


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": TEXT, "expected": self.exp}
        self.good = json.dumps(self.exp)

    def test_expected_values(self):
        self.assertEqual(self.exp["missing_sections"], ["conflicts_of_interest"])
        self.assertEqual([x["action"] for x in self.exp["fee_findings"]], ["ok", "correct_fee"][::-1])
        self.assertEqual([x["action"] for x in self.exp["performance_findings"]],
                         ["add_net_figure", "extend_period", "add_disclaimer", "ok"])
        self.assertEqual([x["action"] for x in self.exp["statement_findings"]],
                         ["remove", "ok", "add_disclosure", "add_caution"])
        self.assertEqual(self.exp["issue_count"], 8)
        self.assertEqual(self.exp["overall"], "revise")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(TEXT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json" + chr(10) + self.good + chr(10) + "```"), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " junk"))

    def test_dropped_field(self):
        bad = dict(self.exp)
        del bad["overall"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x(self):
        bad = dict(self.exp)
        bad["fund_name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_type(self):
        bad = dict(self.exp)
        bad["issue_count"] = "8"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad["issue_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char(self):
        bad = json.loads(self.good)
        bad["fund_name"] = "Harbor Ridge Capital Fund LQ"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_action(self):
        bad = json.loads(self.good)
        bad["performance_findings"][3]["action"] = "add_disclaimer"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_count(self):
        bad = json.loads(self.good)
        bad["issue_count"] = 3
        self.assertTrue(check.check_runtime(TEXT, json.dumps(bad)))

    def test_approve_case(self):
        facts = {
            "fund_name": "Quillon Income Fund", "document_type": "marketing_material",
            "management_fee_pct": 1.25,
            "sections": [{"heading": "Risk Factors", "section_type": "risk_factors"}],
            "fee_statements": [{"ref": "Panel 2", "stated_fee_pct": 1.25}],
            "performance_claims": [],
            "statements": [{"ref": "Panel 4", "kind": "risk_disclosure", "caveat": "without_caveat"}],
        }
        exp = ans.answer(facts)
        self.assertEqual(exp["overall"], "approve")
        self.assertEqual(exp["issue_count"], 0)
        case = {"input": "Quillon Income Fund Panel 2 Panel 4", "expected": exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])


if __name__ == "__main__":
    unittest.main()
