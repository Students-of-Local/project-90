"""The case writers and the checker share the spec's conventions (2026-12-02).

Cases 1 and 2: generators B and C get the spec's `facts_examples` as JSON, the way generator A reads them in the
manifest, with the schema descriptions winning, and B is told never to reuse an example's values.
Case 3: generator A's prompt is unchanged.
Case 4: the spec prompt asks each string fact's description to say what the value includes, and lets an `integer`
field accept a whole float (30.0, never 30.4) while `number` fields keep the tolerance and "30" still fails.
Case 6: a checker that follows that rule still passes the mutation gate, which turns a number into "1".
Case 7: no held-out row reuses an example's non-enum string or whole facts; enum values may repeat.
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
from p90.factory.generate import GateFailed, data_gate, mutations, overlap_gate, variety_gate
from p90.factory.outcomes import record_outcome
from p90.factory.queue import QueueError
from tests.factory_family_fixtures import (
    FAMILY_ID, GEN_HELDOUT, GEN_VALIDATION, MANIFEST, FakeRouter, context, family, generator, make_worktree, reply,
    spec_commit, test_sandbox,
)

SKILL = f"skills/{FAMILY_ID}"
PROMPTS = Path(__file__).resolve().parents[1] / "src" / "p90" / "factory" / "prompts"
EXAMPLES = json.dumps(MANIFEST["facts_examples"], indent=2, ensure_ascii=False)
CONVENTION = "A string fact follows its facts schema description, which the facts examples below only illustrate"
NO_REUSE = "Never reuse an example's values; the examples show conventions only."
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

    def run_gen(self, gen_b: str = GEN_HELDOUT) -> dict[str, str]:
        """The generator stage's three prompts, by kind of writer."""
        replies = [(reply({f"{SKILL}/gen/gen_dev.py": generator()}), "claude-haiku-5-5"),
                   (reply({"gen_validation.py": generator(GEN_VALIDATION)}), "gpt-oss-120b"),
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

    def test_case_7_the_overlap_gate_gets_each_blind_rows_facts_and_the_examples(self) -> None:
        with mock.patch("p90.factory.author.overlap_gate", wraps=overlap_gate) as spy:
            self.run_gen()
        _rows, _dev, facts, examples, schema = spy.call_args.args
        self.assertEqual((len(facts), examples, schema), (10, MANIFEST["facts_examples"], MANIFEST["facts_schema"]))
        self.assertTrue(all(fact["name"].startswith("zed") for fact in facts))

    def test_case_7_a_blind_row_naming_an_examples_item_is_refused_by_number(self) -> None:
        reuse = GEN_HELDOUT.replace('name = f"zed{args.seed}x{sample}x{k}"',
                                    'name = "bolt" if (sample, k) == (11, 2) else f"zed{args.seed}x{sample}x{k}"')
        with self.assertRaisesRegex(QueueError, r"^held-out gate overlap failed: row 8$") as caught:
            self.run_gen(reuse)
        self.assertNotIn("bolt", str(caught.exception))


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


ENUM_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["branch", "status", "count"],
    "properties": {"branch": {"type": "string", "description": "The branch name with its Branch suffix."},
                   "status": {"type": "string", "enum": ["open", "closed"],
                              "x-cues": {"open": ["open"], "closed": ["closed"]}, "description": "Ticket state."},
                   "count": {"type": "integer", "description": "Tickets."}},
}
BRANCH_EXAMPLES = [{"branch": "Harbor Branch", "status": "open", "count": 3}]
WORDS = ["Desk log", "Shift sheet", "Queue board", "Branch tally", "Ticket roll"]


def blind(branches, statuses, expected=lambda n, branch: {"total": n}) -> tuple[list[dict], list[dict]]:
    """Held-out rows and their facts, two tasks, varied wording, counts 10 and up."""
    rows, facts = [], []
    for n, (branch, status) in enumerate(zip(branches, statuses)):
        rows.append({"id": f"h-{n}", "sample_no": 10 + n % 2, "expected": expected(n, branch),
                     "input": f"{WORDS[n // 2]}: {branch} has {10 + n} {status} tickets"})
        facts.append({"branch": branch, "status": status, "count": 10 + n})
    return rows, facts


class HeldoutReusesNoExample(unittest.TestCase):
    def check(self, rows, facts, examples=BRANCH_EXAMPLES, schema=ENUM_SCHEMA) -> None:
        overlap_gate(rows, [], facts, examples, schema)

    def test_case_7_a_fresh_name_and_a_shared_enum_value_pass_both_gates(self) -> None:
        statuses = ["open", "open", "closed", "closed", "open", "closed"]  # each task gets both values
        rows, facts = blind([f"Quay{n} Branch" for n in range(6)], statuses)
        self.check(rows, facts)  # "open" is the example's value too: enum values are vocabulary
        variety_gate([{**row, "facts": fact} for row, fact in zip(rows, facts)], ENUM_SCHEMA, family(2), "held-out")

    def test_case_7_an_examples_string_fact_reused_is_refused_without_its_value(self) -> None:
        rows, facts = blind(["Quay Branch", "Harbor  Branch", "Mill Branch"], ["open", "closed", "open"])
        with self.assertRaises(GateFailed) as caught:
            self.check(rows, facts)
        self.assertEqual(str(caught.exception), "gate overlap failed: row 2")

    def test_case_7_an_examples_string_in_the_expected_answer_is_refused(self) -> None:
        rows, facts = blind(["Quay Branch", "Mill Branch"], ["open", "closed"],
                            lambda n, branch: {"label": "Harbor Branch" if n else branch})
        with self.assertRaisesRegex(GateFailed, r"^gate overlap failed: row 2$"):
            self.check(rows, facts)

    def test_case_7_facts_equal_to_an_example_are_refused(self) -> None:
        schema = {**ENUM_SCHEMA, "required": ["status", "count"],
                  "properties": {k: v for k, v in ENUM_SCHEMA["properties"].items() if k != "branch"}}
        examples = [{"status": "open", "count": 11}]
        rows, facts = blind(["a", "b"], ["open", "open"])
        facts = [{"status": fact["status"], "count": fact["count"]} for fact in facts]
        self.check(rows[:1], facts[:1], examples, schema)  # same enum value, other count
        with self.assertRaisesRegex(GateFailed, r"^gate overlap failed: row 2$"):
            self.check(rows, facts, examples, schema)


if __name__ == "__main__":
    unittest.main()
