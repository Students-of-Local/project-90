import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1363" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1363_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "batch_id": "RB-0412",
    "product_name": "Almond Blend",
    "product_type": "roasted",
    "line": "Roaster 2",
    "weight_kg": 233.5,
    "units_processed": 48,
    "start_time": "06:15",
    "end_time": "09:40",
    "temperature_c": 182.0,
}
CASE = {"input": "Batch RB-0412 | Almond Blend | Roaster 2", "expected": EXPECTED}


def _out(**changes):
    d = dict(EXPECTED)
    d.update(changes)
    return json.dumps(d)


class TestS1363Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, _out()), [])

    def test_wrong_batch_id_fails(self):
        self.assertTrue(check_grade(CASE, _out(batch_id="RB-0421")))

    def test_wrong_product_name_case_fails(self):
        self.assertTrue(check_grade(CASE, _out(product_name="almond blend")))

    def test_wrong_weight_fails(self):
        self.assertTrue(check_grade(CASE, _out(weight_kg=233.4)))

    def test_string_number_fails(self):
        self.assertTrue(check_grade(CASE, _out(units_processed="48")))

    def test_float_units_fails(self):
        self.assertTrue(check_runtime(CASE["input"], _out(units_processed=48.4)))

    def test_bad_time_format_fails(self):
        self.assertTrue(check_runtime(CASE["input"], _out(start_time="6:15")))

    def test_wrong_product_type_fails(self):
        self.assertTrue(check_grade(CASE, _out(product_type="baked")))

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
