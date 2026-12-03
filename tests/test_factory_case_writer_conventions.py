"""The case writers and the checker share the spec's conventions (2026-12-02).

1. Generators B and C get the spec's `facts_examples` as JSON, the way generator A reads them in the manifest, so
   they write a string fact with the suffix, prefix or unit the spec author's examples use.
2. Generator A's prompt is unchanged.
3. The spec prompt asks each string fact's description to say what the value includes, and a checker to treat JSON
   numbers of equal value as equal while still rejecting a number written as a string.
4. A spec with no facts_examples still builds the B and C prompts.
5. A checker that treats equal numbers as equal still passes the mutation gate, which turns a number into "1".
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from string import Template
from unittest import mock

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
CONVENTION = "A string fact follows the facts examples below"
# Follows spec.md rule 3: a number's JSON type is checked first (a bool or a string is not a number), then its value.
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
    if abs(count - case["expected"]["count"]) >= 0.5:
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

    def test_case_2_generator_c_gets_the_facts_examples(self) -> None:
        prompt = self.run_gen()["c"]
        self.assertIn(f"## The facts examples\n\n```json\n{EXAMPLES}\n```", prompt)
        self.assertIn(CONVENTION, prompt)

    def test_case_3_generator_a_prompt_is_unchanged(self) -> None:
        manifest = (self.worktree / SKILL / "manifest.json").read_text(encoding="utf-8")
        loaded = json.loads(manifest)
        before = fill("generator_a.md", family_id=FAMILY_ID, manifest=manifest.strip(),
                      reply_format=Template(REPLY_FORMAT).substitute(allowed=f"{SKILL}/gen/gen_dev.py"),
                      family_json=json.dumps(family(2), indent=2, ensure_ascii=False), per_task="5",
                      facts_schema=json.dumps(loaded["facts_schema"], indent=2, ensure_ascii=False))
        self.assertEqual(self.run_gen()["a"], before)
        self.assertNotIn("$facts_examples", (PROMPTS / "generator_a.md").read_text(encoding="utf-8"))

    def test_case_5_a_spec_without_facts_examples_still_builds_b_and_c(self) -> None:
        path = self.worktree / SKILL / "manifest.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        del manifest["facts_examples"]
        path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        with mock.patch.object(Author, "refuse_an_older_spec", lambda *_args: None):  # the spec gate refuses this today
            prompts = self.run_gen()
        for name in ("b", "c"):
            with self.subTest(writer=name):
                self.assertIn("## The facts examples\n\n```json\n[]\n```", prompts[name])


class SpecPromptConventions(unittest.TestCase):
    def test_case_4_spec_prompt_states_the_string_fact_and_equal_number_rules(self) -> None:
        text = " ".join((PROMPTS / "spec.md").read_text(encoding="utf-8").split())
        self.assertIn("string fact's description says exactly what the value includes and leaves out", text)
        self.assertIn("Treat JSON numbers of equal value as equal: an answer of `30.0` for an expected `30` passes", text)
        self.assertIn('the string `"30"` still fails its type check', text)


class EqualNumbersAndTheMutationGate(unittest.TestCase):
    def test_case_6_an_equal_numbers_checker_still_rejects_the_string_1(self) -> None:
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
                .replace("abs(count - ", "abs(float(count) - "))
            with self.assertRaisesRegex(GateFailed, r"^gate mutation failed: row \d \(change type\)$"):
                data_gate([{**row, "expected": {"count": 1, "name": row["expected"]["name"]}} for row in rows],
                          family(2), 2, check, schema, test_sandbox)
        namespace: dict = {}
        exec(EQUAL_NUMBERS, namespace)  # noqa: S102 - the test's own checker text
        case = {"expected": {"count": 30, "name": "a"}}
        self.assertEqual(namespace["check_grade"](case, '{"count": 30.0, "name": "a"}'), [])
        self.assertTrue(namespace["check_grade"](case, '{"count": "30", "name": "a"}'))


if __name__ == "__main__":
    unittest.main()
