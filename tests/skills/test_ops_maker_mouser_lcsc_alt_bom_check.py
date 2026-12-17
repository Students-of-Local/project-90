"""Unit tests for skills/ops-maker-mouser-lcsc-alt-bom."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "ops-maker-mouser-lcsc-alt-bom"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_ops_maker_mouser_lcsc_alt_bom", SKILL_DIR / "scripts" / "render.py")
C = _load("c_ops_maker_mouser_lcsc_alt_bom", SKILL_DIR / "scripts" / "check.py")

class TestSkillCheck(unittest.TestCase):
    def test_all_dev_cases_render_and_grade(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertGreaterEqual(len(rows), 17)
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

    def test_ebp_quilt_and_svg_security_regressions(self) -> None:
        def run_c(tid: str, payload: dict) -> dict:
            inp = {tid: payload}
            raw = json.dumps(inp, separators=(",", ":"))
            out = R.render(json.dumps({"handler": tid, "input": inp}, separators=(",", ":")))
            self.assertEqual(C.check_runtime(raw, out), [])
            return json.loads(out)

        qst = run_c("ops-maker-quilt-block-fabric-math", {"piece_type": "qst", "finished_eighths": 32, "grid_cols": 4, "grid_rows": 4, "wof_eighths": 336})
        self.assertEqual((qst["units_needed"], qst["pieces_per_strip"], qst["strip_count"]), (64, 32, 2))
        spk_base = {"vas_ml": 20000, "qts_milli": 400, "box_w_mm": 300, "box_h_mm": 400, "box_d_mm": 300, "panel_mm": 18, "port_d_mm": 75, "fb_chz": 4000}
        self.assertFalse(run_c("ops-maker-speaker-box-vb-port", {**spk_base, "fs_chz": 4000, "qes_milli": 350})["sealed_preferred"])
        self.assertTrue(run_c("ops-maker-speaker-box-vb-port", {**spk_base, "fs_chz": 3000, "qes_milli": 700})["sealed_preferred"])
        for bad_svg in (
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:x="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><x:script>alert(1)</x:script></svg>',
            '<svg viewBox="0 0 16 16"><a href="javascript:alert(1)"><rect width="16" height="16"/></a></svg>',
            '<!-- <svg viewBox="0 0 16 16"> --><svg></svg>',
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><a><set attributeName="href" to="javascript:alert(1)"/><rect width="16" height="16"/></a></svg>',
            '<svg viewBox="0 0 16 16"><a href="javascript&colon;alert(1)"><rect width="16" height="16"/></a></svg>',
            '<svg viewBox="0 0 16 16"></svg><iframe srcdoc="&lt;script&gt;alert(1)&lt;/script&gt;"></iframe>',
            '<svg viewBox="0 0 16 16" data-a=">" width="bad"/>',
        ):
            self.assertEqual(run_c("svg-icon-viewbox-lint", {"svg": bad_svg})["status"], "invalid")

if __name__ == "__main__":
    unittest.main()
