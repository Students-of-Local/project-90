import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0868" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0868_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "Header: Patient: Marisol Quintero, MRN K-40817, Date of service 02/11/2026, Dr. Hollis Brandt. Operative report, delivery: electronic.",
    "expected": {
        "patient_name": "Marisol Quintero",
        "record_number": "K-40817",
        "encounter_date": "2026-02-11",
        "physician_name": "Hollis Brandt",
        "report_type": "operative",
        "report_text": "Procedure performed: laparoscopic cholecystectomy. Findings unremarkable.",
        "delivery_channel": "electronic",
        "status": "pending_signature",
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS0868Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_record_fails(self):
        bad = dict(CASE["expected"], record_number="K-4081")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_type_fails(self):
        bad = dict(CASE["expected"], delivery_channel=1)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
