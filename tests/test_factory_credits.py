"""The credits post for the live board (A2-r1 #46 F2)."""
from __future__ import annotations

import logging
import os
import time
import unittest
from datetime import timedelta
from decimal import Decimal

from p90.factory.credits import ADMIN_ENV, URL_ENV, CreditsEmitter, credits_body
from p90.factory.ledger import Ledger
from tests.test_factory_queue import QueueHarness
from tests.test_factory_router import CFG, NOW
from tests.test_webhook import _RecordingServer

LANE_KEYS = {"id", "label", "kind", "spent_usd", "cap_usd", "expires_utc", "state", "parked_until_utc"}
FIXTURE = "fixture-admin-not-real"


class CreditsBodyCase(QueueHarness):
    def test_body_has_the_exact_shape(self) -> None:
        ledger = Ledger(self.state)
        ledger.append(lane="claude-1", model="m", mode="batch", cost_usd=Decimal("1.25"))
        ledger.park("cerebras", NOW + timedelta(hours=3), "usage limit")
        ledger.mark_exhausted("huggingface", "credit balance too low")
        body = credits_body(CFG, ledger, {"queued": 2, "running": 1, "done": 3, "failed": 0}, NOW)
        self.assertEqual(set(body), {"as_of_utc", "lanes", "queue"})
        self.assertEqual(body["as_of_utc"], "2026-12-01T00:00:00Z")
        self.assertEqual(body["queue"], {"queued": 2, "running": 1, "done": 3, "failed": 0})
        lanes = {lane["id"]: lane for lane in body["lanes"]}
        self.assertTrue(all(set(lane) == LANE_KEYS for lane in body["lanes"]))
        self.assertNotIn("nous", lanes)  # disabled
        self.assertEqual(lanes["claude-1"], {
            "id": "claude-1", "label": "Claude credits 1", "kind": "credit", "spent_usd": 1.25, "cap_usd": 190.0,
            "expires_utc": "2026-12-26T19:00:00Z", "state": "open", "parked_until_utc": None,
        })
        self.assertEqual((lanes["cerebras"]["state"], lanes["cerebras"]["parked_until_utc"]), ("parked", "2026-12-01T03:00:00Z"))
        self.assertEqual((lanes["cerebras"]["cap_usd"], lanes["cerebras"]["spent_usd"]), (None, 0.0))
        self.assertEqual(lanes["huggingface"]["state"], "exhausted")
        self.assertEqual(lanes["synthetic"]["kind"], "subscription")
        late = credits_body(CFG, ledger, {}, NOW + timedelta(days=30))
        self.assertEqual({lane["id"]: lane["state"] for lane in late["lanes"]}["claude-2"], "exhausted")  # expired
        self.assertTrue(all(lane.label for lane in CFG.lanes.values()))

    def test_default_config_credits_panel_includes_claude_credit_lanes_and_parks_cerebras_honestly(self) -> None:
        """Production lanes.toml exposes claude-1 and claude-2 alongside Gemini, OpenRouter, Cerebras, Synthetic, Cursor CLI."""
        from p90.factory.lanes import load_lanes

        real_cfg = load_lanes()
        ledger = Ledger(self.state)
        ledger.append(lane="claude-1", model="claude-haiku-5-5", mode="batch", cost_usd=Decimal("13.3078178"))
        ledger.append(lane="claude-2", model="claude-haiku-5-5", mode="batch", cost_usd=Decimal("0.0000036"))
        ledger.park("cerebras", NOW + timedelta(days=2), "payment required (402)")
        body = credits_body(real_cfg, ledger, {"queued": 84, "running": 4, "done": 0, "failed": 17}, NOW)
        ids = [lane["id"] for lane in body["lanes"]]
        self.assertEqual(ids, ["claude-1", "claude-2", "gemini-1", "openrouter", "cerebras", "synthetic", "cursor-cli"])
        by_id = {lane["id"]: lane for lane in body["lanes"]}
        self.assertEqual((by_id["claude-1"]["label"], by_id["claude-1"]["cap_usd"], by_id["claude-1"]["state"]),
                         ("Claude credits 1", 190.0, "open"))
        self.assertEqual((by_id["claude-2"]["label"], by_id["claude-2"]["cap_usd"], by_id["claude-2"]["state"]),
                         ("Claude credits 2", 190.0, "open"))
        self.assertEqual(by_id["cerebras"]["state"], "parked")
        self.assertEqual(by_id["cerebras"]["parked_until_utc"], "2026-12-03T00:00:00Z")


class CreditsEmitterCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.queue.progress = lambda event: None

    def test_posts_now_and_every_interval_with_the_admin_bearer(self) -> None:
        with _RecordingServer() as hub:
            os.environ.update({ADMIN_ENV: FIXTURE, URL_ENV: hub.url})
            emitter = CreditsEmitter(self.queue, interval=0.05)
            emitter.start()
            deadline = time.monotonic() + 5
            while len(hub.requests) < 3 and time.monotonic() < deadline:
                time.sleep(0.01)
            emitter.stop()
            count = len(hub.requests)
            time.sleep(0.2)
            self.assertEqual(len(hub.requests), count)  # stopped means stopped
        self.assertGreaterEqual(count, 3)
        first = hub.requests[0]
        self.assertEqual(first["auth"], f"Bearer {FIXTURE}")
        self.assertEqual(set(first["body"]), {"as_of_utc", "lanes", "queue"})
        self.assertEqual(first["body"]["queue"], {"queued": 0, "running": 0, "done": 0, "failed": 0})

    def test_default_interval_and_url(self) -> None:
        os.environ.pop(URL_ENV, None)
        emitter = CreditsEmitter(self.queue)
        self.assertEqual(emitter.interval, 60)
        self.assertTrue(emitter.url().endswith("/p90/api/credits"))

    def test_no_token_posts_nothing_and_a_failure_never_logs_the_token(self) -> None:
        os.environ.pop(ADMIN_ENV, None)
        self.assertFalse(CreditsEmitter(self.queue).start())
        os.environ.update({ADMIN_ENV: FIXTURE, URL_ENV: "http://127.0.0.1:9/p90/api/credits"})
        emitter = CreditsEmitter(self.queue, interval=60)
        with self.assertLogs("p90.factory", logging.WARNING) as logs:
            self.assertTrue(emitter.start())
            emitter.stop()
        self.assertIn("credits not posted", logs.output[0])
        self.assertNotIn(FIXTURE, "".join(logs.output))


class HubTokenCase(QueueHarness):
    def test_hub_tokens_are_redacted_and_never_committed(self) -> None:
        """A2-r2 upper LOW 4: the admin and webhook bearers count as secrets, like lane keys."""
        tokens = {ADMIN_ENV: "admin-bearer-0123456789", "P90_WEBHOOK_TOKEN": "hook-bearer-0123456789"}
        self.assertEqual(set(CFG.secrets(tokens)), set(tokens.values()))
        from p90.factory.queue import LeakedCredential, Queue

        queue = Queue(self.repo, self.state, cfg=CFG, env=tokens)
        queue.progress = lambda event: None
        queue.add("f1")
        for value in tokens.values():
            queue.ledger.mark_exhausted("claude-1", f"echoed {value}")
            worktree = self.state / "worktrees" / "f1"
            (worktree / "skills" / "f1").mkdir(parents=True, exist_ok=True)
            (worktree / "skills" / "f1" / "SKILL.md").write_text(value)
            with self.assertRaises(LeakedCredential):
                queue._commit(worktree, "f1", "spec", queue.row("f1")["last_commit"])
        self.assertNotIn(tokens[ADMIN_ENV], queue.ledger.state_path.read_text())


if __name__ == "__main__":
    unittest.main()
