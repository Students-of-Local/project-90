import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "s0221" / "scripts"


def _load(name, fname):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / fname)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("s0221_check", "check.py")
ans = _load("s0221_answer", "answer.py")

FACTS = {
    "client": "Harlow Tools Ltd",
    "materiality": 5000,
    "trivial_threshold": 250,
    "items": [
        {"ref": "AP-1041", "recorded": 12400, "audited": 12400, "cause": "none"},
        {"ref": "AP-1042", "recorded": 8150, "audited": 7900, "cause": "pricing_error"},
        {"ref": "AP-1043", "recorded": 3000, "audited": 5600, "cause": "cutoff"},
        {"ref": "AP-1044", "recorded": 14200, "audited": 8000, "cause": "duplicate"},
    ],
}

INPUT = (
    "AUDIT WORKPAPER - Accounts payable invoice testing\n"
    "Client: Harlow Tools Ltd\n"
    "Materiality: $5,000    Clearly trivial threshold: $250\n\n"
    "Ref      | Ledger amount | Audited amount | Auditor note\n"
    "AP-1041  | $12,400 | $12,400 | agreed to support\n"
    "AP-1042  | $8,150 | $7,900 | pricing error\n"
    "AP-1043  | $3,000 | $5,600 | cut-off error\n"
    "AP-1044  | $14,200 | $8,000 | duplicate posting\n"
)


class S0221Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_answer_values(self):
        e = self.expected
        self.assertEqual(e["total_absolute"], 9050)
        self.assertEqual(e["net_misstatement"], 3850)
        self.assertEqual(e["exception_count"], 3)
        self.assertEqual(e["conclusion"], "material_misstatement")
        self.assertEqual([f["severity"] for f in e["findings"]], ["none", "trivial", "reportable", "material"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_fenced_passes(self):
        self.assertEqual(check.check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_empty(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended(self):
        self.assertTrue(check.check_grade(self.case, self.good + " x"))

    def test_dropped_field(self):
        bad = copy.deepcopy(self.expected)
        del bad["conclusion"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        del bad["findings"][1]["action"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x(self):
        bad = copy.deepcopy(self.expected)
        bad["client"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_changes(self):
        bad = copy.deepcopy(self.expected)
        bad["total_absolute"] = "9050"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["exception_count"] = True
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["findings"][2]["amount"] = 2600.0
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_one_char_change(self):
        bad = copy.deepcopy(self.expected)
        bad["findings"][3]["amount"] = 6201
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["findings"][0]["ref"] = "AP-1040"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["client"] = "Harlow Tools Ltd."
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_wrong_severity_and_action(self):
        bad = copy.deepcopy(self.expected)
        bad["findings"][1]["severity"] = "reportable"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = copy.deepcopy(self.expected)
        bad["findings"][2]["action"] = "investigate"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_inconsistent_totals_flagged_at_runtime(self):
        bad = copy.deepcopy(self.expected)
        bad["net_misstatement"] = 9050
        fixes = check.check_runtime(INPUT, json.dumps(bad))
        self.assertTrue(any(line.startswith("FIX:") for line in fixes))

    def test_no_exceptions_case(self):
        facts = {
            "client": "Brightwater Foods Inc",
            "materiality": 20000,
            "trivial_threshold": 1000,
            "items": [{"ref": "INV-77", "recorded": 4500, "audited": 4500, "cause": "none"}],
        }
        exp = ans.answer(facts)
        self.assertEqual(exp["conclusion"], "no_exceptions")
        text = "Client: Brightwater Foods Inc\nINV-77 | 4500 | 4500 | agreed to support"
        case = {"input": text, "expected": exp}
        self.assertEqual(check.check_grade(case, json.dumps(exp)), [])


if __name__ == "__main__":
    unittest.main()
