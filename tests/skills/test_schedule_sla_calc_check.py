"""Unit tests for the schedule-sla-calc renderer and checker.

Proves the canonical artifact passes, that renderer cards produce exact dates (calendar days,
business days with holidays, month-end clamping, repeated schedules), and that realistic broken
or wrong outputs fail the grade.
"""

import importlib.util
import json
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2] / "skills" / "schedule-sla-calc"
SCRIPTS = SKILL / "scripts"
DEV = SKILL / "evals" / "dev.jsonl"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("schedule_sla_calc_render", SCRIPTS / "render.py")
CHECK = _load("schedule_sla_calc_check", SCRIPTS / "check.py")

render = RENDER.render_schedule_json
check_runtime = CHECK.check_runtime
check_grade = CHECK.check_grade


def _dev_cases():
    return [
        json.loads(line)
        for line in DEV.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _card(**overrides):
    base = {
        "anchor_date": "2026-12-24",
        "operation": "add_business_days",
        "amount": 3,
        "holidays": ["2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01"],
        "count": 0,
        "label": "SLA-4471",
    }
    base.update(overrides)
    return json.dumps(base)


SLA_INPUT = _dev_cases()[0]["input"]
SLA_EXPECTED = _dev_cases()[0]["expected"]
SLA_CASE = {"id": "unit-sla", "input": SLA_INPUT, "expected": SLA_EXPECTED}
SLA_OUTPUT = json.dumps(SLA_EXPECTED)


class RenderTests(unittest.TestCase):
    def test_dev_cards_render_to_dev_expected(self):
        for case in _dev_cases():
            rendered, fixes = render(
                _card(
                    **{
                        "anchor_date": case["expected"]["anchor_date"],
                        "operation": self._op_for(case["expected"]["schedule"]),
                        "amount": self._amount_for(case["expected"]["schedule"]),
                        "holidays": self._holidays_for(case["expected"]),
                        "count": self._count_for(case["expected"]["schedule"]),
                        "label": case["expected"]["label"],
                    }
                )
            )
            self.assertEqual(fixes, [], case["id"])
            self.assertEqual(json.loads(rendered), case["expected"], case["id"])

    @staticmethod
    def _op_for(schedule):
        if schedule.startswith("every"):
            return "recurring_dates"
        verb, _amount, unit = schedule.split(" ", 2)
        unit = unit.rstrip("s")
        if unit.startswith("business day"):
            return "add_business_days" if verb == "add" else "sub_business_days"
        if unit == "month":
            return "add_months"
        return "add_days" if verb == "add" else "sub_days"

    @staticmethod
    def _amount_for(schedule):
        return int(schedule.split(" ")[1])

    @staticmethod
    def _count_for(schedule):
        return int(schedule.split("x")[1]) if schedule.startswith("every") else 0

    @staticmethod
    def _holidays_for(expected):
        # Only business-day cases carry holiday credit; the two dev cases are known here.
        if expected["label"] == "SLA-4471":
            return ["2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01"]
        if expected["label"] == "SR-5521":
            return ["2027-07-05"]
        if expected["label"] == "SLA-5510":
            return ["2027-01-01"]
        return []

    def test_business_days_skip_weekends_and_holidays(self):
        rendered, fixes = render(_card())
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["result_date"], "2026-12-30")

    def test_month_end_clamps_to_leap_day(self):
        rendered, fixes = render(
            _card(
                anchor_date="2028-01-31",
                operation="add_months",
                amount=1,
                holidays=[],
                count=0,
                label="A-2291",
            )
        )
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["result_date"], "2028-02-29")
        self.assertEqual(json.loads(rendered)["schedule"], "add 1 month")

    def test_recurring_dates_last_occurrence(self):
        rendered, fixes = render(
            _card(
                anchor_date="2027-03-15",
                operation="recurring_dates",
                amount=30,
                holidays=[],
                count=12,
                label="ACCT-77120",
            )
        )
        self.assertEqual(fixes, [])
        payload = json.loads(rendered)
        self.assertEqual(payload["result_date"], "2028-03-09")
        self.assertEqual(payload["schedule"], "every 30 days x12")

    def test_operation_aliases_are_normalized(self):
        rendered, fixes = render(_card(operation="add business days"))
        self.assertEqual(fixes, [])
        self.assertEqual(json.loads(rendered)["schedule"], "add 3 business days")

    def test_card_with_code_fences_is_rejected(self):
        rendered, fixes = render("```json\n" + _card() + "\n```")
        self.assertIsNone(rendered)
        self.assertTrue(any("fences" in fix for fix in fixes))

    def test_bad_anchor_date_is_rejected_with_fix(self):
        rendered, fixes = render(_card(anchor_date="12/24/2026"))
        self.assertIsNone(rendered)
        self.assertTrue(any("anchor_date" in fix for fix in fixes))

    def test_unknown_operation_is_rejected(self):
        rendered, fixes = render(_card(operation="roll_forward"))
        self.assertIsNone(rendered)
        self.assertTrue(
            any("operation" in fix and "add_business_days" in fix for fix in fixes)
        )

    def test_extra_card_key_is_rejected(self):
        card = json.loads(_card())
        card["result_date"] = "2026-12-30"
        rendered, fixes = render(json.dumps(card))
        self.assertIsNone(rendered)
        self.assertTrue(any("unexpected" in fix.lower() for fix in fixes))

    def test_recurring_without_count_is_rejected(self):
        rendered, fixes = render(
            _card(operation="recurring_dates", amount=14, count=0, label="PRJ-1")
        )
        self.assertIsNone(rendered)
        self.assertTrue(any("count" in fix for fix in fixes))


class RuntimeTests(unittest.TestCase):
    def test_valid_artifact_passes(self):
        self.assertEqual(check_runtime(SLA_INPUT, SLA_OUTPUT), [])

    def test_fenced_artifact_fails(self):
        self.assertTrue(check_runtime(SLA_INPUT, "```\n" + SLA_OUTPUT + "\n```"))

    def test_prose_wrapped_artifact_fails(self):
        self.assertTrue(check_runtime(SLA_INPUT, "The deadline is " + SLA_OUTPUT))

    def test_truncated_json_fails(self):
        self.assertTrue(check_runtime(SLA_INPUT, SLA_OUTPUT[:-12]))

    def test_wrong_day_of_week_fails(self):
        broken = dict(SLA_EXPECTED, day_of_week="Thursday")
        errors = check_runtime(SLA_INPUT, json.dumps(broken))
        self.assertTrue(any("day_of_week" in err for err in errors))

    def test_anchor_not_in_notice_fails(self):
        broken = dict(SLA_EXPECTED, anchor_date="2026-12-21")
        errors = check_runtime(SLA_INPUT, json.dumps(broken))
        self.assertTrue(any("anchor_date" in err for err in errors))

    def test_unrelated_label_fails(self):
        broken = dict(SLA_EXPECTED, label="SLA-9999")
        errors = check_runtime(SLA_INPUT, json.dumps(broken))
        self.assertTrue(any("label" in err for err in errors))

    def test_add_schedule_before_anchor_fails(self):
        broken = dict(SLA_EXPECTED, result_date="2026-12-18", day_of_week="Friday")
        errors = check_runtime(SLA_INPUT, json.dumps(broken))
        self.assertTrue(any("add" in err for err in errors))

    def test_bad_schedule_phrase_fails(self):
        broken = dict(SLA_EXPECTED, schedule="3 business days later")
        errors = check_runtime(SLA_INPUT, json.dumps(broken))
        self.assertTrue(any("schedule" in err for err in errors))


class GradeTests(unittest.TestCase):
    def test_exact_answer_passes(self):
        self.assertEqual(check_grade(SLA_CASE, SLA_OUTPUT), [])

    def test_trailing_newline_passes(self):
        self.assertEqual(check_grade(SLA_CASE, SLA_OUTPUT + "\n"), [])

    def test_wrong_result_date_fails(self):
        broken = dict(SLA_EXPECTED, result_date="2026-12-29", day_of_week="Tuesday")
        errors = check_grade(SLA_CASE, json.dumps(broken))
        self.assertTrue(
            any(err.startswith("FAIL") and "result_date" in err for err in errors)
        )

    def test_missing_field_fails(self):
        broken = {
            key: value for key, value in SLA_EXPECTED.items() if key != "day_of_week"
        }
        errors = check_grade(SLA_CASE, json.dumps(broken))
        self.assertTrue(any("day_of_week" in err for err in errors))

    def test_extra_field_fails(self):
        broken = dict(SLA_EXPECTED, holidays=[])
        errors = check_grade(SLA_CASE, json.dumps(broken))
        self.assertTrue(any("unexpected" in err.lower() for err in errors))

    def test_malformed_artifact_fails(self):
        self.assertTrue(check_grade(SLA_CASE, "<html>deadline 2026-12-30</html>"))

    def test_cross_case_answer_fails(self):
        other = _dev_cases()[1]
        other_case = {
            "id": "unit-other",
            "input": other["input"],
            "expected": other["expected"],
        }
        errors = check_grade(other_case, SLA_OUTPUT)
        self.assertTrue(errors)

    def test_wrong_label_fails(self):
        broken = dict(SLA_EXPECTED, label="SLA-4471-A")
        errors = check_grade(SLA_CASE, json.dumps(broken))
        self.assertTrue(any("label" in err for err in errors))

    def test_wrong_schedule_unit_fails(self):
        broken = dict(SLA_EXPECTED, schedule="add 3 days")
        errors = check_grade(SLA_CASE, json.dumps(broken))
        self.assertTrue(any("schedule" in err for err in errors))


if __name__ == "__main__":
    unittest.main()
