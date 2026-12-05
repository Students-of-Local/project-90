import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0772" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")
check_grade = check.check_grade
check_runtime = check.check_runtime

INPUT = (
    "HARBOR PHARMACY - PROFILE UPDATE WORKSHEET\n"
    "Patient: Maria Santos    DOB: 1958-03-14\n"
    "Visit type: existing patient (update profile)\n"
    "| Drug | Profile status | Today |\n"
    "| Lisinopril 10 mg tablet | on current profile | refill filled |\n"
    "| Metformin 500 mg tablet | on current profile | discontinued |\n"
    "| Atorvastatin 20 mg tablet | missing from profile | new Rx |\n"
    "| Cetirizine 10 mg tablet | on current profile | no change |\n"
    "| Amoxicillin 500 mg capsule | missing from profile | discontinued |\n"
)
FACTS = {
    "patient_name": "Maria Santos",
    "date_of_birth": "1958-03-14",
    "profile_status": "existing_patient",
    "medications": [
        {"name": "Lisinopril 10 mg tablet", "on_profile": "yes", "activity": "new_rx"},
        {"name": "Metformin 500 mg tablet", "on_profile": "yes", "activity": "stop"},
        {"name": "Atorvastatin 20 mg tablet", "on_profile": "no", "activity": "new_rx"},
        {"name": "Cetirizine 10 mg tablet", "on_profile": "yes", "activity": "no_change"},
        {"name": "Amoxicillin 500 mg capsule", "on_profile": "no", "activity": "stop"},
    ],
}
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


def good():
    return json.loads(json.dumps(EXPECTED))


class TestS0772(unittest.TestCase):
    def test_expected_values(self):
        self.assertEqual(
            [m["decision"] for m in EXPECTED["medications"]],
            ["keep", "remove", "add", "keep", "skip"],
        )
        self.assertEqual(EXPECTED["active_count"], 3)
        self.assertEqual(EXPECTED["profile_action"], "update")

    def test_valid_passes(self):
        out = json.dumps(good())
        self.assertEqual(check_grade(CASE, out), [])
        self.assertEqual(check_runtime(INPUT, out), [])

    def test_fenced_valid_passes(self):
        out = "```json\n" + json.dumps(good()) + "\n```"
        self.assertEqual(check_grade(CASE, out), [])

    def test_whole_float_count_passes(self):
        g = good()
        g["active_count"] = 3.0
        self.assertEqual(check_grade(CASE, json.dumps(g)), [])

    def test_wrong_decision_fails(self):
        g = good()
        g["medications"][1]["decision"] = "keep"
        self.assertTrue(check_grade(CASE, json.dumps(g)))
        self.assertTrue(check_runtime(INPUT, json.dumps(g)))

    def test_wrong_count_fails(self):
        g = good()
        g["active_count"] = 4
        self.assertTrue(check_grade(CASE, json.dumps(g)))
        self.assertTrue(check_runtime(INPUT, json.dumps(g)))

    def test_count_as_string_fails(self):
        g = good()
        g["active_count"] = "3"
        self.assertTrue(check_grade(CASE, json.dumps(g)))

    def test_dropped_field_fails(self):
        g = good()
        del g["profile_action"]
        self.assertTrue(check_grade(CASE, json.dumps(g)))

    def test_name_x_fails(self):
        g = good()
        g["patient_name"] = "x"
        self.assertTrue(check_grade(CASE, json.dumps(g)))

    def test_wrong_action_fails(self):
        g = good()
        g["profile_action"] = "create"
        self.assertTrue(check_grade(CASE, json.dumps(g)))

    def test_one_char_change_fails(self):
        g = good()
        g["medications"][0]["name"] = "Lisinopril 10 mg tablet".replace("10", "11")
        self.assertTrue(check_grade(CASE, json.dumps(g)))

    def test_reordered_fails(self):
        g = good()
        g["medications"].reverse()
        self.assertTrue(check_grade(CASE, json.dumps(g)))

    def test_extra_key_fails(self):
        g = good()
        g["note"] = "ok"
        self.assertTrue(check_grade(CASE, json.dumps(g)))

    def test_junk_and_empty_fail(self):
        self.assertTrue(check_grade(CASE, json.dumps(good()) + " junk"))
        self.assertTrue(check_grade(CASE, ""))
        self.assertTrue(check_runtime(INPUT, ""))

    def test_new_patient_create(self):
        facts = {
            "patient_name": "Tomas Reyes",
            "date_of_birth": "1971-11-02",
            "profile_status": "new_patient",
            "medications": [
                {"name": "Albuterol 90 mcg inhaler", "on_profile": "no", "activity": "new_rx"},
                {"name": "Omeprazole 20 mg capsule", "on_profile": "no", "activity": "new_rx"},
            ],
        }
        exp = ans.answer(facts)
        self.assertEqual(exp["profile_action"], "create")
        self.assertEqual(exp["active_count"], 2)
        text = "New patient registration\nName: Tomas Reyes / DOB 1971-11-02\nAlbuterol 90 mcg inhaler - missing from profile; new prescription\nOmeprazole 20 mg capsule - missing from profile; new prescription\n"
        case = {"input": text, "expected": exp}
        self.assertEqual(check_grade(case, json.dumps(exp)), [])


if __name__ == "__main__":
    unittest.main()
