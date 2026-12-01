import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0927" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0927_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Need 4 bottles of floor disinfectant and 6 units of microfiber mop heads.",
    "expected": {"requisition": [
        {"item": "floor disinfectant", "quantity": 4, "unit": "bottles"},
        {"item": "microfiber mop heads", "quantity": 6, "unit": "units"},
    ]},
}
GOOD = '{"requisition": [{"item": "floor disinfectant", "quantity": 4, "unit": "bottles"}, {"item": "microfiber mop heads", "quantity": 6, "unit": "units"}]}'


class TestS0927Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))

    def test_string_quantity_fails(self):
        bad = GOOD.replace("\"quantity\": 4", "\"quantity\": \"4\"")
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_wrong_item_fails(self):
        bad = GOOD.replace("floor disinfectant", "x")
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = GOOD[:-1] + ", \"note\": \"x\"}"
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_prose_fails(self):
        self.assertTrue(chk.check_grade(CASE, "Here: " + GOOD))


if __name__ == "__main__":
    unittest.main()
