import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0831" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0831_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade


CASE = {
    "input": "Patient: Harbor View Clinic Case 4\nInterventricular septum 1.4 cm (ref 0.6-1.1 cm)",
    "expected": {
        "patient_label": "Harbor View Clinic Case 4",
        "abnormalities": [{"name": "Interventricular septum", "direction": "high"}],
    },
}


class TestS0831Check(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_direction_fails(self):
        bad = json.dumps({"patient_label": "Harbor View Clinic Case 4", "abnormalities": [{"name": "Interventricular septum", "direction": "low"}]})
        self.assertTrue(check_grade(CASE, bad))

    def test_missing_abnormality_fails(self):
        bad = json.dumps({"patient_label": "Harbor View Clinic Case 4", "abnormalities": []})
        self.assertTrue(check_grade(CASE, bad))

    def test_lowercased_label_fails(self):
        bad = json.dumps({"patient_label": "harbor view clinic case 4", "abnormalities": [{"name": "Interventricular septum", "direction": "high"}]})
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_non_json_fails(self):
        self.assertTrue(check_grade(CASE, "Interventricular septum is high"))


if __name__ == "__main__":
    unittest.main()
