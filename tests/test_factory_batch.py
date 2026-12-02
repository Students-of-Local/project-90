"""Batch routing: half price, collected later, never submitted twice or elsewhere."""
from __future__ import annotations

import tempfile
import threading
import unittest
import unittest.mock
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from p90.factory.lanes import ConfigError
from p90.factory.ledger import Ledger
from p90.factory.providers import ProviderError
from p90.factory import sdk_providers
from p90.factory.router import BatchCollected, BatchPending, LaneExhausted, RouteError, Router, load_cascade
from tests.test_factory_router import CFG, FAKE, OK, RouterHarness

HAIKU, SONNET, LITE = "claude-haiku-5-5", "claude-sonnet-5-5", "gemini-3.1-flash-lite"


class BatchCase(RouterHarness):
    def setUp(self) -> None:
        super().setUp()
        self.submitted: list = []
        self.submit_errors: list = []
        self.polls: list = []

    def submit(self, lane, model, prompt, **kwargs) -> str:
        self.submitted.append(lane.id)
        if self.submit_errors:
            raise self.submit_errors.pop(0)
        return f"batch_{len(self.submitted)}"

    def poll(self, lane, batch_id, custom_id, **kwargs):
        step = self.polls.pop(0) if self.polls else None
        if isinstance(step, ProviderError):
            raise step
        return step

    def route(self, prefer=None, wait=0, env=FAKE, ledger=None):
        router = self.router(env=env)
        router.ledger = ledger or router.ledger
        router.batch_wait = wait
        router.sleep = lambda seconds: setattr(self, "clock", self.clock + timedelta(seconds=seconds))
        return router.route("draft", "hello", 500, prefer, family_id="f1", stage="spec")

    def holds(self) -> list[tuple[str, str | None]]:
        return [(h["lane"], h.get("batch_id")) for h in self.ledger.state()["holds"].values()]

    def test_batch_is_costed_at_half_price(self) -> None:
        self.polls = [None, OK]
        self.assertEqual(self.route(wait=60).cost_usd, Decimal("0.000125"))
        row = self.ledger.records()[0]
        self.assertEqual((row["mode"], row["batch_id"]), ("batch", "batch_1"))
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

    def test_submit_that_may_have_landed_is_never_retried_or_released(self) -> None:
        """A2-r1 #42 BLOCK 1 and 5: network, server and timeout failures on submit all stay pending."""
        for error in (
            ProviderError("network", "connection failed"),
            ProviderError("server", "server error (503)"),
            ProviderError("timeout", "no reply in time", maybe_billed=True),
        ):
            with self.subTest(kind=error.kind):
                self.setUp()
                self.submit_errors = [error]
                with self.assertRaises(BatchPending) as pending:
                    self.route()
                self.assertEqual((pending.exception.batch_id, self.submitted), ("", ["claude-1"]))
                self.assertEqual(self.holds(), [("claude-1", None)])
                with self.assertRaises(BatchPending):
                    self.route()  # a rerun neither resubmits nor moves to claude-2
                self.assertEqual((self.submitted, self.holds()), (["claude-1"], [("claude-1", None)]))

    def test_submit_the_provider_refused_is_released_and_moves_on(self) -> None:
        self.submit_errors = [ProviderError("client", "request refused (400)", status=400)]
        self.polls = [OK]
        self.assertEqual(self.route().lane, "claude-2")
        self.assertEqual((self.submitted, self.ledger.held("claude-1")), (["claude-1", "claude-2"], 0))
        self.setUp()
        self.submit_errors = [ProviderError("exhausted", "credit balance too low")]
        with self.assertRaises(LaneExhausted):
            self.route()
        self.assertEqual(self.holds(), [])

    def test_two_collectors_settle_one_batch_once(self) -> None:
        """A2-r1 #42 BLOCK 6."""
        with self.assertRaises(BatchPending):
            self.route()
        other = Ledger(self.dir, secrets=CFG.secrets(FAKE))

        def collect_inside(lane, batch_id, custom_id, **kwargs):
            if not self.polls:
                self.polls.append("done")
                self.assertEqual(self.route(ledger=other).lane, "claude-1")  # the other worker
            return OK

        self.poll = collect_inside
        self.assertEqual(self.route().lane, "claude-1")
        rows = self.ledger.records()
        self.assertEqual((len(rows), rows[0]["batch_id"], self.submitted), (1, "batch_1", ["claude-1"]))

    def test_pending_batch_is_collected_even_when_its_lane_is_now_refused(self) -> None:
        """A2-r1 #42 BLOCK 7: no key, expiry or an exhausted mark never sends the request elsewhere."""
        with self.assertRaises(BatchPending):
            self.route()
        no_key = {k: v for k, v in FAKE.items() if k != "P90_CLAUDE_1_KEY"}
        with self.assertRaises(BatchPending):
            self.route(env=no_key)
        self.ledger.mark_exhausted("claude-1", "credit balance too low")
        self.clock = self.clock + timedelta(days=40)  # past the claude lanes' expiry
        self.polls = [OK]
        result = self.route()
        self.assertEqual((result.lane, self.submitted, self.ledger.held("claude-1")), ("claude-1", ["claude-1"], 0))

    def test_poll_404_releases_and_401_is_its_own_error(self) -> None:
        """A2-r1 #42 LOW 9."""
        with self.assertRaises(BatchPending):
            self.route()
        self.polls = [ProviderError("client", "request refused (401)", status=401)]
        with self.assertRaises(RouteError) as refused:
            self.route()
        self.assertNotIsInstance(refused.exception, BatchPending)
        self.assertIn("refused the key", str(refused.exception))
        self.assertGreater(self.ledger.held("claude-1"), 0)
        self.polls = [ProviderError("client", "request refused (404)", status=404), OK]
        self.assertEqual(self.route().lane, "claude-2")
        self.assertEqual(self.ledger.held("claude-1"), 0)

    def test_two_concurrent_routes_of_one_request_submit_once(self) -> None:
        """A2-r2 HIGH 2: both workers miss each other's hold on the lock-free lookup; reserve still
        makes one hold, so there is one submit and one batch."""
        gate = threading.Barrier(2, timeout=10)
        lookup = Router._pending_hold

        def stale_lookup(router, key):
            found = lookup(router, key)
            gate.wait()  # both lookups finish before either worker reserves
            return found

        outcomes: list = []

        def worker() -> None:
            ledger = Ledger(self.dir, secrets=CFG.secrets(FAKE))  # a separate lock handle per worker
            try:
                outcomes.append(self.route(ledger=ledger))
            except RouteError as error:
                outcomes.append(error)

        with unittest.mock.patch.object(Router, "_pending_hold", stale_lookup):
            threads = [threading.Thread(target=worker) for _ in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(30)
        self.assertEqual(self.submitted, ["claude-1"])
        self.assertEqual(self.holds(), [("claude-1", "batch_1")])
        self.assertEqual([type(o) for o in outcomes], [BatchPending, BatchPending])

    def test_a_batch_settled_by_another_worker_is_not_a_key_error(self) -> None:
        """A2-r2 LOW 5."""
        with self.assertRaises(BatchPending):
            self.route()
        router = self.router()
        hold = next(iter(self.ledger.state()["holds"]))
        self.ledger.settle(hold, mode="batch", cost_usd=Decimal("0"), batch_id="batch_1")
        with self.assertRaises(BatchCollected):
            router.collect(hold, [])

    def test_a_batch_collected_after_our_lookup_returns_the_kept_reply(self) -> None:
        """A2-r2 LOW 5: the other worker stored the reply, so this one returns it and buys nothing."""
        with self.assertRaises(BatchPending):
            self.route()
        lookup = Router._pending_hold

        def lookup_then_lose_the_race(router, key):
            found = lookup(router, key)
            if found and router.ledger is self.ledger:
                self.polls = [OK]
                self.route(ledger=Ledger(self.dir, secrets=CFG.secrets(FAKE)))  # the other worker
            return found

        with unittest.mock.patch.object(Router, "_pending_hold", lookup_then_lose_the_race):
            result = self.route()
        self.assertEqual((result.text, result.cost_usd), (OK.text, Decimal(0)))
        self.assertEqual((self.submitted, len(self.ledger.records()), self.holds()), (["claude-1"], 1, []))

    def test_a_billing_stop_while_polling_keeps_the_hold(self) -> None:
        """A2-r2 LOW 6: the batch may still bill, so it is neither released nor sent elsewhere."""
        with self.assertRaises(BatchPending):
            self.route()
        self.polls = [ProviderError("exhausted", "billing account disabled", status=403)]
        with self.assertRaises(BatchPending):
            self.route()
        self.assertEqual((self.submitted, self.holds()), (["claude-1"], [("claude-1", "batch_1")]))
        self.assertNotIn("claude-1", self.ledger.state()["exhausted"])
        self.polls = [OK]
        self.assertEqual(self.route().lane, "claude-1")
        self.assertEqual((self.holds(), len(self.ledger.records())), ([], 1))

    def test_settled_lane_order(self) -> None:
        """Expiring Claude credit batches first, then Gemini credit batches, cursor-cli, free lanes, and Synthetic."""
        cascade = load_cascade(CFG)
        tail = [
            ("cursor-cli", "grok-4.7-medium", "standard"),
            ("cerebras", "gpt-oss-120b", "standard"), ("cloudflare", "@cf/openai/gpt-oss-20b", "standard"),
            ("openrouter", "google/gemma-4-26b-a4b-it:free", "standard"),
            ("openrouter", "nvidia/nemotron-3-ultra-550b-a55b:free", "standard"),
            ("openrouter", "baidu/ernie-5.5-flash-preview:free", "standard"),
            ("huggingface", "meta-llama/Llama-3.2-3B-Instruct", "standard"),
            ("synthetic", "hf:zai-org/GLM-4.7-Flash", "standard"),
        ]
        self.assertEqual([[(c.lane, c.model, c.mode) for c in tier] for tier in cascade["draft"]], [
            [("claude-1", "claude-haiku-5-5", "batch"), ("claude-2", "claude-haiku-5-5", "batch"),
             ("gemini-1", "gemini-3.8-flash", "batch"), *tail],
            [("claude-1", "claude-sonnet-5-5", "batch"), ("claude-2", "claude-sonnet-5-5", "batch"),
             ("gemini-1", "gemini-3.8-flash", "batch"), ("cursor-cli", "grok-4.7-medium", "standard")],
        ])
        self.assertEqual([c.thinking for c in cascade["draft"][1][:3]], [2048, 2048, 2048])
        self.assertEqual([[(c.lane, c.model, c.mode) for c in tier] for tier in cascade["bulk_label"]], [
            [("claude-1", "claude-haiku-5-5", "batch"), ("claude-2", "claude-haiku-5-5", "batch"),
             ("gemini-1", LITE, "batch"), *tail],
        ])

    def test_only_claude_and_gemini_take_batch_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cascade.toml"
            path.write_text('[kinds.t]\ntiers = [[{ lane = "gemini-1", model = "m", mode = "batch" }]]\n')
            self.assertEqual(load_cascade(CFG, path)["t"][0][0].mode, "batch")
            path.write_text('[kinds.t]\ntiers = [[{ lane = "cerebras", model = "m", mode = "batch" }]]\n')
            with self.assertRaises(ConfigError):
                load_cascade(CFG, path)
        router = Router(CFG, {}, env=FAKE)
        self.assertEqual((router.submit, router.poll), (sdk_providers.submit_batch, sdk_providers.poll_batch))


if __name__ == "__main__":
    unittest.main()
