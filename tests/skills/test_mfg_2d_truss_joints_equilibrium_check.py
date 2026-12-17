"""Unit tests for skills/mfg-2d-truss-joints-equilibrium."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "mfg-2d-truss-joints-equilibrium"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_mfg_2d_truss_joints_equilibrium", SKILL_DIR / "scripts" / "render.py")
C = _load("c_mfg_2d_truss_joints_equilibrium", SKILL_DIR / "scripts" / "check.py")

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

    def test_null_payload_matches_empty_object_missing_fields(self) -> None:
        for rk, tid in R.KEY_TO_TASK.items():
            out_null = json.loads(R.render(json.dumps({"handler": tid, "input": {rk: None}}, separators=(",", ":"))))
            out_empty = json.loads(R.render(json.dumps({"handler": tid, "input": {rk: {}}}, separators=(",", ":"))))
            self.assertEqual(out_null["status"], "needs_more_data")
            self.assertTrue(out_null["missing"], msg=tid)
            self.assertEqual(out_null, out_empty, msg=tid)

    def test_r1_csv_and_physics_regressions(self) -> None:
        # 1. BOMA CSV/JSON parity when polygon is named "poly", and reject corrupt row starting with "poly"
        boma_csv = {"mfg-boma-office-ru-load-calc": {"method": "A", "polys_csv": "poly,role,area_sf\npoly,suite,1000\nS2,suite,2000"}}
        boma_json = {"mfg-boma-office-ru-load-calc": {"method": "A", "polys": [["poly", "suite", 1000], ["S2", "suite", 2000]]}}
        bc_out = json.loads(R.render(json.dumps({"handler": "mfg-boma-office-ru-load-calc", "input": boma_csv}, separators=(",", ":"))))
        bj_out = json.loads(R.render(json.dumps({"handler": "mfg-boma-office-ru-load-calc", "input": boma_json}, separators=(",", ":"))))
        self.assertEqual(bc_out, bj_out)
        self.assertEqual(bc_out["suite_count"], 2)
        self.assertEqual(bc_out["usable_total"], 3000)
        self.assertEqual(C.check_runtime(json.dumps(boma_csv), json.dumps(bc_out)), [])

        boma_bad = {"mfg-boma-office-ru-load-calc": {"method": "A", "polys_csv": "poly,role,area_sf\npoly,INVALID_ROLE,NOT_INT\nS2,suite,2000"}}
        bb_out = json.loads(R.render(json.dumps({"handler": "mfg-boma-office-ru-load-calc", "input": boma_bad}, separators=(",", ":"))))
        self.assertEqual(bb_out["status"], "invalid")
        self.assertEqual(C.check_runtime(json.dumps(boma_bad), json.dumps(bb_out)), [])

        # 2. BESS and BIM duplicate/corrupt first data rows fail closed
        bess_dup = {"mfg-bess-peak-shaving-dispatch": {"kwh": 100, "p_kw": 50, "soc_pct": 50, "limit_kw": 100, "rte_pct": 90, "rate_cents": 100, "intervals_csv": "kw\nkw\n120"}}
        bess_out = json.loads(R.render(json.dumps({"handler": "mfg-bess-peak-shaving-dispatch", "input": bess_dup}, separators=(",", ":"))))
        self.assertEqual(bess_out["status"], "invalid")
        self.assertEqual(C.check_runtime(json.dumps(bess_dup), json.dumps(bess_out)), [])

        bim_dup = {"mfg-bim-lod-parameter-audit": {"lod": 300, "elements_csv": "category,omniclass,uniclass,fire_rating,load_psf,has_tag\ncategory,x,y,bad,bad,bad\nwall,o1,u1,1,1,true"}}
        bim_out = json.loads(R.render(json.dumps({"handler": "mfg-bim-lod-parameter-audit", "input": bim_dup}, separators=(",", ":"))))
        self.assertEqual(bim_out["status"], "invalid")
        self.assertEqual(C.check_runtime(json.dumps(bim_dup), json.dumps(bim_out)), [])

        # 3. Cooling tower annual_gal uses 60 * hrs (not 60 * 24 * hrs)
        tower_in = {"mfg-cooling-tower-makeup-evap": {"heat": 5000000, "rng": 10, "coc": 500, "drift": 0, "wb": 78, "hrs": 1000}}
        tw_out = json.loads(R.render(json.dumps({"handler": "mfg-cooling-tower-makeup-evap", "input": tower_in}, separators=(",", ":"))))
        self.assertEqual(tw_out["status"], "valid")
        self.assertEqual(tw_out["makeup_gpm_milli"], 10000)
        self.assertEqual(tw_out["annual_gal"], 600000)
        self.assertEqual(C.check_runtime(json.dumps(tower_in), json.dumps(tw_out)), [])

        # 4. Control valve choked and unchoked vapor-pressure cases (term = p1*1000 - ff*pv)
        v_choked = {"mfg-control-valve-cv-cavitation": {"p1": 100, "p2": 20, "pv": 50, "pc": 3200, "sg": 1000, "fl": 90, "cvr": 70, "q": 500}}
        vc_out = json.loads(R.render(json.dumps({"handler": "mfg-control-valve-cv-cavitation", "input": v_choked}, separators=(",", ":"))))
        self.assertEqual(vc_out["dp_choked_milli"], 43538)
        self.assertTrue(vc_out["choked"])
        self.assertEqual(vc_out["cv_x100"], 7550)
        self.assertEqual(vc_out["stroke_pct"], 108)
        self.assertFalse(vc_out["ok"])
        self.assertEqual(C.check_runtime(json.dumps(v_choked), json.dumps(vc_out)), [])

        v_open = {"mfg-control-valve-cv-cavitation": {"p1": 100, "p2": 80, "pv": 10, "pc": 3200, "sg": 1000, "fl": 90, "cvr": 70, "q": 200}}
        vo_out = json.loads(R.render(json.dumps({"handler": "mfg-control-valve-cv-cavitation", "input": v_open}, separators=(",", ":"))))
        self.assertFalse(vo_out["choked"])
        self.assertTrue(vo_out["ok"])
        self.assertEqual(C.check_runtime(json.dumps(v_open), json.dumps(vo_out)), [])

if __name__ == "__main__":
    unittest.main()
