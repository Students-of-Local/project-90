import copy
import importlib.util
import json
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "s0772" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location("s0772_" + name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = """PHARMACY PATIENT PROFILE - Harbor Street Pharmacy
Patient: Marta Quillon   ID: PT-48213
Profile status: Existing profile on file
Date of update: 2025-03-14
Allergies: Sulfamethoxazole
CURRENT MEDICATION LIST
- Lisinopril 10 mg daily
- Metformin 500 mg twice daily
- Atorvastatin 20 mg nightly
INCOMING ORDERS
1. Lisinopril 20 mg - dose change
2. Metformin 500 mg - refill
3. Atorvastatin 20 mg - discontinue
4. Sertraline 50 mg - new prescription
5. Sulfamethoxazole 800 mg - new prescription
6. Amlodipine 5 mg - refill
"""

FACTS = {
    "patient_name": "Marta Quillon",
    "patient_id": "PT-48213",
    "profile_on_file": "yes",
    "update_date": "2025-03-14",
    "allergies": ["Sulfamethoxazole"],
    "profile_list": [
        {"drug": "Lisinopril", "strength": "10 mg"},
        {"drug": "Metformin", "strength": "500 mg"},
        {"drug": "Atorvastatin", "strength": "20 mg"},
    ],
    "new_orders": [
        {"drug": "Lisinopril", "strength": "20 mg", "order_type": "dose_change"},
        {"drug": "Metformin", "strength": "500 mg", "order_type": "refill"},
        {"drug": "Atorvastatin", "strength": "20 mg", "order_type": "discontinue"},
        {"drug": "Sertraline", "strength": "50 mg", "order_type": "new_rx"},
        {"drug": "Sulfamethoxazole", "strength": "800 mg", "order_type": "new_rx"},
        {"drug": "Amlodipine", "strength": "5 mg", "order_type": "refill"},
    ],
}

INPUT2 = """NEW PATIENT REGISTRATION - Cedar Point Pharmacy
Name: Dev Anand Rao   Patient ID: PT-90377
No profile on file - new patient
Date: 2025-06-02
Allergies: none reported
  Levothyroxine 50 mcg - new prescription
  Albuterol 90 mcg - new prescription
"""

FACTS2 = {
    "patient_name": "Dev Anand Rao",
    "patient_id": "PT-90377",
    "profile_on_file": "no",
    "update_date": "2025-06-02",
    "allergies": [],
    "profile_list": [],
    "new_orders": [
        {"drug": "Levothyroxine", "strength": "50 mcg", "order_type": "new_rx"},
        {"drug": "Albuterol", "strength": "90 mcg", "order_type": "new_rx"},
    ],
}


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.exp = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.exp}
        self.exp2 = ans.answer(FACTS2)
        self.case2 = {"input": INPUT2, "expected": self.exp2}

    def test_answer_values(self):
        self.assertEqual(
            [r["result"] for r in self.exp["order_results"]],
            ["update_strength", "no_change", "remove_from_profile", "add_to_profile", "allergy_hold", "pharmacist_review"],
        )
        self.assertEqual(
            [r["status"] for r in self.exp["profile_review"]],
            ["strength_changed", "continue", "removed"],
        )
        self.assertEqual(self.exp["active_medication_count"], 3)
        self.assertEqual(self.exp2["profile_action"], "establish_new_profile")
        self.assertEqual(self.exp2["active_medication_count"], 2)

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, json.dumps(self.exp)), [])
        self.assertEqual(check.check_runtime(INPUT, json.dumps(self.exp)), [])
        self.assertEqual(check.check_grade(self.case2, json.dumps(self.exp2)), [])

    def test_whole_float_count_passes(self):
        out = copy.deepcopy(self.exp)
        out["active_medication_count"] = 3.0
        self.assertEqual(check.check_grade(self.case, json.dumps(out)), [])

    def test_bad_outputs_fail(self):
        bad = []
        o = copy.deepcopy(self.exp); del o["order_results"]; bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp); o["patient_name"] = "x"; bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp); o["active_medication_count"] = "3"; bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp); o["active_medication_count"] = 4; bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp); o["order_results"][4]["result"] = "add_to_profile"; bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp); o["order_results"][5]["result"] = "no_change"; bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp); o["profile_updated"] = "2025-03-15"; bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp); o["profile_review"][1]["status"] = "removed"; bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp); o["profile_action"] = "establish_new_profile"; bad.append(json.dumps(o))
        o = copy.deepcopy(self.exp); o["extra"] = 1; bad.append(json.dumps(o))
        bad.append(json.dumps(self.exp) + " done")
        bad.append("")
        for b in bad:
            self.assertTrue(check.check_grade(self.case, b), b[:80])

    def test_new_patient_bad(self):
        o = copy.deepcopy(self.exp2); o["order_results"][0]["result"] = "pharmacist_review"
        self.assertTrue(check.check_grade(self.case2, json.dumps(o)))
        o = copy.deepcopy(self.exp2); o["patient_id"] = "PT-90378"
        self.assertTrue(check.check_grade(self.case2, json.dumps(o)))


if __name__ == "__main__":
    unittest.main()
