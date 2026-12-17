"""Unit tests for skills/sw-qa-junit-trend-flake-score."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "sw-qa-junit-trend-flake-score"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_sw_qa_junit_trend_flake_score", SKILL_DIR / "scripts" / "render.py")
C = _load("c_sw_qa_junit_trend_flake_score", SKILL_DIR / "scripts" / "check.py")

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

    def test_tarball_mode_mismatch_fails_deterministic(self) -> None:
        raw = json.dumps({"sw-qa-tarball-reproducibility-diff": {
            "build_a": [{"path": "bin/app", "mode": 493, "mtime": 0, "sha256": "0123456789abcdef"}],
            "build_b": [{"path": "bin/app", "mode": 420, "mtime": 0, "sha256": "0123456789abcdef"}],
        }}, separators=(",", ":"))
        env = json.dumps({"handler": "sw-qa-tarball-reproducibility-diff", "input": json.loads(raw)}, separators=(",", ":"))
        out = json.loads(R.render(env))
        self.assertEqual(out["status"], "valid")
        self.assertFalse(out["deterministic"])
        self.assertEqual(C.check_runtime(raw, json.dumps(out)), [])

    def test_vpat_wcag22_level_a_142_vs_aaa_2412(self) -> None:
        raw_ok = json.dumps({"vpat-wcag-evidence-table": {"findings": [{"criterion": "1.4.2", "status": "pass"}]}}, separators=(",", ":"))
        out_ok = json.loads(R.render(json.dumps({"handler": "vpat-wcag-evidence-table", "input": json.loads(raw_ok)})))
        self.assertEqual(out_ok["status"], "valid")
        self.assertEqual(out_ok["counts"], {"Supports": 1, "Partial": 0, "Not": 0})
        self.assertEqual(C.check_runtime(raw_ok, json.dumps(out_ok)), [])
        raw_aaa = json.dumps({"vpat-wcag-evidence-table": {"findings": [{"criterion": "2.4.12", "status": "pass"}]}}, separators=(",", ":"))
        out_aaa = json.loads(R.render(json.dumps({"handler": "vpat-wcag-evidence-table", "input": json.loads(raw_aaa)})))
        self.assertEqual(out_aaa["status"], "invalid")
        self.assertEqual(C.check_runtime(raw_aaa, json.dumps(out_aaa)), [])

if __name__ == "__main__":
    unittest.main()
