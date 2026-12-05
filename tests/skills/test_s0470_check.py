import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0470" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0470_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

EXPECTED = {
    "board_name": "Relay Driver",
    "units": "mm",
    "layers": [
        {"layer_name": "Top Copper", "polarity": "positive", "aperture_count": 14, "feature_count": 1382, "coordinate_span": 96.7},
    ],
}
CASE = {"input": "...", "expected": EXPECTED}


def _good():
    return json.dumps(EXPECTED)


class TestS0470Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, _good()), [])

    def test_wrong_span_fails(self):
        bad = json.loads(_good())
        bad["layers"][0]["coordinate_span"] = 96.8
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = json.loads(_good())
        bad["layers"][0]["feature_count"] = "1382"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_polarity_fails(self):
        bad = json.loads(_good())
        bad["layers"][0]["polarity"] = "negative"
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_runtime_flags_bad_units(self):
        bad = json.loads(_good())
        bad["units"] = "inch"
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
