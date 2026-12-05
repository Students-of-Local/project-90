import importlib.util
import json
import unittest
from pathlib import Path

_P = Path(__file__).resolve().parents[2] / "skills" / "s1343" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s1343", _P)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "ignored",
    "expected": {
        "shop_name": "Tessel Horology Repairs",
        "counts": [{"timepiece_type": "wristwatch", "quantity": 1}],
        "items": [{"timepiece_type": "wristwatch", "serial_number": "WA-40213", "model_number": "Calvet 88", "work_performed": "Replaced mainspring", "charge_dollars": 145.5}],
        "total_charge_dollars": 145.5,
    },
}

GOOD = json.dumps(CASE["expected"])


class T(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))

    def test_wrong_total_fails(self):
        bad = dict(CASE["expected"], total_charge_dollars=145.0)
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = dict(CASE["expected"], total_charge_dollars="145.5")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_changed_name_fails(self):
        bad = dict(CASE["expected"], shop_name="tessel horology repairs")
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
