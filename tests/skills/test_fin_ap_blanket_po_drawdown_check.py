"""Unit tests for fin-ap-blanket-po-drawdown (15 accounting & AP/AR rollforward standards)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "skills" / "fin-ap-blanket-po-drawdown"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("acct15b_render", SKILL / "scripts" / "render.py")
CHECK = _load("acct15b_check", SKILL / "scripts" / "check.py")


def _wrap(doc: dict) -> tuple[str, str]:
    raw = json.dumps(doc, separators=(",", ":"))
    tid = CHECK.KEY_TO_TASK[next(iter(doc))]
    return raw, json.dumps({"handler": tid, "input": doc}, separators=(",", ":"))


class TestAccountingRollforwardSuite(unittest.TestCase):
    def test_dev_and_heldout_splits_pass_both_engines(self) -> None:
        dev = [json.loads(ln) for ln in (SKILL / "evals" / "dev.jsonl").read_text().splitlines() if ln.strip()]
        ho = [json.loads(ln) for ln in (SKILL / "evals" / "heldout.jsonl").read_text().splitlines() if ln.strip()]
        self.assertEqual(len(dev), 66)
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
            bad["task_id"] = "fin-ar-nsf-check-reinstatement" if exp["task_id"] != "fin-ar-nsf-check-reinstatement" else "fin-ap-blanket-po-drawdown"
            self.assertTrue(CHECK.check_runtime(raw, json.dumps(bad)))
            self.assertTrue(CHECK.check_grade(row, json.dumps(bad)))
        for bad_env in (
            "garbage",
            "{}",
            '{"handler":"fin-ap-blanket-po-drawdown"}',
            '{"handler":"fin-ap-blanket-po-drawdown","input":{"blanket_po":{}},"extra":1}',
            '{"handler":"fin-ap-blanket-po-drawdown","input":{"blanket_po":{}},"handler":"fin-ap-blanket-po-drawdown"}',
            '{"handler":"fin-ap-blanket-po-drawdown","input":{"blanket_po":{}}}}',
            '{"handler":"fin-ar-nsf-check-reinstatement","input":{"blanket_po":{}}}',
        ):
            with self.assertRaises(ValueError):
                RENDER.render(bad_env)

    def test_domain_edges_half_even_cycles_and_shape_precedence(self) -> None:
        # 1. Blanket PO overbilling tie-out & remaining authority = cap - max(approved, invoiced)
        raw, env = _wrap({"blanket_po": {
            "cap_cents": 1000, "expiry_date": "2026-12-31", "invoiced_cents": 600,
            "releases": [{"release_id": "r1", "release_date": "2026-01-01", "amount_cents": 400}],
        }})
        y = json.loads(RENDER.render(env))
        self.assertEqual((y["remaining_authority_cents"], y["open_unbilled_commitment_cents"], y["overbilled_cents"], y["tieout_ok"]), (400, 0, 200, True))
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        # 2. Half-even ties in GSA 75% (6 * 3/4 = 4.5 -> 4, 2 * 3/4 = 1.5 -> 2) & utility accrual (1/2 -> 0, 3/2 -> 2)
        for mc, exp_cap in ((6, 4), (2, 2)):
            raw, env = _wrap({"gsa_per_diem": {"mie_cap_cents": mc, "lodging_cap_cents": 0, "days": [{"day_no": 1, "claimed_mie_cents": mc, "claimed_lodging_cents": 0}]}})
            y = json.loads(RENDER.render(env))
            self.assertEqual(y["days"][0]["mie_cap_applied_cents"], exp_cap)
            self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        for bill, exp_accr in ((1, 0), (3, 2)):
            raw, env = _wrap({"utility_accrual": {"prior_bill_cents": bill, "prior_days": 2, "unbilled_days": 1}})
            y = json.loads(RENDER.render(env))
            self.assertEqual(y["accrual_cents"], exp_accr)
            self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        # 3. Parent-child transitive rollup + self-root + cycle rejection
        raw, env = _wrap({"parent_ar_rollup": {
            "as_of_date": "2026-06-30",
            "hierarchy": [{"child_id": "gc", "parent_id": "c"}, {"child_id": "c", "parent_id": "p"}, {"child_id": "p", "parent_id": "p"}],
            "invoices": [{"invoice_id": "i1", "child_id": "gc", "due_date": "2026-06-30", "open_cents": 100}, {"invoice_id": "i2", "child_id": "p", "due_date": "2026-06-30", "open_cents": 200}],
        }})
        y = json.loads(RENDER.render(env))
        self.assertEqual(len(y["statements"]), 1)
        self.assertEqual(y["statements"][0]["parent_id"], "p")
        self.assertEqual(y["statements"][0]["invoice_ids"], ["i1", "i2"])
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        # 4. NSF deduplicated invoice IDs when two bounced receipts paid same invoice
        raw, env = _wrap({"nsf_reinstate": {
            "nsf_fee_cents": 2500,
            "receipts": [{"receipt_id": "r1", "invoice_id": "inv1", "amount_cents": 1000}, {"receipt_id": "r2", "invoice_id": "inv1", "amount_cents": 2000}],
            "returned_ids": ["r2", "r1"],
        }})
        y = json.loads(RENDER.render(env))
        self.assertEqual(y["reinstated_invoice_ids"], ["inv1"])
        self.assertEqual((y["bank_debit_cents"], y["nsf_fee_total_cents"], y["total_ar_reinstated_cents"]), (3000, 5000, 8000))
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        # 5. Shape-first precedence + cycle rejection + huge-int DoS guard
        for bad_doc, exp_err in (
            ({"blanket_po": {"cap_cents": -1, "expiry_date": "bad", "invoiced_cents": 0, "releases": [{}]}}, "bad_shape"),
            ({"parent_ar_rollup": {"as_of_date": "2026-06-30", "hierarchy": [{"child_id": "a", "parent_id": "b"}, {"child_id": "b", "parent_id": "a"}], "invoices": [{"invoice_id": "i1", "child_id": "a", "due_date": "2026-06-01", "open_cents": 100}]}}, "bad_value"),
            ({"gift_breakage": {"breakage_bp": 1000, "cohorts": [{"cohort_id": "c1", "issued_cents": 100, "prior_redeemed_cents": 60, "current_redeemed_cents": 30, "prior_breakage_cents": 20}]}}, "bad_value"),
        ):
            rb, eb = _wrap(bad_doc)
            ob = RENDER.render(eb)
            self.assertEqual(json.loads(ob)["error"], exp_err)
            self.assertEqual(CHECK.check_runtime(rb, ob), [])

        huge_raw = '{"utility_accrual":{"prior_bill_cents":' + ("9" * 4500) + ',"prior_days":30,"unbilled_days":5}}'
        huge_env = f'{{"handler":"fin-ap-utility-meter-accrual","input":{huge_raw}}}'
        huge_out = RENDER.render(huge_env)
        self.assertEqual(json.loads(huge_out)["status"], "invalid")
        self.assertEqual(CHECK.check_runtime(huge_raw, huge_out), [])

        # 6. Regressions: CBP hundredths-of-bp, non-itemized P-card receipt, zero-cent triggered clawback,
        # per-day GSA caps, trailing multi-bill utility accrual, and opening-reserve chargeback release
        raw, env = _wrap({"customs_7501": {
            "entered_value_cents": 10000000, "duty_bp": 250, "mpf_bp": 34.64,
            "mpf_min_cents": 3000, "mpf_max_cents": 67000, "hmf_bp": 12.5,
            "broker_fee_cents": 0, "broker_invoice_cents": 297140,
        }})
        y = json.loads(RENDER.render(env))
        self.assertEqual((y["duty_cents"], y["mpf_cents"], y["hmf_cents"], y["tieout_ok"]), (250000, 34640, 12500, True))
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        raw, env = _wrap({"pcard_audit": {
            "receipt_threshold_cents": 7500, "banned_mccs": [],
            "charges": [{"tx_id": "t", "merchant": "Shop", "date": "2026-01-01", "amount_cents": 7500, "mcc": "5812"}],
            "receipts": [{"receipt_id": "r", "merchant": "Shop", "date": "2026-01-01", "amount_cents": 7500, "itemized": False}],
        }})
        y = json.loads(RENDER.render(env))
        self.assertEqual((y["missing_receipt_tx_ids"], y["pass_all"]), (["t"], False))
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        raw, env = _wrap({"comm_clawback": {
            "window_days": 90, "mode": "prorated",
            "deals": [{"deal_id": "a", "rep_id": "r", "commission_cents": 1, "days_active": 89}],
        }})
        y = json.loads(RENDER.render(env))
        self.assertEqual((y["deals"][0]["clawback_cents"], y["deals"][0]["triggered"]), (0, True))
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        raw, env = _wrap({"gsa_per_diem": {
            "mie_cap_cents": 6800, "lodging_cap_cents": 15000,
            "days": [
                {"day_no": 1, "claimed_mie_cents": 6200, "claimed_lodging_cents": 14500},
                {"day_no": 2, "claimed_mie_cents": 6200, "claimed_lodging_cents": 14500, "lodging_cap_cents": 12500},
            ],
        }})
        y = json.loads(RENDER.render(env))
        self.assertEqual((y["days"][0]["excess_taxable_cents"], y["days"][1]["excess_taxable_cents"]), (1100, 3100))
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        raw, env = _wrap({"utility_accrual": {
            "prior_bills": [{"bill_cents": 100, "days": 30}, {"bill_cents": 200, "days": 31}],
            "unbilled_days": 5,
        }})
        y = json.loads(RENDER.render(env))
        self.assertEqual((y["accrual_cents"], y["daily_rate_cents_exact"]), (25, "300/61"))
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

        raw, env = _wrap({"card_dispute": {
            "opening_reserve_cents": 10000, "dispute_fee_cents": 1500,
            "disputes": [{"dispute_id": "d", "amount_cents": 10000, "outcome": "won", "in_opening_reserve": True}],
        }})
        y = json.loads(RENDER.render(env))
        self.assertEqual((y["ending_reserve_cents"], y["dispute_fees_cents"]), (0, 0))
        self.assertEqual(CHECK.check_runtime(raw, json.dumps(y)), [])

    def test_cli_entrypoints(self) -> None:
        raw, env = _wrap({"utility_accrual": {"prior_bill_cents": 30000, "prior_days": 30, "unbilled_days": 10}})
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
