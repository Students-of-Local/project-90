import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0555" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0555_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "PT-07, scene SCN-2291: 41 15 22.5 N, 96 2 10.8 W, WGS84",
    "expected": {"points": [{"point_id": "PT-07", "latitude": 41.25625, "longitude": -96.036333, "datum": "WGS84", "scene_id": "SCN-2291"}]},
}

GOOD = json.dumps({"points": [{"point_id": "PT-07", "latitude": 41.25625, "longitude": -96.036333, "datum": "WGS84", "scene_id": "SCN-2291"}]})


class TestS0555(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_wrong_sign_fails(self):
        bad = json.loads(GOOD)
        bad["points"][0]["longitude"] = 96.036333
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_lowercase_id_fails(self):
        bad = json.loads(GOOD)
        bad["points"][0]["point_id"] = "pt-07"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_string_number_fails(self):
        bad = json.loads(GOOD)
        bad["points"][0]["latitude"] = "41.25625"
        self.assertTrue(check.check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check.check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
