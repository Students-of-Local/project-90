import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0124" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade

FACTS = {"taxpayer": "Alder Print Shop", "method_books": "cash", "method_return": "cash",
         "change": "unchanged", "consent": "no_consent", "receipts_thousands": 42000,
         "threshold_thousands": 30000}
INPUT = ("Taxpayer: Alder Print Shop. Books are kept on the cash method and the return was filed on the cash "
         "method. No change in method. Average gross receipts: 42000 (thousands). Threshold: 30000 (thousands).")


class T(unittest.TestCase):
    def setUp(self):
        self.exp = answer_mod.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}
        self.good = json.dumps(self.exp)

    def test_expected_values(self):
        self.assertEqual(self.exp["finding"], "over_threshold")
        self.assertEqual(self.exp["excess_thousands"], 12000)

    def test_valid(self):
        self.assertEqual(check_grade(self.case, self.good), [])
        self.assertEqual(check_grade(self.case, "```json\n" + self.good + "\n```"), [])

    def test_other_rules(self):
        f = dict(FACTS, method_return="accrual")
        self.assertEqual(answer_mod.answer(f)["finding"], "books_return_mismatch")
        f = dict(FACTS, method_books="accrual", method_return="accrual", change="changed")
        self.assertEqual(answer_mod.answer(f)["finding"], "unapproved_change")
        f = dict(FACTS, receipts_thousands=30000)
        self.assertEqual(answer_mod.answer(f)["finding"], "within_threshold")
        f = dict(FACTS, method_books="accrual", method_return="accrual")
        self.assertEqual(answer_mod.answer(f)["finding"], "accrual_permitted")

    def test_bad(self):
        bad = []
        d = dict(self.exp); del d["action"]; bad.append(json.dumps(d))
        d = dict(self.exp); d["taxpayer"] = "x"; bad.append(json.dumps(d))
        d = dict(self.exp); d["excess_thousands"] = "12000"; bad.append(json.dumps(d))
        d = dict(self.exp); d["excess_thousands"] = 11999; bad.append(json.dumps(d))
        d = dict(self.exp); d["excess_thousands"] = 12000.0; bad.append(json.dumps(d))
        d = dict(self.exp); d["excess_thousands"] = True; bad.append(json.dumps(d))
        d = dict(self.exp); d.update(finding="within_threshold", determination="compliant", action="accept_method", excess_thousands=0); bad.append(json.dumps(d))
        d = dict(self.exp); d["extra"] = 1; bad.append(json.dumps(d))
        bad.append(self.good + " junk")
        bad.append("")
        for b in bad:
            self.assertTrue(check_grade(self.case, b), b)


if __name__ == "__main__":
    unittest.main()
