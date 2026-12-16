"""Unit tests for petty-cash-match (15 accounting & bookkeeping standards)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "petty-cash-match"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("acct15a_render", SKILL / "scripts" / "render.py")
CHECK = _load("acct15a_check", SKILL / "scripts" / "check.py")


def _wrap(doc: dict) -> tuple[str, str]:
    raw = json.dumps(doc, separators=(",", ":"))
    tid = CHECK.KEY_TO_TASK[next(iter(doc))]
    return raw, json.dumps({"handler": tid, "input": doc}, separators=(",", ":"))


class TestAccountingBookkeepingSuite(unittest.TestCase):
    def test_dev_and_heldout_splits_pass_both_engines(self) -> None:
        dev = [json.loads(ln) for ln in (SKILL / "evals" / "dev.jsonl").read_text().splitlines() if ln.strip()]
        ho = [json.loads(ln) for ln in (SKILL / "evals" / "heldout.jsonl").read_text().splitlines() if ln.strip()]
        self.assertEqual(len(dev), 65)
        self.assertEqual(len(ho), 60)
        seen: set[str] = set()
        for row in dev + ho:
            raw = row["input"]
            self.assertNotIn(raw, seen)
            seen.add(raw)
            doc = json.loads(raw)
            tid = CHECK.KEY_TO_TASK[next(iter(doc))]
            self.assertEqual(row["task_id"], tid)
            env = f'{{"handler":"{tid}","input":{raw}}}'
            out = RENDER.render(env)
            self.assertEqual(CHECK.check_runtime(raw, out), [], row["id"])
            self.assertEqual(CHECK.check_grade(row, out), [], row["id"])

    def test_mutations_and_strict_envelope_rejections(self) -> None:
        dev = [json.loads(ln) for ln in (SKILL / "evals" / "dev.jsonl").read_text().splitlines() if ln.strip()]
        for row in dev[:20]:
            raw = row["input"]
            exp = dict(row["expected"])
            bad = dict(exp)
            bad["task_id"] = "fin-ar-midcycle-upgrade-prorate" if exp["task_id"] != "fin-ar-midcycle-upgrade-prorate" else "petty-cash-match"
            self.assertTrue(CHECK.check_runtime(raw, json.dumps(bad)))
            self.assertTrue(CHECK.check_grade(row, json.dumps(bad)))
        for bad_env in (
            "garbage",
            "{}",
            '{"handler":"petty-cash-match"}',
            '{"handler":"petty-cash-match","input":{"petty_cash":{}},"extra":1}',
            '{"handler":"petty-cash-match","input":{"petty_cash":{}},"handler":"petty-cash-match"}',
            '{"handler":"petty-cash-match","input":{"petty_cash":{}}}}',
            '{"handler":"fin-ar-midcycle-upgrade-prorate","input":{"petty_cash":{}}}',
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad_env)

    def test_exact_tieouts_rounding_and_shape_precedence(self) -> None:
        # 1. Stepped retainage exact cent tie-out across step boundary
        raw, env = _wrap({"retainage_sched": {
            "contract_value_cents": 1000001, "initial_bp": 1000, "reduced_bp": 500, "step_pct": 50,
            "periods": [{"period_id": "p1", "billed_cents": 600000}, {"period_id": "p2", "billed_cents": 400001}],
        }})
        out = RENDER.render(env)
        y = json.loads(out)
        self.assertTrue(y["tieout_ok"])
        self.assertEqual(y["total_net_payable_cents"] + y["total_retainage_cents"], 1000001)
        self.assertEqual(CHECK.check_runtime(raw, out), [])

        # 2. Half-even proration tie boundary: 3/2 -> 2 (even), 1/2 -> 0 (even)
        raw, env = _wrap({"midcycle_prorate": {
            "cycle_start": "2026-01-01", "cycle_end_exclusive": "2026-01-03", "change_date": "2026-01-02",
            "old_plan_cents": 1, "new_plan_cents": 3,
        }})
        out = RENDER.render(env)
        y = json.loads(out)
        self.assertEqual(y["unused_credit_cents"], 0)
        self.assertEqual(y["new_charge_cents"], 2)
        self.assertEqual(y["net_delta_cents"], 2)
        self.assertEqual(CHECK.check_runtime(raw, out), [])

        # 3. Shape-first precedence on mixed invalid rows + huge int DoS + future date rejection
        for bad_doc in (
            {"petty_cash": {"opening_float_cents": -1, "physical_cash_cents": 0, "vouchers": [{"voucher_id": "v1", "amount_cents": None}, {}]}},
            {"stale_check_escheat": {"as_of_date": "2026-05-01", "void_after_days": 90, "escheat_after_days": 180, "checks": [{"check_no": "c1", "issue_date": "2026-05-02", "amount_cents": 100}]}},
            {"petty_cash": {"opening_float_cents": True, "physical_cash_cents": 0, "vouchers": []}},
        ):
            rb, eb = _wrap(bad_doc)
            ob = RENDER.render(eb)
            self.assertEqual(json.loads(ob)["status"], "invalid")
            self.assertEqual(CHECK.check_runtime(rb, ob), [])

        huge_raw = '{"petty_cash":{"opening_float_cents":' + ("9" * 4500) + ',"physical_cash_cents":0,"vouchers":[]}}'
        huge_env = f'{{"handler":"petty-cash-match","input":{huge_raw}}}'
        huge_out = RENDER.render(huge_env)
        self.assertEqual(json.loads(huge_out)["status"], "invalid")
        self.assertEqual(CHECK.check_runtime(huge_raw, huge_out), [])

        # 4. Regressions for partial in-transit, split-PO clusters, PO dollar qty cap, and GRNI GL tie-out
        raw, env = _wrap({"vendor_stmt_tie": {
            "statement_items": [{"doc_id": "v", "amount_cents": 500}],
            "in_transit_payments": [{"doc_id": "v", "amount_cents": 200}],
            "ap_ledger_items": [{"doc_id": "v", "amount_cents": 300}],
        }})
        y = json.loads(RENDER.render(env))
        self.assertTrue(y["reconciled"] and y["bridge_tieout_ok"] and not y["clean_match"])
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        raw, env = _wrap({"vendor_stmt_tie": {
            "statement_items": [{"doc_id": "v", "amount_cents": 500}],
            "in_transit_payments": [],
            "ap_ledger_items": [{"doc_id": "v", "amount_cents": 490}],
        }})
        y = json.loads(RENDER.render(env))
        self.assertTrue(y["bridge_tieout_ok"] and not y["reconciled"])
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        raw, env = _wrap({"split_po_audit": {
            "approval_threshold_cents": 100, "window_hours": 48,
            "pos": [{"po_id": str(h), "vendor_id": "v", "requester_id": "u", "hour_offset": h, "amount_cents": 60} for h in (0, 1, 200, 201)],
        }})
        y = json.loads(RENDER.render(env))
        self.assertEqual(len(y["flagged_clusters"]), 2)
        self.assertEqual(y["flagged_po_ids"], ["0", "1", "200", "201"])
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        for cap, exp_ok in ((50000, True), (49999, False)):
            raw, env = _wrap({"po_tolerance": {
                "price_tol_bp": 100, "price_cap_cents": 500, "qty_tol_bp": 100, "qty_cap_units": 10, "qty_cap_cents": cap,
                "lines": [{"line_id": "x", "po_qty": 100, "inv_qty": 101, "po_unit_cents": 50000, "inv_unit_cents": 50000}],
            }})
            y = json.loads(RENDER.render(env))
            self.assertEqual(y["pass_all"], exp_ok)
            self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        raw, env = _wrap({"grni_accrual": {
            "as_of_date": "2026-01-01", "stale_after_days": 90, "accrued_purchases_gl_cents": 99,
            "receipts": [{"receipt_id": "r", "receipt_date": "2025-01-01", "open_qty": 1, "po_unit_cents": 100}],
        }})
        y = json.loads(RENDER.render(env))
        self.assertEqual((y["gl_balance_cents"], y["gl_variance_cents"], y["gl_reconciled"]), (99, 1, False))
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

    def test_cli_entrypoints(self) -> None:
        raw, env = _wrap({"petty_cash": {"opening_float_cents": 10000, "physical_cash_cents": 7500, "vouchers": [{"voucher_id": "v1", "amount_cents": 2500}]}})
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "in.txt"
            outp = Path(td) / "out.txt"
            casep = Path(td) / "case.json"
            inp.write_text(env, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SKILL / "scripts" / "render.py"), "--input", str(inp)],
                capture_output=True, text=True, check=True,
            )
            outp.write_text(proc.stdout, encoding="utf-8")
            casep.write_text(json.dumps({"id": "cli1", "input": raw, "expected": json.loads(proc.stdout)}), encoding="utf-8")
            for mode in ("runtime", "grade"):
                cproc = subprocess.run(
                    [sys.executable, str(SKILL / "scripts" / "check.py"), mode, "--case", str(casep), "--output", str(outp)],
                    capture_output=True, text=True, check=True,
                )
                self.assertEqual(cproc.stdout.strip(), "PASS")


if __name__ == "__main__":
    unittest.main()
