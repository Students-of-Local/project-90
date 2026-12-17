"""Unit tests for skills/cx-acct-seat-penetration-calc."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "cx-acct-seat-penetration-calc"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_cx_acct_seat_penetration_calc", SKILL_DIR / "scripts" / "render.py")
C = _load("c_cx_acct_seat_penetration_calc", SKILL_DIR / "scripts" / "check.py")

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

    def test_r1_optout_tieout_multiset_and_url_link_controls(self) -> None:
        # 1. Opt-out cross-CRM sync flags opted-out contact still in active_profiles
        o1 = {"cx-optout-cross-crm-sync": {"salesforce_optouts": ["a@x.com"], "hubspot_optouts": [], "outreach_optouts": [], "active_profiles": ["a@x.com"]}}
        r1 = json.loads(R.render(json.dumps({"handler": "cx-optout-cross-crm-sync", "input": o1})))
        self.assertEqual(C.check_runtime(json.dumps(o1), json.dumps(r1)), [])
        self.assertEqual(r1["missing"], ["a@x.com"])
        self.assertFalse(r1["ok"])

        # 2. Orderform vs CRM multiset variance (dropping SKU A from [A,B] -> variance 1, not 2)
        o2 = {"cx-orderform-opp-prod-tieout": {
            "signed": [{"sku": "A", "qty": 1, "start": "2026-01-01", "end": "2026-12-31", "cents": 100}, {"sku": "B", "qty": 1, "start": "2026-01-01", "end": "2026-12-31", "cents": 200}],
            "crm": [{"sku": "B", "qty": 1, "start": "2026-01-01", "end": "2026-12-31", "cents": 200}],
        }}
        r2 = json.loads(R.render(json.dumps({"handler": "cx-orderform-opp-prod-tieout", "input": o2})))
        self.assertEqual(C.check_runtime(json.dumps(o2), json.dumps(r2)), [])
        self.assertEqual(r2["variance"], 1)
        self.assertFalse(r2["ok"])

        # 3. Outbound copy link count does not double-count https://www. and handles U+017F cleanly
        o3 = {"cx-outbound-copy-spam-lint": {"template": "See https://www.a.com and https://www.b.com"}}
        r3 = json.loads(R.render(json.dumps({"handler": "cx-outbound-copy-spam-lint", "input": o3})))
        self.assertEqual(C.check_runtime(json.dumps(o3), json.dumps(r3)), [])
        self.assertEqual(r3["link_count"], 2)
        self.assertTrue(r3["ok"])

if __name__ == "__main__":
    unittest.main()
