"""Unit tests for skills/ops-vl-blood-pressure-log-ocr."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "ops-vl-blood-pressure-log-ocr"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_ops_vl_blood_pressure_log_ocr", SKILL_DIR / "scripts" / "render.py")
C = _load("c_ops_vl_blood_pressure_log_ocr", SKILL_DIR / "scripts" / "check.py")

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

    def test_null_payload_matches_empty_object_missing_fields(self) -> None:
        for rk, tid in R.KEY_TO_TASK.items():
            out_null = json.loads(R.render(json.dumps({"handler": tid, "input": {rk: None}}, separators=(",", ":"))))
            out_empty = json.loads(R.render(json.dumps({"handler": tid, "input": {rk: {}}}, separators=(",", ":"))))
            self.assertEqual(out_null["status"], "needs_more_data")
            self.assertTrue(out_null["missing"], msg=tid)
            self.assertEqual(out_null, out_empty, msg=tid)

    def test_scope_reciprocal_scale_and_edge_hardening(self) -> None:
        tid = "ops-vl-oscilloscope-measure-ocr"
        good_pl = {"timebase": "1ms", "v_per_div": "1", "vpp": "5", "vrms": "1.77", "period": "1ms", "frequency": "1kHz", "duty": "50"}
        out_s = R.render(json.dumps({"handler": tid, "input": {tid: good_pl}}, separators=(",", ":")))
        out = json.loads(out_s)
        self.assertEqual(out, {"task_id": tid, "status": "valid", "reciprocal_ok": True, "duty_ok": True, "consistent": True})
        self.assertEqual(C.check_runtime(json.dumps({tid: good_pl}), out_s), [])
        bad_pl = dict(good_pl, period="1us", frequency="1Hz")
        out_b = json.loads(R.render(json.dumps({"handler": tid, "input": {tid: bad_pl}}, separators=(",", ":"))))
        self.assertEqual(out_b["reciprocal_ok"], False)
        self.assertEqual(out_b["consistent"], False)
        # Bare dot rejected in meter & scope
        m_tid = "ops-vl-multimeter-display-ocr"
        m_bad = {"readout": ".", "unit": "V", "min": "0", "max": "5"}
        m_out = json.loads(R.render(json.dumps({"handler": m_tid, "input": {m_tid: m_bad}}, separators=(",", ":"))))
        self.assertEqual(m_out["status"], "invalid")
        # Huge digit string rejected safely in recipe without ValueError
        r_tid = "ops-vl-nutrition-recipe-card-ocr"
        r_bad = {"ingredients": [{"qty": "1", "unit": "cup"}], "temp": ("1" * 5000) + "F", "yield": 4}
        r_out = json.loads(R.render(json.dumps({"handler": r_tid, "input": {r_tid: r_bad}}, separators=(",", ":"))))
        self.assertEqual(r_out["status"], "invalid")

if __name__ == "__main__":
    unittest.main()
