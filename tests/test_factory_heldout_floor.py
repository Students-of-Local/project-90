"""The held-out floor: a family starts blind grading only when every stage since its latest claim ran on the factory
floor or a descendant of it (PILOT-DECISION amendment rule 3, issue #122)."""
from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
from unittest import mock

import p90.factory.queue as queue_module
from p90.cli import main
from p90.factory.ledger import STATE_ENV
from p90.factory.queue import (
    HELDOUT_FLOOR, HELDOUT_HOLD_REASON, AnswerKeyFault, HeldoutFailed, QueueError, StageContext, heldout_only_path,
    read_heldout_only,
)
from tests.test_factory_heldout_hold import CASES
from tests.test_factory_queue import QueueHarness, stage_file

AUTHOR_STAGES = ("spec", "generator", "dev_eval")


class FloorHarness(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.graded: list[tuple[str, str]] = []
        self.events: list[dict] = []
        self.queue.progress = self.events.append
        self.queue.grader = self.grade
        # start (an ancestor of the floor) <- floor <- descendant, in the queue's repository
        self.floor = self.commit_on(self.start, "floor")
        self.descendant = self.commit_on(self.floor, "after the floor")
        self.queue.heldout_floor = self.floor
        self.reason = f"heldout hold: built before factory floor {self.floor[:12]}; rewind"
        self.stamps: dict[str, str] = {}

    def commit_on(self, parent: str, message: str) -> str:
        return self.git(self.repo, "commit-tree", f"{parent}^{{tree}}", "-p", parent, "-m", message)

    def author(self, ctx: StageContext) -> None:
        self.queue.factory_commit = self.stamps.get(ctx.stage, self.floor)  # stamped on this stage's commit
        stage_file(ctx, ctx.stage)
        if ctx.stage == "generator":
            ctx.write_heldout(CASES)

    def grade(self, ctx) -> None:
        self.graded.append((ctx.family_id, ctx.stage))
        if ctx.stage != "pr":
            (ctx.worktree / "results" / ctx.family_id).mkdir(parents=True, exist_ok=True)
            (ctx.worktree / "results" / ctx.family_id / "heldout-results.json").write_text('{"passed": 2, "failed": 0}')

    def build(self, family_id: str, claim: str | None = None, **stamps: str) -> None:
        """Claim a family stamped `claim` (default the floor), run it with these stage stamps (default the floor)."""
        self.stamps = stamps
        self.queue.factory_commit = claim or self.floor
        self.queue.add(family_id)
        self.queue.resume(self.author, family_id)

    def assert_graded(self, family_id: str) -> None:
        row = self.queue.row(family_id)
        self.assertEqual((row["stage"], row["status"], row["parked_reason"]), ("pr", "done", ""))
        self.assertEqual([s for f, s in self.graded if f == family_id], ["heldout", "certified", "pr"])

    def assert_held(self, family_id: str, reason: str) -> None:
        row = self.queue.row(family_id)
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["parked_reason"]),
                         ("dev_eval", "queued", 0, reason))
        self.assertNotIn(family_id, [f for f, _ in self.graded])
        started = [e["stage"] for e in self.events if e.get("family_id") == family_id and e["status"] == "started"]
        self.assertNotIn("heldout", started)

    def rewind_lines(self) -> list[dict]:
        log = self.state / "rewinds.jsonl"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


class FloorCase(FloorHarness):
    def test_the_committed_floor_is_the_coverage_prompt_commit(self) -> None:
        self.assertEqual(HELDOUT_FLOOR, "ad0578b2baa8d25740e93ca04c736ea12781315d")

    def test_b1_a_sampled_family_built_on_the_floor_starts_heldout(self) -> None:
        self.build("s0012")
        self.assert_graded("s0012")

    def test_b2_a_family_built_on_a_descendant_of_the_floor_starts_heldout(self) -> None:
        self.build("s0013", claim=self.descendant, **dict.fromkeys(AUTHOR_STAGES, self.descendant))
        self.assert_graded("s0013")

    def test_b8_prompt_text_is_not_a_floor_input(self) -> None:
        """A family claimed and spec'd before a prompt-only change lands, then finished on the commit that carries
        it, still starts held-out: the floor is the pinned commit checked by ancestry, not a hash of prompt text."""
        prompt_edit = self.commit_on(self.descendant, "factory: widen dev surface variety")
        self.build("s0352", claim=self.descendant, spec=self.descendant, generator=prompt_edit, dev_eval=prompt_edit)
        self.assert_graded("s0352")

    def test_b3_one_stage_older_unknown_unresolvable_or_unstamped_waits(self) -> None:
        real = queue_module.stage_message

        def unstamped(family_id: str, subject: str, stage: str, factory: str) -> str:
            return f"factory({family_id}): {subject}\n\nP90-Stage: {stage}" if stage == "generator" \
                else real(family_id, subject, stage, factory)

        for family_id, stamp in (("s0020", self.start), ("s0021", "unknown"), ("s0022", "f" * 40), ("s0023", None)):
            with self.subTest(stamp=stamp):
                with mock.patch.object(queue_module, "stage_message", unstamped) if stamp is None \
                        else contextlib.nullcontext():
                    self.build(family_id, generator=stamp or self.floor)
                self.assert_held(family_id, self.reason)
                self.queue.resume(self.author, family_id)  # a second pass spends nothing either
                self.assert_held(family_id, self.reason)
                self.assertEqual(self.queue.wakes, [None])
        self.assertEqual(self.graded, [])
        self.assertTrue(self.reason.endswith("; rewind") and self.floor[:12] in self.reason)

    def test_b4_stages_before_the_latest_claim_do_not_count(self) -> None:
        self.build("s0030", claim=self.start, **dict.fromkeys(AUTHOR_STAGES, self.start))
        self.assert_held("s0030", self.reason)
        self.queue.factory_commit = self.start  # even the rewind's claim may be old: only what follows it counts
        self.queue.rewind("s0030", "built before the factory floor")
        self.stamps = {}
        self.queue.resume(self.author, "s0030")
        self.assert_graded("s0030")

    def test_b5_the_heldout_list_still_holds_on_top_of_the_floor(self) -> None:
        path = heldout_only_path(self.state)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("a\ns0041\n")
        self.build("s0040")
        self.assert_held("s0040", HELDOUT_HOLD_REASON)
        self.build("s0041", generator=self.start)  # listed, but built before the floor
        self.assert_held("s0041", self.reason)

    def test_b7_rewind_and_retry_delete_the_kept_runs(self) -> None:
        kept = self.state / "factory" / "kept-runs"

        def keep(family_id: str) -> None:  # what a prune leaves
            (kept / family_id).mkdir(parents=True)
            (kept / family_id / "dev_distilled.json").write_text("{}")

        self.build("s0050", generator=self.start)
        self.assert_held("s0050", self.reason)
        keep("s0050")
        keep("other")
        live = self.queue._worktree_path("s0050") / "runs" / "s0050"  # gitignored, so a reset keeps it
        live.mkdir(parents=True)
        (live / "old-build.json").write_text("{}")
        self.queue.rewind("s0050", "built before the factory floor")
        self.assertFalse(os.path.lexists(kept / "s0050"))
        self.assertFalse(os.path.lexists(live))
        self.queue.factory_commit = self.floor
        self.queue.add("s0051")
        self.queue._update("s0051", status="failed")  # the spec stage failed
        keep("s0051")
        self.queue.retry("s0051", "the spec lane is open again")
        self.assertFalse(os.path.lexists(kept / "s0051"))
        self.assertTrue((kept / "other" / "dev_distilled.json").exists())


    def stamp_once(self, old_stage: str, stamp: str | None = None, times: int = 1):
        """Patch stage commits so the first `times` `old_stage` commits are stamped `stamp` (default: a commit
        before the floor), as a spec or generator from an older factory that a hand retry carried forward, while the
        queue's own factory commit stays on the floor; every other commit is stamped as usual."""
        real, seen = queue_module.stage_message, []

        def message(family_id: str, subject: str, stage: str, factory: str) -> str:
            if stage == old_stage and len(seen) < times:
                seen.append(stage)
                factory = self.start if stamp is None else stamp
            return real(family_id, subject, stage, factory)

        return mock.patch.object(queue_module, "stage_message", message)

    def started(self, family_id: str, stage: str) -> int:
        return sum(e.get("family_id") == family_id and e["stage"] == stage and e["status"] == "started"
                   for e in self.events)

    def test_b9_a_spec_before_the_floor_is_rewound_before_the_generator_is_paid(self) -> None:
        with self.stamp_once("spec"):
            self.build("s0571")
        self.assertEqual(self.queue.row("s0571")["stage"], "claimed")  # sent back, no try spent
        self.assertEqual(self.queue.row("s0571")["attempts"], 0)
        self.queue.resume(self.author, "s0571")
        self.assert_graded("s0571")
        self.assertEqual((self.started("s0571", "spec"), self.started("s0571", "generator")), (2, 1))
        [line] = self.rewind_lines()
        self.assertEqual((line["stage_before"], line["cause"], line["reason"]),
                         ("spec", "older factory",
                          f"generator refused: built before factory floor {self.floor[:12]}; rewind"))

    def test_b10_a_generator_before_the_floor_is_rewound_before_dev_eval_is_paid(self) -> None:
        with self.stamp_once("generator"):
            self.build("s0577")
        self.assertEqual(self.queue.row("s0577")["stage"], "claimed")  # sent back, no try spent
        self.assertEqual(self.queue.row("s0577")["attempts"], 0)
        self.queue.resume(self.author, "s0577")
        self.assert_graded("s0577")
        self.assertEqual((self.started("s0577", "generator"), self.started("s0577", "dev_eval")), (2, 1))
        [line] = self.rewind_lines()
        self.assertEqual((line["stage_before"], line["cause"]), ("generator", "older factory"))
        self.assertIn("dev_eval refused: built before factory floor", line["reason"])

    def test_b11_a_factory_off_the_floor_never_rewinds_for_it(self) -> None:
        """Off the floor every rebuild would be refused again, so the family runs on and waits at held-out grading."""
        self.build("s0580", claim=self.start, **dict.fromkeys(AUTHOR_STAGES, self.start))
        self.assert_held("s0580", self.reason)
        self.assertEqual(self.rewind_lines(), [])
        self.assertEqual((self.started("s0580", "generator"), self.started("s0580", "dev_eval")), (1, 1))


    def test_b12_an_unknown_or_unresolvable_stamp_waits_on_a_factory_on_the_floor(self) -> None:
        """Rule 2 with the factory steady on the floor: only a known commit before the floor is rewound."""
        for family_id, stamp in (("s0590", "unknown"), ("s0591", "f" * 40)):
            with self.subTest(stamp=stamp):
                with self.stamp_once("generator", stamp):
                    self.build(family_id)
                self.assertEqual(self.queue.factory_commit, self.floor)
                self.assert_held(family_id, self.reason)
        self.assertEqual(self.rewind_lines(), [])

    def test_b13_a_second_floor_rewind_is_not_made_so_daemons_cannot_trade_a_family(self) -> None:
        """A daemon off the floor writes the spec again after the first rewind: the family runs on and waits."""
        with self.stamp_once("spec", times=2):
            self.build("s0592")
            self.queue.resume(self.author, "s0592")
        self.assert_held("s0592", self.reason)
        self.assertEqual(len(self.rewind_lines()), 1)
        self.assertEqual(self.started("s0592", "spec"), 2)
        self.queue.rewind("s0592", "rebuilt by hand")  # a hand rewind lets the queue rewind for the floor again
        with self.stamp_once("spec"):
            self.queue.resume(self.author, "s0592")
        self.assertEqual([line.get("cause") for line in self.rewind_lines()], ["older factory", None, "older factory"])

    def test_b14_a_failed_floor_rewind_keeps_the_try_count(self) -> None:
        """The floor check runs before the try is counted, so a park after a failed rewind gives nothing back."""
        def broken(*_args, **_kwargs):
            raise queue_module.QueueError("commit-tree failed")

        with self.stamp_once("spec", times=9), mock.patch.object(self.queue, "_rewind", broken):
            self.build("s0593")
            self.queue._update("s0593", attempts=2)
            self.queue.resume(self.author, "s0593")
        row = self.queue.row("s0593")
        self.assertEqual((row["stage"], row["attempts"]), ("spec", 2))
        self.assertTrue(row["parked_reason"].startswith("generator refused: built before factory floor"))
        self.assertEqual(self.started("s0593", "generator"), 0)


class CoverageRebuildCase(FloorHarness):
    """One rewind for a family that passed held-out grading, failed the coverage verdict and was built before the
    floor (owner decision 2026-12-02). Every other family at or past held-out grading is never rewound."""
    COVERAGE = "coverage verdict: samples 12 not represented"
    REFUSED = "at heldout: a family at or past held-out grading is never rewound"

    def setUp(self) -> None:
        super().setUp()
        self.failure = ("certified", self.COVERAGE)

    def folder(self, family_id: str):
        return self.state / "factory" / "heldout" / family_id

    def grade(self, ctx) -> None:
        super().grade(ctx)
        folder = self.folder(ctx.family_id)
        if ctx.stage == "heldout":  # what the real grader keeps: an attempt file per try, the seed, the verdicts
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"attempt-{len(list(folder.glob('attempt-*.json'))) + 1}.json").write_text("{}")
            (folder / "seed").write_text("1")
            (folder / "coverage.jsonl").write_text("{}\n")
        if ctx.stage == self.failure[0]:
            raise HeldoutFailed(self.failure[1])

    def coverage_failed(self, family_id: str, stamp: str | None = None, *, again: bool = False) -> None:
        """Build `family_id` with stages stamped `stamp` (default a commit before the floor) while the floor was
        still older, fail it at the coverage verdict, then run the factory on the floor."""
        self.queue.heldout_floor = self.start
        if again:
            self.stamps = dict.fromkeys(AUTHOR_STAGES, stamp or self.start)
            self.queue.resume(self.author, family_id)
        else:
            self.build(family_id, **dict.fromkeys(AUTHOR_STAGES, stamp or self.start))
        self.queue.heldout_floor = self.queue.factory_commit = self.floor
        row = self.queue.row(family_id)
        self.assertEqual((row["stage"], row["status"]), ("heldout", "failed") if self.failure[0] == "certified"
                         else ("dev_eval", "failed"))
        self.assertEqual(row["parked_reason"], self.failure[1])

    def assert_refused(self, family_id: str, text: str = REFUSED) -> None:
        branch = self.queue.row(family_id)["branch"]
        row, rewinds = self.queue.row(family_id), self.rewind_lines()
        refs = (self.git(self.repo, "rev-parse", branch), self.git(self.origin, "rev-parse", branch))
        with self.assertRaises(QueueError) as caught:
            self.queue.rewind(family_id, "rebuild with fresh held-out cases")
        self.assertIn(text, str(caught.exception))
        self.assertEqual((self.queue.row(family_id), self.rewind_lines()), (row, rewinds))
        self.assertEqual((self.git(self.repo, "rev-parse", branch), self.git(self.origin, "rev-parse", branch)), refs)
        self.assertTrue((self.folder(family_id) / "seed").exists())

    def test_c1_a_coverage_failure_built_before_the_floor_is_rebuilt_once(self) -> None:
        self.coverage_failed("s0601")
        commit = self.queue.rewind("s0601", "rebuild with fresh held-out cases")
        row = self.queue.row("s0601")
        self.assertEqual((row["stage"], row["status"], row["attempts"], row["last_commit"]),
                         ("claimed", "queued", 0, commit))
        [line] = self.rewind_lines()
        self.assertEqual((line["stage_before"], line["cause"], line["reason"]),
                         ("heldout", "coverage rebuild", "rebuild with fresh held-out cases"))
        folder = self.folder("s0601")
        self.assertFalse((folder / "seed").exists())  # the next attempt draws fresh cases
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["attempt-1.json", "coverage.jsonl"])

    def test_c2_a_coverage_failure_built_on_the_floor_is_refused(self) -> None:
        self.coverage_failed("s0602", self.floor)
        self.assert_refused("s0602")

    def test_c3_a_heldout_or_certify_failure_is_refused(self) -> None:
        for family_id, failure, text in (
                ("s0603", ("heldout", "heldout 2 failures in 30 trials"), "failed held-out grading"),
                ("s0604", ("certified", "not certified: 1 reasons"), self.REFUSED)):
            with self.subTest(failure):
                self.failure = failure
                self.coverage_failed(family_id)
                self.assert_refused(family_id, text)
        self.failure = ("certified", self.COVERAGE)
        self.coverage_failed("s0609")  # the coverage reason alone is not enough: the row must be at heldout, failed
        for fields, text in (({"status": "queued"}, self.REFUSED), ({"stage": "dev_eval"}, "failed held-out grading")):
            with self.subTest(fields):
                self.queue._update("s0609", **{"stage": "heldout", "status": "failed", **fields})
                self.assert_refused("s0609", text)

    def test_c4_a_second_coverage_rebuild_is_refused(self) -> None:
        self.coverage_failed("s0605")
        self.queue.rewind("s0605", "rebuild with fresh held-out cases")
        self.coverage_failed("s0605", again=True)
        self.assertEqual(len(list(self.folder("s0605").glob("attempt-*.json"))), 2)
        self.assert_refused("s0605")

    def test_c5_a_spent_attempt_budget_is_refused(self) -> None:
        self.coverage_failed("s0606")
        for n in (2, 3):
            (self.folder("s0606") / f"attempt-{n}.json").write_text("{}")
        self.assert_refused("s0606")

    def test_c6_a_factory_off_the_floor_is_refused(self) -> None:
        self.coverage_failed("s0607")
        self.queue.factory_commit = self.start
        self.assert_refused("s0607")

    def test_c7_a_failed_seed_delete_changes_nothing(self) -> None:
        self.coverage_failed("s0608")
        real = Path.unlink

        def unlink(path, missing_ok=False):
            if path.name == "seed":
                raise PermissionError("read-only")
            return real(path, missing_ok=missing_ok)

        with mock.patch.object(Path, "unlink", unlink):
            self.assert_refused("s0608", "held-out seed of s0608 was not removed (PermissionError)")


    def test_c9_a_lost_rewind_line_refuses_the_rebuild(self) -> None:
        """The rewinds.jsonl line alone allows one rebuild, so it is written before the row moves."""
        self.coverage_failed("s0610")
        real = queue_module.Queue._append_log

        def full(queue, name: str, line: str) -> None:
            if name == "rewinds.jsonl":
                raise OSError(28, "No space left on device")
            real(queue, name, line)

        with mock.patch.object(queue_module.Queue, "_append_log", full):
            with self.assertRaisesRegex(QueueError, "s0610 was not rewound: rewinds.jsonl was not written"):
                self.queue.rewind("s0610", "rebuild with fresh held-out cases")
        row = self.queue.row("s0610")
        self.assertEqual((row["stage"], row["status"], self.rewind_lines()), ("heldout", "failed", []))
        self.queue.rewind("s0610", "rebuild with fresh held-out cases")  # still the one rebuild
        self.assertEqual([line["cause"] for line in self.rewind_lines()], ["coverage rebuild"])

    def test_c10_a_rebuilt_family_rewinds_until_a_new_heldout_attempt(self) -> None:
        self.coverage_failed("s0611")
        self.queue.rewind("s0611", "rebuild with fresh held-out cases")
        self.assertEqual(self.rewind_lines()[0]["heldout_attempts_before"], 1)

        def author(ctx: StageContext) -> None:
            if ctx.stage == "generator":
                raise AnswerKeyFault("generator: answer key failed every row")
            self.author(ctx)

        self.stamps, self.queue.factory_commit = {}, self.floor
        self.queue.resume(author, "s0611")
        self.assertEqual([line["cause"] for line in self.rewind_lines()], ["coverage rebuild", "answer key"])
        self.assertEqual(self.queue.row("s0611")["stage"], "claimed")
        (self.folder("s0611") / "attempt-2.json").write_text("{}")  # the rebuild's blind cases were shown
        with self.assertRaisesRegex(QueueError, "has a held-out attempt recorded by the grader"):
            self.queue.rewind("s0611", "rebuilt again")

    def test_c11_a_failed_step_before_the_row_moves_keeps_the_seed(self) -> None:
        self.coverage_failed("s0612")

        def broken(_family_id: str) -> None:
            raise QueueError("kept runs of s0612 were not removed (PermissionError); nothing else changed")

        with mock.patch.object(self.queue, "_drop_kept_runs", broken):
            self.assert_refused("s0612", "kept runs of s0612 were not removed")

    def test_c12_the_queue_own_rewinds_never_take_the_coverage_rebuild(self) -> None:
        self.coverage_failed("s0613")
        with self.assertRaisesRegex(QueueError, self.REFUSED):
            self.queue._refuse_rewind("s0613", self.queue.row("s0613"))
        self.assertFalse(self.queue._older_spec("s0613", "older spec", counted=False))
        self.assertEqual(self.rewind_lines(), [])
        self.assertTrue((self.folder("s0613") / "seed").exists())


class SampledListCliCase(QueueHarness):
    def test_b6_heldout_only_set_accepts_a_sampled_id(self) -> None:
        os.environ[STATE_ENV] = str(self.state)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["factory", "heldout-only", "--set", "a,s0012"])
        self.assertEqual((code, out.getvalue(), err.getvalue()), (0, "held-out only: a, s0012\n", ""))
        self.assertEqual(read_heldout_only(self.state), {"a", "s0012"})
