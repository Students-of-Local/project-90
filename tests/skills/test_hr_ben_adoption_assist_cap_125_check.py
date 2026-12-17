"""Unit tests for skills/hr-ben-adoption-assist-cap-125."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "hr-ben-adoption-assist-cap-125"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_hr_ben_adoption_assist_cap_125", SKILL_DIR / "scripts" / "render.py")
C = _load("c_hr_ben_adoption_assist_cap_125", SKILL_DIR / "scripts" / "check.py")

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

    def test_r1_domain_regressions(self) -> None:
        # 1. W-2 Box 12 Code T reports all employer-paid qualified adoption benefits (including excess)
        adopt_in = {"hr-ben-adoption-assist-cap-125": {"claims": [{"employee_id": "e1", "claim_date": "2026-07-01", "amount_cents": 2000000, "receipt_ok": True}]}}
        adopt_out = json.loads(R.render(json.dumps({"handler": "hr-ben-adoption-assist-cap-125", "input": adopt_in}, separators=(",", ":"))))
        self.assertEqual(adopt_out["total_qualified_cents"], 2000000)
        self.assertEqual(adopt_out["excluded_cents"], 1767000)
        self.assertEqual(adopt_out["excess_cents"], 233000)
        self.assertEqual(adopt_out["w2_box12_cents"], 2000000)
        self.assertEqual(C.check_runtime(json.dumps(adopt_in), json.dumps(adopt_out)), [])

        # 2. IRS 2025/2026 HDHP OOP limits & IRC 223(c)(2) embedded individual deductible >= min_f
        hdhp_trap = {"hr-ben-hdhp-irs-hsa-floor-qa": {"plan_year": 2026, "self_only_deductible": 1700, "family_deductible": 3400, "self_only_oop": 8600, "family_oop": 16800, "deductible_type": "embedded", "embedded_individual_deductible": 2000}}
        ht_out = json.loads(R.render(json.dumps({"handler": "hr-ben-hdhp-irs-hsa-floor-qa", "input": hdhp_trap}, separators=(",", ":"))))
        self.assertTrue(ht_out["embedded_trap"])
        self.assertFalse(ht_out["self_only_oop_ok"])
        self.assertTrue(ht_out["family_oop_ok"])
        self.assertFalse(ht_out["hdhp_compliant"])
        self.assertEqual((ht_out["max_self_only_oop"], ht_out["max_family_oop"]), (8500, 17000))
        self.assertEqual(C.check_runtime(json.dumps(hdhp_trap), json.dumps(ht_out)), [])

        hdhp_2025 = {"hr-ben-hdhp-irs-hsa-floor-qa": {"plan_year": 2025, "self_only_deductible": 1650, "family_deductible": 3300, "self_only_oop": 8300, "family_oop": 16600, "deductible_type": "embedded", "embedded_individual_deductible": 3300}}
        h25_out = json.loads(R.render(json.dumps({"handler": "hr-ben-hdhp-irs-hsa-floor-qa", "input": hdhp_2025}, separators=(",", ":"))))
        self.assertFalse(h25_out["embedded_trap"])
        self.assertTrue(h25_out["hdhp_compliant"])
        self.assertEqual((h25_out["max_self_only_oop"], h25_out["max_family_oop"]), (8300, 16600))
        self.assertEqual(C.check_runtime(json.dumps(hdhp_2025), json.dumps(h25_out)), [])

        hdhp_agg_emb = {"hr-ben-hdhp-irs-hsa-floor-qa": {"plan_year": 2026, "self_only_deductible": 1700, "family_deductible": 3400, "self_only_oop": 8500, "family_oop": 17000, "deductible_type": "aggregate", "embedded_individual_deductible": 3400}}
        ha_out = json.loads(R.render(json.dumps({"handler": "hr-ben-hdhp-irs-hsa-floor-qa", "input": hdhp_agg_emb}, separators=(",", ":"))))
        self.assertEqual(ha_out["status"], "invalid")
        self.assertEqual(C.check_runtime(json.dumps(hdhp_agg_emb), json.dumps(ha_out)), [])

        # 3. UK statutory redundancy: most recent 20 years (ages age-20..age-1) and reject years > age-15
        uk_25 = {"hr-global-statutory-severance": {"country": "UK", "monthly_salary_paise": 500000, "years": 25, "age": 50}}
        uk_25_out = json.loads(R.render(json.dumps({"handler": "hr-global-statutory-severance", "input": uk_25}, separators=(",", ":"))))
        self.assertEqual(uk_25_out["status"], "valid")
        self.assertEqual(uk_25_out["severance_paise"], 1715000)  # 70000 * 49 / 2 = 24.5 weeks (ages 30..49)
        self.assertEqual(C.check_runtime(json.dumps(uk_25), json.dumps(uk_25_out)), [])

        uk_bad = {"hr-global-statutory-severance": {"country": "UK", "monthly_salary_paise": 500000, "years": 25, "age": 20}}
        uk_bad_out = json.loads(R.render(json.dumps({"handler": "hr-global-statutory-severance", "input": uk_bad}, separators=(",", ":"))))
        self.assertEqual(uk_bad_out["status"], "invalid")
        self.assertEqual(C.check_runtime(json.dumps(uk_bad), json.dumps(uk_bad_out)), [])

if __name__ == "__main__":
    unittest.main()
