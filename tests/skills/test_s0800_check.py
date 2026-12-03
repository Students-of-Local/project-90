import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0800" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0800_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_runtime = _mod.check_runtime
check_grade = _mod.check_grade

EXPECTED = {
    "addressee": "Dr. Maren Okafor",
    "patient_ref": "NR-30982",
    "study_type": "Nerve Conduction Study",
    "study_date": "2026-02-11",
    "results": [
        {"name": "Median motor distal latency", "value": 6.8, "unit": "ms", "status": "normal"},
        {"name": "Ulnar sensory amplitude", "value": 4.1, "unit": "uV", "status": "abnormal"},
    ],
    "overall_impression": "abnormal",
}
CASE = {"input": "x", "expected": EXPECTED}


class TestS0800Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_value_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"][0]["value"] = 6.9
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"][1]["value"] = "4.1"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_status_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["results"][0]["status"] = "borderline"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
