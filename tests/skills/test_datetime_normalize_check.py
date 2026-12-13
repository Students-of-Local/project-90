import importlib.util
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2] / "skills" / "datetime-normalize" / "scripts"
)


def _load():
    spec = importlib.util.spec_from_file_location(
        "datetime_normalize_check", SCRIPTS / "check.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load()
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade

INPUT = "TZ: America/New_York\nTEXT: March 8, 2026 5:00pm"
EXPECTED = "2026-03-08T17:00:00-04:00"
CASE = {"id": "t", "input": INPUT, "expected": EXPECTED}


class RuntimeTests(unittest.TestCase):
    def test_valid_timestamp_passes(self):
        self.assertEqual(check_runtime(INPUT, EXPECTED), [])

    def test_utc_numeric_offset_passes(self):
        self.assertEqual(
            check_runtime(
                "TZ: UTC\nTEXT: 2026-01-15 09:00", "2026-01-15T09:00:00+00:00"
            ),
            [],
        )

    def test_empty_output_fails(self):
        self.assertTrue(check_runtime(INPUT, ""))

    def test_prose_output_fails(self):
        self.assertTrue(
            check_runtime(INPUT, "The answer is 2026-03-08T17:00:00-04:00.")
        )

    def test_fenced_output_fails(self):
        self.assertTrue(check_runtime(INPUT, "```\n2026-03-08T17:00:00-04:00\n```"))

    def test_z_suffix_fails(self):
        self.assertTrue(check_runtime(INPUT, "2026-03-08T21:00:00Z"))

    def test_multiline_output_fails(self):
        self.assertTrue(check_runtime(INPUT, "2026-03-08T17:00:00-04:00\nthat's it"))

    def test_invalid_calendar_date_fails(self):
        self.assertTrue(check_runtime(INPUT, "2026-02-30T17:00:00-04:00"))

    def test_fractional_seconds_fail(self):
        self.assertTrue(check_runtime(INPUT, "2026-03-08T17:00:00.000-04:00"))

    def test_offset_out_of_range_fails(self):
        self.assertTrue(check_runtime(INPUT, "2026-03-08T17:00:00+15:00"))

    def test_missing_offset_fails(self):
        self.assertTrue(check_runtime(INPUT, "2026-03-08T17:00:00"))


class GradeTests(unittest.TestCase):
    def test_exact_answer_passes(self):
        self.assertEqual(check_grade(CASE, EXPECTED), [])

    def test_trailing_whitespace_passes(self):
        self.assertEqual(check_grade(CASE, EXPECTED + "\n"), [])

    def test_wrong_offset_fails(self):
        errors = check_grade(CASE, "2026-03-08T17:00:00-05:00")
        self.assertTrue(errors)
        self.assertTrue(any(err.startswith("FAIL") for err in errors))

    def test_wrong_time_fails(self):
        self.assertTrue(check_grade(CASE, "2026-03-08T15:00:00-04:00"))

    def test_right_tokens_wrong_wall_clock_fails(self):
        # 17:00 UTC is a plausible-but-wrong answer; grade must not accept it.
        self.assertTrue(check_grade(CASE, "2026-03-08T17:00:00+00:00"))

    def test_shape_error_surfaces_in_grade(self):
        self.assertTrue(check_grade(CASE, "2026-03-08T17:00:00Z"))


if __name__ == "__main__":
    unittest.main()
