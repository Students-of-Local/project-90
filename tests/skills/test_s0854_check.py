import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0854" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0854_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXPECTED = {
    "patient_id": "PT-44817",
    "exam_type": "MRI Lumbar Spine",
    "body_region": "lumbar spine",
    "contrast_required": False,
    "order_complete": True,
    "safety_screen_status": "cleared",
    "confirmation_status": "confirmed",
}
CASE = {"input": "order text", "expected": EXPECTED}


class TestS0854Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_flagged_screen_confirmed_fails(self):
        bad = dict(EXPECTED, safety_screen_status="needs_review", confirmation_status="confirmed")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_contrast_as_string_fails(self):
        bad = dict(EXPECTED, contrast_required="false")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_patient_case_fails(self):
        bad = dict(EXPECTED, patient_id="pt-44817")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
