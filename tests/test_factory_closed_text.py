"""Closed text (PILOT-DIAGNOSIS "Factory change", rule 3): cases 13, 14, 15 and 29."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from p90.factory.author import Author, free_text
from p90.factory.generate import GateFailed, answer_rows, copied
from p90.factory.outcomes import outcomes
from p90.factory.queue import QueueError
from tests.factory_family_fixtures import (
    FAMILY_ID, MANIFEST, FakeRouter, context, make_worktree, reply, skill_files, test_sandbox,
)
from tests.test_factory_answer_key import RATE_FACTS, RATE_SCHEMA

SKILL = f"skills/{FAMILY_ID}"
METRIC_FACTS = {**RATE_FACTS, "required": [*RATE_FACTS["required"], "metric"],
                "properties": {**RATE_FACTS["properties"], "metric": {"type": "string"}}}
METRIC_SCHEMA = {**RATE_SCHEMA, "properties": {**RATE_SCHEMA["properties"],
                                               "metric": {"type": "string", "x-from-fact": "metric"}}}
METRIC_ANSWER = '''def answer(facts):
    return {"metric": facts["metric"]TRANSFORM, "formula": "on_time / total * 100", "numerator": float(facts["numerator"]),
            "denominator": float(facts["denominator"]), "result": round(facts["numerator"] / facts["denominator"] * 100, 2),
            "unit": "percent"}
'''
ROW = {"id": "v-1", "sample_no": 159, "input": "Order Fulfillment Rate: 440 of 579",
       "facts": {"kind": "fulfillment", "numerator": 440, "denominator": 579, "metric": "Order Fulfillment Rate"}}
LINES_FACTS = {"type": "object", "properties": {"customer": {"type": "string"}, "lines": {"type": "array", "items": {
    "type": "object", "properties": {"description": {"type": "string"}, "qty": {"type": "integer"}}}}}}


def lines_schema(mark: dict) -> dict:
    return {"type": "object", "properties": {"lines": {"type": "array", "items": {
        "type": "object", "properties": {"description": {"type": "string", **mark}, "qty": {"type": "integer"}}}}}}


def with_field(name: str, field: dict) -> dict:
    schema = MANIFEST["output_schema"]
    return {**schema, "properties": {**schema["properties"], name: field}}


class CopiedFacts(unittest.TestCase):
    def answered(self, transform: str) -> list[dict]:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "answer.py").write_text(METRIC_ANSWER.replace("TRANSFORM", transform))
            return answer_rows([ROW], Path(tmp) / "answer.py", METRIC_FACTS, test_sandbox, METRIC_SCHEMA)

    def test_case_13_an_answer_that_rewrites_a_copied_fact(self) -> None:
        self.assertEqual(self.answered("")[0]["expected"]["metric"], "Order Fulfillment Rate")
        for transform in (".lower()", '.replace(" ", "\\u00a0")', ' + " "', '.split()[0]'):
            with self.subTest(transform), self.assertRaisesRegex(GateFailed, r"^gate answer failed: row 1$"):
                self.answered(transform)

    def test_arrays_align_by_index(self) -> None:
        facts = {"customer": "Ada", "lines": [{"description": "Paper", "qty": 2}, {"description": "Ink", "qty": 1}]}
        schema = lines_schema({"x-from-fact": "lines[].description"})
        self.assertTrue(copied({"lines": [{"description": "Paper"}, {"description": "Ink"}]}, schema, facts))
        for lines in ([{"description": "Ink"}, {"description": "Paper"}], [{"description": "Paper"}, {"description": "Ink"},
                                                                          {"description": "Ink"}], [{"description": 1}]):
            with self.subTest(lines):
                self.assertFalse(copied({"lines": lines}, schema, facts))
        every = lines_schema({"x-from-fact": "customer"})
        self.assertTrue(copied({"lines": [{"description": "Ada"}, {"description": "Ada"}]}, every, facts))
        self.assertFalse(copied({"lines": [{"description": "Ada"}]}, every, {"lines": []}))


class ClosedText(unittest.TestCase):
    def spec(self, output_schema: dict) -> list[bool]:
        """Run the spec stage on the demo skill with `output_schema`; the outcomes it recorded."""
        files = skill_files(**{f"{SKILL}/manifest.json": json.dumps({**MANIFEST, "output_schema": output_schema})})
        with tempfile.TemporaryDirectory() as tmp:
            router = FakeRouter(Path(tmp) / "state", [(reply(files), "claude-haiku-5-5")])
            try:
                Author(router=router, sandbox=test_sandbox, model="student-1")(context(make_worktree(Path(tmp)), "spec"))
            finally:
                self.passed = [r["passed"] for r in outcomes(router.ledger)]
        return self.passed

    def test_case_14_a_free_formula_string_is_refused(self) -> None:
        schema = {**RATE_SCHEMA, "properties": {**RATE_SCHEMA["properties"], "formula": {"type": "string"}}}
        self.assertEqual(free_text(schema, RATE_FACTS), "formula")
        with self.assertRaisesRegex(QueueError, r"^spec gate failed: closed text \(formula\)$"):
            self.spec(with_field("formula", {"type": "string"}))
        self.assertEqual(self.passed, [False])

    def test_case_15_an_enum_unit_passes(self) -> None:
        self.assertIsNone(free_text(RATE_SCHEMA, RATE_FACTS))
        self.assertEqual(self.spec(with_field("unit", {"enum": ["percent", "turns", "value"]})), [True])

    def test_case_29_a_string_inside_an_array_of_objects(self) -> None:
        self.assertEqual(free_text(lines_schema({}), LINES_FACTS), "lines[].description")
        self.assertIsNone(free_text(lines_schema({"x-from-fact": "lines[].description"}), LINES_FACTS))

    def test_the_demo_name_is_closed_only_by_its_fact(self) -> None:
        with self.assertRaisesRegex(QueueError, r"^spec gate failed: closed text \(name\)$"):
            self.spec(with_field("name", {"type": "string"}))

    def test_x_from_fact_must_name_a_string_fact_it_can_align_with(self) -> None:
        for mark, free in (("customer", None), ("lines[].qty", "lines[].description"), ("lines", "lines[].description"),
                           ("lines.description", "lines[].description"), ("lines[]", "lines[].description"),
                           ("missing", "lines[].description"), ("", "lines[].description"),
                           (None, "lines[].description"), ("customer[]", "lines[].description")):
            with self.subTest(mark):
                self.assertEqual(free_text(lines_schema({"x-from-fact": mark}), LINES_FACTS), free)
        flat = {"type": "object", "properties": {"note": {"type": "string", "x-from-fact": "lines[].description"}}}
        self.assertEqual(free_text(flat, LINES_FACTS), "note")  # no answer index to align the [] with

    def test_every_place_a_string_can_hide_is_found(self) -> None:
        for schema, free in (
            ({"type": "object", "properties": {"a": {}}}, "a"),
            ({"type": "object", "properties": {"a": {"type": ["string", "null"]}}}, "a"),
            ({"type": "object", "properties": {"a": {"type": "array", "items": {"type": "string"}}}}, "a[]"),
            ({"type": "object", "additionalProperties": {"type": "string"}}, "*"),
            ({"type": "object", "properties": {"a": {"anyOf": [{"type": "null"}, {"type": "string"}]}}}, "a"),
            ({"type": "object", "properties": {"a": {"anyOf": [{"type": "string", "x-from-fact": "metric"}]}}}, "a"),
            ({"type": "object", "properties": {"a": {"type": "string", "enum": []}}}, "a"),
            ({"type": "object", "properties": {"a": {"type": "integer"}, "b": {"const": "fixed"}}}, None),
        ):
            with self.subTest(schema):
                self.assertEqual(free_text(schema, METRIC_FACTS), free)


if __name__ == "__main__":
    unittest.main()
