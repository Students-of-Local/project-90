"""Closed text admits exact dates and times (PILOT-DIAGNOSIS "Factory change", rule 3): cases 62 to 68. Each test
pairs a refusal with an acceptance at the same node, so it fails if `format` stops being honored."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from p90.factory.author import PROMPTS, free_text
from p90.factory.generate import GateFailed, answer_rows, closed_value
from p90.factory.queue import QueueError
from tests.factory_family_fixtures import test_sandbox
from tests import test_factory_closed_text
from tests.test_factory_closed_text import METRIC_FACTS, closed, with_field

DATE = {"type": "string", "format": "date"}
TAG_FACTS = {"type": "object", "properties": {"tag": {"type": "string"}}}
TAG_ANSWER = '''def answer(facts):
    return {"scheduled_date": "2026-03-14" if facts["tag"] == "good" else BAD}
'''


def node(fmt: str) -> dict:
    return closed({"scheduled_date": {"type": "string", "format": fmt}})


def ok(value, fmt: str) -> bool:
    return closed_value({"scheduled_date": value}, node(fmt), {})


class SpecGate(unittest.TestCase):
    spec = test_factory_closed_text.ClosedText.spec

    def test_case_a_a_date_field_passes_the_spec_gate(self) -> None:
        self.assertIsNone(free_text(closed({"scheduled_date": DATE}), METRIC_FACTS))
        self.assertEqual(self.spec(with_field("scheduled_date", DATE)), [True])

    def test_case_b_another_format_is_refused(self) -> None:
        for fmt in ("date", "time", "date-time"):
            with self.subTest(fmt):
                self.assertIsNone(free_text(node(fmt), METRIC_FACTS))
        for fmt in ("email", "uri", "Date", "date ", "", None, ["date"], {"date": 1}):
            with self.subTest(fmt):
                self.assertEqual(free_text(node(fmt), METRIC_FACTS), "scheduled_date: format")
        with self.assertRaisesRegex(QueueError, r"^spec gate failed: closed text \(scheduled_date: format\)$"):
            self.spec(with_field("scheduled_date", {"type": "string", "format": "email"}))
        self.assertEqual(self.passed, [False])

    def test_case_c_format_off_a_string_node_is_refused(self) -> None:
        self.assertIsNone(free_text(closed({"n": DATE}), METRIC_FACTS))
        for field in ({"type": "integer", "format": "date"}, {"format": "date"},
                      {"type": ["string", "null"], "format": "date"},
                      {"type": "object", "additionalProperties": False, "properties": {}, "format": "date"},
                      {"type": "array", "items": DATE, "format": "date"}):
            with self.subTest(field):
                self.assertEqual(free_text(closed({"n": field}), METRIC_FACTS), "n: format")
                self.assertFalse(closed_value({"n": 20260314 if "integer" in str(field) else "2026-03-14"},
                                              closed({"n": field}), {}))


class PerRow(unittest.TestCase):
    def answered(self, bad) -> list[dict]:
        rows = [{"id": f"v-{tag}", "sample_no": at, "input": f"tag {tag}", "facts": {"tag": tag}}
                for at, tag in enumerate(("good", "bad"), 1)]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "answer.py").write_text(TAG_ANSWER.replace("BAD", repr(bad)))
            return answer_rows(rows, Path(tmp) / "answer.py", TAG_FACTS, test_sandbox, node("date"))

    def test_case_d_an_iso_date_is_accepted(self) -> None:
        self.assertTrue(ok("2026-03-14", "date"))
        self.assertEqual([row["expected"] for row in self.answered("2024-02-29")],
                         [{"scheduled_date": "2026-03-14"}, {"scheduled_date": "2024-02-29"}])

    def test_case_e_a_date_in_any_other_form_fails_its_row(self) -> None:
        for bad in ("2026-3-14", "2026-02-30", "March 14, 2026", "2026-03-14 ", "２０２６-03-14",
                    20260314, "2026-03-14\n", "20260314", "2026-03-14T09:30"):
            with self.subTest(bad), self.assertRaisesRegex(GateFailed, r"^gate answer failed: row 2$"):
                self.answered(bad)
            self.assertFalse(ok(bad, "date"))


class TimesAndPlaces(unittest.TestCase):
    def test_case_f_times(self) -> None:
        for value in ("09:30", "09:30:15", "00:00", "23:59:59"):
            with self.subTest(value):
                self.assertTrue(ok(value, "time"))
        for value in ("9:30", "25:00", "09:60", "09:30:15.5", "09:30Z", "٠٩:30", "2026-03-14"):
            with self.subTest(value):
                self.assertFalse(ok(value, "time"))

    def test_case_g_date_times(self) -> None:
        for value in ("2026-03-14T09:30Z", "2026-03-14T09:30:00+05:00", "2026-03-14T09:30", "2026-03-14T23:59:59-08:00"):
            with self.subTest(value):
                self.assertTrue(ok(value, "date-time"))
        for value in ("2026-03-14 09:30", "2026-03-14", "2026-03-14T09:30z", "2026-03-14T09:30+25:00",
                      "2026-02-30T09:30Z", "2026-03-14T09:30:00.5Z", "2026-03-14T09:30+0500"):
            with self.subTest(value):
                self.assertFalse(ok(value, "date-time"))

    def test_case_h_inside_any_of_and_array_items(self) -> None:
        nullable = closed({"when": {"anyOf": [DATE, {"type": "null"}]}})
        listed = closed({"when": {"type": "array", "items": DATE}})
        for schema in (nullable, listed):
            with self.subTest(schema):
                self.assertIsNone(free_text(schema, METRIC_FACTS))
        self.assertTrue(closed_value({"when": "2026-03-14"}, nullable, {}))
        self.assertTrue(closed_value({"when": None}, nullable, {}))
        self.assertFalse(closed_value({"when": "March 14"}, nullable, {}))
        self.assertTrue(closed_value({"when": ["2026-03-14", "2026-12-01"]}, listed, {}))
        self.assertFalse(closed_value({"when": ["2026-03-14", "2026-13-01"]}, listed, {}))
        for schema in (closed({"when": {"anyOf": [{"type": "string", "format": "email"}]}}),
                       closed({"when": {"type": "array", "items": {"type": "integer", "format": "date"}}})):
            with self.subTest(schema):
                self.assertTrue(free_text(schema, METRIC_FACTS).endswith(": format"))

    def test_spec_prompt_states_the_formats(self) -> None:
        text = " ".join((PROMPTS / "spec.md").read_text(encoding="utf-8").split())
        for phrase in ('`"format"` set to `"date"`', '`"time"`', '`"date-time"`', "`format` (on a string field)",
                       "No other string is free"):
            self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
