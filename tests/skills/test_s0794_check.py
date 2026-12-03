import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0794" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0794_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

GOOD = {
    "procedure_name": "CT Abdomen Pelvis with Contrast",
    "modality": "CT",
    "performed_date": "2026-02-11",
    "indication": "Abdominal pain, rule out appendicitis",
    "technique_note": "Portal venous phase, weight-based IV contrast",
    "contrast_given": "yes",
    "interpretation_category": "normal",
    "key_finding": "No acute abnormality identified.",
    "outcome_status": "completed",
    "followup_recommended": "no",
}

CASE = {"input": "x", "expected": GOOD}


class S0794CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(GOOD)), [])

    def test_missing_key_fails(self):
        bad = dict(GOOD)
        del bad["outcome_status"]
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_modality_fails(self):
        bad = dict(GOOD, modality="MRI")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_contrast_flipped_fails(self):
        bad = dict(GOOD, contrast_given="no")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_date_fails(self):
        bad = dict(GOOD, performed_date="02/11/2026")
        self.assertTrue(check_runtime("x", json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = dict(GOOD, extra="y")
        self.assertTrue(check_runtime("x", json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check_runtime("x", "```json\n{}\n```"))


if __name__ == "__main__":
    unittest.main()
