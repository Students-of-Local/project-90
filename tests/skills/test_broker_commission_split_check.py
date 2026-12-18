"""Unit tests for skills/broker-commission-split."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "broker-commission-split"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_broker_commission_split", SKILL_DIR / "scripts" / "render.py")
C = _load("c_broker_commission_split", SKILL_DIR / "scripts" / "check.py")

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
            for bad_payload, exp_status in ((None, "needs_more_data"), ([], "invalid"), ("str", "invalid"), ({"__unexpected__": 1}, "invalid")):
                raw = json.dumps({rk: bad_payload}, separators=(",", ":"))
                env = json.dumps({"handler": tid, "input": {rk: bad_payload}}, separators=(",", ":"))
                out = R.render(env)
                parsed = json.loads(out)
                self.assertEqual(parsed["status"], exp_status, msg=f"{tid}:{bad_payload!r}")
                self.assertEqual(C.check_runtime(raw, out), [])

    def test_golden_acord130_officer_included_and_excluded(self) -> None:
        inc = {"state": "CA", "class_code": "8810", "employee_count": 20, "annual_remuneration": 900000, "officer_count": 1, "officer_payroll": 70000, "officer_excluded": False}
        raw_inc = json.dumps({"gov-ins-acord130-wc-state-class": inc}, separators=(",", ":"))
        o_inc = json.loads(R.render(json.dumps({"handler": "gov-ins-acord130-wc-state-class", "input": json.loads(raw_inc)})))
        self.assertEqual(o_inc["status"], "valid")
        self.assertEqual(o_inc["covered_employees"], 20)
        self.assertEqual(o_inc["officer_avg"], 70000)
        self.assertEqual(C.check_runtime(raw_inc, json.dumps(o_inc)), [])
        exc = {"state": "CA", "class_code": "8810", "employee_count": 20, "annual_remuneration": 900000, "officer_count": 0, "officer_payroll": 0, "officer_excluded": True}
        raw_exc = json.dumps({"gov-ins-acord130-wc-state-class": exc}, separators=(",", ":"))
        o_exc = json.loads(R.render(json.dumps({"handler": "gov-ins-acord130-wc-state-class", "input": json.loads(raw_exc)})))
        self.assertEqual(o_exc["status"], "valid")
        self.assertEqual(o_exc["covered_employees"], 20)
        self.assertEqual(o_exc["officer_avg"], 0)
        self.assertEqual(C.check_runtime(raw_exc, json.dumps(o_exc)), [])

    def test_golden_agreed_value_waiver_limit_cap(self) -> None:
        # Active waiver with loss > limit must cap payable_cents at policy limit (50000).
        act = {"policy": "P1", "av_exp": "2025-12-31", "loss_dt": "2025-06-01", "loss": 100000, "value": 100000, "limit": 50000, "coins_pct": 80}
        raw_a = json.dumps({"gov-ins-agreed-value-waiver-chk": act}, separators=(",", ":"))
        o_a = json.loads(R.render(json.dumps({"handler": "gov-ins-agreed-value-waiver-chk", "input": json.loads(raw_a)})))
        self.assertTrue(o_a["waiver_applied"])
        self.assertEqual(o_a["penalty_cents"], 0)
        self.assertEqual(o_a["payable_cents"], 50000)
        self.assertEqual(C.check_runtime(raw_a, json.dumps(o_a)), [])
        # Expired waiver with loss > limit: penalty=37500, loss-penalty=62500, capped at limit=50000.
        exp = {"policy": "P1", "av_exp": "2025-12-31", "loss_dt": "2026-06-01", "loss": 100000, "value": 100000, "limit": 50000, "coins_pct": 80}
        raw_e = json.dumps({"gov-ins-agreed-value-waiver-chk": exp}, separators=(",", ":"))
        o_e = json.loads(R.render(json.dumps({"handler": "gov-ins-agreed-value-waiver-chk", "input": json.loads(raw_e)})))
        self.assertFalse(o_e["waiver_applied"])
        self.assertEqual(o_e["penalty_cents"], 37500)
        self.assertEqual(o_e["payable_cents"], 50000)
        self.assertEqual(C.check_runtime(raw_e, json.dumps(o_e)), [])

    def test_golden_driver_exclusion_paired_dl_dob(self) -> None:
        # Crossed DL/DOB from two listed drivers must NOT match as listed_driver
        crossed = {"driver_dl": "DL100", "driver_dob": "1995-06-15", "listed_dls": "DL100,DL200", "listed_dobs": "1980-01-01,1995-06-15", "excluded_dls": "DL999", "household_member": False, "permissive_use": False}
        raw_c = json.dumps({"gov-ins-driver-exclusion-verify": crossed}, separators=(",", ":"))
        o_c = json.loads(R.render(json.dumps({"handler": "gov-ins-driver-exclusion-verify", "input": json.loads(raw_c)})))
        self.assertFalse(o_c["covered"])
        self.assertEqual(o_c["reason"], "unlisted_driver")
        self.assertEqual(C.check_runtime(raw_c, json.dumps(o_c)), [])
        # Exact paired DL/DOB matches listed_driver; mismatched lengths return invalid
        exact = dict(crossed, driver_dob="1980-01-01")
        raw_e = json.dumps({"gov-ins-driver-exclusion-verify": exact}, separators=(",", ":"))
        o_e = json.loads(R.render(json.dumps({"handler": "gov-ins-driver-exclusion-verify", "input": json.loads(raw_e)})))
        self.assertTrue(o_e["covered"])
        self.assertEqual(o_e["reason"], "listed_driver")
        self.assertEqual(C.check_runtime(raw_e, json.dumps(o_e)), [])
        bad_len = dict(crossed, listed_dobs="1980-01-01")
        raw_b = json.dumps({"gov-ins-driver-exclusion-verify": bad_len}, separators=(",", ":"))
        o_b = json.loads(R.render(json.dumps({"handler": "gov-ins-driver-exclusion-verify", "input": json.loads(raw_b)})))
        self.assertEqual(o_b["status"], "invalid")
        self.assertEqual(C.check_runtime(raw_b, json.dumps(o_b)), [])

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

if __name__ == "__main__":
    unittest.main()
