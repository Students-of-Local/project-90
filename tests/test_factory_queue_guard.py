"""Round 1 (71-1, 71-2, 71-3): what a stage may change, and git calls that model code cannot steer."""
from __future__ import annotations

import json
import os
import stat
import subprocess
from pathlib import Path
from unittest import mock

from p90.factory import queue as queue_module
from p90.factory.queue import QueueError
from tests.test_factory_queue import FAKE, QueueHarness, stage_file, write_cases

ROWS = '{"id": "h-1", "input": "a blind input copied out", "expected": "a blind answer copied out"}\n'


class StageAllowlist(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        (self.repo / "src" / "p90").mkdir(parents=True)
        (self.repo / "src" / "p90" / "core.py").write_text("trusted = True\n")
        (self.repo / ".gitignore").write_text("runs/\n")
        self.git(self.repo, "add", "-A")
        self.git(self.repo, "commit", "-q", "-m", "tracked code")
        self.git(self.repo, "push", "-q", "origin", "HEAD:main")
        self.git(self.repo, "fetch", "-q", "origin")

    def runner_writing(self, stage: str, path: str, text: str):
        def runner(ctx) -> None:
            write_cases(ctx)
            stage_file(ctx, ctx.stage)
            if ctx.stage == stage:
                target = ctx.worktree / path.format(id=ctx.family_id)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)
        return runner

    def test_a_stage_writing_outside_its_paths_is_refused_and_leaves_nothing(self) -> None:
        cases = {  # family: (stage, path, text)
            "workflow": ("spec", ".github/workflows/x.yml", "on: push\n"),
            "coverage-md": ("spec", "research/frame/COVERAGE.md", "all covered\n"),
            "src-new": ("spec", "src/p90/evil.py", "import os\n"),
            "src-changed": ("dev_eval", "src/p90/core.py", "trusted = False\n"),
            "gen-render": ("generator", "skills/{id}/scripts/render.py", ROWS),
            "gen-runs-own": ("generator", "runs/{id}/heldout-copy.jsonl", ROWS),
            "dev-runs-other": ("dev_eval", "runs/stash/rows.jsonl", ROWS),
            "dev-checker": ("dev_eval", "skills/{id}/scripts/check.py", "def check_grade(c, o): return []\n"),
        }
        stages = ("claimed", "spec", "generator", "dev_eval")
        for family_id, (stage, path, text) in cases.items():
            with self.subTest(family_id):
                self.queue.add(family_id)
                kept = self.state / "worktrees" / family_id / "runs" / family_id / "kept.json"
                kept.parent.mkdir(parents=True)
                kept.write_text("{}")  # ignored, from an earlier run: an ignored folder that already exists
                self.queue.resume(self.runner_writing(stage, path, text), family_id)
                row, name = self.queue.row(family_id), path.format(id=family_id)
                self.assertEqual(kept.read_text(), "{}")
                self.assertEqual((row["stage"], row["parked_reason"]),
                                 (stages[stages.index(stage) - 1], f"{stage} stage changed a path it may not: {name}"))
                worktree = self.state / "worktrees" / family_id
                left = worktree / name
                self.assertFalse(left.exists() and left.read_text() == text, name)
                self.assertEqual((worktree / "src" / "p90" / "core.py").read_text(), "trusted = True\n")
                history = self.git(self.origin, "log", "-p", f"factory/family-{family_id}")
                self.assertNotIn(text.strip(), history)

    # Round 2 (r2-L2): a stage that raises gets the same restore, and its own error goes on.
    def test_case_12_a_stage_that_writes_outside_its_paths_then_raises_is_put_back(self) -> None:
        class StageBoom(Exception):
            pass

        self.queue.add("boom")
        worktree = self.state / "worktrees" / "boom"
        config = (self.repo / ".git" / "config").read_bytes()

        def runner(ctx) -> None:
            (ctx.worktree / "src" / "p90" / "core.py").write_text("trusted = False\n")
            (ctx.worktree / "src" / "p90" / "evil.py").write_text("import os\n")
            (ctx.worktree / "runs" / "stash").mkdir(parents=True)
            (ctx.worktree / "runs" / "stash" / "rows.jsonl").write_text(ROWS)
            raise StageBoom("the stage failed")

        with self.assertRaises(StageBoom):
            self.queue._advance_family("boom", runner)
        self.assertEqual((worktree / "src" / "p90" / "core.py").read_text(), "trusted = True\n")
        self.assertFalse((worktree / "src" / "p90" / "evil.py").exists())
        self.assertFalse((worktree / "runs" / "stash" / "rows.jsonl").exists())
        self.assertEqual((self.repo / ".git" / "config").read_bytes(), config)

        def pinned(ctx) -> None:
            with (self.repo / ".git" / "config").open("a") as handle:
                handle.write("[core]\n\tfsmonitor = /bin/true\n")
            raise StageBoom("the stage failed")

        with self.assertRaises(StageBoom):
            self.queue._advance_family("boom", pinned)
        self.assertEqual((self.repo / ".git" / "config").read_bytes(), config)

    def test_a_stage_inside_its_paths_moves_on(self) -> None:
        self.queue.add("ok")
        self.queue.resume(self.runner_writing("dev_eval", "runs/{id}/dev_distilled.json", "{}"), "ok")
        self.assertEqual(self.queue.row("ok")["stage"], "pr")
        self.assertFalse((self.state / "worktrees" / "ok").exists())  # pruned once done; its runs/ files are kept
        self.assertEqual((self.state / "factory" / "kept-runs" / "ok" / "dev_distilled.json").read_text(), "{}")

    def test_dev_eval_may_change_only_the_manifest_fix_keys(self) -> None:
        """A dev fix that wires render.py changes the manifest; the queue itself refuses any other key."""
        spec = {"id": "x", "checker": "scripts/check.py", "max_attempts": 3, "think": False,
                "output_schema": {"type": "object"}}
        cases = {  # family: (manifest dev_eval writes, parked reason or None)
            "wired": ({**spec, "renderer": "scripts/render.py", "output_schema": {"type": "object", "required": ["a"]},
                       "honesty_probe_inputs": [{"a": 1}, {"a": 2}]}, None),
            "swapped": ({"renderer": "scripts/render.py"}, "dev_eval stage changed a manifest key it may not"),
            "retyped": ({**spec, "think": 0}, "dev_eval stage changed a manifest key it may not"),
            "removed": (None, "dev_eval stage changed a manifest key it may not"),
        }
        for family_id, (written, reason) in cases.items():
            with self.subTest(family_id):
                def runner(ctx, written=written) -> None:
                    write_cases(ctx)
                    stage_file(ctx, ctx.stage)
                    manifest = ctx.worktree / "skills" / ctx.family_id / "manifest.json"
                    if ctx.stage == "spec":
                        manifest.write_text(json.dumps(spec))
                    elif ctx.stage == "dev_eval" and written is None:
                        manifest.unlink()
                    elif ctx.stage == "dev_eval":
                        manifest.write_text(json.dumps(written))

                self.queue.add(family_id)
                self.queue.resume(runner, family_id)
                row = self.queue.row(family_id)
                manifest = self.state / "worktrees" / family_id / "skills" / family_id / "manifest.json"
                if reason is None:  # done, so its worktree is pruned: read the branch
                    shown = self.git(self.repo, "show", f"{row['branch']}:skills/{family_id}/manifest.json")
                    self.assertEqual((row["stage"], json.loads(shown)), ("pr", written))
                else:
                    self.assertEqual((row["stage"], row["parked_reason"]), ("generator", reason))
                    self.assertEqual(json.loads(manifest.read_text()), spec)  # put back as the spec stage left it

    def test_dev_eval_may_turn_runtime_reads_input_on_and_nothing_more(self) -> None:
        """A spec from before the factory set runtime_reads_input gets it in dev_eval; only missing or false to true."""
        spec = {"id": "x", "checker": "scripts/check.py", "max_attempts": 3, "think": False,
                "output_schema": {"type": "object"}}
        refused = "dev_eval stage changed a manifest key it may not"
        cases = {  # family: (manifest the spec stage writes, manifest dev_eval writes, parked reason or None)
            "missing-on": (spec, {**spec, "runtime_reads_input": True}, None),
            "false-on": ({**spec, "runtime_reads_input": False}, {**spec, "runtime_reads_input": True}, None),
            "true-off": ({**spec, "runtime_reads_input": True}, {**spec, "runtime_reads_input": False}, refused),
            "on-and-more": (spec, {**spec, "runtime_reads_input": True, "max_attempts": 4}, refused),
            "to-yes": (spec, {**spec, "runtime_reads_input": "yes"}, refused),
            "yes-on": ({**spec, "runtime_reads_input": "yes"}, {**spec, "runtime_reads_input": True}, refused),
        }
        for family_id, (first, written, reason) in cases.items():
            with self.subTest(family_id):
                def runner(ctx, first=first, written=written) -> None:
                    write_cases(ctx)
                    stage_file(ctx, ctx.stage)
                    manifest = ctx.worktree / "skills" / ctx.family_id / "manifest.json"
                    if ctx.stage == "spec":
                        manifest.write_text(json.dumps(first))
                    elif ctx.stage == "dev_eval":
                        manifest.write_text(json.dumps(written))

                self.queue.add(family_id)
                self.queue.resume(runner, family_id)
                row = self.queue.row(family_id)
                manifest = self.state / "worktrees" / family_id / "skills" / family_id / "manifest.json"
                if reason is None:
                    shown = self.git(self.repo, "show", f"{row['branch']}:skills/{family_id}/manifest.json")
                    self.assertEqual((row["stage"], json.loads(shown)), ("pr", written))
                else:
                    self.assertEqual((row["stage"], row["parked_reason"]), ("generator", reason))
                    self.assertEqual(json.loads(manifest.read_text()), first)

    def test_a_commit_of_a_path_outside_the_stage_is_refused(self) -> None:
        self.queue.add("f1")
        worktree = self.state / "worktrees" / "f1"
        (worktree / "README.md").write_text("changed\n")
        with self.assertRaisesRegex(QueueError, r"^spec stage changed a path it may not: README\.md$"):
            self.queue._commit(worktree, "f1", "spec", self.family()["last_commit"])
        self.assertFalse((worktree / "README.md").exists())


class GitCalls(QueueHarness):
    def common(self) -> Path:
        return self.repo / ".git"

    def plant(self, marker: Path) -> None:
        """What model code that reached git's own files could leave: an fsmonitor command and hooks."""
        script = self.root / "planted.sh"
        script.write_text(f"#!/bin/sh\necho ran >> {marker}\n")
        script.chmod(0o755)
        with (self.common() / "config").open("a") as handle:
            handle.write(f"[core]\n\tfsmonitor = {script}\n")
        for hook in ("pre-commit", "post-commit", "reference-transaction", "post-checkout", "post-index-change"):
            path = self.common() / "hooks" / hook
            path.parent.mkdir(exist_ok=True)
            path.write_text(script.read_text())
            path.chmod(path.stat().st_mode | stat.S_IEXEC)

    def test_a_planted_fsmonitor_or_hook_never_runs_on_a_queue_git_call(self) -> None:
        self.queue.add("f1")
        worktree, marker = self.state / "worktrees" / "f1", self.root / "ran.txt"
        self.plant(marker)
        (worktree / "skills" / "f1").mkdir(parents=True)
        (worktree / "skills" / "f1" / "SKILL.md").write_text("# skill\n")
        self.queue._commit(worktree, "f1", "spec", self.family()["last_commit"])
        self.queue._git("status", cwd=worktree)
        self.queue._git("reset", "-q", "--hard", "HEAD", cwd=worktree)
        self.assertFalse(marker.exists())

    def test_a_stage_that_changes_git_files_is_refused_and_they_are_put_back(self) -> None:
        for family_id, change in {
            "config": lambda: self.plant(self.root / "ran.txt"),
            "attributes": lambda: (self.common() / "info" / "attributes").write_text("* filter=x\n"),
            "worktree-config": lambda: (self.common() / "worktrees" / "worktree-config" / "config.worktree").write_text("[core]\n"),
        }.items():
            with self.subTest(family_id):
                self.queue.add(family_id)
                config = (self.common() / "config").read_bytes()

                def runner(ctx, change=change) -> None:
                    write_cases(ctx)
                    if ctx.stage == "spec":
                        change()

                self.queue.resume(runner, family_id)
                row = self.queue.row(family_id)
                self.assertEqual(row["stage"], "claimed")
                self.assertTrue(row["parked_reason"].startswith("spec stage changed git's own files"), row["parked_reason"])
                self.assertEqual((self.common() / "config").read_bytes(), config)
                self.assertFalse((self.common() / "info" / "attributes").exists())
                self.assertFalse((self.root / "ran.txt").exists())
                for hook in (self.common() / "hooks").glob("*"):
                    hook.unlink()

    def test_git_runs_with_no_lane_key_in_its_env(self) -> None:
        seen, real = [], subprocess.run

        def run(argv, *args, **kwargs):
            if argv and argv[0] == "git":
                seen.append(kwargs.get("env"))
            return real(argv, *args, **kwargs)

        with mock.patch.dict(os.environ, FAKE), mock.patch.object(queue_module.subprocess, "run", run):
            self.queue.add("f1")
            self.queue.resume(lambda ctx: (write_cases(ctx), stage_file(ctx, ctx.stage)))
        self.assertEqual(self.family()["stage"], "pr")
        self.assertTrue(seen)
        for env in seen:
            self.assertIsNotNone(env)
            self.assertFalse([name for name, value in env.items() if any(key in value for key in FAKE.values())])
