"""Unit tests for skills/fin-pf-mortgage-escrow-analysis."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fin-pf-mortgage-escrow-analysis"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_fin_pf_mortgage_escrow_analysis", SKILL_DIR / "scripts" / "render.py")
C = _load("c_fin_pf_mortgage_escrow_analysis", SKILL_DIR / "scripts" / "check.py")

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

    def test_escrow_respa_minimum_balance_and_required_deposit(self) -> None:
        raw_over = json.dumps({"fin-pf-mortgage-escrow-analysis": {"tax_annual_cents": 600000, "insurance_annual_cents": 600000, "tax_month": 6, "insurance_month": 6, "start_balance_cents": 0, "deposit_cents": 100000}}, separators=(",", ":"))
        out_over = json.loads(R.render(json.dumps({"handler": "fin-pf-mortgage-escrow-analysis", "input": json.loads(raw_over)})))
        self.assertEqual((out_over["required_monthly_deposit_cents"], out_over["minimum_balance_cents"], out_over["shortage_cents"], out_over["cushion_compliant"]), (100000, -600000, 800000, False))
        self.assertEqual(C.check_runtime(raw_over, json.dumps(out_over)), [])
        raw_ok = json.dumps({"fin-pf-mortgage-escrow-analysis": {"tax_annual_cents": 600000, "insurance_annual_cents": 600000, "tax_month": 6, "insurance_month": 6, "start_balance_cents": 800000, "deposit_cents": 100000}}, separators=(",", ":"))
        out_ok = json.loads(R.render(json.dumps({"handler": "fin-pf-mortgage-escrow-analysis", "input": json.loads(raw_ok)})))
        self.assertEqual((out_ok["minimum_balance_cents"], out_ok["shortage_cents"], out_ok["surplus_cents"], out_ok["cushion_compliant"]), (200000, 0, 0, True))
        self.assertEqual(C.check_runtime(raw_ok, json.dumps(out_ok)), [])

if __name__ == "__main__":
    unittest.main()
