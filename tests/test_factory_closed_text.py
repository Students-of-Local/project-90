"""Closed text (PILOT-DIAGNOSIS "Factory change", rule 3): cases 13, 14, 15 and 29, and the review r1 probes."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from p90.factory.author import PROMPTS, Author, closed_text_problem, free_text, repair_closed_text
from p90.factory.generate import answer_rows, closed_value
from p90.factory.outcomes import outcomes
from p90.factory.queue import AnswerKeyFault, QueueError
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
EVERY_ROW = r"^gate answer key failed: answer.py failed every row of the reply$"
ROW = {"id": "v-1", "sample_no": 159, "input": "Order Fulfillment Rate: 440 of 579",
       "facts": {"kind": "fulfillment", "numerator": 440, "denominator": 579, "metric": "Order Fulfillment Rate"}}
LINES_FACTS = {"type": "object", "properties": {"customer": {"type": "string"}, "lines": {"type": "array", "items": {
    "type": "object", "properties": {"description": {"type": "string"}, "qty": {"type": "integer"}}}}}}


def closed(properties: dict, **more) -> dict:
    """An object schema that states additionalProperties, as every object node must."""
    return {"type": "object", "additionalProperties": False, "properties": properties, **more}


def lines_schema(mark: dict) -> dict:
    return closed({"lines": {"type": "array", "items": closed(
        {"description": {"type": "string", **mark}, "qty": {"type": "integer"}})}})


def with_field(name: str, field: dict) -> dict:
    schema = MANIFEST["output_schema"]
    return {**schema, "properties": {**schema["properties"], name: field}}


class CopiedFacts(unittest.TestCase):
    def answered(self, transform: str, answer: str = METRIC_ANSWER) -> list[dict]:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "answer.py").write_text(answer.replace("TRANSFORM", transform))
            return answer_rows([ROW], Path(tmp) / "answer.py", METRIC_FACTS, test_sandbox, METRIC_SCHEMA)

    def test_case_13_an_answer_that_rewrites_a_copied_fact(self) -> None:
        self.assertEqual(self.answered("")[0]["expected"]["metric"], "Order Fulfillment Rate")
        for transform in (".lower()", '.replace(" ", "\\u00a0")', ' + " "', '.split()[0]'):
            with self.subTest(transform), self.assertRaisesRegex(AnswerKeyFault, EVERY_ROW):  # the one row: the key's fault
                self.answered(transform)

    def test_arrays_align_by_index(self) -> None:
        facts = {"customer": "Ada", "lines": [{"description": "Paper", "qty": 2}, {"description": "Ink", "qty": 1}]}
        schema = lines_schema({"x-from-fact": "lines[].description"})
        self.assertTrue(closed_value({"lines": [{"description": "Paper"}, {"description": "Ink"}]}, schema, facts))
        for lines in ([{"description": "Ink"}, {"description": "Paper"}], [{"description": "Paper"}, {"description": "Ink"},
                                                                          {"description": "Ink"}], [{"description": 1}]):
            with self.subTest(lines):
                self.assertFalse(closed_value({"lines": lines}, schema, facts))
        every = lines_schema({"x-from-fact": "customer"})
        self.assertTrue(closed_value({"lines": [{"description": "Ada"}, {"description": "Ada"}]}, every, facts))
        self.assertFalse(closed_value({"lines": [{"description": "Ada"}]}, every, {"lines": []}))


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
        opened = with_field("name", {"type": "string"})
        self.assertEqual(free_text(opened, MANIFEST["facts_schema"]), "name")  # the unrepaired field is still open
        repaired = repair_closed_text({**MANIFEST, "output_schema": opened})
        self.assertEqual(repaired["output_schema"]["properties"]["name"],
                         {"type": "string", "x-from-fact": "name"})
        self.assertIsNone(closed_text_problem(repaired))
        self.assertEqual(self.spec(opened), [True])  # spec writes the unique-fact mark and the gate passes

    def test_x_from_fact_must_name_a_string_fact_it_can_align_with(self) -> None:
        for mark, free in (("customer", None), ("lines[].qty", "lines[].description"), ("lines", "lines[].description"),
                           ("lines.description", "lines[].description"), ("lines[]", "lines[].description"),
                           ("missing", "lines[].description"), ("", "lines[].description"),
                           (None, "lines[].description"), ("customer[]", "lines[].description")):
            with self.subTest(mark):
                self.assertEqual(free_text(lines_schema({"x-from-fact": mark}), LINES_FACTS), free)
        flat = closed({"note": {"type": "string", "x-from-fact": "lines[].description"}})
        self.assertEqual(free_text(flat, LINES_FACTS), "note")  # no answer index to align the [] with

    def test_every_place_a_string_can_hide_is_found(self) -> None:
        for schema, free in (
            (closed({"a": {}}), "a: type"),
            (closed({"a": {"type": ["string", "null"]}}), "a"),
            (closed({"a": {"type": "array", "items": {"type": "string"}}}), "a[]"),
            ({"type": "object", "additionalProperties": {"type": "string"}}, "(answer): additionalProperties"),
            (closed({"a": {"anyOf": [{"type": "null"}, {"type": "string"}]}}), "a"),
            (closed({"a": {"anyOf": [{"type": "string", "x-from-fact": "metric"}]}}), "a"),
            (closed({"a": {"type": "string", "enum": []}}), "a: enum"),
            (closed({"a": {"type": "integer", "minimum": 0, "description": "d", "title": "t"}, "b": {"const": "fixed"},
                     "c": {"type": "array", "items": {"type": "number"}, "minItems": 1}}), None),
        ):
            with self.subTest(schema):
                self.assertEqual(free_text(schema, METRIC_FACTS), free)


class ReviewR1(unittest.TestCase):
    """Review r1 of the closed-text PR: the per-row check is the authority (S1/B1), the schema walk fails closed
    (S2), and each probe the review named is a must-fail case (S3)."""

    def test_s1_b1_the_value_check_refuses_what_the_schema_does_not_pin(self) -> None:
        for value, schema in (
            ({"unit": "pct of orders"}, closed({"unit": {"type": "string", "enum": ["percent"]}})),
            ({"n": "fulfilled / attempted * 100"}, closed({"n": {"type": "integer"}})),
            ({"a": 1, "note": "free"}, {"type": "object", "properties": {"a": {"type": "integer"}}}),
            ({"a": 1, "b": "x"}, {"type": "object", "properties": {"a": {"type": "integer"}},
                                  "additionalProperties": {"type": "integer"}}),
            ({"a": 1, "b": 2}, {"type": "object", "properties": {"a": {"type": "integer"}}, "additionalProperties": True}),
            ({"a": 1, "b": 2}, {"type": "object", "properties": {"a": {"type": "integer"}},
                                "additionalProperties": {"type": "integer"}}),  # r2 H1: a key is free text
            ({"n": True}, closed({"n": {"type": "integer"}})),
            ({"n": 1.5}, closed({"n": {"type": "integer"}})),
            ({"n": float("nan")}, closed({"n": {"type": "number"}})),
            ({"n": 1}, closed({"n": {"const": True}})),
            ({"n": "1"}, closed({"n": {"enum": [1]}})),
            ({}, closed({"n": {"type": "integer"}}, required=["n"])),
            ("free", {"anyOf": [{"type": "string"}, {"type": "integer"}]}),
            ("free", {"type": "string"}),
            ("free", {}),
            ({"a": 1}, None),
        ):
            with self.subTest(value=value, schema=schema):
                self.assertFalse(closed_value(value, schema, {}))
        for value, schema in (
            ({"unit": "percent"}, closed({"unit": {"type": "string", "enum": ["percent"]}})),
            ({"n": 1.0}, closed({"n": {"type": "number"}})),
            ({"n": None}, closed({"n": {"type": ["integer", "null"]}})),
            ("b", {"anyOf": [{"enum": ["a", "b"]}, {"type": "integer"}]}),
        ):
            with self.subTest(value=value, schema=schema):
                self.assertTrue(closed_value(value, schema, {}))

    def test_s1_b1_an_answer_key_that_leaves_the_schema_fails_its_row(self) -> None:
        for old, new in (('"unit": "percent"', '"unit": "pct of orders"'),
                         ('float(facts["numerator"])', '"fulfilled / attempted * 100"'),
                         ('"unit": "percent"', '"unit": "percent", "note": "free"')):
            with self.subTest(new), self.assertRaisesRegex(AnswerKeyFault, EVERY_ROW):
                self.answered("", METRIC_ANSWER.replace(old, new))

    answered = CopiedFacts.answered

    def test_s2_s3_the_schema_walk_fails_closed(self) -> None:
        for schema, free in (
            (closed({}, patternProperties={"^x": {"type": "string"}}), "(answer): patternProperties"),
            (closed({"a": {"type": "array", "prefixItems": [{"type": "string"}], "items": {"type": "integer"}}}),
             "a: prefixItems"),
            (closed({"a": {"type": "string", "$ref": "#/defs/word"}}), "a: $ref"),
            (closed({"a": {"type": "object"}}), "a: additionalProperties"),
            (closed({"a": {"type": "array"}}), "a: items"),
            (closed({"a": {"type": "array", "items": [{"type": "integer"}]}}), "a: items"),
            ({"type": "object", "additionalProperties": True, "properties": {}}, "(answer): additionalProperties"),
            ({"type": "object", "properties": {"a": {"type": "integer"}}}, "(answer): additionalProperties"),
            (closed({"a": {"type": "integer", "if": {"minimum": 1}, "then": {"maximum": 9}}}), "a: if"),
            (closed({}, dependentSchemas={"a": {"required": ["b"]}}), "(answer): dependentSchemas"),
            (closed({"a": {"type": "text"}}), "a: type"),
            (closed({"a": {"type": [["string"]]}}), "a: type"),
            (closed({"a": {"anyOf": []}}), "a: anyOf"),
            (closed({"a": {"type": "integer"}}, required="a"), "(answer): required"),
            ({"type": "object", "additionalProperties": False, "properties": []}, "(answer): properties"),
            (closed({"a": {"type": "integer", "x-from-fact": "metric"}}), "a"),
            ([], "(answer): not a schema"),
        ):
            with self.subTest(schema):
                self.assertEqual(free_text(schema, METRIC_FACTS), free)

    def test_s3_the_spec_stage_refuses_an_open_schema(self) -> None:
        with self.assertRaisesRegex(QueueError, r"^spec gate failed: closed text \(extra: patternProperties\)$"):
            ClosedText.spec(self, with_field("extra", {"type": "object", "additionalProperties": False,
                                                       "patternProperties": {"^x": {"type": "string"}}}))
        self.assertEqual(self.passed, [False])

    def test_spec_prompt_states_the_allowlist(self) -> None:
        text = " ".join((PROMPTS / "spec.md").read_text(encoding="utf-8").split())
        for phrase in ("only these keywords", "`additionalProperties` set to `false` (never to a schema: a key is text too)",
                       "`items` set to a schema", "a key output_schema does not declare"):
            self.assertIn(phrase, text)

class ReviewR2(unittest.TestCase):
    """Review r2 of the closed-text PR: keys are text (H1), huge ints (M1), deep schemas (L1), enum facts (L2)."""

    spec = ClosedText.spec

    def test_h1_a_schema_under_additional_properties_is_refused(self) -> None:
        mapping = {"type": "object", "properties": {}, "additionalProperties": {"type": "integer"}}
        answer = {"pct of orders late because of rain": 3}
        for schema, free in ((mapping, "(answer): additionalProperties"),
                             ({"anyOf": [mapping, {"type": "null"}]}, "(answer): additionalProperties"),
                             (closed({"by_cause": mapping}), "by_cause: additionalProperties"),
                             (closed({"by_cause": {"anyOf": [mapping]}}), "by_cause: additionalProperties")):
            with self.subTest(schema):
                self.assertEqual(free_text(schema, METRIC_FACTS), free)
                value = answer if free.startswith("(answer)") else {"by_cause": answer}
                self.assertFalse(closed_value(value, schema, {}))
        with self.assertRaisesRegex(QueueError, r"^spec gate failed: closed text \(by_cause: additionalProperties\)$"):
            self.spec(with_field("by_cause", mapping))
        self.assertEqual(self.passed, [False])

    def test_m1_a_huge_integer_is_a_number_not_an_overflow(self) -> None:
        for kind in ("integer", "number"):
            with self.subTest(kind):
                self.assertTrue(closed_value({"n": 10 ** 400}, closed({"n": {"type": kind}}), {}))
                self.assertTrue(closed_value({"n": -(10 ** 400)}, closed({"n": {"type": kind}}), {}))
        self.assertFalse(closed_value({"n": float("inf")}, closed({"n": {"type": "number"}}), {}))

    def test_l1_a_deep_schema_is_refused_not_a_recursion_error(self) -> None:
        def nested(levels: int) -> dict:
            node: dict = {"type": "integer"}
            for _ in range(levels):
                node = closed({"a": node})
            return node
        self.assertIsNone(free_text(nested(32), METRIC_FACTS))
        self.assertEqual(free_text(nested(33), METRIC_FACTS), ".".join(["a"] * 33) + ": depth")
        self.assertTrue(free_text(nested(700), METRIC_FACTS).endswith(": depth"))
        deep = closed({"a": {"anyOf": [nested(40)]}})
        self.assertTrue(free_text(deep, METRIC_FACTS).endswith(": depth"))

    def test_l2_a_copied_fact_must_be_a_string_or_an_enum_of_strings(self) -> None:
        output = closed({"k": {"type": "string", "x-from-fact": "k"}})
        for enum, free in ((["a", "b"], None), ([1, 2], "k"), (["a", 1], "k"), ([], "k"), ("ab", "k")):
            with self.subTest(enum):
                facts = {"type": "object", "properties": {"k": {"enum": enum}}}
                self.assertEqual(free_text(output, facts), free)


if __name__ == "__main__":
    unittest.main()
