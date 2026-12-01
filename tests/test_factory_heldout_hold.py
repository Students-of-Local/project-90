"""The held-out hold: P90_FACTORY_HELDOUT_ONLY lets only listed families start blind grading."""
from __future__ import annotations

from p90.factory.queue import HELDOUT_HOLD_REASON, HELDOUT_ONLY_ENV, StageContext
from tests.test_factory_queue import FAKE, QueueHarness, stage_file

CASES = [
    {"input": "the first blind input for grading", "expected": "blind answer number one"},
    {"input": "the second blind input for grading", "expected": "blind answer number two"},
]
REASON = "heldout hold: P90_FACTORY_HELDOUT_ONLY"


class HeldoutHoldCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.authored: list[tuple[str, str]] = []
        self.graded: list[tuple[str, str]] = []
        self.events: list[dict] = []
        self.queue.progress = self.events.append
        self.queue.grader = self.grade
        self.hold(None)

    def hold(self, value: str | None) -> None:
        """Set the queue's env as a restart with this value would; None leaves the var unset."""
        env = {k: v for k, v in FAKE.items() if k != HELDOUT_ONLY_ENV}
        if value is not None:
            env[HELDOUT_ONLY_ENV] = value
        self.queue._env = env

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

    def test_case_1_unset_runs_heldout_as_today(self) -> None:
        self.at_dev_eval("c")
        self.queue.resume(self.author)
        self.assert_graded("c")
        self.assertEqual(self.parks("c"), [])

    def test_case_2_unlisted_family_waits_at_dev_eval(self) -> None:
        self.hold("a,b")
        self.at_dev_eval("c")
        self.queue.resume(self.author)
        self.assert_held("c")
        self.assertEqual(self.graded, [])
        self.assertEqual(self.queue.wakes, [None])
        self.assertEqual([e["reason"] for e in self.parks("c")], [REASON])
        self.assertEqual(self.parks("c")[0]["stage"], "dev_eval")
        self.assertFalse([e for e in self.events if e["status"] == "started"])
        # Only a person lifts it: run() returns at once instead of sleeping.
        self.queue.run(self.author, sleep=lambda seconds: self.fail("run slept on a held family"))
        self.assert_held("c")

    def test_case_3_listed_family_runs_heldout(self) -> None:
        self.hold("a,b")
        self.at_dev_eval("a")
        self.queue.resume(self.author)
        self.assert_graded("a")

    def test_case_4_whitespace_and_empty_items_are_ignored(self) -> None:
        self.hold(" a , ,b ")
        self.at_dev_eval("b")
        self.queue.resume(self.author)
        self.assert_graded("b")

    def test_case_5_earlier_stages_run_then_the_hold_stops_it(self) -> None:
        self.hold("a")
        self.queue.add("c")
        self.queue.resume(self.author)
        self.assertEqual(self.authored, [("c", "spec"), ("c", "generator"), ("c", "dev_eval")])
        self.assert_held("c")
        self.assertEqual(len(self.parks("c")), 1)

    def test_case_6_lifting_the_hold_runs_heldout_with_no_retry(self) -> None:
        for family_id, lifted in (("c", None), ("e", "a,e")):
            with self.subTest(lifted=lifted):
                self.hold("a")
                self.at_dev_eval(family_id)
                self.queue.resume(self.author, family_id)
                self.assert_held(family_id)
                self.hold(lifted)
                self.queue.resume(self.author, family_id)
                self.assert_graded(family_id)

    def test_case_7_a_held_family_never_blocks_the_next(self) -> None:
        self.hold("a")
        self.at_dev_eval("c")
        self.queue.add("d")
        self.queue.resume(self.author)
        self.assert_held("c")
        self.assertEqual(self.authored, [("d", "spec"), ("d", "generator"), ("d", "dev_eval")])
        self.assertEqual(self.queue.row("d")["stage"], "dev_eval")

    def test_case_8_holding_never_spends_a_try_or_fails(self) -> None:
        self.hold("a")
        self.at_dev_eval("c")
        for number in range(1, 6):
            self.queue.resume(self.author)
            self.assert_held("c")
            self.assertEqual(len(self.parks("c")), number)  # once per pass
        self.assertFalse([e for e in self.events if e["status"] == "failed"])

    def test_case_9_empty_value_holds_nobody(self) -> None:
        self.hold("")
        self.at_dev_eval("c")
        self.queue.resume(self.author)
        self.assert_graded("c")
