import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0129" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
answer_mod = _load("answer")

FACTS = {
    "standard_deduction": 14600,
    "records": [
        {"payer": "Brightwater Foods Inc", "record_type": "w2_wages", "amount": 52300},
        {"payer": "Lakeview Credit Union", "record_type": "interest_income", "amount": 1500},
        {"payer": "Cedar Ridge Bank", "record_type": "mortgage_interest", "amount": 10900},
        {"payer": "Harbor County Treasurer", "record_type": "property_tax", "amount": 3200},
        {"payer": "Riverside Food Pantry", "record_type": "charitable_gift", "amount": 1100},
        {"payer": "Harbor Supply Co", "record_type": "self_employment_income", "amount": 3000.5},
        {"payer": "Paper Trail Office Supply", "record_type": "business_expense", "amount": 850},
        {"payer": "Pinecrest Brokerage", "record_type": "stock_sale", "amount": 8400},
        {"payer": "Fresh Market", "record_type": "personal_expense", "amount": 212},
    ],
}
INPUT = "Standard deduction: $14,600\n" + "\n".join(r["payer"] + " $" + str(r["amount"]) for r in FACTS["records"])
EXPECTED = answer_mod.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class S0129Test(unittest.TestCase):
    def test_expected_values(self):
        self.assertEqual(EXPECTED["schedule_a"], "yes")
        self.assertEqual(EXPECTED["schedule_b"], "no")
        self.assertEqual(EXPECTED["schedule_se"], "yes")
        self.assertEqual(EXPECTED["itemized_total"], 15200.0)
        self.assertEqual(EXPECTED["net_self_employment_profit"], 2150.5)
        self.assertEqual(EXPECTED["records"][1]["reports_on"], "form_1040")
        self.assertEqual(EXPECTED["records"][2]["reports_on"], "schedule_a")

    def test_valid_passes(self):
        out = json.dumps(EXPECTED)
        self.assertEqual(check.check_grade(CASE, out), [])
        self.assertEqual(check.check_runtime(INPUT, out), [])

    def test_fenced_passes(self):
        out = "```json\n" + json.dumps(EXPECTED) + "\n```"
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " junk"))

    def test_dropped_field_fails(self):
        bad = dict(EXPECTED)
        del bad["form_8863"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(EXPECTED)
        bad["interest_total"] = "1500"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = dict(EXPECTED)
        bad["schedule_e"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_first_text_field_x_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["records"][0]["payer"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_one_char_change_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["records"][5]["payer"] = "Harbor Supply Cp"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))
        bad = json.loads(json.dumps(EXPECTED))
        bad["net_self_employment_profit"] = 2150.4
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_threshold_edge_wrong_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["schedule_b"] = "yes"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_record_decision_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["records"][8]["reports_on"] = "form_1040"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_runtime_catches_inconsistency(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["schedule_d_8949"] = "no"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_examples_run(self):
        for facts in [FACTS]:
            out = answer_mod.answer(facts)
            self.assertEqual(check.check_grade({"input": INPUT, "expected": out}, json.dumps(out)), [])


if __name__ == "__main__":
    unittest.main()
