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
    "input": "40 samples, 4 failed QC, 1000 features, 100 low signal, signal sum 9000, microarray.",
    "expected": {"dataset_type": "microarray", "samples_retained": 36, "features_retained": 900, "mean_signal": 10.0},
}

GOOD = json.dumps(CASE["expected"])


class TestS0533(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_count_fails(self):
        bad = json.dumps({**CASE["expected"], "samples_retained": 37})
        self.assertTrue(check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = json.dumps({**CASE["expected"], "features_retained": "900"})
        self.assertTrue(check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = json.dumps({**CASE["expected"], "note": "x"})
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
