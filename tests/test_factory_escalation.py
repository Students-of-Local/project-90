"""Escalation, outcome rows, the cost report and the smoke command."""
from __future__ import annotations

import contextlib
import io
import os
import unittest
from decimal import Decimal
from unittest import mock

from p90.cli import main
from p90.factory.ledger import STATE_ENV
from p90.factory.outcomes import record_outcome, report
from p90.factory.router import NoOpenLane, RouteError
from tests.test_factory_router import FAKE, HAIKU, RouterHarness

D = Decimal
SONNET = "claude-sonnet-5-5"


class EscalationCase(RouterHarness):
    def draft(self, family: str = "f1") -> str:
        return self.router().route("draft", "hello", 10, family_id=family, stage="spec").model

    def gate_fail(self, model: str, family: str = "f1", stage: str = "spec") -> None:
        record_outcome(self.ledger, family, stage, model, False, D("0.01"))

    def test_escalates_only_after_two_failures_on_the_same_family_stage(self) -> None:
        self.gate_fail(HAIKU)
        self.gate_fail(HAIKU, family="other")
        self.gate_fail(HAIKU, stage="generator")
        record_outcome(self.ledger, "f1", "spec", HAIKU, True, D(0))
        self.assertEqual(self.draft(), HAIKU)
        self.gate_fail("gemini-3.1-flash-lite")  # any model of the cheaper tier counts
        self.assertEqual(self.draft(), SONNET)
        self.assertEqual(self.draft("fresh"), HAIKU)

    def test_closed_lanes_never_escalate(self) -> None:
        for lane in ("claude-1", "claude-2", "gemini-1", "claude-cli", "cursor-cli"):
            self.ledger.mark_exhausted(lane, "test")
        with self.assertRaises(NoOpenLane) as caught:
            self.draft()
        self.assertEqual({row[1] for row in caught.exception.refused} & {SONNET}, set())
        self.assertEqual(self.calls, [])

    def test_report_costs_each_passed_stage(self) -> None:
        self.gate_fail(HAIKU)
        record_outcome(self.ledger, "f1", "spec", HAIKU, True, D("0.03"))
        record_outcome(self.ledger, "f1", "spec", HAIKU, True, D("0"))
        self.gate_fail(SONNET)
        rows = {row["model"]: row for row in report(self.ledger)}
        self.assertEqual((rows[HAIKU]["stages_passed"], rows[HAIKU]["cost_per_passed_stage"]), (1, D("0.04")))
        self.assertEqual((rows[SONNET]["failed"], rows[SONNET]["cost_per_passed_stage"]), (1, None))
        with mock.patch.dict(os.environ, {STATE_ENV: str(self.dir)}):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(["lanes", "report"]), 0)
        self.assertIn("0.0400", out.getvalue())

    def test_smoke_uses_the_cheapest_model_and_sixteen_tokens(self) -> None:
        for lane, model in (("claude-1", HAIKU), ("gemini-1", "gemini-3.1-flash-lite")):
            self.assertEqual(self.router().smoke(lane).model, model)
        self.assertEqual([call[2] for call in self.calls], [16, 16])
        self.assertEqual([row["stage"] for row in self.ledger.records()], ["smoke", "smoke"])
        with self.assertRaises(NoOpenLane):
            self.router().smoke("nous")
        with self.assertRaises(RouteError):
            self.router().smoke("claude-cli")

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
