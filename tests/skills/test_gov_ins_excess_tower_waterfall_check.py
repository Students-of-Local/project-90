"""Unit tests for gov-ins-excess-tower-waterfall (15 insurance actuarial & claims standards)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import random
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "gov-ins-excess-tower-waterfall"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("ins15a_render", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("ins15a_check", SKILL_DIR / "scripts" / "check.py")


class TestIns15aCheck(unittest.TestCase):
    def _roundtrip(self, tid: str, rk: str, pl: dict) -> dict:
        raw = json.dumps({rk: pl}, separators=(",", ":"))
        env = json.dumps({"handler": tid, "input": {rk: pl}}, separators=(",", ":"))
        out_s = RENDER.render(env)
        self.assertEqual(CHECK.check_runtime(raw, out_s), [], f"{tid}: {pl}")
        return json.loads(out_s)

    def test_all_eval_cases_and_negative_mutations(self) -> None:
        for split, n_exp in (("dev", 61), ("heldout", 60)):
            rows = [
                json.loads(line)
                for line in (SKILL_DIR / "evals" / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertEqual(len(rows), n_exp)
            for row in rows:
                env = json.dumps({"handler": row["task_id"], "input": json.loads(row["input"])}, separators=(",", ":"))
                out_s = RENDER.render(env)
                self.assertEqual(CHECK.check_runtime(row["input"], out_s), [], row["id"])
                self.assertEqual(CHECK.check_grade(row, out_s), [], row["id"])
                bad = json.loads(out_s)
                bad["status"] = "corrupted"
                bad_s = json.dumps(bad, separators=(",", ":"))
                self.assertTrue(CHECK.check_runtime(row["input"], bad_s), row["id"])
                self.assertTrue(CHECK.check_grade(row, bad_s), row["id"])

    def test_exact_actuarial_identities_and_waterfalls(self) -> None:
        # 1. Excess tower eroding vs non-eroding pro-rata ALAE exact tie-out
        for mode in ("eroding", "non_eroding_pro_rata"):
            o_t = self._roundtrip("gov-ins-excess-tower-waterfall", "ins_excess_tower", {
                "indemnity_loss_cents": 250000, "alae_defense_cents": 30001, "alae_mode": mode,
                "sir_or_deductible_cents": 50000,
                "layers": [
                    {"layer_id": "L1", "attachment_cents": 50000, "limit_cents": 100000},
                    {"layer_id": "L2", "attachment_cents": 150000, "limit_cents": 200000},
                ],
            })
            self.assertTrue(o_t["tieout_ok"])

        # 2. Other insurance equal-shares water-filling exhaustion + remainder tie-break
        o_eq = self._roundtrip("gov-ins-other-ins-prorata-split", "ins_other_ins_split", {
            "covered_loss_cents": 100001, "method": "equal_shares",
            "policies": [
                {"policy_id": "A", "limit_cents": 20000},
                {"policy_id": "B", "limit_cents": 60000},
                {"policy_id": "C", "limit_cents": 60000},
            ],
        })
        by_p = {r["policy_id"]: r["share_cents"] for r in o_eq["policies"]}
        self.assertEqual(by_p, {"A": 20000, "B": 40001, "C": 40000})
        self.assertTrue(o_eq["tieout_ok"])

        # 3. Debris 5% extra allowance activates ONLY when Coverage A is exhausted
        o_d1 = self._roundtrip("gov-ins-debris-tree-removal-cap", "ins_debris_tree", {
            "cov_a_limit_cents": 1000000, "base_dwelling_loss_cents": 900000,
            "debris_invoice_cents": 100000, "trees": [],
        })
        self.assertFalse(o_d1["extra_debris_activated"])
        o_d2 = self._roundtrip("gov-ins-debris-tree-removal-cap", "ins_debris_tree", {
            "cov_a_limit_cents": 1000000, "base_dwelling_loss_cents": 950000,
            "debris_invoice_cents": 100000, "trees": [],
        })
        self.assertTrue(o_d2["extra_debris_activated"])
        self.assertEqual(o_d2["extra_debris_payout_cents"], 50000)

        # 4. Wind deductible computed on building limit (not loss), enforcing flat floor
        o_w = self._roundtrip("gov-ins-wind-pct-deductible", "ins_wind_ded", {
            "building_limit_cents": 10000000, "wind_deductible_bp": 200,
            "min_flat_deductible_cents": 250000, "gross_wind_loss_cents": 1000000,
        })
        self.assertEqual(o_w["pct_deductible_cents"], 200000)
        self.assertEqual(o_w["applied_deductible_cents"], 250000)
        self.assertTrue(o_w["floor_binding"])
        self.assertEqual(o_w["approved_payout_cents"], 750000)

        # 5. BF IBNR exact recurring-fraction tieout (CDF = 1.5 -> 1 - 1/1.5 = 1/3)
        o_bf = self._roundtrip("gov-ins-bf-ibnr-reserve-blend", "ins_bf_ibnr", {
            "accident_years": [{"ay": 2025, "earned_premium_cents": 300000, "elr_bp": 5000, "reported_loss_cents": 80000, "cdf_bp": 15000}]
        })
        self.assertEqual(o_bf["accident_years"][0]["bf_ibnr_cents"], 50000)
        self.assertTrue(o_bf["tieout_ok"])

    def test_randomized_parity_sweep_and_malformed_envelopes(self) -> None:
        rng = random.Random(20261220)
        for _ in range(100):
            o1 = self._roundtrip("gov-ins-indicated-rate-change", "ins_rate_indication", {
                "current_loss_ratio_bp": rng.randint(2000, 9500),
                "loss_trend_factor_bp": rng.randint(9500, 12000),
                "premium_trend_factor_bp": rng.randint(9500, 11500),
                "lae_load_bp": rng.randint(0, 2500),
                "fixed_expense_bp": rng.randint(0, 1500),
                "variable_expense_bp": rng.randint(500, 3000),
                "profit_contingency_bp": rng.randint(0, 1000),
            })
            self.assertEqual(o1["status"], "valid")
            o2 = self._roundtrip("gov-ins-other-ins-prorata-split", "ins_other_ins_split", {
                "covered_loss_cents": rng.randint(0, 500000),
                "method": rng.choice(["pro_rata_limits", "equal_shares"]),
                "policies": [
                    {"policy_id": "P1", "limit_cents": rng.randint(10000, 200000)},
                    {"policy_id": "P2", "limit_cents": rng.randint(10000, 200000)},
                    {"policy_id": "P3", "limit_cents": rng.randint(10000, 200000)},
                ],
            })
            self.assertTrue(o2["tieout_ok"])
            o3 = self._roundtrip("gov-ins-retro-rating-minmax-calc", "ins_retro_rating", {
                "standard_premium_cents": rng.randint(100000, 5000000),
                "basic_premium_factor_bp": rng.randint(1500, 3500),
                "lcf_bp": rng.randint(10500, 12500),
                "tax_multiplier_bp": rng.randint(10000, 10800),
                "min_retro_factor_bp": 5000,
                "max_retro_factor_bp": 13500,
                "losses_cents": [rng.randint(0, 2000000) for _ in range(3)],
            })
            self.assertIn(o3["clamp_state"], ("min_clamped", "max_clamped", "unclamped"))
        self.assertTrue(CHECK.check_runtime('{"ins_wind_ded":{}}', "not json"))
        with self.assertRaises(ValueError):
            RENDER.render('{"handler":"gov-ins-wind-pct-deductible","input":{"ins_rental_cap":{}}}')


if __name__ == "__main__":
    unittest.main()
