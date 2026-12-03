import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0617" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0617_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

EXPECTED = {
    "library_name": "Harbor Street Branch",
    "net_circulation": 24,
    "materials_off_shelf": 139,
    "equipment_out_of_service": 3,
    "equipment_status": "some_out_of_service",
}
CASE = {"input": "log", "expected": EXPECTED}


class TestS0617Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_number_fails(self):
        bad = dict(EXPECTED, net_circulation=25)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(EXPECTED, materials_off_shelf="139")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_bad_status_fails(self):
        bad = dict(EXPECTED, equipment_status="mostly_fine")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
