import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0772" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name + "_s0772", ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

INPUT = """PHARMACY PROFILE UPDATE - Cedar Lane Pharmacy
Patient: Dana Whitfield Reyes    Profile: NEW PATIENT (nothing on file)
Run date: 2026-03-10
Allergies: Penicillin; Latex
FILL HISTORY
Rx | Drug | Class | Last fill | Days | Order | Profile
RX-100234 | Amoxicillin 500 mg capsule | Penicillin | 2026-02-20 | 10 | Status: ACTIVE | Missing from profile
RX-100235 | Lisinopril 10 mg tablet | ACE inhibitor | 2026-02-15 | 30 | Status: ACTIVE | Missing from profile
RX-100236 | Ibuprofen 600 mg tablet | NSAID | 2025-11-01 | 30 | D/C by prescriber | Missing from profile
"""

FACTS = {
    "patient_name": "Dana Whitfield Reyes",
    "profile_status": "new_patient",
    "as_of_date": "2026-03-10",
    "allergies": ["Penicillin", "Latex"],
    "prescriptions": [
        {"rx_number": "RX-100234", "drug": "Amoxicillin 500 mg capsule", "drug_class": "Penicillin", "last_fill_date": "2026-02-20", "days_supply": 10, "order_status": "active_order", "profile_entry": "not_listed"},
        {"rx_number": "RX-100235", "drug": "Lisinopril 10 mg tablet", "drug_class": "ACE inhibitor", "last_fill_date": "2026-02-15", "days_supply": 30, "order_status": "active_order", "profile_entry": "not_listed"},
        {"rx_number": "RX-100236", "drug": "Ibuprofen 600 mg tablet", "drug_class": "NSAID", "last_fill_date": "2025-11-01", "days_supply": 30, "order_status": "discontinued_by_prescriber", "profile_entry": "not_listed"},
    ],
}


class S0772Test(unittest.TestCase):
    def setUp(self):
        self.expected = ans.answer(FACTS)
        self.case = {"input": INPUT, "expected": self.expected}
        self.good = json.dumps(self.expected)

    def test_expected_values(self):
        e = self.expected
        self.assertEqual(e["profile_action"], "create_profile")
        self.assertEqual(e["active_count"], 2)
        self.assertEqual(e["alert_count"], 1)
        self.assertEqual(e["medications"][0]["supply_end_date"], "2026-03-02")
        self.assertEqual(e["medications"][2]["list_status"], "inactive")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(self.case, self.good), [])
        self.assertEqual(check.check_runtime(INPUT, self.good), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(self.case, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check.check_grade(self.case, self.good + " done"))

    def test_dropped_field_fails(self):
        bad = copy.deepcopy(self.expected)
        del bad["alert_count"]
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_first_text_x_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["patient_name"] = "x"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_type_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["active_count"] = "2"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad2 = copy.deepcopy(self.expected)
        bad2["medications"][0]["days_supply"] = "10"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad2)))

    def test_one_char_change_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["medications"][0]["supply_end_date"] = "2026-03-03"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))
        bad2 = copy.deepcopy(self.expected)
        bad2["medications"][1]["rx_number"] = "RX-100236"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad2)))

    def test_wrong_status_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["medications"][2]["list_status"] = "active"
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_missing_row_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["medications"].pop()
        self.assertTrue(check.check_grade(self.case, json.dumps(bad)))

    def test_lowercase_copy_fails(self):
        bad = copy.deepcopy(self.expected)
        bad["patient_name"] = "dana whitfield reyes"
        self.assertTrue(check.check_runtime(INPUT, json.dumps(bad)))

    def test_grace_boundary(self):
        facts = copy.deepcopy(FACTS)
        facts["as_of_date"] = "2026-04-01"
        out = ans.answer(facts)
        self.assertEqual(out["medications"][0]["list_status"], "active")
        facts["as_of_date"] = "2026-04-02"
        out = ans.answer(facts)
        self.assertEqual(out["medications"][0]["list_status"], "inactive")


if __name__ == "__main__":
    unittest.main()
