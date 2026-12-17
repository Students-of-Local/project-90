"""Unit tests for skills/fin-saas-impl-attach-serv-margin."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fin-saas-impl-attach-serv-margin"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_fin_saas_impl_attach_serv_margin", SKILL_DIR / "scripts" / "render.py")
C = _load("c_fin_saas_impl_attach_serv_margin", SKILL_DIR / "scripts" / "check.py")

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

    def test_r1_controls_km_franchise_m1_ndr_and_rd6765(self) -> None:
        # 1. Kaplan-Meier JSON mode events + empty {} single-key missing
        raw1 = json.dumps({"km_survival": {"events": [[6, True], [12, False]]}})
        out1 = json.loads(R.render(json.dumps({"handler": "fin-saas-kaplan-meier-survival", "input": json.loads(raw1)})))
        self.assertEqual(C.check_runtime(raw1, json.dumps(out1)), [])
        self.assertEqual(out1["status"], "valid")
        raw1b = json.dumps({"km_survival": {}})
        out1b = json.loads(R.render(json.dumps({"handler": "fin-saas-kaplan-meier-survival", "input": json.loads(raw1b)})))
        self.assertEqual(C.check_runtime(raw1b, json.dumps(out1b)), [])
        self.assertEqual(out1b["missing"], ["events_csv"])
        # 2. Texas franchise 4th option (g - 1000000), NOT flat 1000000 ceiling
        raw2 = json.dumps({"franchise_tx_de": {"tx_gross_receipts": 50000000, "tx_cogs": 20000000, "tx_compensation": 10000000, "de_authorized_shares": 10000, "de_issued_shares": 10000, "de_total_assets": 10000000}})
        out2 = json.loads(R.render(json.dumps({"handler": "fin-tax-franchise-tx-de-margin", "input": json.loads(raw2)})))
        self.assertEqual(C.check_runtime(raw2, json.dumps(out2)), [])
        self.assertEqual(out2["tx_taxable_margin"], 30000000)
        self.assertEqual(out2["tx_margin_tax"], 112500)
        # 3. 1120 M-1: higher tax depreciation reduces taxable income; pretax GAAP does not add back federal_tax_expense
        raw3 = json.dumps({"m1_book_to_tax": {"gaap_pretax_cents": 10000000, "federal_tax_expense_cents": 500000, "meals_cents": 0, "fines_cents": 0, "officers_life_cents": 0, "dep_book_cents": 1000000, "dep_tax_cents": 3000000}})
        out3 = json.loads(R.render(json.dumps({"handler": "fin-tax-1120-m1-m3-book-to-tax", "input": json.loads(raw3)})))
        self.assertEqual(C.check_runtime(raw3, json.dumps(out3)), [])
        self.assertEqual(out3["temporary_delta_cents"], -2000000)
        self.assertEqual(out3["taxable_income_cents"], 8000000)
        # 4. Vintage cohort NDR: flat cohort = 10000 bps (100% retention)
        raw4 = json.dumps({"vintage_cohort_ndr": {"arr_series_cents": [100000, 100000, 100000, 100000, 100000, 100000]}})
        out4 = json.loads(R.render(json.dumps({"handler": "fin-saas-vintage-cohort-ndr", "input": json.loads(raw4)})))
        self.assertEqual(C.check_runtime(raw4, json.dumps(out4)), [])
        self.assertEqual(out4["ndr_bps"], 10000)
        # 5. Form 6765 ASC credit: declining QRE below 50% prior average yields 0 credit
        raw5 = json.dumps({"rd_6765_reg_asc": {"qualified_wages_cents": 400000, "qualified_supplies_cents": 0, "contractor_research_cents": 0, "prior_qre_avg_cents": 1000000}})
        out5 = json.loads(R.render(json.dumps({"handler": "fin-tax-6765-rd-credit-reg-asc", "input": json.loads(raw5)})))
        self.assertEqual(C.check_runtime(raw5, json.dumps(out5)), [])
        self.assertEqual(out5["asc_base_cents"], 500000)
        self.assertEqual(out5["asc_credit_cents"], 0)

    def test_r2_mixed_type_and_range_parity(self) -> None:
        cases = [
            ("fin-saas-impl-attach-serv-margin", {"impl_attach_gm": {"total_deals": -1, "attached_deals": 1, "software_acv_cents": 100, "onboarding_sow_cents": 100, "delivery_cost_cents": 50, "delivery_hours_centi": "bad"}}),
            ("fin-saas-logo-vs-dollar-churn", {"logo_dollar_churn": {"begin_logos": -1, "churned_logos": 1, "begin_mrr_cents": 100, "churned_mrr_cents": 10, "expansion_mrr_cents": "bad"}}),
            ("fin-saas-ltv-cac-gm-payback", {"ltv_cac_payback": {"arpa_cents": -1, "gross_margin_bps": 8000, "monthly_churn_bps": 200, "sm_spend_cents": 1000, "new_customers": "bad"}}),
        ]
        for tid, obj in cases:
            raw = json.dumps(obj)
            out = R.render(json.dumps({"handler": tid, "input": obj}))
            self.assertEqual(C.check_runtime(raw, out), [])
            self.assertEqual(json.loads(out)["error"], "type")

if __name__ == "__main__":
    unittest.main()
