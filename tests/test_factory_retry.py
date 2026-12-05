"""`Queue.retry` and `p90 factory retry`: a logged, limited requeue of a family that failed before held-out grading,
or at the certified stage after it."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sqlite3
import stat
from decimal import Decimal
from unittest import mock

from p90.cli import main
from p90.factory.ledger import STATE_ENV

from p90.factory.queue import MAX_ATTEMPTS, QueueError
from tests.test_factory_queue import KEY, QueueHarness, no_auto_rewinds, write_cases

REASON = "prompt bug fixed in #102"


class RetryCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.queue.add("f1")
        self.log = self.state / "retries.jsonl"

    def fail_at(self, stage: str, attempts: int = MAX_ATTEMPTS) -> None:
        self.queue._update("f1", stage=stage, status="failed", attempts=attempts, parked_reason="boom")

    def lines(self) -> list[dict]:
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def assert_refused(self, reason: str = REASON, family: str = "f1", text: str = "") -> QueueError:
        row, log = self.queue.row("f1"), self.log.read_bytes() if self.log.exists() else None
        with self.assertRaises(QueueError) as caught:
            self.queue.retry(family, reason)
        self.assertIn(text, str(caught.exception))
        self.assertEqual(self.queue.row("f1"), row)
        self.assertEqual(self.log.read_bytes() if self.log.exists() else None, log)
        return caught.exception

    def test_a_family_failed_at_spec_is_requeued_and_logged(self) -> None:
        self.fail_at("spec")
        self.assertEqual(self.queue.retry("f1", REASON), (1, "generator"))
        row = self.queue.row("f1")
        self.assertEqual((row["status"], row["attempts"], row["parked_reason"], row["stage"]), ("queued", 0, "", "spec"))
        [line] = self.lines()
        self.assertEqual(
            {k: line[k] for k in ("family_id", "stage", "attempts_before", "parked_reason_before", "reason", "retry")},
            {"family_id": "f1", "stage": "generator", "attempts_before": MAX_ATTEMPTS,
             "parked_reason_before": "boom", "reason": REASON, "retry": 1},
        )
        self.assertTrue(line["ts"].endswith("+00:00"))
        self.assertEqual(stat.S_IMODE(os.stat(self.log).st_mode), 0o600)

    def test_failures_before_heldout_are_allowed(self) -> None:
        for stage in ("generator", "claimed"):
            with self.subTest(stage=stage):
                self.fail_at(stage)
                self.assertGreaterEqual(self.queue.retry("f1", REASON)[0], 1)
                self.assertEqual(self.queue.row("f1")["status"], "queued")

    def test_a_failure_at_heldout_or_at_the_pr_stage_is_never_retried(self) -> None:
        # The row keeps the last stage that finished: dev_eval means held-out grading failed, certified means pr.
        for stage in ("dev_eval", "certified"):
            with self.subTest(stage=stage):
                self.fail_at(stage)
                self.assert_refused(text="held-out")

    def test_a_failure_at_the_certified_stage_is_requeued_there(self) -> None:
        # Held-out grading finished; the certified stage then failed (for example, no coverage checker yet).
        self.fail_at("heldout")
        self.assertEqual(self.queue.retry("f1", REASON), (1, "certified"))
        row = self.queue.row("f1")
        self.assertEqual((row["status"], row["attempts"], row["stage"]), ("queued", 0, "heldout"))
        self.assertEqual([line["stage"] for line in self.lines()], ["certified"])

    def coverage_call(self, family_id: str = "f1", stage: str = "coverage") -> None:
        self.queue.ledger._append(lane="gemini-1", model="gemini-3.8-flash", mode="batch", cost_usd=Decimal("0.01"),
                                  family_id=family_id, stage=stage)

    def test_a_certified_failure_after_a_coverage_call_is_never_retried(self) -> None:
        # A checker saw the held-out cases; a reply that did not parse was never logged, so a retry could re-draw.
        self.fail_at("heldout")
        self.coverage_call()
        self.assert_refused(text="after a coverage check")

    def test_an_open_coverage_hold_also_refuses_a_certified_retry(self) -> None:
        self.fail_at("heldout")
        holds = {"holds": {"h1": {"family_id": "f1", "stage": "coverage", "lane": "gemini-1", "usd": "0.01"}}}
        with mock.patch.object(type(self.queue.ledger), "state", return_value=holds):
            self.assert_refused(text="after a coverage check")

    def test_coverage_calls_of_another_family_or_stage_do_not_refuse(self) -> None:
        self.fail_at("heldout")
        self.coverage_call(family_id="f2")
        self.coverage_call(stage="spec")
        self.assertEqual(self.queue.retry("f1", REASON), (1, "certified"))

    def test_a_certified_retry_keeps_the_kept_runs_and_an_earlier_retry_drops_them(self) -> None:
        kept = self.queue._kept_runs_path("f1")
        for stage, survives in (("heldout", True), ("spec", False)):
            with self.subTest(stage=stage):
                kept.mkdir(parents=True, exist_ok=True)
                (kept / "dev_distilled.json").write_text("{}")
                self.fail_at(stage)
                self.queue.retry("f1", REASON)
                self.assertEqual((kept / "dev_distilled.json").exists(), survives)

    def test_only_a_failed_family_is_retried(self) -> None:
        self.assert_refused(text="not failed")
        self.queue._update("f1", status="done")
        self.assert_refused(text="not failed")
        self.assert_refused(family="nope", text="not in the queue")
        self.assert_refused(family="../evil", text="family id must be")
        self.assertFalse(any((self.state / "locks").glob("family-nope*")))  # no lock file for an unknown id

    def test_a_key_shaped_family_id_is_refused_without_echoing_it(self) -> None:
        key = "deadbeefcafe0123456789"
        self.queue.__dict__["key_values"] = (*self.queue.key_values, key)
        error = self.assert_refused(family=key, text="family id must be")
        self.assertNotIn(key, str(error))
        self.assertFalse(any((self.state / "locks").glob(f"*{key}*")))

    def test_a_family_held_by_another_command_is_not_retried(self) -> None:
        self.fail_at("spec")
        with self.queue._family("f1"):
            self.assert_refused(text="another factory command")

    def test_a_row_that_does_not_move_after_logging_says_the_retry_was_used(self) -> None:
        self.fail_at("spec")
        with mock.patch.object(type(self.queue), "_update", side_effect=sqlite3.OperationalError("locked")):
            with self.assertRaises(QueueError) as caught:
                self.queue.retry("f1", REASON)
        self.assertIn("logged but the row was not requeued", str(caught.exception))
        self.assertEqual(self.queue.row("f1")["status"], "failed")
        self.assertEqual([line["retry"] for line in self.lines()], [1])

    def test_two_retries_is_the_limit(self) -> None:
        self.fail_at("spec")
        self.assertEqual(self.queue.retry("f1", REASON), (1, "generator"))
        self.fail_at("spec")
        self.assertEqual(self.queue.retry("f1", REASON), (2, "generator"))
        self.fail_at("spec")
        self.assert_refused(text="limit of 2")
        self.assertEqual(len(self.lines()), 2)

    def test_prior_retries_of_other_families_do_not_count(self) -> None:
        self.log.write_text("".join(json.dumps({"family_id": "f2", "retry": n}) + "\n" for n in (1, 2)))
        self.fail_at("spec")
        self.assertEqual(self.queue.retry("f1", REASON), (1, "generator"))

    def test_a_bad_reason_is_refused(self) -> None:
        self.fail_at("spec")
        for reason in ("", "   ", "x" * 201, "two\nlines", "two\rlines", "a\u2028b", "a\x1b[31mred", "tab\there"):
            with self.subTest(reason=reason[:10]):
                self.assert_refused(reason=reason, text="one line")
        self.assertEqual(self.queue.retry("f1", "  " + "x" * 200 + "  ")[0], 1)  # 200 after stripping

    def test_a_reason_with_a_key_is_refused_without_echoing_it(self) -> None:
        self.fail_at("spec")
        error = self.assert_refused(reason=f"see {KEY}", text="credential")
        self.assertNotIn(KEY, str(error))
        self.assertNotIn("see", str(error))

    def test_a_damaged_log_refuses_instead_of_skipping(self) -> None:
        self.fail_at("spec")
        for damage in (b"not json\n", b"[1]\n", b"\xff\xfe\n"):
            with self.subTest(damage=damage):
                self.log.write_bytes(json.dumps({"family_id": "f1", "retry": 1}).encode() + b"\n" + damage)
                self.assert_refused(text="retries.jsonl")

    @no_auto_rewinds
    def test_a_retried_family_advances_past_the_failing_stage(self) -> None:
        def broken(ctx) -> None:
            raise RuntimeError("prompt bug")

        for _ in range(MAX_ATTEMPTS + 1):
            self.queue.resume(broken)
        self.assertEqual((self.queue.row("f1")["status"], self.queue.row("f1")["stage"]), ("failed", "claimed"))
        self.queue.resume(write_cases)
        self.assertEqual(self.queue.row("f1")["status"], "failed")  # resume alone never requeues it
        self.assertEqual(self.queue.retry("f1", REASON), (1, "spec"))
        self.queue.resume(write_cases)
        row = self.queue.row("f1")
        self.assertEqual((row["status"], row["stage"]), ("done", "pr"))


class RetryCliCase(QueueHarness):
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

    def test_retry_prints_the_stage_and_count(self) -> None:
        self.run_cli("add", "fam")
        self.queue._update("fam", stage="spec", status="failed", attempts=MAX_ATTEMPTS)
        code, out, _ = self.run_cli("retry", "fam", "--reason", "x")
        self.assertEqual((code, out.strip()), (0, "retried fam at generator (retry 1 of 2)"))
        code, _, err = self.run_cli("retry", "fam", "--reason", "x")
        self.assertEqual((code, "not failed" in err), (1, True))

    def test_retry_needs_a_reason(self) -> None:
        self.run_cli("add", "fam")
        with self.assertRaises(SystemExit) as caught:
            self.run_cli("retry", "fam")
        self.assertNotEqual(caught.exception.code, 0)


if __name__ == "__main__":
    import unittest

    unittest.main()
