"""The live feed's note for each queue event: the family id first, and whether the queue tries again by itself."""
from __future__ import annotations

from p90.factory import daemon as d
from p90.factory.queue import MAX_ATTEMPTS, HeldoutHold, QueueError, board_event
from p90.factory.router import LaneExhausted
from tests.test_factory_queue import QueueHarness, stage_file, write_cases

FID = "s0055"  # a sampled family: the held-out stage is always held for it
REFUSAL = "spec gate failed: closed text (scheduled_date)"
LANES = [{"lane": "claude-1", "spent": "0", "remaining": "190.00"}]


def queue_event(reason: str) -> dict:
    return {"event": "factory.queue", "status": "paused", "until": None, "reason": reason,
            "counts": {"queued": 2, "failed": 1}, "lanes": LANES}


class FeedNoteCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.events: list[dict] = []
        self.queue.progress = self.events.append

    def refuse_spec(self, ctx) -> None:
        write_cases(ctx)
        stage_file(ctx, ctx.stage)
        if ctx.stage == "spec":
            raise QueueError(REFUSAL)

    def passes(self, ctx) -> None:
        write_cases(ctx)
        stage_file(ctx, ctx.stage)

    def notes(self, status: str) -> list[str]:
        return [board_event(e)["note"] for e in self.events if e.get("family_id") == FID and e["status"] == status]

    def test_1_a_refusal_the_queue_retries_names_the_family_stage_and_try(self) -> None:
        self.queue.add(FID)
        self.queue.resume(self.refuse_spec)
        row = self.queue.row(FID)
        self.assertEqual((row["stage"], row["status"], row["attempts"]), ("claimed", "queued", 1))
        [note] = self.notes("parked")
        self.assertTrue(note.startswith(f"{FID} spec refused: {REFUSAL}; "), note)  # spec refused, not claimed
        self.assertIn(f"trying again (try 1 of {MAX_ATTEMPTS})", note)
        self.assertNotIn("parked", note)

    def test_2_a_refusal_with_every_try_spent_waits_for_a_person(self) -> None:
        self.queue.add(FID)
        for _ in range(MAX_ATTEMPTS):
            self.queue.resume(self.refuse_spec)
        self.assertEqual(self.queue.row(FID)["status"], "failed")
        last = self.notes("parked")[-1]
        self.assertTrue(last.startswith(f"{FID} spec refused: {REFUSAL}; "), last)
        self.assertIn(f"parked until a person acts ({MAX_ATTEMPTS} of {MAX_ATTEMPTS} tries used)", last)
        self.assertNotIn("trying again", last)
        [failed] = self.notes("failed")
        self.assertTrue(failed.startswith(f"{FID} spec failed ({MAX_ATTEMPTS} tries: {REFUSAL})"), failed)
        self.assertIn("parked until a person acts", failed)

    def test_3_a_heldout_hold_is_parked_with_its_reason(self) -> None:
        self.queue.add(FID)
        self.queue.resume(self.passes)
        self.assertEqual(self.queue.row(FID)["stage"], "dev_eval")
        [note] = self.notes("parked")
        self.assertTrue(note.startswith(f"{FID} heldout parked until a person acts (heldout hold: heldout-only.txt)"), note)
        self.assertNotIn("trying again", note)

    def test_4_a_stage_that_passed_starts_with_the_family_id(self) -> None:
        self.queue.add(FID)
        self.queue.resume(self.passes)
        notes = self.notes("advanced")
        self.assertTrue(notes, "no advanced events")
        for note in notes + self.notes("started"):
            self.assertTrue(note.startswith(f"{FID} "), note)
        self.assertTrue(self.notes("advanced")[1].startswith(f"{FID} spec advanced. "), notes)

    def test_5_a_queue_pause_shows_its_reason_cut_to_the_limit(self) -> None:
        note = board_event(queue_event("rule 4 says stop"))["note"]
        self.assertTrue(note.startswith("queue paused until a person acts (rule 4 says stop); 2 queued, 1 failed."), note)
        long = board_event(queue_event("rule 4 " + "x" * 300))["note"]
        self.assertIn("(rule 4 " + "x" * (120 - 7) + "); ", long)
        self.assertTrue(board_event(queue_event(""))["note"].startswith("queue paused until a person acts; 2 queued"))

    def test_5_the_daemon_posts_the_pause_reason_it_stored(self) -> None:
        d.pause(self.state, "rule 4 says stop", str)
        daemon = d.Daemon(self.queue, self.passes, env={}, meminfo=self.root / "none", wait=lambda seconds: True)
        daemon.step()
        [event] = [e for e in self.events if e["event"] == "factory.queue"]
        self.assertTrue(board_event(event)["note"].startswith("queue paused until a person acts (rule 4 says stop); "))

    def raise_at_spec(self, error):
        def runner(ctx) -> None:
            write_cases(ctx)
            stage_file(ctx, ctx.stage)
            if ctx.stage == "spec":
                raise error
        return runner

    def test_6_a_lane_wait_spends_no_try(self) -> None:
        self.queue.add(FID)
        self.queue.resume(self.raise_at_spec(LaneExhausted("claude-1", "credit")))
        self.assertEqual(self.queue.row(FID)["attempts"], 0)
        [note] = self.notes("parked")
        self.assertTrue(note.startswith(
            f"{FID} spec waiting: lane claude-1 exhausted: credit; trying again, no try spent (0 of {MAX_ATTEMPTS} used)"),
            note)
        self.assertNotIn("refused", note)

    def test_7_a_hold_seen_after_the_try_was_counted_still_waits_for_a_person(self) -> None:
        self.queue.add(FID)
        self.queue.resume(self.raise_at_spec(HeldoutHold("heldout hold: heldout-only.txt", counted=True)))
        self.assertEqual(self.queue.row(FID)["attempts"], 0)
        [note] = self.notes("parked")
        self.assertTrue(note.startswith(f"{FID} spec parked until a person acts (heldout hold: heldout-only.txt)"), note)
        self.assertNotIn("trying again", note)

    def test_8_a_refusal_before_the_try_was_counted_never_says_try_0(self) -> None:
        event = {"event": "factory.family", "family_id": FID, "stage": "spec", "status": "parked",
                 "reason": "git worktree failed (exit 128)", "attempts": 0, "counted": True, "hold": False,
                 "lanes": LANES}
        note = board_event(event)["note"]
        self.assertTrue(note.startswith(
            f"{FID} spec refused before a try began: git worktree failed (exit 128); no try spent (0 of {MAX_ATTEMPTS} used)"),
            note)
        self.assertNotIn("try 0", note)
        self.assertNotIn("trying again", note)
