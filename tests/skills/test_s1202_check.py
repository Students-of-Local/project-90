import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1202" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1202_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Site: Harbor Supply Co. LT-0417: 120 units, Grade A, steel, net 850.5 kg, test PASS, unit value $4.25.",
    "expected": {
        "site": "Harbor Supply Co",
        "lots": [{"lot_id": "LT-0417", "quantity": 120, "quality": "grade_a", "material": "steel", "weight_kg": 850.5, "test_result": "pass", "value": 510.0}],
        "total_quantity": 120,
        "total_weight_kg": 850.5,
        "total_value": 510.0,
    },
}

GOOD = '{"site": "Harbor Supply Co", "lots": [{"lot_id": "LT-0417", "quantity": 120, "quality": "grade_a", "material": "steel", "weight_kg": 850.5, "test_result": "pass", "value": 510.0}], "total_quantity": 120, "total_weight_kg": 850.5, "total_value": 510.0}'


class S1202CheckTests(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_fenced_output_fails_runtime(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_total_fails(self):
        bad = GOOD.replace('"total_value": 510.0', '"total_value": 511.0')
        self.assertTrue(check.check_grade(CASE, bad))

    def test_string_quantity_fails(self):
        bad = GOOD.replace('"quantity": 120', '"quantity": "120"')
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_site_fails(self):
        bad = GOOD.replace('Harbor Supply Co', 'Harbor Supply')
        self.assertTrue(check.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
