import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0823" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0823_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "facts",
    "expected": {
        "patient_name": "Harbor Supply Co",
        "eye": "OD",
        "corrected_sphere": -4.13,
        "corrected_cylinder": -1.0,
        "corrected_axis": 90,
    },
}


class TestS0823(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(mod.check_grade(CASE, out), [])

    def test_wrong_sphere_fails(self):
        bad = dict(CASE["expected"], corrected_sphere=-4.0)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_name_case_fails(self):
        bad = dict(CASE["expected"], patient_name="HARBOR SUPPLY CO")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_bad_type_fails(self):
        bad = dict(CASE["expected"], corrected_axis="90")
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
