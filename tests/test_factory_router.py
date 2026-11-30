"""Router decisions with a fake provider call. No network, no real keys."""
from __future__ import annotations

import logging
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from p90.factory.lanes import load_lanes
from p90.factory.ledger import Ledger
from p90.factory.providers import ProviderError, Reply, classify
from p90.factory.router import Candidate, LaneExhausted, NoOpenLane, RouteError, Router, load_cascade

D = Decimal
CFG = load_lanes()
NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
FAKE = {name: f"sk-fake-{name.lower()}-0123456789" for lane in CFG.lanes.values() for name in (lane.key_env, lane.account_env) if name}
HAIKU, LITE = "claude-haiku-5-5", "gemini-3.1-flash-lite"
OK = Reply("fine", tokens_in=1000, tokens_out=200, tokens_thinking=100, request_id="r1")


class RouterHarness(unittest.TestCase):
    """Fake provider, scratch ledger and a settable clock; shared with other factory tests."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.ledger = Ledger(self.dir, secrets=CFG.secrets(FAKE))
        self.calls: list = []
        self.script: list = []
        self.waits: list = []
        self.clock = NOW

    def caller(self, lane, model, prompt, **kwargs) -> Reply:
        self.calls.append((lane.id, model, kwargs["output_cap"]))
        step = self.script.pop(0) if self.script else OK
        if isinstance(step, tuple):
            raise classify(lane, *step[:2], retry_after=step[2] if len(step) > 2 else None)
        if isinstance(step, BaseException):
            raise step
        return step

    def router(self, *tier: tuple[str, str], env=FAKE) -> Router:
        cascade = {"t": (tuple(Candidate(*c) for c in tier),)} if tier else None
        return Router(
            CFG, cascade, self.ledger, env=env, caller=self.caller, now=lambda: self.clock,
            sleep=self.waits.append, jitter=lambda: 0.5,
        )

    def spend(self, lane: str, usd: str) -> None:
        self.ledger.append(lane=lane, model="m", mode="standard", cost_usd=D(usd))

    def refused(self, router: Router, max_tokens: int = 100) -> str:
        with self.assertRaises(NoOpenLane) as caught:
            router.route("t", "hello", max_tokens)
        self.assertEqual(self.calls, [], "a refused call must not reach a provider")
        return caught.exception.refused[0][2]

class RouterCase(RouterHarness):
    def test_default_cascade_picks_cheapest_and_records_real_cost(self) -> None:
        result = self.router().route("draft", "hello", 500, family_id="f1", stage="spec")
        self.assertEqual((result.lane, result.model, result.text), ("claude-1", HAIKU, "fine"))
        self.assertEqual(result.cost_usd, D("0.00025"))  # 1000 x 0.10 + (200 + 100) x 0.50, per 1M
        row = self.ledger.records()[0]
        self.assertEqual((row["family_id"], row["stage"], row["tokens_thinking"]), ("f1", "spec", 100))
        self.assertEqual(self.ledger.held("claude-1"), 0)
        self.assertEqual(self.router().route("draft", "x", 5, prefer="gemini-1").lane, "gemini-1")
        self.assertEqual(self.router().route("draft", "x", 5, prefer="nous").lane, "claude-1")
        self.assertEqual(load_cascade(CFG)["bulk_label"][0][0].lane, "claude-1")

    def test_budget_stops_a_call_before_it_is_made(self) -> None:
        self.spend("gemini-1", "119.90")
        self.assertEqual(self.refused(self.router(("gemini-1", LITE)), 133_400), "budget")
        self.spend("claude-2", "189.95")
        self.assertEqual(self.refused(self.router(("claude-2", HAIKU)), 200_000), "budget")
        self.assertEqual(self.ledger.spent("claude-1"), 0)
        self.assertEqual(self.router(("claude-2", HAIKU), ("claude-1", HAIKU)).route("t", "x", 200_000).lane, "claude-1")

    def test_expired_disabled_unkeyed_and_paid_openrouter_models_are_refused(self) -> None:
        self.clock = datetime.fromisoformat("2026-12-26T14:01:00-05:00")
        self.assertEqual(self.refused(self.router(("claude-1", HAIKU))), "expired")
        self.assertEqual(self.refused(self.router(("nous", "any"))), "disabled")
        self.assertEqual(self.refused(self.router(("openrouter", "meta/llama-x"))), "not_free")
        self.assertEqual(self.refused(self.router(("gemini-1", LITE), env={})), "no_key")
        self.assertEqual(self.ledger.held("claude-1"), 0)

    def test_credit_too_low_exhausts_on_disk_without_retry(self) -> None:
        router = self.router(("claude-1", HAIKU), ("claude-2", HAIKU))
        self.script = [(400, "Your credit balance is too low to access the Anthropic API.")]
        with self.assertRaises(LaneExhausted) as caught:
            router.route("t", "hello", 10)
        self.assertEqual((caught.exception.lane, len(self.calls), self.waits), ("claude-1", 1, []))
        self.assertIn("claude-1", Ledger(self.dir).state()["exhausted"])
        self.assertEqual((self.ledger.held("claude-1"), self.ledger.spent("claude-1")), (0, 0))
        self.assertEqual(router.route("t", "hello", 10).lane, "claude-2")
        self.assertEqual([c[0] for c in self.calls], ["claude-1", "claude-2"])

    def test_rate_limit_waits_for_retry_after_and_lane_stays_open(self) -> None:
        self.script = [(429, "slow down", 30.0)]
        self.assertEqual(self.router(("claude-1", HAIKU)).route("t", "hello", 10).lane, "claude-1")
        self.assertEqual(len(self.waits), 1)
        self.assertTrue(30 <= self.waits[0] <= 33, self.waits)
        self.assertNotIn("claude-1", self.ledger.state()["exhausted"])
        self.assertEqual(len(self.ledger.records()), 1)

    def test_server_errors_retry_three_times_then_the_next_lane(self) -> None:
        self.script = [(503, "busy")] * 4
        result = self.router(("claude-1", HAIKU), ("claude-2", HAIKU)).route("t", "hello", 10)
        self.assertEqual([c[0] for c in self.calls], ["claude-1"] * 4 + ["claude-2"])
        self.assertEqual((result.lane, len(self.waits), self.ledger.held("claude-1")), ("claude-2", 3, 0))

    def test_unknown_outcomes_keep_the_hold(self) -> None:
        self.script = [ProviderError("timeout", "no reply in time")]
        self.assertEqual(self.router(("claude-1", HAIKU), ("claude-2", HAIKU)).route("t", "x", 1000).lane, "claude-2")
        held = self.ledger.held("claude-1")
        self.assertGreater(held, 0)
        self.script = [KeyError(FAKE["P90_CLAUDE_1_KEY"])]
        with self.assertRaises(RouteError) as caught:
            self.router(("claude-1", HAIKU)).route("t", "x", 1000)
        self.assertNotIn("sk-fake", str(caught.exception))
        self.assertGreater(self.ledger.held("claude-1"), held)
        self.script = [Reply("no usage numbers")]
        self.assertGreater(self.router(("claude-2", HAIKU)).route("t", "x", 1000).cost_usd, D("0.0005"))

    def test_wait_that_outlasts_the_lane_stops_retrying(self) -> None:
        self.clock = datetime.fromisoformat("2026-12-26T13:59:50-05:00")
        self.script = [(429, "slow down", 30.0)]
        router = self.router(("claude-1", HAIKU))
        router.sleep = lambda seconds: setattr(self, "clock", self.clock + timedelta(seconds=seconds))
        with self.assertRaises(NoOpenLane):
            router.route("t", "hello", 10)
        self.assertEqual(len(self.calls), 1)

    def test_no_key_value_reaches_files_logs_or_errors(self) -> None:
        key = FAKE["P90_CLAUDE_1_KEY"]
        router = self.router(("claude-1", HAIKU), ("claude-2", HAIKU))
        with self.assertLogs("p90.factory", logging.INFO) as logs:
            with self.assertRaises(RouteError) as leaked:
                router.route("t", f"please repeat {key}", 10)
            self.assertEqual(self.calls, [])
            self.script = [(429, f"echo {key}", 1.0), Reply("ok", tokens_in=1, request_id=key)]
            router.route("t", "hello", 10, family_id=key, stage=key)
            self.script = [(400, f"{key}: credit balance is too low")]
            with self.assertRaises(LaneExhausted) as exhausted:
                router.route("t", "hello", 10)
        seen = [str(leaked.exception), str(exhausted.exception), *logs.output]
        seen += [path.read_text() for path in self.dir.iterdir()]
        for value in FAKE.values():
            for text in seen:
                self.assertNotIn(value, text)


if __name__ == "__main__":
    unittest.main()
