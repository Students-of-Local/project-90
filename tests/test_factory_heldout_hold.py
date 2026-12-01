"""The held-out hold: <state dir>/factory/heldout-only.txt lets only listed families start blind grading."""
from __future__ import annotations

import contextlib
import io
import os
from unittest import mock

from p90.cli import main
from p90.factory.ledger import STATE_ENV
from p90.factory.queue import HELDOUT_HOLD_REASON, Queue, StageContext, heldout_only_path, read_heldout_only
from tests.test_factory_queue import CFG, QueueHarness, stage_file

CASES = [
    {"input": "the first blind input for grading", "expected": "blind answer number one"},
    {"input": "the second blind input for grading", "expected": "blind answer number two"},
]
REASON = "heldout hold: heldout-only.txt"
NO_LIST = "held-out only: every family but sampled ones (sNNNN), which stay held"


class HeldoutHoldCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.authored: list[tuple[str, str]] = []
        self.graded: list[tuple[str, str]] = []
        self.events: list[dict] = []
        self.queue.progress = self.events.append
        self.queue.grader = self.grade

    def hold(self, text: str | None) -> None:
        """Write the list file with exactly this text; None removes it."""
        path = heldout_only_path(self.state)
        if text is None:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def author(self, ctx: StageContext) -> None:
        self.authored.append((ctx.family_id, ctx.stage))
        stage_file(ctx, ctx.stage)
        if ctx.stage == "generator":
            ctx.write_heldout(CASES)

    def grade(self, ctx) -> None:
        self.graded.append((ctx.family_id, ctx.stage))
        if ctx.stage != "pr":
            (ctx.worktree / "results" / ctx.family_id).mkdir(parents=True, exist_ok=True)
            (ctx.worktree / "results" / ctx.family_id / "heldout-results.json").write_text('{"passed": 2, "failed": 0}')

    def at_dev_eval(self, family_id: str) -> None:
        """Bring a family to dev_eval without the hold: a gate closes once it gets there."""
        self.queue.add(family_id)
        self.queue.resume(self.author, family_id, gate=lambda: self.queue.row(family_id)["stage"] != "dev_eval")
        row = self.queue.row(family_id)
        self.assertEqual((row["stage"], row["status"], row["attempts"]), ("dev_eval", "queued", 0))
        self.authored.clear()
        self.events.clear()

    def parks(self, family_id: str) -> list[dict]:
        return [e for e in self.events if e.get("family_id") == family_id and e["status"] == "parked"]

    def assert_held(self, family_id: str) -> None:
        row = self.queue.row(family_id)
        self.assertEqual(
            (row["stage"], row["status"], row["attempts"], row["parked_reason"]),
            ("dev_eval", "queued", 0, REASON),
        )
        self.assertNotIn(family_id, [graded[0] for graded in self.graded])

    def assert_graded(self, family_id: str) -> None:
        row = self.queue.row(family_id)
        self.assertEqual((row["stage"], row["status"], row["parked_reason"]), ("pr", "done", ""))
        self.assertEqual([s for f, s in self.graded if f == family_id], ["heldout", "certified", "pr"])

    def test_reason_text_is_exact(self) -> None:
        self.assertEqual(HELDOUT_HOLD_REASON, REASON)

    def test_case_1_no_file_runs_heldout_as_today(self) -> None:
        self.at_dev_eval("c")
        self.queue.resume(self.author)
        self.assert_graded("c")
        self.assertEqual(self.parks("c"), [])

    def test_case_2_unlisted_family_waits_at_dev_eval(self) -> None:
        self.hold("a\nb\n")
        self.at_dev_eval("c")
        self.queue.resume(self.author)
        self.assert_held("c")
        self.assertEqual(self.graded, [])
        self.assertEqual(self.queue.wakes, [None])
        self.assertEqual([e["reason"] for e in self.parks("c")], [REASON])
        self.assertEqual(self.parks("c")[0]["stage"], "heldout")  # the stage it waits to start, not the last one done
        self.assertFalse([e for e in self.events if e["status"] == "started"])
        # Only a person lifts it: run() returns at once instead of sleeping.
        self.queue.run(self.author, sleep=lambda seconds: self.fail("run slept on a held family"))
        self.assert_held("c")

    def test_case_3_listed_family_runs_heldout(self) -> None:
        self.hold("a\nb\n")
        self.at_dev_eval("a")
        self.queue.resume(self.author)
        self.assert_graded("a")

    def test_case_4_whitespace_blank_lines_and_comments_are_ignored(self) -> None:
        self.hold("# pilots\n  a  \n\n\t\n b  # the second pilot\n")
        self.assertEqual(read_heldout_only(self.state), {"a", "b"})
        self.at_dev_eval("b")
        self.queue.resume(self.author)
        self.assert_graded("b")

    def test_case_5_earlier_stages_run_then_the_hold_stops_it(self) -> None:
        self.hold("a\n")
        self.queue.add("c")
        self.queue.resume(self.author)
        self.assertEqual(self.authored, [("c", "spec"), ("c", "generator"), ("c", "dev_eval")])
        self.assert_held("c")
        self.assertEqual(len(self.parks("c")), 1)

    def test_case_6_lifting_the_hold_runs_heldout_with_no_retry(self) -> None:
        for family_id, lifted in (("c", None), ("e", "a\ne\n")):
            with self.subTest(lifted=lifted):
                self.hold("a\n")
                self.at_dev_eval(family_id)
                self.queue.resume(self.author, family_id)
                self.assert_held(family_id)
                self.hold(lifted)
                self.queue.resume(self.author, family_id)
                self.assert_graded(family_id)

    def test_case_7_a_held_family_never_blocks_the_next(self) -> None:
        self.hold("a\n")
        self.at_dev_eval("c")
        self.queue.add("d")
        self.queue.resume(self.author)
        self.assert_held("c")
        self.assertEqual(self.authored, [("d", "spec"), ("d", "generator"), ("d", "dev_eval")])
        self.assertEqual(self.queue.row("d")["stage"], "dev_eval")

    def test_case_8_holding_never_spends_a_try_or_fails_and_is_announced_once(self) -> None:
        self.hold("a\n")
        self.at_dev_eval("c")
        for _ in range(5):
            self.queue.resume(self.author)
            self.assert_held("c")
            self.assertEqual(self.queue.wakes, [None])
        self.assertEqual(len(self.parks("c")), 1)
        self.assertFalse([e for e in self.events if e["status"] == "failed"])

    def test_a_hold_seen_only_under_the_grading_lock_gives_the_try_back(self) -> None:
        self.at_dev_eval("c")
        seen = iter([False, True])  # no hold when the stage starts; the list names only `a` once the lock is held
        original = self.queue._heldout_held
        self.queue._heldout_held = lambda family_id: next(seen, original(family_id))
        self.queue.resume(self.author)
        row = self.queue.row("c")
        self.assertEqual((row["stage"], row["status"], row["attempts"]), ("dev_eval", "queued", 0))
        self.assertEqual(row["parked_reason"], HELDOUT_HOLD_REASON)
        self.assertEqual(self.graded, [])

    def test_a_lasting_hold_posts_one_queue_parked_event(self) -> None:
        self.hold("a\n")
        self.at_dev_eval("c")
        for _ in range(3):
            self.queue.run(self.author, sleep=lambda seconds: None)
        queue_parks = [e for e in self.events if e.get("event") == "factory.queue" and e["status"] == "parked"]
        self.assertEqual(len(queue_parks), 1)

    def test_case_9_a_removed_file_holds_nobody(self) -> None:
        self.hold("a\n")
        self.hold(None)
        self.assertIsNone(read_heldout_only(self.state))
        self.at_dev_eval("c")
        self.queue.resume(self.author)
        self.assert_graded("c")

    def test_a_sampled_family_waits_with_no_list(self) -> None:
        for family_id in ("s0001", "s00001"):
            with self.subTest(family_id=family_id):
                self.at_dev_eval(family_id)
                self.queue.resume(self.author, family_id)
                self.assert_held(family_id)
        self.assertEqual(self.graded, [])

    def test_a_cleared_list_still_holds_a_sampled_family(self) -> None:
        self.hold("s0001\n")
        self.hold(None)
        self.at_dev_eval("s0001")
        self.queue.resume(self.author)
        self.assert_held("s0001")

    def test_a_sampled_family_listed_by_hand_stays_held(self) -> None:
        self.hold("s0001\n")
        self.at_dev_eval("s0001")
        self.queue.resume(self.author)
        self.assert_held("s0001")

    def test_with_no_list_only_the_sampled_id_form_is_held(self) -> None:
        for family_id in ("s001", "sx001", "s0001-b", "ts0001"):
            with self.subTest(family_id=family_id):
                self.at_dev_eval(family_id)
                self.queue.resume(self.author, family_id)
                self.assert_graded(family_id)

    def test_an_empty_or_comment_only_file_holds_every_family(self) -> None:
        for family_id, text in (("c", ""), ("d", "# nobody yet\n\n")):
            with self.subTest(text=text):
                self.hold(text)
                self.at_dev_eval(family_id)
                self.queue.resume(self.author, family_id)
                self.assert_held(family_id)

    def test_an_unreadable_file_holds_every_family(self) -> None:
        heldout_only_path(self.state).parent.mkdir(parents=True, exist_ok=True)
        heldout_only_path(self.state).write_bytes(b"a\n\xff\xfe\n")
        self.at_dev_eval("a")
        self.queue.resume(self.author)
        self.assert_held("a")

    def test_another_queue_on_the_same_state_with_no_env_sees_the_hold(self) -> None:
        self.hold("a\n")
        self.at_dev_eval("c")
        other = Queue(self.repo, self.state, cfg=CFG, grader=self.grade, progress=self.events.append)
        other.resume(self.author)
        self.assert_held("c")
        self.assertEqual(self.graded, [])

    def test_a_held_worktree_keeps_nothing_a_killed_grading_left(self) -> None:
        self.at_dev_eval("c")
        worktree = self.state / "worktrees" / "c"
        left = worktree / "results" / "c" / "heldout-results.json"
        left.parent.mkdir(parents=True)
        left.write_text('{"passed": 1}')
        self.hold("a\n")
        with mock.patch.object(self.queue, "_prune", return_value="absent"):  # keep the worktree to look at it
            self.queue.resume(self.author)
        self.assert_held("c")
        self.assertFalse(left.exists())
        self.assertEqual(self.git(worktree, "status", "--porcelain"), "")


class HeldoutOnlyCliCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        os.environ[STATE_ENV] = str(self.state)

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["factory", *argv])
        return code, out.getvalue(), err.getvalue()

    def test_set_show_clear(self) -> None:
        self.assertEqual(self.run_cli("heldout-only"), (0, NO_LIST + "\n", ""))
        self.assertEqual(self.run_cli("heldout-only", "--set", " b, a ,,a"), (0, "held-out only: a, b\n", ""))
        path = heldout_only_path(self.state)
        self.assertEqual(path.read_text(), "b\na\n")
        self.assertEqual(oct(path.stat().st_mode & 0o777), "0o600")
        self.assertEqual(list(path.parent.glob(".heldout-only.txt.*")), [])  # no partial file left
        self.assertEqual(self.run_cli("heldout-only"), (0, "held-out only: a, b\n", ""))
        code, out, _ = self.run_cli("status")
        self.assertEqual((code, out.splitlines()[0]), (0, "held-out only: a, b"))
        code, out, err = self.run_cli("status", "--json")
        self.assertEqual((code, err, out.strip()), (0, "held-out only: a, b\n", "[]"))
        self.assertEqual(self.run_cli("heldout-only", "--clear"), (0, NO_LIST + "\n", ""))
        self.assertFalse(path.exists())
        self.assertEqual(self.run_cli("heldout-only", "--clear"), (0, NO_LIST + "\n", ""))
        code, out, _ = self.run_cli("status")
        self.assertEqual((code, out.splitlines()[0]), (0, NO_LIST))

    def test_set_empty_holds_everyone_and_a_bad_id_writes_nothing(self) -> None:
        self.assertEqual(self.run_cli("heldout-only", "--set", ""),
                         (0, "held-out only: none (every family is held)\n", ""))
        self.assertEqual(read_heldout_only(self.state), frozenset())
        code, _, err = self.run_cli("heldout-only", "--set", "a,../evil")
        self.assertEqual((code, "family id" in err), (2, True))
        self.assertEqual(read_heldout_only(self.state), frozenset())

    def test_set_refuses_a_sampled_id_and_writes_nothing(self) -> None:
        self.run_cli("heldout-only", "--set", "a")
        code, _, err = self.run_cli("heldout-only", "--set", "a,s0012")
        self.assertEqual((code, "issue #122" in err), (2, True))
        self.assertEqual(read_heldout_only(self.state), {"a"})
