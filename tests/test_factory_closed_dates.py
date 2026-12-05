"""Closed text admits exact dates (PILOT-DIAGNOSIS "Factory change", rule 3): cases 62 to 68. Each test pairs a
refusal with an acceptance at the same node, so it fails if `format` stops being honored."""
from __future__ import annotations

import itertools
import re
import tempfile
import unittest
from pathlib import Path

from p90.factory.author import PROMPTS, free_text
from p90.factory.generate import DATE_FORMATS, GateFailed, answer_rows, closed_value
from p90.factory.queue import QueueError
from tests.factory_family_fixtures import test_sandbox
from tests import test_factory_closed_text
from tests.test_factory_closed_text import METRIC_FACTS, closed, with_field

DATE = {"type": "string", "format": "date"}
# llama.cpp's json-schema-to-grammar rules for string formats, copied from the libllama-common.so Ollama ships, then
# written as Python regexes. In distilled mode the output_schema becomes this grammar, so the student can write only
# these forms; an answer key outside them could never be matched.
LLAMA_DATE = r'[0-9]{4} "-" ( "0" [1-9] | "1" [0-2] ) "-" ( "0" [1-9] | [1-2] [0-9] | "3" [0-1] )'
LLAMA_TIME = (r'([01] [0-9] | "2" [0-3]) ":" [0-5] [0-9] ":" [0-5] [0-9] ( "." [0-9]{3} )? '
              r'( "Z" | ( "+" | "-" ) ( [01] [0-9] | "2" [0-3] ) ":" [0-5] [0-9] )')


def gbnf_regex(rule: str) -> str:
    """A GBNF rule with only quoted literals, classes, groups, `|`, `?` and `{n}`, as a Python regex."""
    return "".join(re.escape(part[1:-1]) if part.startswith('"') else part
                   for part in re.findall(r'"[^"]*"|\[[^\]]*\]|\{\d+\}|[()|?]', rule))


STUDENT_CAN_WRITE = {"date": re.compile(gbnf_regex(LLAMA_DATE)),
                     "date-time": re.compile(gbnf_regex(LLAMA_DATE) + "T" + gbnf_regex(LLAMA_TIME))}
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
        for fmt in ("date", "date-time"):
            with self.subTest(fmt):
                self.assertIsNone(free_text(node(fmt), METRIC_FACTS))
        for fmt in ("time", "email", "uri", "Date", "date ", "", None, ["date"], {"date": 1}):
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


    def test_case_66_format_beside_another_closer_is_refused(self) -> None:
        for key, value in (("enum", ["hello"]), ("const", "hello"), ("x-from-fact", "tag"),
                           ("anyOf", [{"type": "string"}]), ("oneOf", [DATE]), ("allOf", [DATE])):
            with self.subTest(key):
                self.assertEqual(free_text(closed({"n": {**DATE, key: value}}), TAG_FACTS), f"n: {key}")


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
    def test_case_f_no_bare_time(self) -> None:
        self.assertNotIn("time", DATE_FORMATS)
        for value in ("09:30", "09:30:15", "09:30:15Z"):
            with self.subTest(value):
                self.assertFalse(ok(value, "time"))

    def test_case_g_date_times(self) -> None:
        for value in ("2026-03-14T09:30:00Z", "2024-02-29T00:00:00Z", "2026-12-31T23:59:59Z"):
            with self.subTest(value):
                self.assertTrue(ok(value, "date-time"))
        for value in ("2026-03-14 09:30:00Z", "2026-03-14", "2026-03-14T09:30Z", "2026-03-14T09:30",
                      "2026-03-14T09:30:00z", "2026-03-14T09:30:00+05:00", "2026-03-14T09:30:00+00:00",
                      "2026-03-14T24:00:00Z", "2026-03-14T09:60:00Z", "2026-03-14T09:30:60Z",
                      "2026-02-30T09:30:00Z", "2026-03-14T09:30:00.500Z", "2026-03-14T09:30:00"):
            with self.subTest(value):
                self.assertFalse(ok(value, "date-time"))

    def test_case_67_every_accepted_form_is_one_the_student_can_write(self) -> None:
        """Every date and date-time rule 3 accepts, over every month 00-19, day 00-39, hour 00-29 and minute or
        second 00-69, also matches llama.cpp's grammar, so the student's decoder can always write the expected value.
        Each value has one spelling: no fraction, offset or second time zone form."""
        dates = [f"2024-{m:02d}-{d:02d}" for m in range(20) for d in range(40)]
        clocks = [f"{h:02d}:{m:02d}" for h in range(30) for m in range(0, 70, 7)]
        times = [f"{c}{tail}" for c in clocks for tail in [f":{s:02d}Z" for s in range(0, 70, 9)] + ["", "Z", ":00"]]
        accepted = {"date": [v for v in dates if ok(v, "date")],
                    "date-time": [f"{d}T{t}" for d, t in itertools.product(dates[::7], times)
                                  if ok(f"{d}T{t}", "date-time")]}
        self.assertEqual(len(accepted["date"]), 366)
        self.assertGreater(len(accepted["date-time"]), 1000)
        for fmt, values in accepted.items():
            bad = [v for v in values if STUDENT_CAN_WRITE[fmt].fullmatch(v) is None]
            with self.subTest(fmt):
                self.assertEqual(bad, [])
        self.assertIsNotNone(STUDENT_CAN_WRITE["date-time"].fullmatch("2026-03-14T09:30:00.500+05:00"))
        self.assertIsNone(STUDENT_CAN_WRITE["date-time"].fullmatch("2026-03-14T09:30Z"))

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
        for phrase in ('`"format"` set to `"date"`', '`"date-time"`', "`2026-03-14T09:30:00Z`",
                       'There is no `"time"` format', "`format` (on a string field)", "other string is free"):
            self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
