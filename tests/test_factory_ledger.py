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
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest import mock

from p90.cli import main
from p90.factory.lanes import load_lanes
from p90.factory.ledger import STATE_ENV, Ledger, LedgerError, lane_status

D = Decimal
NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
SRC = str(Path(__file__).resolve().parents[1] / "src")
FAKE_KEY = "sk-fake-0123456789abcdef"

WRITER = """
import sys
from datetime import datetime, timezone
from decimal import Decimal
from p90.factory.lanes import load_lanes
from p90.factory.ledger import Ledger
ledger = Ledger(sys.argv[1])
lane = load_lanes().lanes["claude-1"]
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
        self.cfg = load_lanes()
        self.ledger = Ledger(self.dir)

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
        self.assertEqual(self.ledger.held("claude-1"), D("190"))

    def test_holds_count_against_the_budget_of_one_lane_only(self) -> None:
        self.add("claude-2", "189.95")
        self.assertEqual(self.reserve("claude-2", "claude-haiku-5-5", "0.10")[1][0], "budget")
        self.assertIsNotNone(self.reserve("claude-1", "claude-haiku-5-5", "0.10")[0])
        hold, _ = self.reserve("claude-2", "claude-haiku-5-5", "0.04")
        self.assertEqual(self.reserve("claude-2", "claude-haiku-5-5", "0.04")[1][0], "budget")
        self.ledger.release(hold)
        hold, _ = self.reserve("claude-2", "claude-haiku-5-5", "0.04")
        self.ledger.settle(hold, lane="claude-2", model="claude-haiku-5-5", mode="standard", cost_usd=D("0.01"))
        self.assertEqual((self.ledger.spent("claude-2"), self.ledger.held("claude-2")), (D("189.96"), 0))
        self.assertEqual(self.status("claude-2")["remaining"], D("0.04"))
        self.assertEqual(self.status("claude-1")["spent"], 0)

    def test_exhaustion_is_on_disk_and_final(self) -> None:
        self.ledger.mark_exhausted("claude-1", "credit balance too low")
        self.assertEqual(Ledger(self.dir).state()["exhausted"]["claude-1"]["reason"], "credit balance too low")
        self.assertEqual(self.reserve("claude-1", "claude-haiku-5-5", "0")[1][0], "exhausted")
        self.assertEqual(self.status("claude-1")["state"], "exhausted")
        self.assertEqual(self.status("claude-2")["state"], "open")
        self.assertEqual(self.status("nous")["state"], "disabled")
        self.add("gemini-1", "120")
        self.assertEqual(self.status("gemini-1")["state"], "exhausted")

    def test_damaged_files_stop_spending(self) -> None:
        self.add("claude-1", "1")
        with open(self.ledger.path, "a") as handle:
            handle.write('{"lane": "claude-1", "cost_')
        with self.assertRaises(LedgerError):
            self.reserve("claude-1", "claude-haiku-5-5", "0")
        with self.assertRaises(ValueError):
            self.add("claude-1", "-1")

    def test_redaction_covers_escaped_secrets_and_spares_our_own_fields(self) -> None:
        tricky = 'pa"ss\\word-123456'
        ledger = Ledger(self.dir, secrets=("", "claude", tricky))
        ledger.append(lane="claude-1", model="claude-haiku-5-5", mode="standard", cost_usd=D("1"), request_id=tricky, stage="claude")
        ledger.mark_exhausted("claude-1", f"echoed {tricky}")
        row = ledger.records()[0]
        self.assertEqual((row["lane"], row["model"]), ("claude-1", "claude-haiku-5-5"))
        self.assertEqual((row["request_id"], row["stage"]), ("[REDACTED]", "[REDACTED]"))
        self.assertEqual(ledger.state()["exhausted"]["claude-1"]["reason"], "echoed [REDACTED]")

    def test_bad_amounts_and_hand_damaged_values_stop_spending(self) -> None:
        for bad in ("-50", "NaN", "Infinity"):
            with self.assertRaises(ValueError, msg=bad):
                self.reserve("claude-1", "claude-haiku-5-5", bad)
        self.assertEqual(self.ledger.held("claude-1"), 0)
        with self.assertRaises(ValueError):
            self.add("", "0")
        for line in (b"\xff\n", b'{"lane": "claude-1", "cost_usd": Infinity}\n', b'{"lane": ["claude-1"], "cost_usd": 1}\n'):
            self.ledger.path.write_bytes(line)
            with self.assertRaises(LedgerError, msg=line):
                self.ledger.spent("claude-1")
        for state in (
            "{}", "null", '{"exhausted": [], "holds": {}}', '{"exhausted": {"claude-1": {}}, "holds": {}}',
            '{"exhausted": {}, "holds": {"a": {"lane": "claude-1", "usd": "-5"}}}',
        ):
            self.ledger.state_path.write_text(state)
            with self.assertRaises(LedgerError, msg=state):
                self.ledger.state()

    def test_status_command_and_files_never_hold_a_key(self) -> None:
        env = {"P90_CLAUDE_1_KEY": FAKE_KEY, STATE_ENV: str(self.dir)}
        with mock.patch.dict(os.environ, env):
            ledger = Ledger(secrets=self.cfg.secrets(os.environ))
            self.assertEqual(ledger.directory, self.dir)
            ledger.append(lane="claude-1", model="m", mode="standard", cost_usd=D("1.5"), request_id=FAKE_KEY)
            ledger.mark_exhausted("claude-1", f"echoed {FAKE_KEY}")
            ledger.reserve(self.cfg.lanes["claude-2"], "claude-haiku-5-5", D("0.1"), now=NOW, family_id=FAKE_KEY)
            for flags in ([], ["--json"]):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(main(["lanes", "status", *flags]), 0)
                self.assertIn("claude-1", out.getvalue())
                self.assertNotIn(FAKE_KEY, out.getvalue())
        for path in self.dir.iterdir():
            self.assertNotIn(FAKE_KEY, path.read_text(), path.name)
        rows = json.loads(out.getvalue())
        self.assertEqual(rows[0]["spent"], "1.5")


if __name__ == "__main__":
    unittest.main()
