#!/usr/bin/env python3
"""Tests for fin-ar-coupa-ariba-reject-fix renderer, checker, evals, and CLIs."""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

STAGE = Path(__file__).resolve().parents[2]
SKILL = STAGE / "skills" / "fin-ar-coupa-ariba-reject-fix"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R = _load("fin_ar_render", SKILL / "scripts" / "render.py")
C = _load("fin_ar_check", SKILL / "scripts" / "check.py")


def _compact(obj) -> str:
    return json.dumps(obj, separators=(",", ":"), sort_keys=True)


def _env(task_id: str, payload_obj: dict) -> str:
    return _compact({"handler": task_id, "input": payload_obj})


def _render_payload(route_key: str, payload: dict) -> dict:
    task_id = R.KEY_TO_TASK[route_key]
    out = R.render(_env(task_id, {route_key: payload}))
    return json.loads(out)


def _rows(name: str) -> list[dict]:
    path = SKILL / "evals" / f"{name}.jsonl"
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


class EvalTests(unittest.TestCase):
    def test_dev_cases_render_and_grade(self) -> None:
        rows = _rows("dev")
        self.assertGreaterEqual(len(rows), 40)
        for row in rows:
            base = json.loads(row["input"])
            env = _env(row["task_id"], base)
            out = R.render(env)
            self.assertEqual(json.loads(out), row["expected"], row["id"])
            self.assertEqual(C.check_runtime(row["input"], out), [], row["id"])
            self.assertEqual(C.check_grade(row, out), [], row["id"])

    def test_heldout_cases_render_and_grade(self) -> None:
        rows = _rows("heldout")
        self.assertEqual(len(rows), 40)
        for row in rows:
            base = json.loads(row["input"])
            env = _env(row["task_id"], base)
            out = R.render(env)
            self.assertEqual(json.loads(out), row["expected"], row["id"])
            self.assertEqual(C.check_runtime(row["input"], out), [], row["id"])
            self.assertEqual(C.check_grade(row, out), [], row["id"])

    def test_split_shape_and_statuses(self) -> None:
        allowed = {"valid", "needs_more_data", "invalid"}
        for name in ("dev", "heldout"):
            rows = _rows(name)
            ids = [r["task_id"] for r in rows]
            self.assertEqual(len(set(ids)), 20)
            statuses = {r["expected"]["status"] for r in rows}
            self.assertTrue(statuses <= allowed)
            self.assertEqual(statuses, allowed)
            for tid in set(ids):
                self.assertTrue(any(r["task_id"] == tid and r["expected"]["status"] == "valid" for r in rows))
        dev_in = {r["input"] for r in _rows("dev")}
        held_in = {r["input"] for r in _rows("heldout")}
        self.assertFalse(dev_in & held_in)

    def test_all_inputs_short(self) -> None:
        for name in ("dev", "heldout"):
            for row in _rows(name):
                self.assertLess(len(row["input"]), 260, row["id"])


class HandControlTests(unittest.TestCase):
    def test_rounding_half_even(self) -> None:
        self.assertEqual(R._div_he(5, 2), 2)
        self.assertEqual(R._div_he(7, 2), 4)
        self.assertEqual(R._div_he(-5, 2), -2)
        self.assertEqual(R._div_he(-7, 2), -4)
        self.assertEqual(C._div_even(5, 2), 2)
        self.assertEqual(C._div_even(7, 2), 4)
        self.assertEqual(C._div_even(-5, 2), -2)
        self.assertEqual(C._div_even(-7, 2), -4)

    def test_ap_reject_fix_control(self) -> None:
        out = _render_payload("ap_reject_fix", {
            "tax": 100,
            "pos": [{"no": "1", "qty": 2, "uom": "EA", "price": 500}],
            "inv": [{"id": "L", "no": "1", "qty": 2, "uom": "EA", "price": 500, "line_tax": 0}],
        })
        self.assertEqual(out, {
            "task_id": "fin-ar-coupa-ariba-reject-fix", "status": "valid",
            "rejection_count": 0, "rejections": [], "resubmittable": True,
            "clean_lines": [{"po_line_no": "1", "uom": "EA", "qty": 2, "unit_price_cents": 500, "amount_cents": 1000}],
            "subtotal_cents": 1000, "tax_cents": 100, "total_cents": 1100,
        })

    def test_term_buyout_control(self) -> None:
        out = _render_payload("term_buyout_bill", {
            "months": 3, "monthly_fee_cents": 10000, "penalty_bp": 2500, "deferred_cents": 12000,
        })
        self.assertEqual(out["remaining_unbilled_cents"], 30000)
        self.assertEqual(out["early_term_fee_cents"], 7500)
        self.assertEqual(out["buyout_bill_cents"], 37500)
        self.assertEqual(out["total_revenue_cents"], 49500)

    def test_edi810_control(self) -> None:
        out = _render_payload("edi810_validate", {
            "edi": "BIG*1~IT1*1*2*EA*500~SAC*A*-100~TXI*TX*50~TDS*950~CTT*1~",
        })
        self.assertEqual(out["line_count"], 1)
        self.assertEqual(out["computed_total_cents"], 950)
        self.assertEqual(out["tds_total_cents"], 950)
        self.assertTrue(out["ctt_matches"])
        self.assertTrue(out["tds_matches"])
        self.assertTrue(out["all_checks_pass"])

    def test_edi820_control(self) -> None:
        out = _render_payload("edi820_apply", {
            "edi": "BPR*1000~RMR*A*600~RMR*B*400~ADX*A*CM*25~",
        })
        self.assertEqual(out["payment_total_cents"], 1000)
        self.assertEqual(out["rmr_total_cents"], 1000)
        self.assertEqual(out["adx_total_cents"], 25)
        self.assertEqual(out["net_applied_cents"], 1025)
        self.assertEqual(out["adx_codes"], ["CM"])
        self.assertTrue(out["balanced"])

    def test_era835_control(self) -> None:
        out = _render_payload("era835_reconcile", {
            "edi": "BPR*800~CLP*C*1000*800~CAS*CO*45*150~CAS*PR*1*50~RARC*C*N1~",
        })
        self.assertEqual(out["billed_total_cents"], 1000)
        self.assertEqual(out["paid_total_cents"], 800)
        self.assertEqual(out["contractual_writeoff_cents"], 150)
        self.assertEqual(out["patient_resp_cents"], 50)
        self.assertEqual(out["unexplained_cents"], 0)
        self.assertTrue(out["eft_matches"])
        self.assertEqual(out["carc_codes"], ["1", "45"])
        self.assertEqual(out["rarc_codes"], ["N1"])

    def test_escrow_and_cam_controls(self) -> None:
        esc = _render_payload("escrow_draw", {
            "funded_cents": 10000, "fee_bp": 100, "ar_open_cents": 9900,
            "milestones": [{"id": "M", "amount_cents": 20000, "signed_off": True}],
        })
        self.assertEqual(esc["approved_cents"], 20000)
        self.assertEqual(esc["releasable_gross_cents"], 10000)
        self.assertEqual(esc["escrow_fee_cents"], 100)
        self.assertEqual(esc["net_released_cents"], 9900)
        self.assertEqual(esc["ar_tie_variance_cents"], 0)
        self.assertEqual(esc["unfunded_shortfall_cents"], 10000)
        self.assertTrue(esc["ties_out"])
        cam = _render_payload("cam_trueup", {
            "opex_cents": 10001, "occupancy_bp": 10000, "tenant_sqft": 1, "building_sqft": 3,
            "base_year_stop_cents": 0, "est_paid_cents": 0,
        })
        self.assertEqual(cam["grossed_up_opex_cents"], 10001)
        self.assertEqual(cam["tenant_share_cents"], 3334)
        self.assertEqual(cam["true_up_cents"], 3334)
        self.assertFalse(cam["is_credit"])

    def test_fx_and_installment_controls(self) -> None:
        fx = _render_payload("fx_wire_clearing", {
            "fc_minor": 10000, "settle_rate_micros": 1080000, "bank_fee_cents": 500, "booked_ar_cents": 10800,
        })
        self.assertEqual(fx["wire_gross_usd_cents"], 10800)
        self.assertEqual(fx["net_wire_deposit_cents"], 10300)
        self.assertEqual(fx["fx_adjustment_cents"], 0)
        self.assertTrue(fx["ties_out"])
        inst = _render_payload("installment_current", {
            "balance_cents": 1200, "annual_rate_bp": 1200, "payment_cents": 112, "term_months": 12,
        })
        self.assertEqual(inst["current_principal_cents"], 1200)
        self.assertEqual(inst["noncurrent_principal_cents"], 0)
        self.assertEqual(inst["next_12_interest_cents"], 77)
        self.assertTrue(inst["schedule_ties"])

    def test_tax_point_and_loyalty_controls(self) -> None:
        up = _render_payload("installment_tax_point", {
            "contract_cents": 100000, "tax_bp": 800, "installments": [50000, 30000, 20000], "tax_point": "prorata",
        })
        self.assertEqual(up["total_tax_cents"], 8000)
        self.assertEqual(up["tax_by_bill_cents"], [4000, 2400, 1600])
        self.assertEqual(up["grand_total_cents"], 108000)
        upfront = _render_payload("installment_tax_point", {
            "contract_cents": 100000, "tax_bp": 800, "installments": [50000, 30000, 20000], "tax_point": "upfront",
        })
        self.assertEqual(upfront["tax_by_bill_cents"], [8000, 0, 0])
        loy = _render_payload("loyalty_asc606", {
            "opening_points": 0, "issued_points": 100, "redeemed_points": 10, "expired_points": 0,
            "value_hundredths": 100, "breakage_bp": 1000,
        })
        self.assertEqual(loy["issued_value_cents"], 100)
        self.assertEqual(loy["breakage_cents"], 10)
        self.assertEqual(loy["deferred_added_cents"], 100)
        self.assertEqual(loy["recognized_cents"], 10)
        self.assertEqual(loy["ending_liability_cents"], 90)
        self.assertTrue(loy["roll_ties"])

    def test_marketplace_and_iolta_controls(self) -> None:
        mk = _render_payload("marketplace_take", {
            "take_bp": 1000, "processing_bp": 500,
            "orders": [{"id": "O", "seller": "S", "gross_cents": 10000, "coupon_cents": 1000}],
        })
        self.assertEqual(mk["commission_revenue_cents"], 1000)
        self.assertEqual(mk["processing_fee_cents"], 500)
        self.assertEqual(mk["net_seller_payout_cents"], 8500)
        self.assertEqual(mk["buyer_paid_cents"], 9000)
        self.assertEqual(mk["platform_net_cents"], 500)
        self.assertTrue(mk["checkout_ties"])
        io = _render_payload("iolta_transfer", {
            "balances": [{"client": "C", "balance_cents": 500}],
            "bills": [{"bill_id": "B", "client": "C", "amount_cents": 600}],
        })
        self.assertEqual(io["total_transfer_cents"], 600)
        self.assertEqual(io["shortfall_cents"], 100)
        self.assertEqual(io["shortfalls"], ["C"])
        self.assertFalse(io["compliant"])


class HardeningTests(unittest.TestCase):
    def _assert_parity(self, route_key: str, payload) -> dict:
        raw = _compact({route_key: payload})
        task_id = R.KEY_TO_TASK[route_key]
        out = R.render(_env(task_id, {route_key: payload}))
        self.assertEqual(C.check_runtime(raw, out), [])
        exp = json.loads(out)
        tid, det = C.compute_expected(raw)
        self.assertEqual(tid, task_id)
        self.assertEqual(det, exp)
        return exp

    def test_csv_mode_and_malformed_csv(self) -> None:
        out = self._assert_parity("interco_markup", {
            "markup_bp": 600,
            "pools_csv": "entity,cost_cents\nHQ,100000\nEU,50000\n",
        })
        self.assertEqual(out["total_billing_cents"], 159000)
        self.assertEqual([e["entity"] for e in out["entities"]], ["EU", "HQ"])
        for bad in (
            'entity,cost_cents\n"HQ,100000\n',
            "entity,cost\nHQ,1\n",
            "entity,cost_cents\nHQ,1\r",
            "entity,cost_cents\n" + "9" * 5000 + ",1\n",
            "entity,cost_cents\nHQ," + "9" * 5000 + "\n",
        ):
            out2 = self._assert_parity("interco_markup", {"markup_bp": 600, "pools_csv": bad})
            self.assertEqual(out2["status"], "invalid")
            self.assertEqual(out2["error"], "bad_csv")

    def test_ascii_date_and_int_rejection(self) -> None:
        for fn in (R._parse_date, C._chk_date):
            self.assertIsNotNone(fn("2026-12-16"))
            self.assertIsNone(fn("\u00b2026-01-01"))
            self.assertIsNone(fn("\uff12\uff10\uff12\uff16-01-01"))
            self.assertIsNone(fn("2026-02-30"))
            self.assertIsNone(fn("2026-1-01"))
        for fn in (R._parse_ym, C._chk_ym):
            self.assertEqual(fn("2026-12"), "2026-12")
            self.assertIsNone(fn("\u00b2026-12"))
            self.assertIsNone(fn("2026-13"))
            self.assertIsNone(fn("2026-1"))
        for fn in (R._csv_int, C._chk_csv_int):
            self.assertIsNone(fn("9" * 5000, 0, 10**6))
            self.assertIsNone(fn("\uff11\uff12", 0, 10**6))
            self.assertEqual(fn("-123", -1000, 1000), -123)
            self.assertIsNone(fn("+123", -1000, 1000))
        out = self._assert_parity("edi810_validate", {
            "edi": "BIG*1~IT1*1*\uff11*EA*500~TDS*500~CTT*1~",
        })
        self.assertEqual(out["status"], "invalid")
        self.assertEqual(out["error"], "bad_edi")

    def test_long_digit_and_unhashable_hardening(self) -> None:
        out = self._assert_parity("min_commit_shortfall", {
            "min_commit_cents": "9" * 5000, "invoiced_usage_cents": 1,
        })
        self.assertEqual(out["status"], "invalid")
        self.assertEqual(out["error"], "bad_value")
        out = self._assert_parity("ap_reject_fix", {
            "tax": 0,
            "pos": [{"no": ["x"], "qty": 1, "uom": "EA", "price": 100}],
            "inv": [{"id": "L", "no": "1", "qty": 1, "uom": "EA", "price": 100, "line_tax": 0}],
        })
        self.assertEqual(out["error"], "bad_value")
        out = self._assert_parity("interco_markup", {
            "markup_bp": 100, "pools": [{"entity": {"bad": 1}, "cost_cents": 100}],
        })
        self.assertEqual(out["error"], "bad_value")
        out = self._assert_parity("iolta_transfer", {
            "balances": [{"client": ["C"], "balance_cents": 100}],
            "bills": [{"bill_id": "B", "client": "C", "amount_cents": 100}],
        })
        self.assertEqual(out["error"], "bad_value")
        out = self._assert_parity("edi810_validate", {
            "edi": "BIG*1~IT1*1*1*EA*" + "9" * 5000 + "~TDS*1~CTT*1~",
        })
        self.assertEqual(out["error"], "bad_edi")

    def test_fuzz_like_mutations_parity(self) -> None:
        mutations = [
            lambda p: None,
            lambda p: "bad",
            lambda p: [1, 2],
            lambda p: {**p, "__extra__": 1} if isinstance(p, dict) else p,
        ]
        for row in _rows("dev"):
            base = json.loads(row["input"])
            rk = next(iter(base))
            payload = base[rk]
            for mut in mutations:
                mp = mut(copy.deepcopy(payload)) if isinstance(payload, dict) else mut(payload)
                self._assert_parity(rk, mp)
        # doubly malformed nested values
        for row in _rows("dev")[:20]:
            base = json.loads(row["input"])
            rk = next(iter(base))
            bad = {"bad": [{"nested": ["x", {"y": None}]}]}
            self._assert_parity(rk, bad)


class NegativeAndCliTests(unittest.TestCase):
    def test_negative_outputs_fail_runtime_and_grade(self) -> None:
        for row in _rows("dev")[:12]:
            good = json.loads(R.render(_env(row["task_id"], json.loads(row["input"]))))
            bad = copy.deepcopy(good)
            bad["task_id"] = "fin-ar-unknown"
            self.assertTrue(C.check_runtime(row["input"], _compact(bad)))
            self.assertTrue(C.check_grade(row, _compact(bad)))
            bad2 = copy.deepcopy(good)
            bad2["status"] = "bogus"
            self.assertTrue(C.check_runtime(row["input"], _compact(bad2)))
            self.assertTrue(C.check_grade(row, _compact(bad2)))
            self.assertTrue(C.check_runtime(row["input"], ""))
            self.assertTrue(C.check_runtime(row["input"], "not json"))
            self.assertTrue(C.check_runtime(row["input"], "[]"))
            self.assertTrue(C.check_grade(row, "not json"))
        row = _rows("dev")[0]
        out = R.render(_env(row["task_id"], json.loads(row["input"])))
        self.assertTrue(C.check_runtime("not-json", out))
        wrong_case = copy.deepcopy(row)
        wrong_case["expected"] = {"task_id": row["task_id"], "status": "invalid", "error": "bad_value"}
        self.assertTrue(C.check_grade(wrong_case, out))

    def test_render_cli(self) -> None:
        row = _rows("dev")[0]
        base = json.loads(row["input"])
        env = _env(row["task_id"], base)
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "in.json"
            inp.write_text(env, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SKILL / "scripts" / "render.py"), "--input", str(inp)],
                capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout), row["expected"])
            bad = Path(td) / "bad.json"
            bad.write_text("{}", encoding="utf-8")
            proc2 = subprocess.run(
                [sys.executable, str(SKILL / "scripts" / "render.py"), "--input", str(bad)],
                capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(proc2.returncode, 1)
            self.assertIn("ERROR:", proc2.stderr)

    def test_check_cli_runtime_and_grade(self) -> None:
        row = _rows("dev")[0]
        out = R.render(_env(row["task_id"], json.loads(row["input"])))
        with tempfile.TemporaryDirectory() as td:
            case_path = Path(td) / "case.json"
            out_path = Path(td) / "out.txt"
            case_path.write_text(json.dumps(row), encoding="utf-8")
            out_path.write_text(out, encoding="utf-8")
            for phase in ("runtime", "grade"):
                proc = subprocess.run(
                    [sys.executable, str(SKILL / "scripts" / "check.py"), phase,
                     "--case", str(case_path), "--output", str(out_path)],
                    capture_output=True, text=True, timeout=20,
                )
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertEqual(proc.stdout.strip(), "PASS")
            out_path.write_text("{}", encoding="utf-8")
            for phase in ("runtime", "grade"):
                proc = subprocess.run(
                    [sys.executable, str(SKILL / "scripts" / "check.py"), "--mode", phase,
                     "--case", str(case_path), "--output", str(out_path)],
                    capture_output=True, text=True, timeout=20,
                )
                self.assertEqual(proc.returncode, 1)
                self.assertIn("FIX:", proc.stdout)

    def test_loyalty_breakage_no_double_count_control(self) -> None:
        # Full redemption (900) + expiration (100) of 1000 issued points at 10% breakage_bp must end at 0 liability, never negative
        raw1 = json.dumps({"loyalty_asc606": {"opening_points": 0, "issued_points": 1000, "redeemed_points": 900, "expired_points": 100, "value_hundredths": 100, "breakage_bp": 1000}})
        out1 = json.loads(R.render(_env("fin-ar-loyalty-points-asc606", json.loads(raw1))))
        self.assertEqual(C.check_runtime(raw1, json.dumps(out1)), [])
        self.assertEqual(out1["deferred_added_cents"], 1000)
        self.assertEqual(out1["recognized_cents"], 1000)
        self.assertEqual(out1["ending_liability_cents"], 0)
        self.assertTrue(out1["roll_ties"])
        # 95 redeemed out of 100 issued with 0 expired leaves 5 cents liability (>0)
        raw2 = json.dumps({"loyalty_asc606": {"opening_points": 0, "issued_points": 100, "redeemed_points": 95, "expired_points": 0, "value_hundredths": 100, "breakage_bp": 1000}})
        out2 = json.loads(R.render(_env("fin-ar-loyalty-points-asc606", json.loads(raw2))))
        self.assertEqual(C.check_runtime(raw2, json.dumps(out2)), [])
        self.assertEqual(out2["ending_liability_cents"], 5)
        self.assertTrue(out2["roll_ties"])

    def test_manifest_honesty_probes_execute(self) -> None:
        mf = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        for probe_env, probe_obj in zip(mf["honesty_probe_inputs"], mf["verification"]["honesty_probes"]):
            out = R.render(probe_env)
            self.assertEqual(C.check_runtime(probe_obj["input"], out), [])

    def test_installment_short_maturity_all_current_control(self) -> None:
        # 6-month note maturing within 12 months must classify 100% of principal as current (0 noncurrent)
        raw = json.dumps({"installment_current": {"balance_cents": 100000, "annual_rate_bp": 1200, "payment_cents": 5000, "term_months": 6}})
        out = json.loads(R.render(_env("fin-ar-installment-rec-current", json.loads(raw))))
        self.assertEqual(C.check_runtime(raw, json.dumps(out)), [])
        self.assertEqual(out["current_principal_cents"], 100000)
        self.assertEqual(out["noncurrent_principal_cents"], 0)
        self.assertTrue(out["schedule_ties"])


if __name__ == "__main__":
    unittest.main()
