"""Queue claims and stage commits against a scratch repository with a local bare remote."""
from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import p90.factory.queue as queue_module
from p90.factory.queue import LeakedCredential, Queue, QueueError, stage_paths
from tests.test_factory_router import CFG, CREDIT_A_KEY, FAKE

KEY = FAKE[CREDIT_A_KEY]
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
}

TEST_CASES = [{"input": "a held-out case kept for the tests", "expected": "ok"}]


def no_auto_rewinds(test):
    """For a test of a family that keeps failing: none of the queue's automatic rewinds is left."""
    return mock.patch.object(queue_module, "AUTO_REWINDS", 0)(test)


def write_cases(ctx) -> None:
    """What every real generator does: store its blind cases through the queue."""
    if ctx.write_heldout:
        ctx.write_heldout(TEST_CASES)


def stage_file(ctx, text: str) -> None:
    """Write `text` where the stage may write, as a real stage would; nowhere for a stage that may write nothing."""
    paths = stage_paths(ctx.family_id, ctx.stage)
    if not paths:
        return
    folders = [p for p in paths if p.endswith("/") and not p.startswith("runs/")]
    target = ctx.worktree / (folders[0] + "note.txt" if folders else paths[1 if ctx.stage == "spec" else 0])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)


def grade(ctx) -> None:
    stage_file(ctx, f"graded {ctx.seeds}")


class QueueHarness(unittest.TestCase):
    """A scratch repository, remote and state directory."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.origin, self.repo, self.state = self.root / "origin.git", self.root / "repo", self.root / "state"
        before = dict(os.environ)
        os.environ.update(GIT_ENV)
        # A developer's own webhook settings must never receive events from a test.
        os.environ.update(P90_WEBHOOK_CONFIG=str(self.root / "no-webhook.json"), P90_WEBHOOK_TOKEN="")
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(before)))
        self.git(self.root, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.git(self.root, "clone", "-q", str(self.origin), str(self.repo))
        self.git(self.repo, "commit", "-q", "--allow-empty", "-m", "start")
        self.git(self.repo, "push", "-q", "origin", "HEAD:main")
        # Stage commits here are stamped with, and checked against, this repository's first commit: the real factory
        # floor is not in it. A test of the floor sets its own.
        self.start = self.git(self.repo, "rev-parse", "HEAD")
        for name in ("FACTORY_COMMIT", "HELDOUT_FLOOR"):
            patcher = mock.patch.object(queue_module, name, self.start)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.queue = Queue(self.repo, self.state, cfg=CFG, env=FAKE, grader=grade)

    def git(self, cwd: Path, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    def family(self) -> dict:
        return self.queue.row("f1")

    def remote_head(self) -> str:
        return self.git(self.origin, "rev-parse", "factory/family-f1")


class QueueCase(QueueHarness):
    def test_add_claims_a_family_with_a_pushed_commit(self) -> None:
        self.queue.add("f1", seeds=(7, 8))
        row = self.family()
        self.assertEqual((row["stage"], row["seeds"], row["last_commit"]), ("claimed", "[7, 8]", self.remote_head()))
        self.assertIn("P90-Stage: claimed", self.git(self.origin, "log", "-1", "--format=%B", row["branch"]))
        for bad in ("f1", "../evil", "Upper", KEY):
            with self.assertRaises(QueueError):
                self.queue.add(bad)
        self.assertEqual(len(self.queue.rows()), 1)

    def test_a_commit_carrying_a_key_is_refused_and_discarded(self) -> None:
        self.queue.add("f1")
        worktree = self.state / "worktrees" / "f1"
        (worktree / "skills" / "f1").mkdir(parents=True)
        (worktree / "skills" / "f1" / "SKILL.md").write_bytes(b"\x00" + KEY.encode())
        self.git(worktree, "add", "-A")
        self.git(worktree, "commit", "-q", "-m", "an earlier commit of the same stage")
        with self.assertRaises(LeakedCredential):
            self.queue._commit(worktree, "f1", "spec", self.family()["last_commit"])
        self.assertEqual(self.git(worktree, "rev-parse", "HEAD"), self.family()["last_commit"])
        self.assertFalse((worktree / "skills" / "f1" / "SKILL.md").exists())

    def test_a_worktree_broken_by_a_kill_is_rebuilt_without_deleting_it(self) -> None:
        self.queue.add("f1")
        row, worktree = self.family(), self.state / "worktrees" / "f1"
        self.git(self.repo, "worktree", "lock", str(worktree))
        (worktree / ".git").unlink()
        (worktree / "evidence.txt").write_text("kept")
        rebuilt = self.queue._worktree("f1", row["branch"], row["last_commit"])
        self.assertEqual(self.git(rebuilt, "rev-parse", "HEAD"), row["last_commit"])
        self.assertEqual(len(list(rebuilt.parent.glob("f1.broken-*/evidence.txt"))), 1)

    def test_one_factory_command_per_family_at_a_time(self) -> None:
        with self.queue._family("f1"), self.assertRaises(QueueError):
            self.queue.add("f1")
        self.assertEqual(self.queue.rows(), [])

    def test_add_and_other_families_go_on_while_one_family_runs(self) -> None:
        """A2-r1 #45 F9: a long resume no longer blocks the whole queue."""
        self.queue.add("f1")
        other = Queue(self.repo, self.state, cfg=CFG, env=FAKE, grader=grade)
        seen = []

        def runner(ctx) -> None:
            if not seen:
                other.add("f2")
                with self.assertRaises(QueueError):
                    other.resume(lambda ctx: None, "f1")
                other.resume(lambda ctx: (write_cases(ctx), seen.append(ctx.family_id)))  # f1 is skipped, f2 moves
            write_cases(ctx)
            seen.append(ctx.family_id)

        self.queue.resume(runner)
        self.assertEqual({row["id"]: row["stage"] for row in self.queue.rows()}, {"f1": "pr", "f2": "pr"})
        self.assertEqual(set(seen), {"f1", "f2"})


if __name__ == "__main__":
    unittest.main()
