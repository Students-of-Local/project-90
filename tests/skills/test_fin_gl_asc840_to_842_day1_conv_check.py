"""Unit tests for fin-gl-asc840-to-842-day1-conv (15 GAAP/IFRS technical GL standards)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import random
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fin-gl-asc840-to-842-day1-conv"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("gl15c_render", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("gl15c_check", SKILL_DIR / "scripts" / "check.py")


class TestGl15cCheck(unittest.TestCase):
    def _roundtrip(self, tid: str, rk: str, pl: dict) -> dict:
        raw = json.dumps({rk: pl}, separators=(",", ":"))
        env = json.dumps({"handler": tid, "input": {rk: pl}}, separators=(",", ":"))
        out_s = RENDER.render(env)
        self.assertEqual(CHECK.check_runtime(raw, out_s), [], f"{tid}: {pl}")
        return json.loads(out_s)

    def test_all_eval_cases_and_negative_mutations(self) -> None:
        for split, n_exp in (("dev", 64), ("heldout", 60)):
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

    def test_gaap_ifrs_invariants_and_boundaries(self) -> None:
        # 1. ASC 323 equity-method zero floor suspends losses only; excess distributions become excess_dividend_income_cents
        o1 = self._roundtrip(
            "fin-gl-equity-method-asc323",
            "gl_asc323_eq",
            {"ownership_bp": 4000, "beginning_carrying_cents": 100000, "investee_net_income_cents": -500000, "investee_dividends_cents": 20000, "basis_diff_amort_cents": 10000, "interco_unrealized_profit_cents": 0},
        )
        self.assertEqual(o1["ending_carrying_cents"], 0)
        self.assertEqual(o1["suspended_loss_cents"], 110000)
        self.assertEqual(o1["excess_dividend_income_cents"], 8000)
        self.assertTrue(o1["je_balanced"])
        o1b = self._roundtrip(
            "fin-gl-equity-method-asc323",
            "gl_asc323_eq",
            {"ownership_bp": 5000, "beginning_carrying_cents": 20, "investee_net_income_cents": 0, "investee_dividends_cents": 100, "basis_diff_amort_cents": 0, "interco_unrealized_profit_cents": 0},
        )
        self.assertEqual(o1b["suspended_loss_cents"], 0)
        self.assertEqual(o1b["recognized_equity_earnings_cents"], 0)
        self.assertEqual(o1b["excess_dividend_income_cents"], 30)
        self.assertEqual(o1b["ending_carrying_cents"], 0)
        self.assertTrue(o1b["je_balanced"])

        # 2. ASC 715 pension funded status change == employer_contrib - npbc - net_oci_change
        o2 = self._roundtrip(
            "fin-gl-pension-asc715-npbc-oci",
            "gl_asc715_pension",
            {"begin_pbo_cents": 4000000, "begin_plan_assets_cents": 3500000, "service_cost_cents": 250000, "discount_rate_bp": 525, "eroa_rate_bp": 675, "actual_return_cents": 290000, "amort_psc_cents": 15000, "amort_gain_loss_cents": -5000, "employer_contrib_cents": 320000, "benefits_paid_cents": 180000, "actuarial_loss_pbo_cents": -75000},
        )
        self.assertTrue(o2["funded_status_tieout_ok"])
        self.assertTrue(o2["je_balanced"])

        # 3. ASC 450 probable with no best_estimate accrues range minimum; reasonably_possible accrues 0
        o3 = self._roundtrip(
            "fin-gl-legal-loss-asc450-range",
            "gl_asc450_legal",
            {"claims": [{"claim_id": "A", "likelihood": "probable", "min_loss_cents": 120000, "max_loss_cents": 300000, "best_estimate_cents": None}, {"claim_id": "B", "likelihood": "reasonably_possible", "min_loss_cents": 50000, "max_loss_cents": 200000, "best_estimate_cents": None}]},
        )
        self.assertEqual(o3["total_accrued_cents"], 120000)
        self.assertEqual(o3["total_additional_exposure_cents"], 380000)

        # 4. ASC 835-30 debt OID + issuance costs derive true constant periodic yield even when supplied rate is wild
        o4 = self._roundtrip(
            "fin-gl-debt-issuance-oid-amort",
            "gl_debt_oid",
            {"par_value_cents": 10000000, "oid_discount_cents": 175000, "issuance_costs_cents": 75000, "stated_rate_bp": 500, "effective_rate_bp": 585, "periods_per_year": 2, "num_periods": 6},
        )
        self.assertTrue(o4["reconciles_to_par"])
        self.assertTrue(o4["all_jes_balanced"])
        self.assertEqual(o4["ending_carrying_cents"], 10000000)
        o4b = self._roundtrip(
            "fin-gl-debt-issuance-oid-amort",
            "gl_debt_oid",
            {"par_value_cents": 10000, "oid_discount_cents": 100, "issuance_costs_cents": 0, "stated_rate_bp": 100, "effective_rate_bp": 5000, "periods_per_year": 1, "num_periods": 4},
        )
        self.assertFalse(o4b["supplied_rate_consistent"])
        self.assertTrue(all(r["interest_expense_cents"] > 0 and r["discount_amort_cents"] >= 0 and r["je_balanced"] for r in o4b["schedule"]))
        self.assertTrue(o4b["reconciles_to_par"])
        # Exact half-bp boundary ties (1.5bp -> 2 half-even; 2.5bp -> 2 half-even)
        o4t1 = self._roundtrip(
            "fin-gl-debt-issuance-oid-amort",
            "gl_debt_oid",
            {"par_value_cents": 20003, "oid_discount_cents": 3, "issuance_costs_cents": 0, "stated_rate_bp": 0, "effective_rate_bp": 0, "periods_per_year": 1, "num_periods": 1},
        )
        self.assertEqual(o4t1["derived_effective_rate_bp"], 2)
        o4t2 = self._roundtrip(
            "fin-gl-debt-issuance-oid-amort",
            "gl_debt_oid",
            {"par_value_cents": 20005, "oid_discount_cents": 5, "issuance_costs_cents": 0, "stated_rate_bp": 0, "effective_rate_bp": 0, "periods_per_year": 1, "num_periods": 1},
        )
        self.assertEqual(o4t2["derived_effective_rate_bp"], 2)

        # 4b. PPA net stepdown splits into DTA > 0 and DTL == 0
        o_ppa = self._roundtrip(
            "fin-gl-ppa-goodwill-opening-bs",
            "gl_asc805_ppa",
            {"consideration_transferred_cents": 1000, "nci_fv_cents": 0, "previously_held_equity_fv_cents": 0, "net_tangible_book_cents": 900, "tangible_fv_stepup_cents": -100, "identifiable_intangibles_fv_cents": 0, "tax_rate_bp": 2500},
        )
        self.assertEqual(o_ppa["deferred_tax_asset_cents"], 25)
        self.assertEqual(o_ppa["deferred_tax_liability_cents"], 0)
        self.assertEqual(o_ppa["goodwill_cents"], 175)
        self.assertTrue(o_ppa["opening_bs_tieout_ok"])

        # 5. ASC 410-30 30-year environmental discounting Fraction vs Decimal(500) exact parity
        o5 = self._roundtrip(
            "fin-gl-env-remediation-410-30",
            "gl_asc410_30_env",
            {"outflows": [{"year_no": y, "cash_outflow_cents": 100000 * y} for y in range(1, 31)], "discount_allowed": True, "risk_free_rate_bp": 437, "prior_accrued_cents": 1000000},
        )
        self.assertTrue(o5["discounted"])
        self.assertTrue(o5["je_balanced"])

    def test_randomized_parity_sweep_and_malformed_envelopes(self) -> None:
        rng = random.Random(20261217)
        for _ in range(100):
            # Pension funded-status & JE parity
            bpbo = rng.randint(500000, 10**8)
            bpa = rng.randint(500000, 10**8)
            bp = rng.randint(0, min(bpbo, bpa) // 2)
            o_pn = self._roundtrip("fin-gl-pension-asc715-npbc-oci", "gl_asc715_pension", {
                "begin_pbo_cents": bpbo, "begin_plan_assets_cents": bpa, "service_cost_cents": rng.randint(0, 500000),
                "discount_rate_bp": rng.randint(0, 1500), "eroa_rate_bp": rng.randint(0, 1500),
                "actual_return_cents": rng.randint(-100000, 500000), "amort_psc_cents": rng.randint(-50000, 50000),
                "amort_gain_loss_cents": rng.randint(-50000, 50000), "employer_contrib_cents": rng.randint(0, 500000),
                "benefits_paid_cents": bp, "actuarial_loss_pbo_cents": rng.randint(-100000, 200000),
            })
            self.assertTrue(o_pn["funded_status_tieout_ok"])
            self.assertTrue(o_pn["je_balanced"])
            # Earnout Fraction vs Decimal(500)
            p1 = rng.randint(0, 10000)
            o_eo = self._roundtrip("fin-gl-ma-earnout-asc805-fv", "gl_asc805_earnout", {
                "scenarios": [{"scenario_id": "A", "prob_bp": p1, "payout_cents": rng.randint(0, 10**8)}, {"scenario_id": "B", "prob_bp": 10000 - p1, "payout_cents": rng.randint(0, 10**8)}],
                "discount_rate_bp": rng.randint(0, 2500), "years_to_settlement": rng.randint(1, 10), "prior_liability_cents": rng.randint(0, 10**8),
            })
            self.assertTrue(o_eo["je_balanced"])
            # PPA opening BS tieout
            o_pp = self._roundtrip("fin-gl-ppa-goodwill-opening-bs", "gl_asc805_ppa", {
                "consideration_transferred_cents": rng.randint(1, 10**9), "nci_fv_cents": rng.randint(0, 10**8),
                "previously_held_equity_fv_cents": rng.randint(0, 10**8), "net_tangible_book_cents": rng.randint(-10**8, 10**9),
                "tangible_fv_stepup_cents": rng.randint(-10**7, 10**8), "identifiable_intangibles_fv_cents": rng.randint(0, 10**8),
                "tax_rate_bp": rng.randint(0, 4000),
            })
            self.assertTrue(o_pp["opening_bs_tieout_ok"])
        self.assertTrue(CHECK.check_runtime('{"gl_nci_roll":{}}', "not json"))
        with self.assertRaises(ValueError):
            RENDER.render('{"handler":"fin-gl-nci-consolidation-roll","input":{"gl_asc805_ppa":{}}}')


if __name__ == "__main__":
    unittest.main()
