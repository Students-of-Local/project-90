"""Unit tests for skills/fin-rev-asc606-service-warranty."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fin-rev-asc606-service-warranty"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_fin_rev_asc606_service_warranty", SKILL_DIR / "scripts" / "render.py")
C = _load("c_fin_rev_asc606_service_warranty", SKILL_DIR / "scripts" / "check.py")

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

    def test_r1_401k_csv_keeps_id_row_and_rejects_duplicate_header(self) -> None:
        tid = "fin-tax-401k-adp-acp-nondiscrim"
        rk = next(k for k, v in R.KEY_TO_TASK.items() if v == tid)
        good_csv = "id,hce,comp_cents,def_cents,match_cents\nid,true,10000000,1000000,300000\ne2,false,5000000,500000,200000\n"
        raw_good = json.dumps({rk: {"employees_csv": good_csv}})
        out_good = json.loads(R.render(json.dumps({"handler": tid, "input": json.loads(raw_good)})))
        self.assertEqual(C.check_runtime(raw_good, json.dumps(out_good)), [])
        self.assertEqual(out_good["status"], "valid")
        dup_csv = "id,hce,comp_cents,def_cents,match_cents\nid,hce,comp_cents,def_cents,match_cents\ne2,false,5000000,500000,200000\n"
        raw_dup = json.dumps({rk: {"employees_csv": dup_csv}})
        out_dup = json.loads(R.render(json.dumps({"handler": tid, "input": json.loads(raw_dup)})))
        self.assertEqual(C.check_runtime(raw_dup, json.dumps(out_dup)), [])
        self.assertEqual(out_dup["status"], "invalid")

    def test_r2_adp_acp_var_consid_and_vfcp_controls(self) -> None:
        # 1. 401(k) ADP/ACP lesser-of cap (min(n+200, 2*n)) + div_he excess
        tid1 = "fin-tax-401k-adp-acp-nondiscrim"
        rk1 = next(k for k, v in R.KEY_TO_TASK.items() if v == tid1)
        obj1 = {rk1: {"employees": [
            {"id": "e1", "hce": True, "comp_cents": 10000000, "def_cents": 800000, "match_cents": 300000},
            {"id": "e2", "hce": False, "comp_cents": 5000000, "def_cents": 250000, "match_cents": 100000},
        ]}}
        out1 = json.loads(R.render(json.dumps({"handler": tid1, "input": obj1})))
        self.assertEqual(C.check_runtime(json.dumps(obj1), json.dumps(out1)), [])
        self.assertFalse(out1["adp_pass"])
        self.assertEqual(out1["excess_deferral_cents"], 100000)

        # 2. ASC 606 variable consideration downward constraint min(raw, floor)
        tid2 = "fin-rev-asc606-var-consid-constr"
        rk2 = next(k for k, v in R.KEY_TO_TASK.items() if v == tid2)
        obj2 = {rk2: {"method": "expected_value", "fixed_cents": 100000, "prob_bps": [5000, 5000], "amounts_cents": [0, 100000], "constraint_floor_cents": 20000}}
        out2 = json.loads(R.render(json.dumps({"handler": tid2, "input": obj2})))
        self.assertEqual(C.check_runtime(json.dumps(obj2), json.dumps(out2)), [])
        self.assertEqual(out2["constrained_variable_cents"], 20000)
        self.assertEqual(out2["transaction_price_cents"], 120000)

        # 3. VFCP 15% excise tax on lost earnings (interest), not principal
        tid3 = "fin-tax-5500-late-401k-vfcp"
        rk3 = next(k for k, v in R.KEY_TO_TASK.items() if v == tid3)
        obj3 = {rk3: {"deduction_date": "2025-01-10", "deposit_date": "2025-01-20", "amount_cents": 10000000, "annual_rate_bps": 800, "grace_days": 5}}
        out3 = json.loads(R.render(json.dumps({"handler": tid3, "input": obj3})))
        self.assertEqual(C.check_runtime(json.dumps(obj3), json.dumps(out3)), [])
        self.assertEqual(out3["interest_cents"], 10959)
        self.assertEqual(out3["excise_tax_cents"], 1644)

if __name__ == "__main__":
    unittest.main()
