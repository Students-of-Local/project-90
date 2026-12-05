import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "s0116" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0116_" + name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load("check")
ANSWER = _load("answer")
check_grade = CHECK.check_grade
check_runtime = CHECK.check_runtime

FACTS = {
    "policy_no": "CP-77190",
    "insured": "Northgate Diner LLC",
    "construction": "frame",
    "occupancy": "restaurant",
    "protection_class": 8,
    "loss_count": 2,
    "flood_zone": "in_flood_zone",
    "coverage_limit": 400000,
    "base_premium": 6850.5,
}
INPUT = (
    "SUBMISSION FILE\n"
    "Policy no: CP-77190 | Insured: Northgate Diner LLC\n"
    "Wood frame building, restaurant with full-service cooking. Protection class 8.\n"
    "Loss runs: 2 claims in past 5 years. Flood zone: Yes.\n"
    "Requested limit: $400,000. Base premium: $6,850.50\n"
)

FACTS2 = {
    "policy_no": "CP-48213",
    "insured": "Harbor Supply Co",
    "construction": "masonry",
    "occupancy": "warehouse",
    "protection_class": 3,
    "loss_count": 0,
    "flood_zone": "not_in_flood_zone",
    "coverage_limit": 500000,
    "base_premium": 4200.0,
}
INPUT2 = (
    "Policy no: CP-48213 | Insured: Harbor Supply Co\n"
    "Building: masonry, used as warehouse. Fire protection class 3.\n"
    "Loss runs (5 yrs): 0 losses. Flood zone: No.\n"
    "Requested limit: $500,000. Base annual premium: $4,200.00\n"
)


def make_case(facts, text):
    return {"input": text, "expected": ANSWER.answer(facts)}


class TestS0116(unittest.TestCase):
    def setUp(self):
        self.case = make_case(FACTS, INPUT)
        self.good = dict(self.case["expected"])

    def test_expected_values(self):
        e = self.case["expected"]
        self.assertEqual(e["risk_points"], 80)
        self.assertEqual(e["risk_class"], "substandard_severe")
        self.assertEqual(e["revised_limit"], 280000)
        self.assertAlmostEqual(e["revised_premium"], 9590.70)
        self.assertEqual(len(e["endorsements"]), 5)

    def test_valid_passes(self):
        self.assertEqual(check_grade(self.case, json.dumps(self.good)), [])
        self.assertEqual(check_runtime(self.case["input"], json.dumps(self.good)), [])

    def test_standard_case_passes(self):
        case = make_case(FACTS2, INPUT2)
        self.assertEqual(case["expected"]["risk_class"], "standard")
        self.assertEqual(case["expected"]["endorsements"], [])
        self.assertEqual(check_grade(case, json.dumps(case["expected"])), [])

    def test_fenced_passes(self):
        out = "```json\n" + json.dumps(self.good) + "\n```"
        self.assertEqual(check_grade(self.case, out), [])

    def test_empty_fails(self):
        self.assertTrue(check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(self.case, json.dumps(self.good) + " ok"))

    def test_dropped_field_fails(self):
        for k in list(self.good):
            bad = dict(self.good)
            del bad[k]
            self.assertTrue(check_grade(self.case, json.dumps(bad)), k)

    def test_text_changed_fails(self):
        for k in ("policy_no", "insured"):
            bad = dict(self.good)
            bad[k] = "x"
            self.assertTrue(check_grade(self.case, json.dumps(bad)), k)
            bad[k] = self.good[k][:-1] + "Z"
            self.assertTrue(check_grade(self.case, json.dumps(bad)), k)

    def test_wrong_types_fail(self):
        for k, v in [
            ("risk_points", "80"),
            ("risk_points", True),
            ("revised_limit", "280000"),
            ("revised_limit", 280000.0),
            ("revised_premium", "9590.70"),
            ("endorsements", "coinsurance_90"),
            ("risk_class", 3),
        ]:
            bad = dict(self.good)
            bad[k] = v
            self.assertTrue(check_grade(self.case, json.dumps(bad)), k)

    def test_wrong_numbers_fail(self):
        bad = dict(self.good)
        bad["revised_premium"] = 9590.71
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = dict(self.good)
        bad["revised_limit"] = 28000
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = dict(self.good)
        bad["risk_points"] = 79
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_wrong_class_fails(self):
        bad = dict(self.good)
        bad["risk_class"] = "substandard_moderate"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_endorsement_errors_fail(self):
        bad = dict(self.good)
        bad["endorsements"] = list(reversed(self.good["endorsements"]))
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = dict(self.good)
        bad["endorsements"] = self.good["endorsements"][:-1]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))
        bad = dict(self.good)
        bad["endorsements"] = ["made_up_code"]
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(self.good)
        bad["note"] = "hi"
        self.assertTrue(check_grade(self.case, json.dumps(bad)))

    def test_standard_with_reduction_fails(self):
        case = make_case(FACTS2, INPUT2)
        bad = dict(case["expected"])
        bad["revised_limit"] = 425000
        self.assertTrue(check_grade(case, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
