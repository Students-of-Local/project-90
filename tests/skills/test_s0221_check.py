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

FACTS = {
    "client": "Harbor Supply Co",
    "period_end": "December 31, 2024",
    "materiality": 50000.0,
    "trivial_threshold": 2500.0,
    "accounts": [
        {"ref": "C-1", "account": "Cash", "book_balance": 120400.0, "audited_balance": 120400.0, "cause": "no_cause_noted"},
        {"ref": "D-2", "account": "Accounts Receivable", "book_balance": 312750.0, "audited_balance": 305250.0, "cause": "cutoff_error"},
        {"ref": "K-1", "account": "Accounts Payable", "book_balance": 88200.0, "audited_balance": 142200.0, "cause": "unrecorded_item"},
        {"ref": "G-4", "account": "Prepaid Insurance", "book_balance": 9800.0, "audited_balance": 8300.0, "cause": "valuation_error"},
    ],
}

INPUT = (
    "AUDIT WORKPAPER SUMMARY\nClient: Harbor Supply Co\nPeriod ended: December 31, 2024\n"
    "Overall materiality: $50,000.00\nClearly trivial threshold: $2,500.00\n\n"
    "Ref | Account | Per books | Per audit | Note\n"
    "C-1 | Cash | 120,400.00 | 120,400.00 | agreed to support\n"
    "D-2 | Accounts Receivable | 312,750.00 | 305,250.00 | cutoff\n"
    "K-1 | Accounts Payable | 88,200.00 | 142,200.00 | unrecorded invoices\n"
    "G-4 | Prepaid Insurance | 9,800.00 | 8,300.00 | valuation\n"
)


class TestS0221(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        self.assertEqual(self.expected["conclusion"], "adjustment_required")
        self.assertEqual(self.expected["net_misstatement"], -45000.0)
        self.assertEqual(self.expected["total_absolute_misstatement"], 63000.0)
        self.assertEqual(self.expected["findings"][2]["severity"], "material")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " extra"))

    def test_fenced(self):
        self.assertTrue(check.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.expected)
        del bad["conclusion"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x(self):
        bad = copy.deepcopy(self.expected)
        bad["client"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_number_as_string(self):
        bad = copy.deepcopy(self.expected)
        bad["net_misstatement"] = "-45000.0"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_sign_difference(self):
        bad = copy.deepcopy(self.expected)
        bad["findings"][1]["difference"] = -7500.0
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_severity_consistent_rec(self):
        bad = copy.deepcopy(self.expected)
        bad["findings"][1]["severity"] = "trivial"
        bad["findings"][1]["recommendation"] = "log_only"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_cause(self):
        bad = copy.deepcopy(self.expected)
        bad["findings"][3]["cause"] = "cutoff_error"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_dropped_row(self):
        bad = copy.deepcopy(self.expected)
        bad["findings"] = bad["findings"][1:]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_number(self):
        bad = copy.deepcopy(self.expected)
        bad["total_absolute_misstatement"] = 63000.01
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_runtime_does_not_leak(self):
        bad = copy.deepcopy(self.expected)
        bad["conclusion"] = "no_exceptions"
        lines = check.check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(lines)
        for line in lines:
            self.assertNotIn("adjustment_required\"", line)

    def test_no_exceptions_case(self):
        facts = {
            "client": "Linden Parts Inc", "period_end": "June 30, 2025",
            "materiality": 1000.0, "trivial_threshold": 50.0,
            "accounts": [{"ref": "A-1", "account": "Cash", "book_balance": 10.5,
                          "audited_balance": 10.5, "cause": "no_cause_noted"}],
        }
        exp = ans.answer(facts)
        self.assertEqual(exp["conclusion"], "no_exceptions")
        text = "Client: Linden Parts Inc\nPeriod ended: June 30, 2025\nA-1 | Cash | 10.50 | 10.50"
        self.assertEqual(check.check_grade({"input": text, "expected": exp}, json.dumps(exp)), [])


if __name__ == "__main__":
    unittest.main()
