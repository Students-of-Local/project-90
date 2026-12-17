"""Unit tests for skills/fin-tax-final-paycheck-pto-laws."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fin-tax-final-paycheck-pto-laws"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_fin_tax_final_paycheck_pto_laws", SKILL_DIR / "scripts" / "render.py")
C = _load("c_fin_tax_final_paycheck_pto_laws", SKILL_DIR / "scripts" / "check.py")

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

    def test_r1_nexus_csv_rejects_duplicate_header(self) -> None:
        tid = "fin-tax-nexus-crossing-date"
        rk = next(k for k, v in R.KEY_TO_TASK.items() if v == tid)
        dup_csv = "date,gross_cents,retail_cents,is_retail\ndate,gross_cents,retail_cents,is_retail\n2025-01-10,10000,10000,true\n"
        raw_dup = json.dumps({rk: {"state": "CA", "thr": 50000000, "txn": 200, "invoices_csv": dup_csv}})
        out_dup = json.loads(R.render(json.dumps({"handler": tid, "input": json.loads(raw_dup)})))
        self.assertEqual(C.check_runtime(raw_dup, json.dumps(out_dup)), [])
        self.assertEqual(out_dup["status"], "invalid")

    def test_r2_ccpa_garnishment_priority_stacking(self) -> None:
        tid = "fin-tax-garnishment-ccpa-caps"
        rk = next(k for k, v in R.KEY_TO_TASK.items() if v == tid)
        obj = {rk: {"gross": 300000, "tax": 50000, "cap": 55, "support": 80000, "creditor": 60000, "levy": 30000, "exempt": 35000}}
        out = json.loads(R.render(json.dumps({"handler": tid, "input": obj})))
        self.assertEqual(C.check_runtime(json.dumps(obj), json.dumps(out)), [])
        self.assertEqual(out["support_w"], 80000)
        self.assertEqual(out["creditor_w"], 0)

if __name__ == "__main__":
    unittest.main()
