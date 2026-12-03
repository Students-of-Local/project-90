import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1343" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1343_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_runtime = mod.check_runtime
check_grade = mod.check_grade

CASE = {
    "input": "Log for Lindqvist Time Works. Pocket watch model PW-4410 serial SN88213, mainspring replaced, charge $85.00.",
    "expected": {
        "shop_name": "Lindqvist Time Works",
        "repairs": [
            {"timepiece_type": "pocket watch", "model_number": "PW-4410", "serial_number": "SN88213", "work_performed": "mainspring replacement", "charge_dollars": 85.0}
        ],
    },
}

GOOD = json.dumps(CASE["expected"])


class TestS1343Check(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_non_json_fails(self):
        self.assertTrue(check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_charge_fails(self):
        bad = json.loads(GOOD)
        bad["repairs"][0]["charge_dollars"] = 58.0
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_charge_as_string_fails(self):
        bad = json.loads(GOOD)
        bad["repairs"][0]["charge_dollars"] = "85.0"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_changed_serial_case_fails(self):
        bad = json.loads(GOOD)
        bad["repairs"][0]["serial_number"] = "sn88213"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_invalid_enum_fails_runtime(self):
        bad = json.loads(GOOD)
        bad["repairs"][0]["timepiece_type"] = "watch"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_extra_key_fails(self):
        bad = json.loads(GOOD)
        bad["notes"] = "x"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
