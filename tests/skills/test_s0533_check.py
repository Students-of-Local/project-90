import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0533" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0533_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade

CASE = {
    "input": "microarray dataset",
    "expected": {
        "dataset_type": "microarray",
        "sample_count": 4,
        "feature_count": 1000,
        "group_sizes": [{"group": "case", "n": 2}, {"group": "control", "n": 2}],
        "mean_quality_score": 0.85,
        "quality_status": "pass",
    },
}


class TestS0533(unittest.TestCase):
    def good(self):
        return json.dumps(CASE["expected"])

    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, self.good()), [])

    def test_wrong_status_fails(self):
        bad = dict(CASE["expected"], quality_status="fail")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_string_count_fails(self):
        bad = dict(CASE["expected"], sample_count="4")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))

    def test_junk_appended_fails(self):
        self.assertTrue(check_grade(CASE, self.good() + "x"))


if __name__ == "__main__":
    unittest.main()
