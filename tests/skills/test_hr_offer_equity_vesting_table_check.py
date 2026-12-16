"""Unit tests for hr-offer-equity-vesting-table (15 HR comp, equity & PTO standards)."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL_DIR = REPO / "skills" / "hr-offer-equity-vesting-table"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("hr15a_render", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("hr15a_check", SKILL_DIR / "scripts" / "check.py")


def _run_both(obj: dict) -> dict:
    raw = json.dumps(obj, separators=(",", ":"))
    rk = next(iter(obj))
    handler = RENDER.KEY_TO_TASK[rk]
    env = json.dumps({"handler": handler, "input": obj}, separators=(",", ":"))
    out_str = RENDER.render(env)
    errs = CHECK.check_runtime(raw, out_str)
    assert not errs, f"runtime errors: {errs}"
    return json.loads(out_str)


class TestHrOfferEquityVestingTable(unittest.TestCase):
    def test_all_dev_cases_render_and_grade(self) -> None:
        dev_path = SKILL_DIR / "evals" / "dev.jsonl"
        rows = [json.loads(line) for line in dev_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(rows), 71)
        seen_tasks: set[str] = set()
        for row in rows:
            inp_obj = json.loads(row["input"])
            rk = next(iter(inp_obj))
            handler = RENDER.KEY_TO_TASK[rk]
            self.assertEqual(row["task_id"], handler)
            seen_tasks.add(handler)
            env = json.dumps({"handler": handler, "input": inp_obj}, separators=(",", ":"))
            out_str = RENDER.render(env)
            self.assertEqual(CHECK.check_runtime(row["input"], out_str), [], row["id"])
            self.assertEqual(CHECK.check_grade(row, out_str), [], row["id"])
        self.assertEqual(len(seen_tasks), 15)

    def test_independent_hand_controls_offer_and_equity(self) -> None:
        res = _run_both({"hr_vest_ledger": {"total_shares": 1000, "total_months": 48, "cliff_months": 12, "cadence": "monthly"}})
        self.assertEqual(res["cliff_shares"], 250)
        self.assertEqual(res["tranche_count"], 37)
        self.assertEqual(res["sum_shares"], 1000)
        self.assertEqual([t["shares"] for t in res["tranches"][1:7]], [20] * 6)
        self.assertEqual([t["shares"] for t in res["tranches"][7:]], [21] * 30)

        r_tie1 = _run_both({"hr_clawback": {"bonus_cents": 5, "term_months": 2, "method": "pro_rata", "term_month": 1}})
        self.assertEqual(r_tie1["selected_repayment_cents"], 2)
        self.assertTrue(r_tie1["full_vest_zero_verified"])
        r_tie2 = _run_both({"hr_clawback": {"bonus_cents": 7, "term_months": 2, "method": "pro_rata", "term_month": 1}})
        self.assertEqual(r_tie2["selected_repayment_cents"], 4)

        r_ote = _run_both({"hr_ote_ramp": {
            "base_cents": 12000000, "target_var_cents": 12000000, "ote_cents": 24000000,
            "draw_type": "recoverable", "monthly_draw_cents": 800000, "ramp_months": 3,
            "monthly_earned_comm_cents": [200000, 500000, 1000000, 1200000, 1500000, 1000000, 900000, 900000, 900000, 900000, 900000, 900000],
        }})
        self.assertTrue(r_ote["ote_reconciled"])
        self.assertTrue(r_ote["cash_reconciled"])
        self.assertEqual(r_ote["months"][2]["draw_repaid_cents"], 200000)
        self.assertEqual(r_ote["months"][2]["var_payout_cents"], 800000)
        self.assertEqual(r_ote["months"][3]["draw_repaid_cents"], 700000)
        self.assertEqual(r_ote["months"][3]["ending_draw_balance_cents"], 0)
        self.assertEqual(r_ote["ending_draw_balance_cents"], 0)

        r_fy = _run_both({"hr_fy1_bonus": {
            "hire_date": "2024-07-01", "fy_start": "2024-01-01", "fy_end": "2024-12-31",
            "cutoff_date": "2024-07-01", "base_salary_cents": 10000000, "target_bonus_bp": 1000,
        }})
        self.assertTrue(r_fy["eligible"])
        self.assertEqual(r_fy["fy_total_days"], 366)
        self.assertEqual(r_fy["eligible_days"], 184)
        self.assertEqual(r_fy["prorated_bonus_cents"], 502732)

        r_hr = _run_both({"hr_hourly_fte": {
            "hourly_rate_cents": 3000, "weekly_hours_tenths": 375,
            "stated_fte_bp": 9375, "stated_annual_cents": 5850001, "stated_classification": "non_exempt",
        }})
        self.assertEqual(r_hr["derived_fte_bp"], 9375)
        self.assertEqual(r_hr["expected_annual_cents"], 5850000)
        self.assertTrue(r_hr["parity_within_1_cent"])
        self.assertTrue(r_hr["all_checks_passed"])

    def test_independent_hand_controls_comp_and_pto(self) -> None:
        r_cr = _run_both({"hr_compa_ratio": {"employees": [
            {"emp_id": "A", "salary_cents": 8000000, "band_min_cents": 9000000, "band_mid_cents": 10000000, "band_max_cents": 11000000},
        ]}})
        self.assertEqual(r_cr["employees"][0]["compa_ratio_bp"], 8000)
        self.assertEqual(r_cr["employees"][0]["range_penetration_bp"], -5000)
        self.assertEqual(r_cr["employees"][0]["outlier_flag"], "green_circle")

        r_rg = _run_both({"hr_rg_fix": {"employees": [
            {"emp_id": "G", "salary_cents": 8500000, "band_min_cents": 9000000, "band_max_cents": 12000000, "merit_bp": 400},
            {"emp_id": "C", "salary_cents": 11800000, "band_min_cents": 9000000, "band_max_cents": 12000000, "merit_bp": 300},
            {"emp_id": "R", "salary_cents": 12500000, "band_min_cents": 9000000, "band_max_cents": 12000000, "merit_bp": 300},
        ]}})
        self.assertEqual(r_rg["employees"][0]["base_raise_cents"], 500000)
        self.assertEqual(r_rg["employees"][0]["new_base_cents"], 9000000)
        self.assertEqual(r_rg["employees"][1]["base_raise_cents"], 200000)
        self.assertEqual(r_rg["employees"][1]["lump_sum_cents"], 154000)
        self.assertEqual(r_rg["employees"][2]["base_raise_cents"], 0)
        self.assertEqual(r_rg["employees"][2]["lump_sum_cents"], 375000)

        r_ref = _run_both({"hr_refresh_grant": {"vwap_30d_cents": 100, "employees": [
            {"emp_id": "E1", "level_target_cents": 300, "rating_mult_bp": 5000, "unvested_overhang_cents": 0, "overhang_credit_bp": 0},
            {"emp_id": "E2", "level_target_cents": 500, "rating_mult_bp": 5000, "unvested_overhang_cents": 0, "overhang_credit_bp": 0},
        ]}})
        self.assertEqual(r_ref["employees"][0]["refresh_shares"], 2)
        self.assertEqual(r_ref["employees"][1]["refresh_shares"], 2)

        r_mp = _run_both({"hr_merit_pool": {
            "dept_budget_bp": 400, "cycle_start": "2026-01-01", "cycle_end": "2026-12-31",
            "matrix_bp": {"meets": {"low": 500, "mid": 300, "high": 100}},
            "employees": [
                {"emp_id": "L", "salary_cents": 9499999, "band_mid_cents": 10000000, "rating": "meets", "hire_date": "2025-01-01"},
                {"emp_id": "M1", "salary_cents": 9500000, "band_mid_cents": 10000000, "rating": "meets", "hire_date": "2025-01-01"},
                {"emp_id": "M2", "salary_cents": 10500000, "band_mid_cents": 10000000, "rating": "meets", "hire_date": "2025-01-01"},
                {"emp_id": "H", "salary_cents": 10500001, "band_mid_cents": 10000000, "rating": "meets", "hire_date": "2025-01-01"},
                {"emp_id": "FUT", "salary_cents": 90000000, "band_mid_cents": 10000000, "rating": "meets", "hire_date": "2027-02-01"},
            ],
        }})
        self.assertEqual([e["compa_bucket"] for e in r_mp["employees"]], ["low", "mid", "mid", "high", "high"])
        self.assertEqual(r_mp["total_base_salary_cents"], 130000000)
        self.assertEqual(r_mp["eligible_base_salary_cents"], 40000000)
        self.assertEqual(r_mp["approved_merit_pool_cents"], 1600000)

        r_nonleap = _run_both({"hr_tenure_stepup": {
            "hire_date": "2020-02-29", "period_start": "2023-02-24", "period_end": "2023-03-09",
            "tiers": [{"min_years": 0, "period_grant_hundredths": 350}, {"min_years": 3, "period_grant_hundredths": 500}],
        }})
        self.assertTrue(r_nonleap["crossed_tier"])
        self.assertEqual(r_nonleap["tier_segments"], [
            {"min_years": 0, "days": 5, "period_grant_hundredths": 350},
            {"min_years": 3, "days": 9, "period_grant_hundredths": 500},
        ])
        self.assertEqual(r_nonleap["prorated_grant_hundredths"], 446)

        r_leap = _run_both({"hr_tenure_stepup": {
            "hire_date": "2020-02-29", "period_start": "2024-02-25", "period_end": "2024-03-09",
            "tiers": [{"min_years": 0, "period_grant_hundredths": 400}, {"min_years": 4, "period_grant_hundredths": 650}],
        }})
        self.assertEqual(r_leap["tier_segments"], [
            {"min_years": 0, "days": 4, "period_grant_hundredths": 400},
            {"min_years": 4, "days": 10, "period_grant_hundredths": 650},
        ])
        self.assertEqual(r_leap["prorated_grant_hundredths"], 579)

    def test_csv_modes_quoting_and_hardening_regressions(self) -> None:
        # 1. PTO rollover CSV with embedded CR, LF, comma, and quote in emp_id + leading zero preservation
        csv_in = (
            "emp_id,policy,cap_tenths,beginning_tenths,accrued_tenths,used_tenths\r\n"
            '"E1\rA",cap_and_forfeit,00500,200,450,050\r\n'
            '"E2\n""B"", Jr.",cap_and_payout,400,100,500,100\r\n'
            "E3,unlimited,,0,300,0\r\n"
        )
        r_pto = _run_both({"hr_pto_rollover": {"employees_csv": csv_in}})
        self.assertEqual(r_pto["status"], "valid")
        expected_csv = (
            "emp_id,policy,pre_sweep_tenths,rollover_tenths,forfeited_tenths,payout_tenths,reconciled\n"
            '"E1\rA",cap_and_forfeit,600,500,100,0,true\n'
            '"E2\n""B"", Jr.",cap_and_payout,500,400,0,100,true\n'
            "E3,unlimited,300,300,0,0,true\n"
        )
        self.assertEqual(r_pto["rollover_csv"], expected_csv)
        # JSON mode omits rollover_csv
        r_pto_j = _run_both({"hr_pto_rollover": {"employees": [
            {"emp_id": "E3", "policy": "unlimited", "cap_tenths": None, "beginning_tenths": 0, "accrued_tenths": 300, "used_tenths": 0},
        ]}})
        self.assertNotIn("rollover_csv", r_pto_j)

        # 2. 5000-digit cap in CSV rejected cleanly (no ValueError from int_max_str_digits)
        huge_cap = "9" * 5000
        r_huge = _run_both({"hr_pto_rollover": {
            "employees_csv": f"emp_id,policy,cap_tenths,beginning_tenths,accrued_tenths,used_tenths\nE1,cap_and_forfeit,{huge_cap},100,100,0\n",
        }})
        self.assertEqual(r_huge["status"], "invalid")

        # 3. Leading zeros with 5000 zeros + "42" succeeds cleanly
        lz_cap = ("0" * 5000) + "42"
        r_lz = _run_both({"hr_pto_rollover": {
            "employees_csv": f"emp_id,policy,cap_tenths,beginning_tenths,accrued_tenths,used_tenths\nE1,cap_and_forfeit,{lz_cap},20,50,10\n",
        }})
        self.assertEqual(r_lz["status"], "valid")
        self.assertEqual(r_lz["employees"][0]["rollover_tenths"], 42)
        self.assertEqual(r_lz["employees"][0]["forfeited_tenths"], 18)

        # 4. Reject stray quotes, bare CR outside quotes, blank records, duplicate keys, unused invalid bands
        for bad_csv in (
            'emp_id,hire_date\nE"1,2026-09-01\n',
            'emp_id,hire_date\n"E1"x,2026-09-01\n',
            "emp_id,hire_date\nE1,2026-09-01\rE2,2026-09-02\n",
            "emp_id,hire_date\nE1,2026-09-01\n\n",
            "emp_id,hire_date\n\nE1,2026-09-01\n",
            "emp_id,hire_date\nE1,2026-09-01\nE1,2026-09-02\n",
        ):
            r_bad = _run_both({"hr_q4_elig": {
                "merit_cutoff_date": "2026-10-01", "bonus_cutoff_date": "2026-11-01",
                "employees_csv": bad_csv,
            }})
            self.assertEqual(r_bad["status"], "invalid", bad_csv)

        # Unused invalid band row rejected
        r_ub = _run_both({"hr_compa_ratio": {
            "employees_csv": "emp_id,level,geo,salary_cents\nE1,L4,US,10000000\n",
            "bands_csv": "level,geo,band_min_cents,band_mid_cents,band_max_cents\nL4,US,9000000,10000000,11000000\nL9,EU,15000000,12000000,10000000\n",
        }})
        self.assertEqual(r_ub["status"], "invalid")

        # Duplicate composite (level,geo) rejected
        r_db = _run_both({"hr_compa_ratio": {
            "employees_csv": "emp_id,level,geo,salary_cents\nE1,L4,US,10000000\n",
            "bands_csv": "level,geo,band_min_cents,band_mid_cents,band_max_cents\nL4,US,9000000,10000000,11000000\nL4,US,9100000,10100000,11100000\n",
        }})
        self.assertEqual(r_db["status"], "invalid")

        # 5. Non-ASCII Unicode digits in dates rejected cleanly
        for bad_dt in ("\u00b2024-01-01", "\uff12\uff10\uff12\uff14-01-01"):
            r_ud = _run_both({"hr_fy1_bonus": {
                "hire_date": bad_dt, "fy_start": "2024-01-01", "fy_end": "2024-12-31",
                "cutoff_date": "2024-10-01", "base_salary_cents": 10000000, "target_bonus_bp": 1000,
            }})
            self.assertEqual(r_ud["status"], "invalid", bad_dt)

        # 6. Unhashable scheduled_weekdays items rejected cleanly (no TypeError)
        for bad_wd in ([{"day": "Mon"}], [["Mon"]], ["Mon", {"x": 1}]):
            r_uw = _run_both({"hr_holiday_prorate": {
                "fte_bp": 6000, "full_holiday_hours_tenths": 80,
                "scheduled_weekdays": bad_wd,
                "holidays": [{"name": "New Year", "date": "2026-01-01"}],
            }})
            self.assertEqual(r_uw["status"], "invalid", bad_wd)

    def test_negative_mutations_fail_check(self) -> None:
        dev_path = SKILL_DIR / "evals" / "dev.jsonl"
        rows = [json.loads(line) for line in dev_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        mutated = 0
        seen_routes: set[str] = set()
        for row in rows:
            exp = row["expected"]
            tid = exp["task_id"]
            if exp["status"] != "valid" or tid in seen_routes:
                continue
            seen_routes.add(tid)
            bad = copy.deepcopy(exp)
            perturbed = False
            for k, v in bad.items():
                if type(v) is int:
                    bad[k] = v + 1
                    perturbed = True
                    break
            self.assertTrue(perturbed, tid)
            bad_str = json.dumps(bad, separators=(",", ":"), sort_keys=True)
            self.assertTrue(CHECK.check_runtime(row["input"], bad_str), f"runtime accepted mutation on {tid}")
            self.assertTrue(CHECK.check_grade(row, bad_str), f"grade accepted mutation on {tid}")
            mutated += 1
        self.assertEqual(mutated, 15)

    def test_strict_json_and_type_hardening(self) -> None:
        dup = '{"handler":"hr-offer-equity-vesting-table","input":{"hr_vest_ledger":{"total_shares":100,"total_shares":200,"total_months":12,"cliff_months":0,"cadence":"monthly"}}}'
        with self.assertRaises(ValueError):
            RENDER.render(dup)
        r_bool = _run_both({"hr_vest_ledger": {"total_shares": True, "total_months": 12, "cliff_months": 0, "cadence": "monthly"}})
        self.assertEqual(r_bool["status"], "invalid")
        bad_env = json.dumps({
            "handler": "hr-offer-signon-clawback-sched",
            "input": {"hr_vest_ledger": {"total_shares": 100, "total_months": 12, "cliff_months": 0, "cadence": "monthly"}},
        })
        with self.assertRaises(ValueError):
            RENDER.render(bad_env)
        raw = '{"hr_vest_ledger":{"total_shares":1000,"total_months":48,"cliff_months":12,"cadence":"monthly"}}'
        good = _run_both(json.loads(raw))
        bad_bool = copy.deepcopy(good)
        bad_bool["reconciled"] = 1
        self.assertTrue(CHECK.check_runtime(raw, json.dumps(bad_bool)))

    def test_cli_entrypoints(self) -> None:
        obj = {"hr_pto_rollover": {"employees": [
            {"emp_id": "CLI1", "policy": "cap_and_forfeit", "cap_tenths": 500, "beginning_tenths": 200, "accrued_tenths": 600, "used_tenths": 150},
        ]}}
        raw = json.dumps(obj, separators=(",", ":"))
        env = json.dumps({"handler": "hr-pto-carryover-yearend-sweep", "input": obj}, separators=(",", ":"))
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            env_f = tdp / "env.json"
            out_f = tdp / "out.json"
            case_f = tdp / "case.json"
            env_f.write_text(env, encoding="utf-8")
            p1 = subprocess.run(
                [sys.executable, str(SKILL_DIR / "scripts" / "render.py"), "--input", str(env_f)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(p1.returncode, 0, p1.stderr)
            out_f.write_text(p1.stdout, encoding="utf-8")
            case_f.write_text(json.dumps({"id": "cli1", "input": raw, "expected": json.loads(p1.stdout)}), encoding="utf-8")
            p2 = subprocess.run(
                [sys.executable, str(SKILL_DIR / "scripts" / "check.py"), "grade", "--case", str(case_f), "--output", str(out_f)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(p2.returncode, 0, p2.stdout + p2.stderr)


if __name__ == "__main__":
    unittest.main()
