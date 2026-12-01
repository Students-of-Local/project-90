"""`Queue.rewind` and `p90 factory rewind`: a family is sent back to `claimed` so it is rebuilt on the current factory."""
from __future__ import annotations

import contextlib
import io
import json
import os
import stat
from unittest import mock

from p90.cli import main
from p90.factory.ledger import STATE_ENV
from p90.factory.queue import QueueError
from tests.test_factory_queue import KEY, QueueHarness, stage_file, write_cases

REASON = "built on the factory before the answer key"


def builder(version: str):
    def run(ctx) -> None:
        stage_file(ctx, f"{ctx.stage} {version}")
        write_cases(ctx)
    return run


def until(stages: int):
    """A resume gate that lets `stages` stages start, then holds the family."""
    left = [stages]

    def gate() -> bool:
        left[0] -= 1
        return left[0] >= 0
    return gate


class RewindCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.events: list[dict] = []
        self.queue.progress = self.events.append
        self.queue.add("f1")
        self.claim = self.family()["last_commit"]
        self.log = self.state / "rewinds.jsonl"

    def built_to(self, stages: int) -> dict:
        self.queue.resume(builder("v1"), gate=until(stages))
        return self.family()

    def lines(self) -> list[dict]:
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def assert_refused(self, text: str, reason: str = REASON, family: str = "f1") -> QueueError:
        row, remote = self.family(), self.remote_head()
        with self.assertRaises(QueueError) as caught:
            self.queue.rewind(family, reason)
        self.assertIn(text, str(caught.exception))
        self.assertEqual((self.family(), self.remote_head(), self.lines()), (row, remote, []))
        return caught.exception

    def test_a_family_at_dev_eval_goes_back_to_claimed_and_is_rebuilt(self) -> None:
        before = self.built_to(4)
        self.assertEqual((before["stage"], before["status"]), ("dev_eval", "queued"))
        commit = self.queue.rewind("f1", "  " + REASON + "  ")
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"], row["last_commit"]),
                         ("claimed", "queued", 0, "", commit))
        self.assertEqual(self.remote_head(), commit)
        self.assertEqual(self.git(self.repo, "rev-parse", f"{commit}^{{tree}}"), self.git(self.repo, "rev-parse", f"{self.claim}^{{tree}}"))
        self.assertEqual(self.git(self.repo, "rev-parse", f"{commit}^"), before["last_commit"])  # history is kept
        self.assertIn("P90-Stage: claimed", self.git(self.repo, "log", "-1", "--format=%B", commit))
        [line] = self.lines()
        self.assertEqual({k: line[k] for k in ("family_id", "stage_before", "status_before", "commit_before", "commit", "reason")},
                         {"family_id": "f1", "stage_before": "dev_eval", "status_before": "queued",
                          "commit_before": before["last_commit"], "commit": commit, "reason": REASON})
        self.assertEqual(stat.S_IMODE(os.stat(self.log).st_mode), 0o600)
        self.assertEqual([(e["stage"], e["status"], e["reason"]) for e in self.events if e.get("status") == "rewound"],
                         [("claimed", "rewound", REASON)])

        self.queue.resume(builder("v2"))
        row = self.family()
        self.assertEqual((row["status"], row["stage"]), ("done", "pr"))
        spec = [line for line in self.git(self.origin, "log", "--format=%s", "factory/family-f1").splitlines() if line.endswith(": spec")]
        self.assertEqual(len(spec), 2)  # spec ran again, after the rewind, on top of the first build
        self.git(self.origin, "merge-base", "--is-ancestor", before["last_commit"], "factory/family-f1")

    def test_a_second_rewind_finds_the_newest_claim(self) -> None:
        self.built_to(2)
        first = self.queue.rewind("f1", REASON)
        self.built_to(1)
        second = self.queue.rewind("f1", REASON)
        self.assertEqual(self.git(self.repo, "rev-parse", f"{second}^{{tree}}"), self.git(self.repo, "rev-parse", f"{first}^{{tree}}"))
        self.assertEqual(len(self.lines()), 2)

    def test_failed_parked_or_killed_families_before_heldout_are_rewound(self) -> None:
        for fields in ({"stage": "spec", "status": "failed", "attempts": 3, "parked_reason": "boom"},
                       {"stage": "generator", "status": "queued", "attempts": 2, "parked_reason": "lane closed"},
                       {"stage": "claimed", "status": "running"}):
            with self.subTest(fields):
                self.queue._update("f1", **fields)
                self.queue.rewind("f1", REASON)
                self.assertEqual((self.family()["stage"], self.family()["status"]), ("claimed", "queued"))

    def test_refused_at_heldout(self) -> None:
        self.queue._update("f1", stage="heldout")
        self.assert_refused("at heldout: a family at or past held-out grading is never rewound")

    def test_refused_after_failing_heldout(self) -> None:
        self.queue._update("f1", stage="dev_eval", status="failed")
        self.assert_refused("failed held-out grading: it is never rewound")

    def test_refused_at_certified(self) -> None:
        self.queue._update("f1", stage="certified", status="failed")
        self.assert_refused("at certified: a family at or past held-out grading is never rewound")

    def test_refused_at_pr(self) -> None:
        self.queue._update("f1", stage="pr", status="done")
        self.assert_refused("at pr: a family at or past held-out grading is never rewound")

    def test_refused_without_a_fit_reason_family_or_lock(self) -> None:
        self.built_to(1)
        for reason in ("", "   ", "x" * 201, "two\nlines", "a\x1b[31mred"):
            with self.subTest(reason=reason[:10]):
                self.assert_refused("the rewind reason must be one line", reason=reason)
        error = self.assert_refused("credential", reason=f"see {KEY}")
        self.assertNotIn(KEY, str(error))
        self.assert_refused("not in the queue", family="nope")
        self.assert_refused("family id must be", family="../evil")
        self.assertFalse(any((self.state / "locks").glob("family-nope*")))
        with self.queue._family("f1"):
            self.assert_refused("another factory command")

    def test_a_branch_with_no_claim_commit_is_refused(self) -> None:
        self.queue._update("f1", last_commit=self.git(self.repo, "rev-parse", "origin/main"))
        self.assert_refused("no claim commit")

    def test_a_failed_push_is_carried_by_the_next_stage(self) -> None:
        before = self.built_to(2)
        self.origin.rename(self.origin.with_name("away.git"))
        with self.assertRaisesRegex(QueueError, "rewound but its branch was not pushed"):
            self.queue.rewind("f1", REASON)
        self.origin.with_name("away.git").rename(self.origin)
        commit = self.family()["last_commit"]
        self.assertEqual((self.family()["stage"], self.remote_head()), ("claimed", before["last_commit"]))
        self.queue.resume(builder("v2"))
        self.assertEqual(self.family()["status"], "done")
        self.git(self.origin, "merge-base", "--is-ancestor", commit, "factory/family-f1")


class RewindCliCase(QueueHarness):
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

    def test_rewind_prints_the_commit(self) -> None:
        self.run_cli("add", "fam")
        self.queue._update("fam", stage="generator", status="failed")
        code, out, _ = self.run_cli("rewind", "fam", "--reason", "x")
        self.assertEqual((code, out.strip()), (0, f"rewound fam to claimed at {self.queue.row('fam')['last_commit'][:12]}"))
        self.queue._update("fam", stage="heldout")
        code, _, err = self.run_cli("rewind", "fam", "--reason", "x")
        self.assertEqual((code, "never rewound" in err), (1, True))

    def test_rewind_needs_a_reason(self) -> None:
        self.run_cli("add", "fam")
        with self.assertRaises(SystemExit) as caught:
            self.run_cli("rewind", "fam")
        self.assertNotEqual(caught.exception.code, 0)


if __name__ == "__main__":
    import unittest

    unittest.main()
