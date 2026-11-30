"""Batch routing: half price, collected later, never submitted twice."""
from __future__ import annotations

import tempfile
import unittest
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from p90.factory.lanes import ConfigError
from p90.factory.providers import ProviderError
from p90.factory.router import BatchPending, load_cascade
from tests.test_factory_router import CFG, OK, RouterHarness


class BatchCase(RouterHarness):
    def setUp(self) -> None:
        super().setUp()
        self.submitted: list = []
        self.polls: list = []

    def submit(self, lane, model, prompt, **kwargs) -> str:
        self.submitted.append(lane.id)
        return f"batch_{len(self.submitted)}"

    def poll(self, lane, batch_id, custom_id, **kwargs):
        step = self.polls.pop(0) if self.polls else None
        if isinstance(step, ProviderError):
            raise step
        return step

    def route(self, prefer=None, wait=0):
        router = self.router()
        router.submit, router.poll, router.batch_wait = self.submit, self.poll, wait
        router.sleep = lambda seconds: setattr(self, "clock", self.clock + timedelta(seconds=seconds))
        return router.route("draft_batch", "hello", 500, prefer, family_id="f1", stage="spec")

    def test_batch_is_costed_at_half_price(self) -> None:
        self.polls = [None, OK]
        self.assertEqual(self.route(wait=60).cost_usd, Decimal("0.000125"))
        self.assertEqual(self.ledger.records()[0]["mode"], "batch")
        self.assertEqual((self.submitted, self.ledger.held("claude-1")), (["claude-1"], 0))

    def test_pending_batch_is_collected_later_not_resubmitted(self) -> None:
        with self.assertRaises(BatchPending) as pending:
            self.route(prefer="claude-2")
        self.assertEqual(pending.exception.batch_id, "batch_1")
        self.assertGreater(self.ledger.held("claude-2"), 0)
        self.polls = [OK]
        result = self.route()  # no preference: the lane holding the batch still goes first
        self.assertEqual((result.lane, self.submitted), ("claude-2", ["claude-2"]))
        self.assertEqual((self.ledger.held("claude-2"), len(self.ledger.records())), (0, 1))

    def test_poll_failures_keep_the_hold_and_the_batch(self) -> None:
        self.polls = [ProviderError("network", "connection failed")] * 4
        with self.assertRaises(BatchPending):
            self.route()
        self.assertEqual((self.submitted, self.polls), (["claude-1"], []))  # one submit, four polls
        self.assertGreater(self.ledger.held("claude-1"), 0)

    def test_failed_item_frees_the_hold_and_moves_on(self) -> None:
        self.polls = [ProviderError("client", "batch item errored"), OK]
        self.assertEqual(self.route().lane, "claude-2")
        self.assertEqual((self.ledger.held("claude-1"), self.ledger.spent("claude-1")), (0, 0))

    def test_only_claude_takes_batch_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cascade.toml"
            path.write_text('[kinds.t]\ntiers = [[{ lane = "gemini-1", model = "m", mode = "batch" }]]\n')
            with self.assertRaises(ConfigError):
                load_cascade(CFG, path)


if __name__ == "__main__":
    unittest.main()
