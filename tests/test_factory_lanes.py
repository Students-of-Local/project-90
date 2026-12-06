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
from tests.test_factory_router import CFG as CREDIT_CFG, CREDIT_A, CREDIT_A_KEY, CREDIT_B
from tests.test_wave_ssh_config_entry import FORBIDDEN_WORDS

EASTERN = timezone(timedelta(hours=-5))
NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
D = Decimal


class TestLaneConfig(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = load_lanes()
        self.credit_cfg = CREDIT_CFG

    def refused(self, lane_id: str, model: str, committed="0", worst="0", now=NOW, *, cfg=None) -> str | None:
        source = cfg or self.cfg
        result = refusal(source.lanes[lane_id], model, committed=D(committed), worst=D(worst), now=now)
        return result[0] if result else None

    def test_gemini_budget_stop(self) -> None:
        self.assertEqual(self.refused(CREDIT_B, "gemini-3.1-flash-lite", "119.90", "0.20", cfg=self.credit_cfg), "budget")
        self.assertIsNone(self.refused(CREDIT_B, "gemini-3.1-flash-lite", "119.90", "0.10", cfg=self.credit_cfg))

    def test_claude_lane_expires(self) -> None:
        late = datetime(2026, 12, 26, 14, 1, tzinfo=EASTERN)
        lane = self.credit_cfg.lanes[CREDIT_A]
        self.assertTrue(lane.enabled)
        self.assertEqual(lane.kind, "credit")
        self.assertEqual(lane.budget_usd, D("190.00"))
        self.assertEqual(refusal(lane, "claude-haiku-5-5", committed=D(0), worst=D(0), now=late)[0], "expired")
        self.assertIsNone(refusal(lane, "claude-haiku-5-5", committed=D(0), worst=D(0), now=late - timedelta(minutes=2)))

    def test_credit_lanes_have_independent_budgets(self) -> None:
        c_a = self.credit_cfg.lanes[CREDIT_A]
        c_b = self.credit_cfg.lanes[CREDIT_B]
        self.assertEqual(refusal(c_a, "claude-haiku-5-5", committed=D("189.95"), worst=D("0.10"), now=NOW)[0], "budget")
        self.assertIsNone(refusal(c_b, "gemini-3.1-flash-lite", committed=D("0"), worst=D("0.10"), now=NOW))

    def test_load_lanes_refuses_non_credit_or_unbudgeted_anthropic_lane(self) -> None:
        sub = (
            '[lanes.c2]\nprovider = "anthropic"\nkind = "subscription"\nbase_url = "https://api.anthropic.com"\n'
            f'key_env = "{CREDIT_A_KEY}"\nmodels = ["claude-haiku-5-5"]\nenabled = true\n'
        )
        zero = (
            '[lanes.c2]\nprovider = "anthropic"\nkind = "credit"\nbase_url = "https://api.anthropic.com"\n'
            f'key_env = "{CREDIT_A_KEY}"\nmodels = ["claude-haiku-5-5"]\nbudget_usd = 0.0\nenabled = true\n'
            '[[prices."claude-haiku-5-5"]]\neffective_from = 2026-11-30\ninput = 0.1\noutput = 0.5\n'
            'batch_input = 0.05\nbatch_output = 0.25\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lanes.toml"
            for bad in (sub, zero):
                path.write_text(bad, encoding="utf-8")
                with self.assertRaisesRegex(ConfigError, "prepaid credit lanes"):
                    load_lanes(path)
        sub_lane = replace(self.credit_cfg.lanes[CREDIT_A], kind="subscription", budget_usd=D(0))
        self.assertEqual(refusal(sub_lane, "claude-haiku-5-5", committed=D(0), worst=D(0), now=NOW),
                         ("disabled", "provider 'anthropic' is restricted to prepaid credit lanes"))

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
        lane = self.credit_cfg.lanes[CREDIT_B]
        million = (10**6, 10**6)
        later = datetime(2027, 1, 2, tzinfo=timezone.utc)
        for model in ("gemini-3.6-flash", "gemini-3.8-flash"):
            self.assertEqual(self.credit_cfg.cost(lane, model, *million, when=NOW), D("4.50"))
            self.assertEqual(self.credit_cfg.cost(lane, model, *million, when=later), D("9.00"))
            self.assertEqual(self.credit_cfg.cost(lane, model, *million, mode="batch", when=later), D("4.50"))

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
        lane = self.credit_cfg.lanes[CREDIT_B]
        cost = self.credit_cfg.cost(lane, "gemini-3.1-flash-lite", 0, 400_000, 600_000, when=NOW)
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
    """Free lanes (OpenRouter, Cerebras) and Cursor CLI may run for factory work (owner, 2026-12-01;
    claude-1 and synthetic removed, 2026-12-02; claude-2 and gemini-1 removed, 2026-12-05). Paid Anthropic plans
    and the Claude CLI stay refused."""

    ALLOWED = {"openrouter", "cerebras", "cursor-cli"}

    def test_only_the_allowed_lanes_are_enabled(self) -> None:
        cfg = load_lanes()
        enabled = {lane_id for lane_id, lane in cfg.lanes.items() if lane.enabled}
        self.assertEqual(enabled, self.ALLOWED)
        for lane_id, lane in cfg.lanes.items():
            if lane_id not in self.ALLOWED:
                with self.subTest(lane_id):
                    self.assertFalse(lane.enabled)
                    self.assertEqual(refusal(lane, lane.models[0] if lane.models else "x", committed=Decimal(0),
                                             worst=Decimal(0), now=datetime.now(timezone.utc))[0], "disabled")

    def test_free_lanes_cursor_cli_and_rubric_coverage_are_wired(self) -> None:
        cfg = load_lanes()
        cascade = load_cascade(cfg)
        self.assertEqual([(c.lane, c.model) for c in cascade["draft"][0][:3]], [
            ("cursor-cli", "grok-4.7-medium"),
            ("cerebras", "gpt-oss-120b"),
            ("cloudflare", "@cf/openai/gpt-oss-20b"),
        ])
        for kind in ("draft", "bulk_label", "heldout_gen_not_anthropic", "heldout_gen_not_google", "validation_gen"):
            self.assertEqual(len(cascade[kind]), 1, kind)
        # cursor-cli is always a candidate in every multi-lane kind, including heldout_gen_not_google.
        for kind in ("draft", "bulk_label", "heldout_gen_not_anthropic", "heldout_gen_not_google", "validation_gen"):
            lanes_in_kind = {c.lane for tier in cascade[kind] for c in tier}
            self.assertIn("cursor-cli", lanes_in_kind, kind)
        # Family exclusion holds on held-out and validation generators.
        for c in (c for tier in cascade["heldout_gen_not_anthropic"] for c in tier):
            self.assertNotEqual(model_family(c.model), "anthropic")
        for c in (c for tier in cascade["heldout_gen_not_google"] for c in tier):
            self.assertNotEqual(model_family(c.model), "google")
        for removed in ("claude-1", "claude-2", "gemini-1", "synthetic"):
            self.assertNotIn(removed, {c.lane for tiers in cascade.values() for tier in tiers for c in tier})
        # RUBRIC.md 9b coverage: xAI-authored skills checked by baidu/ernie, else grok-4.7-medium.
        self.assertEqual(coverage_checker(["grok-4.7-medium"]), ("coverage_ernie", "baidu/ernie-5.5-flash-preview:free"))
        self.assertEqual(coverage_checker(["gpt-oss-120b"]), ("coverage_grok", "grok-4.7-medium"))
        for _family, kind, _model in CHECKERS:
            self.assertIn(kind, cascade)

    def test_claude_1_is_removed_and_refused(self) -> None:
        from p90.factory.lanes import key_free_env
        from p90.frame_label import LANES as FRAME_LANES

        cfg = load_lanes()
        self.assertNotIn("claude-1", cfg.lanes)
        self.assertNotIn("P90_CLAUDE_1_KEY", {lane.key_env for lane in cfg.lanes.values()})
        self.assertNotIn("claude-1", {c.lane for tiers in load_cascade(cfg).values() for tier in tiers for c in tier})
        self.assertNotIn("claude-1", {lid for lanes in FRAME_LANES.values() for lid in lanes})
        # Leftover P90_*_KEY and P90_*_TOKEN vars are still redacted and stripped without duplicating configured keys
        # or sweeping in non-secret P90_* settings like P90_STATE_DIR.
        env = {
            "P90_OPENROUTER_KEY": "sk-live-openrouter",
            "P90_CLAUDE_1_KEY": "sk-retired-claude-one",
            "P90_OLD_TOKEN": "tok-retired-extra",
            "P90_STATE_DIR": "/tmp/p90-state-dir",
        }
        secrets = cfg.secrets(env)
        self.assertEqual(secrets, ("sk-live-openrouter", "sk-retired-claude-one", "tok-retired-extra"))
        stripped = key_free_env(secrets, env)
        self.assertNotIn("P90_CLAUDE_1_KEY", stripped)
        self.assertNotIn("P90_OLD_TOKEN", stripped)
        self.assertEqual(stripped["P90_STATE_DIR"], "/tmp/p90-state-dir")
        # Programmatically built Lane objects for claude-1 or P90_CLAUDE_1_KEY are refused too.
        for bad_lane in (
            replace(CREDIT_CFG.lanes[CREDIT_A], id="claude-1"),
            replace(CREDIT_CFG.lanes[CREDIT_A], key_env="P90_CLAUDE_1_KEY"),
        ):
            self.assertEqual(refusal(bad_lane, "claude-haiku-5-5", committed=D(0), worst=D(0), now=NOW)[0], "disabled")
        by_id = (
            '[lanes.claude-1]\nprovider = "anthropic"\nkind = "credit"\nbase_url = "https://api.anthropic.com"\n'
            'key_env = "P90_OTHER_KEY"\nmodels = ["claude-haiku-5-5"]\nbudget_usd = 10\n'
            '[[prices."claude-haiku-5-5"]]\neffective_from = 2026-11-30\ninput = 0.1\noutput = 0.5\n'
            'batch_input = 0.05\nbatch_output = 0.25\n'
        )
        by_env = by_id.replace("[lanes.claude-1]", "[lanes.other]").replace("P90_OTHER_KEY", "P90_CLAUDE_1_KEY")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lanes.toml"
            for bad in (by_id, by_env):
                path.write_text(bad, encoding="utf-8")
                with self.assertRaisesRegex(ConfigError, "was removed from the factory"):
                    load_lanes(path)

    def test_claude_2_and_gemini_1_are_removed_and_refused(self) -> None:
        from p90.factory.lanes import key_free_env
        from p90.frame_label import LANES as FRAME_LANES

        cfg = load_lanes()
        cascade_lanes = {c.lane for tiers in load_cascade(cfg).values() for tier in tiers for c in tier}
        frame_lanes = {lid for lanes in FRAME_LANES.values() for lid in lanes}
        configured_envs = {lane.key_env for lane in cfg.lanes.values()}
        for lane_id, key_env, base_lane, model, toml in (
            (
                "claude-2", "P90_CLAUDE_2_KEY", CREDIT_CFG.lanes[CREDIT_A], "claude-haiku-5-5",
                '[lanes.claude-2]\nprovider = "anthropic"\nkind = "credit"\nbase_url = "https://api.anthropic.com"\n'
                'key_env = "P90_OTHER_KEY"\nmodels = ["claude-haiku-5-5"]\nbudget_usd = 10\n'
                '[[prices."claude-haiku-5-5"]]\neffective_from = 2026-11-30\ninput = 0.1\noutput = 0.5\n'
                'batch_input = 0.05\nbatch_output = 0.25\n',
            ),
            (
                "gemini-1", "P90_GEMINI_1_KEY", CREDIT_CFG.lanes[CREDIT_B], "gemini-3.8-flash",
                '[lanes.gemini-1]\nprovider = "gemini"\nkind = "credit"\nbase_url = "https://generativelanguage.googleapis.com"\n'
                'key_env = "P90_OTHER_KEY"\nmodels = ["gemini-3.8-flash"]\nbudget_usd = 10\n'
                '[[prices."gemini-3.8-flash"]]\neffective_from = 2026-11-30\ninput = 0.75\noutput = 3.75\n'
                'batch_input = 0.375\nbatch_output = 1.875\n',
            ),
        ):
            with self.subTest(lane_id):
                self.assertNotIn(lane_id, cfg.lanes)
                self.assertNotIn(key_env, configured_envs)
                self.assertNotIn(lane_id, cascade_lanes)
                self.assertNotIn(lane_id, frame_lanes)
                self.assertEqual(
                    refusal(replace(base_lane, id=lane_id), model, committed=D(0), worst=D(0), now=NOW),
                    ("disabled", f"lane {lane_id!r} was removed from the factory"),
                )
                self.assertEqual(
                    refusal(replace(base_lane, id="other", key_env=key_env), model, committed=D(0), worst=D(0), now=NOW),
                    ("disabled", f"lane 'other' uses {key_env}, a key that was removed from the factory"),
                )
                by_env = toml.replace(f"[lanes.{lane_id}]", "[lanes.other]").replace("P90_OTHER_KEY", key_env)
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "lanes.toml"
                    for bad in (toml, by_env):
                        path.write_text(bad, encoding="utf-8")
                        with self.assertRaisesRegex(ConfigError, "removed from the factory .owner"):
                            load_lanes(path)
        env = {
            "P90_CLAUDE_2_KEY": "sk-retired-claude-two",
            "P90_GEMINI_1_KEY": "sk-retired-gemini-one",
            "P90_STATE_DIR": "/tmp/p90-state-dir",
        }
        secrets = cfg.secrets(env)
        self.assertEqual(set(secrets), {"sk-retired-claude-two", "sk-retired-gemini-one"})
        stripped = key_free_env(secrets, env)
        self.assertNotIn("P90_CLAUDE_2_KEY", stripped)
        self.assertNotIn("P90_GEMINI_1_KEY", stripped)
        self.assertEqual(stripped["P90_STATE_DIR"], "/tmp/p90-state-dir")

    def test_synthetic_is_removed_and_refused(self) -> None:
        from p90.frame_label import LANES as FRAME_LANES

        cfg = load_lanes()
        self.assertNotIn("synthetic", cfg.lanes)
        self.assertNotIn("P90_SYNTHETIC_KEY", {lane.key_env for lane in cfg.lanes.values()})
        self.assertNotIn("synthetic", {c.lane for tiers in load_cascade(cfg).values() for tier in tiers for c in tier})
        self.assertNotIn("synthetic", {lid for lanes in FRAME_LANES.values() for lid in lanes})
        # A Lane built in code under the old id or key is refused at call time.
        for bad_lane, reason in (
            (replace(cfg.lanes["cursor-cli"], id="synthetic"), "lane 'synthetic' was removed from the factory"),
            (replace(cfg.lanes["openrouter"], id="other", key_env="P90_SYNTHETIC_KEY"),
             "lane 'other' uses P90_SYNTHETIC_KEY, a key that was removed from the factory"),
        ):
            with self.subTest(bad_lane.id):
                self.assertEqual(refusal(bad_lane, "x:free", committed=D(0), worst=D(0), now=NOW), ("disabled", reason))
        # A lanes.toml that adds it back, by id or by key, does not load.
        by_id = (
            '[lanes.synthetic]\nprovider = "openai"\nkind = "subscription"\nbase_url = "https://example.invalid/v1"\n'
            'key_env = "P90_OTHER_KEY"\nmodels = ["m"]\n'
        )
        by_env = by_id.replace("[lanes.synthetic]", "[lanes.other]").replace("P90_OTHER_KEY", "P90_SYNTHETIC_KEY")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lanes.toml"
            for bad in (by_id, by_env):
                path.write_text(bad, encoding="utf-8")
                with self.subTest(bad[:20]), self.assertRaisesRegex(ConfigError, "removed from the factory .owner"):
                    load_lanes(path)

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
