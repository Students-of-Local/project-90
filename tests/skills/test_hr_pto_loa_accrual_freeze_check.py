"""Unit tests for skills/hr-pto-loa-accrual-freeze."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "hr-pto-loa-accrual-freeze"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_hr_pto_loa_accrual_freeze", SKILL_DIR / "scripts" / "render.py")
C = _load("c_hr_pto_loa_accrual_freeze", SKILL_DIR / "scripts" / "check.py")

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

    def test_gpa_decimal_bound_and_ascii_jurisdiction_regression(self) -> None:
        # 4-decimal gpa_raw must be rejected identically by render.py and check.py
        raw_gpa = json.dumps({"hr-resume-education-gpa-norm": {
            "institution": "MIT", "degree": "BS", "major": "CS",
            "grad_date": "2026-05-15", "gpa_raw": "3.7500", "gpa_scale": "4.0",
        }}, separators=(",", ":"))
        out_gpa = R.render(json.dumps({"handler": "hr-resume-education-gpa-norm", "input": json.loads(raw_gpa)}))
        self.assertEqual(json.loads(out_gpa)["status"], "invalid")
        self.assertEqual(C.check_runtime(raw_gpa, out_gpa), [])

        # Non-ASCII digits in zip must be rejected
        raw_zip = json.dumps({"hr-screen-onsite-commute-filter": {
            "zip": "\u0661\u0662\u0663\u0664\u0665", "lat_e4": 400000, "lon_e4": -750000,
            "hub_lat_e4": 400000, "hub_lon_e4": -750000, "max_miles": 25,
        }}, separators=(",", ":"))
        out_zip = R.render(json.dumps({"handler": "hr-screen-onsite-commute-filter", "input": json.loads(raw_zip)}))
        self.assertEqual(json.loads(out_zip)["status"], "invalid")
        self.assertEqual(C.check_runtime(raw_zip, out_zip), [])

        # Non-US state code ZZ must be rejected
        raw_st = json.dumps({"hr-screen-nurse-compact-gate": {
            "license_state": "ZZ", "facility_state": "ZZ", "license_type": "RN",
            "license_status": "active", "expiry_date": "2027-01-01", "as_of_date": "2026-01-01",
        }}, separators=(",", ":"))
        out_st = R.render(json.dumps({"handler": "hr-screen-nurse-compact-gate", "input": json.loads(raw_st)}))
        self.assertEqual(json.loads(out_st)["status"], "invalid")
        self.assertEqual(C.check_runtime(raw_st, out_st), [])

if __name__ == "__main__":
    unittest.main()
