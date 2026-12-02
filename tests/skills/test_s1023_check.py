import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1023" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1023_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

CASE = {
    "input": "Harbor Supply Co, PO-44817, materials: 40 wire at 3.5, 12 brackets at 2.25",
    "expected": {
        "customer": "Harbor Supply Co",
        "order_ref": "PO-44817",
        "department": "materials_fulfillment",
        "line_count": 2,
        "total": 167.0,
    },
}

GOOD = '{"customer": "Harbor Supply Co", "order_ref": "PO-44817", "department": "materials_fulfillment", "line_count": 2, "total": 167.0}'


class TestS1023Check(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_department_fails(self):
        bad = GOOD.replace("materials_fulfillment", "merchandise_fulfillment")
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_quantity_sum_as_line_count_fails(self):
        bad = GOOD.replace('"line_count": 2', '"line_count": 52')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))

    def test_string_number_fails(self):
        bad = GOOD.replace('"line_count": 2', '"line_count": "2"')
        self.assertTrue(chk.check_grade(CASE, bad))


if __name__ == "__main__":
    unittest.main()
