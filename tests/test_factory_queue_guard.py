"""Round 1 (71-1): queue git calls that model code cannot steer."""
from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path
from unittest import mock

from p90.factory import queue as queue_module
from tests.test_factory_queue import FAKE, QueueHarness, write_cases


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

    def test_git_runs_with_no_lane_key_in_its_env(self) -> None:
        seen, real = [], subprocess.run

        def run(argv, *args, **kwargs):
            if argv and argv[0] == "git":
                seen.append(kwargs.get("env"))
            return real(argv, *args, **kwargs)

        with mock.patch.dict(os.environ, FAKE), mock.patch.object(queue_module.subprocess, "run", run):
            self.queue.add("f1")
            self.queue.resume(write_cases)
        self.assertEqual(self.family()["stage"], "pr")
        self.assertTrue(seen)
        for env in seen:
            self.assertIsNotNone(env)
            self.assertFalse([name for name, value in env.items() if any(key in value for key in FAKE.values())])
