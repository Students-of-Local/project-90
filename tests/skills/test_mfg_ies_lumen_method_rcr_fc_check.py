"""Unit tests for skills/mfg-ies-lumen-method-rcr-fc."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "mfg-ies-lumen-method-rcr-fc"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_mfg_ies_lumen_method_rcr_fc", SKILL_DIR / "scripts" / "render.py")
C = _load("c_mfg_ies_lumen_method_rcr_fc", SKILL_DIR / "scripts" / "check.py")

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

    def test_physics_regressions_catenary_lopa_hydro_earth(self) -> None:
        def run_case(tid: str, payload: dict) -> dict:
            inp = {tid: payload}
            raw = json.dumps(inp, separators=(",", ":"))
            out = R.render(json.dumps({"handler": tid, "input": inp}, separators=(",", ":")))
            self.assertEqual(C.check_runtime(raw, out), [])
            return json.loads(out)

        cat = run_case("mfg-overhead-line-catenary-sag", {"span": 1000, "w_mil": 1000, "ice_mil": 1500, "wind_mil": 500, "t_warm": 3000, "t_ice": 4000, "attach_ft": 50, "min_clr_ft": 20})
        self.assertEqual(cat["sag_ice_milli_ft"], 94849)
        lopa = run_case("mfg-lopa-sil-pfdavg-risk-check", {"freq_x100": 10, "tmel_x1e6": 50, "pfd1": 100000, "pfd2": 100000, "pfd3": 1000000, "indep": True})
        self.assertEqual(lopa["required_sif_sil"], 1)
        hyd = run_case("mfg-micro-hydro-penstock-yield", {"head_ft": 100, "dia_in": 120, "len_ft": 0, "eff_pct": 80, "min_q": 1, "flow_bins": [{"month": 1, "flow_cfs": 10, "hours": 8760}]})
        self.assertEqual(hyd["annual_mwh"], 593)
        sub = run_case("mfg-lateral-earth-ka-kp-surcharge", {"layers": "20,0,30,120", "tilt": 0, "water": 0, "surcharge": 0, "strip_q": 0, "strip_b": 1, "strip_x": 0})
        self.assertEqual(sub["thrust_plf"], 16260)
        coh = run_case("mfg-lateral-earth-ka-kp-surcharge", {"layers": "20,400,30,120", "tilt": 0, "water": 20, "surcharge": 0, "strip_q": 0, "strip_b": 1, "strip_x": 0})
        self.assertEqual(coh["thrust_plf"], 0)

if __name__ == "__main__":
    unittest.main()
