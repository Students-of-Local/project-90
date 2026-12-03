import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0231" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0231", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "record lot 7 cert lot 8",
    "expected": {
        "matches": "no",
        "parcel_id": "P-9023",
        "discrepancies": ["lot_mismatch"],
    },
}


class TestS0231(unittest.TestCase):
    def test_valid_passes(self):
        out = '{"matches": "no", "parcel_id": "P-9023", "discrepancies": ["lot_mismatch"]}'
        self.assertEqual(check.check_grade(CASE, out), [])

    def test_wrong_match_fails(self):
        bad = '{"matches": "yes", "parcel_id": "P-9023", "discrepancies": ["lot_mismatch"]}'
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_parcel_fails(self):
        bad = '{"matches": "no", "parcel_id": "p-9023", "discrepancies": ["lot_mismatch"]}'
        self.assertTrue(check.check_grade(CASE, bad))

    def test_not_json_fails(self):
        self.assertTrue(check.check_grade(CASE, "matches: no"))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
