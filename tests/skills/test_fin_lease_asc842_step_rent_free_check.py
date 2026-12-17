"""Unit tests for skills/fin-lease-asc842-step-rent-free."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fin-lease-asc842-step-rent-free"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_fin_lease_asc842_step_rent_free", SKILL_DIR / "scripts" / "render.py")
C = _load("c_fin_lease_asc842_step_rent_free", SKILL_DIR / "scripts" / "check.py")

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

    def test_eu_vat_and_city_reject_non_ascii_digits(self) -> None:
        for bad_vat in ("DE\u00b223456789", "DE12345678\u0668", "DE12345678\u00b2"):
            raw = json.dumps({"fin-tax-eu-vat-id-format-mod": {"period": "2026-Q1", "vat_id": bad_vat}}, separators=(",", ":"))
            out = json.loads(R.render(json.dumps({"handler": "fin-tax-eu-vat-id-format-mod", "input": json.loads(raw)})))
            self.assertEqual(out["status"], "invalid")
            self.assertEqual(out["error"], "bad_vat")
            self.assertEqual(C.check_runtime(raw, json.dumps(out)), [])
        raw_c = json.dumps({"fin-tax-city-gross-receipts-bo": {"period": "2026-Q1", "city": "SEA", "apportion_bp": 5000, "activities": [["\u00b2411", 10000]]}}, separators=(",", ":"))
        out_c = json.loads(R.render(json.dumps({"handler": "fin-tax-city-gross-receipts-bo", "input": json.loads(raw_c)})))
        self.assertEqual(out_c["status"], "invalid")
        self.assertEqual(out_c["error"], "bad_activities")
        self.assertEqual(C.check_runtime(raw_c, json.dumps(out_c)), [])

    def test_r2_bas_g5_and_uk_vat_bad_debt_cutoff(self) -> None:
        raw_b = json.dumps({"fin-tax-au-bas-g1-g11-1a-1b": {"g1": 110000, "g2": 10000, "g3": 5000, "g4": 0, "g10": 22000, "g11": 33000, "w1": 0, "w2": 0, "t1": 0}}, separators=(",", ":"))
        out_b = json.loads(R.render(json.dumps({"handler": "fin-tax-au-bas-g1-g11-1a-1b", "input": json.loads(raw_b)})))
        self.assertEqual(out_b["g5"], 15000)
        self.assertEqual(C.check_runtime(raw_b, json.dumps(out_b)), [])
        raw_u = json.dumps({"fin-tax-vat-bad-debt-relief": {"as_of_date": "2026-01-15", "invoices_csv": "id,supply,due,gross,vat_bps\nI1,2025-01-15,2025-02-15,120000,2000\n", "writeoffs_csv": "id,writeoff\nI1,2025-04-01\n"}}, separators=(",", ":"))
        out_u = json.loads(R.render(json.dumps({"handler": "fin-tax-vat-bad-debt-relief", "input": json.loads(raw_u)})))
        self.assertEqual((out_u["eligible_count"], out_u["vat_relief_cents"]), (1, 20000))
        self.assertEqual(C.check_runtime(raw_u, json.dumps(out_u)), [])

    def test_no_verbatim_handler_duplication(self) -> None:
        import inspect
        for tid in R.HANDLERS:
            rb = "\n".join(inspect.getsource(R.HANDLERS[tid]).splitlines()[1:])
            cb = "\n".join(inspect.getsource(C.VERIFIERS[tid]).splitlines()[1:])
            self.assertNotEqual(rb, cb, msg=f"verbatim clone on {tid}")

    def test_sublease_loss_no_double_count_and_rou_cap(self) -> None:
        for d, want_loss, want_rec in (
            ({"rou_carrying_cents": 100000, "remaining_lease_months": 12, "head_monthly_cents": 10000, "sublease_monthly_cents": 10000, "sublease_months": 12}, 0, False),
            ({"rou_carrying_cents": 10000, "remaining_lease_months": 12, "head_monthly_cents": 10000, "sublease_monthly_cents": 0, "sublease_months": 0}, 10000, True),
        ):
            raw = json.dumps({"fin-lease-asc842-sublease-loss": d}, separators=(",", ":"))
            out = json.loads(R.render(json.dumps({"handler": "fin-lease-asc842-sublease-loss", "input": json.loads(raw)})))
            self.assertEqual((out["impairment_loss_cents"], out["loss_recognized"]), (want_loss, want_rec))
            self.assertEqual(C.check_runtime(raw, json.dumps(out)), [])

if __name__ == "__main__":
    unittest.main()
