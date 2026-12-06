"""Router decisions with a fake provider call. No network, no real keys."""
from __future__ import annotations

import contextlib
import io
import logging
import os
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest import mock

from p90.cli import main

from p90.factory.lanes import Lane, load_lanes
from p90.factory.ledger import STATE_ENV, Ledger, lane_status
from p90.factory.outcomes import record_outcome
from p90.factory.providers import ProviderError, Reply, classify
from p90.factory.author import SPEC_MAX_TOKENS
from p90.factory.router import (
    ADAPTIVE_THINKING_RESERVE, Candidate, LaneExhausted, NoOpenLane, ReplyLost, RouteError, Router, load_cascade,
    thinking_headroom,
)

D = Decimal
EASTERN = timezone(timedelta(hours=-5))
CREDIT_A, CREDIT_B = "credit-a", "credit-b"
CREDIT_A_KEY, CREDIT_B_KEY = "P90_CREDIT_A_KEY", "P90_CREDIT_B_KEY"
HAIKU, LITE = "claude-haiku-5-5", "gemini-3.1-flash-lite"
SYNTHETIC_CREDIT_LANES = {
    CREDIT_A: Lane(
        id=CREDIT_A,
        label="Synthetic credit A",
        provider="anthropic",
        kind="credit",
        base_url="https://api.anthropic.com",
        key_env=CREDIT_A_KEY,
        models=("claude-haiku-5-5", "claude-sonnet-5-5"),
        budget_usd=D("190.00"),
        not_after=datetime(2026, 12, 26, 14, 0, tzinfo=EASTERN),
        enabled=True,
    ),
    CREDIT_B: Lane(
        id=CREDIT_B,
        label="Synthetic credit B",
        provider="gemini",
        kind="credit",
        base_url="https://generativelanguage.googleapis.com",
        key_env=CREDIT_B_KEY,
        models=("gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.8-flash"),
        budget_usd=D("120.00"),
        enabled=True,
    ),
}
# Router and credit/batch mechanics are tested on a synthetic config combining non-forbidden credit lanes
# (credit-a, credit-b) with the real lanes (switching cloudflare/huggingface on here only; AllowedLanes pins
# the real config/lanes.toml enabled set).
_REAL_CFG = load_lanes()
CFG = replace(_REAL_CFG, lanes={
    **SYNTHETIC_CREDIT_LANES,
    **{
        lane_id: (replace(lane, enabled=True) if lane_id in {"cloudflare", "huggingface"} else lane)
        for lane_id, lane in _REAL_CFG.lanes.items()
    },
})
_REAL_CASCADE = load_cascade(CFG)
_GROK_TIER = (Candidate("cursor-cli", "grok-4.7-medium"),)
CREDIT_CASCADE = {
    **_REAL_CASCADE,
    "draft": (
        (Candidate(CREDIT_A, HAIKU, mode="batch"), Candidate(CREDIT_B, "gemini-3.8-flash", mode="batch"), *_REAL_CASCADE["draft"][0]),
        (Candidate(CREDIT_A, "claude-sonnet-5-5", thinking=2048, mode="batch"), Candidate(CREDIT_B, "gemini-3.8-flash", thinking=2048, mode="batch"), *_GROK_TIER),
    ),
    "bulk_label": (
        (Candidate(CREDIT_A, HAIKU, mode="batch"), Candidate(CREDIT_B, LITE, mode="batch"), *_REAL_CASCADE["bulk_label"][0]),
    ),
    "heldout_gen_not_anthropic": (
        (Candidate(CREDIT_B, "gemini-3.8-flash", mode="batch"), *_REAL_CASCADE["heldout_gen_not_anthropic"][0]),
        (Candidate(CREDIT_B, "gemini-3.8-flash", thinking=2048, mode="batch"), *_GROK_TIER),
    ),
    "heldout_gen_not_google": (
        (Candidate(CREDIT_A, HAIKU, mode="batch"), *_REAL_CASCADE["heldout_gen_not_google"][0]),
        (Candidate(CREDIT_A, "claude-sonnet-5-5", thinking=2048, mode="batch"), *_GROK_TIER),
    ),
}
NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
FAKE = {name: f"sk-fake-{name.lower()}-0123456789" for lane in CFG.lanes.values() for name in (lane.key_env, lane.account_env) if name}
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

    def submit(self, lane, model, prompt, **kwargs) -> str:
        """Batch submit; like `caller`, it is a fake and never reaches a network."""
        self.calls.append((lane.id, model, kwargs["output_cap"]))
        return f"batch_{len(self.calls)}"

    def poll(self, lane, batch_id, custom_id, **kwargs):
        return OK

    def router(self, *tier: tuple[str, str], env=FAKE, cascade=CREDIT_CASCADE) -> Router:
        resolved = {"t": (tuple(Candidate(*c) for c in tier),)} if tier else cascade
        return Router(
            CFG, resolved, self.ledger, env=env, caller=self.caller, now=lambda: self.clock,
            sleep=self.waits.append, jitter=lambda: 0.5, batch=(self.submit, self.poll), batch_wait=0,
        )

    def spend(self, lane: str, usd: str) -> None:
        self.ledger.append(lane=lane, model="m", mode="standard", cost_usd=D(usd))

    def refused(self, router: Router, max_tokens: int = 100) -> str:
        with self.assertRaises(NoOpenLane) as caught:
            router.route("t", "hello", max_tokens)
        self.assertEqual(self.calls, [], "a refused call must not reach a provider")
        return caught.exception.refused[0][2]

class RouterCase(RouterHarness):
    def test_real_default_cascade_routes_without_removed_credit_lanes(self) -> None:
        real_cfg = load_lanes()
        real_router = Router(
            real_cfg, None, self.ledger, env=FAKE, caller=self.caller, now=lambda: self.clock,
            sleep=self.waits.append, jitter=lambda: 0.5, batch=(self.submit, self.poll), batch_wait=0,
        )
        result = real_router.route("draft", "hello", 500, family_id="f1", stage="spec")
        self.assertEqual((result.lane, result.model, result.cost_usd), ("cursor-cli", "grok-4.7-medium", D(0)))
        self.assertEqual(load_cascade(real_cfg)["bulk_label"][0][0].lane, "cursor-cli")
        # After two gate failures, heldout_gen_not_* with avoid={'xai'} and draft with cursor-cli parked
        # stay on the single tier and fall back to cerebras instead of stranding on an xai-only tier 1.
        for kind in ("heldout_gen_not_anthropic", "heldout_gen_not_google"):
            record_outcome(self.ledger, f"fam-{kind}", "heldout_gen", "gpt-oss-120b", False)
            record_outcome(self.ledger, f"fam-{kind}", "heldout_gen", "gpt-oss-120b", False)
            fallback = real_router.route(
                kind, "write cases", 500, family_id=f"fam-{kind}", stage="heldout_gen", avoid=frozenset({"xai"}),
            )
            self.assertEqual((fallback.lane, fallback.model), ("cerebras", "gpt-oss-120b"), kind)
        self.ledger.park("cursor-cli", NOW + timedelta(hours=1), "usage limit")
        record_outcome(self.ledger, "fam-draft", "spec", "grok-4.7-medium", False)
        record_outcome(self.ledger, "fam-draft", "spec", "grok-4.7-medium", False)
        draft_fallback = real_router.route("draft", "spec", 500, family_id="fam-draft", stage="spec")
        self.assertEqual((draft_fallback.lane, draft_fallback.model), ("cerebras", "gpt-oss-120b"))

    def test_default_cascade_picks_cheapest_and_records_real_cost(self) -> None:
        result = self.router().route("draft", "hello", 500, family_id="f1", stage="spec")
        self.assertEqual((result.lane, result.model, result.text), (CREDIT_A, HAIKU, "fine"))
        # Batch price: 1000 x 0.05 + (200 + 100) x 0.25, per 1M.
        self.assertEqual(result.cost_usd, D("0.000125"))
        row = self.ledger.records()[0]
        self.assertEqual(row["mode"], "batch")
        self.assertEqual((row["family_id"], row["stage"], row["tokens_thinking"]), ("f1", "spec", 100))
        self.assertEqual(self.ledger.held(CREDIT_A), 0)
        self.assertEqual(self.router().route("draft", "x", 5, prefer="cerebras").lane, "cerebras")
        self.assertEqual(self.router().route("draft", "x", 5, prefer="nous").lane, CREDIT_A)
        self.assertEqual(CREDIT_CASCADE["bulk_label"][0][0].lane, CREDIT_A)

    def test_an_anthropic_familys_held_out_writer_escalates_to_gemini_flash(self) -> None:
        """Pilot 2026-12-01: heldout_gen_not_anthropic starts on Gemini 3.8 Flash and escalates with thinking headroom."""
        kind, stage = "heldout_gen_not_anthropic", "heldout_gen"
        first = self.router().route(kind, "write", 10, family_id="f1", stage=stage)
        self.assertEqual((first.lane, first.model), (CREDIT_B, "gemini-3.8-flash"))
        self.assertEqual(self.calls[-1][2], 10)
        record_outcome(self.ledger, "f1", stage, "gemini-3.8-flash", False)
        once = self.router().route(kind, "write again", 10, family_id="f1", stage=stage)
        self.assertEqual((once.model, self.calls[-1][2]), ("gemini-3.8-flash", 10))  # one failure is not enough to escalate
        record_outcome(self.ledger, "f1", stage, "gemini-3.8-flash", False)
        twice = self.router().route(kind, "write a third time", 10, family_id="f1", stage=stage)
        self.assertEqual((twice.lane, twice.model, self.calls[-1][2]), (CREDIT_B, "gemini-3.8-flash", 10 + 2048))
        no_credit_b = {k: v for k, v in FAKE.items() if k != CREDIT_B_KEY}
        # Tier 2 falls back to cursor-cli (never Anthropic) when credit-b has no key, or refuses when xai is also avoided.
        fallback = self.router(env=no_credit_b).route(kind, "no credit-b", 10, family_id="f1", stage=stage)
        self.assertEqual((fallback.lane, fallback.model), ("cursor-cli", "grok-4.7-medium"))
        with self.assertRaises(NoOpenLane) as caught:
            self.router(env=no_credit_b).route(kind, "no credit-b or xai", 10, family_id="f1", stage=stage,
                                               avoid=frozenset({"xai"}))
        self.assertEqual([(r[0], r[1]) for r in caught.exception.refused], [(CREDIT_B, "gemini-3.8-flash")])
        spec = self.router().route("draft", "spec", 10, family_id="f2", stage="spec")
        self.assertEqual(spec.model, HAIKU)

    def test_free_quota_parks_the_lane_until_it_comes_back(self) -> None:
        """A2-r1 #44 F3: a used-up free quota is not a permanent exhaustion."""
        def caller(lane, model, prompt, **kwargs):
            self.calls.append(lane.id)
            if lane.id == "cerebras":
                raise classify(lane, 429, "daily token quota exceeded", retry_after=retry[0])
            return OK

        self.caller = caller
        router = self.router(("cerebras", "gpt-oss-120b"), ("cloudflare", "@cf/openai/gpt-oss-20b"))
        for retry, until in (([None], "2026-12-02T00:00:00+00:00"), ([120.0], None)):
            self.ledger._write_state({"exhausted": {}, "holds": {}, "parked": {}})
            self.assertEqual(router.route("t", "hello", 10).lane, "cloudflare")
            state = self.ledger.state()
            expected = until or (self.clock + timedelta(seconds=120)).isoformat()
            self.assertEqual((state["exhausted"], state["parked"]["cerebras"]["until"]), ({}, expected))

    def test_a_stage_rerun_gets_its_paid_reply_back(self) -> None:
        """A2-r1 #44 F4: same family, stage and prompt gives the stored reply; a gate failure drops it."""
        router = self.router((CREDIT_A, HAIKU))
        first = router.route("t", "hello", 10, family_id="f1", stage="spec")
        again = router.route("t", "hello", 10, family_id="f1", stage="spec")
        self.assertEqual((again.text, again.cost_usd, len(self.calls), len(self.ledger.records())), (first.text, 0, 1, 1))
        router.route("t", "hello", 10, family_id="f1", stage="generator")
        router.route("t", "hello", 10)  # no family stage: never kept
        router.route("t", "hello", 10)
        self.assertEqual(len(self.calls), 4)
        record_outcome(self.ledger, "f1", "spec", HAIKU, False)
        router.route("t", "hello", 10, family_id="f1", stage="spec")
        self.assertEqual(len(self.calls), 5)

    def test_budget_stops_a_call_before_it_is_made(self) -> None:
        self.spend(CREDIT_B, "119.90")
        self.assertEqual(self.refused(self.router((CREDIT_B, LITE)), 133_400), "budget")
        self.spend(CREDIT_A, "189.99")
        self.assertEqual(self.refused(self.router((CREDIT_A, HAIKU)), 200_000), "budget")
        self.assertEqual(self.router((CREDIT_A, HAIKU), (CREDIT_B, LITE)).route("t", "x", 25_000).lane, CREDIT_B)

    def test_expired_disabled_unkeyed_and_paid_openrouter_models_are_refused(self) -> None:
        self.clock = datetime.fromisoformat("2026-12-26T14:01:00-05:00")
        self.assertEqual(self.refused(self.router((CREDIT_A, HAIKU))), "expired")
        self.assertEqual(self.refused(self.router(("nous", "any"))), "disabled")
        self.assertEqual(self.refused(self.router(("openrouter", "meta/llama-x"))), "not_free")
        self.assertEqual(self.refused(self.router((CREDIT_B, LITE), env={})), "no_key")
        self.assertEqual(self.ledger.held(CREDIT_A), 0)

    def test_credit_too_low_exhausts_on_disk_without_retry(self) -> None:
        router = self.router((CREDIT_A, HAIKU), (CREDIT_B, LITE))
        self.script = [(400, "Your credit balance is too low to access the API.")]
        with self.assertRaises(LaneExhausted) as caught:
            router.route("t", "hello", 10)
        self.assertEqual((caught.exception.lane, len(self.calls), self.waits), (CREDIT_A, 1, []))
        self.assertIn(CREDIT_A, Ledger(self.dir).state()["exhausted"])
        self.assertEqual((self.ledger.held(CREDIT_A), self.ledger.spent(CREDIT_A)), (0, 0))
        self.assertEqual(router.route("t", "hello", 10).lane, CREDIT_B)
        self.assertEqual([c[0] for c in self.calls], [CREDIT_A, CREDIT_B])

    def test_rate_limit_waits_for_retry_after_and_lane_stays_open(self) -> None:
        self.script = [(429, "slow down", 30.0)]
        self.assertEqual(self.router((CREDIT_A, HAIKU)).route("t", "hello", 10).lane, CREDIT_A)
        self.assertEqual(len(self.waits), 1)
        self.assertTrue(30 <= self.waits[0] <= 33, self.waits)
        self.assertNotIn(CREDIT_A, self.ledger.state()["exhausted"])
        self.assertEqual(len(self.ledger.records()), 1)

    def test_server_errors_retry_three_times_then_the_next_lane(self) -> None:
        self.script = [(503, "busy")] * 4
        result = self.router((CREDIT_A, HAIKU), (CREDIT_B, LITE)).route("t", "hello", 10)
        self.assertEqual([c[0] for c in self.calls], [CREDIT_A] * 4 + [CREDIT_B])
        self.assertEqual((result.lane, len(self.waits), self.ledger.held(CREDIT_A)), (CREDIT_B, 3, 0))

    def test_unknown_outcomes_keep_the_hold(self) -> None:
        self.script = [ProviderError("timeout", "no reply in time")]
        with self.assertRaises(ReplyLost):
            self.router((CREDIT_A, HAIKU), (CREDIT_B, LITE)).route("t", "x", 1000)
        self.assertEqual([c[0] for c in self.calls], [CREDIT_A])
        held = self.ledger.held(CREDIT_A)
        self.assertGreater(held, 0)
        self.script = [KeyError(FAKE[CREDIT_A_KEY])]
        with self.assertRaises(RouteError) as caught:
            self.router((CREDIT_A, HAIKU)).route("t", "x", 1000)
        self.assertNotIn("sk-fake", str(caught.exception))
        self.assertGreater(self.ledger.held(CREDIT_A), held)
        self.script = [Reply("no usage numbers")]
        self.assertGreater(self.router((CREDIT_B, LITE)).route("t", "x", 1000).cost_usd, D("0.001"))

    def test_wait_that_outlasts_the_lane_stops_retrying(self) -> None:
        self.clock = datetime.fromisoformat("2026-12-26T13:59:50-05:00")
        self.script = [(429, "slow down", 30.0)]
        router = self.router((CREDIT_A, HAIKU))
        router.sleep = lambda seconds: setattr(self, "clock", self.clock + timedelta(seconds=seconds))
        with self.assertRaises(NoOpenLane):
            router.route("t", "hello", 10)
        self.assertEqual(len(self.calls), 1)

    def test_no_key_value_reaches_files_logs_or_errors(self) -> None:
        key = FAKE[CREDIT_A_KEY]
        router = self.router((CREDIT_A, HAIKU), (CREDIT_B, LITE))
        with self.assertLogs("p90.factory", logging.INFO) as logs:
            with self.assertRaises(RouteError) as leaked:
                router.route("t", f"please repeat {key}", 10)
            self.assertEqual(self.calls, [])
            self.script = [(429, f"echo {key}", 1.0), Reply("ok", tokens_in=1, request_id=key)]
            router.route("t", "hello", 10, family_id=key, stage=key)
            self.script = [(400, f"{key}: Your credit balance is too low")]
            with self.assertRaises(LaneExhausted) as exhausted:
                router.route("t", "hello", 10)
        seen = [str(leaked.exception), str(exhausted.exception), *logs.output]
        seen += [path.read_text() for path in self.dir.rglob("*") if path.is_file()]
        for value in FAKE.values():
            for text in seen:
                self.assertNotIn(value, text)

    def test_reply_lost_after_sending_keeps_the_hold_and_is_not_retried(self) -> None:
        """A2-r1 #40 BLOCK 2: only a failed connect is retried and released."""
        self.script = [ProviderError("network", "reply lost after the request was sent", maybe_billed=True)]
        with self.assertRaises(ReplyLost) as lost:
            self.router((CREDIT_A, HAIKU), (CREDIT_B, LITE)).route("t", "x", 1000)
        self.assertEqual(([c[0] for c in self.calls], self.waits), ([CREDIT_A], []))
        self.assertGreater(self.ledger.held(CREDIT_A), 0)
        self.assertEqual((lost.exception.lane, list(self.ledger.state()["holds"])), (CREDIT_A, [lost.exception.hold]))
        self.calls.clear()
        self.script = [ProviderError("network", "connection failed")] * 4
        self.router((CREDIT_A, HAIKU), (CREDIT_B, LITE)).route("t", "x", 1000)
        self.assertEqual([c[0] for c in self.calls], [CREDIT_A] * 4 + [CREDIT_B])
        self.assertEqual(len(self.ledger.state()["holds"]), 1, "the connect failures released their hold")

    def test_usage_limit_and_long_rate_limit_park_the_lane_until_reset(self) -> None:
        """A2-r1 #40 BLOCK 3: a parked lane gets no call until its reset time, then opens again."""
        cli = self.router(("cursor-cli", "grok-4.7-medium"))
        self.script = [ProviderError("usage_limit", "usage limit reached", retry_after=7200.0)]
        with self.assertRaises(NoOpenLane) as caught:
            cli.route("t", "x", 10)
        self.assertEqual(caught.exception.earliest_reset, NOW + timedelta(hours=2))
        self.assertEqual(self.ledger.held("cursor-cli"), 0)
        self.calls.clear()
        self.assertEqual(self.refused(cli), "parked")
        row = next(r for r in lane_status(CFG, self.ledger, NOW) if r["lane"] == "cursor-cli")
        self.assertEqual((row["state"], row["parked_until"]), ("parked", NOW + timedelta(hours=2)))
        self.clock = NOW + timedelta(hours=2)
        self.assertEqual(cli.route("t", "x", 10).lane, "cursor-cli")
        self.calls.clear()
        self.script = [(429, "slow down", 3000.0)]
        self.assertEqual(self.router((CREDIT_A, HAIKU), (CREDIT_B, LITE)).route("t", "x", 10).lane, CREDIT_B)
        self.assertEqual((self.waits, self.ledger.held(CREDIT_A)), ([], 0))
        self.assertIn(CREDIT_A, self.ledger.state()["parked"])

    def test_every_lane_exhausted_or_parked_means_no_call_and_the_earliest_reset(self) -> None:
        """A2-r1 #40 BLOCK 3."""
        self.ledger.mark_exhausted(CREDIT_A, "credit balance too low")
        self.ledger.park(CREDIT_B, NOW + timedelta(hours=3), "rate limited")
        self.ledger.park("cursor-cli", NOW + timedelta(hours=1), "usage limit")
        with self.assertRaises(NoOpenLane) as caught:
            self.router((CREDIT_A, HAIKU), (CREDIT_B, LITE), ("cursor-cli", "grok-4.7-medium")).route("t", "x", 10)
        self.assertEqual(self.calls, [])
        self.assertEqual(caught.exception.earliest_reset, NOW + timedelta(hours=1))
        self.assertEqual([r[2] for r in caught.exception.refused], ["exhausted", "parked", "parked"])

    def test_cost_uses_the_price_on_the_day_the_hold_was_taken(self) -> None:
        """A2-r1 #40 LOW 11: a reply that lands after a price change is billed at the reserved price."""
        self.clock = datetime(2026, 12, 31, 23, 59, tzinfo=timezone.utc)

        def late(lane, model, prompt, **kwargs) -> Reply:
            self.clock = datetime(2027, 1, 1, 0, 1, tzinfo=timezone.utc)
            return OK

        router = self.router((CREDIT_B, "gemini-3.6-flash"))
        router.caller = late
        self.assertEqual(router.route("t", "x", 10).cost_usd, D("0.001875"))  # 1000 x 0.75 + 300 x 3.75, per 1M

    def test_reconcile_charges_a_kept_hold_with_a_logged_reason(self) -> None:
        """A2-r1 #40 LOW 12: a hold kept after a timeout is cleared by hand, never released silently."""
        self.script = [ProviderError("timeout", "no reply in time", maybe_billed=True)]
        with self.assertRaises(ReplyLost):
            self.router((CREDIT_A, HAIKU), (CREDIT_B, LITE)).route("t", "x", 1000)
        hold, held = next(iter(self.ledger.state()["holds"])), self.ledger.held(CREDIT_A)
        with mock.patch.dict(os.environ, {STATE_ENV: str(self.dir)}):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(["lanes", "reconcile"]), 0)
            self.assertIn(hold, out.getvalue())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["lanes", "reconcile", hold, "--reason", "console shows it", "--cost", "0.0002"]), 0)
        row = self.ledger.records()[-1]
        self.assertEqual((row["hold_id"], row["note"]), (hold, "reconciled: console shows it"))
        self.assertEqual((self.ledger.spent(CREDIT_A), self.ledger.held(CREDIT_A)), (D("0.0002"), 0))
        before = self.ledger.spent(CREDIT_B)
        hold, _ = self.ledger.reserve(CFG.lanes[CREDIT_B], LITE, held, now=NOW)
        self.ledger.reconcile(hold, "worker killed")  # no cost given: the worst case is charged
        self.assertEqual(self.ledger.spent(CREDIT_B), before + held)

    def test_a_lost_reply_is_never_bought_again_from_the_next_paid_lane(self) -> None:
        """A2-r2 M1: a timeout or a maybe-billed network error stops the route call on that lane."""
        for error in (ProviderError("network", "lost after send", maybe_billed=True), ProviderError("timeout", "slow")):
            with self.subTest(kind=error.kind):
                self.calls.clear()
                self.script = [error]
                with self.assertRaises(ReplyLost):
                    self.router((CREDIT_A, HAIKU), (CREDIT_B, "gemini-3.6-flash")).route("t", "y", 10)
                self.assertEqual([c[0] for c in self.calls], [CREDIT_A])
                self.assertEqual(self.ledger.spent(CREDIT_B) + self.ledger.held(CREDIT_B), 0)

    def test_reconcile_of_an_already_recorded_hold_drops_it_and_exits_zero(self) -> None:
        """A2-r2 L5: a crash orphan whose row exists is dropped with a clear message, charged once."""
        hold, _ = self.ledger.reserve(CFG.lanes[CREDIT_A], HAIKU, D("1"), now=NOW)
        with mock.patch.object(Ledger, "_write_state", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.ledger.settle(hold, mode="standard", cost_usd=D("0.5"))
        with mock.patch.dict(os.environ, {STATE_ENV: str(self.dir)}):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(["lanes", "reconcile", hold, "--reason", "crash orphan"]), 0)
        self.assertIn("already recorded", out.getvalue())
        self.assertEqual((self.ledger.spent(CREDIT_A), self.ledger.state()["holds"]), (D("0.5"), {}))
        hold, _ = self.ledger.reserve(CFG.lanes[CREDIT_A], HAIKU, D("1"), now=NOW)
        self.assertTrue(self.ledger.reconcile(hold, "console shows more", D("1.25")))  # a person may charge more

    def test_anthropic_adaptive_thinking_reserves_room_above_spec_max_tokens(self) -> None:
        # Live rate-metrics try 3: claude-sonnet-5-5 spent 9875 adaptive thinking tokens and hit 16000 + 2048 = 18048.
        # thinking_headroom() keeps the ADAPTIVE_THINKING_RESERVE floor for Anthropic credit lanes, while paid
        # non-credit Anthropic lanes are still hard-refused.
        credit_anthropic = CFG.lanes[CREDIT_A]
        headroom = thinking_headroom(credit_anthropic, Candidate(CREDIT_A, "claude-sonnet-5-5", thinking=2048, mode="batch"))
        self.assertEqual(headroom, ADAPTIVE_THINKING_RESERVE)
        self.assertGreaterEqual(SPEC_MAX_TOKENS + headroom - 9875, SPEC_MAX_TOKENS)

        router = self.router((CREDIT_A, "claude-sonnet-5-5", 2048, "batch"))
        router.route("t", "spec prompt", SPEC_MAX_TOKENS, family_id="rate-metrics", stage="spec")
        self.assertEqual(self.calls[-1], (CREDIT_A, "claude-sonnet-5-5", SPEC_MAX_TOKENS + ADAPTIVE_THINKING_RESERVE))

        sub_claude = replace(credit_anthropic, kind="subscription", budget_usd=D(0))
        bad_cfg = replace(CFG, lanes={**CFG.lanes, CREDIT_A: sub_claude})
        blocked = Router(
            bad_cfg, {"t": ((Candidate(CREDIT_A, "claude-sonnet-5-5", thinking=2048, mode="batch"),),)},
            self.ledger, env=FAKE, caller=self.caller, now=lambda: self.clock,
            sleep=self.waits.append, jitter=lambda: 0.5, batch=(self.submit, self.poll), batch_wait=0,
        )
        self.calls.clear()
        with self.assertRaises(NoOpenLane) as caught:
            blocked.route("t", "other spec prompt", SPEC_MAX_TOKENS, family_id="rate-metrics", stage="spec")
        self.assertEqual(self.calls, [], "a non-credit anthropic lane must never be called")
        self.assertEqual(caught.exception.refused[0][2], "disabled")

        # Non-thinking models keep the exact stage max_tokens cap with no extra reserve.
        self.router((CREDIT_A, HAIKU)).route("t", "spec prompt", SPEC_MAX_TOKENS)
        self.assertEqual(self.calls[-1], (CREDIT_A, HAIKU, SPEC_MAX_TOKENS))

    def test_router_propagates_truncated_flag_including_kept_replies(self) -> None:
        self.script = [Reply('{"files": {"skills/rate-metrics/manifest.json": "{', tokens_in=4542,
                             tokens_out=8173, tokens_thinking=9875, request_id="r-cut", truncated=True)]
        router = self.router((CREDIT_A, HAIKU))
        first = router.route("t", "hello", SPEC_MAX_TOKENS, family_id="rate-metrics", stage="spec")
        self.assertTrue(first.truncated)
        kept = router.route("t", "hello", SPEC_MAX_TOKENS, family_id="rate-metrics", stage="spec")
        self.assertTrue(kept.truncated)
        self.assertEqual(len(self.calls), 1)

    def test_router_enables_json_output_and_forwards_response_schema(self) -> None:
        seen: list[tuple[str, bool, dict | None]] = []

        def record_call(lane, model, prompt, **kwargs) -> Reply:
            seen.append((model, kwargs.get("json_output", False), kwargs.get("response_schema")))
            return OK

        def record_submit(lane, model, prompt, **kwargs) -> str:
            seen.append((model, kwargs.get("json_output", False), kwargs.get("response_schema")))
            return f"batch_{len(seen)}"

        schema = {"type": "OBJECT", "properties": {"files": {"type": "OBJECT"}}, "required": ["files"]}
        router = Router(
            CFG, CREDIT_CASCADE, self.ledger, env=FAKE, caller=record_call, now=lambda: self.clock,
            sleep=self.waits.append, jitter=lambda: 0.5, batch=(record_submit, self.poll), batch_wait=0,
        )
        router.route("draft", "spec prompt", 100, prefer=CREDIT_B, family_id="s0285", stage="spec",
                     response_schema=schema)
        router.smoke(CREDIT_B)
        self.assertEqual(seen, [("gemini-3.8-flash", True, schema), ("gemini-3.1-flash-lite", False, None)])

    def test_openai_lane_gets_the_response_schema_through_the_real_dispatcher(self) -> None:
        """validation_gen on OpenRouter carried no structured-output request, so long files replies broke."""
        from p90.factory import providers

        schema = {"type": "OBJECT", "properties": {"files": {"type": "OBJECT"}}, "required": ["files"]}
        model = "nvidia/nemotron-3-ultra-550b-a55b:free"
        router = Router(
            CFG, {"t": ((Candidate("openrouter", model),),)}, self.ledger, env=FAKE, caller=providers.call,
            now=lambda: self.clock, sleep=self.waits.append, jitter=lambda: 0.5, batch=(self.submit, self.poll),
            batch_wait=0,
        )
        with mock.patch("p90.factory.providers.call_openai", return_value=OK) as send:
            router.route("t", "write cases", 100, family_id="s0001", stage="validation_gen", response_schema=schema)
        send.assert_called_once()
        self.assertEqual(send.call_args.args[:2][1], model)
        self.assertEqual((send.call_args.kwargs["json_output"], send.call_args.kwargs["response_schema"]), (True, schema))

    def test_cursor_cli_timeout_falls_through_without_parking_and_keeps_maybe_billed_holds(self) -> None:
        """Cursor CLI timeout (maybe_billed=False) never parks the lane; a maybe_billed timeout still raises ReplyLost."""
        router = self.router(("cursor-cli", "grok-4.7-medium"), ("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free"))
        self.script = [ProviderError("timeout", "command timed out", maybe_billed=False)]
        first = router.route("t", "write cases", 100)
        self.assertEqual(first.lane, "openrouter")
        self.assertNotIn("cursor-cli", self.ledger.state()["parked"])
        self.assertEqual(self.ledger.held("cursor-cli"), 0)
        # Immediately usable on the next call (not parked for 3600s).
        self.calls.clear()
        second = router.route("t", "write more", 100)
        self.assertEqual(second.lane, "cursor-cli")
        # A maybe_billed=True timeout on a subscription or paid lane is NEVER silently released.
        self.script = [ProviderError("timeout", "no reply in time", maybe_billed=True)]
        with self.assertRaises(ReplyLost) as lost:
            self.router((CREDIT_A, HAIKU), (CREDIT_B, LITE)).route("t", "paid", 100)
        self.assertIn(lost.exception.hold, self.ledger.state()["holds"])

    def test_cerebras_402_parks_until_next_utc_day_and_surfaces_reason(self) -> None:
        router = self.router(("cerebras", "gpt-oss-120b"), ("cursor-cli", "grok-4.7-medium"))
        self.script = [(402, "payment required")]
        result = router.route("t", "hello", 100)
        self.assertEqual(result.lane, "cursor-cli")
        parked = self.ledger.state()["parked"]["cerebras"]
        self.assertEqual(parked["reason"], "payment required (402)")
        self.assertEqual(parked["until"], "2026-12-02T00:00:00+00:00")
        self.assertNotIn("cerebras", self.ledger.state()["exhausted"])

    def test_gemini_parse_failures_escalate_to_claude_sonnet_in_tier_2(self) -> None:
        """Live s0285: two gemini-3.8-flash parse failures in Tier 1 escalate to Tier 2 claude-sonnet-5-5."""
        record_outcome(self.ledger, "s0285", "spec", "gemini-3.8-flash", False)
        record_outcome(self.ledger, "s0285", "spec", "gemini-3.8-flash", False)
        result = self.router().route("draft", "spec s0285", SPEC_MAX_TOKENS, family_id="s0285", stage="spec")
        self.assertEqual((result.lane, result.model), (CREDIT_A, "claude-sonnet-5-5"))

if __name__ == "__main__":
    unittest.main()
