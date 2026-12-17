"""Unit tests for skills/fin-ar-subledger-gl-tieout."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fin-ar-subledger-gl-tieout"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_fin_ar_subledger_gl_tieout", SKILL_DIR / "scripts" / "render.py")
C = _load("c_fin_ar_subledger_gl_tieout", SKILL_DIR / "scripts" / "check.py")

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

    def test_1031_like_kind_boot_controls(self) -> None:
        # Zero-boot exchange: FMV 150000 vs basis 100000 -> realized 50000, deferred 50000, carryover basis 100000
        raw1 = json.dumps({"fin-fa-1031-like-kind-boot": {"relinquished_basis": 100000, "mortgage_relieved": 0, "cash_received": 0, "replacement_fmv": 150000}})
        out1 = json.loads(R.render(json.dumps({"handler": "fin-fa-1031-like-kind-boot", "input": json.loads(raw1)})))
        self.assertEqual(C.check_runtime(raw1, json.dumps(out1)), [])
        self.assertEqual(out1["realized_gain"], 50000)
        self.assertEqual(out1["net_boot"], 0)
        self.assertEqual(out1["recognized_gain"], 0)
        self.assertEqual(out1["deferred_gain"], 50000)
        self.assertEqual(out1["new_basis"], 100000)
        # Excess mortgage assumed must NOT offset cash boot
        raw2 = json.dumps({"fin-fa-1031-like-kind-boot": {"relinquished_basis": 100000, "mortgage_relieved": 20000, "mortgage_assumed": 50000, "cash_received": 10000, "replacement_fmv": 180000}})
        out2 = json.loads(R.render(json.dumps({"handler": "fin-fa-1031-like-kind-boot", "input": json.loads(raw2)})))
        self.assertEqual(C.check_runtime(raw2, json.dumps(out2)), [])
        self.assertEqual(out2["realized_gain"], 60000)
        self.assertEqual(out2["net_boot"], 10000)
        self.assertEqual(out2["recognized_gain"], 10000)
        self.assertEqual(out2["deferred_gain"], 50000)
        self.assertEqual(out2["new_basis"], 130000)
        # Selling costs offset cash boot per IRS Form 8824 Line 15 / Rev. Rul. 72-456
        raw3 = json.dumps({"fin-fa-1031-like-kind-boot": {"relinquished_basis": 100000, "mortgage_relieved": 0, "cash_received": 10000, "replacement_fmv": 150000, "selling_costs": 10000}})
        out3 = json.loads(R.render(json.dumps({"handler": "fin-fa-1031-like-kind-boot", "input": json.loads(raw3)})))
        self.assertEqual(C.check_runtime(raw3, json.dumps(out3)), [])
        self.assertEqual(out3["net_boot"], 0)
        self.assertEqual(out3["recognized_gain"], 0)
        self.assertEqual(out3["deferred_gain"], 50000)
        self.assertEqual(out3["new_basis"], 100000)

    def test_manifest_honesty_probes_execute(self) -> None:
        mf = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        for probe_env, probe_obj in zip(mf["honesty_probe_inputs"], mf["verification"]["honesty_probes"]):
            out = R.render(probe_env)
            self.assertEqual(C.check_runtime(probe_obj["input"], out), [])

    def test_submeter_macrs_ads_composite_and_peppol_controls(self) -> None:
        # Submeter: admin fee must NOT create negative common_area_cents
        r1 = json.dumps({"fin-ar-submeter-utility-rebill": {"master_bill_cents": 100000, "admin_fee_bps": 500, "meters": [{"meter_id": "M1", "prev": 100, "curr": 150}, {"meter_id": "M2", "prev": 200, "curr": 250}]}})
        o1 = json.loads(R.render(json.dumps({"handler": "fin-ar-submeter-utility-rebill", "input": json.loads(r1)})))
        self.assertEqual(C.check_runtime(r1, json.dumps(o1)), [])
        self.assertEqual(o1["common_area_cents"], 0)
        self.assertEqual(o1["admin_fee_total_cents"], 5000)
        self.assertEqual(o1["sum_tenant_rebills_cents"], 105000)
        self.assertTrue(o1["tied"])
        # MACRS ADS real property: 27.5 -> 30yr, 39 -> 40yr
        r2 = json.dumps({"fin-fa-macrs-gds-ads-schedule": {"asset_class": "27.5", "system": "ADS", "cost_cents": 30000000, "placed_date": "2026-01-15", "q4_additions_cents": 0, "total_additions_cents": 30000000}})
        o2 = json.loads(R.render(json.dumps({"handler": "fin-fa-macrs-gds-ads-schedule", "input": json.loads(r2)})))
        self.assertEqual(C.check_runtime(r2, json.dumps(o2)), [])
        self.assertEqual(o2["depreciation_cents"], 958333)
        # Group composite rate uses gross pool cost pcost (4000000 / 22400000 = 1786 bps)
        r3 = json.dumps({"fin-fa-group-composite-dep": {"pcost": 22400000, "psalv": 2400000, "adep": 4000000, "acc": 8000000, "rcost": 2000000, "rsalv": 200000, "proc": 500000}})
        o3 = json.loads(R.render(json.dumps({"handler": "fin-fa-group-composite-dep", "input": json.loads(r3)})))
        self.assertEqual(C.check_runtime(r3, json.dumps(o3)), [])
        self.assertEqual(o3["composite_rate_bps"], 1786)
        self.assertEqual(o3["composite_life"], 5)
        # Peppol BR-CO-13: document allowance reduces VAT taxable base to 9000 -> VAT 1800, BT-112 = 10800
        r4 = json.dumps({"fin-ar-ubl-peppol-bis3-audit": {"lines": [{"line_net_cents": 10000, "vat_bps": 2000}], "allowances_cents": 1000, "charges_cents": 0, "payable_cents": 10800}})
        o4 = json.loads(R.render(json.dumps({"handler": "fin-ar-ubl-peppol-bis3-audit", "input": json.loads(r4)})))
        self.assertEqual(C.check_runtime(r4, json.dumps(o4)), [])
        self.assertEqual(o4["bt109_cents"], 9000)
        self.assertEqual(o4["bt110_cents"], 1800)
        self.assertEqual(o4["bt112_cents"], 10800)
        self.assertTrue(o4["tied"])

if __name__ == "__main__":
    unittest.main()
