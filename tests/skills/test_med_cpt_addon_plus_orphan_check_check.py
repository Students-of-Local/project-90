"""Unit tests for skills/med-cpt-addon-plus-orphan-check."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "med-cpt-addon-plus-orphan-check"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_med_cpt_addon_plus_orphan_check", SKILL_DIR / "scripts" / "render.py")
C = _load("c_med_cpt_addon_plus_orphan_check", SKILL_DIR / "scripts" / "check.py")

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

    def test_golden_digit_sides_asst_ind9_and_snf_7day_step(self) -> None:
        # 1. HCPCS Level II: FA/F1-F4 & TA/T1-T4 are left; F5-F9 & T5-T9 are right
        tid_d = "med-cpt-digit-fa-f9-ta-t9-mod-check"
        pay_fa = {"modifier": "FA", "digit_label": "left_thumb"}
        out_fa = R.render(json.dumps({"handler": tid_d, "input": {tid_d: pay_fa}}))
        self.assertEqual(C.check_runtime(json.dumps({tid_d: pay_fa}), out_fa), [])
        self.assertEqual(json.loads(out_fa)["status"], "valid")
        self.assertEqual(json.loads(out_fa)["laterality"], "left")
        pay_fa_bad = {"modifier": "FA", "digit_label": "right_thumb"}
        out_fa_bad = R.render(json.dumps({"handler": tid_d, "input": {tid_d: pay_fa_bad}}))
        self.assertEqual(C.check_runtime(json.dumps({tid_d: pay_fa_bad}), out_fa_bad), [])
        self.assertEqual(json.loads(out_fa_bad)["status"], "invalid")

        # 2. Surgical assistant indicator 9 is non-payable (concept does not apply)
        tid_s = "med-surgical-assistant-80-82-fee"
        pay_i9 = {"cpt": "99213", "indicator": 9, "modifier": "80", "allowed_cents": 10000}
        out_i9 = R.render(json.dumps({"handler": tid_s, "input": {tid_s: pay_i9}}))
        self.assertEqual(C.check_runtime(json.dumps({tid_s: pay_i9}), out_i9), [])
        d9 = json.loads(out_i9)
        self.assertFalse(d9["assistant_payable"])
        self.assertEqual(d9["assistant_fee_cents"], 0)
        pay_i2 = {"cpt": "27447", "indicator": 2, "modifier": "80", "allowed_cents": 10000}
        out_i2 = R.render(json.dumps({"handler": tid_s, "input": {tid_s: pay_i2}}))
        self.assertEqual(C.check_runtime(json.dumps({tid_s: pay_i2}), out_i2), [])
        self.assertTrue(json.loads(out_i2)["assistant_payable"])
        self.assertEqual(json.loads(out_i2)["assistant_fee_cents"], 1600)

        # 3. CMS SNF PDPM PT/OT 7-day step after day 20 (day 21..27 = 98%, day 28..34 = 96%, ..., day 98..100 = 76%)
        tid_snf = "med-snf-pdpm-variable-perdiem"
        pay_100 = {"sd": "2026-01-01", "days": 100, "ptb": 10000, "otb": 0, "slpb": 0, "nrsb": 0, "ntab": 0,
                   "ptm": 100, "otm": 100, "slpm": 100, "nrsm": 100, "ntam": 100}
        out_100 = R.render(json.dumps({"handler": tid_snf, "input": {tid_snf: pay_100}}))
        self.assertEqual(C.check_runtime(json.dumps({tid_snf: pay_100}), out_100), [])
        expected_pt = 20 * 10000 + sum(7 * (100 - 2 * k) * 100 for k in range(1, 12)) + 3 * 7600
        self.assertEqual(json.loads(out_100)["pt_cents"], expected_pt)

if __name__ == "__main__":
    unittest.main()
