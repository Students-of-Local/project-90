"""Unit tests for skills/mfg-hazmat-lq-eq-threshold-qa."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "mfg-hazmat-lq-eq-threshold-qa"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_mfg_hazmat_lq_eq_threshold_qa", SKILL_DIR / "scripts" / "render.py")
C = _load("c_mfg_hazmat_lq_eq_threshold_qa", SKILL_DIR / "scripts" / "check.py")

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

    def test_split_shipment_exact_minimum_multi_order(self) -> None:
        tid = "mfg-split-shipment-fc-opt"
        for pl, expect_ship in (
            ({"fc_stock": [7, 5, 4, 4], "orders": [8, 12]}, 4),
            ({"fc_stock": [5, 4, 3, 2], "orders": [7, 7]}, 4),
        ):
            raw = json.dumps({tid: pl}, separators=(",", ":"))
            out_s = R.render(json.dumps({"handler": tid, "input": {tid: pl}}, separators=(",", ":")))
            out = json.loads(out_s)
            self.assertEqual(out["status"], "valid")
            self.assertEqual(out["min_shipments"], expect_ship)
            self.assertEqual(out["total_shipments"], expect_ship)
            self.assertEqual(C.check_runtime(raw, out_s), [])
            bad = dict(out, min_shipments=expect_ship + 1, total_shipments=expect_ship + 1)
            self.assertTrue(C.check_runtime(raw, json.dumps(bad)))

    def test_supplier_moq_tier_overbuy_volume_break(self) -> None:
        tid = "mfg-supplier-moq-tier-compare"
        pl = {"demand": 90, "suppliers": [{"id": "S1", "moq": 1, "cap": 100, "tiers": [[1, 100], [100, 50]]}]}
        raw = json.dumps({tid: pl}, separators=(",", ":"))
        out_s = R.render(json.dumps({"handler": tid, "input": {tid: pl}}, separators=(",", ":")))
        out = json.loads(out_s)
        self.assertEqual(out["status"], "valid")
        self.assertEqual(out["total_cost_cents"], 5000)
        self.assertEqual(out["total_qty"], 100)
        self.assertEqual(out["awards"], [["S1", 100, 5000]])
        self.assertEqual(C.check_runtime(raw, out_s), [])
        subopt = dict(out, total_cost_cents=9000, total_qty=90, awards=[["S1", 90, 9000]])
        self.assertTrue(C.check_runtime(raw, json.dumps(subopt)))

    def test_lotsizing_zero_demand_periods(self) -> None:
        tid = "mfg-silver-meal-lotsizing-opt"
        cases = [
            ({"demands": [0, 10], "setup_cost": 100, "holding_cost": 5}, 100, 100, 100, [10], [10]),
            ({"demands": [0, 10], "setup_cost": 100, "holding_cost": 50}, 100, 100, 100, [10], [10]),
            ({"demands": [10, 0, 10], "setup_cost": 100, "holding_cost": 50}, 200, 200, 200, [10, 10], [10, 10]),
            ({"demands": [0, 0, 0], "setup_cost": 100, "holding_cost": 5}, 0, 0, 0, [], []),
        ]
        for pl, opt_c, sm_c, lfl_c, opt_o, sm_o in cases:
            raw = json.dumps({tid: pl}, separators=(",", ":"))
            out_s = R.render(json.dumps({"handler": tid, "input": {tid: pl}}, separators=(",", ":")))
            out = json.loads(out_s)
            self.assertEqual(out["optimal_cost"], opt_c)
            self.assertEqual(out["silver_meal_cost"], sm_c)
            self.assertEqual(out["lot_for_lot_cost"], lfl_c)
            self.assertEqual(out["optimal_orders"], opt_o)
            self.assertEqual(out["silver_meal_orders"], sm_o)
            self.assertEqual(C.check_runtime(raw, out_s), [])
        bad_raw = json.dumps({tid: {"demands": [0, 10], "setup_cost": 100, "holding_cost": 5}}, separators=(",", ":"))
        bad_out = json.dumps({
            "task_id": tid, "status": "valid", "optimal_cost": 150, "silver_meal_cost": 150,
            "lot_for_lot_cost": 200, "optimal_orders": [10], "silver_meal_orders": [10],
            "beats_lfl": True, "ww_beats_or_equals_sm": True,
        })
        self.assertTrue(C.check_runtime(bad_raw, bad_out))

if __name__ == "__main__":
    unittest.main()
