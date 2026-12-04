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
    "entity": "Harbor Supply Co",
    "period_end": "2025-12-31",
    "materiality": 5000,
    "trivial_threshold": 250,
    "items": [
        {"ref": "T-101", "area": "receivables", "recorded": 12400.0, "verified": 12400.0},
        {"ref": "T-102", "area": "inventory", "recorded": 48250.0, "verified": 46900.0},
        {"ref": "T-103", "area": "revenue", "recorded": 91000.0, "verified": 91180.0},
        {"ref": "T-104", "area": "payroll", "recorded": 22000.0, "verified": 16800.0},
    ],
}

INPUT = (
    "AUDIT WORKPAPER 4.2 - Substantive testing summary\n"
    "Client: Harbor Supply Co\nFiscal year ended 2025-12-31\n"
    "Overall materiality: $5,000.00   Clearly trivial: $250.00\n"
    "Ref   | Account              | Per ledger | Per support\n"
    "T-101 | Accounts receivable  | 12,400.00  | 12,400.00\n"
    "T-102 | Inventory            | 48,250.00  | 46,900.00\n"
    "T-103 | Sales                | 91,000.00  | 91,180.00\n"
    "T-104 | Payroll              | 22,000.00  | 16,800.00\n"
)


class TestS0221(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}

    def out(self, obj):
        return json.dumps(obj)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["gross_misstatement"], 6730.0)
        self.assertEqual(e["net_misstatement"], 6370.0)
        self.assertEqual(e["conclusion"], "qualified")
        self.assertEqual([i["finding"] for i in e["items"]],
                         ["no_exception", "immaterial", "trivial", "material"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.out(self.expected)), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.out(self.expected) + "\n```"), [])

    def test_whole_float_count_passes(self):
        e = copy.deepcopy(self.expected)
        e["items_tested"] = 4.0
        self.assertEqual(check.check_grade(self.case, self.out(e)), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.out(self.expected) + " extra"))

    def test_dropped_field_fails(self):
        e = copy.deepcopy(self.expected)
        del e["conclusion"]
        self.assertTrue(check.check_grade(self.case, self.out(e)))

    def test_first_text_x_fails(self):
        e = copy.deepcopy(self.expected)
        e["entity"] = "x"
        self.assertTrue(check.check_grade(self.case, self.out(e)))

    def test_wrong_type_fails(self):
        e = copy.deepcopy(self.expected)
        e["items_tested"] = "4"
        self.assertTrue(check.check_grade(self.case, self.out(e)))
        e = copy.deepcopy(self.expected)
        e["items_tested"] = True
        self.assertTrue(check.check_grade(self.case, self.out(e)))

    def test_fractional_count_fails(self):
        e = copy.deepcopy(self.expected)
        e["exception_count"] = 3.4
        self.assertTrue(check.check_grade(self.case, self.out(e)))

    def test_wrong_number_fails(self):
        e = copy.deepcopy(self.expected)
        e["gross_misstatement"] = 6731.0
        self.assertTrue(check.check_grade(self.case, self.out(e)))

    def test_wrong_finding_fails(self):
        e = copy.deepcopy(self.expected)
        e["items"][1]["finding"] = "material"
        e["items"][1]["action"] = "escalate_to_partner"
        self.assertTrue(check.check_grade(self.case, self.out(e)))

    def test_wrong_direction_fails(self):
        e = copy.deepcopy(self.expected)
        e["items"][2]["direction"] = "overstated"
        self.assertTrue(check.check_grade(self.case, self.out(e)))

    def test_char_change_fails(self):
        e = copy.deepcopy(self.expected)
        e["items"][0]["ref"] = "T-100"
        self.assertTrue(check.check_grade(self.case, self.out(e)))
        e = copy.deepcopy(self.expected)
        e["period_end"] = "2025-12-30"
        self.assertTrue(check.check_grade(self.case, self.out(e)))

    def test_runtime_flags_inconsistent_counts(self):
        e = copy.deepcopy(self.expected)
        e["material_count"] = 0
        self.assertTrue(check.check_runtime(INPUT, self.out(e)))

    def test_negative_net_and_boundaries(self):
        facts = {
            "entity": "Quillon Tools Ltd", "period_end": "2026-06-30",
            "materiality": 1200.5, "trivial_threshold": 60,
            "items": [
                {"ref": "B-8", "area": "payables", "recorded": 8100.0, "verified": 8190.75},
                {"ref": "B-9", "area": "cash", "recorded": 3310.25, "verified": 3310.25},
                {"ref": "B-10", "area": "fixed_assets", "recorded": 1000.0, "verified": 1060.0},
            ],
        }
        e = ans.answer(facts)
        self.assertEqual(e["items"][2]["finding"], "trivial")
        self.assertEqual(e["net_misstatement"], -150.75)
        self.assertEqual(e["conclusion"], "unmodified")
        text = "Quillon Tools Ltd 2026-06-30 B-8 B-9 B-10"
        self.assertEqual(check.check_grade({"input": text, "expected": e}, json.dumps(e)), [])


if __name__ == "__main__":
    unittest.main()
