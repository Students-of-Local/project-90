"""The variety gate (PILOT-DIAGNOSIS "Factory change", rule 4): cases 16 to 18, 30 and 55 to 61.

Each accepted case sits beside a refused twin, so every test fails with the gate reverted.
"""
from __future__ import annotations

import json
import logging
import tempfile
import unittest
from pathlib import Path

from p90.factory.author import GATES, HELDOUT_GEN, VALIDATION_GEN, Author
from p90.factory.generate import GateFailed, input_template, variety_gate
from p90.factory.outcomes import outcomes, record_outcome
from p90.factory.queue import QueueError
from tests.factory_family_fixtures import (
    FAMILY_ID, GEN_HELDOUT, GEN_VALIDATION, FakeRouter, context, generator, make_worktree, reply, spec_commit,
    test_sandbox,
)

SKILL = f"skills/{FAMILY_ID}"
HAIKU, GPT, GEMINI = "claude-haiku-5-5", "gpt-oss-120b", "gemini-3.1-flash-lite"
KINDS = ["on_time", "fulfillment", "defect_pct", "turnover", "fill_rate", "backorder"]
KIND = {"type": "string", "enum": KINDS, "x-cues": {kind: [kind.replace("_", " ")] for kind in KINDS}}
FACTS = {"type": "object", "additionalProperties": False, "required": ["kind", "numerator", "denominator"],
         "properties": {"kind": KIND, "numerator": {"type": "integer"}, "denominator": {"type": "integer"}}}
NESTED = {"type": "object", "additionalProperties": False, "required": ["items"],
          "properties": {"items": {"type": "array", "items": {
              "type": "object", "additionalProperties": False, "required": ["kind"], "properties": {"kind": KIND}}}}}
FAMILY = {"tasks": [{"sample_no": 10, "task_id": "2503"}, {"sample_no": 11, "task_id": "2504"}]}
# Five layouts that differ in words, so no two share a template.
LAYOUTS = ["{n} of {d} on time", "Shipped {n}/{d}, on time", "on time: {n} out of {d}", "Count {n} (on time) of {d}",
           "Week log, {d} sent and {n} on time"]


def rows(kinds: list[str], inputs: list, sample_no: int = 10, prefix: str = "d") -> list[dict]:
    return [{"id": f"{prefix}-{sample_no}-{k}", "sample_no": sample_no, "input": text,
             "facts": {"kind": kind, "numerator": 7 + k, "denominator": 100 + k}}
            for k, (kind, text) in enumerate(zip(kinds, inputs))]


def gate(found: list[dict], schema: dict = FACTS, family: dict = FAMILY, split: str = "dev") -> str:
    try:
        variety_gate(found, schema, family, split)
    except GateFailed as refused:
        return str(refused)
    return "accepted"


def laid_out(count: int) -> list[str]:
    return [LAYOUTS[k].format(n=7 + k, d=100 + k) for k in range(count)]


class Cases(unittest.TestCase):
    def test_case_16_a_validation_split_with_one_kind(self) -> None:
        split = rows(["on_time"] * 5, laid_out(5), 10, "v") + rows(["on_time"] * 5, laid_out(5), 11, "v")
        self.assertEqual(gate(split, split="validation"), "gate variety failed: validation task 2503: kind has one value")
        split[1]["facts"]["kind"] = "fulfillment"
        self.assertEqual(gate(split, split="validation"), "gate variety failed: validation task 2504: kind has one value")

    def test_case_17_four_of_five_rows_share_a_template_once_digits_are_masked(self) -> None:
        texts = ["73 of 100 on time", "1344 of 1962 on time", "5 of 9 on time", "12 of 40 on time", "Late: 3 of 7 shipped"]
        found = rows(["on_time", "fulfillment", "on_time", "defect_pct", "turnover"], texts)
        self.assertEqual(gate(found), "gate variety failed: dev task 2503: 4 of 5 rows share one template")

    def test_case_18_five_templates_and_three_kinds(self) -> None:
        kinds = ["on_time", "fulfillment", "defect_pct", "on_time", "fulfillment"]
        self.assertEqual(gate(rows(kinds, laid_out(5))), "accepted")
        self.assertEqual(gate(rows(["defect_pct"] * 5, laid_out(5))), "gate variety failed: dev task 2503: kind has one value")

    def test_case_30_a_task_whose_x_task_values_list_one_kind(self) -> None:
        family = {"tasks": [{"sample_no": 10, "task_id": "20303"}]}
        found = rows(["defect_pct"] * 4, laid_out(4))
        pinned = {**FACTS, "properties": {**FACTS["properties"], "kind": {**KIND, "x-task-values": {"20303": ["defect_pct"]}}}}
        self.assertEqual(gate(found, pinned, family), "accepted")
        self.assertEqual(gate(found, FACTS, family), "gate variety failed: dev task 20303: kind has one value")

    def test_case_62_a_value_outside_the_tasks_list_adds_no_variety(self) -> None:
        listed = {**FACTS, "properties": {**FACTS["properties"],
                                          "kind": {**KIND, "x-task-values": {"2503": ["on_time", "fulfillment"]}}}}
        found = rows(["on_time", "on_time", "on_time", "defect_pct"], laid_out(4))
        self.assertEqual(gate(found, listed), "gate variety failed: dev task 2503: kind has one value")
        found[3]["facts"]["kind"] = "fulfillment"
        self.assertEqual(gate(found, listed), "accepted")

    def test_case_55_a_task_with_one_row_is_not_checked(self) -> None:
        self.assertEqual(gate(rows(["on_time"], ["73 of 100 on time"])), "accepted")
        self.assertEqual(gate(rows(["on_time", "fulfillment"], ["73 of 100 on time", "5 of 9 on time"])),
                         "gate variety failed: dev task 2503: 2 of 2 rows share one template")

    def test_case_56_half_the_rows_may_share_a_template(self) -> None:
        kinds = ["on_time", "fulfillment", "on_time", "fulfillment"]
        self.assertEqual(gate(rows(kinds, ["1 of 2 on time", "3 of 4 on time", *laid_out(4)[1:3]])), "accepted")
        self.assertEqual(gate(rows(kinds, ["1 of 2 on time", "3 of 4 on time", "5 of 6 on time", laid_out(4)[1]])),
                         "gate variety failed: dev task 2503: 3 of 4 rows share one template")

    def test_case_57_two_of_three_rows_sharing_a_template_is_too_many(self) -> None:
        found = rows(["on_time", "fulfillment", "on_time"], ["1 of 2 on time", "3 of 4 on time", laid_out(2)[1]])
        self.assertEqual(gate(found), "gate variety failed: dev task 2503: 2 of 3 rows share one template")

    def test_case_58_a_nested_enum_is_pooled_over_every_item_of_every_row(self) -> None:
        def nested(kinds: list[list[str]]) -> list[dict]:
            return [{"id": f"d-{k}", "sample_no": 10, "input": laid_out(5)[k], "facts": {"items": [{"kind": kind} for kind in row]}}
                    for k, row in enumerate(kinds)]

        self.assertEqual(gate(nested([["on_time", "on_time"], ["on_time"], []]), NESTED),
                         "gate variety failed: dev task 2503: items[].kind has one value")
        self.assertEqual(gate(nested([["on_time"], ["fulfillment"], []]), NESTED), "accepted")

    def test_case_59_object_inputs_differing_in_digits_and_key_order_share_a_template(self) -> None:
        first, second = {"note": "73 of 100  on  time", "n": 5}, {"n": 61, "note": "1344 of 1962 on time"}
        self.assertEqual(input_template(first), input_template(second))
        self.assertEqual(input_template(first), '{"n": 0, "note": "0 of 0 on time"}')
        self.assertNotEqual(input_template(first), input_template({"n": 5, "note": "73 of 100 late"}))
        self.assertEqual(gate(rows(["on_time", "fulfillment"], [first, second])),
                         "gate variety failed: dev task 2503: 2 of 2 rows share one template")
        self.assertEqual(input_template("Straße  12"), "Straße 0")


class StageHarness(unittest.TestCase):
    """The generator stage on the fixture family, the fake router and the test sandbox."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.worktree = make_worktree(self.root)
        spec_commit(self.worktree)
        self.state, self.stored = self.root / "state", []

    def run_gen(self, gen_a: str = "", gen_c: str = "", gen_b: str = "") -> None:
        replies = [(reply({f"{SKILL}/gen/gen_dev.py": gen_a or generator()}), HAIKU),
                   (reply({"gen_validation.py": gen_c or generator(GEN_VALIDATION)}), GPT),
                   (reply({"gen_heldout.py": gen_b or generator(GEN_HELDOUT)}), GEMINI)]
        self.router = FakeRouter(self.root / "ledger", replies)
        record_outcome(self.router.ledger, FAMILY_ID, "spec", HAIKU, True)
        Author(router=self.router, sandbox=test_sandbox, model="student-1", state=self.state)(
            context(self.worktree, "generator", lambda found: (self.stored.extend(found), len(self.stored))[1]))

    def results(self) -> list[tuple[str, str, bool]]:
        return [(r["stage"], r["model"], r["passed"]) for r in outcomes(self.router.ledger)]


def one_layout(source: str) -> str:
    """The fixture generator with every row in one layout."""
    changed = source.replace("LAYOUTS[k % len(LAYOUTS)]", "LAYOUTS[0]")
    assert changed != source
    return changed


class Charged(StageHarness):
    """Rule 5: the writer of the refused split is charged, as for coverage and unique inputs."""

    def test_the_fixture_family_passes_every_split(self) -> None:
        self.run_gen()
        self.assertEqual(self.results()[-1], (HELDOUT_GEN, GEMINI, True))
        self.assertEqual(len(self.stored), 10)

    def test_a_dev_split_with_one_layout_charges_generator_a(self) -> None:
        with self.assertRaisesRegex(QueueError, "^gate variety failed: dev task 2503: 15 of 15 rows share one template$"):
            self.run_gen(gen_a=one_layout(generator()))
        self.assertEqual(self.results(), [("spec", HAIKU, True), ("generator", HAIKU, False)])
        self.assertEqual(len(self.router.calls), 1)

    def test_a_validation_split_with_one_layout_charges_generator_c(self) -> None:
        with self.assertRaisesRegex(
                QueueError, "^validation gate variety failed: validation task 2503: 5 of 5 rows share one template$"):
            self.run_gen(gen_c=one_layout(generator(GEN_VALIDATION)))
        self.assertEqual(self.results()[-1], (VALIDATION_GEN, GPT, False))
        self.assertEqual(len(self.router.calls), 2)


class HeldoutRefusal(StageHarness):
    def test_case_60_a_held_out_refusal_holds_no_held_out_text(self) -> None:
        records: list[logging.LogRecord] = []
        handler = logging.Handler(logging.DEBUG)
        handler.emit = records.append
        logger = logging.getLogger()
        level = logger.level
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
        self.addCleanup(logger.setLevel, level)
        self.addCleanup(logger.removeHandler, handler)
        with self.assertRaises(QueueError) as caught:
            self.run_gen(gen_b=one_layout(generator(GEN_HELDOUT)))
        message = str(caught.exception)
        self.assertEqual(message, "held-out gate variety failed: held-out task 2503: 5 of 5 rows share one template")
        self.assertEqual(self.results()[-1], (HELDOUT_GEN, GEMINI, False))
        self.assertEqual(self.stored, [])
        # The held-out rows as generator B printed them, from the script and seed the stage kept.
        folder = self.state / "factory" / "heldout" / FAMILY_ID
        seed = (folder / "seed").read_text().strip()
        done = test_sandbox(["python3", "-I", "gen_heldout.py", "--seed", seed, "--per-task", "5"],
                            {"gen_heldout.py": folder / "gen_heldout.py"}, 60)
        heldout = [json.loads(line) for line in done.stdout.decode().splitlines()]
        self.assertEqual(len(heldout), 10)
        words = {input_template(row["input"]) for row in heldout}
        for row in heldout:
            words |= {row["input"], row["facts"]["name"]}
        ledger = "".join(path.read_text(errors="replace") for path in (self.root / "ledger").rglob("*") if path.is_file())
        logged = [record.getMessage() for record in records]
        for needle in sorted(words):
            for text in [message, *logged, ledger]:
                self.assertNotIn(needle, text)
        for count in sorted({str(row["facts"]["count"]) for row in heldout}):  # a timestamp in the ledger may hold one
            for text in [message, *logged]:
                self.assertNotIn(count, text)


class OlderSpec(StageHarness):
    def test_case_61_a_family_pinned_with_the_gates_before_variety_is_refused(self) -> None:
        self.assertIn("variety", GATES)
        record = self.worktree / SKILL / "protocol.json"
        pinned = json.loads(record.read_text())
        record.write_text(json.dumps({**pinned, "gates": [g for g in GATES if g != "variety"]}))
        with self.assertRaisesRegex(QueueError, "^generator refused: the spec is from an older factory"):
            self.run_gen()
        self.assertEqual(self.router.calls, [])
        self.assertEqual(self.results(), [("spec", HAIKU, True)])  # the fixture's own; no outcome recorded


if __name__ == "__main__":
    unittest.main()
