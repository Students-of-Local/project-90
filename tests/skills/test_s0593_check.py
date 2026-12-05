import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0593" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

CLAIM = {
    "claim_number": "CL-2026-04417",
    "claimant": "Harbor Supply Co",
    "matter_type": "benefit_claim",
    "amount_at_issue": 31000,
    "award_cap": 25000,
    "floor_percent": 60,
    "consent_on_file": "no",
    "requirements": [
        {"citation": "Adj. Code 12-304(a)", "measure": "days from the incident to filing", "kind": "deadline_days", "limit": 180, "record": 150},
        {"citation": "Reg. 410.2", "measure": "supporting documents", "kind": "minimum_count", "limit": 3, "record": 4},
    ],
    "precedents": [
        {"citation": "Doe v. Lakeshore Board, 12 Adj. Dec. 55", "holding": "allowed", "comparison": "same_facts"},
    ],
}
SETTLE = {
    "claim_number": "SET-2026-00812",
    "claimant": "Lakeview Dairy Partners",
    "matter_type": "compromise_settlement",
    "amount_at_issue": 50000,
    "award_cap": 60000,
    "floor_percent": 75,
    "consent_on_file": "yes",
    "requirements": [
        {"citation": "Policy Manual 5.2", "measure": "days from the incident to filing", "kind": "deadline_days", "limit": 90, "record": 90},
        {"citation": "Reg. 8.14", "measure": "prior claims", "kind": "maximum_count", "limit": 2, "record": 1},
    ],
    "precedents": [
        {"citation": "Rowe v. State Fund, 9 Adj. Dec. 201", "holding": "denied", "comparison": "distinguishable"},
    ],
}


def render(f):
    lines = [
        "File No. %s. Party: %s." % (f["claim_number"], f["claimant"]),
        ("Request for award on a claim for benefits. Amount claimed: ${:,}." if f["matter_type"] == "benefit_claim"
         else "Proposed compromise settlement: ${:,}.").format(f["amount_at_issue"]),
        "Cap under the governing provision: ${:,}. Policy floor: {}% of the cap.".format(f["award_cap"], f["floor_percent"]),
        "Signed consent on file." if f["consent_on_file"] == "yes" else "No signed consent.",
    ]
    for r in f["requirements"]:
        lines.append("%s: %s limit %d; file shows %d." % (r["citation"], r["measure"], r["limit"], r["record"]))
    for p in f["precedents"]:
        lines.append("%s - %s, %s." % (p["citation"], p["holding"], p["comparison"]))
    return "\n".join(lines)


def make_case(f):
    return {"input": render(f), "expected": ans.answer(f)}


class CheckTests(unittest.TestCase):
    def test_valid_pass(self):
        for f in (CLAIM, SETTLE):
            case = make_case(f)
            self.assertEqual(check.check_grade(case, json.dumps(case["expected"])), [])
            self.assertEqual(check.check_runtime(case["input"], json.dumps(case["expected"])), [])

    def test_answer_values(self):
        a = ans.answer(CLAIM)
        self.assertEqual(a["recommendation"], "accept_reduced_to_cap")
        self.assertEqual(a["recommended_amount"], 25000)
        self.assertEqual(a["floor_amount"], 15000)
        b = ans.answer(SETTLE)
        self.assertEqual(b["recommendation"], "approve_settlement")
        self.assertEqual(b["recommended_amount"], 50000)
        self.assertEqual(b["requirement_findings"][0]["result"], "met")

    def test_bad_outputs_fail(self):
        for f in (CLAIM, SETTLE):
            case = make_case(f)
            good = case["expected"]
            bads = []
            d = copy.deepcopy(good)
            del d["floor_amount"]
            bads.append(json.dumps(d))
            d = copy.deepcopy(good)
            d["claim_number"] = "x"
            bads.append(json.dumps(d))
            d = copy.deepcopy(good)
            d["recommended_amount"] = str(good["recommended_amount"])
            bads.append(json.dumps(d))
            d = copy.deepcopy(good)
            d["floor_amount"] = good["floor_amount"] + 1
            bads.append(json.dumps(d))
            d = copy.deepcopy(good)
            d["requirement_findings"][0]["result"] = "not_met"
            bads.append(json.dumps(d))
            d = copy.deepcopy(good)
            d["recommendation"] = "reject" if f is CLAIM else "disapprove_settlement"
            d["recommended_amount"] = 0
            bads.append(json.dumps(d))
            bads.append(json.dumps(good) + " junk")
            bads.append("```json\n" + json.dumps(good) + "\n```")
            bads.append("")
            bads.append("{}")
            for bad in bads:
                self.assertTrue(check.check_grade(case, bad), bad)

    def test_runtime_consistency(self):
        case = make_case(CLAIM)
        d = copy.deepcopy(case["expected"])
        d["recommendation"] = "accept"
        self.assertTrue(check.check_runtime(case["input"], json.dumps(d)))
        d = copy.deepcopy(case["expected"])
        d["recommended_amount"] = 24999
        self.assertTrue(check.check_runtime(case["input"], json.dumps(d)))

    def test_settlement_rejections(self):
        f = copy.deepcopy(SETTLE)
        f["amount_at_issue"] = 40000
        self.assertEqual(ans.answer(f)["recommendation"], "disapprove_settlement")
        f = copy.deepcopy(SETTLE)
        f["consent_on_file"] = "no"
        self.assertEqual(ans.answer(f)["recommendation"], "disapprove_settlement")
        f = copy.deepcopy(CLAIM)
        f["precedents"][0]["holding"] = "denied"
        self.assertEqual(ans.answer(f)["recommendation"], "reject")
        case = make_case(f)
        self.assertEqual(check.check_grade(case, json.dumps(case["expected"])), [])


if __name__ == "__main__":
    unittest.main()
