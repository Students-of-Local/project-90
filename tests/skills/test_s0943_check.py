import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0943" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0943_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "",
    "expected": {
        "facility": "Pinecrest Court",
        "party": "Ilse Varga",
        "date": "2026-04-11",
        "start_time": "10:00",
        "end_time": "11:00",
        "status": "conflict",
    },
}

GOOD = '{"facility": "Pinecrest Court", "party": "Ilse Varga", "date": "2026-04-11", "start_time": "10:00", "end_time": "11:00", "status": "conflict"}'


class TestS0943(unittest.TestCase):
    def test_valid_passes(self):
        self.assertEqual(mod.check_grade(CASE, GOOD), [])

    def test_wrong_status_fails(self):
        bad = GOOD.replace('"conflict"}', '"booked"}')
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_wrong_end_time_fails(self):
        bad = GOOD.replace('"11:00"', '"10:59"')
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_facility_changed_fails(self):
        bad = GOOD.replace('"Pinecrest Court"', '"x"')
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))

    def test_not_json_fails(self):
        self.assertTrue(mod.check_grade(CASE, "booked"))


if __name__ == "__main__":
    unittest.main()
