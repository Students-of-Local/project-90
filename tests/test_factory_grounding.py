"""The grounding gate (PILOT-DIAGNOSIS "Factory change", rule 2): cases 4 to 11, 24 to 27 and 43 to 54."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from p90.factory.author import PROMPTS
from p90.factory.generate import GateFailed, answer_rows, fact_leaves, grounded, input_texts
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
        self.assertEqual(input_texts(row_input), (["metric", "n", metric], ["metric", "n", metric, "5"]))
        self.assertEqual(gate({"metric": metric}, {"metric": {"type": "string"}}, row_input), "accepted")
        self.assertEqual(gate({"n": 5}, {"n": {"type": "integer"}}, row_input), "accepted")


    def test_case_43_a_negative_number(self) -> None:
        balance = {"balance": {"type": "integer"}}
        for text in ("balance -5", "balance \u22125", "-5 left", "(-5)", "balance: -5"):
            with self.subTest(text):
                self.assertEqual(gate({"balance": -5}, balance, text), "accepted")
                self.assertEqual(gate({"balance": 5}, balance, text), REFUSED)
        self.assertEqual(gate({"balance": -5}, balance, "balance 5"), REFUSED)

    def test_case_44_a_hyphen_after_a_digit_or_letter_is_not_a_sign(self) -> None:
        month = {"month": {"type": "integer"}}
        for text in ("2024-05", "item-5", "A-5"):
            with self.subTest(text):
                self.assertEqual(gate({"month": 5}, month, text), "accepted")
                self.assertEqual(gate({"month": -5}, month, text), REFUSED)

    def test_case_45_a_token_never_stops_inside_a_longer_run(self) -> None:
        n = {"n": {"type": "integer"}}
        self.assertEqual(gate({"n": 1234}, n, "1,2345"), REFUSED)
        self.assertEqual(gate({"n": 1}, n, "1,2345"), REFUSED)
        for value in (1, 2, 3):
            with self.subTest(value):
                self.assertEqual(gate({"n": value}, n, "1, 2, 3"), "accepted")
        self.assertEqual(gate({"n": 1344}, n, "1,344, then 9"), "accepted")

    def test_case_46_percent_must_be_a_whole_word(self) -> None:
        for text in ("5 percentile", "5 percentage points", "5 percents"):
            with self.subTest(text):
                self.assertEqual(gate({"rate": 5}, {"rate": PERCENT}, text), REFUSED)
        for text in ("5 percent.", "5 percent", "5 percent of orders", "5%"):
            with self.subTest(text):
                self.assertEqual(gate({"rate": 5}, {"rate": PERCENT}, text), "accepted")

    def test_case_47_an_empty_string_fact_is_not_stated(self) -> None:
        self.assertEqual(gate({"customer": ""}, {"customer": {"type": "string"}}, "Bill to: , total 5"), REFUSED)

    def test_case_48_a_decimal_is_one_token(self) -> None:
        """r2-141-H1: a token never backtracks out of a decimal, so its whole part alone is not stated."""
        n = {"n": {"type": "number"}}
        for value, text, found in ((1.5, "widget,1.50,3", "accepted"), (3, "widget,1.50,3", "accepted"),
                                   (1, "widget,1.50,3", REFUSED), (40.7, "40.7,74.0", "accepted"),
                                   (74, "40.7,74.0", "accepted"), (40, "40.7,74.0", REFUSED)):
            with self.subTest(value=value, text=text):
                self.assertEqual(gate({"n": value}, n, text), found)
        for value in (1.2, 1, 2, 3, 2.3, 1.23):
            with self.subTest(value=value, text="version 1.2.3"):
                self.assertEqual(gate({"n": value}, n, "version 1.2.3"), REFUSED)

    def test_case_49_a_comma_list_without_spaces(self) -> None:
        """r2-141-H2: a comma before a digit ends a token unless three digits follow it as a thousands group."""
        n = {"n": {"type": "integer"}}
        for value in (12, 3):
            with self.subTest(value):
                self.assertEqual(gate({"n": value}, n, "widget,12,3"), "accepted")
        self.assertEqual(gate({"n": 123}, n, "widget,12,3"), REFUSED)
        self.assertEqual(gate({"n": 1}, n, "1,234"), REFUSED)
        self.assertEqual(gate({"n": 1234}, n, "1,234"), "accepted")
        for value in (1, 1234, 12345):
            with self.subTest(value=value, text="1,2345"):
                self.assertEqual(gate({"n": value}, n, "1,2345"), REFUSED)

    def test_case_50_a_blank_string_fact_is_not_stated(self) -> None:
        """r2-141-M1: whitespace states nothing, in a string input or an object one."""
        customer = {"customer": {"type": "string"}}
        for fact in (" ", "  ", "\t", "\n"):
            for row_input in ("Bill to: \t\n , total 5", {"customer": "Bill to: \t\n", "note": " "}):
                with self.subTest(fact=fact, row_input=row_input):
                    self.assertEqual(gate({"customer": fact}, customer, row_input), REFUSED)

    def test_case_51_a_huge_integer_fact(self) -> None:
        """r2-141-M2: an int too big for math.isfinite fits facts_schema and is stated by its digits."""
        count = {"count": {"type": "integer"}}
        big = 10 ** 400
        self.assertEqual(gate({"count": big}, count, f"count {big}"), "accepted")
        self.assertEqual(gate({"count": big}, count, {"count": big}), "accepted")
        self.assertEqual(gate({"count": big + 1}, count, f"count {big}"), REFUSED)
        huge = "1" + "0" * 5000  # past the int to str digit limit
        self.assertIs(grounded(10 ** 5000, {"type": "integer"}, ([], [huge])), True)
        self.assertIs(grounded(10 ** 5000 + 1, {"type": "integer"}, ([], [huge])), False)

    def test_case_52_an_object_input_states_its_own_strings(self) -> None:
        """r2-141-M3: string facts are checked against the input's strings and keys, not its JSON text."""
        note = {"note": {"type": "string"}}
        for fact in ("line1\nline2", 'say "hi"', "C:\\temp", "tab\there"):
            with self.subTest(fact=fact):
                self.assertEqual(gate({"note": fact}, note, {"body": {"lines": [f"memo: {fact}."]}}), "accepted")
        self.assertEqual(gate({"note": "nline2"}, note, {"body": "line1\nline2"}), REFUSED)
        self.assertEqual(gate({"note": "u00e9"}, note, {"body": "caf\u00e9"}), REFUSED)
        self.assertEqual(gate({"note": "ship_to"}, note, {"ship_to": 5}), "accepted")
        self.assertEqual(gate({"note": "true"}, note, {"paid": True, "due": None}), REFUSED)
        self.assertEqual(gate({"note": "5"}, note, {"n": 5}), REFUSED)

    def test_case_53_an_object_input_states_numbers_in_strings_and_number_values(self) -> None:
        """r2-141-M3: number facts use the token scan over each string value and each number value."""
        n = {"n": {"type": "number"}}
        row_input = {"memo": "1,344 of 1,962", "price": 12.5, "big": 1e20, "debt": -5, "paid": True, "lines": [{"q": 7}]}
        for value in (1344, 1962, 12.5, 1e20, -5, 7):
            with self.subTest(value):
                self.assertEqual(gate({"n": value}, n, row_input), "accepted")
        for value in (5, 1, 20, 0):
            with self.subTest(value):
                self.assertEqual(gate({"n": value}, n, row_input), REFUSED)
        self.assertEqual(gate({"n": 5}, {"n": PERCENT}, {"rate": 5}), REFUSED)
        self.assertEqual(gate({"n": 5}, {"n": PERCENT}, {"rate": "5%"}), "accepted")
        self.assertEqual(gate({"n": 12}, n, {"a": "1", "b": "2"}), REFUSED)

    def test_case_54_an_object_input_enum_cue(self) -> None:
        self.assertEqual(gate({"kind": "on_time"}, {"kind": KIND}, {"status": "arrived ON TIME"}), "accepted")
        self.assertEqual(gate({"kind": "on_time"}, {"kind": KIND}, {"status": "on\ntime"}), REFUSED)

    def test_generator_prompts_forbid_blank_facts_and_bare_comma_lists(self) -> None:
        for name in ("generator_a.md", "generator_b.md", "generator_c.md"):
            with self.subTest(name):
                text = " ".join((PROMPTS / name).read_text(encoding="utf-8").split())
                self.assertIn("A string fact is never empty or only whitespace", text)
                self.assertIn("Separate numbers in a list with a comma and a space; a comma directly between digits "
                              "reads as a thousands separator.", text)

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
