import importlib.util
import json
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "cms1500-claim" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("cms1500_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

GOOD = json.dumps({
    "patient": "Ana Reyes", "payer": "Northwind Health", "date_of_service": "2024-03-04",
    "lines": [{"cpt": "99213", "charge": "120.00"}, {"cpt": "36415", "charge": "15.50"}],
    "total_charge": "135.50", "patient_copay": "27.10",
})
CASE = {"input": "encounter", "expected": {
    "patient": "Ana Reyes", "payer": "Northwind Health", "date_of_service": "2024-03-04",
    "lines": [{"cpt": "99213", "charge": "120.00"}, {"cpt": "36415", "charge": "15.50"}],
    "total_charge": "135.50", "copay_rate": 0.20,
}}


class CMS1500ClaimCheck(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(chk.check_runtime("encounter", GOOD), [])
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_runtime("encounter", "```json\n" + GOOD + "\n```"))

    def test_wrong_total_fails(self):
        bad = json.loads(GOOD)
        bad["total_charge"] = "100.00"
        self.assertTrue(chk.check_runtime("encounter", json.dumps(bad)))

    def test_copay_on_first_line_only_fails_grade(self):
        bad = json.loads(GOOD)
        bad["patient_copay"] = "24.00"
        self.assertTrue(chk.check_grade(CASE, json.dumps(bad)))

    def test_currency_symbol_fails(self):
        bad = json.loads(GOOD)
        bad["total_charge"] = "$135.50"
        self.assertTrue(chk.check_runtime("encounter", json.dumps(bad)))

    def test_extra_field_fails(self):
        bad = json.loads(GOOD)
        bad["notes"] = "x"
        self.assertTrue(chk.check_runtime("encounter", json.dumps(bad)))


if __name__ == "__main__":
    unittest.main()
