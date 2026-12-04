import copy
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


CHECK = _load("check")
ANS = _load("answer")

FACTS = {
    "store": "Harbor Supply Co",
    "report_id": "LPX-20418",
    "cash_tolerance": 5.0,
    "investigate_limit": 25.0,
    "approval_limit": 50.0,
    "entries": [
        {"ref": "R2-0101", "kind": "cash_variance", "amount": 4.75, "approval": "not_required"},
        {"ref": "R2-0102", "kind": "void", "amount": 50.0, "approval": "none"},
        {"ref": "R2-0103", "kind": "refund", "amount": 1120.0, "approval": "manager"},
        {"ref": "R2-0104", "kind": "price_override", "amount": 62.4, "approval": "self"},
        {"ref": "R2-0105", "kind": "cash_variance", "amount": 25.0, "approval": "not_required"},
        {"ref": "R2-0106", "kind": "cash_variance", "amount": 38.2, "approval": "not_required"},
    ],
}

TEXT = "\n".join([
    "Store: Harbor Supply Co (Store 14)",
    "Loss Prevention Exception Report LPX-20418",
    "R2-0101 | Drawer variance | (4.75) | n/a",
    "R2-0102 | Void | $50.00 | none",
    "R2-0103 | Refund | $1,120.00 | Mgr override",
    "R2-0104 | Price override | $62.40 | self-approved",
    "R2-0105 | Till variance | 25.00 over | n/a",
    "R2-0106 | Cash over/short | -38.20 | n/a",
])


def make_case():
    return {"input": TEXT, "expected": ANS.answer(FACTS)}


class TestS0068(unittest.TestCase):
    def test_answer_values(self):
        exp = ANS.answer(FACTS)
        decs = [e["decision"] for e in exp["entries"]]
        self.assertEqual(decs, ["compliant", "compliant", "compliant", "missing_approval", "document_variance", "investigate"])
        self.assertEqual(exp["flagged_count"], 3)
        self.assertEqual(exp["overall"], "exceptions_found")

    def test_valid_passes(self):
        case = make_case()
        self.assertEqual(CHECK.check_grade(case, json.dumps(case["expected"])), [])
        self.assertEqual(CHECK.check_runtime(case["input"], json.dumps(case["expected"])), [])

    def test_fenced_passes(self):
        case = make_case()
        out = "```json\n" + json.dumps(case["expected"]) + "\n```"
        self.assertEqual(CHECK.check_grade(case, out), [])

    def test_all_compliant(self):
        facts = copy.deepcopy(FACTS)
        facts["entries"] = facts["entries"][:3]
        exp = ANS.answer(facts)
        self.assertEqual(exp["overall"], "all_compliant")
        self.assertEqual(exp["flagged_count"], 0)
        case = {"input": TEXT, "expected": exp}
        self.assertEqual(CHECK.check_grade(case, json.dumps(exp)), [])

    def test_bad_outputs_fail(self):
        case = make_case()
        good = case["expected"]
        bads = []
        b = copy.deepcopy(good)
        del b["overall"]
        bads.append(json.dumps(b))
        b = copy.deepcopy(good)
        b["store"] = "x"
        bads.append(json.dumps(b))
        b = copy.deepcopy(good)
        b["flagged_count"] = "3"
        bads.append(json.dumps(b))
        b = copy.deepcopy(good)
        b["flagged_count"] = True
        bads.append(json.dumps(b))
        b = copy.deepcopy(good)
        b["entries"][3]["decision"] = "compliant"
        bads.append(json.dumps(b))
        b = copy.deepcopy(good)
        b["entries"][0]["ref"] = "R2-0100"
        bads.append(json.dumps(b))
        b = copy.deepcopy(good)
        b["entries"] = b["entries"][:-1]
        bads.append(json.dumps(b))
        b = copy.deepcopy(good)
        b["entries"].reverse()
        bads.append(json.dumps(b))
        b = copy.deepcopy(good)
        b["extra"] = 1
        bads.append(json.dumps(b))
        bads.append(json.dumps(good) + " junk")
        bads.append(json.dumps(good)[:-1])
        bads.append("")
        bads.append("[]")
        for bad in bads:
            self.assertTrue(CHECK.check_grade(case, bad), bad)

    def test_runtime_consistency(self):
        case = make_case()
        b = copy.deepcopy(case["expected"])
        b["flagged_count"] = 5
        self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(b)))
        b = copy.deepcopy(case["expected"])
        b["entries"][0]["decision"] = "fine"
        self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(b)))


if __name__ == "__main__":
    unittest.main()
