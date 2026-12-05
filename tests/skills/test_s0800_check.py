import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0800" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0800_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Patient PT-40213, EEG study. 12 values measured, 0 outside range.",
    "expected": {
        "patient_id": "PT-40213",
        "test_type": "EEG",
        "summary_status": "normal",
        "abnormal_findings_count": 0,
        "report_text": "Background within normal limits; no epileptiform discharges.",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0800Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], summary_status="abnormal")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = dict(CASE["expected"], abnormal_findings_count="0")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_report_text_fails(self):
        bad = dict(CASE["expected"], report_text="x")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + GOOD + "\n```"))


if __name__ == "__main__":
    unittest.main()
