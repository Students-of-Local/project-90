import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0997" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0997_check", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check_grade = _mod.check_grade
check_runtime = _mod.check_runtime

CASE = {
    "input": "Customer Harbor Supply Co ordered Spectra 400 on 2026-02-10.",
    "expected": {
        "customer": "Harbor Supply Co",
        "product": "Spectra 400",
        "estimated_delivery_date": "2026-02-26",
        "warranty_summary": "2 years parts and labor",
        "service_contract": "included",
    },
}


class CheckTest(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check_grade(CASE, json.dumps(CASE["expected"])), [])

    def test_wrong_date_fails(self):
        bad = dict(CASE["expected"], estimated_delivery_date="2026-02-25")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_wrong_contract_word_fails(self):
        bad = dict(CASE["expected"], service_contract="yes")
        self.assertTrue(check_grade(CASE, json.dumps(bad)))

    def test_missing_key_fails(self):
        bad = dict(CASE["expected"])
        del bad["warranty_summary"]
        self.assertTrue(check_runtime(CASE["input"], json.dumps(bad)))

    def test_not_json_fails(self):
        self.assertTrue(check_runtime(CASE["input"], "not json"))


if __name__ == "__main__":
    unittest.main()
