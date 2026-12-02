import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s0750" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s0750_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CASE = {
    "input": "WITNESS: I recieved the notice.",
    "expected": {"corrections": [{"line_no": 1, "misspelled": "recieved", "correct": "received"}]},
}


class TestS0750(unittest.TestCase):
    def test_valid_passes(self):
        good = '{"corrections": [{"line_no": 1, "misspelled": "recieved", "correct": "received"}]}'
        self.assertEqual(mod.check_grade(CASE, good), [])

    def test_empty_corrections_fails(self):
        bad = '{"corrections": []}'
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_wrong_correct_fails(self):
        bad = '{"corrections": [{"line_no": 1, "misspelled": "recieved", "correct": "x"}]}'
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_line_no_wrong_type_fails(self):
        bad = '{"corrections": [{"line_no": "1", "misspelled": "recieved", "correct": "received"}]}'
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_junk_fails(self):
        bad = 'Here: {"corrections": []}'
        self.assertTrue(mod.check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(mod.check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
