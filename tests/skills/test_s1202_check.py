import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1202" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1202_check", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "packet RC-1001",
    "expected": {
        "packet_id": "RC-1001",
        "total_quantity": 50,
        "total_weight_kg": 420.5,
        "failed_lots": 1,
        "grade_counts": {"A": 1, "B": 1, "C": 0, "reject": 0},
        "accepted_value": 500.0,
    },
}

GOOD = '{"packet_id": "RC-1001", "total_quantity": 50, "total_weight_kg": 420.5, "failed_lots": 1, "grade_counts": {"A": 1, "B": 1, "C": 0, "reject": 0}, "accepted_value": 500.0}'


class TestS1202(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check.check_grade(CASE, GOOD), [])

    def test_fenced_fails(self):
        self.assertTrue(check.check_grade(CASE, "```json\n" + GOOD + "\n```"))

    def test_wrong_quantity_fails(self):
        bad = GOOD.replace('"total_quantity": 50', '"total_quantity": 51')
        self.assertTrue(check.check_grade(CASE, bad))

    def test_string_number_fails(self):
        bad = GOOD.replace('"failed_lots": 1', '"failed_lots": "1"')
        self.assertTrue(check.check_grade(CASE, bad))

    def test_wrong_packet_id_fails(self):
        bad = GOOD.replace('RC-1001', 'rc-1001')
        self.assertTrue(check.check_grade(CASE, bad))

    def test_empty_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
