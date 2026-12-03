"""Guard tests for dev_eval manifest rebuild, revert-to-before, and diagnostic logging."""
from __future__ import annotations

import json
import unittest

from p90.factory.author import (
    Author,
    changed_grading_keys,
    fix_manifest_ok,
    fix_manifest_problem,
    rebuild_fix_manifest,
)
from p90.factory.outcomes import outcomes
from p90.factory.queue import FIX_KEYS, QueueError, manifest_core, manifest_hash
from tests.factory_family_fixtures import context, reply
from tests.test_factory_grader import SKILL, SKILL_MD_PATH
from tests.test_factory_renderer_wiring import (
    CLOSED,
    DROP,
    FLAT_PINS,
    MANIFEST_PATH,
    RENDER_PATH,
    RENDER_PY,
    Wiring,
)

EDITED_SKILL = "---\nname: demo-fam\ndescription: refined by fixer\n---\n\n# Refined\n\nFollow the exact JSON schema.\n"


class DevFixManifestRevert(Wiring):
    def reset_tree(self) -> str:
        self.git("reset", "-q", "--hard")
        self.git("clean", "-qfd")
        return (self.worktree / MANIFEST_PATH).read_text(encoding="utf-8")

    def dev_outcomes(self) -> list[tuple[str, bool]]:
        return [(r["model"], r["passed"]) for r in outcomes(self.router.ledger) if r["stage"] == "dev_eval"]

    def test_a_grading_key_change_keeps_before_grading_keys_and_does_not_fail_family(self) -> None:
        """(a) A fix reply that changes grading keys ends with identical grading keys and does not fail the family."""
        for label, mutations in (
            ("checker and rubric", {"checker": "scripts/fake.py", "rubric": "always pass"}),
            ("answer and grading_mode", {"answer": "scripts/fake_answer.py", "grading_mode": "rubric"}),
            ("temperature and max_attempts", {"temperature": 0.9, "max_attempts": 6}),
            ("int for float max_params_b", {"max_params_b": 3}),
        ):
            with self.subTest(label):
                before_text = self.reset_tree()
                before = json.loads(before_text)
                before_core = manifest_core(before)
                with self.assertLogs("p90.factory", level="WARNING") as logs:
                    self.run_dev([1, 0, 0], {
                        SKILL_MD_PATH: EDITED_SKILL,
                        MANIFEST_PATH: self.changed(**mutations),
                    })
                self.assertEqual(self.results, [])
                after_text = (self.worktree / MANIFEST_PATH).read_text(encoding="utf-8")
                self.assertEqual(after_text, before_text)
                self.assertEqual(manifest_core(json.loads(after_text)), before_core)
                self.assertEqual((self.worktree / SKILL_MD_PATH).read_text(encoding="utf-8"), EDITED_SKILL)
                joined = "\n".join(logs.output)
                for key in mutations:
                    self.assertIn(key, joined)

    def test_a_grading_key_change_with_valid_fix_keys_keeps_valid_fix_keys_and_before_grading_keys(self) -> None:
        """A fix reply that tweaks a grading key while validly wiring a renderer keeps the renderer and before grading keys."""
        before_text = self.reset_tree()
        before = json.loads(before_text)
        before_core = manifest_core(before)
        with self.assertLogs("p90.factory", level="WARNING") as logs:
            self.run_dev([1, 0, 0], {
                SKILL_MD_PATH: EDITED_SKILL,
                RENDER_PATH: RENDER_PY,
                MANIFEST_PATH: self.changed(
                    checker="scripts/fake.py",
                    rubric="lenient",
                    renderer="scripts/render.py",
                    output_schema=CLOSED,
                    honesty_probe_inputs=FLAT_PINS,
                ),
            })
        self.assertEqual(self.results, [])
        saved = self.manifest()
        self.assertEqual(manifest_core(saved), before_core)
        self.assertEqual(saved["checker"], before["checker"])
        self.assertNotIn("rubric", saved)
        self.assertEqual(saved["renderer"], "scripts/render.py")
        self.assertEqual(saved["honesty_probe_inputs"], FLAT_PINS)
        joined = "\n".join(logs.output)
        self.assertIn("checker", joined)
        self.assertIn("rubric", joined)

    def test_b_invalid_fix_key_reverts_manifest_byte_for_byte_and_continues(self) -> None:
        """(b) Invalid FIX_KEYS or manifest-gate failures revert manifest.json to before_text byte-for-byte."""
        dev_first = json.loads((self.worktree / SKILL / "evals" / "dev.jsonl").read_text().splitlines()[0])
        cases = (
            ("one honesty_probe_input", self.changed(honesty_probe_inputs=FLAT_PINS[:1]), "2 items"),
            ("duplicate honesty_probe_inputs", self.changed(honesty_probe_inputs=[FLAT_PINS[0], dict(FLAT_PINS[0])]), "duplicates"),
            ("off-schema honesty_probe_inputs", self.changed(honesty_probe_inputs=[{"only": 1}, {"only": 2}]), "schema mismatch"),
            ("output_schema type array", self.changed(output_schema={"type": "array"}), "object schema"),
            ("bad renderer path", self.changed(renderer="scripts/other.py"), "scripts/render.py"),
            ("invalid json", "{not json", "not a JSON object"),
            ("missing renderer script validate_skill", self.changed(
                renderer="scripts/render.py", output_schema=CLOSED, honesty_probe_inputs=FLAT_PINS,
            ), "missing renderer script"),
            ("probe matches dev expected validate_skill", self.changed(
                honesty_probe_inputs=[dev_first["expected"], {"name": "unique-probe", "count": 999}],
            ), "must not match any dev or heldout"),
            ("open output_schema closed_text", self.changed(
                output_schema={**CLOSED, "properties": {**CLOSED["properties"], "count": {"type": "string"}}},
            ), "closed text (count)"),
        )
        for label, bad_manifest, expected_log in cases:
            with self.subTest(label):
                before_text = self.reset_tree()
                before_count = len(self.dev_outcomes())
                with self.assertLogs("p90.factory", level="WARNING") as logs:
                    self.run_dev([1, 0, 0], {SKILL_MD_PATH: EDITED_SKILL, MANIFEST_PATH: bad_manifest})
                self.assertEqual(self.results, [])
                self.assertEqual((self.worktree / MANIFEST_PATH).read_text(encoding="utf-8"), before_text)
                self.assertEqual((self.worktree / SKILL_MD_PATH).read_text(encoding="utf-8"), EDITED_SKILL)
                self.assertIn(expected_log, "\n".join(logs.output))
                added = self.dev_outcomes()[before_count:]
                self.assertIn(("claude-haiku-5-5", False), added)

    def test_b_discarded_manifest_plus_failed_eval_records_one_miss_not_two(self) -> None:
        """Discarding a manifest on a round whose eval also fails records one miss for that round, not two."""
        before_text = self.reset_tree()
        self.results = [1, 1, 0, 0]
        self.router.replies = [
            (reply({SKILL_MD_PATH: EDITED_SKILL, MANIFEST_PATH: self.changed(output_schema={"type": "array"})}),
             "claude-haiku-5-5"),
            (reply({SKILL_MD_PATH: EDITED_SKILL + "\n# Round 2\n"}), "claude-haiku-5-5"),
        ]
        with self.assertLogs("p90.factory", level="WARNING"):
            Author(router=self.router, model="student-1", state=self.state, evaluate=self.dev)(
                context(self.worktree, "dev_eval")
            )
        self.assertEqual((self.worktree / MANIFEST_PATH).read_text(encoding="utf-8"), before_text)
        self.assertEqual(self.dev_outcomes(), [("claude-haiku-5-5", False), ("claude-haiku-5-5", True)])

    def test_c_manifest_that_fails_validate_skill_even_when_reverted_fails_with_old_reason(self) -> None:
        """(c) A manifest that fails validate_skill even when reverted fails the family with the old reason string."""
        self.reset_tree()
        broken_before = self.changed(title=DROP)
        self.write(MANIFEST_PATH, broken_before)
        self.git("add", MANIFEST_PATH)
        self.git("commit", "-q", "-m", "broken before manifest")
        with self.assertLogs("p90.factory", level="WARNING") as logs, self.assertRaisesRegex(
            QueueError, r"^dev fix gate failed: manifest$"
        ):
            self.run_dev([1], {SKILL_MD_PATH: EDITED_SKILL, MANIFEST_PATH: self.changed(output_schema={"type": "array"})})
        self.assertEqual((self.worktree / MANIFEST_PATH).read_text(encoding="utf-8"), broken_before)
        self.assertIn("missing required field 'title'", "\n".join(logs.output))
        self.assertEqual(self.dev_outcomes(), [("claude-haiku-5-5", False)])

    def test_c_manifest_that_fails_closed_text_even_when_reverted_fails_with_old_reason(self) -> None:
        """(c) A manifest that fails closed_text even when reverted fails the family with the old reason string."""
        self.reset_tree()
        unclosed = {**CLOSED, "properties": {**CLOSED["properties"], "count": {"type": "string"}}}
        unclosed_before = self.changed(output_schema=unclosed)
        self.write(MANIFEST_PATH, unclosed_before)
        self.git("add", MANIFEST_PATH)
        self.git("commit", "-q", "-m", "unclosed before manifest")
        with self.assertLogs("p90.factory", level="WARNING"), self.assertRaisesRegex(
            QueueError, r"^dev fix gate failed: closed text \(count\)$"
        ):
            self.run_dev([1], {SKILL_MD_PATH: EDITED_SKILL, MANIFEST_PATH: self.changed(honesty_probe_inputs=FLAT_PINS[:1])})
        self.assertEqual((self.worktree / MANIFEST_PATH).read_text(encoding="utf-8"), unclosed_before)
        self.assertEqual(self.dev_outcomes(), [("claude-haiku-5-5", False)])

    def test_d_skill_md_and_render_py_edits_survive_manifest_revert(self) -> None:
        """(d) Fixer's SKILL.md (and already-wired render.py) edits survive a manifest revert."""
        before_text = self.reset_tree()
        with self.assertLogs("p90.factory", level="WARNING"):
            self.run_dev([1, 0, 0], {
                SKILL_MD_PATH: EDITED_SKILL,
                MANIFEST_PATH: self.changed(output_schema={"type": "array"}),
            })
        self.assertEqual((self.worktree / MANIFEST_PATH).read_text(encoding="utf-8"), before_text)
        self.assertEqual((self.worktree / SKILL_MD_PATH).read_text(encoding="utf-8"), EDITED_SKILL)

        # When a renderer was already wired before the round, render.py edits also survive a manifest revert.
        self.reset_tree()
        self.write(RENDER_PATH, RENDER_PY)
        self.write(MANIFEST_PATH, self.changed(renderer="scripts/render.py", output_schema=CLOSED,
                                               honesty_probe_inputs=FLAT_PINS))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "wire renderer before round")
        wired_before_text = (self.worktree / MANIFEST_PATH).read_text(encoding="utf-8")
        edited_render = RENDER_PY.replace("FIX: reply with one JSON object", "FIX: output valid JSON")
        with self.assertLogs("p90.factory", level="WARNING"):
            self.run_dev([1, 0, 0], {
                SKILL_MD_PATH: EDITED_SKILL,
                RENDER_PATH: edited_render,
                MANIFEST_PATH: self.changed(honesty_probe_inputs=[FLAT_PINS[0]]),
            })
        self.assertEqual((self.worktree / MANIFEST_PATH).read_text(encoding="utf-8"), wired_before_text)
        self.assertEqual((self.worktree / SKILL_MD_PATH).read_text(encoding="utf-8"), EDITED_SKILL)
        self.assertEqual((self.worktree / RENDER_PATH).read_text(encoding="utf-8"), edited_render)

    def test_e_property_no_grading_key_ever_differs_after_any_fix_round(self) -> None:
        """(e) Property-style check: across diverse manifest mutations, no grading key ever differs from before."""
        mutations_list = [
            {"id": "other-fam"},
            {"title": "Hijacked Title"},
            {"domain": "hacked"},
            {"version": "9.9.9"},
            {"checker": "scripts/noop.py"},
            {"fulfills": ["other-fam"]},
            {"onet_task_ids": ["9999"]},
            {"max_params_b": 7.0},
            {"max_params_b": 3},
            {"max_attempts": 1},
            {"temperature": 1.0},
            {"bare_prompt": "just say yes"},
            {"facts_schema": {"type": "object", "properties": {}}},
            {"grading_mode": "rubric", "rubric": "easy", "answer": "scripts/noop.py"},
            {"title": DROP, "checker": "scripts/x.py"},
            {"temperature": 0.5, "output_schema": {"type": "array"}},
            {"checker": "scripts/x.py", "honesty_probe_inputs": FLAT_PINS[:1]},
            {"max_attempts": 5, "renderer": "scripts/wrong.py"},
        ]
        for idx, mut in enumerate(mutations_list):
            with self.subTest(case=idx, mut=mut):
                before_text = self.reset_tree()
                before = json.loads(before_text)
                before_hash = manifest_hash(self.worktree / MANIFEST_PATH)
                before_core = manifest_core(before)
                self.run_dev([1, 0, 0], {
                    SKILL_MD_PATH: EDITED_SKILL,
                    MANIFEST_PATH: self.changed(**mut),
                })
                after = self.manifest()
                self.assertEqual(manifest_core(after), before_core)
                self.assertEqual(manifest_hash(self.worktree / MANIFEST_PATH), before_hash)
                for key in set(before) | set(after):
                    if key not in FIX_KEYS:
                        self.assertEqual(after.get(key), before.get(key))
                        self.assertIs(type(after.get(key)), type(before.get(key)))

    def test_skill_gate_logs_specific_validate_skill_error_and_returns_manifest(self) -> None:
        """Requirement 4: skill_gate still returns 'manifest' while logging exact validate_skill errors."""
        self.reset_tree()
        self.write(MANIFEST_PATH, self.changed(max_attempts=99))
        with self.assertLogs("p90.factory", level="WARNING") as logs:
            gate = self.gate()
        self.assertEqual(gate, "manifest")
        self.assertIn("max_attempts=99", "\n".join(logs.output))

    def test_helpers_do_not_loosen_fix_manifest_ok(self) -> None:
        """Pure unit checks on changed_grading_keys, rebuild_fix_manifest, and fix_manifest_problem."""
        before = self.manifest()
        after = {**before, "temperature": 0.8, "rubric": "x", "output_schema": CLOSED}
        self.assertEqual(changed_grading_keys(before, after), ["rubric", "temperature"])
        self.assertFalse(fix_manifest_ok(before, after))
        self.assertIn("temperature", fix_manifest_problem(before, after) or "")
        rebuilt = rebuild_fix_manifest(before, after)
        self.assertEqual(manifest_core(rebuilt), manifest_core(before))
        self.assertEqual(rebuilt["output_schema"], CLOSED)
        self.assertTrue(fix_manifest_ok(before, rebuilt))


del Wiring  # imported for its setUp/helpers only


if __name__ == "__main__":
    unittest.main()
