import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0913" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0913_check", _PATH)
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

EXPECTED = {
    "outlet": "Harbor Grill",
    "business_date": "2026-03-14",
    "cash_receipts": 612.25,
    "card_receipts": 402.75,
    "other_receipts": 40.00,
    "total_receipts": 1284.50,
    "expected_cash": 841.75,
    "variance": -229.50,
    "status": "short",
}
CASE = {"input": "x", "expected": EXPECTED}
GOOD = ('{"outlet": "Harbor Grill", "business_date": "2026-03-14", "cash_receipts": 612.25, '
        '"card_receipts": 402.75, "other_receipts": 40.00, "total_receipts": 1284.50, '
        '"expected_cash": 841.75, "variance": -229.50, "status": "short"}')


class TestS0913(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(chk.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = GOOD.replace('"short"', '"over"')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_wrong_variance_fails(self):
        bad = GOOD.replace('-229.50', '-229.40')
        self.assertTrue(chk.check_grade(CASE, bad))

    def test_fenced_output_fails(self):
        self.assertTrue(chk.check_runtime("x", "```json\n" + GOOD + "\n```"))

    def test_empty_fails(self):
        self.assertTrue(chk.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
