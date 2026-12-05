import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0823" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0823_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

EXP = {"patient": "Harbor Supply Co", "eye": "OD", "sphere": -3.79, "cylinder": -1.36, "axis": 90}
CASE = {"input": "x", "expected": EXP}


class T(unittest.TestCase):
    def test_good(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXP)), [])

    def test_bad_axis_string(self):
        bad = dict(EXP, axis="90")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_sphere(self):
        bad = dict(EXP, sphere=-4.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_patient_case(self):
        bad = dict(EXP, patient="harbor supply co")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fence(self):
        self.assertTrue(check_grade(CASE, "```json\n" + json.dumps(EXP) + "\n```"))


if __name__ == "__main__":
    unittest.main()
