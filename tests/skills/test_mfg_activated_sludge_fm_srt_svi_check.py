"""Unit tests for skills/mfg-activated-sludge-fm-srt-svi."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "mfg-activated-sludge-fm-srt-svi"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_mfg_activated_sludge_fm_srt_svi", SKILL_DIR / "scripts" / "render.py")
C = _load("c_mfg_activated_sludge_fm_srt_svi", SKILL_DIR / "scripts" / "check.py")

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

    def test_manifest_honesty_probes_execute(self) -> None:
        mf = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        for probe_env, probe_obj in zip(mf["honesty_probe_inputs"], mf["verification"]["honesty_probes"]):
            out = R.render(probe_env)
            self.assertEqual(C.check_runtime(probe_obj["input"], out), [])

    def test_r1_epa503_chemigation_pivot_and_cems_controls(self) -> None:
        # 1. EPA 503 time-temp (minutes vs days) + Table 2 cumulative metal limits
        o1 = {"mfg-biosolids-part503-class-ab": {"temp_c": 50, "time_days": 1, "vs_in_pct": 70, "vs_out_pct": 40, "metal_code": "lead", "metal_mg_kg": 100, "dry_tons_per_ha": 10}}
        r1 = json.loads(R.render(json.dumps({"handler": "mfg-biosolids-part503-class-ab", "input": o1})))
        self.assertEqual(C.check_runtime(json.dumps(o1), json.dumps(r1)), [])
        self.assertFalse(r1["time_temp_ok"])
        o1b = {"mfg-biosolids-part503-class-ab": {"temp_c": 55, "time_days": 10, "vs_in_pct": 70, "vs_out_pct": 40, "metal_code": "zinc", "metal_mg_kg": 2000, "dry_tons_per_ha": 100}}
        r1b = json.loads(R.render(json.dumps({"handler": "mfg-biosolids-part503-class-ab", "input": o1b})))
        self.assertEqual(C.check_runtime(json.dumps(o1b), json.dumps(r1b)), [])
        self.assertTrue(r1b["metal_cumulative_ok"])

        # 2. Chemigation gph -> gpm (/60)
        o2 = {"mfg-chemigation-backflow-ppm-qa": {"injector_gph": 6, "pivot_gpm": 1000, "tank_ai_pct": 50, "label_max_ppm": 100, "last_check_date": "2026-05-01", "run_date": "2026-05-10", "max_age_days": 30}}
        r2 = json.loads(R.render(json.dumps({"handler": "mfg-chemigation-backflow-ppm-qa", "input": o2})))
        self.assertEqual(C.check_runtime(json.dumps(o2), json.dumps(r2)), [])
        self.assertEqual(r2["solution_ppm"], 50)
        self.assertEqual(r2["ppm_ok"], 1)

        # 3. Center pivot gross depth (27154 gal/acre-in)
        o3 = {"mfg-center-pivot-depth-speed": {"gpm": 800, "radius_ft": 1320, "timer_pct": 50, "eff_pct": 85, "corner_acres": 0}}
        r3 = json.loads(R.render(json.dumps({"handler": "mfg-center-pivot-depth-speed", "input": o3})))
        self.assertEqual(C.check_runtime(json.dumps(o3), json.dumps(r3)), [])
        self.assertEqual(r3["gross_in_x100"], 65)

        # 4. CEMS RATA two-tailed 95% t_0.025 + |CC| in RA numerator
        o4 = {"mfg-cems-rata-24hr-drift-audit": {"ref_ppm": [100] * 9, "stack_ppm": [80, 84, 88, 92, 100, 108, 112, 116, 120], "span_ppm": 200, "zero_pre_ppm": 0, "zero_post_ppm": 0, "span_pre_ppm": 200, "span_post_ppm": 200, "part75": 1}}
        r4 = json.loads(R.render(json.dumps({"handler": "mfg-cems-rata-24hr-drift-audit", "input": o4})))
        self.assertEqual(C.check_runtime(json.dumps(o4), json.dumps(r4)), [])
        self.assertEqual(r4["cc_ppm"], 11)
        self.assertEqual(r4["ra_pct_x100"], 1100)
        self.assertEqual(r4["ra_ok"], 0)

if __name__ == "__main__":
    unittest.main()
