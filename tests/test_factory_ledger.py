"""Ledger, holds, lane state and `p90 lanes status`."""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest import mock

from p90.cli import main
from p90.factory.ledger import STATE_ENV, Ledger, LedgerError, lane_status
from tests.test_factory_router import CFG, CREDIT_A, CREDIT_A_KEY, CREDIT_B

D = Decimal
NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
SRC = str(Path(__file__).resolve().parents[1] / "src")
FAKE_KEY = "sk-fake-0123456789abcdef"

WRITER = """
import sys
from datetime import datetime, timezone
from decimal import Decimal
from p90.factory.lanes import Lane
from p90.factory.ledger import Ledger
ledger = Ledger(sys.argv[1])
lane = Lane(
    id="credit-a", provider="anthropic", kind="credit", base_url="https://api.anthropic.com",
    key_env="P90_CREDIT_A_KEY", models=("claude-haiku-5-5",), budget_usd=Decimal("190.00"), enabled=True,
)
granted = 0
for _ in range(40):
    ledger.append(lane=sys.argv[2], model="m", mode="standard", cost_usd=Decimal("0.25"))
    hold, _refused = ledger.reserve(lane, "claude-haiku-5-5", Decimal("10"), now=datetime(2026, 12, 1, tzinfo=timezone.utc))
    granted += bool(hold)
print(granted)
"""


class LedgerCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.cfg = CFG
        self.ledger = Ledger(self.dir)

    def test_reserve_refuses_non_credit_anthropic_lane(self) -> None:
        sub_claude = replace(self.cfg.lanes[CREDIT_A], kind="subscription", budget_usd=D(0))
        hold, why = self.ledger.reserve(sub_claude, "claude-haiku-5-5", D("0.01"), now=NOW)
        self.assertEqual((hold, why), (None, ("disabled", "provider 'anthropic' is restricted to prepaid credit lanes")))

    def add(self, lane: str, usd: str) -> None:
        self.ledger.append(lane=lane, model="m", mode="standard", cost_usd=D(usd))

    def reserve(self, lane: str, model: str, usd: str, now=NOW):
        return self.ledger.reserve(self.cfg.lanes[lane], model, D(usd), now=now)

    def status(self, lane: str) -> dict:
        return next(r for r in lane_status(self.cfg, self.ledger, NOW) if r["lane"] == lane)

    def test_two_processes_write_at_once(self) -> None:
        env = {**os.environ, "PYTHONPATH": SRC}
        procs = [
            subprocess.Popen([sys.executable, "-c", WRITER, str(self.dir), name], env=env, stdout=subprocess.PIPE)
            for name in ("alpha", "beta")
        ]
        granted = sum(int(p.communicate(timeout=60)[0]) for p in procs)
        self.assertEqual([p.returncode for p in procs], [0, 0])
        self.assertEqual(len(self.ledger.records()), 80)
        self.assertEqual((self.ledger.spent("alpha"), self.ledger.spent("beta")), (D("10"), D("10")))
        # 190 / 10: without a shared lock the two processes would both take the last slots.
        self.assertEqual(granted, 19)
        self.assertEqual(self.ledger.held(CREDIT_A), D("190"))

    def test_holds_count_against_the_budget_of_one_lane_only(self) -> None:
        self.add(CREDIT_A, "189.95")
        self.assertEqual(self.reserve(CREDIT_A, "claude-haiku-5-5", "0.10")[1][0], "budget")
        self.assertIsNotNone(self.reserve(CREDIT_B, "gemini-3.1-flash-lite", "0.10")[0])
        hold, _ = self.reserve(CREDIT_A, "claude-haiku-5-5", "0.04")
        self.assertEqual(self.reserve(CREDIT_A, "claude-haiku-5-5", "0.04")[1][0], "budget")
        self.ledger.release(hold)
        hold, _ = self.reserve(CREDIT_A, "claude-haiku-5-5", "0.04")
        self.ledger.settle(hold, lane=CREDIT_A, model="claude-haiku-5-5", mode="standard", cost_usd=D("0.01"))
        self.assertEqual((self.ledger.spent(CREDIT_A), self.ledger.held(CREDIT_A)), (D("189.96"), 0))
        self.assertEqual(self.status(CREDIT_A)["remaining"], D("0.04"))
        self.assertEqual(self.status(CREDIT_B)["spent"], 0)

    def test_exhaustion_is_on_disk_and_final(self) -> None:
        self.ledger.mark_exhausted(CREDIT_A, "credit balance too low")
        self.assertEqual(Ledger(self.dir).state()["exhausted"][CREDIT_A]["reason"], "credit balance too low")
        self.assertEqual(self.reserve(CREDIT_A, "claude-haiku-5-5", "0")[1][0], "exhausted")
        self.assertEqual(self.status(CREDIT_A)["state"], "exhausted")
        self.assertEqual(self.status(CREDIT_B)["state"], "open")
        self.assertEqual(self.status("nous")["state"], "disabled")
        self.add(CREDIT_B, "120")
        self.assertEqual(self.status(CREDIT_B)["state"], "exhausted")

    def test_damaged_files_stop_spending(self) -> None:
        self.add(CREDIT_A, "1")
        with open(self.ledger.path, "a") as handle:
            handle.write('{"lane": "credit-a", "cost_')
        with self.assertRaises(LedgerError):
            self.reserve(CREDIT_A, "claude-haiku-5-5", "0")
        with self.assertRaises(ValueError):
            self.add(CREDIT_A, "-1")

    def test_redaction_covers_escaped_secrets_and_spares_our_own_fields(self) -> None:
        tricky = 'pa"ss\\word-123456'
        ledger = Ledger(self.dir, secrets=("", "credit", "claude", tricky), cfg=self.cfg)
        ledger.append(lane=CREDIT_A, model="claude-haiku-5-5", mode="standard", cost_usd=D("1"), request_id=tricky, stage="claude")
        ledger.mark_exhausted(CREDIT_A, f"echoed {tricky}")
        row = ledger.records()[0]
        self.assertEqual((row["lane"], row["model"]), (CREDIT_A, "claude-haiku-5-5"))
        self.assertEqual((row["request_id"], row["stage"]), ("[REDACTED]", "[REDACTED]"))
        self.assertEqual(ledger.state()["exhausted"][CREDIT_A]["reason"], "echoed [REDACTED]")

    def test_bad_amounts_and_hand_damaged_values_stop_spending(self) -> None:
        for bad in ("-50", "NaN", "Infinity"):
            with self.assertRaises(ValueError, msg=bad):
                self.reserve(CREDIT_A, "claude-haiku-5-5", bad)
        self.assertEqual(self.ledger.held(CREDIT_A), 0)
        with self.assertRaises(ValueError):
            self.add("", "0")
        for line in (b"\xff\n", b'{"lane": "credit-a", "cost_usd": Infinity}\n', b'{"lane": ["credit-a"], "cost_usd": 1}\n'):
            self.ledger.path.write_bytes(line)
            with self.assertRaises(LedgerError, msg=line):
                self.ledger.spent(CREDIT_A)
        for state in (
            "{}", "null", '{"exhausted": [], "holds": {}}', '{"exhausted": {"credit-a": {}}, "holds": {}}',
            '{"exhausted": {}, "holds": {"a": {"lane": "credit-a", "usd": "-5"}}}',
        ):
            self.ledger.state_path.write_text(state)
            with self.assertRaises(LedgerError, msg=state):
                self.ledger.state()

    def test_status_command_and_files_never_hold_a_key(self) -> None:
        env = {CREDIT_A_KEY: FAKE_KEY, STATE_ENV: str(self.dir)}
        with mock.patch.dict(os.environ, env), mock.patch("p90.factory.lanes.load_lanes", return_value=self.cfg):
            ledger = Ledger(secrets=self.cfg.secrets(os.environ))
            self.assertEqual(ledger.directory, self.dir)
            ledger.append(lane=CREDIT_A, model="m", mode="standard", cost_usd=D("1.5"), request_id=FAKE_KEY)
            ledger.mark_exhausted(CREDIT_A, f"echoed {FAKE_KEY}")
            ledger.reserve(self.cfg.lanes[CREDIT_B], "gemini-3.1-flash-lite", D("0.1"), now=NOW, family_id=FAKE_KEY)
            for flags in ([], ["--json"]):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(main(["lanes", "status", *flags]), 0)
                self.assertIn(CREDIT_A, out.getvalue())
                self.assertNotIn(FAKE_KEY, out.getvalue())
        for path in self.dir.iterdir():
            self.assertNotIn(FAKE_KEY, path.read_text(), path.name)
        rows = json.loads(out.getvalue())
        self.assertEqual(rows[0]["spent"], "1.5")

    def test_settle_is_once_per_hold_and_survives_a_crash(self) -> None:
        """A2-r1 H1: a second settle, or a crash between the row and the state write, counts once."""
        rec = {"lane": CREDIT_A, "model": "claude-haiku-5-5", "mode": "standard", "cost_usd": D("0.75")}
        hold, _ = self.reserve(CREDIT_A, "claude-haiku-5-5", "1.00")
        self.ledger.settle(hold, **rec)
        self.ledger.settle(hold, **rec)
        self.assertEqual((self.ledger.spent(CREDIT_A), self.ledger.held(CREDIT_A)), (D("0.75"), 0))
        self.assertEqual(self.ledger.records()[0]["hold_id"], hold)
        with self.assertRaises(LedgerError):
            self.ledger.settle("no-such-hold", **rec)
        hold, _ = self.reserve(CREDIT_A, "claude-haiku-5-5", "1.00")
        with mock.patch.object(self.ledger, "_write_state", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            self.ledger.settle(hold, **rec)
        self.assertIn(hold, self.ledger.state()["holds"])
        self.assertEqual((self.ledger.spent(CREDIT_A), self.ledger.held(CREDIT_A)), (D("1.50"), 0))
        self.ledger.settle(hold, **rec)  # the rerun after the crash only drops the hold
        self.assertEqual(self.ledger.spent(CREDIT_A), D("1.50"))
        self.assertNotIn(hold, self.ledger.state()["holds"])

    def test_settle_charges_the_lane_and_model_of_the_hold(self) -> None:
        """A2-r1 H2: a settle naming another lane cannot free the held one."""
        self.add(CREDIT_A, "189")
        hold, _ = self.reserve(CREDIT_A, "claude-sonnet-5-5", "1.00")
        with self.assertRaises(ValueError):
            self.ledger.settle(hold, lane=CREDIT_B, model="claude-sonnet-5-5", mode="standard", cost_usd=D("0.9"))
        with self.assertRaises(ValueError):
            self.ledger.settle(hold, lane=CREDIT_A, model="claude-haiku-5-5", mode="standard", cost_usd=D("0.9"))
        self.assertEqual((self.ledger.held(CREDIT_A), self.ledger.spent(CREDIT_B)), (D("1.00"), 0))
        self.ledger.settle(hold, mode="standard", cost_usd=D("0.9"))
        row = self.ledger.records()[-1]
        self.assertEqual((row["lane"], row["model"]), (CREDIT_A, "claude-sonnet-5-5"))
        self.assertEqual(self.ledger.spent(CREDIT_A), D("189.9"))

    def test_status_redacts_stored_reasons_without_being_told_the_keys(self) -> None:
        """A2-r1 H3: a key already on disk is not printed, and a default Ledger redacts configured and leftover keys."""
        Ledger(self.dir, secrets=()).mark_exhausted("openrouter", f"400: credit balance is too low (key {FAKE_KEY})")
        with mock.patch.dict(os.environ, {"P90_GEMINI_1_KEY": FAKE_KEY, STATE_ENV: str(self.dir)}):
            for flags in ([], ["--json"]):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    main(["lanes", "status", *flags])
                self.assertNotIn(FAKE_KEY, out.getvalue())
                self.assertIn("[REDACTED]", out.getvalue())
            Ledger(self.dir).append(lane="openrouter", model="m", mode="standard", cost_usd=D("1"), request_id=FAKE_KEY)
        self.assertNotIn(FAKE_KEY, self.ledger.path.read_text())

    def test_annotate_hold_cannot_rewrite_own_fields_or_smuggle_a_key(self) -> None:
        """A2-r1 H4: own fields are refused, lists are redacted, and model is spared only when configured."""
        ledger = Ledger(self.dir, secrets=(FAKE_KEY,))
        hold, _ = ledger.reserve(self.cfg.lanes[CREDIT_A], "claude-haiku-5-5", D("5"), now=NOW, family_id=FAKE_KEY)
        for field in ("usd", "model", "lane", "mode", "ts"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                ledger.annotate_hold(hold, **{field: "0"})
        ledger.annotate_hold(hold, note=[FAKE_KEY, {"deep": (FAKE_KEY,)}])
        self.assertEqual(ledger.held(CREDIT_A), D("5"))
        ledger.append(lane=CREDIT_A, model=FAKE_KEY, mode="standard", cost_usd=D("0"))
        for path in (ledger.state_path, ledger.path):
            self.assertNotIn(FAKE_KEY, path.read_text(), path.name)
        self.assertEqual(ledger.state()["holds"][hold]["model"], "claude-haiku-5-5")

    def test_settle_refuses_a_cost_above_its_hold(self) -> None:
        """A2-r2 L1: a settle above the hold could pass the lane's stop, so it is refused and the hold stays."""
        self.add(CREDIT_A, "189")
        hold, _ = self.reserve(CREDIT_A, "claude-haiku-5-5", "0.9")
        with self.assertRaises(ValueError):
            self.ledger.settle(hold, mode="standard", cost_usd=D("5.00"))
        self.assertEqual((self.ledger.spent(CREDIT_A), self.ledger.held(CREDIT_A)), (D("189"), D("0.9")))
        self.assertTrue(self.ledger.settle(hold, mode="standard", cost_usd=D("0.9")))
        self.assertEqual(self.ledger.spent(CREDIT_A), D("189.9"))
        hold, _ = self.reserve(CREDIT_A, "claude-haiku-5-5", "0.05")
        self.assertTrue(self.ledger.settle(hold, mode="standard", cost_usd=D("0.07"), over_hold=True))  # by hand

    def test_reserve_meta_cannot_name_own_fields_and_keys_are_redacted(self) -> None:
        """A2-r2 L4: a hold_id meta value is not written raw, and a key used as a dict key is redacted."""
        ledger = Ledger(self.dir, secrets=(FAKE_KEY,))
        for field in ("hold_id", "usd", "lane", "model", "pid"):
            with self.subTest(field=field), self.assertRaises((ValueError, TypeError)):
                ledger.reserve(self.cfg.lanes[CREDIT_A], "claude-haiku-5-5", D("1"), now=NOW, **{field: FAKE_KEY})
        self.assertEqual(ledger.state()["holds"], {})
        hold, _ = ledger.reserve(self.cfg.lanes[CREDIT_A], "claude-haiku-5-5", D("1"), now=NOW)
        ledger.annotate_hold(hold, **{FAKE_KEY: "x"}, note={FAKE_KEY: [FAKE_KEY]})
        ledger.append(lane=CREDIT_A, model="m", mode="standard", cost_usd=D("0"))
        self.assertNotIn(FAKE_KEY, ledger.state_path.read_text())
        self.assertIn("[REDACTED]", ledger.state_path.read_text())

    def test_daemons_reconciling_the_same_orphan_charge_it_once_and_none_crashes(self) -> None:
        """Daemons started together read the same dead-process hold; the one that loses the race skips it."""
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait()
        hold, _ = self.reserve(CREDIT_A, "claude-haiku-5-5", "0.4")
        self.ledger.annotate_hold(hold, pid=child.pid)
        other, real = Ledger(self.dir), self.ledger.reconcile

        def raced(hold_id, reason, cost_usd=None):
            self.assertEqual(other.reconcile_orphans(), [hold])  # the other daemon settles it first
            return real(hold_id, reason, cost_usd)

        with mock.patch.object(self.ledger, "reconcile", side_effect=raced):
            self.assertEqual(self.ledger.reconcile_orphans(), [])
        self.assertEqual([r["hold_id"] for r in self.ledger.records()], [hold])
        self.assertEqual((self.ledger.state()["holds"], self.ledger.spent(CREDIT_A)), ({}, D("0.4")))

    def test_an_orphan_settled_by_another_daemon_inside_reconcile_is_not_reported_as_charged(self) -> None:
        """Review F1: the other daemon settles after reconcile reads the hold, before settle takes the lock."""
        child = subprocess.Popen([sys.executable, "-c", "pass"])
        child.wait()
        hold, _ = self.reserve(CREDIT_A, "claude-haiku-5-5", "0.4")
        self.ledger.annotate_hold(hold, pid=child.pid)
        other, real = Ledger(self.dir), self.ledger.settle

        def raced(hold_id, **record):
            self.assertEqual(other.reconcile_orphans(), [hold])
            return real(hold_id, **record)

        with mock.patch.object(self.ledger, "settle", side_effect=raced):
            self.assertEqual(self.ledger.reconcile_orphans(), [])
        self.assertEqual([r["hold_id"] for r in self.ledger.records()], [hold])
        self.assertEqual((self.ledger.state()["holds"], self.ledger.spent(CREDIT_A)), ({}, D("0.4")))

    def test_reserve_refuses_a_clock_without_a_timezone(self) -> None:
        """A2-r1 H9."""
        with self.assertRaises(ValueError):
            self.reserve(CREDIT_B, "gemini-3.8-flash", "0.1", now=datetime(2027, 1, 2, 12))


if __name__ == "__main__":
    unittest.main()
