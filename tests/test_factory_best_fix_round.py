"""The dev fix loop keeps its best round and refuses output_schema key drift without a renderer."""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from p90.factory.author import FIX_ROUNDS, Author, fix_manifest_problem
from p90.factory.outcomes import outcomes
from p90.factory.queue import QueueError
from tests.factory_family_fixtures import context, reply
from tests.test_factory_grader import SKILL_MD_PATH
from tests.test_factory_renderer_wiring import CLOSED, FLAT_PINS, MANIFEST_PATH, Wiring

MODEL = "claude-haiku-5-5"
DEV_IDS = [f"d-{s}-{k}" for s in (10, 11) for k in range(3)]


def skill_md(tag: str) -> str:
    return f"---\nname: demo-fam\ndescription: {tag}\n---\n\n# {tag}\n\nname is a string.\n"


class SchemaKeys(Wiring):
    """Rule 1: with no renderer a fix adds no output_schema property key at any level."""

    def schema(self, **properties) -> dict:
        schema = json.loads(json.dumps(self.manifest()["output_schema"]))
        schema["properties"].update(properties)
        return schema

    def test_case_1_an_added_property_is_reverted_as_a_fixer_miss(self) -> None:
        added = self.schema(on_hand={"type": "integer"})
        self.assertIn("added on_hand", fix_manifest_problem(self.manifest(), {**self.manifest(), "output_schema": added}))
        self.reverted({SKILL_MD_PATH: skill_md("fixed"), MANIFEST_PATH: self.changed(output_schema=added)})

    def test_case_2_a_nested_added_property_is_reverted_and_a_removed_one_is_accepted(self) -> None:
        removed = self.schema()
        del removed["properties"]["count"]
        removed["required"] = ["name"]
        nested_before = self.schema(lines={"type": "object", "properties": {"qty": {"type": "integer"}}})
        nested_after = self.schema(lines={"type": "object", "properties": {"qty": {"type": "integer"},
                                                                          "fee": {"type": "integer"}}})
        before = {**self.manifest(), "output_schema": nested_before}
        self.assertIn("added lines.fee", fix_manifest_problem(before, {**before, "output_schema": nested_after}))
        array_before = self.schema(rows={"type": "array", "items": {"type": "object",
                                                                    "properties": {"qty": {"type": "integer"}}}})
        array_after = self.schema(rows={"type": "array", "items": {"type": "object", "properties": {}}})
        before = {**self.manifest(), "output_schema": array_before}
        self.assertIsNone(fix_manifest_problem(before, {**before, "output_schema": array_after}))
        self.assertIsNone(fix_manifest_problem(self.manifest(), {**self.manifest(), "output_schema": removed}))
        nested_only = self.schema(lines={"type": "object", "properties": {"fee": {"type": "integer"}}})
        self.assertIn("added lines", fix_manifest_problem(self.manifest(), {**self.manifest(), "output_schema": nested_only}))
        self.reverted({SKILL_MD_PATH: skill_md("fixed"), MANIFEST_PATH: self.changed(output_schema=nested_only)})

    def test_case_3_a_description_or_enum_change_is_accepted(self) -> None:
        described = self.schema(count={"type": "integer", "description": "How many."})
        enum = self.schema(count={"type": "integer", "enum": [0, 1, 2, 3]})
        self.assertIsNone(fix_manifest_problem(self.manifest(), {**self.manifest(), "output_schema": enum}))
        self.run_dev([1, 0, 0], {SKILL_MD_PATH: skill_md("fixed"), MANIFEST_PATH: self.changed(output_schema=described)})
        self.assertEqual(self.results, [])
        self.assertEqual(self.manifest()["output_schema"], described)
        self.assertEqual([(r["model"], r["passed"]) for r in outcomes(self.router.ledger) if r["stage"] == "dev_eval"],
                         [(MODEL, True)])

    def test_case_4_with_a_renderer_an_added_property_is_accepted(self) -> None:
        wider = {**CLOSED, "properties": {**CLOSED["properties"], "unit": {"type": "string", "enum": ["kg"]}}}
        after = {**self.manifest(), "renderer": "scripts/render.py", "output_schema": wider,
                 "honesty_probe_inputs": FLAT_PINS}
        self.assertIsNone(fix_manifest_problem(self.manifest(), after))


class BestRound(Wiring):
    """Rules 2 to 4: the loop's best round is the fewest failures, the earlier on a tie; fixes start from it, and a
    family that never passes parks with it."""

    def dev(self, root: Path, sid: str, model: str, sandbox=None, first_seed=1) -> dict:
        dev, validation, tag = self.results.pop(0)
        trials = [{"case_id": DEV_IDS[n % 6], "seed": n // 6 + 1, "grade_passed": False, "final_output": '{"name": 1}',
                   "grade_log": f"FIX: {tag} name must be str."} for n in range(dev)]
        trials += [{"case_id": "v-10-0", "seed": n + 1, "grade_passed": False, "grade_log": "FIX: other rule."}
                   for n in range(validation)]
        return {"summary": {"failures": dev + validation}, "trials": trials}

    def loop(self, results: list[tuple[int, int, str]], fixes: list[dict[str, str]]) -> None:
        self.results, self.router.replies = list(results), [(reply(files), MODEL) for files in fixes]
        Author(router=self.router, model="student-1", state=self.state, evaluate=self.dev)(
            context(self.worktree, "dev_eval"))

    def described(self, text: str) -> str:
        schema = json.loads(json.dumps(self.manifest()["output_schema"]))
        schema["properties"]["count"]["description"] = text
        return self.changed(output_schema=schema)

    def prompt(self, n: int) -> str:
        return self.router.calls[n]["prompt"]

    def test_case_5_after_a_worse_round_the_fix_starts_from_the_best_round(self) -> None:
        start = (self.worktree / MANIFEST_PATH).read_bytes()
        fixes = [{SKILL_MD_PATH: skill_md("Alpha")},
                 {SKILL_MD_PATH: skill_md("Bravo"), MANIFEST_PATH: self.described("bravo count")},
                 {SKILL_MD_PATH: skill_md("Charlie")}]
        self.loop([(10, 6, "r0"), (2, 1, "r1"), (30, 10, "r2"), (0, 0, ""), (0, 0, "")], fixes)
        third = self.prompt(2)
        self.assertIn("Fix round 3", third)
        self.assertIn("# Alpha", third)
        self.assertNotIn("Bravo", third)
        self.assertNotIn("bravo count", third)
        self.assertIn("FIX: r1 name", third)
        self.assertNotIn("FIX: r2", third)
        self.assertEqual((self.worktree / MANIFEST_PATH).read_bytes(), start)  # round 1's manifest, kept by fix 3
        self.assertEqual((self.worktree / SKILL_MD_PATH).read_text(), skill_md("Charlie"))

    def test_case_6_a_family_that_never_passes_parks_with_the_best_round(self) -> None:
        start = (self.worktree / MANIFEST_PATH).read_bytes()
        fixes = [{SKILL_MD_PATH: skill_md("Alpha")}, {SKILL_MD_PATH: skill_md("Bravo")},
                 {SKILL_MD_PATH: skill_md("Charlie"), MANIFEST_PATH: self.described("charlie count")}]
        fixes += [{SKILL_MD_PATH: skill_md(f"Extra {n}")} for n in range(4, FIX_ROUNDS + 1)]
        results = [(10, 6, "r0"), (2, 1, "r1")] + [(30, 10, f"r{n}") for n in range(2, FIX_ROUNDS + 1)]
        with self.assertRaisesRegex(QueueError, rf"^dev 3 failures \(2 dev, 1 validation\) after {FIX_ROUNDS} fix rounds$"):
            self.loop(results, fixes)
        self.assertEqual((self.worktree / SKILL_MD_PATH).read_text(), skill_md("Alpha"))
        self.assertEqual((self.worktree / MANIFEST_PATH).read_bytes(), start)
        self.assertIn("FIX: r1 name", self.prompt(2))

    def test_case_7_a_tie_keeps_the_earlier_round(self) -> None:
        generator = (self.worktree / SKILL_MD_PATH).read_text()
        fixes = [{SKILL_MD_PATH: skill_md("Alpha")}, {SKILL_MD_PATH: skill_md("Bravo")}, {SKILL_MD_PATH: skill_md("Charlie")}]
        fixes += [{SKILL_MD_PATH: skill_md(f"Extra {n}")} for n in range(4, FIX_ROUNDS + 1)]
        results = [(4, 1, f"r{n}") for n in range(FIX_ROUNDS + 1)]
        with self.assertRaisesRegex(QueueError, rf"^dev 5 failures \(4 dev, 1 validation\) after {FIX_ROUNDS} fix rounds$"):
            self.loop(results, fixes)
        self.assertEqual((self.worktree / SKILL_MD_PATH).read_text(), generator)  # round 0 is the best
        self.assertIn("# Alpha", self.prompt(1))  # a tie is not worse, so fix 2 starts from round 1 as it is
        self.assertEqual(
            [re.search(r"Fix round (\d)", c["prompt"]).group(1) for c in self.router.calls],
            [str(n) for n in range(1, FIX_ROUNDS + 1)],
        )

    def test_case_8_a_round_that_passes_passes_there(self) -> None:
        fixes = [{SKILL_MD_PATH: skill_md("Alpha")}, {SKILL_MD_PATH: skill_md("Bravo")}]
        self.loop([(2, 1, "r0"), (30, 10, "r1"), (0, 0, ""), (0, 0, "")], fixes)
        self.assertEqual(self.results, [])
        self.assertEqual((self.worktree / SKILL_MD_PATH).read_text(), skill_md("Bravo"))
        self.assertIn("FIX: r0 name", self.prompt(1))
        self.assertEqual([(r["model"], r["passed"]) for r in outcomes(self.router.ledger) if r["stage"] == "dev_eval"],
                         [(MODEL, False), (MODEL, True)])


if __name__ == "__main__":
    unittest.main()
