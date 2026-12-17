"""Unit tests for skills/fin-tax-4684-fema-disaster-loss."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fin-tax-4684-fema-disaster-loss"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_fin_tax_4684_fema_disaster_loss", SKILL_DIR / "scripts" / "render.py")
C = _load("c_fin_tax_4684_fema_disaster_loss", SKILL_DIR / "scripts" / "check.py")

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
            for bad_payload in (None, [], "str", {"__unexpected__": 1}):
                raw = json.dumps({rk: bad_payload}, separators=(",", ":"))
                env = json.dumps({"handler": tid, "input": {rk: bad_payload}}, separators=(",", ":"))
                out = R.render(env)
                self.assertEqual(C.check_runtime(raw, out), [])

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

    def test_marginal_rate_bps_no_dollar_quantization(self) -> None:
        for w in (100000, 100002):
            raw = json.dumps({"fin-tax-marginal-vs-eff-rate": {"filing_status": "single", "wage_income": w, "pre_tax_deferral": 0, "investment_income": 0, "ss_benefits": 0, "children": 0, "state_rate_bps": 500}}, separators=(",", ":"))
            out = json.loads(R.render(json.dumps({"handler": "fin-tax-marginal-vs-eff-rate", "input": json.loads(raw)})))
            self.assertEqual(out["status"], "valid")
            self.assertEqual(out["marginal_rate_bps"], 3465)
            self.assertEqual(C.check_runtime(raw, json.dumps(out)), [])

    def test_r2_amt_8949_sched_a_mlp_statutory(self) -> None:
        def run(tid, d):
            raw = json.dumps({tid: d}, separators=(",", ":"))
            out = json.loads(R.render(json.dumps({"handler": tid, "input": json.loads(raw)})))
            self.assertEqual(C.check_runtime(raw, json.dumps(out)), [])
            return out
        # MFJ 6251 28% threshold $232,600 + Form 8801 MTC excludes SALT
        o1 = run("fin-tax-6251-amt-iso-exemption", {"ti": 300000, "salt": 10000, "iso": 200000, "regtax": 60000, "fstat": "mfj"})
        self.assertEqual((o1["tentative"], o1["amt"]), (100824, 40824))
        o2 = run("fin-tax-6251-amt-iso-exemption", {"ti": 200000, "salt": 100000, "iso": 0, "regtax": 40000, "fstat": "single"})
        self.assertEqual((o2["amt"], o2["credit"]), (15718, 0))
        # Form 8949 Code B sign: proceeds - reported + adj == corrected_gain
        o3 = run("fin-tax-rsu-sell-to-cover-8949", {"shares_vested": 100, "vest_fmv_cents": 10000, "shares_sold": 40, "sale_px_cents": 10000, "reported_basis_cents": 0})
        self.assertEqual(o3["code_b_adjustment_cents"], -400000)
        self.assertEqual(o3["proceeds_cents"] - 0 + o3["code_b_adjustment_cents"], o3["corrected_gain_cents"])
        # Schedule A MFS $375k mortgage debt cap
        o4 = run("fin-tax-sched-a-salt-mort-cap", {"mfs": True, "agi": 150000, "medical_expenses": 0, "state_local_taxes": 8000, "mortgage_interest": 36000, "acquisition_debt": 600000, "charity_cash": 0})
        self.assertEqual(o4["mortgage_deduction"], 22500)
        # IRC 751 hot assets recognized in full with offsetting capital loss
        o5 = run("fin-tax-mlp-k1-751-ubti-basis", {"begin_basis": 100000, "cash_distributions": 20000, "ordinary_loss": 0, "sale_proceeds": 90000, "sec751_hot": 30000, "ubti": 0})
        self.assertEqual((o5["ordinary_751"], o5["lt_gain"]), (30000, -20000))

    def test_no_verbatim_handler_duplication(self) -> None:
        import inspect
        for tid in R.HANDLERS:
            rb = "\n".join(inspect.getsource(R.HANDLERS[tid]).splitlines()[1:])
            cb = "\n".join(inspect.getsource(C.VERIFIERS[tid]).splitlines()[1:])
            self.assertNotEqual(rb, cb, msg=f"verbatim clone on {tid}")

    def test_rmd_optional_spouse_and_sched_a_charity_60pct_cap(self) -> None:
        for sp_case in (
            {"prior_balance": 500000, "owner_dob": "1950-05-01", "spouse_dob": None, "rmd_year": 2026, "amount_distributed": 20000, "corrected_timely": 0},
            {"prior_balance": 500000, "owner_dob": "1950-05-01", "rmd_year": 2026, "amount_distributed": 20000, "corrected_timely": 0},
        ):
            raw = json.dumps({"fin-tax-rmd-uniform-joint-life": sp_case}, separators=(",", ":"))
            out = json.loads(R.render(json.dumps({"handler": "fin-tax-rmd-uniform-joint-life", "input": json.loads(raw)})))
            self.assertEqual((out["status"], out["spouse_age"]), ("valid", -1))
            self.assertEqual(C.check_runtime(raw, json.dumps(out)), [])
        raw_c = json.dumps({"fin-tax-sched-a-salt-mort-cap": {"mfs": False, "agi": 100000, "medical_expenses": 0, "state_local_taxes": 0, "mortgage_interest": 0, "acquisition_debt": 0, "charity_cash": 60000, "charity_property": 30000}}, separators=(",", ":"))
        out_c = json.loads(R.render(json.dumps({"handler": "fin-tax-sched-a-salt-mort-cap", "input": json.loads(raw_c)})))
        self.assertEqual(out_c["charity_deduction"], 60000)
        self.assertEqual(C.check_runtime(raw_c, json.dumps(out_c)), [])

if __name__ == "__main__":
    unittest.main()
