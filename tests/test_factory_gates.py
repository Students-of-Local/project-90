"""Round 1 (71-4 to 71-7, 76-6): row ids and names, the mutation gate, and model families that must be known."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from p90.factory.author import Author
from p90.factory.generate import GateFailed, data_gate, mutations, parse_rows
from p90.factory.grade import coverage_checker
from p90.factory.outcomes import outcomes
from p90.factory.queue import QueueError
from tests.factory_family_fixtures import (
    CHECK_PY, FAMILY_ID, MANIFEST, FakeRouter, context, family, make_worktree, reply, skill_files, test_sandbox,
)

SCHEMA = MANIFEST["output_schema"]
ACCEPT_ALL = "def check_grade(case, output):\n    return []\n"
EXACT = "def check_grade(case, output):\n    return [] if output == case['expected'] else ['FAIL: differs']\n"
NOT_EMPTY = "def check_grade(case, output):\n    return [] if output.strip() else ['FIX: give an answer']\n"
PREFIX = "def check_grade(case, output):\n    return [] if output.startswith(case['expected']) else ['FAIL: differs']\n"
# Accepts a count given as a number or as its digits, which a schema type of ["integer", "string"] allows.
EITHER_TYPE = '''import json


def check_grade(case, output):
    try:
        data = json.loads(output)
    except ValueError:
        return ["FIX: answer with JSON"]
    if not isinstance(data, dict) or set(data) != set(case["expected"]):
        return ["FIX: give exactly the count and name fields"]
    if data["name"] != case["expected"]["name"] or str(data["count"]) != str(case["expected"]["count"]):
        return ["FAIL: output differs from expected"]
    return []
'''


def rows(expected=lambda n: {"name": f"a{n}", "count": n}) -> list[dict]:
    return [{"id": f"d-{n}", "sample_no": 10 + n % 2, "input": f"name: a{n}; count: {n}", "expected": expected(n)}
            for n in range(4)]


def gate(data: list[dict], check: str = CHECK_PY, schema=SCHEMA) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "check.py"
        path.write_text(check)
        data_gate(data, family(2), 2, path, schema, test_sandbox)


class RowNames(unittest.TestCase):
    def test_an_id_is_d_or_h_and_up_to_40_plain_characters(self) -> None:
        def line(row_id: str) -> bytes:
            return (json.dumps({"id": row_id, "sample_no": 10, "input": "x", "expected": "y"}) + "\n").encode()

        for good in ("d-0-11-2", "h-" + "a" * 40, "d-A9"):
            self.assertEqual(parse_rows(line(good))[0]["id"], good)
        for bad in ("r0", "d-", "x-1", "h-" + "a" * 41, "d-a b", "d-1\n", "d-é", "h-a_b", "d-1/2"):
            with self.subTest(bad), self.assertRaisesRegex(GateFailed, r"^gate row format failed: line 1$"):
                parse_rows(line(bad))

    def test_a_gate_names_a_row_by_its_position_never_its_id(self) -> None:
        data = rows()
        data[2]["id"] = data[3]["id"] = "d-SecretAnswerInTheId"
        with self.assertRaises(GateFailed) as caught:
            gate(data)
        self.assertEqual(str(caught.exception), "gate unique ids failed: row 4")


class MutationGate(unittest.TestCase):
    def test_an_accept_all_checker_fails(self) -> None:
        with self.assertRaisesRegex(GateFailed, r"^gate mutation failed: row 1 \(drop field\)$"):
            gate(rows(), ACCEPT_ALL)
        with self.assertRaisesRegex(GateFailed, r"^gate mutation failed: row 1 \(empty output\)$"):
            gate(rows(lambda n: f"answer number {n}"), ACCEPT_ALL)

    def test_a_text_answer_gets_three_wrong_answers_and_each_must_be_rejected(self) -> None:
        text = rows(lambda n: f"answer number {n}")
        gate(text, EXACT)
        with self.assertRaisesRegex(GateFailed, r"^gate mutation failed: row 1 \(one char changed\)$"):
            gate(text, NOT_EMPTY)
        with self.assertRaisesRegex(GateFailed, r"^gate mutation failed: row 1 \(appended junk\)$"):
            gate(text, PREFIX)

    def test_a_missing_output_schema_fails(self) -> None:
        for schema in (None, {}, "object", ["object"]):
            with self.subTest(schema), self.assertRaisesRegex(GateFailed, r"^gate mutation failed: no output_schema$"):
                gate(rows(), CHECK_PY, schema)

    def test_only_a_single_string_type_is_changed(self) -> None:
        either = {"type": "object", "required": ["count", "name"],
                  "properties": {"count": {"type": ["integer", "string"]}, "name": {"type": "string"}}}
        data = rows(lambda n: {"count": n, "name": f"a{n}"})
        self.assertEqual([bad for kind, bad in mutations(data[1]["expected"], either) if kind == "change type"],
                         [{"count": 1, "name": 0}])
        gate(data, EITHER_TYPE, either)  # a count of "1" for 1 is right under this schema, so it is never tried
        for odd in ({"required": "count", "properties": []}, {"properties": {"count": {"type": None}}}):
            self.assertEqual([kind for kind, _bad in mutations(data[1]["expected"], odd)],
                             ["string to x", "empty output", "one char changed", "appended junk"])


class UnknownFamily(unittest.TestCase):
    def test_a_spec_author_from_no_known_family_fails_the_spec_stage(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        worktree = make_worktree(root)
        router = FakeRouter(root / "state", [(reply(skill_files()), "auto")])
        with self.assertRaisesRegex(QueueError, "^unknown author family$"):
            Author(router=router, sandbox=test_sandbox, model="student-1")(context(worktree, "spec"))
        self.assertEqual([(r["stage"], r["model"], r["passed"]) for r in outcomes(router.ledger)], [("spec", "auto", False)])
        self.assertFalse((worktree / "skills" / FAMILY_ID / "SKILL.md").exists())

    def test_the_coverage_checker_is_from_no_family_that_wrote_skill_text(self) -> None:
        table = [
            (["claude-haiku-5-5"], ("coverage_gemini", "gemini-3.8-flash")),
            (["gemini-3.1-flash-lite"], ("coverage_nvidia", "nvidia/nemotron-3-ultra-550b-a55b:free")),
            (["gpt-oss-120b"], ("coverage_gemini", "gemini-3.8-flash")),
            (["gemini-3.1-flash-lite", "nvidia/nemotron-3-ultra-550b-a55b:free"], ("coverage_openai", "gpt-oss-120b")),
            (["gemini-3.1-flash-lite", "nvidia/nemotron-3-ultra-550b-a55b:free", "gpt-oss-120b"],
             ("coverage_zai", "hf:zai-org/GLM-4.7-Flash")),
        ]
        for authors, checker in table:
            self.assertEqual(coverage_checker(authors), checker, authors)
        with self.assertRaisesRegex(QueueError, "^no coverage checker outside the skill authors' families$"):
            coverage_checker(["gemini-3.1-flash-lite", "nvidia/nemotron-3-ultra-550b-a55b:free",
                              "gpt-oss-120b", "hf:zai-org/GLM-4.7-Flash"])
        with self.assertRaisesRegex(QueueError, "^unknown author family$"):
            coverage_checker(["claude-haiku-5-5", "auto"])


if __name__ == "__main__":
    unittest.main()
