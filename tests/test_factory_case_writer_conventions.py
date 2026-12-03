"""The case writers and the checker share the spec's conventions (2026-12-02).

Cases 1 and 2: generators B and C get the spec's `facts_examples` as JSON, the way generator A reads them in the
manifest, with the schema descriptions winning, and B is told never to reuse an example's values.
Case 3: generator A's prompt is unchanged.
Case 4: the spec prompt asks each string fact's description to say what the value includes, and lets an `integer`
field accept a whole float (30.0, never 30.4) while `number` fields keep the tolerance and "30" still fails.
Case 6: a checker that follows that rule still passes the mutation gate, which turns a number into "1".
(Case 5 was dropped: the spec gate refuses a spec without facts_examples before any generator runs.)
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from string import Template

from p90.factory.author import REPLY_FORMAT, Author, fill
from p90.factory.generate import GateFailed, data_gate, mutations
from p90.factory.outcomes import record_outcome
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

    def run_gen(self) -> dict[str, str]:
        """The generator stage's three prompts, by kind of writer."""
        replies = [(reply({f"{SKILL}/gen/gen_dev.py": generator()}), "claude-haiku-5-5"),
                   (reply({"gen_validation.py": generator(GEN_VALIDATION)}), "gpt-oss-120b"),
                   (reply({"gen_heldout.py": generator(GEN_HELDOUT)}), "gemini-3.1-flash-lite")]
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


if __name__ == "__main__":
    unittest.main()
