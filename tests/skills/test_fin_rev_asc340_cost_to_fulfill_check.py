"""Unit tests for skills/fin-rev-asc340-cost-to-fulfill."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fin-rev-asc340-cost-to-fulfill"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_fin_rev_asc340_cost_to_fulfill", SKILL_DIR / "scripts" / "render.py")
C = _load("c_fin_rev_asc340_cost_to_fulfill", SKILL_DIR / "scripts" / "check.py")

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

    def test_r2_zero_third_ssp_non_negative_alloc(self) -> None:
        obj1 = {"iot_ssp": {"price_cents": 99999, "hardware_ssp_cents": 50000, "install_ssp_cents": 50000, "saas_ssp_cents": 0}}
        out1 = json.loads(R.render(json.dumps({"handler": "fin-rev-asc606-hardware-saas-pkg", "input": obj1})))
        self.assertEqual(C.check_runtime(json.dumps(obj1), json.dumps(out1)), [])
        self.assertEqual(out1["saas_deferred_cents"], 0)
        self.assertEqual(out1["day1_revenue_cents"], 99999)
        self.assertEqual(out1["hardware_revenue_cents"] + out1["install_revenue_cents"], 99999)

        obj2 = {"franchise_fee": {"upfront_fee_cents": 99999, "site_ssp_cents": 50000, "training_ssp_cents": 50000, "ip_ssp_cents": 0, "term_months": 12, "method": "ssp_split"}}
        out2 = json.loads(R.render(json.dumps({"handler": "fin-rev-asc606-franchise-init-fee", "input": obj2})))
        self.assertEqual(C.check_runtime(json.dumps(obj2), json.dumps(out2)), [])
        self.assertEqual(out2["ip_alloc_cents"], 0)
        self.assertEqual(out2["point_in_time_cents"], 99999)
        self.assertEqual(out2["site_alloc_cents"] + out2["training_alloc_cents"], 99999)

if __name__ == "__main__":
    unittest.main()
