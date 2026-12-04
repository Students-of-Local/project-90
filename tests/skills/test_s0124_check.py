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
ans = _load("answer")

FACTS = {
    "taxpayer": "Harbor Supply Co",
    "entity_type": "c_corporation",
    "has_inventory": "inventory",
    "method_used": "cash",
    "return_method": "unchanged",
    "receipts_oldest": 28400000,
    "receipts_middle": 31900000,
    "receipts_latest": 35200000,
    "receipts_limit": 30000000,
}
INPUT = ("Taxpayer: Harbor Supply Co, a C corporation that carries inventory. Cash method, same method as the "
         "prior-year return. Receipts 28,400,000; 31,900,000; 35,200,000. Limit 30,000,000.")


def make_case(facts=FACTS, text=INPUT):
    return {"input": text, "expected": ans.answer(facts)}


class TestS0124(unittest.TestCase):
    def test_answer_values(self):
        a = ans.answer(FACTS)
        self.assertEqual(a["three_year_receipts_total"], 95500000)
        self.assertEqual(a["governing_provision"], "IRC 448")
        self.assertEqual(a["finding"], "wrong_method")

    def test_other_branches(self):
        f = dict(FACTS, entity_type="sole_proprietorship", method_used="hybrid", return_method="changed")
        a = ans.answer(f)
        self.assertEqual(a["governing_provision"], "IRC 471")
        self.assertEqual(a["finding"], "unapproved_change")
        f2 = dict(FACTS, receipts_oldest=30000000, receipts_middle=30000000, receipts_latest=30000000)
        a2 = ans.answer(f2)
        self.assertEqual(a2["limit_test"], "at_or_under_limit")
        self.assertEqual(a2["finding"], "compliant")

    def test_valid_passes(self):
        case = make_case()
        out = json.dumps(case["expected"])
        self.assertEqual(check.check_grade(case, out), [])
        self.assertEqual(check.check_runtime(case["input"], out), [])

    def test_whole_float_ok(self):
        case = make_case()
        bad = dict(case["expected"], three_year_receipts_total=95500000.0)
        self.assertEqual(check.check_grade(case, json.dumps(bad)), [])

    def test_bad_outputs_fail(self):
        case = make_case()
        exp = case["expected"]
        bads = []
        for k in exp:
            d = dict(exp)
            del d[k]
            bads.append(json.dumps(d))
        bads.append(json.dumps(dict(exp, taxpayer="x")))
        bads.append(json.dumps(dict(exp, three_year_receipts_total="95500000")))
        bads.append(json.dumps(dict(exp, three_year_receipts_total=95500001)))
        bads.append(json.dumps(dict(exp, three_year_receipts_total=True)))
        bads.append(json.dumps(dict(exp, finding="compliant")))
        bads.append(json.dumps(dict(exp, limit_test="at_or_under_limit")))
        bads.append(json.dumps(dict(exp, extra=1)))
        bads.append(json.dumps(exp) + " junk")
        bads.append("```json\n" + json.dumps(exp) + "\n```")
        bads.append("")
        bads.append("[]")
        for b in bads:
            self.assertTrue(check.check_grade(case, b), b)

    def test_runtime_fix_lines(self):
        fixes = check.check_runtime(INPUT, json.dumps(dict(make_case()["expected"], taxpayer="harbor supply co")))
        self.assertTrue(any(f.startswith("FIX:") for f in fixes))
        fixes = check.check_runtime(INPUT, "not json")
        self.assertTrue(fixes)


if __name__ == "__main__":
    unittest.main()
