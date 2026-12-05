import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1343" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1343_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

EXPECTED = {
    "total_repairs": 1,
    "repairs": [
        {"item_type": "wristwatch", "serial_number": "SN-44817-QX", "model_number": "MK-220",
         "work_performed": "battery replacement", "charge_dollars": 22.5}
    ],
}
CASE = {"input": "log", "expected": EXPECTED}


class TestS1343(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(EXPECTED)
        self.assertEqual(check_grade(CASE, out), [])

    def test_wrong_serial_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["repairs"][0]["serial_number"] = "sn-44817-qx"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_charge_string_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["repairs"][0]["charge_dollars"] = "22.5"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_count_fails(self):
        bad = json.loads(json.dumps(EXPECTED))
        bad["total_repairs"] = 2
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
