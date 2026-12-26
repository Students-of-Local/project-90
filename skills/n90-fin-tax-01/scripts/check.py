#!/usr/bin/env python3
"""Independent clean-room verifier for n90-fin-tax-01 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {
    "Vendor invoices + payment dates to 2/10 net 30 discount & net check CSV": "fin-ap-early-pay-2-10-net-30",
    "AP voucher history CSV to exact, prefix-trimmed & digit-transposed dup list": "fin-ap-dup-invoice-fuzzy-audit",
    "Goods receipt log + contract PO unit prices to ERS self-billed voucher CSV": "fin-ap-ers-self-billing-remit",
    "Vendor SKU invoice + freight/duty bills to weight/value landed-cost CSV": "fin-ap-freight-landed-cost-alloc",
    "YTD supplier spend CSV + retrospective rebate tiers to earned rebate JSON": "fin-ap-volume-rebate-tier-calc",
    "Vendor master CSV + W-9 flags to EIN/SSN format & missing-TIN compliance log": "fin-ap-w9-tin-format-audit",
    "Employee T&E claims CSV + policy rulebook to itemized violation & hold list": "fin-ap-tne-policy-exception-log",
    "Vendor master CSV (name/TIN/address/IBAN) to fuzzy duplicate merge clusters": "fin-ap-dup-vendor-master-audit",
    "Multi-employee T&E claim CSV to same-date/merchant/amount cross-claim dups": "fin-ap-cross-emp-dup-expense",
    "NACHA R01-R85 return & C01-C07 NOC addenda to GL reversal & master update": "fin-gl-nacha-return-noc-je",
    "PayPal activity export (holds, FX conversions, fees) to currency clearing": "fin-gl-paypal-multicurr-clear",
    "Shopify order & payout CSV (Shop Pay, taxes, refunds, fees) to clearing JE": "fin-gl-shopify-payments-clear",
    "OFX/QFX bank & credit-card download + GL cash ledger to FITID deduped tie": "fin-gl-ofx-qfx-fitid-recon",
    "Legacy Quicken QIF bank/register export to balanced double-entry JSON": "fin-gl-qif-split-double-entry",
    "Affirm/Klarna BNPL merchant payout CSV to MDR fee, refund clawback & GL JE": "fin-gl-bnpl-affirm-klarna-tie",
    "Gusto/ADP/Rippling bank impound debits vs payroll register to zero-clearing": "fin-gl-payroll-impound-clearing",
    "Business Venmo/Zelle/CashApp CSV to AR match, fee split & owner-draw filter": "fin-gl-p2p-venmo-zelle-biz-tie",
    "Processor 5%/10% rolling reserve holds & 90/180-day releases to asset JE": "fin-gl-merchant-rolling-reserve",
    "Prepaid insurance/SaaS/rent subledger to daily/monthly amort & tie-out": "fin-gl-prepaid-straight-line",
    "Multi-currency settled & open AP/AR lots + FX table to realized/unreal JEs": "fin-gl-realized-unrealized-fx"
}

NEED_KEYS: dict[str, tuple[str, ...]] = {
    "fin-ap-early-pay-2-10-net-30": ("invoices",),
    "fin-ap-dup-invoice-fuzzy-audit": ("vouchers",),
    "fin-ap-ers-self-billing-remit": ("receipts",),
    "fin-ap-freight-landed-cost-alloc": ("duty_cents", "freight_cents", "skus"),
    "fin-ap-volume-rebate-tier-calc": ("tiers", "ytd_spend_cents"),
    "fin-ap-w9-tin-format-audit": ("vendors",),
    "fin-ap-tne-policy-exception-log": ("claims", "policy_cap_cents"),
    "fin-ap-dup-vendor-master-audit": ("vendors",),
    "fin-ap-cross-emp-dup-expense": ("claims",),
    "fin-gl-nacha-return-noc-je": ("items",),
    "fin-gl-paypal-multicurr-clear": ("txns",),
    "fin-gl-shopify-payments-clear": ("payouts",),
    "fin-gl-ofx-qfx-fitid-recon": ("txns",),
    "fin-gl-qif-split-double-entry": ("splits",),
    "fin-gl-bnpl-affirm-klarna-tie": ("payouts",),
    "fin-gl-payroll-impound-clearing": ("impound_debit_cents", "register_total_cents"),
    "fin-gl-p2p-venmo-zelle-biz-tie": ("txns",),
    "fin-gl-merchant-rolling-reserve": ("hold_pct", "released_cents", "volume_cents"),
    "fin-gl-prepaid-straight-line": ("months", "prepaid_cents"),
    "fin-gl-realized-unrealized-fx": ("lots",),
}

ID_RX = re.compile(r"^[A-Za-z0-9_-]{1,24}$")
DG_RX = re.compile(r"^[0-9]+$")
IN_RX = re.compile(r"^-?[0-9]+$")
EIN_RX = re.compile(r"^[0-9]{2}-[0-9]{7}$")
SSN_RX = re.compile(r"^[0-9]{3}-[0-9]{2}-[0-9]{4}$")


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _tbl(v: Any, nc: int) -> list[list[str]] | None:
    if type(v) is not str or not v.strip() or any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    if not ps:
        return None
    rs = [[c.strip() for c in p.split(":")] for p in ps]
    return rs if all(len(r) == nc and ID_RX.fullmatch(r[0]) for r in rs) else None


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    slug: str | None = None
    kv: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        hit = False
        for tag in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(tag):
                slug = TITLE_INDEX.get(s[len(tag):].strip())
                hit = True
                break
        if hit:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            k, rv = s[2:].split(":", 1)
            k, v = k.strip(), rv.strip()
            if v == "":
                kv[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = (v == "true")
            elif v == "null":
                kv[k] = None
            elif IN_RX.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return slug, kv


def _bad_res(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in NEED_KEYS:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = NEED_KEYS[wf]
    for k in f:
        if k not in req:
            return _bad_res(wf)
    ms = sorted(k for k in req if k not in f or f[k] is None)
    if ms:
        return {"missing": ms, "status": "needs_more_data", "task_id": wf}

    if wf == "fin-ap-early-pay-2-10-net-30":
        tb = _tbl(f["invoices"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        dt = sum((int(r[1]) * 2) // 100 for r in tb if int(r[2]) <= 10)
        at = sum(int(r[1]) for r in tb)
        qc = sum(1 for r in tb if int(r[2]) <= 10)
        return {"discount_cents": dt, "invoice_count": len(tb), "net_cents": at - dt, "qualified_count": qc, "status": "valid", "task_id": wf}
    if wf == "fin-ap-dup-invoice-fuzzy-audit":
        tb = _tbl(f["vouchers"], 2)
        if tb is None:
            return _bad_res(wf)
        sn: set[str] = set()
        dp = []
        for r in tb:
            ky = r[1].lstrip("0").lower()
            if not ky:
                return _bad_res(wf)
            if ky in sn:
                dp.append(r[0])
            sn.add(ky)
        return {"dup_count": len(dp), "dup_ids": sorted(dp), "status": "valid", "task_id": wf, "voucher_count": len(tb)}
    if wf == "fin-ap-ers-self-billing-remit":
        tb = _tbl(f["receipts"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        return {"line_count": len(tb), "status": "valid", "task_id": wf, "voucher_cents": sum(int(r[1]) * int(r[2]) for r in tb)}
    if wf == "fin-ap-freight-landed-cost-alloc":
        tb, fr, dy = _tbl(f["skus"], 2), f["freight_cents"], f["duty_cents"]
        if tb is None or type(fr) is not int or fr < 0 or type(dy) is not int or dy < 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        st = sum(int(r[1]) for r in tb)
        return {"landed_cents": st + fr + dy, "sku_count": len(tb), "sku_cents": st, "status": "valid", "task_id": wf}
    if wf == "fin-ap-volume-rebate-tier-calc":
        sp, tb = f["ytd_spend_cents"], _tbl(f["tiers"], 2)
        if type(sp) is not int or sp < 0 or tb is None or any(not DG_RX.fullmatch(r[0]) or not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        bp = max((int(r[1]) for r in tb if sp >= int(r[0])), default=0)
        return {"applied_bp": bp, "rebate_cents": (sp * bp) // 10000, "status": "valid", "task_id": wf}
    if wf == "fin-ap-w9-tin-format-audit":
        tb = _tbl(f["vendors"], 2)
        if tb is None:
            return _bad_res(wf)
        bd = sorted(r[0] for r in tb if r[1].lower() == "none" or (not EIN_RX.fullmatch(r[1]) and not SSN_RX.fullmatch(r[1])))
        return {"invalid_ids": bd, "status": "valid", "task_id": wf, "vendor_count": len(tb)}
    if wf == "fin-ap-tne-policy-exception-log":
        tb, cp = _tbl(f["claims"], 2), f["policy_cap_cents"]
        if tb is None or type(cp) is not int or cp <= 0 or any(not DG_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        return {"claim_count": len(tb), "hold_ids": sorted(r[0] for r in tb if int(r[1]) > cp), "status": "valid", "task_id": wf}
    if wf == "fin-ap-dup-vendor-master-audit":
        tb = _tbl(f["vendors"], 2)
        if tb is None:
            return _bad_res(wf)
        sn2: set[str] = set()
        dp2 = []
        for r in tb:
            k2 = r[1].lower()
            if k2 in sn2:
                dp2.append(r[0])
            sn2.add(k2)
        return {"cluster_dups": sorted(dp2), "status": "valid", "task_id": wf, "vendor_count": len(tb)}
    if wf == "fin-ap-cross-emp-dup-expense":
        tb = _tbl(f["claims"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        sn3: set[tuple[str, str]] = set()
        dp3 = []
        for r in tb:
            sg = (r[1].lower(), r[2])
            if sg in sn3:
                dp3.append(r[0])
            sn3.add(sg)
        return {"claim_count": len(tb), "dup_ids": sorted(dp3), "status": "valid", "task_id": wf}
    if wf == "fin-gl-nacha-return-noc-je":
        tb = _tbl(f["items"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[2]) or r[1].upper()[:1] not in ("R", "C") for r in tb):
            return _bad_res(wf)
        rt = sum(int(r[2]) for r in tb if r[1].upper().startswith("R"))
        nc = sum(1 for r in tb if r[1].upper().startswith("C"))
        return {"item_count": len(tb), "noc_count": nc, "reversal_cents": rt, "status": "valid", "task_id": wf}
    if wf == "fin-gl-paypal-multicurr-clear":
        tb = _tbl(f["txns"], 3)
        if tb is None or any(not IN_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        gr, fe = sum(int(r[1]) for r in tb), sum(int(r[2]) for r in tb)
        return {"fee_cents": fe, "gross_cents": gr, "net_cents": gr - fe, "status": "valid", "task_id": wf}
    if wf == "fin-gl-shopify-payments-clear":
        tb = _tbl(f["payouts"], 3)
        if tb is None or any(not IN_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        sl, fe = sum(int(r[1]) for r in tb), sum(int(r[2]) for r in tb)
        return {"clearing_cents": sl - fe, "fee_cents": fe, "sales_cents": sl, "status": "valid", "task_id": wf}
    if wf == "fin-gl-ofx-qfx-fitid-recon":
        tb = _tbl(f["txns"], 2)
        if tb is None or any(not IN_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        sn4: set[str] = set()
        tt = dc = 0
        for r in tb:
            if r[0] in sn4:
                dc += 1
            else:
                sn4.add(r[0])
                tt += int(r[1])
        return {"deduped_cents": tt, "dup_count": dc, "status": "valid", "task_id": wf, "unique_count": len(sn4)}
    if wf == "fin-gl-qif-split-double-entry":
        tb = _tbl(f["splits"], 2)
        if tb is None or any(not IN_RX.fullmatch(r[1]) for r in tb):
            return _bad_res(wf)
        db = sum(int(r[1]) for r in tb if int(r[1]) >= 0)
        cr = sum(-int(r[1]) for r in tb if int(r[1]) < 0)
        return {"balanced": db == cr, "credit_cents": cr, "debit_cents": db, "status": "valid", "task_id": wf}
    if wf == "fin-gl-bnpl-affirm-klarna-tie":
        tb = _tbl(f["payouts"], 3)
        if tb is None or any(not DG_RX.fullmatch(r[1]) or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        gr, md = sum(int(r[1]) for r in tb), sum(int(r[2]) for r in tb)
        return {"gross_cents": gr, "mdr_cents": md, "net_cents": gr - md, "status": "valid", "task_id": wf}
    if wf == "fin-gl-payroll-impound-clearing":
        db, rg = f["impound_debit_cents"], f["register_total_cents"]
        if type(db) is not int or db < 0 or type(rg) is not int or rg < 0:
            return _bad_res(wf)
        return {"diff_cents": db - rg, "status": "valid", "task_id": wf, "zero_cleared": db == rg}
    if wf == "fin-gl-p2p-venmo-zelle-biz-tie":
        tb = _tbl(f["txns"], 3)
        if tb is None or any(r[1].lower() not in ("ar", "draw") or not DG_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        ar = sum(int(r[2]) for r in tb if r[1].lower() == "ar")
        dr = sum(int(r[2]) for r in tb if r[1].lower() == "draw")
        return {"ar_cents": ar, "draw_cents": dr, "status": "valid", "task_id": wf}
    if wf == "fin-gl-merchant-rolling-reserve":
        vl, pc, rl = f["volume_cents"], f["hold_pct"], f["released_cents"]
        if any(type(x) is not int or x < 0 for x in (vl, pc, rl)) or pc > 100:
            return _bad_res(wf)
        hd = (vl * pc) // 100
        return {"ending_reserve_cents": max(0, hd - rl), "held_cents": hd, "status": "valid", "task_id": wf}
    if wf == "fin-gl-prepaid-straight-line":
        pp, ms = f["prepaid_cents"], f["months"]
        if type(pp) is not int or pp < 0 or type(ms) is not int or ms <= 0:
            return _bad_res(wf)
        return {"monthly_amort_cents": pp // ms, "status": "valid", "task_id": wf}
    if wf == "fin-gl-realized-unrealized-fx":
        tb = _tbl(f["lots"], 3)
        if tb is None or any(r[1].lower() not in ("settled", "open") or not IN_RX.fullmatch(r[2]) for r in tb):
            return _bad_res(wf)
        rl2 = sum(int(r[2]) for r in tb if r[1].lower() == "settled")
        un2 = sum(int(r[2]) for r in tb if r[1].lower() == "open")
        return {"realized_cents": rl2, "status": "valid", "task_id": wf, "unrealized_cents": un2}
    return _bad_res(wf, "bad_shape")


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw:
        return ["FIX: empty output; return compact JSON only."]
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None or wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return ["FIX: missing an explicit input bullet key."]
        for k in fields:
            if k not in bullets:
                return ["FIX: unexpected key not listed in the input."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy exact characters inside quotes, one pair of quotes only)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            pkeys = ", ".join(sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                return [f"FIX: fields must contain ONLY the input bullet key(s): [{pkeys}]. Omit all other keys; never emit empty strings or guessed values."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: rendered output disagrees with input bullet key(s): [{pkeys}]. Copy each listed bullet verbatim with exact JSON types (quoted -> ONE pair of JSON quotes only, unquoted digits -> bare number, true/false -> boolean)."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        return [] if _eq_strict(_compute(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
