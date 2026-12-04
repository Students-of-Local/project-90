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


CHECK = _load("check")
ANS = _load("answer")

INPUT = """AUDIT WORKPAPER PACKET - Harbor Supply Co
Period: Year ended 31 December 2025 | Report date: 2026-02-14
Overall materiality: $40,000

F1 | AP-03 | Accounts Payable
Condition: Invoices paid without three-way match
Criteria: Procurement Policy 4.2 requires PO, receipt and invoice match
Tested 50 invoices (sample value $200,000; population $2,000,000); 4 exceptions, error $6,000.
Cause: no supervisory review of payments over $5,000
Response: management agrees

F2 | PR-01 | Payroll
Condition: Terminated employee remained on payroll for one cycle
Criteria: HR Standard 7.1 requires removal before the next pay run
Tested 30 employees (sample value $90,000; population $900,000); 1 exception, error $1,500.
Cause: system does not enforce removal on termination
Response: management disagrees

F3 | IT-02 | Access Control
Condition: User access reviews completed quarterly
Criteria: IT Policy 9.3 requires quarterly access review
Tested 25 reviews (sample value $50,000; population $500,000); 0 exceptions, error $0.
Cause: no cause applicable
Response: management agrees
"""

FACTS = {
    "entity": "Harbor Supply Co",
    "audit_period": "Year ended 31 December 2025",
    "report_date": "2026-02-14",
    "materiality": 40000,
    "findings": [
        {"control_ref": "AP-03", "area": "Accounts Payable", "condition": "Invoices paid without three-way match", "criteria": "Procurement Policy 4.2 requires PO, receipt and invoice match", "cause": "oversight", "sample_size": 50, "exceptions": 4, "sample_value": 200000, "error_amount": 6000, "population_value": 2000000, "management_response": "agreed"},
        {"control_ref": "PR-01", "area": "Payroll", "condition": "Terminated employee remained on payroll for one cycle", "criteria": "HR Standard 7.1 requires removal before the next pay run", "cause": "system", "sample_size": 30, "exceptions": 1, "sample_value": 90000, "error_amount": 1500, "population_value": 900000, "management_response": "disagreed"},
        {"control_ref": "IT-02", "area": "Access Control", "condition": "User access reviews completed quarterly", "criteria": "IT Policy 9.3 requires quarterly access review", "cause": "none_noted", "sample_size": 25, "exceptions": 0, "sample_value": 50000, "error_amount": 0, "population_value": 500000, "management_response": "agreed"},
    ],
}


class AuditReportCheck(unittest.TestCase):
    def setUp(self):
        self.expected = ANS.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["management_response_due"], "2026-03-16")
        self.assertEqual(e["follow_up_date"], "2026-05-15")
        self.assertEqual(e["total_projected_misstatement"], 75000)
        self.assertEqual([f["severity"] for f in e["findings"]], ["high", "low", "no_exception"])
        self.assertEqual(e["findings"][1]["exception_rate_pct"], 3.3)
        self.assertEqual(e["overall_opinion"], "ineffective")

    def test_valid_passes(self):
        self.assertEqual(CHECK.check_grade(self.case, self.good), [])
        self.assertEqual(CHECK.check_runtime(INPUT, self.good), [])

    def test_whole_float_for_int_passes(self):
        d = copy.deepcopy(self.expected)
        d["total_exceptions"] = 5.0
        self.assertEqual(CHECK.check_grade(self.case, json.dumps(d)), [])

    def _bad(self, mutate):
        d = copy.deepcopy(self.expected)
        mutate(d)
        return json.dumps(d)

    def test_empty_and_junk(self):
        self.assertTrue(CHECK.check_grade(self.case, ""))
        self.assertTrue(CHECK.check_grade(self.case, self.good + " x"))
        self.assertTrue(CHECK.check_grade(self.case, "```json\n" + self.good + "\n```"))

    def test_dropped_field(self):
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d.pop("open_items"))))
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d["findings"][0].pop("cause"))))

    def test_text_wrong(self):
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d.__setitem__("entity", "x"))))
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d["findings"][0].__setitem__("condition", "Invoices paid without three-way matc"))))

    def test_type_changes(self):
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d.__setitem__("total_exceptions", "5"))))
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d.__setitem__("high_count", True))))
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d["findings"][0].__setitem__("exception_rate_pct", "8.0"))))

    def test_number_off(self):
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d["findings"][0].__setitem__("exception_rate_pct", 8.1))))
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d["findings"][0].__setitem__("projected_misstatement", 60001))))
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d.__setitem__("total_projected_misstatement", 74999))))

    def test_wrong_logic(self):
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d["findings"][0].__setitem__("severity", "medium"))))
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d["findings"][1].__setitem__("status", "open_in_remediation"))))
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d.__setitem__("overall_opinion", "effective"))))
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d.__setitem__("follow_up_date", "2026-05-14"))))
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d["findings"][0].__setitem__("recommendation", "train_staff"))))

    def test_extra_key_and_bad_enum(self):
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d.__setitem__("summary", "ok"))))
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d["findings"][2].__setitem__("cause", "none"))))

    def test_wrong_order(self):
        self.assertTrue(CHECK.check_grade(self.case, self._bad(lambda d: d["findings"].reverse())))

    def test_second_example_rules(self):
        facts = {
            "entity": "Pinecrest Logistics Ltd", "audit_period": "Six months ended 30 June 2025",
            "report_date": "2025-08-29", "materiality": 25000,
            "findings": [
                {"control_ref": "CR-07", "area": "Cash Receipts", "condition": "Receipts deposited late", "criteria": "Treasury Procedure 3.1", "cause": "training", "sample_size": 40, "exceptions": 6, "sample_value": 120000, "error_amount": 1800, "population_value": 960000, "management_response": "partially_agreed"},
                {"control_ref": "JE-04", "area": "General Ledger", "condition": "Entries without approval", "criteria": "Close Policy 2.5", "cause": "override", "sample_size": 25, "exceptions": 2, "sample_value": 400000, "error_amount": 50000, "population_value": 3200000, "management_response": "no_response"},
            ],
        }
        exp = ANS.answer(facts)
        self.assertEqual(exp["findings"][0]["severity"], "medium")
        self.assertEqual(exp["findings"][0]["exception_rate_pct"], 15.0)
        self.assertEqual(exp["findings"][1]["severity"], "high")
        self.assertEqual(exp["findings"][1]["status"], "open_unresolved")
        self.assertEqual(exp["management_response_due"], "2025-09-28")
        text = "Pinecrest Logistics Ltd Six months ended 30 June 2025 2025-08-29 CR-07 Cash Receipts Receipts deposited late Treasury Procedure 3.1 JE-04 General Ledger Entries without approval Close Policy 2.5"
        case = {"input": text, "expected": exp}
        self.assertEqual(CHECK.check_grade(case, json.dumps(exp)), [])


if __name__ == "__main__":
    unittest.main()
