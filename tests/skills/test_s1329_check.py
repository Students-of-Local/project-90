import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1329" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1329_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

EXPECTED = {
    "unit_id": "VLV-2209-K",
    "service_date": "2026-02-11",
    "test_results": [
        {"test_name": "Seat leakage test", "reading": 4.5, "result": "pass"},
        {"test_name": "Actuator stroke test", "reading": 12.0, "result": "fail"},
    ],
    "material_usage": [
        {"material": "Teflon seat ring", "quantity": 2},
        {"material": "O-ring kit", "quantity": 1500},
    ],
    "total_material_quantity": 1502,
    "repairs_made": [{"repair": "Replaced worn seat ring"}, {"repair": "Recalibrated positioner"}],
}
CASE = {"input": "packet", "expected": EXPECTED}


class TestS1329Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(mod.check_grade(CASE, json.dumps(EXPECTED)), [])

    def test_wrong_total_fails(self):
        bad = dict(EXPECTED, total_material_quantity=1501)
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_wrong_result_word_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["test_results"][1]["result"] = "exceeds"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_quantity_as_string_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["material_usage"][0]["quantity"] = "2"
        self.assertTrue(mod.check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
