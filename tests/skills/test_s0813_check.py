import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "skills" / "s0813" / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


check = _load("check")
ans = _load("answer")

FACTS = {
    "patient_id": "PT-40817",
    "tests": [
        {"name": "Near Point of Convergence", "eye": "both_eyes", "value": 12, "normal_min": 0, "normal_max": 10},
        {"name": "Distance Visual Acuity (logMAR)", "eye": "right_eye", "value": 0.2, "normal_min": -0.1, "normal_max": 0.2},
        {"name": "Amplitude of Accommodation", "eye": "left_eye", "value": 6, "normal_min": 8, "normal_max": 14},
    ],
}
INPUT = (
    "ORTHOPTIC ASSESSMENT - Harbor Eye Clinic\nPatient ID: PT-40817\n"
    "Near Point of Convergence | OU | 12 cm | ref 0 - 10\n"
    "Distance Visual Acuity (logMAR) | OD | 0.2 | ref -0.1 to 0.2\n"
    "Amplitude of Accommodation | OS | 6 D | ref 8 - 14\n"
)
EXPECTED = ans.answer(FACTS)
CASE = {"input": INPUT, "expected": EXPECTED}


class T(unittest.TestCase):
    def test_expected_values(self):
        self.assertEqual([r["status"] for r in EXPECTED["results"]], ["above_range", "within_range", "below_range"])
        self.assertEqual(EXPECTED["abnormal_count"], 2)
        self.assertEqual(EXPECTED["impression"], "multiple_abnormal_findings")

    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, json.dumps(EXPECTED)), [])
        self.assertEqual(check.check_grade(CASE, "```json\n" + json.dumps(EXPECTED) + "\n```"), [])

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))

    def test_junk_fails(self):
        self.assertTrue(check.check_grade(CASE, json.dumps(EXPECTED) + " x"))

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"][1]["status"] = "above_range"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_wrong_eye_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"][0]["eye"] = "left_eye"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_dropped_key_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        del bad["impression"]
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["abnormal_count"] = "2"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_bool_count_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["abnormal_count"] = True
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_inconsistent_impression_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["impression"] = "normal_findings"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_changed_name_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"][0]["test"] = "Near point of convergence"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_patient_x_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["patient_id"] = "x"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_limits_are_within(self):
        f = {"patient_id": "A-1", "tests": [
            {"name": "T", "eye": "both_eyes", "value": 10, "normal_min": 10, "normal_max": 10}]}
        self.assertEqual(ans.answer(f)["results"][0]["status"], "within_range")


if __name__ == "__main__":
    unittest.main()
