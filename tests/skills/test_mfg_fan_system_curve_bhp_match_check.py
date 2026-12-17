"""Unit tests for skills/mfg-fan-system-curve-bhp-match."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "mfg-fan-system-curve-bhp-match"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_mfg_fan_system_curve_bhp_match", SKILL_DIR / "scripts" / "render.py")
C = _load("c_mfg_fan_system_curve_bhp_match", SKILL_DIR / "scripts" / "check.py")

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

    def test_crest_curve_scs_volume_and_rigid_slab_regressions(self) -> None:
        def run_c(tid: str, payload: dict) -> dict:
            inp = {tid: payload}
            raw = json.dumps(inp, separators=(",", ":"))
            out = R.render(json.dumps({"handler": tid, "input": inp}, separators=(",", ":")))
            self.assertEqual(C.check_runtime(raw, out), [])
            return json.loads(out)

        vc1 = run_c("mfg-vertical-parabolic-curve-ssd", {"g1": 2, "g2": -2, "st": 500, "el": 100, "v": 50})
        self.assertEqual(vc1["hl_st"], 500)
        vc2 = run_c("mfg-vertical-parabolic-curve-ssd", {"g1": 0, "g2": -2, "st": 100, "el": 100, "v": 20})
        self.assertEqual(vc2["hl_st"], vc2["pvc"])
        vc3 = run_c("mfg-vertical-parabolic-curve-ssd", {"g1": 3, "g2": -2, "st": 1000, "el": 500, "v": 50})
        self.assertEqual((vc3["hl_st"] - vc3["pvc"], vc3["hl_st"]), (270, 1045))
        scs = run_c("mfg-scs-cn-runoff-tc-hydrograph", {"hsg": "A", "land_use": "impervious", "area_ac": 1, "P_hundredths": 120, "flow_len_ft": 100, "slope_permille": 10, "surface": "paved"})
        self.assertEqual(scs["runoff_vol_cf"], 3594)
        slab = run_c("mfg-rigid-concrete-pavement-slab", {"esal": 10000000, "k_pci": 200, "ec_psi": 4000000, "sc_psi": 650, "slab_len_in": 144, "slab_wid_in": 144})
        self.assertTrue(slab["dowel_ok"] and slab["ok"])

if __name__ == "__main__":
    unittest.main()
