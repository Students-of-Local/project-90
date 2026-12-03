import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0823" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0823_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Eye OD, sphere -2.25, cylinder -0.75, axis 90, vertex 12.0 to 13.5 mm.",
    "expected": {"eye": "OD", "sphere": -2.5, "cylinder": -0.75, "axis": 90},
}


class TestS0823Check(unittest.TestCase):
    def test_valid_output_passes(self):
        out = json.dumps({"eye": "OD", "sphere": -2.5, "cylinder": -0.75, "axis": 90})
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_sign_fails(self):
        out = json.dumps({"eye": "OD", "sphere": 2.5, "cylinder": -0.75, "axis": 90})
        self.assertTrue(check_grade(CASE, out))

    def test_string_number_fails(self):
        out = json.dumps({"eye": "OD", "sphere": "-2.5", "cylinder": -0.75, "axis": 90})
        self.assertTrue(check_grade(CASE, out))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_extra_key_fails(self):
        out = json.dumps({"eye": "OD", "sphere": -2.5, "cylinder": -0.75, "axis": 90, "x": 1})
        self.assertTrue(check_runtime(CASE["input"], out))


if __name__ == "__main__":
    unittest.main()
