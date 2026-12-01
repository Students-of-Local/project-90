"""The grounding gate (PILOT-DIAGNOSIS "Factory change", rule 2): cases 4 to 11, 24 to 27 and 33 to 38."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from p90.factory.author import PROMPTS
from p90.factory.generate import GateFailed, answer_rows, fact_leaves, grounded, input_text
from tests.factory_family_fixtures import generator, test_sandbox
from tests import test_factory_answer_key as answer_key

PERCENT = {"type": "integer", "x-percent": True}
KIND = answer_key.RATE_FACTS["properties"]["kind"]
LINES = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["quantity", "unit_price"],
                                    "properties": {"quantity": {"type": "integer"}, "unit_price": {"type": "number"}}}}


def gate(facts: dict, properties: dict, row_input) -> str:
    """Run one row through the answer key step: `accepted`, or the gate that refused it."""
    schema = {"type": "object", "additionalProperties": False, "required": sorted(facts), "properties": properties}
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "answer.py").write_text("def answer(facts):\n    return 1\n")
        try:
            answer_rows([{"id": "d-1", "sample_no": 10, "input": row_input, "facts": facts}], Path(tmp) / "answer.py",
                        schema, test_sandbox, {"type": "integer"})
        except GateFailed as refused:
            return str(refused)
    return "accepted"


REFUSED = "gate fact not in input failed: row 1"


class Cases(unittest.TestCase):
    def test_case_4_a_number_with_thousands_commas(self) -> None:
        self.assertEqual(gate({"numerator": 1344}, {"numerator": {"type": "integer"}}, "1,344 of 1,962 units"), "accepted")

    def test_case_5_a_percent_stated_as_a_percent(self) -> None:
        self.assertEqual(gate({"discount_pct": 5}, {"discount_pct": PERCENT}, "Paper $12.50, 5% discount, 10% tax"),
                         "accepted")
        self.assertEqual(gate({"discount_pct": 5}, {"discount_pct": PERCENT}, "a 5 percent discount"), "accepted")

    def test_case_6_a_percent_the_input_never_states(self) -> None:
        self.assertEqual(gate({"discount_pct": 5}, {"discount_pct": PERCENT}, "5x Hardware 97 at $239.88"), REFUSED)
        for text in ("5 %", "5Percent", "5 Percent", "5", "25%"):
            with self.subTest(text):
                self.assertEqual(gate({"discount_pct": 5}, {"discount_pct": PERCENT}, text), REFUSED)

    def test_case_7_a_price_inside_a_line_the_input_never_states(self) -> None:
        self.assertEqual(gate({"lines": [{"quantity": 5, "unit_price": 239.88}]}, {"lines": LINES}, "5x Hardware 97"), REFUSED)
        self.assertEqual(gate({"lines": [{"quantity": 5, "unit_price": 239.88}]}, {"lines": LINES}, "5x Hardware 97 at 239.88"),
                         "accepted")

    def test_case_8_a_name_the_input_never_states(self) -> None:
        self.assertEqual(gate({"customer": "Alice Smith"}, {"customer": {"type": "string"}}, "Bill to: Charlie Day"), REFUSED)

    def test_case_9_an_enum_whose_cues_are_absent(self) -> None:
        on_time = "1344 of 1962 units arrived on or before the promised date"
        self.assertEqual(gate({"kind": "fulfillment"}, {"kind": KIND}, on_time), REFUSED)
        self.assertEqual(gate({"kind": "on_time"}, {"kind": KIND}, on_time), "accepted")
        self.assertEqual(gate({"kind": "on_time"}, {"kind": KIND}, "ON TIME: 5 of 9"), "accepted")
        self.assertEqual(gate({"kind": "fulfillment"}, {"kind": KIND}, "5 unfulfilled orders"), REFUSED)

    def test_case_10_a_string_fact_in_another_case(self) -> None:
        self.assertEqual(gate({"metric": "Order fulfillment rate"}, {"metric": {"type": "string"}},
                              "Order Fulfillment Rate: 440 of 579"), REFUSED)

    def test_case_11_a_string_fact_inside_a_longer_word(self) -> None:
        self.assertEqual(gate({"metric": "rate"}, {"metric": {"type": "string"}}, "rates for May"), REFUSED)
        self.assertEqual(gate({"metric": "rate"}, {"metric": {"type": "string"}}, "the rate for May"), "accepted")

    def test_case_24_a_number_before_a_letter(self) -> None:
        self.assertEqual(gate({"quantity": 5}, {"quantity": {"type": "integer"}}, "5x Hardware 97"), "accepted")

    def test_case_25_a_price_with_a_trailing_zero(self) -> None:
        self.assertEqual(gate({"unit_price": 12.5}, {"unit_price": {"type": "number"}}, "Paper $12.50"), "accepted")

    def test_case_26_a_number_inside_a_longer_number(self) -> None:
        self.assertEqual(gate({"count": 134}, {"count": {"type": "integer"}}, "1340 units"), REFUSED)
        for text in ("1.134 units", "2134 units", "134.5 units", "13,4 units"):
            with self.subTest(text):
                self.assertEqual(gate({"count": 134}, {"count": {"type": "integer"}}, text), REFUSED)

    def test_case_27_an_object_input_keeps_its_unicode(self) -> None:
        metric = "On‑time delivery rate"
        row_input = {"metric": metric, "n": 5}
        self.assertEqual(input_text(row_input), '{"metric": "On‑time delivery rate", "n": 5}')
        self.assertEqual(gate({"metric": metric}, {"metric": {"type": "string"}}, row_input), "accepted")
        self.assertEqual(gate({"n": 5}, {"n": {"type": "integer"}}, row_input), "accepted")


    def test_case_33_a_negative_number(self) -> None:
        balance = {"balance": {"type": "integer"}}
        for text in ("balance -5", "balance \u22125", "-5 left", "(-5)", "balance: -5"):
            with self.subTest(text):
                self.assertEqual(gate({"balance": -5}, balance, text), "accepted")
                self.assertEqual(gate({"balance": 5}, balance, text), REFUSED)
        self.assertEqual(gate({"balance": -5}, balance, "balance 5"), REFUSED)

    def test_case_34_a_hyphen_after_a_digit_or_letter_is_not_a_sign(self) -> None:
        month = {"month": {"type": "integer"}}
        for text in ("2024-05", "item-5", "A-5"):
            with self.subTest(text):
                self.assertEqual(gate({"month": 5}, month, text), "accepted")
                self.assertEqual(gate({"month": -5}, month, text), REFUSED)

    def test_case_35_a_token_never_stops_inside_a_longer_run(self) -> None:
        n = {"n": {"type": "integer"}}
        self.assertEqual(gate({"n": 1234}, n, "1,2345"), REFUSED)
        self.assertEqual(gate({"n": 1}, n, "1,2345"), REFUSED)
        for value in (1, 2, 3):
            with self.subTest(value):
                self.assertEqual(gate({"n": value}, n, "1, 2, 3"), "accepted")
        self.assertEqual(gate({"n": 1344}, n, "1,344, then 9"), "accepted")

    def test_case_36_percent_must_be_a_whole_word(self) -> None:
        for text in ("5 percentile", "5 percentage points", "5 percents"):
            with self.subTest(text):
                self.assertEqual(gate({"rate": 5}, {"rate": PERCENT}, text), REFUSED)
        for text in ("5 percent.", "5 percent", "5 percent of orders", "5%"):
            with self.subTest(text):
                self.assertEqual(gate({"rate": 5}, {"rate": PERCENT}, text), "accepted")

    def test_case_37_an_empty_string_fact_is_not_stated(self) -> None:
        self.assertEqual(gate({"customer": ""}, {"customer": {"type": "string"}}, "Bill to: , total 5"), REFUSED)

    def test_case_38_a_nan_or_infinite_number_fact_is_a_row_format_failure(self) -> None:
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value):
                self.assertEqual(gate({"total": value}, {"total": {"type": "number"}}, "total nan inf -inf 5"),
                                 "gate row format failed: row 1")

    def test_generator_prompts_forbid_empty_string_facts(self) -> None:
        for name in ("generator_a.md", "generator_b.md", "generator_c.md"):
            with self.subTest(name):
                text = " ".join((PROMPTS / name).read_text(encoding="utf-8").split())
                self.assertIn('Never emit an empty string fact (`""`)', text)

class Leaves(unittest.TestCase):
    def test_every_leaf_is_checked_and_arrays_by_each_element(self) -> None:
        lines = [{"quantity": 5, "unit_price": 12.5}, {"quantity": 2, "unit_price": 3}]
        self.assertEqual(gate({"lines": lines}, {"lines": LINES}, "5x Paper $12.50; 2x Ink $3.00"), "accepted")
        self.assertEqual(gate({"lines": lines}, {"lines": LINES}, "5x Paper $12.50; 2x Ink $4.00"), REFUSED)
        self.assertEqual(gate({"lines": []}, {"lines": LINES}, "no lines"), "accepted")

    def test_facts_off_the_schema_at_any_depth_are_a_row_format_failure(self) -> None:
        for lines in ([{"quantity": 5}], [{"quantity": 5, "unit_price": 1, "extra": 1}], [{"quantity": "5", "unit_price": 1}],
                      [{"quantity": True, "unit_price": 1}], [{"quantity": 5.5, "unit_price": 1}], [5], {"quantity": 5}):
            with self.subTest(lines):
                self.assertEqual(gate({"lines": lines}, {"lines": LINES}, "5 1 5.5"), "gate row format failed: row 1")
        self.assertIsNone(fact_leaves({"kind": "turnover"}, {"type": "object", "properties": {"kind": KIND}}))

    def test_an_empty_string_fact_states_nothing(self) -> None:
        self.assertFalse(grounded("", {"type": "string"}, "a b"))

    def test_an_enum_without_cues_for_its_value_is_never_grounded(self) -> None:
        self.assertFalse(grounded("on_time", {"enum": ["on_time"]}, "on_time on time"))
        self.assertFalse(grounded("on_time", {"enum": ["on_time"], "x-cues": {"late": ["late"]}}, "on_time late"))

    def test_odd_numbers(self) -> None:
        for value, text, found in ((0, "0 of 5", True), (7, "007", True), (1e20, "100000000000000000000", True),
                                   (0.1, "0.10", True), (12.5, "12,5", False), (1344, "1 344", False),
                                   (float("nan"), "nan NaN", False), (float("inf"), "inf", False), (-5, "-5", True),
                                   (-0.0, "-0", True), (0, "-0", False), (-5, "\u22125", True)):
            with self.subTest(value=value, text=text):
                self.assertEqual(grounded(value, {"type": "number"}, text), found)


class InTheGeneratorStage(unittest.TestCase):
    setUp, run_gen, failing = (answer_key.generators.GeneratorStage.setUp, answer_key.generators.GeneratorStage.run_gen,
                               answer_key.generators.GeneratorStage.failing)

    def test_a_dev_row_that_drops_its_name(self) -> None:
        bad = generator().replace('"input": f"name: {name}; count: {k}"',
                                  '"input": f"count: {k}" if (sample, k) == (11, 2) else f"name: {name}; count: {k}"')
        self.assertNotEqual(bad, generator())
        self.failing(r"^gate fact not in input failed: row 8$", "generator", "claude-haiku-5-5", gen_a=bad)


if __name__ == "__main__":
    unittest.main()
