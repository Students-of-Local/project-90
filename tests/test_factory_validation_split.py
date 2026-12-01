"""Generator C, the validation split: written from generator B's side, shown to the author, graded with dev (cases 1 to 16)."""
from __future__ import annotations

import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

from p90.factory.author import VALIDATION_GEN, Author, evaluate_dev, graded_files, skill_paths
from p90.factory.generate import ROW_ID
from p90.factory.outcomes import outcomes, record_outcome
from p90.factory.queue import QueueError, stage_paths
from tests.factory_family_fixtures import (
    CHECK_PY, FAMILY_ID, GEN_HELDOUT, GEN_VALIDATION, MANIFEST, SKILL_MD, FakeRouter, context, generator, make_worktree,
    reply, skill_files, test_sandbox,
)
from tests.test_factory_grader import SKILL, SKILL_MD_PATH, Harness

GEN = f"{SKILL}/gen/gen_dev.py"
GEN_C = f"{SKILL}/gen/gen_validation.py"
VALIDATION = f"{SKILL}/evals/validation.jsonl"
GEMINI, HAIKU, SONNET = "gemini-3.1-flash-lite", "claude-haiku-5-5", "claude-sonnet-5-5"


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines()]


class GeneratorC(unittest.TestCase):
    """The generator stage with A, C and B, on the fake router and the test sandbox."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.worktree = make_worktree(self.root)
        self.state = self.root / "state"
        for name, content in skill_files().items():
            (self.worktree / name).parent.mkdir(parents=True, exist_ok=True)
            (self.worktree / name).write_text(content)
        self.stored, self.writes, self.argv = [], 0, []

    def run_gen(self, *, gen_c: str = "", gen_b: str = "", c_model: str = GEMINI, c_text: str = "",
                c_files: dict | None = None) -> None:
        c_text = c_text or reply(c_files or {"gen_validation.py": gen_c or generator(GEN_VALIDATION)})
        replies = [(reply({GEN: generator()}), HAIKU), (c_text, c_model),
                   (reply({"gen_heldout.py": gen_b or generator(GEN_HELDOUT)}), GEMINI)]
        self.router = FakeRouter(self.root / "ledger", replies)
        record_outcome(self.router.ledger, FAMILY_ID, "spec", HAIKU, True)

        def watched(argv, cwd, timeout, **kw):
            self.argv.append(argv)
            return test_sandbox(argv, cwd, timeout, **kw)

        def writer(rows) -> int:
            self.writes += 1
            self.stored.extend(rows)
            return len(self.stored)

        Author(router=self.router, sandbox=watched, model="student-1", state=self.state)(
            context(self.worktree, "generator", writer))

    def failing(self, pattern: str, model: str = GEMINI, **kw) -> str:
        with self.assertRaisesRegex(QueueError, pattern) as caught:
            self.run_gen(**kw)
        self.assertIn((VALIDATION_GEN, model, False),
                      [(r["stage"], r["model"], r["passed"]) for r in outcomes(self.router.ledger)])
        self.assertEqual(len(self.router.calls), 2)  # B's route is never called
        self.assertFalse((self.worktree / VALIDATION).exists())
        self.assertEqual((self.writes, self.stored), (0, []))
        return str(caught.exception)

    def test_case_1_a_c_and_b_all_pass(self) -> None:
        self.run_gen()
        self.assertTrue((self.worktree / GEN_C).is_file())
        rows = jsonl(self.worktree / VALIDATION)
        self.assertEqual(Counter(row["sample_no"] for row in rows), {10: 5, 11: 5})
        self.assertTrue(all(row["id"].startswith("v-") for row in rows))
        self.assertEqual(self.writes, 1)
        self.assertEqual([(r["stage"], r["passed"]) for r in outcomes(self.router.ledger)],
                         [("spec", True), ("generator", True), ("validation_gen", True), ("heldout_gen", True)])
        self.assertEqual([(c["kind"], c["stage"]) for c in self.router.calls[1:]],
                         [("heldout_gen_not_anthropic", "validation_gen"), ("heldout_gen_not_anthropic", "heldout_gen")])

    def test_rule_2_c_sees_what_b_sees(self) -> None:
        self.run_gen()
        prompt = self.router.calls[1]["prompt"]
        self.assertIn(json.dumps(MANIFEST["output_schema"], indent=2), prompt)
        self.assertIn(CHECK_PY.strip(), prompt)
        self.assertIn("gen_validation.py", prompt)
        for marker in ("# Demo", SKILL_MD.splitlines()[-1], "GEN_DEV_MARKER", "item0x10x0", "bare_prompt"):
            self.assertNotIn(marker, prompt)

    def test_rule_6_seed_validation_same_n_as_b_and_a_rerun_reproduces_the_rows(self) -> None:
        self.run_gen()
        first = (self.worktree / VALIDATION).read_bytes()
        runs = [argv for argv in self.argv if "gen_validation.py" in argv]
        self.assertEqual([argv[-4:] for argv in runs], [["--seed", "validation", "--per-task", "5"]])
        b_run = next(argv for argv in self.argv if "gen_heldout.py" in argv)
        self.assertEqual(b_run[-2:], runs[0][-2:])
        self.run_gen()
        self.assertEqual((self.worktree / VALIDATION).read_bytes(), first)

    def test_case_2_c_from_the_spec_authors_family(self) -> None:
        self.failing(r"^validation writer is from the spec author's model family \(anthropic\)$", SONNET, c_model=SONNET)

    def test_case_3_c_model_family_unknown(self) -> None:
        self.failing("^validation writer's model family is unknown$", "auto", c_model="auto")

    def test_case_4_no_files_object(self) -> None:
        self.failing("^reply not parseable$", c_text="Here is the script: print(1)")

    def test_case_5_another_path_beside_the_script(self) -> None:
        files = {"gen_validation.py": generator(GEN_VALIDATION), f"{SKILL}/SKILL.md": "x"}
        self.failing(f"^path not allowed: {SKILL}/SKILL.md$", c_files=files)
        self.assertEqual((self.worktree / SKILL / "SKILL.md").read_text(), SKILL_MD)

    def test_case_6_a_missing_sample_no(self) -> None:
        self.failing("^validation gate coverage failed: sample_no 11$", gen_c=generator(GEN_VALIDATION, samples=(10,)))

    def test_case_7_a_c_input_equal_to_a_dev_input_after_folding(self) -> None:
        clash = generator(GEN_VALIDATION).replace(
            '"input": f"name: {name}; count: {k + 200}"',
            '"input": "NAME:  ITEM0X10X0;  count: 0" if (sample, k) == (10, 0) else f"name: {name}; count: {k + 200}"')
        self.assertNotEqual(clash, generator(GEN_VALIDATION))
        self.failing("^validation gate overlap failed: row 1$", gen_c=clash)

    def test_case_8_a_c_row_id_with_the_dev_prefix(self) -> None:
        bad = generator(GEN_VALIDATION).replace(
            '"id": f"v-{args.seed}-{sample}-{k}"', '"id": "d-x" if (sample, k) == (11, 1) else f"v-{args.seed}-{sample}-{k}"')
        self.assertNotEqual(bad, generator(GEN_VALIDATION))
        self.failing("^validation gate row format failed: row 7$", gen_c=bad)

    def test_case_9_a_b_input_equal_to_a_validation_input(self) -> None:
        clash = generator(GEN_HELDOUT).replace(
            '"input": f"name: {name}; count: {k + 100}"',
            '"input": "NAME: VALVALIDATIONX10X0;  COUNT: 200" if (sample, k) == (10, 0) else f"name: {name}; count: {k + 100}"')
        self.assertNotEqual(clash, generator(GEN_HELDOUT))
        with self.assertRaisesRegex(QueueError, "^held-out gate overlap failed: row 1$"):
            self.run_gen(gen_b=clash)
        self.assertIn(("heldout_gen", GEMINI, False),
                      [(r["stage"], r["model"], r["passed"]) for r in outcomes(self.router.ledger)])
        self.assertEqual(self.stored, [])


class DevEvalWithValidation(Harness):
    """dev_eval on a spec commit that holds dev.jsonl (6 rows) and validation.jsonl (v-10-0 and v-11-0)."""

    def setUp(self) -> None:
        super().setUp()
        self.failing_ids: list[set[str]] = []

    def dev(self, root: Path, sid: str, model: str, sandbox=None) -> dict:
        failing = self.failing_ids.pop(0)
        cases = [*jsonl(root / SKILL / "evals" / "dev.jsonl"), *jsonl(root / VALIDATION)]
        trials = [{"case_id": c["id"], "seed": 1, "grade_passed": c["id"] not in failing, "final_output": '{"name": 1}',
                   "grade_log": "FIX: name must be str."} for c in cases]
        return {"summary": {"failures": len(failing)}, "trials": trials}

    def run_dev(self, failing_ids: list[set[str]], replies: list[tuple[str, str]], evaluate=None) -> None:
        self.failing_ids, self.router.replies = failing_ids, replies
        Author(router=self.router, model="student-1", state=self.state, evaluate=evaluate or self.dev)(
            context(self.worktree, "dev_eval"))

    def test_case_10_no_validation_split(self) -> None:
        for content in (None, "", "\n"):
            with self.subTest(content=content):
                path = self.worktree / VALIDATION
                if content is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_text(content)
                with self.assertRaisesRegex(QueueError, "^dev eval gate failed: no validation split$"):
                    self.run_dev([set()], [])
                self.assertEqual(self.failing_ids, [set()])  # the eval never ran

    def test_case_11_one_failing_validation_trial_runs_a_fix_round(self) -> None:
        fixed = "---\nname: demo-fam\ndescription: fixed\n---\n\n# Fixed\n\nname is a string.\n"
        self.run_dev([{"v-10-0"}, set()], [(reply({SKILL_MD_PATH: fixed}), HAIKU)])
        self.assertEqual(len(self.router.calls), 1)
        prompt = self.router.calls[0]["prompt"]
        for text in ("v-10-0", json.dumps("name: val10x0; count: 0"), json.dumps({"name": "val10x0", "count": 0})):
            self.assertIn(text, prompt)
        self.assertNotIn("v-11-0", prompt)
        self.assertEqual([(r["model"], r["passed"]) for r in outcomes(self.router.ledger) if r["stage"] == "dev_eval"],
                         [(HAIKU, True)])

    def test_case_12_every_dev_and_validation_trial_passes(self) -> None:
        self.run_dev([set()], [])
        self.assertEqual(self.router.calls, [])

    def test_case_13_a_fix_that_rewrites_the_validation_split_is_refused(self) -> None:
        before = (self.worktree / VALIDATION).read_bytes()
        with self.assertRaisesRegex(QueueError, f"^path not allowed: {VALIDATION}$"):
            self.run_dev([{"v-10-0"}], [(reply({VALIDATION: ""}), HAIKU)])
        self.assertEqual((self.worktree / VALIDATION).read_bytes(), before)

    def test_rule_12_the_validation_split_and_its_script_are_pinned(self) -> None:
        (self.worktree / GEN_C).parent.mkdir(parents=True, exist_ok=True)
        (self.worktree / GEN_C).write_text("print()\n")
        pinned = graded_files(self.worktree, FAMILY_ID)
        self.assertIn(VALIDATION, pinned)
        self.assertIn(GEN_C, pinned)
        self.assertEqual(skill_paths(FAMILY_ID)["validation"], VALIDATION)
        for name in (VALIDATION, GEN_C):
            with self.subTest(name=name):
                def tampering(root, sid, model, sandbox=None, name=name):
                    (self.worktree / name).write_text((self.worktree / name).read_text() + "\n")
                    return {"summary": {"failures": 0}, "trials": []}

                with self.assertRaisesRegex(QueueError, f"^dev eval gate failed: {name} changed after the generator stage$"):
                    self.run_dev([], [], evaluate=tampering)


class Paths(unittest.TestCase):
    def test_case_14_stage_paths(self) -> None:
        generator_paths = stage_paths(FAMILY_ID, "generator")
        self.assertIn(GEN_C, generator_paths)
        self.assertIn(VALIDATION, generator_paths)
        self.assertEqual(stage_paths(FAMILY_ID, "dev_eval"),
                         (f"{SKILL}/SKILL.md", f"{SKILL}/scripts/render.py", f"{SKILL}/manifest.json", f"runs/{FAMILY_ID}/"))

    def test_case_15_row_id(self) -> None:
        for good in ("v-t1-00", "d-x", "h-x"):
            self.assertIsNotNone(ROW_ID.fullmatch(good), good)
        for bad in ("x-t1", "v-"):
            self.assertIsNone(ROW_ID.fullmatch(bad), bad)


class EvaluateDev(unittest.TestCase):
    def test_case_16_the_graded_dev_file_is_dev_then_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            evals = root / SKILL / "evals"
            evals.mkdir(parents=True)
            dev = [{"id": f"d-{k}", "sample_no": 10, "input": f"in {k}", "expected": "out"} for k in range(2)]
            val = {"id": "v-0", "sample_no": 10, "input": "in v", "expected": "out"}
            (evals / "dev.jsonl").write_text("".join(json.dumps(row) + "\n" for row in dev))
            (evals / "validation.jsonl").write_text(json.dumps(val) + "\n")
            before = (evals / "dev.jsonl").read_bytes()
            seen = []

            def evaluate_skill(sid, **kw):
                seen.append((kw["split"], (kw["root"] / SKILL / "evals" / "dev.jsonl").read_text().splitlines()))
                return {"trials": []}

            with mock.patch("p90.runner.evaluate_skill", evaluate_skill):
                evaluate_dev(root, FAMILY_ID, "student-1", sandbox=test_sandbox)
            self.assertEqual(seen, [("dev", [json.dumps(row) for row in [*dev, val]])])
            self.assertEqual((evals / "dev.jsonl").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
