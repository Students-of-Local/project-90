"""Unit tests for skills/med-caqh-provider-id-npi-link-audit."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "med-caqh-provider-id-npi-link-audit"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_med_caqh_provider_id_npi_link_audit", SKILL_DIR / "scripts" / "render.py")
C = _load("c_med_caqh_provider_id_npi_link_audit", SKILL_DIR / "scripts" / "check.py")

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

    def test_golden_modifier_52_53_73_74_claim_matrix(self) -> None:
        tid = "med-cpt-modifier-52-53-reduced-check"
        # Mod 73/74 valid on opps, 837i, asc; invalid on prof
        for mod in ("73", "74"):
            for ct in ("opps", "837i", "asc"):
                pay = {"mod": mod, "ct": ct, "cpt": "45378"}
                out = R.render(json.dumps({"handler": tid, "input": {tid: pay}}))
                self.assertEqual(C.check_runtime(json.dumps({tid: pay}), out), [])
                self.assertEqual(json.loads(out)["status"], "valid", msg=(mod, ct))
            pay_p = {"mod": mod, "ct": "prof", "cpt": "45378"}
            out_p = R.render(json.dumps({"handler": tid, "input": {tid: pay_p}}))
            self.assertEqual(C.check_runtime(json.dumps({tid: pay_p}), out_p), [])
            self.assertEqual(json.loads(out_p)["status"], "invalid")
        # Mod 53 valid on prof only
        for ct, exp_st in (("prof", "valid"), ("opps", "invalid"), ("asc", "invalid"), ("837i", "invalid")):
            pay = {"mod": "53", "ct": ct, "cpt": "45378"}
            out = R.render(json.dumps({"handler": tid, "input": {tid: pay}}))
            self.assertEqual(C.check_runtime(json.dumps({tid: pay}), out), [])
            self.assertEqual(json.loads(out)["status"], exp_st, msg=("53", ct))
        # Mod 52 valid on all 4 claim types for non-E/M, blocked on 992xx
        pay_52 = {"mod": "52", "ct": "837i", "cpt": "45378"}
        out_52 = R.render(json.dumps({"handler": tid, "input": {tid: pay_52}}))
        self.assertEqual(C.check_runtime(json.dumps({tid: pay_52}), out_52), [])
        self.assertEqual(json.loads(out_52)["status"], "valid")
        pay_em = {"mod": "52", "ct": "prof", "cpt": "99213"}
        out_em = R.render(json.dumps({"handler": tid, "input": {tid: pay_em}}))
        self.assertEqual(C.check_runtime(json.dumps({tid: pay_em}), out_em), [])
        self.assertEqual(json.loads(out_em)["status"], "invalid")

if __name__ == "__main__":
    unittest.main()
