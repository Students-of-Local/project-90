#!/usr/bin/env python3
"""Unit tests for n95-vl-05 clean-room check.py and render.py."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n95-vl-05"
HELDOUT = SDIR / "evals" / "heldout.jsonl"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


_r = _load("vl05_render_mod", SDIR / "scripts" / "render.py")
_c = _load("vl05_check_mod", SDIR / "scripts" / "check.py")


class TestN95Vl05(unittest.TestCase):
    def test_refusal_and_strict_rejects(self):
        ref = {"workflow": "unreadable-image", "fields": {}}
        self.assertEqual(_r.render(ref), {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"})
        self.assertEqual(_c.check_runtime({}, json.dumps(ref)), [])
        # Bad non-empty refusal fields
        self.assertTrue(_c.check_runtime({}, json.dumps({"workflow": "unreadable-image", "fields": {"a": 1}})))
        # Reject bool as int, control chars, extra keys
        bad_pay = {"workflow": "paystub-photo-reconcile", "fields": {"gross": True, "tax": "$0.00", "ded": "$0.00", "net": "$0.00"}}
        self.assertTrue(_c.check_runtime({}, json.dumps(bad_pay)))
        ctl_doc = {"workflow": "insurance-card-ocr", "fields": {"member": "MB\x001", "rxbin": "004336", "rxpcn": "ADV", "copay": "$25.00"}}
        self.assertTrue(_c.check_runtime({}, json.dumps(ctl_doc)))
        self.assertTrue(_c.check_runtime({}, json.dumps({"task_id": "unreadable-image", "status": "needs_more_data", "reason": "wrong"})))
        self.assertEqual(_r.render({}).get("error"), "bad_shape")

    def test_positive_and_cli_fix(self):
        cases = [
            {"workflow": "form-1099-photo-extract", "fields": {"form_type": "1099-NEC", "tin": "12-3456789", "tax_yr": 2026, "box1": "$2,400.00"}},
            {"workflow": "insurance-card-ocr", "fields": {"member": "MB-1", "rxbin": "004336", "rxpcn": "ADV", "copay": "$25.00"}},
            {"workflow": "multimodal-wiring-diagram-bom", "fields": {"from_pin": "J1-1", "to_pin": "J2-4", "color": "BLU", "awg": 18}},
            {"workflow": "ops-vl-bank-check-micr-routing", "fields": {"routing9": "021000021", "num_amt": "$50.00", "words_amt": "$50.00"}},
            {"workflow": "ops-vl-expense-receipt-fx-pair", "fields": {"local_amt": "EUR 100.00", "fx_x100": 110, "usd_amt": "$110.00"}},
            {"workflow": "ops-vl-insurance-policy-dec-ocr", "fields": {"policy": "POL-1", "cov_a": "$100.00", "cov_b": "$50.00", "total": "$150.00"}},
            {"workflow": "ops-vl-pharmacy-mar-chart-ocr", "fields": {"med": "AMOX", "mg": 500, "checked": 3, "freq": 3}},
            {"workflow": "ops-vl-scanned-invoice-po-match", "fields": {"po": "PO - 42", "inv_amt": "$10.00", "po_amt": "$10.00"}},
            {"workflow": "ops-vl-utility-meter-ocr-bounds", "fields": {"prev_r": 100, "curr_r": 200, "bill_days": 30}},
            {"workflow": "ops-vl-whiteboard-er-schema-sql", "fields": {"tbl": "orders", "pk": "id", "fk_tbl": "users"}},
            {"workflow": "paystub-photo-reconcile", "fields": {"gross": "$100.00", "tax": "$20.00", "ded": "$10.00", "net": "$70.00"}},
            {"workflow": "server-rack-port-ocr", "fields": {"u_start": 10, "u_end": 12, "port": "SW-01"}},
            {"workflow": "w2-photo-extract", "fields": {"ein": "12-3456789", "box1": "$1,000.00", "box3": "$1,000.00", "box4": "$62.00"}},
        ]
        for good in cases:
            out = _r.render(good)
            self.assertEqual(out, _c.compute_expected(good), good["workflow"])
            self.assertEqual(out["status"], "valid", good["workflow"])
            self.assertEqual(_c.check_runtime({}, json.dumps(good)), [], good["workflow"])
        # Security & bounds regressions
        sqli = {"workflow": "ops-vl-whiteboard-er-schema-sql", "fields": {"tbl": "orders; DROP TABLE users;--", "pk": "id", "fk_tbl": "users"}}
        self.assertEqual(_r.render(sqli).get("error"), "bad_input")
        self.assertEqual(_c.compute_expected(sqli).get("error"), "bad_input")
        empty_fk = {"workflow": "ops-vl-whiteboard-er-schema-sql", "fields": {"tbl": "orders", "pk": "id", "fk_tbl": "_id"}}
        self.assertEqual(_r.render(empty_fk).get("error"), "bad_input")
        big_money = {"workflow": "w2-photo-extract", "fields": {"ein": "12-3456789", "box1": "$" + "9" * 400, "box3": "$" + "9" * 400, "box4": "$0.00"}}
        self.assertEqual(_r.render(big_money).get("error"), "bad_input")
        self.assertTrue(_c.check_runtime({}, json.dumps(big_money)))
        bad_money = {"workflow": "paystub-photo-reconcile", "fields": {"gross": "not-money", "tax": "$0.00", "ded": "$0.00", "net": "$0.00"}}
        self.assertTrue(_c.check_runtime({}, json.dumps(bad_money)))
        bool_int = {"workflow": "form-1099-photo-extract", "fields": {"form_type": "1099-NEC", "tin": "12-3456789", "tax_yr": True, "box1": "$10.00"}}
        self.assertTrue(_c.check_runtime({}, json.dumps(bool_int)))
        neg_mar = {"workflow": "ops-vl-pharmacy-mar-chart-ocr", "fields": {"med": "AMOX", "mg": 500, "checked": -1, "freq": -1}}
        self.assertEqual(_r.render(neg_mar).get("error"), "bad_input")
        neg_meter = {"workflow": "ops-vl-utility-meter-ocr-bounds", "fields": {"prev_r": -5, "curr_r": 10, "bill_days": 30}}
        self.assertEqual(_r.render(neg_meter).get("error"), "bad_input")
        bad_fx = {"workflow": "ops-vl-expense-receipt-fx-pair", "fields": {"local_amt": "EUR 10.00", "fx_x100": 0, "usd_amt": "$0.00"}}
        self.assertEqual(_r.render(bad_fx).get("error"), "bad_input")
        with tempfile.TemporaryDirectory() as td:
            cp = Path(td) / "case.json"
            op = Path(td) / "out.json"
            cp.write_text(json.dumps({"expected": _r.render(cases[3])}), encoding="utf-8")
            op.write_text("not json", encoding="utf-8")
            rc = _c.main(["runtime", "--case", str(cp), "--output", str(op)])
            self.assertEqual(rc, 1)

    def test_heldout_assets_exist(self):
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl not present")
        rows = [json.loads(ln) for ln in HELDOUT.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(rows), 15)
        for row in rows:
            img = SDIR / row["images"][0]
            self.assertTrue(img.is_file(), row["id"])


if __name__ == "__main__":
    unittest.main()
