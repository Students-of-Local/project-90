"""Unit tests for skills/fin-tax-8606-backdoor-pro-rata."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fin-tax-8606-backdoor-pro-rata"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_fin_tax_8606_backdoor_pro_rata", SKILL_DIR / "scripts" / "render.py")
C = _load("c_fin_tax_8606_backdoor_pro_rata", SKILL_DIR / "scripts" / "check.py")

class TestSkillCheck(unittest.TestCase):
    def test_all_dev_cases_render_and_grade(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertGreaterEqual(len(rows), 20)
        for row in rows:
            env = json.dumps({"handler": row["task_id"], "input": json.loads(row["input"])}, separators=(",", ":"))
            out = R.render(env)
            self.assertEqual(C.check_runtime(row["input"], out), [], msg=row["id"])
            self.assertEqual(C.check_grade(row, out), [], msg=row["id"])

    def test_negative_mutations_fail_check(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        sample = next(r for r in rows if r["expected"]["status"] == "valid")
        bad = dict(sample["expected"])
        bad["status"] = "invalid"
        self.assertTrue(C.check_runtime(sample["input"], json.dumps(bad)))
        self.assertTrue(C.check_grade(sample, json.dumps(bad)))
        self.assertTrue(C.check_runtime(sample["input"], "not json"))

    def test_hardening_bad_shapes_and_types(self) -> None:
        for rk, tid in R.KEY_TO_TASK.items():
            for bad_payload, exp_status in ((None, "needs_more_data"), ([], "invalid"), ("str", "invalid"), ({"__unexpected__": 1}, "invalid")):
                raw = json.dumps({rk: bad_payload}, separators=(",", ":"))
                env = json.dumps({"handler": tid, "input": {rk: bad_payload}}, separators=(",", ":"))
                out = R.render(env)
                parsed = json.loads(out)
                self.assertEqual(parsed["status"], exp_status, msg=f"{tid}:{bad_payload!r}")
                self.assertEqual(C.check_runtime(raw, out), [])

    def test_golden_oasdi_cap_and_excess_credit(self) -> None:
        # 2024: 6.2% of $168,600 (16860000 cents) = 1045320 cents ($10,453.20)
        for yr, base, cap in ((2024, 16860000, 1045320), (2025, 17610000, 1091820), (2026, 18450000, 1143900)):
            payload = {"tax_year": yr, "wages_cents": [12000000, 12000000], "oasdi_withheld_cents": [744000, 744000]}
            raw = json.dumps({"fin-tax-excess-ss-sched3-line11": payload}, separators=(",", ":"))
            out = json.loads(R.render(json.dumps({"handler": "fin-tax-excess-ss-sched3-line11", "input": json.loads(raw)})))
            self.assertEqual(out["status"], "valid")
            self.assertEqual(out["wage_base_cents"], base)
            self.assertEqual(out["max_oasdi_cents"], cap)
            self.assertTrue(out["eligible"])
            self.assertEqual(out["excess_oasdi_credit_cents"], 1488000 - cap)
            self.assertEqual(C.check_runtime(raw, json.dumps(out)), [])

    def test_golden_defi_swap_conservation_of_basis(self) -> None:
        # Swap at FMV=100000, basis=80000, gas=5000 deducts gas once (gain=15000, basis_after=100000, gas_rolled=0).
        p1 = {"et": "swap", "fmv": 100000, "basis": 80000, "gas": 5000}
        raw1 = json.dumps({"fin-tax-crypto-defi-lp-swap": p1}, separators=(",", ":"))
        o1 = json.loads(R.render(json.dumps({"handler": "fin-tax-crypto-defi-lp-swap", "input": json.loads(raw1)})))
        self.assertEqual(o1["basis_cents"], 85000)
        self.assertEqual(o1["gain_cents"], 15000)
        self.assertEqual(o1["gas_rolled_cents"], 0)
        self.assertEqual(o1["basis_after_cents"], 100000)
        self.assertEqual(C.check_runtime(raw1, json.dumps(o1)), [])
        # Immediate follow-up disposal at unchanged FMV=100000, gas=0 yields 0 additional gain (net gain = 20000 - 5000 = 15000).
        p2 = {"et": "lp_remove", "fmv": 100000, "basis": o1["basis_after_cents"], "gas": 0}
        raw2 = json.dumps({"fin-tax-crypto-defi-lp-swap": p2}, separators=(",", ":"))
        o2 = json.loads(R.render(json.dumps({"handler": "fin-tax-crypto-defi-lp-swap", "input": json.loads(raw2)})))
        self.assertEqual(o1["gain_cents"] + o2["gain_cents"], (100000 - 80000) - 5000)
        self.assertEqual(C.check_runtime(raw2, json.dumps(o2)), [])

    def test_golden_espp_disqualifying_loss_and_qualifying(self) -> None:
        # Disqualifying disposition with sale_px < pur_fmv: W-2 = max(0, pur_fmv - price) * shares = 350000, basis = 1200000, cap loss = -300000
        dq = {"off_dt": "2024-01-01", "pur_dt": "2024-06-30", "sale_dt": "2024-07-15", "off_fmv": 10000, "pur_fmv": 12000, "price": 8500, "sale_px": 9000, "shares": 100}
        raw_dq = json.dumps({"fin-tax-espp-qual-disqual-3922": dq}, separators=(",", ":"))
        o_dq = json.loads(R.render(json.dumps({"handler": "fin-tax-espp-qual-disqual-3922", "input": json.loads(raw_dq)})))
        self.assertFalse(o_dq["qualifying"])
        self.assertEqual(o_dq["w2_income_cents"], 350000)
        self.assertEqual(o_dq["form_8949_basis_cents"], 1200000)
        self.assertEqual(o_dq["capital_gain_cents"], -300000)
        self.assertEqual(C.check_runtime(raw_dq, json.dumps(o_dq)), [])
        # Qualifying disposition caps ordinary income at min(off_fmv - price, sale_px - price) * shares
        ql = {"off_dt": "2022-01-01", "pur_dt": "2022-06-30", "sale_dt": "2024-07-15", "off_fmv": 10000, "pur_fmv": 12000, "price": 8500, "sale_px": 9000, "shares": 100}
        raw_ql = json.dumps({"fin-tax-espp-qual-disqual-3922": ql}, separators=(",", ":"))
        o_ql = json.loads(R.render(json.dumps({"handler": "fin-tax-espp-qual-disqual-3922", "input": json.loads(raw_ql)})))
        self.assertTrue(o_ql["qualifying"])
        self.assertEqual(o_ql["w2_income_cents"], 50000)
        self.assertEqual(o_ql["capital_gain_cents"], 0)
        self.assertEqual(C.check_runtime(raw_ql, json.dumps(o_ql)), [])

    def test_golden_iso_disqualifying_conservation_and_edb_rmd(self) -> None:
        # Disqualifying ISO gain above FMV: W-2 = 400000, basis8949 = 500000, regular_gain = 100000 (w2 + rg == 500000)
        p1 = {"lots": [{"shares": 100, "exercise_price_cents": 1000, "fmv_exercise_cents": 5000, "sale_price_cents": 6000, "sale_type": "disqualifying"}]}
        raw1 = json.dumps({"fin-tax-iso-amt-dual-basis-8949": p1}, separators=(",", ":"))
        o1 = json.loads(R.render(json.dumps({"handler": "fin-tax-iso-amt-dual-basis-8949", "input": json.loads(raw1)})))
        lot1 = o1["lots"][0]
        self.assertEqual(lot1["w2_income_cents"], 400000)
        self.assertEqual(lot1["form_8949_basis_cents"], 500000)
        self.assertEqual(lot1["regular_gain_cents"], 100000)
        self.assertEqual(lot1["w2_income_cents"] + lot1["regular_gain_cents"], 500000)
        self.assertEqual(C.check_runtime(raw1, json.dumps(o1)), [])
        # Disqualifying ISO sold below FMV (IRC 422(c)(2) cap): sale=3000 -> W-2=200000, basis8949=300000, rg=0
        p2 = {"lots": [{"shares": 100, "exercise_price_cents": 1000, "fmv_exercise_cents": 5000, "sale_price_cents": 3000, "sale_type": "disqualifying"}]}
        raw2 = json.dumps({"fin-tax-iso-amt-dual-basis-8949": p2}, separators=(",", ":"))
        o2 = json.loads(R.render(json.dumps({"handler": "fin-tax-iso-amt-dual-basis-8949", "input": json.loads(raw2)})))
        lot2 = o2["lots"][0]
        self.assertEqual(lot2["w2_income_cents"], 200000)
        self.assertEqual(lot2["form_8949_basis_cents"], 300000)
        self.assertEqual(lot2["regular_gain_cents"], 0)
        self.assertEqual(C.check_runtime(raw2, json.dumps(o2)), [])
        # EDB life-expectancy stretch requires annual RMD regardless of death_after_rbd
        for post in (False, True):
            p3 = {"beneficiary_class": "eligible_designated", "death_after_rbd": post, "life_expectancy_years": 25, "balance_cents": 50000000}
            raw3 = json.dumps({"fin-tax-inherited-ira-10yr-rule": p3}, separators=(",", ":"))
            o3 = json.loads(R.render(json.dumps({"handler": "fin-tax-inherited-ira-10yr-rule", "input": json.loads(raw3)})))
            self.assertEqual(o3["rule"], "stretch_life_expectancy")
            self.assertEqual(o3["annual_rmd_floor_cents"], 2000000)
            self.assertEqual(C.check_runtime(raw3, json.dumps(o3)), [])

    def test_cli_entrypoints(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        case = rows[0]
        env = json.dumps({"handler": case["task_id"], "input": json.loads(case["input"])}, separators=(",", ":"))
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ef, cf, of = tdp / "env.json", tdp / "case.json", tdp / "out.json"
            ef.write_text(env, encoding="utf-8")
            cf.write_text(json.dumps(case), encoding="utf-8")
            pr = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "render.py"), "--input", str(ef)], capture_output=True, text=True, check=True)
            of.write_text(pr.stdout, encoding="utf-8")
            for mode in ("runtime", "grade"):
                pc = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "check.py"), "--mode", mode, "--case", str(cf), "--output", str(of)], capture_output=True, text=True, check=True)
                self.assertEqual(pc.stdout.strip(), "PASS")

    def test_null_payload_matches_empty_object_missing_fields(self) -> None:
        for rk, tid in R.KEY_TO_TASK.items():
            out_null = json.loads(R.render(json.dumps({"handler": tid, "input": {rk: None}}, separators=(",", ":"))))
            out_empty = json.loads(R.render(json.dumps({"handler": tid, "input": {rk: {}}}, separators=(",", ":"))))
            self.assertEqual(out_null["status"], "needs_more_data")
            self.assertTrue(out_null["missing"], msg=tid)
            self.assertEqual(out_null, out_empty, msg=tid)

if __name__ == "__main__":
    unittest.main()
