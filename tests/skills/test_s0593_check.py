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
answer_mod = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

FACTS_CLAIM = {
    "claim_number": "QT-2032-00415", "item_type": "claim", "date_filed": "2032-03-10",
    "filing_deadline": "2032-04-01", "coverage": "covered", "documentation": "complete",
    "amount_claimed": 8200, "benefit_cap": 12000, "settlement_amount": 0,
    "precedent_low": 3000, "precedent_high": 9000,
}
INPUT_CLAIM = (
    "Quillon Appeals Panel claim file\nClaim No.: QT-2032-00415\nRequest type: Claim\n"
    "Date received: 2032-03-10\nFiling deadline: 2032-04-01\nCoverage: covered benefit\n"
    "Documents: all required documents received\nAmount claimed: $8,200\nCap: $12,000\n"
    "Settlement: none ($0)\nPrecedent awards: $3,000 to $9,000\n"
)
FACTS_SETTLE = dict(FACTS_CLAIM, claim_number="QT-2032-00999", item_type="compromise_settlement",
                    settlement_amount=9000, date_filed="2032-04-01")
INPUT_SETTLE = (
    "Compromise settlement review QT-2032-00999. Filed 2032-04-01, deadline 2032-04-01. Covered benefit. "
    "All required documents received. Demand $8,200, cap $12,000, proposed settlement $9,000, "
    "precedent $3,000 to $9,000."
)


def mk(facts, text):
    return {"input": text, "expected": answer_mod.answer(facts)}


class TestS0593(unittest.TestCase):
    def test_valid_claim(self):
        case = mk(FACTS_CLAIM, INPUT_CLAIM)
        out = json.dumps(case["expected"])
        self.assertEqual(case["expected"]["recommended_amount"], 8200)
        self.assertFalse(check_grade(case, out))
        self.assertFalse(check_runtime(case["input"], out))

    def test_valid_settlement_on_boundaries(self):
        case = mk(FACTS_SETTLE, INPUT_SETTLE)
        exp = case["expected"]
        self.assertEqual(exp["recommendation"], "accept")
        self.assertEqual(exp["recommended_amount"], 9000)
        self.assertFalse(check_grade(case, json.dumps(exp)))

    def test_fenced_ok(self):
        case = mk(FACTS_CLAIM, INPUT_CLAIM)
        self.assertFalse(check_grade(case, "```json\n" + json.dumps(case["expected"]) + "\n```"))

    def test_untimely_first(self):
        f = dict(FACTS_CLAIM, date_filed="2032-04-02", coverage="excluded")
        exp = answer_mod.answer(f)
        self.assertEqual(exp["basis"], "untimely")
        self.assertEqual(exp["recommended_amount"], 0)

    def test_cap_applies(self):
        f = dict(FACTS_CLAIM, amount_claimed=18400, benefit_cap=15000)
        self.assertEqual(answer_mod.answer(f)["recommended_amount"], 15000)

    def test_bad_outputs_fail(self):
        case = mk(FACTS_CLAIM, INPUT_CLAIM)
        good = dict(case["expected"])
        self.assertTrue(check_grade(case, ""))
        self.assertTrue(check_grade(case, json.dumps(good) + " done"))
        d = dict(good)
        del d["basis"]
        self.assertTrue(check_grade(case, json.dumps(d)))
        d = dict(good, claim_number="x")
        self.assertTrue(check_grade(case, json.dumps(d)))
        d = dict(good, claim_number="QT-2032-00416")
        self.assertTrue(check_grade(case, json.dumps(d)))
        d = dict(good, recommended_amount="8200")
        self.assertTrue(check_grade(case, json.dumps(d)))
        d = dict(good, recommended_amount=8201)
        self.assertTrue(check_grade(case, json.dumps(d)))
        d = dict(good, recommended_amount=8200.5)
        self.assertTrue(check_grade(case, json.dumps(d)))
        d = dict(good, recommendation="reject")
        self.assertTrue(check_grade(case, json.dumps(d)))
        d = dict(good, extra=1)
        self.assertTrue(check_grade(case, json.dumps(d)))

    def test_runtime_consistency(self):
        case = mk(FACTS_CLAIM, INPUT_CLAIM)
        bad = dict(case["expected"], filed_on_time="no")
        self.assertTrue(check_runtime(case["input"], json.dumps(bad)))
        bad = dict(case["expected"], recommended_amount=7777)
        self.assertTrue(check_runtime(case["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
