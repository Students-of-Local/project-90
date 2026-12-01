import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0068" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")
check_grade = check.check_grade

INPUT = ("Store: Harbor Point. Register: R-4. Expected cash 1,250.00; counted cash 1,238.50. "
         "Cash tolerance is $10.00. Exception report: 7 voided transactions, limit 5.")
FACTS = {"store": "Harbor Point", "register": "R-4", "exception_type": "void",
         "expected_cash": 1250.0, "counted_cash": 1238.5, "tolerance": 10.0,
         "exception_count": 7, "exception_limit": 5}


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}

    def test_expected_values(self):
        self.assertEqual(self.exp["discrepancy"], -11.5)
        self.assertEqual(self.exp["action"], "escalate")
        self.assertEqual(self.exp["cash_status"], "short")

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, json.dumps(self.exp)), [])

    def test_clean_case(self):
        f = dict(FACTS, counted_cash=1250.0, exception_count=5)
        e = ans.answer(f)
        self.assertEqual(e["action"], "no_action")
        self.assertEqual(e["cash_status"], "balanced")
        self.assertEqual(check_grade({"input": INPUT, "expected": e}, json.dumps(e)), [])

    def test_bad_outputs(self):
        good = dict(self.exp)
        bads = []
        for k in good:
            d = dict(good)
            del d[k]
            bads.append(json.dumps(d))
        d = dict(good); d["store"] = "x"; bads.append(json.dumps(d))
        d = dict(good); d["discrepancy"] = "-11.5"; bads.append(json.dumps(d))
        d = dict(good); d["discrepancy"] = -11.4; bads.append(json.dumps(d))
        d = dict(good); d["discrepancy"] = 11.5; bads.append(json.dumps(d))
        d = dict(good); d["action"] = "investigate"; bads.append(json.dumps(d))
        d = dict(good); d["exception_type"] = "refund"; bads.append(json.dumps(d))
        d = dict(good); d["extra"] = 1; bads.append(json.dumps(d))
        bads.append(json.dumps(good) + " junk")
        bads.append("```json\n" + json.dumps(good) + "\n```")
        bads.append("")
        for b in bads:
            self.assertTrue(check_grade(self.case, b), b)

    def test_runtime_consistency(self):
        d = dict(self.exp)
        d["cash_status"] = "over"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(d)))


if __name__ == "__main__":
    unittest.main()
