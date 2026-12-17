"""Unit tests for skills/hr-401k-safeharbor-trueup-calc."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "hr-401k-safeharbor-trueup-calc"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_hr_401k_safeharbor_trueup_calc", SKILL_DIR / "scripts" / "render.py")
C = _load("c_hr_401k_safeharbor_trueup_calc", SKILL_DIR / "scripts" / "check.py")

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

    def test_r1_safeharbor_w2c_aca_harbors_and_matrix(self) -> None:
        # Zero deferral -> 0 match, and overpayment clamps true_up to 0
        for p, ytd, fm, tu in (([[10000000, 0]], 0, 0, 0), ([[10000000, 500000]], 500000, 400000, 0)):
            raw = json.dumps({"hr-401k-safeharbor-trueup-calc": {"paychecks": p, "ytd_match_cents": ytd}}, separators=(",", ":"))
            out = json.loads(R.render(json.dumps({"handler": "hr-401k-safeharbor-trueup-calc", "input": json.loads(raw)})))
            self.assertEqual((out["full_match_cents"], out["true_up_cents"]), (fm, tu))
            self.assertEqual(C.check_runtime(raw, json.dumps(out)), [])
        # Downward W-2c amendment with negative 941-X adjustments
        raw_w2c = json.dumps({"hr-tax-w2c-amendment-diff": {"ow": 1000000, "cw": 900000, "of": 200000, "cf": 180000, "osw": 1000000, "csw": 900000, "ost": 62000, "cst": 55800, "omw": 1000000, "cmw": 900000, "omt": 14500, "cmt": 13050, "xf": -20000, "xs": -6200, "xm": -1450}}, separators=(",", ":"))
        out_w2c = json.loads(R.render(json.dumps({"handler": "hr-tax-w2c-amendment-diff", "input": json.loads(raw_w2c)})))
        self.assertEqual(out_w2c["status"], "valid")
        self.assertEqual(out_w2c["fit_adjustment"], -20000)
        self.assertEqual(C.check_runtime(raw_w2c, json.dumps(out_w2c)), [])
        # IRS 1095-C Line 16 safe harbors: 2F=W-2, 2G=FPL, 2H=Rate of Pay
        for payload, want in (
            ({"cost_cents": 15000, "fpl_monthly_cents": 100000, "rate_pay_monthly_cents": 250000, "w2_box1_annual_cents": 2000000}, "2H"),
            ({"cost_cents": 15000, "fpl_monthly_cents": 100000, "rate_pay_monthly_cents": 100000, "w2_box1_annual_cents": 4000000}, "2F"),
            ({"cost_cents": 15000, "fpl_monthly_cents": 300000, "rate_pay_monthly_cents": 100000, "w2_box1_annual_cents": 1000000}, "2G"),
        ):
            raw_h = json.dumps({"hr-aca-affordability-3-harbors": payload}, separators=(",", ":"))
            out_h = json.loads(R.render(json.dumps({"handler": "hr-aca-affordability-3-harbors", "input": json.loads(raw_h)})))
            self.assertEqual(out_h["best_code"], want)
            self.assertEqual(C.check_runtime(raw_h, json.dumps(out_h)), [])
        # IRS 1095-C Line 14/16 matrix: 1A+2C valid, 1H+2F invalid
        for l14, l16, want_st in (("1A", "2C", "valid"), ("1H", "2F", "invalid"), ("1H", "2C", "invalid")):
            raw_m = json.dumps({"hr-aca-1095c-line14-16-matrix": {"month": 1, "line14": l14, "line16": l16}}, separators=(",", ":"))
            out_m = json.loads(R.render(json.dumps({"handler": "hr-aca-1095c-line14-16-matrix", "input": json.loads(raw_m)})))
            self.assertEqual(out_m["status"], want_st)
            self.assertEqual(C.check_runtime(raw_m, json.dumps(out_m)), [])

    def test_r2_w4_step2_exempt_secure2_parity_ichra(self) -> None:
        def run(tid, d):
            raw = json.dumps({tid: d}, separators=(",", ":"))
            out = json.loads(R.render(json.dumps({"handler": tid, "input": json.loads(raw)})))
            self.assertEqual(C.check_runtime(raw, json.dumps(out)), [])
            return out
        # W-4 step2 halves brackets + deduction
        o1 = run("hr-tax-w4-2020-bracket-check", {"gross": 500000, "pretax": 0, "periods": 26, "status": "mfj", "step2": True, "step3": 0, "step4a": 0, "step4b": 0, "step4c": 0, "withheld": 79763})
        self.assertEqual((o1["annual_tax"], o1["expected_withholding"], o1["match"]), (2073850, 79763, True))
        # W-4 exempt active through Feb 15 and when newly renewed
        self.assertTrue(run("hr-tax-w4-exempt-feb15-expire", {"year": 2026, "prior_exempt": True, "renewed": False, "as_of": "2026-01-20"})["exempt_active"])
        self.assertTrue(run("hr-tax-w4-exempt-feb15-expire", {"year": 2026, "prior_exempt": False, "renewed": True, "as_of": "2026-03-01"})["exempt_active"])
        # SECURE 2.0 rejects age < 50 catchup
        self.assertEqual(run("hr-401k-secure2-high-earner-roth", {"fica_wages_cents": 20000000, "age": 40, "catchup_cents": 750000})["status"], "invalid")
        # ACA Rule of Parity 4-week floor and strict brk > prior
        self.assertTrue(run("hr-aca-13wk-break-parity-rule", {"events": [{"emp": "E1", "prior": 2, "brk": 2, "edu": False}]})["results"][0]["continuing"])
        self.assertTrue(run("hr-aca-13wk-break-parity-rule", {"events": [{"emp": "E1", "prior": 6, "brk": 6, "edu": False}]})["results"][0]["continuing"])
        self.assertFalse(run("hr-aca-13wk-break-parity-rule", {"events": [{"emp": "E1", "prior": 4, "brk": 5, "edu": False}]})["results"][0]["continuing"])
        # ICHRA codes 1L (affordable) vs 1R (unaffordable)
        self.assertEqual(run("hr-aca-ichra-age-zip-afford", {"age": 40, "zip": "10001", "allowance_cents": 10000, "income_monthly_cents": 300000})["code"], "1R")
        self.assertEqual(run("hr-aca-ichra-age-zip-afford", {"age": 40, "zip": "10001", "allowance_cents": 100000, "income_monthly_cents": 300000})["code"], "1L")
        # 1095-C Line 15 floored at 0
        self.assertEqual(run("hr-aca-1095c-line15-flex-credit", {"premium_cents": 10000, "health_flex_credit_cents": 15000, "nonhealth_flex_credit_cents": 0, "optout_cents": 0})["line15_cents"], 0)

    def test_no_verbatim_handler_duplication(self) -> None:
        import inspect
        for tid in R.HANDLERS:
            rb = "\n".join(inspect.getsource(R.HANDLERS[tid]).splitlines()[1:])
            cb = "\n".join(inspect.getsource(C.VERIFIERS[tid]).splitlines()[1:])
            self.assertNotEqual(rb, cb, msg=f"verbatim clone on {tid}")

if __name__ == "__main__":
    unittest.main()
