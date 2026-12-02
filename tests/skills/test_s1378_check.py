import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1378" / "scripts" / "check.py"
spec = importlib.util.spec_from_file_location("s1378_check", _PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
check_grade = mod.check_grade
check_runtime = mod.check_runtime

CASE = {
    "input": "Batch Solvent Blend A, target 500 kg, Base Resin 60%, Stabilizer 40%, loss 5% of charged.",
    "expected": {
        "product": "Solvent Blend A",
        "charged_kg": 526.3158,
        "ingredients": [
            {"name": "Base Resin", "required_kg": 315.7895},
            {"name": "Stabilizer", "required_kg": 210.5263},
        ],
    },
}


class TestS1378Check(unittest.TestCase):
    def test_valid_passes(self):
        out = json.dumps(CASE["expected"])
        self.assertEqual(check_grade(CASE, out), [])

    def test_not_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "not json"))

    def test_wrong_charged_fails(self):
        bad = dict(CASE["expected"], charged_kg=500.0)
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_product_fails(self):
        bad = dict(CASE["expected"], product="x")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_ingredient_fails(self):
        bad = dict(CASE["expected"], ingredients=CASE["expected"]["ingredients"][:1])
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
