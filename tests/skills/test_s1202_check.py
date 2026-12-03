import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1202" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1202_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {"record_id": "RX-40917", "material": "Copper wire spool", "quantity_units": 12,
            "net_weight_kg": 348.5, "quality_grade": "A", "test_result": "pass",
            "total_value": 495.0, "value_currency": "USD"}
CASE = {"input": "Record RX-40917 ...", "expected": EXPECTED}


def _good() -> str:
    return json.dumps(EXPECTED)


class TestS1202Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _good()), [])

    def test_wrong_total_fails(self):
        bad = dict(EXPECTED, total_value=485.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_quantity_fails(self):
        bad = dict(EXPECTED, quantity_units="12")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_material_case_fails(self):
        bad = dict(EXPECTED, material="copper wire spool")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_fenced_output_fails_runtime(self):
        self.assertTrue(check_runtime(CASE["input"], "```json\n" + _good() + "\n```"))

    def test_bad_grade_fails_runtime(self):
        bad = dict(EXPECTED, quality_grade="Z")
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
