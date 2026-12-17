"""Unit tests for skills/mfg-dbe-mbe-wbe-participation."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "mfg-dbe-mbe-wbe-participation"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_mfg_dbe_mbe_wbe_participation", SKILL_DIR / "scripts" / "render.py")
C = _load("c_mfg_dbe_mbe_wbe_participation", SKILL_DIR / "scripts" / "check.py")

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

    def test_r1_physics_regressions(self) -> None:
        # 1. Sewage ejector scour velocity >= 2.1 ft/s exact comparison (SKILL.md example = 15.32 ft/s -> scour_ok=True)
        tdh_ok = {"mfg-sewage-ejector-pump-tdh-calc": {"static_lift_ft": 15, "friction_head_ft": 5, "inflow_gpm": 30, "pump_gpm": 150, "pipe_d_in": 2}}
        to = json.loads(R.render(json.dumps({"handler": "mfg-sewage-ejector-pump-tdh-calc", "input": tdh_ok}, separators=(",", ":"))))
        self.assertEqual(to["velocity_fps"], 15)
        self.assertTrue(to["scour_ok"])
        self.assertEqual(C.check_runtime(json.dumps(tdh_ok), json.dumps(to)), [])

        tdh_lo = {"mfg-sewage-ejector-pump-tdh-calc": {"static_lift_ft": 15, "friction_head_ft": 5, "inflow_gpm": 5, "pump_gpm": 20, "pipe_d_in": 2}}
        tlo = json.loads(R.render(json.dumps({"handler": "mfg-sewage-ejector-pump-tdh-calc", "input": tdh_lo}, separators=(",", ":"))))
        self.assertEqual(tlo["velocity_fps"], 2)
        self.assertFalse(tlo["scour_ok"])
        self.assertEqual(C.check_runtime(json.dumps(tdh_lo), json.dumps(tlo)), [])

        # 2. Driven pile ENR allowable capacity: 2*E / (set_mils + 100), invariant to stroke_in at fixed energy
        p1 = {"mfg-driven-pile-blowcount-log": {"hammer_energy_ftlb": 20000, "stroke_in": 90, "set_mils": 300}}
        p2 = {"mfg-driven-pile-blowcount-log": {"hammer_energy_ftlb": 20000, "stroke_in": 180, "set_mils": 300}}
        o1 = json.loads(R.render(json.dumps({"handler": "mfg-driven-pile-blowcount-log", "input": p1}, separators=(",", ":"))))
        o2 = json.loads(R.render(json.dumps({"handler": "mfg-driven-pile-blowcount-log", "input": p2}, separators=(",", ":"))))
        self.assertEqual(o1["capacity_kips"], 100)
        self.assertEqual(o1, o2)
        self.assertEqual(C.check_runtime(json.dumps(p1), json.dumps(o1)), [])

        # 3. Earthwork cut/fill: consistent bank CY comparison, loose CY haul, ceiling truckloads
        ew = {"mfg-earthwork-cut-fill-swell": {"length_ft": 270, "cut_start_sf": 100, "cut_end_sf": 100, "fill_start_sf": 100, "fill_end_sf": 100, "swell_pct": 25, "shrink_pct": 15, "truck_capacity_cy": 20}}
        eo = json.loads(R.render(json.dumps({"handler": "mfg-earthwork-cut-fill-swell", "input": ew}, separators=(",", ":"))))
        self.assertEqual(eo["cut_bank_cy"], 1000)
        self.assertEqual(eo["fill_bank_cy"], 1000)
        self.assertEqual(eo["export_cy"], 0)
        self.assertEqual(eo["import_cy"], 220)
        self.assertEqual(eo["truckloads"], 11)
        self.assertEqual(C.check_runtime(json.dumps(ew), json.dumps(eo)), [])

        # Small non-zero haul uses ceiling division (1 truck, never 0)
        ew_small = {"mfg-earthwork-cut-fill-swell": {"length_ft": 27, "cut_start_sf": 11, "cut_end_sf": 11, "fill_start_sf": 10, "fill_end_sf": 10, "swell_pct": 0, "shrink_pct": 0, "truck_capacity_cy": 20}}
        eso = json.loads(R.render(json.dumps({"handler": "mfg-earthwork-cut-fill-swell", "input": ew_small}, separators=(",", ":"))))
        self.assertEqual(eso["export_cy"], 1)
        self.assertEqual(eso["truckloads"], 1)
        self.assertEqual(C.check_runtime(json.dumps(ew_small), json.dumps(eso)), [])

if __name__ == "__main__":
    unittest.main()
