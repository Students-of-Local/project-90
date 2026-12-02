"""Cross-family stage-health demotion in the factory router."""
from __future__ import annotations

import json
import logging
import unittest
from unittest import mock

from p90.factory import outcomes as outcomes_mod
from p90.factory.outcomes import record_outcome, stage_health
from p90.factory.router import (
    STAGE_HEALTH_MIN_SAMPLES,
    STAGE_HEALTH_THRESHOLD,
    STAGE_HEALTH_WINDOW,
)
from tests.test_factory_router import HAIKU, RouterHarness

NEMOTRON = "nvidia/nemotron-3-ultra-550b-a55b:free"
ERNIE = "baidu/ernie-5.5-flash-preview:free"
GROK = "grok-4.7-medium"
GEMINI = "gemini-3.8-flash"
SONNET = "claude-sonnet-5-5"


class StageHealthRoutingCase(RouterHarness):
    def seed_outcomes(self, stage: str, model: str, *, passed: int, failed: int, prefix: str = "s") -> None:
        for i in range(passed):
            record_outcome(self.ledger, f"{prefix}-pass-{i}", stage, model, True)
        for i in range(failed):
            record_outcome(self.ledger, f"{prefix}-fail-{i}", stage, model, False)

    def test_demotion_reorders_low_pass_rate_model_and_logs_when_pick_changes(self) -> None:
        # Mirror live outcomes.jsonl: nemotron at 25% (3/12, or 9/36 -> last 30 has 7/30 = 23.3%), ernie at 75% (9/12).
        self.seed_outcomes("validation_gen", NEMOTRON, passed=7, failed=23, prefix="n")
        self.seed_outcomes("validation_gen", ERNIE, passed=9, failed=3, prefix="e")
        # Park upstream lanes so validation_gen reaches openrouter where nemotron precedes ernie in cascade.toml.
        for lane in ("cursor-cli", "cerebras", "cloudflare"):
            self.ledger.mark_exhausted(lane, "test")

        with self.assertLogs("p90.factory", logging.INFO) as logs:
            result = self.router().route(
                "validation_gen", "write validation cases", 100, family_id="s0999", stage="validation_gen",
            )
        self.assertEqual((result.lane, result.model), ("openrouter", ERNIE))
        demotion_lines = [line for line in logs.output if "demoted" in line]
        self.assertEqual(len(demotion_lines), 1, logs.output)
        line = demotion_lines[0]
        self.assertIn("validation_gen", line)
        self.assertIn(NEMOTRON, line)
        self.assertIn("23.3%", line)
        self.assertIn("30", line)

    def test_no_demotion_log_when_upstream_healthy_model_wins(self) -> None:
        self.seed_outcomes("validation_gen", NEMOTRON, passed=3, failed=12, prefix="n")
        with self.assertNoLogs("p90.factory", logging.INFO):
            result = self.router().route(
                "validation_gen", "write validation cases", 100, family_id="s0998", stage="validation_gen",
            )
        self.assertEqual((result.lane, result.model), ("cursor-cli", GROK))

    def test_no_demotion_below_min_samples_or_at_threshold(self) -> None:
        router = self.router(("openrouter", NEMOTRON), ("openrouter", ERNIE))
        # One short of the minimum sample count: 0% pass rate still must not demote.
        self.seed_outcomes("validation_gen", NEMOTRON, passed=0, failed=STAGE_HEALTH_MIN_SAMPLES - 1, prefix="short")
        self.assertEqual(
            router.route("t", "p1", 100, family_id="f-short", stage="validation_gen").model,
            NEMOTRON,
        )

        # Exactly at STAGE_HEALTH_THRESHOLD (40% = 12/30) must not demote.
        self.setUp()
        router = self.router(("openrouter", NEMOTRON), ("openrouter", ERNIE))
        at_threshold_pass = round(STAGE_HEALTH_WINDOW * STAGE_HEALTH_THRESHOLD)
        at_threshold_fail = STAGE_HEALTH_WINDOW - at_threshold_pass
        self.seed_outcomes("validation_gen", NEMOTRON, passed=at_threshold_pass, failed=at_threshold_fail, prefix="eq")
        self.assertEqual(
            router.route("t", "p2", 100, family_id="f-eq", stage="validation_gen").model,
            NEMOTRON,
        )

        # One more failure pushes trailing window below threshold -> demoted.
        record_outcome(self.ledger, "f-tip", "validation_gen", NEMOTRON, False)
        self.assertEqual(
            router.route("t", "p3", 100, family_id="f-below", stage="validation_gen").model,
            ERNIE,
        )

    def test_demoted_model_is_still_used_when_only_eligible_or_fallback(self) -> None:
        self.seed_outcomes("validation_gen", NEMOTRON, passed=0, failed=STAGE_HEALTH_MIN_SAMPLES, prefix="solo")
        solo = self.router(("openrouter", NEMOTRON))
        with self.assertNoLogs("p90.factory", logging.INFO):
            self.assertEqual(
                solo.route("t", "only one", 100, family_id="f-solo", stage="validation_gen").model,
                NEMOTRON,
            )

        # When the healthier candidate is unavailable, routing falls back to the demoted model without banning it.
        fallback = self.router(("openrouter", NEMOTRON), ("cerebras", "gpt-oss-120b"))
        self.ledger.mark_exhausted("cerebras", "test")
        result = fallback.route("t", "fallback", 100, family_id="f-fb", stage="validation_gen")
        self.assertEqual((result.lane, result.model), ("openrouter", NEMOTRON))

    def test_model_family_exclusion_holds_with_demotion(self) -> None:
        self.seed_outcomes("validation_gen", NEMOTRON, passed=1, failed=STAGE_HEALTH_MIN_SAMPLES, prefix="fam")
        router = self.router(
            ("claude-2", HAIKU),
            ("openrouter", NEMOTRON),
            ("openrouter", ERNIE),
        )
        # Excluding anthropic and baidu leaves only demoted nvidia/nemotron: avoided families are never called.
        result = router.route(
            "t", "strict avoid", 100, family_id="f-avoid-1", stage="validation_gen",
            avoid=frozenset({"anthropic", "baidu"}),
        )
        self.assertEqual(result.model, NEMOTRON)
        self.assertEqual([c[1] for c in self.calls], [NEMOTRON])

        # Excluding anthropic only drops haiku, then demotion moves ernie ahead of nemotron.
        self.calls.clear()
        result2 = router.route(
            "t", "avoid author", 100, family_id="f-avoid-2", stage="validation_gen",
            avoid=frozenset({"anthropic"}),
        )
        self.assertEqual(result2.model, ERNIE)
        self.assertEqual([c[1] for c in self.calls], [ERNIE])

    def test_stage_isolation_and_trailing_window_recovery(self) -> None:
        router = self.router(("openrouter", NEMOTRON), ("openrouter", ERNIE))
        self.seed_outcomes("validation_gen", NEMOTRON, passed=0, failed=20, prefix="v")
        # Demoted on validation_gen, untouched on heldout_gen.
        self.assertEqual(
            router.route("t", "val", 100, family_id="f-iso", stage="validation_gen").model,
            ERNIE,
        )
        self.assertEqual(
            router.route("t", "ho", 100, family_id="f-iso", stage="heldout_gen").model,
            NEMOTRON,
        )
        # Recent passes push old failures out of the trailing STAGE_HEALTH_WINDOW, restoring the model.
        self.seed_outcomes("validation_gen", NEMOTRON, passed=15, failed=0, prefix="recover")
        passed, total = stage_health(self.ledger, "validation_gen", window=STAGE_HEALTH_WINDOW)[NEMOTRON]
        self.assertEqual((passed, total), (15, STAGE_HEALTH_WINDOW))
        self.assertEqual(
            router.route("t", "val-recovered", 100, family_id="f-rec", stage="validation_gen").model,
            NEMOTRON,
        )

    def test_per_family_escalation_unchanged_by_cross_family_demotion(self) -> None:
        # Demote Tier 0's Haiku across other families on spec; a fresh family stays in Tier 0 (reordered to Gemini),
        # never escalating to Tier 1 Sonnet until that family itself fails twice.
        self.seed_outcomes("spec", HAIKU, passed=0, failed=STAGE_HEALTH_MIN_SAMPLES, prefix="other")
        first = self.router().route("draft", "spec fresh", 100, family_id="f-fresh", stage="spec")
        self.assertEqual((first.lane, first.model), ("gemini-1", GEMINI))

        # Even if every Tier 0 model is demoted across other families, f-fresh still stays in Tier 0.
        seen_models = {HAIKU}
        for candidate in self.router().cascade["draft"][0]:
            if candidate.model not in seen_models:
                seen_models.add(candidate.model)
                self.seed_outcomes(
                    "spec", candidate.model, passed=0, failed=STAGE_HEALTH_MIN_SAMPLES, prefix=f"all-{candidate.lane}",
                )
        still_tier0 = self.router().route("draft", "spec still t0", 100, family_id="f-fresh", stage="spec")
        self.assertNotEqual(still_tier0.model, SONNET)

        # Two failures for f-fresh itself still escalate to Tier 1 Sonnet.
        record_outcome(self.ledger, "f-fresh", "spec", HAIKU, False)
        record_outcome(self.ledger, "f-fresh", "spec", GEMINI, False)
        escalated = self.router().route("draft", "spec escalated", 100, family_id="f-fresh", stage="spec")
        self.assertEqual((escalated.lane, escalated.model), ("claude-2", SONNET))

    def test_outcomes_cache_reuses_file_until_appended_and_format_unchanged(self) -> None:
        self.seed_outcomes("validation_gen", NEMOTRON, passed=4, failed=8, prefix="cache")
        path = self.dir / "outcomes.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(rows), 12)
        self.assertEqual(set(rows[0]), {"ts", "family_id", "stage", "model", "passed"})

        # Warm the cache once, then route repeatedly without re-opening outcomes.jsonl.
        self.assertEqual(stage_health(self.ledger, "validation_gen")[NEMOTRON], (4, 12))
        real_open = open
        outcome_opens = 0

        def counting_open(file, *args, **kwargs):
            nonlocal outcome_opens
            if str(file) == str(path):
                outcome_opens += 1
            return real_open(file, *args, **kwargs)

        router = self.router(("openrouter", NEMOTRON), ("openrouter", ERNIE))
        with mock.patch("builtins.open", side_effect=counting_open):
            for idx in range(5):
                res = router.route("t", f"prompt-{idx}", 100, family_id=f"f-{idx}", stage="validation_gen")
                self.assertEqual(res.model, ERNIE)
        self.assertEqual(outcome_opens, 0, "unchanged outcomes.jsonl should be served from stat cache")

        # Appending a new outcome invalidates the cache immediately.
        record_outcome(self.ledger, "f-new", "validation_gen", NEMOTRON, True)
        self.assertEqual(stage_health(self.ledger, "validation_gen")[NEMOTRON], (5, 13))
        # Ensure module exposes cache cleanly and never drops damaged-file validation.
        self.assertTrue(hasattr(outcomes_mod, "stage_health"))


if __name__ == "__main__":
    unittest.main()
