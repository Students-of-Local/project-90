import importlib.util
import json
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[2] / "skills" / "s0551" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s0551_check", CHECK)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
check_runtime = mod.check_runtime
check_grade = mod.check_grade

CASE = {
    "input": "Scene: Tarn Ridge Scene 4. Skew bias 12.5. Atmospheric path radiance 40.0. Transmittance 0.85. Bands: B2 Blue raw 812.0; B3 Green raw 1043.5.",
    "expected": {
        "scene": "Tarn Ridge Scene 4",
        "corrected_bands": [
            {"band_name": "B2 Blue", "corrected_value": 893.5294},
            {"band_name": "B3 Green", "corrected_value": 1182.3529},
        ],
    },
}


class TestS0551(unittest.TestCase):
    def test_valid_passes(self):
        good = json.dumps({
            "scene": "Tarn Ridge Scene 4",
            "corrected_bands": [
                {"band_name": "B2 Blue", "corrected_value": 893.5294},
                {"band_name": "B3 Green", "corrected_value": 1182.3529},
            ],
        })
        self.assertEqual(check_grade(CASE, good), [])

    def test_wrong_value_fails(self):
        bad = json.dumps({
            "scene": "Tarn Ridge Scene 4",
            "corrected_bands": [
                {"band_name": "B2 Blue", "corrected_value": 904.1176},
                {"band_name": "B3 Green", "corrected_value": 1182.3529},
            ],
        })
        self.assertTrue(check_grade(CASE, bad))

    def test_missing_band_fails(self):
        bad = json.dumps({
            "scene": "Tarn Ridge Scene 4",
            "corrected_bands": [{"band_name": "B2 Blue", "corrected_value": 893.5294}],
        })
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_runtime(CASE["input"], ""))


if __name__ == "__main__":
    unittest.main()
