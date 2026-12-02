"""Lane limits and prices."""
from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from p90.factory.grade import CHECKERS, coverage_checker
from p90.factory.lanes import ConfigError, load_lanes, refusal
from p90.factory.router import load_cascade, model_family
from tests.test_wave_ssh_config_entry import FORBIDDEN_WORDS

EASTERN = timezone(timedelta(hours=-5))
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
D = Decimal


class TestLaneConfig(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = load_lanes()

    def refused(self, lane_id: str, model: str, committed="0", worst="0", now=NOW) -> str | None:
        result = refusal(self.cfg.lanes[lane_id], model, committed=D(committed), worst=D(worst), now=now)
        return result[0] if result else None

    def test_gemini_budget_stop(self) -> None:
        self.assertEqual(self.refused("gemini-1", "gemini-3.1-flash-lite", "119.90", "0.20"), "budget")
        self.assertIsNone(self.refused("gemini-1", "gemini-3.1-flash-lite", "119.90", "0.10"))

    def test_claude_lane_expires(self) -> None:
        late = datetime(2026, 12, 26, 14, 1, tzinfo=EASTERN)
        for lane_id in ("claude-1", "claude-2"):
            enabled = replace(self.cfg.lanes[lane_id], enabled=True)
            self.assertEqual(refusal(enabled, "claude-sonnet-5-5", committed=D(0), worst=D(0), now=NOW, stage="spec"),
                             ("disabled", "provider 'anthropic' is disabled"))
            self.assertEqual(refusal(enabled, "claude-sonnet-5-5", committed=D(0), worst=D(0), now=late, stage="coverage")[0], "expired")
            self.assertIsNone(refusal(enabled, "claude-sonnet-5-5", committed=D(0), worst=D(0), now=late - timedelta(minutes=2), stage="coverage"))

    def test_each_claude_lane_has_its_own_budget(self) -> None:
        c1 = replace(self.cfg.lanes["claude-1"], enabled=True)
        c2 = replace(self.cfg.lanes["claude-2"], enabled=True)
        self.assertEqual(refusal(c2, "claude-sonnet-5-5", committed=D("189.95"), worst=D("0.10"), now=NOW, stage="coverage")[0], "budget")
        self.assertIsNone(refusal(c1, "claude-sonnet-5-5", committed=D("0"), worst=D("0.10"), now=NOW, stage="coverage"))

    def test_load_lanes_refuses_enabled_anthropic_lane(self) -> None:
        bad = (
            '[lanes.c1]\nprovider = "anthropic"\nkind = "credit"\nbase_url = "https://api.anthropic.com"\n'
            'key_env = "P90_CLAUDE_1_KEY"\nmodels = ["claude-haiku-5-5"]\nbudget_usd = 10.0\nenabled = true\n'
            '[[prices."claude-haiku-5-5"]]\neffective_from = 2026-11-30\ninput = 0.1\noutput = 0.5\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lanes.toml"
            path.write_text(bad, encoding="utf-8")
            with self.assertRaisesRegex(ConfigError, "provider 'anthropic' is disabled"):
                load_lanes(path)

    def test_openrouter_refuses_paid_model_ids(self) -> None:
        self.assertEqual(self.refused("openrouter", "meta/llama-x"), "not_free")
        self.assertIsNone(self.refused("openrouter", "liquid/lfm-3-1.7b:free"))

    def test_disabled_lane(self) -> None:
        self.assertEqual(self.refused("nous", "any-model"), "disabled")

    def test_free_lane_cannot_cost_money(self) -> None:
        self.assertIsNone(self.refused("cerebras", "gpt-oss-120b"))
        self.assertEqual(self.refused("cerebras", "gpt-oss-120b", worst="0.000001"), "budget")
        lane = self.cfg.lanes["cerebras"]
        self.assertEqual(self.cfg.cost(lane, "gpt-oss-120b", 10**6, 10**6, when=NOW), 0)

    def test_dated_prices(self) -> None:
        lane = self.cfg.lanes["gemini-1"]
        million = (10**6, 10**6)
        later = datetime(2027, 1, 2, tzinfo=timezone.utc)
        for model in ("gemini-3.6-flash", "gemini-3.8-flash"):
            self.assertEqual(self.cfg.cost(lane, model, *million, when=NOW), D("4.50"))
            self.assertEqual(self.cfg.cost(lane, model, *million, when=later), D("9.00"))
            self.assertEqual(self.cfg.cost(lane, model, *million, mode="batch", when=later), D("4.50"))

    def test_price_table(self) -> None:
        expected = {  # model: (input, output, batch input, batch output)
            "claude-haiku-5-5": ("0.10", "0.50", "0.05", "0.25"),
            "claude-sonnet-5-5": ("2.00", "10.00", "1.00", "5.00"),
            "gemini-3.1-flash-lite": ("0.25", "1.50", "0.125", "0.75"),
            "gemini-3.5-flash-lite": ("0.30", "2.50", "0.15", "1.25"),
            "gemini-3.8-flash": ("0.75", "3.75", "0.375", "1.875"),
        }
        for model, rates in expected.items():
            price = self.cfg.price(model, NOW)
            self.assertEqual((*price.rates(1, "standard"), *price.rates(1, "batch")), tuple(map(D, rates)), model)

    def test_haiku_long_prompt_tier_and_thinking_billed_as_output(self) -> None:
        price = self.cfg.price("claude-haiku-5-5", NOW)
        self.assertEqual(price.rates(100_000, "standard"), (D("0.10"), D("0.50")))
        self.assertEqual(price.rates(100_001, "standard"), (D("0.50"), D("2.50")))
        self.assertEqual(price.rates(100_001, "batch"), (D("0.25"), D("1.25")))
        lane = self.cfg.lanes["gemini-1"]
        cost = self.cfg.cost(lane, "gemini-3.1-flash-lite", 0, 400_000, 600_000, when=NOW)
        self.assertEqual(cost, D("1.50"))

    def test_unsafe_config_is_rejected(self) -> None:
        base = '[lanes.x]\nprovider="openai"\nkind="{kind}"\nbase_url="{url}"\nkey_env="K"\nmodels=["m"]\n{extra}\n'
        ok = {"kind": "free", "url": "https://x.test/v1", "extra": ""}
        bad = (
            {"url": "http://x.test/v1"},
            {"extra": "not_after = 2026-12-26T14:00:00"},
            {"extra": 'not_after = "2026-12-26"'},
            {"extra": "budget_usd = 5.0"},
            {"kind": "credit", "extra": "budget_usd = 5.0"},
            # Wrong types from a hand edit (A2-r1 config types).
            {"extra": 'enabled = "yes"'},
            {"extra": 'account_env = 5'},
            {"extra": 'label = 5'},
            {"kind": "credit", "extra": 'budget_usd = "5"'},
            {"kind": "credit", "extra": "budget_usd = true"},
            # A paid model listed on a free-only host (A2-r2 L2).
            {"url": "https://openrouter.ai/api/v1"},
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lanes.toml"
            path.write_text(base.format(**ok))
            self.assertIn("x", load_lanes(path).lanes)
            path.write_text(base.format(**{**ok, "url": "https://openrouter.ai/api/v1"}).replace('"m"', '"m:free"'))
            self.assertIn("x", load_lanes(path).lanes)
            for change in bad:
                path.write_text(base.format(**{**ok, **change}))
                with self.subTest(change=change), self.assertRaises(ConfigError):
                    load_lanes(path)
            path.write_text(base.format(**ok).replace('models=["m"]', 'models="mm"'))
            with self.assertRaises(ConfigError):
                load_lanes(path)
            path.write_text(base.format(**ok) + '[[prices.m]]\neffective_from = 2026-11-30\ninput = "1"\n'
                            'output = 1\nbatch_input = 1\nbatch_output = 1\n')
            with self.assertRaises(ConfigError):
                load_lanes(path)

    def test_forbidden_identifiers_absent_from_factory_files(self) -> None:
        root = Path(__file__).resolve().parents[1]
        files = [*root.glob("config/*.toml"), *root.glob("src/p90/factory/*.py"), *root.glob("tests/test_factory_*.py")]
        self.assertGreater(len(files), 2)
        for path in files:
            text = path.read_text(encoding="utf-8").lower()
            for index, word in enumerate(FORBIDDEN_WORDS):
                self.assertFalse(word in text, f"Forbidden token #{index} in {path.name}")


class AllowedLanes(unittest.TestCase):
    """Non-Anthropic lanes run drafting/generation, while claude-1 (Sonnet only) is restricted to RUBRIC 9b coverage
    checks (free Claude credits where not wasteful). claude-2 stays disabled and the Claude CLI stays refused."""

    ALLOWED = {"claude-1", "gemini-1", "openrouter", "cerebras", "synthetic", "cursor-cli"}

    def test_only_the_allowed_lanes_are_enabled(self) -> None:
        cfg = load_lanes()
        enabled = {lane_id for lane_id, lane in cfg.lanes.items() if lane.enabled}
        self.assertLessEqual(enabled, self.ALLOWED)
        self.assertEqual(cfg.lanes["claude-1"].models, ("claude-sonnet-5-5",))
        self.assertFalse(cfg.lanes["claude-2"].enabled)
        for lane_id, lane in cfg.lanes.items():
            if lane_id not in self.ALLOWED:
                with self.subTest(lane_id):
                    self.assertFalse(lane.enabled)
                    self.assertEqual(refusal(lane, lane.models[0] if lane.models else "x", committed=Decimal(0),
                                             worst=Decimal(0), now=datetime.now(timezone.utc))[0], "disabled")

    def test_no_anthropic_lane_or_model_is_selected_for_new_factory_work(self) -> None:
        cfg = load_lanes()
        cascade = load_cascade(cfg)
        for kind, tiers in cascade.items():
            if kind == "coverage_sonnet":
                self.assertEqual([(c.lane, c.model) for tier in tiers for c in tier], [("claude-1", "claude-sonnet-5-5")])
                continue
            for tier in tiers:
                for candidate in tier:
                    self.assertNotEqual(cfg.lanes[candidate.lane].provider, "anthropic", (kind, candidate))
                    self.assertNotEqual(model_family(candidate.model), "anthropic", (kind, candidate))
        self.assertEqual(cascade["draft"][0][0].lane, "gemini-1")
        self.assertEqual(cascade["draft"][0][0].model, "gemini-3.8-flash")
        self.assertEqual(cascade["draft"][1][0].model, "gemini-3.8-flash")
        heldout_models = [c.model for c in cascade["heldout_gen_not_google"][0]]
        self.assertIn("baidu/ernie-5.5-flash-preview:free", heldout_models)
        self.assertEqual(model_family("baidu/ernie-5.5-flash-preview:free"), "baidu")
        self.assertEqual(CHECKERS, (("anthropic", "coverage_sonnet", "claude-sonnet-5-5"),
                                    ("google", "coverage_gemini", "gemini-3.8-flash")))
        self.assertEqual(coverage_checker(["gemini-3.8-flash"]), ("coverage_sonnet", "claude-sonnet-5-5"))
        self.assertEqual(coverage_checker(["claude-haiku-5-5"]), ("coverage_gemini", "gemini-3.8-flash"))

    def test_no_lane_uses_the_claude_cli(self) -> None:
        cfg = load_lanes()
        self.assertNotIn("claude-cli", {lane.provider for lane in cfg.lanes.values()})
        self.assertNotIn("claude-cli", cfg.lanes)
        self.assertNotIn("claude-cli", {c.lane for tiers in load_cascade(cfg).values() for tier in tiers for c in tier})

    def test_loader_refuses_a_claude_cli_lane(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lanes.toml"
            path.write_text('[lanes.x]\nprovider = "claude-cli"\nkind = "subscription"\nmodels = ["haiku"]\nenabled = false\n')
            with self.assertRaisesRegex(ConfigError, "Claude CLI may not be used"):
                load_lanes(path)

    def test_no_source_file_builds_a_claude_command(self) -> None:
        root = Path(__file__).resolve().parents[1]
        files = list((root / "src").rglob("*.py"))
        self.assertGreater(len(files), 10)
        for path in files:
            # An argv list is how the factory runs a command; spaces are dropped so `[ "claude" ,` is caught too.
            text = path.read_text(encoding="utf-8").replace(" ", "")
            for start in ('["claude",', "['claude',"):
                with self.subTest(path=path.name, start=start):
                    self.assertFalse(start in text, f"{path.name} builds a command starting with claude")


if __name__ == "__main__":
    unittest.main()
