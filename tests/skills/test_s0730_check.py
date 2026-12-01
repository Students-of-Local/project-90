import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0730" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("check_s0730", _PATH)
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

CASE = {
    "input": "Clip Harbor_B_roll at 24 fps, start 01:00:10:00, end 01:00:12:12, reported 2.5 seconds.",
    "expected": {"clip_name": "Harbor_B_roll", "duration_seconds": 2.5, "time_codes_consistent": True},
}


class TestS0730Check(unittest.TestCase):
    def test_valid_output_passes(self):
        good = '{"clip_name": "Harbor_B_roll", "duration_seconds": 2.5, "time_codes_consistent": true}'
        self.assertEqual(check.check_grade(CASE, good), [])

    def test_wrong_duration_fails(self):
        bad = '{"clip_name": "Harbor_B_roll", "duration_seconds": 2.4, "time_codes_consistent": true}'
        self.assertTrue(check.check_grade(CASE, bad))

    def test_string_boolean_fails(self):
        bad = '{"clip_name": "Harbor_B_roll", "duration_seconds": 2.5, "time_codes_consistent": "true"}'
        self.assertTrue(check.check_grade(CASE, bad))

    def test_fenced_output_fails(self):
        bad = '```json\n{"clip_name": "Harbor_B_roll", "duration_seconds": 2.5, "time_codes_consistent": true}\n```'
        self.assertTrue(check.check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
