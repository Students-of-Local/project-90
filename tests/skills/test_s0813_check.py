import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0813" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0813_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime


def _case(category, interp, value=5.9):
    return {
        "input": "Serum Potassium 5.9 mmol/L, reference range 3.5-5.1.",
        "expected": {
            "test_name": "Serum Potassium",
            "measured_value": value,
            "unit": "mmol/L",
            "category": category,
            "interpretation": interp,
        },
    }


class TestS0813Check(unittest.TestCase):
    def test_valid_output_passes(self):
        case = _case("above", "abnormal-high")
        out = json.dumps({
            "test_name": "Serum Potassium",
            "measured_value": 5.9,
            "unit": "mmol/L",
            "category": "above",
            "interpretation": "abnormal-high",
        })
        self.assertEqual(check_grade(case, out), [])

    def test_wrong_category_fails(self):
        case = _case("above", "abnormal-high")
        bad = json.dumps({
            "test_name": "Serum Potassium",
            "measured_value": 5.9,
            "unit": "mmol/L",
            "category": "within",
            "interpretation": "normal",
        })
        self.assertTrue(check_grade(case, bad))

    def test_string_number_fails(self):
        case = _case("above", "abnormal-high")
        bad = json.dumps({
            "test_name": "Serum Potassium",
            "measured_value": "5.9",
            "unit": "mmol/L",
            "category": "above",
            "interpretation": "abnormal-high",
        })
        self.assertTrue(check_grade(case, bad))

    def test_not_json_fails(self):
        case = _case("above", "abnormal-high")
        self.assertTrue(check_runtime(case["input"], "not json"))

    def test_empty_output_fails(self):
        case = _case("above", "abnormal-high")
        self.assertTrue(check_grade(case, ""))


if __name__ == "__main__":
    unittest.main()
