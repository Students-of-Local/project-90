"""`Queue.rewind` and `p90 factory rewind`: a family is sent back to `claimed` so it is rebuilt on the current factory."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sqlite3
import stat
from unittest import mock

from p90.cli import main
from p90.factory.ledger import STATE_ENV
from p90.factory.queue import AnswerKeyFault, OlderSpec, QueueError
from tests.test_factory_queue import KEY, QueueHarness, no_auto_rewinds, stage_file, write_cases

REASON = "built on the factory before the answer key"


def builder(version: str):
    def run(ctx) -> None:
        stage_file(ctx, f"{ctx.stage} {version}")
        write_cases(ctx)
    return run


class Killed(BaseException):
    """A kill: nothing in the queue catches it, so the row stays as the kill left it."""


def grading_breaks(error: BaseException, *, counted: bool):
    """A grader that breaks after (counted) or before the point where the real one records its attempt file."""
    def grade(ctx) -> None:
        if counted:
            folder = ctx.heldout.parent.parent / "factory" / "heldout" / ctx.family_id
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "attempt-1.json").write_text("{}")
        raise error
    return grade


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

    def test_refused_after_held_out_grading_started_then_errored(self) -> None:
        self.built_to(4)
        self.queue.grader = grading_breaks(OSError("model server down"), counted=False)
        self.queue.resume(builder("v1"), gate=until(2))
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"]), ("dev_eval", "queued", 1))
        self.assert_refused("f1 started held-out grading (1 tries at dev_eval, status queued)")

    def test_refused_after_a_kill_during_held_out_grading(self) -> None:
        self.built_to(4)
        self.queue.grader = grading_breaks(Killed(), counted=False)
        with self.assertRaises(Killed):
            self.queue.resume(builder("v1"), gate=until(2))
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"]), ("dev_eval", "running", 1))
        self.assert_refused("f1 started held-out grading (1 tries at dev_eval, status running)")

    def test_refused_while_the_grader_has_an_attempt_on_record(self) -> None:
        self.built_to(4)
        self.queue.grader = grading_breaks(OSError("disk"), counted=True)
        self.queue.resume(builder("v1"), gate=until(2))
        self.queue._update("f1", attempts=0)  # the row alone no longer shows the try: the grader's file still does
        self.assert_refused("has a held-out attempt recorded by the grader")
        other = self.state / "factory" / "heldout" / "f2"
        other.mkdir(parents=True)
        (other / "attempt-1.json").write_text("{}")
        (self.state / "factory" / "heldout" / "f1" / "attempt-1.json").unlink()
        self.queue.rewind("f1", REASON)  # another family's attempt does not block this one
        self.assertEqual(self.family()["stage"], "claimed")

    def test_hand_retries_count_again_after_a_rewind(self) -> None:
        def fail_at_spec() -> None:
            self.queue._update("f1", stage="claimed", status="failed", attempts=3, parked_reason="boom")

        for number in (1, 2):
            fail_at_spec()
            self.assertEqual(self.queue.retry("f1", REASON), (number, "spec"))
        fail_at_spec()
        with self.assertRaisesRegex(QueueError, "already has the limit of 2 retries"):
            self.queue.retry("f1", REASON)
        self.queue.rewind("f1", REASON)
        self.assertEqual(self.lines()[-1]["retries_before"], 2)
        for number in (1, 2):
            fail_at_spec()
            self.assertEqual(self.queue.retry("f1", REASON), (number, "spec"))
        fail_at_spec()
        with self.assertRaisesRegex(QueueError, "already has the limit of 2 retries"):
            self.queue.retry("f1", REASON)

    def test_a_row_that_does_not_move_logs_no_rewind(self) -> None:
        self.built_to(2)
        with mock.patch.object(self.queue, "_update", side_effect=sqlite3.OperationalError("locked")):
            row, remote = self.family(), self.remote_head()
            with self.assertRaises(sqlite3.OperationalError):
                self.queue.rewind("f1", REASON)
        self.assertEqual((self.family(), self.remote_head(), self.lines()), (row, remote, []))
        self.queue.rewind("f1", REASON)
        self.assertEqual(len(self.lines()), 1)

    def test_a_log_that_is_not_written_says_the_row_moved(self) -> None:
        self.built_to(2)
        with mock.patch.object(self.queue, "_append_log", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(QueueError, "f1 was rewound but rewinds.jsonl was not written"):
                self.queue.rewind("f1", REASON)
        self.assertEqual((self.family()["stage"], self.lines()), ("claimed", []))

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



FAULT = "gate answer key failed: answer.py failed every row of the reply"


def faulty(ctx) -> None:
    """A spec that passes and a generator stage whose answer key fails every row of a reply."""
    if ctx.stage == "generator":
        raise AnswerKeyFault(FAULT)
    builder("v1")(ctx)


class AnswerKeyFaults(QueueHarness):
    """Review r2 N1: an AnswerKeyFault sends the family back to spec as a rewind does, and its tries count."""

    def setUp(self) -> None:
        super().setUp()
        self.queue.add("f1")
        self.claim = self.family()["last_commit"]
        self.log = self.state / "rewinds.jsonl"

    def lines(self) -> list[dict]:
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    @no_auto_rewinds
    def test_the_family_goes_back_to_spec_and_fails_after_three_faults(self) -> None:
        self.queue.resume(faulty)
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]),
                         ("claimed", "queued", 1, FAULT))
        self.assertEqual(self.remote_head(), row["last_commit"])
        self.assertEqual(self.git(self.repo, "rev-parse", f"{row['last_commit']}^{{tree}}"),
                         self.git(self.repo, "rev-parse", f"{self.claim}^{{tree}}"))
        [line] = self.lines()
        self.assertEqual((line["stage_before"], line["cause"], line["reason"]), ("spec", "answer key", FAULT))
        self.queue.resume(faulty)
        self.assertEqual((self.family()["stage"], self.family()["status"], self.family()["attempts"]), ("claimed", "queued", 2))
        self.queue.resume(faulty)
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"]), ("claimed", "failed", 3))
        spec = [s for s in self.git(self.origin, "log", "--format=%s", "factory/family-f1").splitlines() if s.endswith(": spec")]
        self.assertEqual(len(spec), 3)  # the spec stage ran again after each fault

    @no_auto_rewinds
    def test_a_hand_retry_or_rewind_counts_faults_again_and_keeps_its_own_limit(self) -> None:
        for _ in range(3):
            self.queue.resume(faulty)
        self.assertEqual(self.queue.retry("f1", REASON), (1, "spec"))
        self.queue.resume(faulty)
        self.assertEqual((self.family()["status"], self.family()["attempts"]), ("queued", 1))
        self.queue.rewind("f1", REASON)
        self.queue.resume(faulty)
        self.assertEqual((self.family()["status"], self.family()["attempts"]), ("queued", 1))
        self.assertEqual(self.queue._retries("f1"), 0)  # the queue's own rewinds do not reset hand retries
        self.queue._update("f1", status="failed", attempts=3)
        self.assertEqual(self.queue.retry("f1", REASON), (1, "spec"))
        self.queue.resume(faulty)
        self.assertEqual(self.queue._retries("f1"), 1)

    def test_any_other_generator_error_parks_at_spec(self) -> None:
        def broken(ctx) -> None:
            if ctx.stage == "generator":
                raise QueueError("gate answer failed: row 2")
            builder("v1")(ctx)

        self.queue.resume(broken)
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"]), ("spec", "queued", 1))
        self.assertEqual(self.lines(), [])


OLDER = "generator refused: the spec is from an older factory; rewind the family"


def older_spec(ctx) -> None:
    """A spec that passes and a generator that refuses an older-factory protocol, as after #186 added a gate to GATES."""
    if ctx.stage == "generator":
        raise OlderSpec(OLDER)
    builder("v1")(ctx)


class OlderSpecRewinds(QueueHarness):
    """Live 2026-12-02: adding `preextracted input` to GATES made every pre-#186 protocol fail
    `gates != list(GATES)`. The refusal must auto-rewind to claimed and not spend a try."""

    def setUp(self) -> None:
        super().setUp()
        self.queue.add("f1")
        self.claim = self.family()["last_commit"]
        self.log = self.state / "rewinds.jsonl"

    def lines(self) -> list[dict]:
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def test_an_older_spec_is_rewound_without_spending_a_try(self) -> None:
        self.queue.resume(older_spec)
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]),
                         ("claimed", "queued", 0, ""))
        self.assertEqual(self.remote_head(), row["last_commit"])
        self.assertEqual(self.git(self.repo, "rev-parse", f"{row['last_commit']}^{{tree}}"),
                         self.git(self.repo, "rev-parse", f"{self.claim}^{{tree}}"))
        [line] = self.lines()
        self.assertEqual((line["stage_before"], line["cause"], line["reason"], line["attempts_before"]),
                         ("spec", "older factory", OLDER, 1))

    def test_three_older_spec_refusals_do_not_fail_the_family(self) -> None:
        for _ in range(3):
            self.queue.resume(older_spec)
            row = self.family()
            self.assertEqual((row["stage"], row["status"], row["attempts"]), ("claimed", "queued", 0))
        self.assertEqual(len(self.lines()), 3)
        self.assertTrue(all(line["cause"] == "older factory" for line in self.lines()))

    def test_older_spec_at_heldout_rewinds_to_claimed_without_spending_a_try(self) -> None:
        """Live 2026-12-02 (s0467, s0350): a family already past generator when GATES changes hits
        check_protocol -> OlderSpec at heldout. Before any blind attempt starts, the queue must
        auto-rewind to claimed with attempts=0 and cause='older factory', then rebuild cleanly."""
        self.queue.resume(builder("v1"), gate=until(4))
        self.assertEqual((self.family()["stage"], self.family()["status"], self.family()["attempts"]),
                         ("dev_eval", "queued", 0))

        def older_grader(ctx) -> None:
            raise OlderSpec(OLDER)

        self.queue.grader = older_grader
        self.queue.resume(builder("v1"))
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]),
                         ("claimed", "queued", 0, ""))
        self.assertEqual(self.remote_head(), row["last_commit"])
        self.assertEqual(self.git(self.repo, "rev-parse", f"{row['last_commit']}^{{tree}}"),
                         self.git(self.repo, "rev-parse", f"{self.claim}^{{tree}}"))
        self.assertEqual(len(self.queue.wakes), 1)
        self.assertIsNotNone(self.queue.wakes[0])
        [line] = self.lines()
        self.assertEqual((line["stage_before"], line["cause"], line["reason"]),
                         ("dev_eval", "older factory", OLDER))

        # Next pass writes a fresh spec and finishes cleanly under current gates.
        self.queue.grader = lambda ctx: None
        self.queue.resume(builder("v2"))
        self.assertEqual((self.family()["stage"], self.family()["status"]), ("pr", "done"))

    def test_older_spec_does_not_rewind_after_heldout_started_or_passed(self) -> None:
        """Safety invariant: if held-out grading already ran or started on a prior try, OlderSpec
        must park without spending a try or spinning, never rewind to re-roll blind cases."""
        self.queue.resume(builder("v1"), gate=until(4))

        def older_grader(ctx) -> None:
            raise OlderSpec(OLDER)

        self.queue.grader = older_grader

        # Prior held-out attempt already recorded on the row (attempts == 1 at dev_eval).
        self.queue._update("f1", attempts=1)
        self.queue.resume(builder("v1"))
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]),
                         ("dev_eval", "queued", 1, OLDER))
        self.assertEqual(self.lines(), [])
        self.assertEqual(self.queue.wakes, [None])

        # Family already passed heldout (now at certified stage).
        self.queue._update("f1", stage="heldout", status="queued", attempts=0, parked_reason="")
        self.queue.resume(builder("v1"))
        row = self.family()
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]),
                         ("heldout", "queued", 0, OLDER))
        self.assertEqual(self.lines(), [])
        self.assertEqual(self.queue.wakes, [None])

    def test_real_check_protocol_gates_mismatch_rewinds_and_rebuilds_cleanly(self) -> None:
        """End-to-end: Queue -> Grader check_protocol -> OlderSpec -> Queue._older_spec -> rebuild."""
        from p90.factory.author import GATES, protocol
        from p90.factory.family import family_sha256
        from p90.factory.grade import check_protocol
        from tests.factory_family_fixtures import family as make_family

        fam = {**make_family(2), "id": "f2"}
        fam_file = self.repo / "factory" / "families" / "f2.json"
        fam_file.parent.mkdir(parents=True, exist_ok=True)
        fam_file.write_text(json.dumps(fam, indent=2) + "\n")
        self.git(self.repo, "add", "-A")
        self.git(self.repo, "commit", "-q", "-m", "add family f2")
        self.git(self.repo, "push", "-q", "origin", "HEAD:main")
        self.queue.add("f2")
        claim = self.queue.row("f2")["last_commit"]

        def author_with_gates(gates: list[str]):
            def run(ctx) -> None:
                if ctx.stage == "spec":
                    rec = protocol(fam, family_sha256(ctx.worktree, "f2"), "student-1")
                    rec["gates"] = list(gates)
                    proto = ctx.worktree / "skills" / "f2" / "protocol.json"
                    proto.parent.mkdir(parents=True, exist_ok=True)
                    proto.write_text(json.dumps(rec, indent=2) + "\n")
                else:
                    stage_file(ctx, ctx.stage)
                    write_cases(ctx)
            return run

        checked_stages: list[str] = []

        def real_protocol_grader(ctx) -> None:
            check_protocol(ctx.worktree, ctx.family_id, "student-1")
            checked_stages.append(ctx.stage)

        self.queue.grader = real_protocol_grader
        old_gates = [g for g in GATES if g != "preextracted input"]
        self.queue.resume(author_with_gates(old_gates), "f2")
        row = self.queue.row("f2")
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]),
                         ("claimed", "queued", 0, ""))
        self.assertEqual(checked_stages, [])
        self.assertEqual(self.git(self.repo, "rev-parse", f"{row['last_commit']}^{{tree}}"),
                         self.git(self.repo, "rev-parse", f"{claim}^{{tree}}"))
        lines = [line for line in self.lines() if line["family_id"] == "f2"]
        self.assertEqual(len(lines), 1)
        self.assertEqual((lines[0]["stage_before"], lines[0]["cause"], lines[0]["reason"]),
                         ("dev_eval", "older factory", OLDER))

        # Rebuilding with current GATES passes check_protocol through heldout, certified, and pr.
        self.queue.resume(author_with_gates(list(GATES)), "f2")
        row = self.queue.row("f2")
        self.assertEqual((row["stage"], row["status"], row["attempts"]), ("pr", "done", 0))
        self.assertEqual(checked_stages, ["heldout", "certified", "pr"])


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
