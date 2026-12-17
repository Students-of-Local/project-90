"""Unit tests for skills/fin-fpa-insurance-combined-ratio."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fin-fpa-insurance-combined-ratio"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_fin_fpa_insurance_combined_ratio", SKILL_DIR / "scripts" / "render.py")
C = _load("c_fin_fpa_insurance_combined_ratio", SKILL_DIR / "scripts" / "check.py")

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

    def test_nacha_admin_return_codes_control(self) -> None:
        # 4% R01 (NSF) returns are NOT administrative returns (only R02/R03/R04 are administrative under NACHA rules)
        raw = json.dumps({"fin_gl_ach_nacha": {"total_debits": 1000, "returns": [{"code": "R01", "count": 40}, {"code": "R02", "count": 10}]}})
        out = json.loads(R.render(json.dumps({"handler": "fin-gl-ach-nacha-return-rate", "input": json.loads(raw)})))
        self.assertEqual(C.check_runtime(raw, json.dumps(out)), [])
        self.assertEqual(out["administrative_returns"], 10)
        self.assertEqual(out["administrative_bps"], 100)
        self.assertEqual(out["administrative_breach"], 0)
        self.assertEqual(out["overall_returns"], 50)
        self.assertEqual(out["overall_bps"], 500)

    def test_manifest_honesty_probes_execute(self) -> None:
        mf = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        for probe_env, probe_obj in zip(mf["honesty_probe_inputs"], mf["verification"]["honesty_probes"]):
            out = R.render(probe_env)
            self.assertEqual(C.check_runtime(probe_obj["input"], out), [])

    def test_payroll_cap_year_reset_and_solar_irr_controls(self) -> None:
        # 24-month span crossing Jan 1 must reset OASDI and FUTA wage bases in Year 2 (double 1-year tax)
        raw1 = json.dumps({"loaded_payroll_cap_model": {"sal": 24000000, "start": "2026-01-01", "end": "2027-12-31", "pfi": 0, "fcap": 17610000, "pfu": 0, "fucap": 700000, "mbp": 0, "med": 0}})
        out1 = json.loads(R.render(json.dumps({"handler": "fin-fpa-loaded-payroll-cap-model", "input": json.loads(raw1)})))
        self.assertEqual(C.check_runtime(raw1, json.dumps(out1)), [])
        self.assertEqual(out1["oasdi_cents"], 2 * 1091820)
        self.assertEqual(out1["futa_cents"], 2 * 42000)
        # Solar PPA escalation at 10 cents/kWh + 200 bps must compound instead of collapsing to 0%
        raw2 = json.dumps({"solar_irr": {"cap_kw": 1000, "yield_kwh": 1500, "ppa_cents": 10, "esc_bps": 200, "om_cents": 1000000, "capex_cents": 150000000, "itc_bps": 3000, "basis_bps": 8500, "tax_bps": 2100}})
        out2 = json.loads(R.render(json.dumps({"handler": "fin-fpa-solar-ppa-project-irr", "input": json.loads(raw2)})))
        self.assertEqual(C.check_runtime(raw2, json.dumps(out2)), [])
        self.assertGreater(out2["total_revenue_cents"], out2["total_kwh"] * 10)

if __name__ == "__main__":
    unittest.main()
