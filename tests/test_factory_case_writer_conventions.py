"""The case writers and the checker share the spec's conventions (2026-12-02).

Cases 1 and 2: generators B and C get the spec's `facts_examples` as JSON, the way generator A reads them in the
manifest, with the schema descriptions winning, and B is told never to copy an example's distinctive values.
Case 3: generator A's prompt is unchanged.
Case 4: the spec prompt asks each string fact's description to say what the value includes, and lets an `integer`
field accept a whole float (30.0, never 30.4) while `number` fields keep the tolerance and "30" still fails.
Case 6: a checker that follows that rule still passes the mutation gate, which turns a number into "1".
Case 7: generator B's overlap gate refuses a held-out row whose facts equal an example's, or whose expected answer
CI's honesty audit would flag as copied into the manifest or SKILL.md (kind "example reuse"); a short value such as a
unit, or one the committed rows also hold, passes, as it does in the audit. Cases a to i are the AR-1 table on #219.
(Case 5 was dropped: the spec gate refuses a spec without facts_examples before any generator runs.)
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from string import Template
from unittest import mock

from p90.factory.author import REPLY_FORMAT, Author, fill
from p90.factory.generate import GateFailed, data_gate, mutations, overlap_gate
from p90.factory.outcomes import record_outcome
from p90.factory.queue import QueueError
from p90.honesty import _load_eval_cases, _scan_heldout_copies
from p90.schema import load_skill
from tests.factory_family_fixtures import (
    FAMILY_ID, GEN_DEV, GEN_HELDOUT, GEN_VALIDATION, MANIFEST, FakeRouter, context, family, generator, make_worktree, reply,
    spec_commit, test_sandbox,
)

SKILL = f"skills/{FAMILY_ID}"
PROMPTS = Path(__file__).resolve().parents[1] / "src" / "p90" / "factory" / "prompts"
EXAMPLES = json.dumps(MANIFEST["facts_examples"], indent=2, ensure_ascii=False)
CONVENTION = "A string fact follows its facts schema description, which the facts examples below only illustrate"
NO_REUSE = "Never copy an example's names, IDs or other distinctive values; units and similar conventions may repeat."
# Follows spec.md rule 3: an integer field's JSON type is checked first (a bool or a string is not a number), then
# its value exactly, so a whole float passes and 30.4 does not.
EQUAL_NUMBERS = '''import json


def check_grade(case, output):
    try:
        data = json.loads(output)
    except ValueError:
        return ["FIX: answer with JSON"]
    if not isinstance(data, dict) or set(data) != set(case["expected"]):
        return ["FIX: give exactly the count and name fields"]
    count = data["count"]
    if isinstance(count, bool) or not isinstance(count, (int, float)):
        return ["FIX: give count as a JSON number"]
    if not isinstance(data["name"], str) or data["name"] != case["expected"]["name"]:
        return ["FAIL: name differs"]
    if count != case["expected"]["count"]:
        return ["FAIL: count differs"]
    return []
'''


class CaseWriterPrompts(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.worktree = make_worktree(self.root)
        spec_commit(self.worktree)

    def run_gen(self, gen_b: str = GEN_HELDOUT, gen_a: str = GEN_DEV, gen_c: str = GEN_VALIDATION) -> dict[str, str]:
        """The generator stage's three prompts, by kind of writer."""
        replies = [(reply({f"{SKILL}/gen/gen_dev.py": generator(gen_a)}), "claude-haiku-5-5"),
                   (reply({"gen_validation.py": generator(gen_c)}), "gpt-oss-120b"),
                   (reply({"gen_heldout.py": generator(gen_b)}), "gemini-3.1-flash-lite")]
        router = FakeRouter(self.root / "ledger", replies)
        record_outcome(router.ledger, FAMILY_ID, "spec", "claude-haiku-5-5", True)
        Author(router=router, sandbox=test_sandbox, model="student-1", state=self.root / "state")(
            context(self.worktree, "generator", lambda rows: len(rows)))
        return dict(zip(("a", "c", "b"), (call["prompt"] for call in router.calls)))

    def test_case_1_generator_b_gets_the_facts_examples(self) -> None:
        prompt = self.run_gen()["b"]
        self.assertIn(f"## The facts examples\n\n```json\n{EXAMPLES}\n```", prompt)
        self.assertIn(CONVENTION, prompt)
        self.assertIn(" ".join(NO_REUSE.split()), " ".join(prompt.split()))

    def test_case_2_generator_c_gets_the_facts_examples(self) -> None:
        prompt = self.run_gen()["c"]
        self.assertIn(f"## The facts examples\n\n```json\n{EXAMPLES}\n```", prompt)
        self.assertIn(CONVENTION, prompt)
        self.assertNotIn("Never reuse", prompt)

    def test_case_3_generator_a_prompt_is_unchanged(self) -> None:
        manifest = (self.worktree / SKILL / "manifest.json").read_text(encoding="utf-8")
        loaded = json.loads(manifest)
        before = fill("generator_a.md", family_id=FAMILY_ID, manifest=manifest.strip(),
                      reply_format=Template(REPLY_FORMAT).substitute(allowed=f"{SKILL}/gen/gen_dev.py"),
                      family_json=json.dumps(family(2), indent=2, ensure_ascii=False), per_task="5",
                      facts_schema=json.dumps(loaded["facts_schema"], indent=2, ensure_ascii=False))
        self.assertEqual(self.run_gen()["a"], before)
        self.assertNotIn("$facts_examples", (PROMPTS / "generator_a.md").read_text(encoding="utf-8"))

    def test_case_7_the_overlap_gate_gets_each_blind_rows_facts_the_examples_and_both_skill_files(self) -> None:
        with mock.patch("p90.factory.author.overlap_gate", wraps=overlap_gate) as spy:
            self.run_gen()
        _rows, dev, facts, examples, files, schema, exempt = spy.call_args.args
        self.assertEqual((len(facts), examples, schema), (10, MANIFEST["facts_examples"], MANIFEST["output_schema"]))
        self.assertEqual({row["id"][:2] for row in dev}, {"d-", "v-"})
        self.assertEqual(exempt, [row for row in dev if row["id"].startswith("d-")])
        self.assertEqual(files, [self.worktree / SKILL / "manifest.json", self.worktree / SKILL / "SKILL.md"])
        self.assertTrue(all(fact["name"].startswith("zed") for fact in facts))

    def test_case_h_a_blind_answer_the_manifest_holds_is_refused_by_number_only(self) -> None:
        copied = GEN_HELDOUT.replace(
            'name = f"zed{args.seed}x{sample}x{k}"',
            'name = "Demo family record" if (sample, k) == (11, 2) else f"zed{args.seed}x{sample}x{k}"')
        with self.assertRaisesRegex(QueueError, r"^held-out gate example reuse failed: row 8$") as caught:
            self.run_gen(copied)
        for word in ("demo", "family", "record"):
            self.assertNotIn(word, str(caught.exception).casefold())

    def test_case_j_an_answer_only_a_validation_row_holds_is_still_refused(self) -> None:
        name = 'name = "Demo family record" if (sample, k) == (11, 2) else f"{0}{{args.seed}}x{{sample}}x{{k}}"'
        heldout = GEN_HELDOUT.replace('name = f"zed{args.seed}x{sample}x{k}"', name.format("zed"))
        validation = GEN_VALIDATION.replace('name = f"val{args.seed}x{sample}x{k}"', name.format("val"))
        with self.assertRaisesRegex(QueueError, r"^held-out gate example reuse failed: row 8$"):
            self.run_gen(heldout, gen_c=validation)  # CI's audit loads only evals/dev.jsonl as dev

    def test_case_j_the_same_answer_in_a_dev_row_passes(self) -> None:
        name = 'name = "Demo family record" if (sample, k) == (11, 2) else f"{0}{{args.seed}}x{{sample}}x{{k}}"'
        heldout = GEN_HELDOUT.replace('name = f"zed{args.seed}x{sample}x{k}"', name.format("zed"))
        dev = GEN_DEV.replace('name = f"item{args.seed}x{sample}x{k}"', name.format("item").replace(
            "if (sample, k)", 'if (args.seed, sample, k) == ("0", 11, 2) and (sample, k)'))  # one seed: inputs differ
        self.run_gen(heldout, gen_a=dev)

    def test_case_h_a_short_name_an_example_holds_passes_the_stage(self) -> None:
        short = GEN_HELDOUT.replace('name = f"zed{args.seed}x{sample}x{k}"',
                                    'name = "bolt" if (sample, k) == (11, 2) else f"zed{args.seed}x{sample}x{k}"')
        self.run_gen(short)  # "bolt" is the example's name, too short for the audit to call a copy


class SpecPromptConventions(unittest.TestCase):
    def test_case_4_spec_prompt_states_the_string_fact_and_integer_rules(self) -> None:
        text = " ".join((PROMPTS / "spec.md").read_text(encoding="utf-8").split())
        self.assertIn("string fact's description says exactly what the value includes and leaves out", text)
        self.assertIn("An `integer` field accepts a float only when it is a whole number (`30.0` passes for `30`, "
                      "`30.4` fails); `number` fields use the tolerance above.", text)
        self.assertIn("compare numbers within a tolerance smaller than one unit of the answer's last written digit", text)
        self.assertIn('The string `"30"` still fails its type check', text)
        self.assertIn("`Quillon Depot`", text)
        self.assertNotIn("Harbor Branch", text)


class EqualNumbersAndTheMutationGate(unittest.TestCase):
    def test_case_6_an_integer_checker_still_rejects_the_string_1_and_30_4(self) -> None:
        rows = [{"id": f"d-{n}", "sample_no": 10 + n % 2, "input": f"count: {30 + n}; name: a{n}",
                 "expected": {"count": 30 + n, "name": f"a{n}"}} for n in range(4)]
        schema = MANIFEST["output_schema"]
        self.assertIn(("change type", {"count": "1", "name": "a0"}), mutations(rows[0]["expected"], schema))
        with tempfile.TemporaryDirectory() as tmp:
            check = Path(tmp) / "check.py"
            check.write_text(EQUAL_NUMBERS)
            data_gate(rows, family(2), 2, check, schema, test_sandbox)  # every mutation rejected, "1" included
            check.write_text(EQUAL_NUMBERS.replace(
                "    if isinstance(count, bool) or not isinstance(count, (int, float)):\n", "    if False:\n")
                .replace("if count != ", "if float(count) != "))
            with self.assertRaisesRegex(GateFailed, r"^gate mutation failed: row \d \(change type\)$"):
                data_gate([{**row, "expected": {"count": 1, "name": row["expected"]["name"]}} for row in rows],
                          family(2), 2, check, schema, test_sandbox)
        namespace: dict = {}
        exec(EQUAL_NUMBERS, namespace)  # noqa: S102 - the test's own checker text
        case = {"expected": {"count": 30, "name": "a"}}
        self.assertEqual(namespace["check_grade"](case, '{"count": 30.0, "name": "a"}'), [])
        self.assertTrue(namespace["check_grade"](case, '{"count": 30.4, "name": "a"}'))
        self.assertTrue(namespace["check_grade"](case, '{"count": "30", "name": "a"}'))


LAB_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["analyst", "unit", "material", "reading"],
    "properties": {"analyst": {"type": "string", "description": "The analyst's full name."},
                   "unit": {"type": "string", "description": "The unit as written."},
                   "material": {"type": "string", "description": "The material tested."},
                   "reading": {"type": "number", "description": "The reading."}},
}
LAB_EXAMPLES = [{"analyst": "Dana Whitfield", "unit": "ppm", "material": "Palletized engine parts", "reading": 4.2}]
LAB_MANIFEST = {"id": "lab-fam", "title": "Lab sheet reading", "scope": "Read one lab sheet into JSON.",
                "skill_file": "SKILL.md", "checker": "scripts/check.py", "output_schema": LAB_SCHEMA,
                "facts_schema": LAB_SCHEMA, "facts_examples": LAB_EXAMPLES}
LAB_SKILL_MD = ("---\nname: lab-fam\ndescription: Lab sheet to JSON.\n---\n\n# Lab sheet\n\n"
                "Worked example: Corwin Ashby logs 12 ppm in copper filings.\n")
FRESH = [("Rowan Petrakis", "mg/L", "Boxed brake pads"), ("Imani Okafor", "g", "Loose rivets"),
         ("Teodor Lindqvist", "kg", "Crated pump housings")]


def lab(n: int, analyst: str, unit: str = "mg/L", material: str = "Boxed brake pads", prefix: str = "h"):
    """One row and its facts; the answer key copies the facts."""
    facts = {"analyst": analyst, "unit": unit, "material": material, "reading": 7.5 + n}
    row = {"id": f"{prefix}-{n}", "sample_no": 10,
           "input": f"Sheet {prefix}{n}: {analyst} read {7.5 + n} {unit} in {material}", "expected": dict(facts)}
    return row, facts


def lab_rows(*specs, prefix: str = "h") -> tuple[list[dict], list[dict]]:
    pairs = [lab(n, *spec, prefix=prefix) for n, spec in enumerate(specs, 1)]
    return [row for row, _ in pairs], [fact for _, fact in pairs]


DEV, _DEV_FACTS = lab_rows(*FRESH[1:], prefix="d")
# Each case of the AR-1 table: (held-out rows and their facts, committed rows, the refused row or None).
CASES = {
    "a": (lab_rows(FRESH[0], ("Saoirse Brandt", "ppm", "Spooled copper wire")), DEV, None),
    "b": (lab_rows(FRESH[0], ("Dana Whitfield", "mg/L", "Bagged washers")), DEV, 2),
    "c": (lab_rows(FRESH[0], ("DANA WHITFIELD", "mg/L", "Bagged washers")), DEV, 2),
    "d": (lab_rows(("Saoirse Brandt", "mg/L", "engine parts")), DEV, 1),
    "e": (lab_rows(FRESH[0], ("Dana Whitfield", "mg/L", "Bagged washers")),
          [*DEV, lab(9, "Dana Whitfield", "g", "Loose rivets", prefix="d")[0]], None),
    "f": ((lambda row: ([row], [dict(LAB_EXAMPLES[0])]))({"id": "h-1", "sample_no": 10, "expected": dict(LAB_EXAMPLES[0]),
                                                          "input": "Sheet h1: Dana Whitfield read 4.2 ppm in Palletized engine parts"}), DEV, 1),
    "g": (lab_rows(FRESH[0], ("Corwin Ashby", "mg/L", "Bagged washers")), DEV, 2),
}


class HeldoutCopiesNoExample(unittest.TestCase):
    """Cases a to i: the example-reuse half of overlap_gate refuses exactly what CI's honesty audit flags."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.skill = self.root / "skills" / "lab-fam"
        self.skill.mkdir(parents=True)
        (self.skill / "manifest.json").write_text(json.dumps(LAB_MANIFEST, indent=2), encoding="utf-8")
        (self.skill / "SKILL.md").write_text(LAB_SKILL_MD, encoding="utf-8")

    def gate(self, rows, facts, dev=DEV, examples=LAB_EXAMPLES) -> None:
        overlap_gate(rows, dev, facts, examples, [self.skill / "manifest.json", self.skill / "SKILL.md"], LAB_SCHEMA)

    def refused(self, case: str) -> int | None:
        (rows, facts), dev, _ = CASES[case]
        try:
            self.gate(rows, facts, dev)
        except GateFailed as error:
            self.assertRegex(str(error), r"^gate example reuse failed: row \d+$")
            return int(str(error).rsplit(" ", 1)[1])
        return None

    def audit_flags(self, case: str) -> bool:
        """What CI's audit returns for this skill dir with these committed and held-out rows: its own loader and scan."""
        (rows, _facts), dev, _ = CASES[case]
        evals = self.skill / "evals"
        evals.mkdir(exist_ok=True)
        for name, split in (("dev.jsonl", dev), ("heldout.jsonl", rows)):
            (evals / name).write_text("".join(json.dumps(row) + "\n" for row in split), encoding="utf-8")
        spec = load_skill("lab-fam", self.root, require_files=False)
        committed, heldout = _load_eval_cases(spec)
        return any(f.code == "HONESTY_SKILL_COPIES_HELDOUT" for f in _scan_heldout_copies(spec, heldout, committed))

    def test_case_a_an_examples_unit_repeated_passes(self) -> None:
        self.assertIsNone(self.refused("a"))

    def test_case_b_an_examples_name_as_the_answer_is_refused_by_row(self) -> None:
        self.assertEqual(self.refused("b"), 2)

    def test_case_c_the_same_name_in_capitals_is_refused(self) -> None:
        self.assertEqual(self.refused("c"), 2)

    def test_case_d_an_answer_inside_a_longer_example_string_is_refused(self) -> None:
        self.assertEqual(self.refused("d"), 1)

    def test_case_e_a_copied_answer_the_committed_rows_hold_passes(self) -> None:
        self.assertIsNone(self.refused("e"))

    def test_case_f_facts_equal_to_an_example_are_refused(self) -> None:
        self.assertEqual(self.refused("f"), 1)
        # Rule 1 on its own: equal facts are refused even when no skill file holds the answer.
        (rows, facts), _, _ = CASES["f"]
        with self.assertRaisesRegex(GateFailed, r"^gate example reuse failed: row 1$"):
            overlap_gate(rows, DEV, facts, LAB_EXAMPLES)
        other = [{**LAB_EXAMPLES[0], "reading": 9.9}]
        overlap_gate(rows, DEV, facts, other)  # other facts, no skill files: nothing to refuse

    def test_case_g_an_answer_only_skill_md_holds_is_refused(self) -> None:
        self.assertNotIn("corwin", (self.skill / "manifest.json").read_text(encoding="utf-8").casefold())
        self.assertEqual(self.refused("g"), 2)

    def test_case_h_the_refusal_names_no_value(self) -> None:
        for case in ("b", "c", "d", "f", "g"):
            (rows, facts), dev, _ = CASES[case]
            with self.assertRaises(GateFailed) as caught:
                self.gate(rows, facts, dev)
            message = str(caught.exception).casefold()
            for value in {str(v).casefold() for fact in facts for v in fact.values()}:
                self.assertNotIn(value, message)

    def test_case_i_the_gate_refuses_exactly_what_the_audit_flags(self) -> None:
        for case, (_rows, _dev, row) in CASES.items():
            with self.subTest(case=case):
                self.assertEqual(self.refused(case), row)
                self.assertEqual(self.refused(case) is not None, self.audit_flags(case))

    def test_case_j_validation_rows_exempt_nothing_dev_rows_do(self) -> None:
        (rows, facts), _, _ = CASES["b"]
        validation = lab(9, "Dana Whitfield", "g", "Loose rivets", prefix="v")[0]
        dev_row = lab(9, "Dana Whitfield", "g", "Loose rivets", prefix="d")[0]
        with self.assertRaisesRegex(GateFailed, r"^gate example reuse failed: row 2$"):
            self.gate_with(rows, facts, [*DEV, validation], DEV)
        self.gate_with(rows, facts, [*DEV, dev_row], [*DEV, dev_row])
        # The audit agrees: with only DEV in evals/dev.jsonl it flags the copy.
        CASES["j"] = ((rows, facts), DEV, 2)
        self.addCleanup(CASES.pop, "j")
        self.assertTrue(self.audit_flags("j"))

    def gate_with(self, rows, facts, dev, exempt) -> None:
        overlap_gate(rows, dev, facts, LAB_EXAMPLES, [self.skill / "manifest.json", self.skill / "SKILL.md"],
                     LAB_SCHEMA, exempt)

    def test_a_dev_input_collision_keeps_the_overlap_kind(self) -> None:
        (rows, facts), _, _ = CASES["a"]
        with self.assertRaisesRegex(GateFailed, r"^gate overlap failed: row 1$"):
            self.gate(rows, facts, [*DEV, {**rows[0], "id": "d-9"}])

    def test_a_missing_skill_md_is_skipped_as_the_audit_skips_it(self) -> None:
        (self.skill / "SKILL.md").unlink()
        self.assertIsNone(self.refused("g"))
        self.assertEqual(self.refused("b"), 2)


if __name__ == "__main__":
    unittest.main()
