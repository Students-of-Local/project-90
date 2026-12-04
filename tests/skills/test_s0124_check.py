import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0124" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS1 = {"taxpayer_name": "Harbor Supply Co", "entity_type": "c_corporation",
          "avg_gross_receipts": 42500000, "gross_receipts_limit": 31000000,
          "inventory": "material", "method_used": "cash",
          "books_method": "same", "method_change": "none"}
FACTS2 = {"taxpayer_name": "Delmar Foods Inc", "entity_type": "s_corporation",
          "avg_gross_receipts": 31000000, "gross_receipts_limit": 31000000,
          "inventory": "material", "method_used": "hybrid",
          "books_method": "same", "method_change": "none"}
FACTS3 = {"taxpayer_name": "Quillon Design LLC", "entity_type": "tax_shelter",
          "avg_gross_receipts": 1250000, "gross_receipts_limit": 31000000,
          "inventory": "none", "method_used": "accrual",
          "books_method": "same", "method_change": "unapproved"}


def make_case(facts):
    text = "Taxpayer: %s\nExam workpaper" % facts["taxpayer_name"]
    return {"input": text, "expected": ans.answer(facts)}


class T(unittest.TestCase):
    def test_answers(self):
        self.assertEqual(ans.answer(FACTS1)["issue"], "method_not_permitted")
        self.assertEqual(ans.answer(FACTS2)["finding"], "compliant")
        self.assertEqual(ans.answer(FACTS2)["receipts_test"], "at_or_under_limit")
        self.assertEqual(ans.answer(FACTS3)["issue"], "unapproved_change")
        self.assertEqual(ans.answer(FACTS3)["required_method"], "accrual_required")

    def test_valid_pass(self):
        for f in (FACTS1, FACTS2, FACTS3):
            case = make_case(f)
            self.assertEqual(check.check_grade(case, json.dumps(case["expected"])), [])
            fenced = "```json\n" + json.dumps(case["expected"]) + "\n```"
            self.assertEqual(check.check_grade(case, fenced), [])

    def test_bad_fail(self):
        case = make_case(FACTS1)
        exp = case["expected"]
        bads = []
        for k in exp:
            d = dict(exp)
            del d[k]
            bads.append(json.dumps(d))
        d = dict(exp); d["taxpayer"] = "x"; bads.append(json.dumps(d))
        d = dict(exp); d["taxpayer"] = "Harbor Supply C"; bads.append(json.dumps(d))
        d = dict(exp); d["finding"] = True; bads.append(json.dumps(d))
        d = dict(exp); d["receipts_test"] = "at_or_under_limit"; bads.append(json.dumps(d))
        d = dict(exp); d["extra"] = "a"; bads.append(json.dumps(d))
        bads.append(json.dumps(exp) + " junk")
        bads.append("")
        for b in bads:
            self.assertTrue(check.check_grade(case, b), b)

    def test_runtime_consistency(self):
        case = make_case(FACTS2)
        bad = dict(case["expected"])
        bad["finding"] = "noncompliant"
        self.assertTrue(check.check_runtime(case["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
