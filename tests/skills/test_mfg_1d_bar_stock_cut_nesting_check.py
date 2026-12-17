"""Unit tests for skills/mfg-1d-bar-stock-cut-nesting."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "mfg-1d-bar-stock-cut-nesting"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_mfg_1d_bar_stock_cut_nesting", SKILL_DIR / "scripts" / "render.py")
C = _load("c_mfg_1d_bar_stock_cut_nesting", SKILL_DIR / "scripts" / "check.py")

class TestSkillCheck(unittest.TestCase):
    def test_all_dev_cases_render_and_grade(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertGreaterEqual(len(rows), 16)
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

    def test_json_mode_native_types_and_bad_csv_rejection(self) -> None:
        # 1. mfg-heattreat-furnace-soak-qa JSON mode (native ints & bools)
        ht_in = {
            "mfg-heattreat-furnace-soak-qa": {
                "target_f": 1500,
                "min_soak_s": 60,
                "max_quench_s": 10,
                "chart_rows": [
                    [0, 1500, 1500, 1500, False],
                    [60, 1500, 1500, 1500, False],
                    [65, 1400, 1400, 1400, True],
                ],
            }
        }
        ht_out = json.loads(R.render(json.dumps({"handler": "mfg-heattreat-furnace-soak-qa", "input": ht_in}, separators=(",", ":"))))
        self.assertEqual(ht_out["status"], "valid")
        self.assertTrue(ht_out["pass"])
        self.assertEqual(ht_out["soak_s"], 60)
        self.assertEqual(ht_out["quench_delay_s"], 5)
        self.assertEqual(C.check_runtime(json.dumps(ht_in), json.dumps(ht_out)), [])

        # Non-string CSV rejected cleanly
        ht_bad_csv = {"mfg-heattreat-furnace-soak-qa": {"target_f": 1500, "min_soak_s": 60, "max_quench_s": 10, "chart_csv": 123}}
        ht_bad_out = json.loads(R.render(json.dumps({"handler": "mfg-heattreat-furnace-soak-qa", "input": ht_bad_csv}, separators=(",", ":"))))
        self.assertEqual(ht_bad_out["status"], "invalid")
        self.assertEqual(C.check_runtime(json.dumps(ht_bad_csv), json.dumps(ht_bad_out)), [])

        # 2. mfg-helium-mass-spec-leak-qa JSON mode (native ints & bools)
        he_in = {
            "mfg-helium-mass-spec-leak-qa": {
                "bg_mbar_l_s": 2,
                "spec_atm_cc_s": 5,
                "leak_rows": [["P1", 5, "mbar_l_s", True]],
            }
        }
        he_out = json.loads(R.render(json.dumps({"handler": "mfg-helium-mass-spec-leak-qa", "input": he_in}, separators=(",", ":"))))
        self.assertEqual(he_out["status"], "valid")
        self.assertTrue(he_out["pass"])
        self.assertEqual(he_out["pass_count"], 1)
        self.assertEqual(C.check_runtime(json.dumps(he_in), json.dumps(he_out)), [])

        # 3. mfg-ict-flying-probe-coverage JSON mode (native ints & bools)
        ict_in = {
            "mfg-ict-flying-probe-coverage": {
                "total_nets": 1,
                "fixture_clearance_mil": 100,
                "min_coverage_pct": 100,
                "test_points": [["N1", 0, 0, 50, True]],
            }
        }
        ict_out = json.loads(R.render(json.dumps({"handler": "mfg-ict-flying-probe-coverage", "input": ict_in}, separators=(",", ":"))))
        self.assertEqual(ict_out["status"], "valid")
        self.assertTrue(ict_out["pass"])
        self.assertEqual(ict_out["coverage_pct"], 100)
        self.assertEqual(C.check_runtime(json.dumps(ict_in), json.dumps(ict_out)), [])

if __name__ == "__main__":
    unittest.main()
