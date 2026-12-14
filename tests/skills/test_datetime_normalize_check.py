import importlib.util
import unittest
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parents[2] / "skills" / "datetime-normalize" / "scripts"
)


def _load_check():
    spec = importlib.util.spec_from_file_location(
        "datetime_normalize_check", SCRIPTS / "check.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_render():
    spec = importlib.util.spec_from_file_location(
        "datetime_normalize_render", SCRIPTS / "render.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHECK = _load_check()
RENDER = _load_render()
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


class RendererTests(unittest.TestCase):
    def _card(self, date_text, time_text="10:00:00", relative="", now_date="", tz="America/New_York"):
        return {
            "date": date_text,
            "now_date": now_date,
            "relative": relative,
            "time": time_text,
            "tz": tz,
            "abbr": "",
        }

    def test_month_name_date_renders(self):
        rendered, fix = RENDER.render_card(self._card("November 1, 2026"))
        self.assertIsNone(fix)
        self.assertEqual(rendered, "2026-11-01T10:00:00-05:00")

    def test_day_month_year_order_renders(self):
        rendered, fix = RENDER.render_card(self._card("15 July 2026"))
        self.assertIsNone(fix)
        self.assertEqual(rendered, "2026-07-15T10:00:00-04:00")

    def test_weekday_label_before_month_date_is_ignored(self):
        rendered, fix = RENDER.render_card(self._card("Sunday, November 1, 2026"))
        self.assertIsNone(fix)
        self.assertEqual(rendered, "2026-11-01T10:00:00-05:00")

    def test_missing_year_copies_year_from_now_date(self):
        rendered, fix = RENDER.render_card(self._card("July 15", now_date="2026-01-02"))
        self.assertIsNone(fix)
        self.assertEqual(rendered, "2026-07-15T10:00:00-04:00")

    def test_empty_date_fix_names_iso_conversion(self):
        rendered, fix = RENDER.render_card(self._card(""))
        self.assertIsNone(rendered)
        self.assertTrue(fix.startswith("FIX:"))
        self.assertIn("YYYY-MM-DD", fix)

    def test_date_in_now_date_key_is_rejected_with_fix(self):
        rendered, fix = RENDER.render_card(self._card("", now_date="2026-12-25"))
        self.assertIsNone(rendered)
        self.assertTrue(fix.startswith("FIX:"))
        self.assertIn("`now_date`", fix)

    def test_impossible_named_date_is_rejected(self):
        rendered, fix = RENDER.render_card(self._card("February 30, 2026"))
        self.assertIsNone(rendered)
        self.assertTrue(fix.startswith("FIX:"))


if __name__ == "__main__":
    unittest.main()
