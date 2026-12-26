#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-fin-tax-01 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

_ID_PAT = re.compile(r"^[A-Za-z0-9_-]{1,24}$")
_NUM_PAT = re.compile(r"^[0-9]+$")
_SGN_PAT = re.compile(r"^-?[0-9]+$")
_EIN_PAT = re.compile(r"^[0-9]{2}-[0-9]{7}$")
_SSN_PAT = re.compile(r"^[0-9]{3}-[0-9]{2}-[0-9]{4}$")


def _inv(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"error": code, "status": "invalid", "task_id": wf}


def _miss(wf: str, keys: list[str]) -> dict[str, Any]:
    return {"missing": sorted(keys), "status": "needs_more_data", "task_id": wf}


def _ok_str(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(ch) in ("Cc", "Cf") for ch in val)


def _rows(val: Any, width: int) -> list[list[str]] | None:
    if not _ok_str(val):
        return None
    parts = [p.strip() for p in val.split("|") if p.strip()]
    if not parts:
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = [c.strip() for c in p.split(":")]
        if len(cols) != width or not _ID_PAT.fullmatch(cols[0]):
            return None
        out.append(cols)
    return out


def _pos(v: Any) -> bool:
    return type(v) is int and v > 0


def _nn(v: Any) -> bool:
    return type(v) is int and v >= 0


def _r_2_10(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["invoices"], 3)
    if rs is None:
        return _inv(wf)
    disc_tot = net_tot = qual = 0
    for _, amt_s, days_s in rs:
        if not _NUM_PAT.fullmatch(amt_s) or not _NUM_PAT.fullmatch(days_s):
            return _inv(wf)
        amt, days = int(amt_s), int(days_s)
        d = (amt * 2) // 100 if days <= 10 else 0
        disc_tot += d
        net_tot += amt - d
        if days <= 10:
            qual += 1
    return {"discount_cents": disc_tot, "invoice_count": len(rs), "net_cents": net_tot, "qualified_count": qual, "status": "valid", "task_id": wf}


def _r_dup_inv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["vouchers"], 2)
    if rs is None:
        return _inv(wf)
    seen: set[str] = set()
    dups: list[str] = []
    for vid, norm_id in rs:
        key = norm_id.lstrip("0").lower()
        if not key:
            return _inv(wf)
        if key in seen:
            dups.append(vid)
        seen.add(key)
    return {"dup_count": len(dups), "dup_ids": sorted(dups), "status": "valid", "task_id": wf, "voucher_count": len(rs)}


def _r_ers(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["receipts"], 3)
    if rs is None:
        return _inv(wf)
    tot = 0
    for _, qty_s, unit_s in rs:
        if not _NUM_PAT.fullmatch(qty_s) or not _NUM_PAT.fullmatch(unit_s):
            return _inv(wf)
        tot += int(qty_s) * int(unit_s)
    return {"line_count": len(rs), "status": "valid", "task_id": wf, "voucher_cents": tot}


def _r_landed(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, fr, dy = _rows(f["skus"], 2), f["freight_cents"], f["duty_cents"]
    if rs is None or not _nn(fr) or not _nn(dy):
        return _inv(wf)
    sku_tot = 0
    for _, amt_s in rs:
        if not _NUM_PAT.fullmatch(amt_s):
            return _inv(wf)
        sku_tot += int(amt_s)
    return {"landed_cents": sku_tot + fr + dy, "sku_count": len(rs), "sku_cents": sku_tot, "status": "valid", "task_id": wf}


def _r_rebate(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, tiers = f["ytd_spend_cents"], _rows(f["tiers"], 2)
    if not _nn(sp) or tiers is None:
        return _inv(wf)
    best_bp = 0
    for th_s, bp_s in tiers:
        if not _NUM_PAT.fullmatch(th_s) or not _NUM_PAT.fullmatch(bp_s):
            return _inv(wf)
        if sp >= int(th_s) and int(bp_s) > best_bp:
            best_bp = int(bp_s)
    return {"applied_bp": best_bp, "rebate_cents": (sp * best_bp) // 10000, "status": "valid", "task_id": wf}


def _r_w9(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["vendors"], 2)
    if rs is None:
        return _inv(wf)
    bad = []
    for vid, tin in rs:
        if tin.lower() == "none" or (not _EIN_PAT.fullmatch(tin) and not _SSN_PAT.fullmatch(tin)):
            bad.append(vid)
    return {"invalid_ids": sorted(bad), "status": "valid", "task_id": wf, "vendor_count": len(rs)}


def _r_tne(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, cap = _rows(f["claims"], 2), f["policy_cap_cents"]
    if rs is None or not _pos(cap):
        return _inv(wf)
    holds = []
    for cid, amt_s in rs:
        if not _NUM_PAT.fullmatch(amt_s):
            return _inv(wf)
        if int(amt_s) > cap:
            holds.append(cid)
    return {"claim_count": len(rs), "hold_ids": sorted(holds), "status": "valid", "task_id": wf}


def _r_dup_vendor(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["vendors"], 2)
    if rs is None:
        return _inv(wf)
    seen: dict[str, str] = {}
    dups: list[str] = []
    for vid, tin in rs:
        k = tin.lower()
        if k in seen:
            dups.append(vid)
        else:
            seen[k] = vid
    return {"cluster_dups": sorted(dups), "status": "valid", "task_id": wf, "vendor_count": len(rs)}


def _r_cross_emp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["claims"], 3)
    if rs is None:
        return _inv(wf)
    seen: set[tuple[str, str]] = set()
    dups: list[str] = []
    for cid, merch, amt_s in rs:
        if not _NUM_PAT.fullmatch(amt_s):
            return _inv(wf)
        sig = (merch.lower(), amt_s)
        if sig in seen:
            dups.append(cid)
        seen.add(sig)
    return {"claim_count": len(rs), "dup_ids": sorted(dups), "status": "valid", "task_id": wf}


def _r_nacha(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["items"], 3)
    if rs is None:
        return _inv(wf)
    ret_tot = noc_c = 0
    for _, code, amt_s in rs:
        if not _NUM_PAT.fullmatch(amt_s):
            return _inv(wf)
        cu = code.upper()
        if cu.startswith("R"):
            ret_tot += int(amt_s)
        elif cu.startswith("C"):
            noc_c += 1
        else:
            return _inv(wf)
    return {"item_count": len(rs), "noc_count": noc_c, "reversal_cents": ret_tot, "status": "valid", "task_id": wf}


def _r_paypal(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["txns"], 3)
    if rs is None:
        return _inv(wf)
    gross = fees = 0
    for _, g_s, f_s in rs:
        if not _SGN_PAT.fullmatch(g_s) or not _NUM_PAT.fullmatch(f_s):
            return _inv(wf)
        gross += int(g_s)
        fees += int(f_s)
    return {"fee_cents": fees, "gross_cents": gross, "net_cents": gross - fees, "status": "valid", "task_id": wf}


def _r_shopify(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["payouts"], 3)
    if rs is None:
        return _inv(wf)
    sales = fees = 0
    for _, s_s, f_s in rs:
        if not _SGN_PAT.fullmatch(s_s) or not _NUM_PAT.fullmatch(f_s):
            return _inv(wf)
        sales += int(s_s)
        fees += int(f_s)
    return {"clearing_cents": sales - fees, "fee_cents": fees, "sales_cents": sales, "status": "valid", "task_id": wf}


def _r_ofx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["txns"], 2)
    if rs is None:
        return _inv(wf)
    seen: set[str] = set()
    tot = dups = 0
    for fid, amt_s in rs:
        if not _SGN_PAT.fullmatch(amt_s):
            return _inv(wf)
        if fid in seen:
            dups += 1
            continue
        seen.add(fid)
        tot += int(amt_s)
    return {"deduped_cents": tot, "dup_count": dups, "status": "valid", "task_id": wf, "unique_count": len(seen)}


def _r_qif(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["splits"], 2)
    if rs is None:
        return _inv(wf)
    deb = cred = 0
    for _, amt_s in rs:
        if not _SGN_PAT.fullmatch(amt_s):
            return _inv(wf)
        v = int(amt_s)
        if v >= 0:
            deb += v
        else:
            cred += -v
    return {"balanced": deb == cred, "credit_cents": cred, "debit_cents": deb, "status": "valid", "task_id": wf}


def _r_bnpl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["payouts"], 3)
    if rs is None:
        return _inv(wf)
    gross = mdr = 0
    for _, g_s, f_s in rs:
        if not _NUM_PAT.fullmatch(g_s) or not _NUM_PAT.fullmatch(f_s):
            return _inv(wf)
        gross += int(g_s)
        mdr += int(f_s)
    return {"gross_cents": gross, "mdr_cents": mdr, "net_cents": gross - mdr, "status": "valid", "task_id": wf}


def _r_impound(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    deb_c, reg_c = f["impound_debit_cents"], f["register_total_cents"]
    if not _nn(deb_c) or not _nn(reg_c):
        return _inv(wf)
    diff = deb_c - reg_c
    return {"diff_cents": diff, "status": "valid", "task_id": wf, "zero_cleared": diff == 0}


def _r_p2p(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["txns"], 3)
    if rs is None:
        return _inv(wf)
    ar_tot = draw_tot = 0
    for _, kind, amt_s in rs:
        if not _NUM_PAT.fullmatch(amt_s):
            return _inv(wf)
        kl = kind.lower()
        if kl == "ar":
            ar_tot += int(amt_s)
        elif kl == "draw":
            draw_tot += int(amt_s)
        else:
            return _inv(wf)
    return {"ar_cents": ar_tot, "draw_cents": draw_tot, "status": "valid", "task_id": wf}


def _r_reserve(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vol, pct, rel = f["volume_cents"], f["hold_pct"], f["released_cents"]
    if not _nn(vol) or not _nn(pct) or pct > 100 or not _nn(rel):
        return _inv(wf)
    held = (vol * pct) // 100
    return {"ending_reserve_cents": max(0, held - rel), "held_cents": held, "status": "valid", "task_id": wf}


def _r_prepaid(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tot, mos = f["prepaid_cents"], f["months"]
    if not _nn(tot) or not _pos(mos):
        return _inv(wf)
    return {"monthly_amort_cents": tot // mos, "status": "valid", "task_id": wf}


def _r_fx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _rows(f["lots"], 3)
    if rs is None:
        return _inv(wf)
    real_c = unreal_c = 0
    for _, kind, delta_s in rs:
        if not _SGN_PAT.fullmatch(delta_s):
            return _inv(wf)
        kl = kind.lower()
        if kl == "settled":
            real_c += int(delta_s)
        elif kl == "open":
            unreal_c += int(delta_s)
        else:
            return _inv(wf)
    return {"realized_cents": real_c, "status": "valid", "task_id": wf, "unrealized_cents": unreal_c}


SPECS: dict[str, tuple[tuple[str, ...], Any]] = {
    "fin-ap-early-pay-2-10-net-30": (("invoices",), _r_2_10),
    "fin-ap-dup-invoice-fuzzy-audit": (("vouchers",), _r_dup_inv),
    "fin-ap-ers-self-billing-remit": (("receipts",), _r_ers),
    "fin-ap-freight-landed-cost-alloc": (("duty_cents", "freight_cents", "skus"), _r_landed),
    "fin-ap-volume-rebate-tier-calc": (("tiers", "ytd_spend_cents"), _r_rebate),
    "fin-ap-w9-tin-format-audit": (("vendors",), _r_w9),
    "fin-ap-tne-policy-exception-log": (("claims", "policy_cap_cents"), _r_tne),
    "fin-ap-dup-vendor-master-audit": (("vendors",), _r_dup_vendor),
    "fin-ap-cross-emp-dup-expense": (("claims",), _r_cross_emp),
    "fin-gl-nacha-return-noc-je": (("items",), _r_nacha),
    "fin-gl-paypal-multicurr-clear": (("txns",), _r_paypal),
    "fin-gl-shopify-payments-clear": (("payouts",), _r_shopify),
    "fin-gl-ofx-qfx-fitid-recon": (("txns",), _r_ofx),
    "fin-gl-qif-split-double-entry": (("splits",), _r_qif),
    "fin-gl-bnpl-affirm-klarna-tie": (("payouts",), _r_bnpl),
    "fin-gl-payroll-impound-clearing": (("impound_debit_cents", "register_total_cents"), _r_impound),
    "fin-gl-p2p-venmo-zelle-biz-tie": (("txns",), _r_p2p),
    "fin-gl-merchant-rolling-reserve": (("hold_pct", "released_cents", "volume_cents"), _r_reserve),
    "fin-gl-prepaid-straight-line": (("months", "prepaid_cents"), _r_prepaid),
    "fin-gl-realized-unrealized-fx": (("lots",), _r_fx),
}


def render_output(payload: dict[str, Any]) -> dict[str, Any]:
    if type(payload) is not dict or set(payload.keys()) != {"workflow", "fields"}:
        return _inv("unknown", "bad_shape")
    wf, f = payload.get("workflow"), payload.get("fields")
    if type(wf) is not str or wf not in SPECS or type(f) is not dict:
        return _inv("unknown", "bad_shape")
    req, fn = SPECS[wf]
    for k in f:
        if k not in req:
            return _inv(wf)
    missing = [k for k in req if k not in f or f[k] is None]
    if missing:
        return _miss(wf, missing)
    return fn(wf, f)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    raw = open(args[1], "r", encoding="utf-8").read() if (len(args) >= 2 and args[0] == "--input") else sys.stdin.read()
    raw = raw.strip()
    if not raw:
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render_output(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
