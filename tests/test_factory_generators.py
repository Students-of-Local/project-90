"""Generators A and B, the data gates and the held-out writer's model family (spec A5, PR 2)."""
from __future__ import annotations

import json
import re
import stat
import tempfile
import unittest
from pathlib import Path

from p90.factory.author import Author
from p90.factory.generate import ROW_ID, GateFailed, data_gate, mutations, parse_rows
from p90.factory.outcomes import outcomes, record_outcome
from p90.factory.queue import QueueError
from p90.factory.router import load_cascade, model_family
from tests.factory_family_fixtures import (
    CHECK_PY, FAMILY_ID, GEN_DEV, GEN_HELDOUT, GEN_VALIDATION, MANIFEST, SKILL_MD, FakeRouter, context, family, generator,
    make_worktree, reply, skill_files, test_sandbox,
)
from tests.test_factory_router import CFG

SKILL = f"skills/{FAMILY_ID}"
GEN = f"{SKILL}/gen/gen_dev.py"
LENIENT_CHECK = CHECK_PY.replace(
    '        if key not in data:\n            fixes.append(f"FIX: Add the {key} field.")\n        elif',
    "        if key in data and (",
).replace("isinstance(data[key], bool):", "isinstance(data[key], bool)):").replace(
    'json.loads(output) != case["expected"]', 'any(v != case["expected"].get(k) for k, v in json.loads(output).items())',
)


class ModelFamily(unittest.TestCase):
    def test_families(self) -> None:
        table = {
            "claude-haiku-5-5": "anthropic", "haiku": "anthropic", "claude-sonnet-5-5": "anthropic",
            "gemini-3.1-flash-lite": "google", "google/gemma-4-26b-a4b-it:free": "google",
            "gpt-oss-120b": "openai", "@cf/openai/gpt-oss-20b": "openai", "meta-llama/Llama-3.2-3B-Instruct": "meta",
            "hf:zai-org/GLM-4.7-Flash": "zai", "auto": "unknown",
        }
        self.assertEqual({model: model_family(model) for model in table}, table)

    def test_heldout_kinds_are_draft_minus_one_family_and_cursor(self) -> None:
        cascade = load_cascade(CFG)
        for kind, banned in (("heldout_gen_not_anthropic", "anthropic"), ("heldout_gen_not_google", "google")):
            expected = [
                [c for c in tier if model_family(c.model) != banned and c.lane != "cursor-cli"] for tier in cascade["draft"]
            ]
            self.assertEqual([list(tier) for tier in cascade[kind]], [tier for tier in expected if tier], kind)


class DataGates(unittest.TestCase):
    ROWS = [{"id": f"d-{n}", "sample_no": 10 + n % 2, "input": f"name: a{n}; count: {n}", "expected": {"name": f"a{n}", "count": n}}
            for n in range(4)]

    def gate(self, rows: list[dict], check: str = CHECK_PY) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "check.py"
            path.write_text(check)
            data_gate(rows, family(2), 2, path, MANIFEST["output_schema"], test_sandbox)

    def test_clean_rows_pass(self) -> None:
        self.gate(self.ROWS)

    def test_duplicate_ids_and_inputs(self) -> None:
        with self.assertRaisesRegex(GateFailed, "^gate unique ids failed: row 4$"):
            self.gate([*self.ROWS[:3], {**self.ROWS[3], "id": "d-0"}])
        with self.assertRaisesRegex(GateFailed, "^gate unique inputs failed: row 4$"):
            self.gate([*self.ROWS[:3], {**self.ROWS[3], "input": "  NAME: a1;   count: 1 "}])

    def test_every_mutation_is_caught_by_a_strict_checker(self) -> None:
        kinds = [kind for kind, _bad in mutations({"name": "a", "count": 1}, MANIFEST["output_schema"])]
        self.assertEqual(kinds, ["drop field", "string to x", "change type", "empty output", "one char changed", "appended junk"])
        self.assertEqual(mutations("plain text", MANIFEST["output_schema"]),
                         [("empty output", ""), ("one char changed", "plain texb"), ("appended junk", "plain text }junk")])

    def test_case_12_a_checker_that_accepts_a_dropped_field(self) -> None:
        with self.assertRaisesRegex(GateFailed, r"^gate mutation failed: row 1 \(drop field\)$"):
            self.gate(self.ROWS, LENIENT_CHECK)


class GeneratorStage(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.worktree = make_worktree(self.root)
        self.state = self.root / "state"
        for name, content in skill_files().items():
            (self.worktree / name).parent.mkdir(parents=True, exist_ok=True)
            (self.worktree / name).write_text(content)
        self.stored, self.argv = [], []

    def run_gen(self, gen_a: str = "", gen_b: str = "", *, spec_model="claude-haiku-5-5", b_model="gemini-3.1-flash-lite",
                b_files: dict | None = None, c_model: str = ""):
        b_files = b_files or {"gen_heldout.py": gen_b or generator(GEN_HELDOUT)}
        c_files = {"gen_validation.py": generator(GEN_VALIDATION)}
        replies = [(reply({GEN: gen_a or generator()}), "claude-haiku-5-5"), (reply(c_files), c_model or b_model),
                   (reply(b_files), b_model)]
        self.router = FakeRouter(self.root / "ledger", replies)
        record_outcome(self.router.ledger, FAMILY_ID, "spec", spec_model, True)

        def watched(argv, cwd, timeout, **kw):
            self.argv.append(argv)
            return test_sandbox(argv, cwd, timeout, **kw)

        writer = lambda rows: (self.stored.extend(rows), len(self.stored))[1]  # noqa: E731
        Author(router=self.router, sandbox=watched, model="student-1", state=self.state)(
            context(self.worktree, "generator", writer))

    def failing(self, pattern: str, stage: str, model: str, **kw) -> str:
        with self.assertRaisesRegex(QueueError, pattern) as caught:
            self.run_gen(**kw)
        self.assertIn((stage, model, False), [(r["stage"], r["model"], r["passed"]) for r in outcomes(self.router.ledger)])
        return str(caught.exception)

    def test_dev_cases_are_committed_and_blind_cases_go_to_the_queue(self) -> None:
        self.run_gen()
        dev = [json.loads(line) for line in (self.worktree / SKILL / "evals" / "dev.jsonl").read_text().splitlines()]
        self.assertEqual((len(dev), len(self.stored)), (30, 10))
        self.assertEqual(sorted({row["id"][:2] for row in self.stored}), ["h-"])
        self.assertFalse(list(self.worktree.rglob("*heldout*")))
        script = self.state / "factory" / "heldout" / FAMILY_ID / "gen_heldout.py"
        self.assertEqual(stat.S_IMODE(script.stat().st_mode), 0o600)
        self.assertEqual([c["kind"] for c in self.router.calls], ["draft"] + ["heldout_gen_not_anthropic"] * 2)
        self.assertEqual([(r["stage"], r["passed"]) for r in outcomes(self.router.ledger)],
                         [("spec", True), ("generator", True), ("validation_gen", True), ("heldout_gen", True)])

    def test_case_10_a_missing_sample_no_is_named_without_content(self) -> None:
        message = self.failing("gate coverage failed: sample_no 11", "generator", "claude-haiku-5-5", gen_a=generator(samples=(10,)))
        self.assertNotIn("item", message)

    def test_case_11_an_expected_the_checker_rejects(self) -> None:
        bad = generator().replace('"count": k}', '"count": str(k) if (sample, k) == (11, 2) else k}')
        self.failing(r"^gate expected passes check failed: row 8$", "generator", "claude-haiku-5-5", gen_a=bad)

    def test_case_13_held_out_writer_avoids_the_spec_authors_family(self) -> None:
        self.failing("spec author's model family", "heldout_gen", "claude-sonnet-5-5", b_model="claude-sonnet-5-5",
                     c_model="gemini-3.1-flash-lite")
        self.assertEqual(self.router.calls[2]["kind"], "heldout_gen_not_anthropic")
        self.assertEqual(self.stored, [])

    def test_generator_b_needs_both_model_families_known(self) -> None:
        with self.assertRaisesRegex(QueueError, "^unknown author family$"):
            self.run_gen(spec_model="auto")
        self.assertEqual((len(self.router.calls), self.stored), (1, []))
        self.failing("^held-out writer's model family is unknown$", "heldout_gen", "auto", b_model="auto",
                     c_model="gemini-3.1-flash-lite")
        self.assertEqual(self.stored, [])

    def test_a_gemini_spec_author_gets_the_not_google_kind(self) -> None:
        self.run_gen(spec_model="gemini-3.1-flash-lite", b_model="claude-haiku-5-5")
        self.assertEqual([c["kind"] for c in self.router.calls[1:]], ["heldout_gen_not_google"] * 2)

    def test_case_14_generator_b_sees_schema_and_checker_only(self) -> None:
        (self.worktree / SKILL / "scripts" / "render.py").write_text("# RENDER_MARKER\n")
        self.run_gen()
        prompt = self.router.calls[2]["prompt"]
        self.assertIn(json.dumps(MANIFEST["output_schema"], indent=2), prompt)
        self.assertIn(CHECK_PY.strip(), prompt)
        for marker in ("# Demo", SKILL_MD.splitlines()[-1], "GEN_DEV_MARKER", "RENDER_MARKER", "item0x10x0", "bare_prompt"):
            self.assertNotIn(marker, prompt)
        self.assertIn("GEN_DEV_MARKER", self.router.calls[0]["prompt"] + GEN_DEV)

    def test_case_15_a_held_out_input_equal_to_a_dev_input(self) -> None:
        clash = generator(GEN_HELDOUT).replace('name = f"zed{args.seed}x', 'name = f"ITEM0X').replace(
            'f"name: {name}; count: {k + 100}"', 'f"NAME:  {name};  count: {k}"').replace('"count": k + 100}', '"count": k}')
        self.failing("held-out gate overlap failed", "heldout_gen", "gemini-3.1-flash-lite", gen_b=clash)
        self.assertEqual(self.stored, [])

    def test_case_16_seed_is_private_outside_the_worktree_and_reused(self) -> None:
        self.run_gen()
        seed_file = self.state / "factory" / "heldout" / FAMILY_ID / "seed"
        first = seed_file.read_text().strip()
        self.assertEqual((len(first), stat.S_IMODE(seed_file.stat().st_mode)), (16, 0o600))
        self.assertFalse(seed_file.resolve().is_relative_to(self.worktree.resolve()))
        self.run_gen()
        seeds = [argv[argv.index("--seed") + 1] for argv in self.argv if "gen_heldout.py" in argv]
        self.assertEqual(seeds, [first, first])
        self.assertEqual(seed_file.read_text().strip(), first)

    def test_generator_b_may_write_only_its_script(self) -> None:
        files = {"gen_heldout.py": generator(GEN_HELDOUT), f"{SKILL}/SKILL.md": "x"}
        self.failing(f"path not allowed: {SKILL}/SKILL.md", "heldout_gen", "gemini-3.1-flash-lite", b_files=files)
        self.assertEqual((self.worktree / SKILL / "SKILL.md").read_text(), SKILL_MD)

    def test_a_stage_without_a_held_out_writer_is_refused(self) -> None:
        with self.assertRaisesRegex(QueueError, "no held-out writer"):
            Author(router=FakeRouter(self.root / "l2", []), sandbox=test_sandbox, model="s", state=self.state)(
                context(self.worktree, "generator"))


if __name__ == "__main__":
    unittest.main()


class GeneratorPromptsStateTheIdRule(unittest.TestCase):
    """A prompt that leaves out the gate's id rule fails every family at "row format" (pilot, 2026-12-01)."""

    PROMPTS = Path(__file__).resolve().parents[1] / "src" / "p90" / "factory" / "prompts"

    def test_the_gate_rule_is_the_one_the_prompts_state(self) -> None:
        self.assertEqual(ROW_ID.pattern, r"[dhv]-[A-Za-z0-9-]{1,40}",
                         "ROW_ID changed: restate the id rule in generator_a.md, generator_b.md and generator_c.md")

    def test_each_prompt_states_the_rule_with_an_example_the_gate_accepts(self) -> None:
        for name, prefix in (("generator_a.md", "d-"), ("generator_b.md", "h-"), ("generator_c.md", "v-")):
            with self.subTest(name):
                text = " ".join((self.PROMPTS / name).read_text(encoding="utf-8").split())
                self.assertIn(f"starts with `{prefix}`, then 1 to 40 letters, digits or hyphens", text)
                example = re.search(r"for example `([^`]+)`", text)
                self.assertIsNotNone(example)
                self.assertTrue(example.group(1).startswith(prefix))
                self.assertIsNotNone(ROW_ID.fullmatch(example.group(1)))

    def test_an_id_without_the_prefix_fails_row_format(self) -> None:
        row = {"id": "cms1500-claim-s0-t773-00", "sample_no": 773, "input": "x", "expected": "y"}
        with self.assertRaises(GateFailed) as caught:
            parse_rows((json.dumps(row) + "\n").encode())
        self.assertEqual(caught.exception.gate, "row format")
        good = {**row, "id": "d-s0-t773-00"}
        self.assertEqual(parse_rows((json.dumps(good) + "\n").encode()), [good])
