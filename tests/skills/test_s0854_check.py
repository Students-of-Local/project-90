import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0854" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "order_mrn": "5120077",
    "worklist_mrn": "5120077",
    "order_dob": "1984-06-19",
    "worklist_dob": "1984-06-19",
    "signature": "signed",
    "ordered_code": "70553",
    "body_region": "brain",
    "contrast": "pre_and_post",
    "laterality": "not_applicable",
    "implant": "mri_conditional",
    "egfr": 55,
    "catalog": [
        {"code": "70551", "body_region": "brain", "contrast": "none", "laterality": "not_applicable"},
        {"code": "70553", "body_region": "brain", "contrast": "pre_and_post", "laterality": "not_applicable"},
        {"code": "72141", "body_region": "cervical_spine", "contrast": "none", "laterality": "not_applicable"},
    ],
}
INPUT = "Order MRI brain pre and post contrast code 70553. Catalog: 70551 70553 72141"


def make_case(facts=FACTS):
    return {"input": INPUT, "expected": ans.answer(facts)}


class T(unittest.TestCase):
    def test_valid(self):
        case = make_case()
        out = json.dumps(case["expected"])
        self.assertEqual(check.check_grade(case, out), [])
        self.assertEqual(case["expected"]["final_status"], "confirmed")
        self.assertEqual(case["expected"]["safety_check"], "conditional_review")

    def test_rules(self):
        f = dict(FACTS, egfr=29)
        self.assertEqual(ans.answer(f)["safety_check"], "renal_hold")
        f = dict(FACTS, egfr=30)
        self.assertEqual(ans.answer(f)["safety_check"], "conditional_review")
        f = dict(FACTS, ordered_code="70551")
        self.assertEqual(ans.answer(f)["code_check"], "conflicts")
        self.assertEqual(ans.answer(f)["final_status"], "clarify_order")
        f = dict(FACTS, worklist_dob="1984-06-18")
        self.assertEqual(ans.answer(f)["identity_check"], "mismatch")
        f = dict(FACTS, laterality="left")
        self.assertEqual(ans.answer(f)["code_check"], "no_catalog_match")

    def test_bad(self):
        case = make_case()
        good = case["expected"]
        bads = []
        d = json.loads(json.dumps(good)); del d["safety_check"]; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["catalog_review"][0]["code"] = "x"; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["code_check"] = 1; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["identity_check"] = "mismatc"; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["catalog_review"][1]["decision"] = "not_prescribed"; bads.append(json.dumps(d))
        d = json.loads(json.dumps(good)); d["final_status"] = "clarify_order"; bads.append(json.dumps(d))
        bads.append(json.dumps(good) + " ok")
        bads.append("")
        bads.append("[]")
        for b in bads:
            self.assertTrue(check.check_grade(case, b), b)


if __name__ == "__main__":
    unittest.main()
