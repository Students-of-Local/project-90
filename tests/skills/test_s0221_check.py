import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0221" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = (
    "AUDIT TESTING SCHEDULE\nClient: Harbor Supply Co\nPeriod: year ended 31 December 2025\n"
    "Area: accounts payable disbursement testing\nPerformance materiality: $5,000\n"
    "Ref | Recorded | Per source | Auditor note\n"
    "AP-101 | 12,400 | 12,400 | Cleared without exception\n"
    "AP-102 | 8,900 | 8,200 | Amount differs from source\n"
    "AP-103 | 6,150 | 0 | No supporting document\n"
    "AP-104 | 3,000 | 3,000 | Approval missing\n"
    "AP-105 | 4,250 | 4,950 | Amount differs from source\n"
)
FACTS = {
    "client": "Harbor Supply Co",
    "period": "year ended 31 December 2025",
    "area": "accounts_payable",
    "materiality": 5000,
    "items": [
        {"ref": "AP-101", "recorded": 12400, "audited": 12400, "condition": "none"},
        {"ref": "AP-102", "recorded": 8900, "audited": 8200, "condition": "amount_mismatch"},
        {"ref": "AP-103", "recorded": 6150, "audited": 0, "condition": "no_support"},
        {"ref": "AP-104", "recorded": 3000, "audited": 3000, "condition": "no_approval"},
        {"ref": "AP-105", "recorded": 4250, "audited": 4950, "condition": "amount_mismatch"},
    ],
}


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}
        self.good = json.dumps(self.exp)

    def test_expected_values(self):
        e = self.exp
        self.assertEqual(e["exception_count"], 4)
        self.assertEqual(e["exception_rate_pct"], 80.0)
        self.assertEqual(e["total_overstatement"], 6850)
        self.assertEqual(e["total_understatement"], 700)
        self.assertEqual(e["conclusion"], "misstatement_material")
        self.assertEqual(e["item_results"][3]["significance"], "minor")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_grade(self.case, "  " + self.good + "\n"), [])

    def test_empty_and_junk(self):
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.exp)
        del bad["conclusion"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_text_changed(self):
        bad = copy.deepcopy(self.exp)
        bad["client"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.exp)
        bad["item_results"][0]["ref"] = "AP-10" + "9"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_changed(self):
        bad = copy.deepcopy(self.exp)
        bad["items_tested"] = "5"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.exp)
        bad["exception_rate_pct"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_numbers(self):
        bad = copy.deepcopy(self.exp)
        bad["total_overstatement"] = 6851
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.exp)
        bad["exception_rate_pct"] = 79.9
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_item_fields(self):
        bad = copy.deepcopy(self.exp)
        bad["item_results"][2]["significance"] = "notable"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.exp)
        bad["item_results"][1]["direction"] = "understated"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.exp)
        bad["item_results"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_no_exceptions_case(self):
        facts = {
            "client": "Delta Mills Ltd", "period": "FY2024", "area": "payroll", "materiality": 20000,
            "items": [{"ref": "PR-1", "recorded": 100, "audited": 100, "condition": "none"}],
        }
        exp = ans.answer(facts)
        self.assertEqual(exp["conclusion"], "no_exceptions")
        case = {"input": "Client: Delta Mills Ltd Period: FY2024 payroll materiality 20,000 PR-1", "expected": exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])


if __name__ == "__main__":
    unittest.main()
