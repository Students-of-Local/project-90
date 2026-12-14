"""Unit tests for the cron-schedule-audit renderer and checker.

Proves every dev and held-out brief round-trips through the renderer to its expected health
report, that the 5-field cron parser handles stars, steps, ranges, comma lists, Sunday 0/7,
DOM-versus-DOW OR semantics, month rollover, and leap years, that the age, RPO, failure, and
status rules hold at their boundaries, and that broken or wrong artifacts fail both layers.
"""

import importlib.util
import json
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "cron-schedule-audit"
SCRIPTS = SKILL / "scripts"
DEV = SKILL / "evals" / "dev.jsonl"
HELDOUT = SKILL / "evals" / "heldout.jsonl"
CARD_KEYS = (
    "job_id",
    "cron_expr",
    "now_utc",
    "last_success_utc",
    "max_age_hours",
    "next_count",
    "exit_code",
)


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("cron_schedule_audit_render", SCRIPTS / "render.py")
CHECK = _load("cron_schedule_audit_check", SCRIPTS / "check.py")

render = RENDER.render_card_json
parse_cron = RENDER.parse_cron
next_runs = RENDER.next_runs
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade


def _rows(path):
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


DEV_CASES = _rows(DEV)
HELDOUT_CASES = _rows(HELDOUT)
ALL_CASES = DEV_CASES + HELDOUT_CASES


def _brief_value(text, label):
    wanted = label.lower()
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        if not sep:
            continue
        key = key.split("(", 1)[0].strip().lower()
        if key == wanted:
            return value.strip()
    return None


def _card_from_brief(text):
    card = {
        "job_id": _brief_value(text, "Job ID"),
        "cron_expr": _brief_value(text, "Cron"),
        "now_utc": _brief_value(text, "Now"),
        "max_age_hours": float(_brief_value(text, "Max age hours")),
    }
    last = _brief_value(text, "Last success")
    card["last_success_utc"] = "" if last.lower() == "never" else last
    count = _brief_value(text, "Next count")
    if count is not None:
        card["next_count"] = int(count)
    exit_code = _brief_value(text, "Exit code")
    if exit_code is not None:
        card["exit_code"] = int(exit_code)
    return card


def _card(**overrides):
    base = {
        "job_id": "test-job",
        "cron_expr": "0 2 * * *",
        "now_utc": "2026-12-13T12:00:00Z",
        "last_success_utc": "2026-12-13T10:00:00Z",
        "max_age_hours": 2,
        "next_count": 3,
        "exit_code": 0,
    }
    base.update(overrides)
    return json.dumps(base)


def _artifact(**overrides):
    payload = {
        "job_id": "test-job",
        "cron_expr": "0 2 * * *",
        "status": "healthy",
        "rpo_breached": False,
        "last_run_failed": False,
        "age_hours": 2.0,
        "next_runs_utc": [
            "2026-12-14T02:00:00Z",
            "2026-12-15T02:00:00Z",
            "2026-12-16T02:00:00Z",
        ],
        "cadence_summary": "daily at 02:00 UTC",
    }
    payload.update(overrides)
    return json.dumps(payload)


def _runs(expr, now_text, count=3):
    parsed, err = parse_cron(expr)
    assert err is None, (expr, err)
    now, err = RENDER._parse_stamp(now_text, "now_utc")
    assert err is None, (now_text, err)
    stamps, err = next_runs(parsed, now, count)
    assert err is None, (expr, err)
    return [RENDER._format_stamp(stamp) for stamp in stamps]


class RoundTripTests(unittest.TestCase):
    def test_all_28_briefs_round_trip_to_expected(self):
        for case in ALL_CASES:
            rendered, fixes = render(json.dumps(_card_from_brief(case["input"])))
            self.assertEqual(fixes, [], case["id"])
            self.assertEqual(json.loads(rendered), case["expected"], case["id"])
            self.assertEqual(check_runtime(case["input"], rendered), [], case["id"])
            self.assertEqual(check_grade(case, rendered), [], case["id"])

    def test_split_sizes_and_disjointness(self):
        self.assertEqual(len(DEV_CASES), 10)
        self.assertEqual(len(HELDOUT_CASES), 18)
        self.assertEqual(len({c["id"] for c in ALL_CASES}), 28)
        self.assertEqual(len({c["input"] for c in ALL_CASES}), 28)
        self.assertEqual(len({json.dumps(c["expected"], sort_keys=True) for c in ALL_CASES}), 28)


class CronParserTests(unittest.TestCase):
    def test_every_fifteen_minutes(self):
        self.assertEqual(
            _runs("*/15 * * * *", "2026-12-13T14:07:00Z"),
            ["2026-12-13T14:15:00Z", "2026-12-13T14:30:00Z", "2026-12-13T14:45:00Z"],
        )

    def test_weekly_sunday(self):
        self.assertEqual(
            _runs("0 2 * * 0", "2026-12-13T03:00:00Z"),
            ["2026-12-20T02:00:00Z", "2026-12-27T02:00:00Z", "2027-01-03T02:00:00Z"],
        )

    def test_sunday_zero_and_seven_are_equal(self):
        self.assertEqual(
            _runs("0 2 * * 0", "2026-12-13T03:00:00Z"),
            _runs("0 2 * * 7", "2026-12-13T03:00:00Z"),
        )

    def test_monthly_first(self):
        self.assertEqual(
            _runs("30 4 1 * *", "2026-12-13T03:00:00Z"),
            ["2027-01-01T04:30:00Z", "2027-02-01T04:30:00Z", "2027-03-01T04:30:00Z"],
        )

    def test_day_31_skips_short_months(self):
        self.assertEqual(
            _runs("0 0 31 * *", "2027-02-01T00:00:00Z"),
            ["2027-03-31T00:00:00Z", "2027-05-31T00:00:00Z", "2027-07-31T00:00:00Z"],
        )

    def test_leap_day_skips_non_leap_century(self):
        self.assertEqual(
            _runs("0 0 29 2 *", "2096-03-01T00:00:00Z", count=2),
            ["2104-02-29T00:00:00Z", "2108-02-29T00:00:00Z"],
        )

    def test_dom_or_dow_when_both_restricted(self):
        self.assertEqual(
            _runs("0 0 1 * 1", "2026-12-13T03:00:00Z", count=4),
            [
                "2026-12-14T00:00:00Z",
                "2026-12-21T00:00:00Z",
                "2026-12-28T00:00:00Z",
                "2027-01-01T00:00:00Z",
            ],
        )

    def test_hour_range(self):
        self.assertEqual(
            _runs("0 22-23 * * *", "2026-12-13T21:30:00Z"),
            ["2026-12-13T22:00:00Z", "2026-12-13T23:00:00Z", "2026-12-14T22:00:00Z"],
        )

    def test_comma_list(self):
        self.assertEqual(
            _runs("15,45 * * * *", "2026-12-13T10:20:00Z"),
            ["2026-12-13T10:45:00Z", "2026-12-13T11:15:00Z", "2026-12-13T11:45:00Z"],
        )

    def test_weekday_range(self):
        self.assertEqual(
            _runs("0 9 * * 1-5", "2026-12-13T00:00:00Z"),
            ["2026-12-14T09:00:00Z", "2026-12-15T09:00:00Z", "2026-12-16T09:00:00Z"],
        )

    def test_hour_step(self):
        self.assertEqual(
            _runs("0 */6 * * *", "2026-12-13T07:30:00Z"),
            ["2026-12-13T12:00:00Z", "2026-12-13T18:00:00Z", "2026-12-14T00:00:00Z"],
        )

    def test_single_values_below_ten(self):
        self.assertEqual(
            _runs("5 4 * * *", "2026-12-13T04:05:00Z"),
            ["2026-12-14T04:05:00Z", "2026-12-15T04:05:00Z", "2026-12-16T04:05:00Z"],
        )

    def test_invalid_cron_syntax(self):
        bad = [
            "",
            "* * * *",
            "0 0 * * * *",
            "60 * * * *",
            "0 24 * * *",
            "0 0 0 * *",
            "0 0 * 13 *",
            "0 0 * * 8",
            "0 0 * * 1-5/0",
            "0 5/10 * * *",
            "0 1-2-3 * * *",
            "0 */ * * *",
            "0 1,,2 * * *",
            "0 MON * * *",
        ]
        for expr in bad:
            with self.subTest(expr=expr):
                parsed, err = parse_cron(expr)
                self.assertIsNone(parsed)
                self.assertIsInstance(err, str)
                self.assertTrue(err.startswith("FIX:"))

    def test_impossible_calendar_schedule_is_rejected(self):
        parsed, err = parse_cron("0 0 30 2 *")
        self.assertIsNone(err)
        now, err = RENDER._parse_stamp("2026-12-13T00:00:00Z", "now_utc")
        self.assertIsNone(err)
        stamps, err = next_runs(parsed, now, 3)
        self.assertIsNone(stamps)
        self.assertIsInstance(err, str)
        self.assertTrue(err.startswith("FIX:"))


class AuditRuleTests(unittest.TestCase):
    def test_age_rounds_to_two_decimals(self):
        rendered, fixes = render(_card(last_success_utc="2026-12-13T11:50:00Z"))
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["age_hours"], 0.17)
        rendered, fixes = render(_card(last_success_utc="2026-12-13T11:55:00Z"))
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["age_hours"], 0.08)

    def test_age_equal_to_rpo_is_not_breached(self):
        rendered, fixes = render(_card(max_age_hours=2))
        self.assertEqual(fixes, [])
        payload = json.loads(rendered)
        self.assertIs(payload["rpo_breached"], False)
        self.assertEqual(payload["status"], "healthy")

    def test_age_over_rpo_is_warning(self):
        rendered, fixes = render(_card(last_success_utc="2026-12-13T09:59:00Z"))
        self.assertEqual(fixes, [])
        payload = json.loads(rendered)
        self.assertIs(payload["rpo_breached"], True)
        self.assertEqual(payload["status"], "warning")

    def test_exactly_twice_rpo_is_warning(self):
        rendered, fixes = render(_card(max_age_hours=1))
        self.assertEqual(fixes, [])
        payload = json.loads(rendered)
        self.assertIs(payload["rpo_breached"], True)
        self.assertEqual(payload["status"], "warning")

    def test_over_twice_rpo_is_critical(self):
        rendered, fixes = render(_card(max_age_hours=0.99))
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["status"], "critical")

    def test_never_succeeded_is_critical_even_with_exit_zero(self):
        rendered, fixes = render(_card(last_success_utc="", exit_code=0))
        self.assertEqual(fixes, [])
        payload = json.loads(rendered)
        self.assertIsNone(payload["age_hours"])
        self.assertIs(payload["rpo_breached"], True)
        self.assertEqual(payload["status"], "critical")

    def test_failed_within_rpo_is_warning(self):
        rendered, fixes = render(_card(exit_code=9))
        self.assertEqual(fixes, [])
        payload = json.loads(rendered)
        self.assertIs(payload["last_run_failed"], True)
        self.assertIs(payload["rpo_breached"], False)
        self.assertEqual(payload["status"], "warning")

    def test_breached_and_failed_is_critical(self):
        rendered, fixes = render(
            _card(last_success_utc="2026-12-13T09:00:00Z", max_age_hours=2, exit_code=1)
        )
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["status"], "critical")


class RendererRejectionTests(unittest.TestCase):
    def test_rejects_empty_and_broken_json(self):
        for raw in ("", "   ", "{", "[]", '"text"', "not json", "```json\n{}\n```"):
            with self.subTest(raw=raw):
                rendered, fixes = render(raw)
                self.assertIsNone(rendered)
                self.assertTrue(fixes)
                self.assertTrue(all(line.startswith("FIX:") for line in fixes))

    def test_rejects_empty_object_and_missing_keys(self):
        for raw in ("{}", '{"job_id": "x"}', _card(job_id="")):
            with self.subTest(raw=raw):
                rendered, fixes = render(raw)
                self.assertIsNone(rendered)
                self.assertTrue(fixes)

    def test_rejects_extra_key(self):
        payload = json.loads(_card())
        payload["status"] = "healthy"
        rendered, fixes = render(json.dumps(payload))
        self.assertIsNone(rendered)
        self.assertTrue(any("unexpected" in line for line in fixes))

    def test_rejects_bad_timestamps(self):
        for value in (
            "2026-12-13 12:00:00",
            "2026-12-13T12:00:00",
            "2026-12-13T12:00:00+00:00",
            "2026-02-30T12:00:00Z",
            "12/13/2026",
        ):
            with self.subTest(value=value):
                rendered, fixes = render(_card(now_utc=value))
                self.assertIsNone(rendered)
                self.assertTrue(fixes)

    def test_rejects_future_last_success(self):
        rendered, fixes = render(_card(last_success_utc="2026-12-13T12:00:01Z"))
        self.assertIsNone(rendered)
        self.assertTrue(any("future" in line for line in fixes))

    def test_rejects_bad_next_count(self):
        for value in (0, 6, 2.5, "three", True):
            with self.subTest(value=value):
                rendered, fixes = render(_card(next_count=value))
                self.assertIsNone(rendered)
                self.assertTrue(fixes)

    def test_rejects_bad_exit_code(self):
        for value in (1.5, "one", None):
            with self.subTest(value=value):
                rendered, fixes = render(_card(exit_code=value))
                self.assertIsNone(rendered)
                self.assertTrue(fixes)

    def test_rejects_negative_max_age(self):
        rendered, fixes = render(_card(max_age_hours=-1))
        self.assertIsNone(rendered)
        self.assertTrue(fixes)

    def test_optional_defaults_apply(self):
        payload = json.loads(_card())
        del payload["next_count"]
        del payload["exit_code"]
        rendered, fixes = render(json.dumps(payload))
        self.assertEqual(fixes, [])
        self.assertEqual(len(json.loads(rendered)["next_runs_utc"]), 3)
        self.assertIs(json.loads(rendered)["last_run_failed"], False)


class CheckerRejectionTests(unittest.TestCase):
    def setUp(self):
        self.case = DEV_CASES[0]
        rendered, fixes = render(json.dumps(_card_from_brief(self.case["input"])))
        self.assertEqual(fixes, [])
        self.good = rendered
        self.data = json.loads(rendered)

    def _runtime(self, **overrides):
        payload = dict(self.data)
        payload.update(overrides)
        return check_runtime(self.case["input"], json.dumps(payload))

    def test_good_artifact_passes_both_layers(self):
        self.assertEqual(check_runtime(self.case["input"], self.good), [])
        self.assertEqual(check_grade(self.case, self.good), [])

    def test_rejects_empty_and_wrong_shape(self):
        for output in ("", "{}", "P90_BOGUS", "[]", '{"p90_probe": "x"}'):
            with self.subTest(output=output):
                self.assertTrue(check_runtime(self.case["input"], output))

    def test_rejects_wrong_job_id(self):
        self.assertTrue(self._runtime(job_id="other-job"))

    def test_rejects_cron_mismatch_with_brief(self):
        fixes = self._runtime(cron_expr="0 3 * * *")
        self.assertTrue(any("brief" in line for line in fixes))

    def test_rejects_bad_status(self):
        self.assertTrue(self._runtime(status="ok"))

    def test_rejects_unsorted_runs(self):
        runs = list(reversed(self.data["next_runs_utc"]))
        self.assertTrue(self._runtime(next_runs_utc=runs))

    def test_rejects_wrong_run_count(self):
        self.assertTrue(self._runtime(next_runs_utc=self.data["next_runs_utc"][:2]))

    def test_rejects_unscheduled_run(self):
        runs = list(self.data["next_runs_utc"])
        runs[0] = "2026-12-13T14:16:00Z"
        self.assertTrue(self._runtime(next_runs_utc=runs))

    def test_rejects_past_run(self):
        runs = list(self.data["next_runs_utc"])
        runs[0] = "2026-12-13T13:59:00Z"
        self.assertTrue(self._runtime(next_runs_utc=runs))

    def test_rejects_wrong_age(self):
        self.assertTrue(self._runtime(age_hours=1.0))

    def test_rejects_wrong_rpo_flag(self):
        self.assertTrue(self._runtime(rpo_breached=True))

    def test_rejects_wrong_failure_flag(self):
        self.assertTrue(self._runtime(last_run_failed=True))

    def test_rejects_null_age_when_success_exists(self):
        self.assertTrue(self._runtime(age_hours=None))

    def test_grade_rejects_wrong_summary_after_runtime_passes(self):
        payload = dict(self.data)
        payload["cadence_summary"] = "daily at 03:00 UTC"
        output = json.dumps(payload)
        self.assertEqual(check_runtime(self.case["input"], output), [])
        self.assertTrue(check_grade(self.case, output))

    def test_grade_rejects_another_cases_answer(self):
        other = json.dumps(HELDOUT_CASES[0]["expected"])
        self.assertTrue(check_grade(self.case, other))


if __name__ == "__main__":
    unittest.main()
