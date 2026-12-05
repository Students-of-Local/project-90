"""Pruning family worktrees the queue no longer needs: done, failed and held families give theirs back."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
from unittest import mock

from p90.cli import main
from p90.factory.grade import Grader
from p90.factory.ledger import STATE_ENV
from p90.factory.queue import (
    HELDOUT_HOLD_REASON, STAGES, HeldoutFailed, QueueError, StageContext, failed_before_heldout, heldout_only_path,
)
from tests.test_factory_queue import QueueHarness, no_auto_rewinds, stage_file

CASES = [{"input": "a blind input kept for the prune tests", "expected": "a blind answer for them"}]
DEV = {"summary": {"passed": 7, "total": 7, "failures": 0}}
SUMMARY = {"summary": {"passed": 3, "total": 3, "failures": 0, "pass_rate": 100.0}}


class PruneHarness(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        # As in the real repository, runs/ is gitignored, so its files live only in the worktree.
        (self.repo / ".gitignore").write_text("runs/\n")
        self.git(self.repo, "add", ".gitignore")
        self.git(self.repo, "commit", "-q", "-m", "ignore runs")
        self.git(self.repo, "push", "-q", "origin", "HEAD:main")
        self.graded: list[tuple[str, str, bool]] = []
        self.authored: list[tuple[str, str, bool]] = []
        self.bodies: dict[str, str] = {}
        self.fail_stage: str | None = None
        self.queue.progress = lambda event: None
        self.queue.grader = self.grade

    def hold(self, text: str | None) -> None:
        path = heldout_only_path(self.state)
        if text is None:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def worktree(self, family_id: str) -> Path:
        return self.state / "worktrees" / family_id

    def kept(self, family_id: str) -> Path:
        return self.state / "factory" / "kept-runs" / family_id

    def author(self, ctx: StageContext) -> None:
        self.authored.append((ctx.family_id, ctx.stage, ctx.worktree.is_dir()))
        if ctx.stage == self.fail_stage:
            raise QueueError("the stage failed")
        stage_file(ctx, ctx.stage)
        if ctx.stage == "generator":
            ctx.write_heldout(CASES)
        if ctx.stage == "dev_eval":
            out = ctx.worktree / "runs" / ctx.family_id / "dev_distilled.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(DEV))

    def grade(self, ctx) -> None:
        self.graded.append((ctx.family_id, ctx.stage, ctx.worktree.is_dir()))
        results = ctx.worktree / "results" / ctx.family_id
        if ctx.stage == "heldout":
            results.mkdir(parents=True, exist_ok=True)
            for mode in ("bare", "distilled"):
                (results / f"heldout_{mode}.json").write_text(json.dumps(SUMMARY))
        elif ctx.stage == "pr":
            grader = Grader(router=mock.Mock(ledger=self.queue.ledger), state=self.state, model="student")
            _title, self.bodies[ctx.family_id] = grader.pr_text(
                ctx.worktree, ctx.family_id, {"student_model": "student"}, {"tasks": [], "title": "a family"})

    def branch_exists(self, family_id: str) -> bool:
        branch = f"factory/family-{family_id}"
        return bool(self.git(self.repo, "branch", "--list", branch)) and bool(
            self.git(self.origin, "branch", "--list", branch))

    def done_unpruned(self, family_id: str) -> dict:
        """A family carried to done with the prune hook off, so a test can prune it by hand."""
        self.queue.add(family_id)
        with mock.patch.object(self.queue, "_prune", return_value="absent"):
            self.queue.resume(self.author, family_id)
        row = self.queue.row(family_id)
        self.assertEqual((row["status"], row["stage"]), ("done", "pr"))
        self.assertTrue(self.worktree(family_id).is_dir())
        return row


class PruneCase(PruneHarness):
    def test_case_1_done_family_loses_its_worktree_not_its_branch(self) -> None:
        self.queue.add("a")
        self.queue.resume(self.author, "a")
        self.assertEqual(self.queue.row("a")["status"], "done")
        self.assertFalse(self.worktree("a").exists())
        self.assertTrue(self.branch_exists("a"))
        self.assertNotIn(str(self.worktree("a").resolve()), self.git(self.repo, "worktree", "list"))
        self.assertEqual(json.loads((self.kept("a") / "dev_distilled.json").read_text()), DEV)

    @no_auto_rewinds
    def test_case_2_failed_family_loses_its_worktree(self) -> None:
        self.fail_stage = "spec"
        self.queue.add("a")
        for _ in range(3):
            self.queue.resume(self.author, "a")
        row = self.queue.row("a")
        self.assertEqual((row["status"], row["attempts"]), ("failed", 3))
        self.assertFalse(self.worktree("a").exists())
        self.assertTrue(self.branch_exists("a"))

    @no_auto_rewinds
    def test_a_stage_that_failed_after_writing_still_loses_its_worktree(self) -> None:
        def author(ctx: StageContext) -> None:
            if ctx.stage == "spec":
                stage_file(ctx, "half a spec")  # as the real spec stage writes protocol.json before its model call
                raise QueueError("reply not parseable")
            self.author(ctx)

        self.queue.add("a")
        with mock.patch.object(self.queue, "_prune", return_value="absent"):
            for _ in range(3):
                self.queue.resume(author, "a")
        self.assertEqual(self.queue.row("a")["status"], "failed")
        left = self.git(self.worktree("a"), "status", "--porcelain")
        self.assertTrue(left)
        self.assertEqual(self.queue._prune("a", dry_run=True), "would prune")
        self.assertEqual(self.git(self.worktree("a"), "status", "--porcelain"), left)
        self.assertEqual(self.queue._prune("a"), "pruned")
        self.assertFalse(self.worktree("a").exists())
        self.assertTrue(self.branch_exists("a"))

    def test_a_family_that_failed_heldout_keeps_what_the_grading_left(self) -> None:
        def grade(ctx) -> None:
            if ctx.stage == "heldout":  # as a failed blind grading leaves its results uncommitted, then fails
                results = ctx.worktree / "results" / ctx.family_id
                results.mkdir(parents=True, exist_ok=True)
                (results / "heldout_left.json").write_text("{}")
                raise HeldoutFailed("held-out: 1 failure of 3 trials")
            self.grade(ctx)

        self.queue.grader = grade
        self.queue.add("a")
        with self.assertLogs("p90.factory", "WARNING"):
            self.queue.resume(self.author, "a")
        row = self.queue.row("a")
        self.assertEqual((row["status"], row["stage"]), ("failed", "dev_eval"))  # the row keeps the last stage done
        self.assertTrue((self.worktree("a") / "results" / "a" / "heldout_left.json").is_file())
        self.assertEqual(self.queue._prune("a", dry_run=True), "kept (not on the branch: results/a/heldout_left.json)")

    def test_only_a_stage_before_heldout_counts_as_failed_before_heldout(self) -> None:
        # The row holds the last stage that finished; the stage that failed is the next one.
        expected = {"claimed": True, "spec": True, "generator": True, "dev_eval": False, "heldout": False,
                    "certified": False, "pr": False}
        self.assertEqual(set(expected), set(STAGES))
        for stage, dead in expected.items():
            self.assertEqual(failed_before_heldout({"status": "failed", "stage": stage}), dead, stage)
            for status in ("queued", "running", "done"):
                self.assertFalse(failed_before_heldout({"status": status, "stage": stage}), (status, stage))

    def test_a_failed_restore_leaves_no_partial_copy(self) -> None:
        self.hold("b\n")
        self.queue.add("a")
        self.queue.resume(self.author, "a")
        self.assertFalse(self.worktree("a").exists())

        def copy(source, target):
            Path(target).mkdir(parents=True)
            (Path(target) / "half.json").write_text("{")
            raise OSError("disk full")

        self.hold(None)
        with mock.patch("p90.factory.queue.copy_regular_files", side_effect=copy), \
                self.assertLogs("p90.factory", "WARNING"):
            self.queue._worktree("a", "factory/family-a", "main")
        self.assertEqual(sorted(p.name for p in (self.worktree("a") / "runs").iterdir()), [])

    def test_case_3_held_family_is_pruned_once_and_not_rebuilt_while_held(self) -> None:
        self.hold("b\n")
        self.queue.add("a")
        self.queue.resume(self.author, "a")
        row = self.queue.row("a")
        self.assertEqual((row["stage"], row["status"], row["parked_reason"]), ("dev_eval", "queued", HELDOUT_HOLD_REASON))
        self.assertFalse(self.worktree("a").exists())
        with mock.patch.object(self.queue, "_worktree", side_effect=AssertionError("rebuilt while held")):
            for _ in range(2):
                self.queue.resume(self.author, "a")
        self.assertFalse(self.worktree("a").exists())
        self.assertEqual(self.queue.row("a"), row)
        self.assertEqual(self.graded, [])

    def test_case_4_lifting_the_hold_rebuilds_the_worktree_and_runs_heldout(self) -> None:
        self.hold("b\n")
        self.queue.add("a")
        self.queue.resume(self.author, "a")
        self.assertFalse(self.worktree("a").exists())
        self.hold(None)
        self.queue.resume(self.author, "a")
        self.assertEqual([(stage, there) for _f, stage, there in self.graded],
                         [("heldout", True), ("certified", True), ("pr", True)])
        self.assertEqual(self.queue.row("a")["status"], "done")

    def test_case_5_a_worktree_ahead_of_last_commit_is_kept(self) -> None:
        self.done_unpruned("a")
        self.git(self.worktree("a"), "commit", "-q", "--allow-empty", "-m", "not recorded in the row")
        with self.assertLogs("p90.factory", "WARNING") as logs:
            self.assertEqual(self.queue._prune("a"), "kept (worktree HEAD is not last_commit)")
        self.assertTrue(self.worktree("a").is_dir())
        self.assertIn("family a: worktree kept: worktree HEAD is not last_commit", "\n".join(logs.output))

    def test_case_6_a_branch_origin_does_not_have_is_kept(self) -> None:
        row = self.done_unpruned("a")
        self.git(self.repo, "update-ref", f"refs/remotes/origin/{row['branch']}", f"{row['last_commit']}^")
        with self.assertLogs("p90.factory", "WARNING") as logs:
            self.assertEqual(self.queue._prune("a"), f"kept (origin/{row['branch']} is not last_commit)")
        self.assertTrue(self.worktree("a").is_dir())
        self.assertIn(f"family a: worktree kept: origin/{row['branch']} is not last_commit", "\n".join(logs.output))

    def test_case_7_a_failed_worktree_remove_changes_no_row_and_raises_nothing(self) -> None:
        real = self.queue._git

        def git(*args, **kwargs):
            if args[:2] == ("worktree", "remove"):
                raise QueueError("git worktree failed (exit 1)")
            return real(*args, **kwargs)

        self.queue.add("a")
        with mock.patch.object(self.queue, "_git", side_effect=git), self.assertLogs("p90.factory", "WARNING") as logs:
            self.queue.resume(self.author, "a")
        row = self.queue.row("a")
        self.assertEqual((row["status"], row["stage"], row["parked_reason"], row["attempts"]), ("done", "pr", "", 0))
        self.assertTrue(self.worktree("a").is_dir())
        self.assertIn("family a: worktree kept: prune failed (QueueError)", "\n".join(logs.output))

    @no_auto_rewinds
    def test_case_9_a_failed_family_retried_after_its_prune_runs_in_a_rebuilt_worktree(self) -> None:
        self.fail_stage = "generator"
        self.queue.add("a")
        for _ in range(3):
            self.queue.resume(self.author, "a")
        self.assertEqual(self.queue.row("a")["status"], "failed")
        self.assertFalse(self.worktree("a").exists())
        self.fail_stage, self.authored = None, []
        self.queue.retry("a", "the stage failed on a lane outage")
        self.queue.resume(self.author, "a")
        self.assertEqual(self.authored, [("a", "generator", True), ("a", "dev_eval", True)])
        self.assertEqual(self.queue.row("a")["status"], "done")

    def test_case_10_a_held_family_keeps_its_dev_score_for_the_pr(self) -> None:
        self.hold("b\n")
        self.queue.add("a")
        self.queue.resume(self.author, "a")
        self.assertFalse(self.worktree("a").exists())
        self.assertNotIn("dev_distilled", self.git(self.repo, "ls-tree", "-r", "--name-only", "factory/family-a"))
        kept = self.kept("a") / "dev_distilled.json"
        self.assertEqual(json.loads(kept.read_text()), DEV)
        self.assertEqual((oct(kept.stat().st_mode & 0o777), oct(kept.parent.stat().st_mode & 0o777)), ("0o600", "0o700"))
        self.hold(None)
        self.queue.resume(self.author, "a")
        self.assertIn("- Dev, distilled: 7/7", self.bodies["a"])
        self.assertNotIn("no saved run", self.bodies["a"])

    def test_case_11_a_symlink_under_runs_is_not_copied(self) -> None:
        outside = self.root / "outside.txt"
        outside.write_text("not the family's")
        self.queue.add("a")
        with mock.patch.object(self.queue, "_prune", return_value="absent"):
            self.queue.resume(self.author, "a")
        runs = self.worktree("a") / "runs" / "a"
        (runs / "link").symlink_to(outside)
        (runs / "nested").mkdir()
        (runs / "nested" / "more.json").write_text("{}")
        (runs / "linked-dir").symlink_to(self.root)
        with self.assertLogs("p90.factory", "WARNING"):
            self.assertEqual(self.queue._prune("a"), "pruned")
        self.assertFalse(self.worktree("a").exists())
        found = sorted(p.relative_to(self.kept("a")).as_posix() for p in self.kept("a").rglob("*"))
        self.assertEqual(found, ["dev_distilled.json", "nested", "nested/more.json"])
        self.assertEqual(oct((self.kept("a") / "nested").stat().st_mode & 0o777), "0o700")
        self.assertTrue(outside.exists())

    def test_case_11_a_failed_copy_keeps_the_worktree(self) -> None:
        self.done_unpruned("a")
        with mock.patch("p90.factory.queue.shutil.copyfileobj", side_effect=OSError("disk full")), \
                self.assertLogs("p90.factory", "WARNING") as logs:
            self.assertEqual(self.queue._prune("a"), "kept (runs/ copy failed)")
        self.assertTrue((self.worktree("a") / "runs" / "a" / "dev_distilled.json").is_file())
        self.assertFalse(self.kept("a").exists())
        self.assertEqual([p.name for p in self.kept("a").parent.iterdir()], [])  # no partial copy left
        self.assertIn("runs/ copy failed (OSError)", "\n".join(logs.output))

    def test_a_worktree_with_files_not_on_the_branch_is_kept(self) -> None:
        self.done_unpruned("a")
        left = self.worktree("a") / "results" / "a" / "heldout_left.json"  # as a failed held-out grading leaves it
        left.parent.mkdir(parents=True, exist_ok=True)
        left.write_text("{}")
        with self.assertLogs("p90.factory", "WARNING"):
            self.assertEqual(self.queue._prune("a"), "kept (not on the branch: results/a/heldout_left.json)")
        self.assertTrue(left.is_file())
        left.unlink()
        cache = self.worktree("a") / "pkg" / "__pycache__" / "mod.pyc"
        cache.parent.mkdir(parents=True)
        cache.write_bytes(b"x")
        self.assertEqual(self.queue._prune("a"), "pruned")

    def test_a_changed_tracked_file_keeps_the_worktree(self) -> None:
        self.done_unpruned("a")
        tracked = self.worktree("a") / ".gitignore"
        tracked.write_text("runs/\nmore/\n")
        with self.assertLogs("p90.factory", "WARNING"):
            self.assertEqual(self.queue._prune("a"), "kept (not on the branch: .gitignore)")

    def test_a_broken_folder_that_cannot_be_removed_still_reports_pruned(self) -> None:
        self.done_unpruned("a")
        (self.state / "worktrees" / "a.broken-1").mkdir()
        real = type(self.queue)._remove_paths

        def remove(paths):
            paths = list(paths)
            if any(".broken-" in path.name for path in paths):
                raise OSError("busy")
            real(paths)

        with mock.patch.object(type(self.queue), "_remove_paths", side_effect=remove), \
                self.assertLogs("p90.factory", "WARNING"):
            self.assertEqual(self.queue._prune("a"), "pruned")
        self.assertFalse(self.worktree("a").exists())

    def test_broken_folders_of_a_done_family_go_with_it(self) -> None:
        self.done_unpruned("a")
        self.done_unpruned("ab")
        for name in ("a.broken-1", "ab.broken-2"):
            (self.state / "worktrees" / name).mkdir()
            (self.state / "worktrees" / name / "left.txt").write_text("x")
        self.assertEqual(self.queue._prune("a"), "pruned")
        self.assertEqual(sorted(p.name for p in (self.state / "worktrees").iterdir()), ["ab", "ab.broken-2"])


class PruneCliCase(PruneHarness):
    def setUp(self) -> None:
        super().setUp()
        os.environ[STATE_ENV] = str(self.state)
        patcher = mock.patch("p90.factory.queue.repo_root", return_value=self.repo)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["factory", *argv])
        return code, out.getvalue(), err.getvalue()

    def test_case_8_dry_run_lists_and_deletes_nothing(self) -> None:
        self.done_unpruned("a")
        self.queue.add("b")
        with self.assertLogs("p90.factory", "WARNING"):  # b's status check fails, and says so
            code, out, _ = self.run_cli("prune", "--dry-run")
        self.assertEqual((code, out), (0, "a: would prune\nb: kept (status queued)\n"))
        self.assertTrue(self.worktree("a").is_dir())
        self.assertTrue(self.worktree("b").is_dir())
        self.assertFalse(self.kept("a").exists())
        with self.assertLogs("p90.factory", "WARNING"):
            code, out, _ = self.run_cli("prune")
        self.assertEqual((code, out), (0, "a: pruned\nb: kept (status queued)\n"))
        self.assertFalse(self.worktree("a").exists())
        with self.assertLogs("p90.factory", "WARNING"):
            self.assertEqual(self.run_cli("prune")[1], "a: absent\nb: kept (status queued)\n")


if __name__ == "__main__":
    import unittest

    unittest.main()
