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
ans = _load("answer")

FACTS = {
    "taxpayer": "Omar Tell",
    "standard_deduction": 29200,
    "records": [
        {"issuer": "Cedar Mortgage Co", "doc_type": "mortgage_interest", "amount": 21500},
        {"issuer": "Ridge County", "doc_type": "property_tax", "amount": 9800},
        {"issuer": "Pine Fund", "doc_type": "dividend_income", "amount": 1500},
        {"issuer": "Summit Brokerage", "doc_type": "broker_sale", "amount": 5400},
    ],
}
TEXT = ("Packet for Omar Tell. Standard deduction 29,200. Cedar Mortgage Co 1098 mortgage interest 21,500; "
        "Ridge County property tax bill 9,800; Pine Fund 1099-DIV 1,500; Summit Brokerage 1099-B 5,400.")


class T(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": TEXT, "expected": self.exp}

    def test_expected_values(self):
        forms = [r["form"] for r in self.exp["record_forms"]]
        self.assertEqual(forms, ["Schedule A", "Schedule A", "No extra form", "Schedule D and Form 8949"])
        self.assertEqual(self.exp["forms_to_file"], ["Schedule A", "Schedule D and Form 8949"])

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.exp)), [])
        self.assertEqual(check.check_grade(self.case, "```json\n" + json.dumps(self.exp) + "\n```"), [])

    def test_bad_outputs_fail(self):
        good = json.dumps(self.exp)
        self.assertTrue(check.check_grade(self.case, ""))
        self.assertTrue(check.check_grade(self.case, good + " extra"))
        bad = json.loads(good)
        bad["record_forms"][2]["form"] = "Schedule B"
        bad["forms_to_file"] = ["Schedule A", "Schedule B", "Schedule D and Form 8949"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(good)
        del bad["forms_to_file"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(good)
        bad["taxpayer"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad = json.loads(good)
        bad["forms_to_file"] = "Schedule A"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_threshold_equal_is_not_more(self):
        f = dict(FACTS)
        f["standard_deduction"] = 31300
        out = ans.answer(f)
        self.assertEqual(out["record_forms"][0]["form"], "No extra form")


if __name__ == "__main__":
    unittest.main()
