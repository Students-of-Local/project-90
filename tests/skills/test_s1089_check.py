import importlib.util
import unittest
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "skills" / "s1089" / "scripts" / "check.py"
_spec = importlib.util.spec_from_file_location("s1089_check", _PATH)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)
check_grade = mod.check_grade

CASE = {
    "input": "Case CS-40213. Problem: double charge on invoice. Changes: Refund issued (applied); Update billing address (not applied). Verification: Dana Whitfield confirmed the fix.",
    "expected": {"case_id": "CS-40213", "problem_category": "billing", "changes_applied": 1, "resolution_status": "resolved"},
}

GOOD = '{"case_id": "CS-40213", "problem_category": "billing", "changes_applied": 1, "resolution_status": "resolved"}'


class S1089CheckTests(unittest.TestCase):
    def test_valid_output_passes(self):
        self.assertEqual(check_grade(CASE, GOOD), [])

    def test_wrong_count_fails(self):
        bad = GOOD.replace('"changes_applied": 1', '"changes_applied": 2')
        self.assertTrue(check_grade(CASE, bad))

    def test_wrong_status_fails(self):
        bad = GOOD.replace('"resolved"}', '"not_checked"}')
        self.assertTrue(check_grade(CASE, bad))

    def test_string_count_fails(self):
        bad = GOOD.replace('"changes_applied": 1', '"changes_applied": "1"')
        self.assertTrue(check_grade(CASE, bad))

    def test_extra_key_fails(self):
        bad = GOOD[:-1] + ', "note": "x"}'
        self.assertTrue(check_grade(CASE, bad))

    def test_empty_output_fails(self):
        self.assertTrue(check_grade(CASE, ""))


if __name__ == "__main__":
    unittest.main()
