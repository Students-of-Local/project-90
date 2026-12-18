"""Unit tests for skills/hr-aca-4980h-98pct-exempt-cert."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "hr-aca-4980h-98pct-exempt-cert"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_hr_aca_4980h_98pct_exempt_cert", SKILL_DIR / "scripts" / "render.py")
C = _load("c_hr_aca_4980h_98pct_exempt_cert", SKILL_DIR / "scripts" / "check.py")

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

    def test_golden_shrinkage_erisa_and_4980h_gating(self) -> None:
        # 1. Partial shrinkage (< scheduled_minutes) is valid; exceeding scheduled_minutes is invalid
        tid_sh = "hr-wfm-interval-shrinkage-audit"
        pay_ok = {"scheduled_minutes": 480, "pto_minutes": 30, "sick_minutes": 0, "training_minutes": 30, "meeting_minutes": 30, "coaching_minutes": 0}
        out_ok = R.render(json.dumps({"handler": tid_sh, "input": {tid_sh: pay_ok}}))
        self.assertEqual(C.check_runtime(json.dumps({tid_sh: pay_ok}), out_ok), [])
        self.assertEqual(json.loads(out_ok)["status"], "valid")
        pay_over = {**pay_ok, "pto_minutes": 450}
        out_over = R.render(json.dumps({"handler": tid_sh, "input": {tid_sh: pay_over}}))
        self.assertEqual(C.check_runtime(json.dumps({tid_sh: pay_over}), out_over), [])
        self.assertEqual(json.loads(out_over)["status"], "invalid")

        # 2. ERISA 80-120 transition rule tests current-year participant count, not prior year
        tid_er = "hr-ben-erisa-5500-100-count"
        pay_500 = {"active": 500, "cobra": 0, "account_balance": 0, "prior_year_count": 90}
        out_500 = R.render(json.dumps({"handler": tid_er, "input": {tid_er: pay_500}}))
        self.assertEqual(C.check_runtime(json.dumps({tid_er: pay_500}), out_500), [])
        d500 = json.loads(out_500)
        self.assertTrue(d500["audit_required"])
        self.assertFalse(d500["transition_rule_applied"])
        pay_110 = {"active": 110, "cobra": 0, "account_balance": 0, "prior_year_count": 90}
        out_110 = R.render(json.dumps({"handler": tid_er, "input": {tid_er: pay_110}}))
        self.assertEqual(C.check_runtime(json.dumps({tid_er: pay_110}), out_110), [])
        d110 = json.loads(out_110)
        self.assertFalse(d110["audit_required"])
        self.assertTrue(d110["transition_rule_applied"])

        # 3. IRC 4980H(a)/(b) mutually exclusive gating + subsidized>0 trigger + (a) cap on (b)
        tid_aca = "hr-aca-95pct-4980h-exposure"
        pay_b = {"ft_total": 100, "offered": 96, "subsidized": 5, "a_rate": 24167, "b_rate": 36250}
        out_b = R.render(json.dumps({"handler": tid_aca, "input": {tid_aca: pay_b}}))
        self.assertEqual(C.check_runtime(json.dumps({tid_aca: pay_b}), out_b), [])
        db = json.loads(out_b)
        self.assertTrue(db["compliant"])
        self.assertTrue(db["exposed"])
        self.assertEqual(db["a_cents"], 0)
        self.assertEqual(db["b_cents"], 5 * 36250)
        pay_a = {"ft_total": 100, "offered": 80, "subsidized": 5, "a_rate": 24167, "b_rate": 36250}
        out_a = R.render(json.dumps({"handler": tid_aca, "input": {tid_aca: pay_a}}))
        self.assertEqual(C.check_runtime(json.dumps({tid_aca: pay_a}), out_a), [])
        da = json.loads(out_a)
        self.assertFalse(da["compliant"])
        self.assertTrue(da["exposed"])
        self.assertEqual(da["a_cents"], 70 * 24167)
        self.assertEqual(da["b_cents"], 0)
        pay_zero = {"ft_total": 100, "offered": 80, "subsidized": 0, "a_rate": 24167, "b_rate": 36250}
        out_zero = R.render(json.dumps({"handler": tid_aca, "input": {tid_aca: pay_zero}}))
        self.assertEqual(C.check_runtime(json.dumps({tid_aca: pay_zero}), out_zero), [])
        dz = json.loads(out_zero)
        self.assertFalse(dz["exposed"])
        self.assertEqual((dz["a_cents"], dz["b_cents"]), (0, 0))

if __name__ == "__main__":
    unittest.main()
