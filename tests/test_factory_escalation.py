"""Escalation, outcome rows, the cost report and the smoke command."""
from __future__ import annotations

import contextlib
import io
import os
import unittest
from decimal import Decimal
from unittest import mock

from p90.cli import main
from p90.factory.ledger import STATE_ENV, LedgerError
from p90.factory.outcomes import outcomes, record_outcome, report
from p90.factory.router import NoOpenLane, RouteError, load_cascade
from tests.test_factory_router import CFG, FAKE, HAIKU, LITE, RouterHarness

D = Decimal
FLASH = "gemini-3.8-flash"


class EscalationCase(RouterHarness):
    def draft(self, family: str = "f1") -> str:
        return self.router().route("draft", "hello", 10, family_id=family, stage="spec").model

    def gate_fail(self, model: str, family: str = "f1", stage: str = "spec") -> None:
        record_outcome(self.ledger, family, stage, model, False)

    def test_escalates_only_after_two_failures_on_the_same_family_stage(self) -> None:
        self.gate_fail(FLASH)
        self.gate_fail(FLASH, family="other")
        self.gate_fail(FLASH, stage="generator")
        record_outcome(self.ledger, "f1", "spec", FLASH, True)
        self.assertEqual((self.draft(), self.calls[-1][2]), (FLASH, 10))
        self.gate_fail("gpt-oss-120b")  # any model of the cheaper tier counts
        self.assertEqual((self.draft(), self.calls[-1][2]), (FLASH, 10 + 2048))
        self.assertEqual((self.draft("fresh"), self.calls[-1][2]), (FLASH, 10))

    def test_closed_lanes_never_escalate(self) -> None:
        """A2-r1 #41 LOW 14: one real failure plus repeated refusals must not add up to an escalation."""
        self.gate_fail(FLASH)
        for candidate in load_cascade(CFG)["draft"][0]:
            self.ledger.mark_exhausted(candidate.lane, "test")
        for _ in range(3):
            with self.assertRaises(NoOpenLane) as caught:
                self.draft()
            self.assertEqual(len(caught.exception.refused), len(load_cascade(CFG)["draft"][0]))
        self.assertEqual((self.calls, len(outcomes(self.ledger))), ([], 1))

    def test_report_takes_spend_from_the_ledger_per_family(self) -> None:
        """A2-r1 #41 BLOCK 8: spend comes from ledger rows by family and stage, never from the caller."""
        router = self.router()
        for n, (family, stage) in enumerate((("f1", "spec"), ("f1", "spec"), ("f1", "generator"), ("f2", "spec"))):
            router.route("draft", f"hello {n}", 10, family_id=family, stage=stage)
        router.smoke("gemini-1")
        self.gate_fail(FLASH)
        record_outcome(self.ledger, "f1", "spec", FLASH, True)
        record_outcome(self.ledger, "f1", "spec", FLASH, True)
        self.gate_fail(FLASH, family="f2")
        spent = {f: sum(D(str(r["cost_usd"])) for r in self.ledger.records() if r["family_id"] == f) for f in ("f1", "f2")}
        rows = {row["family_id"]: row for row in report(self.ledger)}
        self.assertEqual(set(rows), {"f1", "f2"}, "smoke calls belong to no family")
        f1, f2 = rows["f1"], rows["f2"]
        self.assertEqual((f1["calls"], f1["spent_usd"], f1["stages_passed"]), (3, spent["f1"], 1))
        self.assertEqual(f1["cost_per_passed_stage"], spent["f1"])
        self.assertEqual((f2["spent_usd"], f2["stages_passed"], f2["cost_per_passed_stage"]), (spent["f2"], 0, None))
        with mock.patch.dict(os.environ, {STATE_ENV: str(self.dir)}):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(["lanes", "report"]), 0)
        self.assertIn(f"{spent['f1']:.6f}", out.getvalue())

    def test_damaged_outcomes_file_stops_routing_with_a_ledger_error(self) -> None:
        """A2-r1 #41 LOW 13."""
        (self.dir / "outcomes.jsonl").write_text('{"family_id": "f1", "stage"\n')
        with self.assertRaises(LedgerError):
            self.draft()
        self.assertEqual(self.calls, [])

    def test_smoke_uses_the_cheapest_model_and_sixteen_tokens(self) -> None:
        for lane, model in (("claude-1", HAIKU), ("gemini-1", "gemini-3.1-flash-lite")):
            self.assertEqual(self.router().smoke(lane).model, model)
        self.assertEqual([call[2] for call in self.calls], [16, 16])
        self.assertEqual([row["stage"] for row in self.ledger.records()], ["smoke", "smoke"])
        with self.assertRaises(NoOpenLane):
            self.router().smoke("nous")
        with self.assertRaises(RouteError):
            self.router().smoke("cursor-cli")

    def test_status_table_shows_a_smoke_sized_spend(self) -> None:
        self.spend("claude-1", "0.0000036")
        with mock.patch.dict(os.environ, {STATE_ENV: str(self.dir)}):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                main(["lanes", "status"])
        self.assertIn("0.000004", out.getvalue())

    def test_smoke_command_reports_a_refusal_without_a_key(self) -> None:
        env = {**FAKE, STATE_ENV: str(self.dir)}
        with mock.patch.dict(os.environ, env):
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(main(["lanes", "smoke", "nous"]), 1)
        self.assertIn("disabled", err.getvalue())
        self.assertNotIn("sk-fake", err.getvalue())


if __name__ == "__main__":
    unittest.main()
