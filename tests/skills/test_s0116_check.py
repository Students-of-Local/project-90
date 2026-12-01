import importlib.util
import json
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / "skills" / "s0116" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")
check_grade = check.check_grade

POOR_IN = ("Policy POL-20417 carries a coverage limit of $400,000 and an annual premium of $2,000. "
           "The underwriter classed it as a poor risk because of flood exposure.")
MARG_IN = "POL-77310: limit $250,000, premium $1,800. This is a marginal risk; the main hazard is fire."

POOR_FACTS = {"policy_number": "POL-20417", "coverage_limit": 400000, "base_premium": 2000,
              "risk_rating": "poor", "hazard": "flood"}
MARG_FACTS = {"policy_number": "POL-77310", "coverage_limit": 250000, "base_premium": 1800,
              "risk_rating": "marginal", "hazard": "fire"}
ACC_FACTS = {"policy_number": "POL-31559", "coverage_limit": 180000, "base_premium": 950,
             "risk_rating": "acceptable", "hazard": "theft"}
ACC_IN = "POL-31559 has a $180,000 limit and a $950 premium. It is an acceptable risk with a theft concern."


def make_case(text, facts):
    return {"input": text, "expected": answer_mod.answer(facts)}


class TestS0116(unittest.TestCase):
    def test_answers(self):
        self.assertEqual(answer_mod.answer(POOR_FACTS), {
            "policy_number": "POL-20417", "risk_rating": "poor", "new_coverage_limit": 300000,
            "endorsement": "none", "rating_applied": "surcharge_30", "new_premium": 2600.0})
        self.assertEqual(answer_mod.answer(MARG_FACTS)["endorsement"], "protective_safeguards")

    def test_valid_pass(self):
        for text, facts in ((POOR_IN, POOR_FACTS), (MARG_IN, MARG_FACTS), (ACC_IN, ACC_FACTS)):
            case = make_case(text, facts)
            out = json.dumps(case["expected"])
            self.assertEqual(check_grade(case, out), [])
            self.assertEqual(check_grade(case, "```json\n" + out + "\n```"), [])

    def test_bad_fail(self):
        case = make_case(POOR_IN, POOR_FACTS)
        good = case["expected"]
        self.assertTrue(check_grade(case, ""))
        self.assertTrue(check_grade(case, json.dumps(good) + " ok"))
        for key in good:
            bad = dict(good)
            del bad[key]
            self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good, policy_number="x")
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good, new_coverage_limit="300000")
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good, new_coverage_limit=300001)
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good, new_premium=2601)
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good, new_premium=True)
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good, endorsement="flood_exclusion")
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(good, extra=1)
        self.assertTrue(check_grade(case, json.dumps(bad)))

    def test_marginal_wrong_endorsement(self):
        case = make_case(MARG_IN, MARG_FACTS)
        bad = dict(case["expected"], endorsement="theft_deductible")
        self.assertTrue(check_grade(case, json.dumps(bad)))
        bad = dict(case["expected"], new_coverage_limit=250000)
        self.assertTrue(check_grade(case, json.dumps(bad)))

    def test_runtime_fix_lines(self):
        fixes = check.check_runtime(POOR_IN, "not json")
        self.assertTrue(fixes and fixes[0].startswith("FIX:"))


if __name__ == "__main__":
    unittest.main()
