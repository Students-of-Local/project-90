#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-health-adm-01 (20 healthcare-admin workflows)."""
from __future__ import annotations

import json
import re
import sys
from typing import Any

INT_RE = re.compile(r"^-?[0-9]+$")
CDT_RE = re.compile(r"^D[0-9]{4}$")


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_bool(v: Any) -> bool:
    return type(v) is bool


def _is_txt(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not any(ord(c) < 32 or ord(c) == 127 for c in v)


def _split_rows(s: Any) -> list[list[str]] | None:
    if not _is_txt(s):
        return None
    parts = [p.strip() for p in s.split("|") if p.strip()]
    return [[c.strip() for c in p.split(":")] for p in parts] if parts else None


def _pint(s: str) -> int | None:
    s = s.strip()
    return int(s) if INT_RE.fullmatch(s) else None


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, miss: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(miss)}


def _r_cms1500(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _split_rows(f.get("boxes"))
    if rows is None or any(len(r) != 2 or not r[0] or not r[1] for r in rows):
        return _bad(wf)
    tags = {r[1] for r in rows}
    hd, hs = "dx" in tags, "svc" in tags
    return {"task_id": wf, "status": "valid", "box_count": len(rows), "has_dx": hd, "has_svc": hs, "complete": hd and hs}


def _r_cob_order(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _split_rows(f.get("policies"))
    if rows is None:
        return _bad(wf)
    cands = []
    for r in rows:
        if len(r) != 2 or not r[0]:
            return _bad(wf)
        rk = _pint(r[1])
        if rk is None or rk <= 0:
            return _bad(wf)
        cands.append((rk, r[0]))
    cands.sort()
    return {"task_id": wf, "status": "valid", "policy_count": len(rows), "primary_id": cands[0][1], "min_rank": cands[0][0]}


def _r_cob_sec(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    allw, p1, cap = f.get("allowed_cents"), f.get("primary_paid_cents"), f.get("sec_cap_cents")
    if not all(_is_int(x) and x >= 0 for x in (allw, p1, cap)):
        return _bad(wf)
    rem = max(0, allw - p1)
    p2 = min(rem, cap)
    return {"task_id": wf, "status": "valid", "remaining_cents": rem, "sec_paid_cents": p2, "writeoff_cents": max(0, rem - p2)}


def _r_msp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    esz, egph, a65 = f.get("emp_size"), f.get("has_egph"), f.get("age_65_plus")
    if not _is_int(esz) or esz < 0 or not _is_bool(egph) or not _is_bool(a65):
        return _bad(wf)
    eg_pri = a65 and egph and esz >= 20
    return {"task_id": wf, "status": "valid", "egph_primary": eg_pri, "medicare_primary": not eg_pri, "msp_conflict": eg_pri}


def _r_ded_credit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pp, nd = f.get("prior_paid_cents"), f.get("new_deduct_cents")
    if not _is_int(pp) or not _is_int(nd) or pp < 0 or nd < 0:
        return _bad(wf)
    cr = min(pp, nd)
    rem = nd - cr
    return {"task_id": wf, "status": "valid", "credit_cents": cr, "remaining_deduct_cents": rem, "deduct_met": rem == 0}


def _r_waterfall(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    clm, drem, cbp = f.get("claim_cents"), f.get("deduct_rem_cents"), f.get("coins_bp")
    if not all(_is_int(x) and x >= 0 for x in (clm, drem, cbp)) or cbp > 10000:
        return _bad(wf)
    da = min(clm, drem)
    aft = clm - da
    ca = (aft * cbp) // 10000
    return {"task_id": wf, "status": "valid", "deduct_applied": da, "coins_applied": ca, "payer_paid": aft - ca}


def _r_copay(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    prev, cp = f.get("is_preventive"), f.get("copay_cents")
    if not _is_bool(prev) or not _is_int(cp) or cp < 0:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "patient_owes_cents": 0 if prev else cp, "waived": prev, "benefit_tier": "preventive" if prev else "standard"}


def _r_dme(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mo, rt = f.get("month_num"), f.get("monthly_rate_cents")
    if not _is_int(mo) or not _is_int(rt) or mo <= 0 or rt < 0:
        return _bad(wf)
    eff = rt if mo <= 3 else ((rt * 75) // 100 if mo <= 13 else 0)
    return {"task_id": wf, "status": "valid", "is_purchase_month": mo >= 13, "rate_cents": eff, "cap_reached": mo > 13}


def _r_cpap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tot, okd = f.get("days_total"), f.get("days_4h_plus")
    if not _is_int(tot) or not _is_int(okd) or tot <= 0 or okd < 0 or okd > tot:
        return _bad(wf)
    bp = (okd * 10000) // tot
    need = (tot * 7 + 9) // 10
    return {"task_id": wf, "status": "valid", "pct_bp": bp, "compliant": bp >= 7000, "short_days": max(0, need - okd)}


def _r_dnfb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _split_rows(f.get("claims"))
    if rows is None:
        return _bad(wf)
    o14 = []
    o30 = 0
    for r in rows:
        if len(r) != 2 or not r[0]:
            return _bad(wf)
        d = _pint(r[1])
        if d is None or d < 0:
            return _bad(wf)
        if d > 14:
            o14.append(r[0])
        if d > 30:
            o30 += 1
    return {"task_id": wf, "status": "valid", "claim_count": len(rows), "over_14_ids": sorted(o14), "over_30_count": o30}


def _r_fqhc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pps, mco, vis = f.get("pps_rate_cents"), f.get("mco_paid_cents"), f.get("visits")
    if not all(_is_int(x) and x >= 0 for x in (pps, mco, vis)):
        return _bad(wf)
    tp = pps * vis
    tm = mco * vis
    return {"task_id": wf, "status": "valid", "total_pps_cents": tp, "total_mco_cents": tm, "wrap_due_cents": max(0, tp - tm)}


def _r_mppr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    raw = f.get("proc_cents")
    if not _is_txt(raw):
        return _bad(wf)
    vals = []
    for p in raw.split("|"):
        p = p.strip()
        if not p:
            continue
        v = _pint(p)
        if v is None or v < 0:
            return _bad(wf)
        vals.append(v)
    if not vals:
        return _bad(wf)
    vals.sort(reverse=True)
    tot = vals[0] + sum(x // 2 for x in vals[1:])
    return {"task_id": wf, "status": "valid", "proc_count": len(vals), "highest_cents": vals[0], "total_allowed_cents": tot}


def _r_mod62(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    na, nb, sa, sb = f.get("npi_a"), f.get("npi_b"), f.get("spec_a"), f.get("spec_b")
    if not all(_is_txt(x) for x in (na, nb, sa, sb)):
        return _bad(wf)
    dn = na.strip() != nb.strip()
    ds = sa.strip().lower() != sb.strip().lower()
    return {"task_id": wf, "status": "valid", "distinct_npi": dn, "distinct_spec": ds, "mod62_valid": dn and ds}


def _r_global(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sd, vd, gd = f.get("surgery_day"), f.get("visit_day"), f.get("global_days")
    if not all(_is_int(x) for x in (sd, vd, gd)) or vd < sd or gd not in (0, 10, 90):
        return _bad(wf)
    dp = vd - sd
    inw = dp <= gd
    return {"task_id": wf, "status": "valid", "days_post": dp, "in_window": inw, "billable_separate": not inw}


def _r_dental_cdt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    raw = f.get("codes")
    if not _is_txt(raw):
        return _bad(wf)
    cs = [x.strip().upper() for x in raw.split("|") if x.strip()]
    if not cs:
        return _bad(wf)
    bad = sorted(c for c in cs if not CDT_RE.fullmatch(c))
    return {"task_id": wf, "status": "valid", "code_count": len(cs), "valid_cdt_count": len(cs) - len(bad), "invalid_codes": bad}


def _r_dental_max(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    am, ytd, clm = f.get("annual_max_cents"), f.get("ytd_paid_cents"), f.get("claim_cov_cents")
    if not all(_is_int(x) and x >= 0 for x in (am, ytd, clm)):
        return _bad(wf)
    rem = max(0, am - ytd)
    pay = min(rem, clm)
    return {"task_id": wf, "status": "valid", "remaining_max_cents": rem, "plan_pays_cents": pay, "patient_excess_cents": clm - pay}


def _r_cms838(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _split_rows(f.get("credits"))
    if rows is None:
        return _bad(wf)
    nz = tot = 0
    for r in rows:
        if len(r) != 2 or not r[0]:
            return _bad(wf)
        c = _pint(r[1])
        if c is None or c < 0:
            return _bad(wf)
        tot += c
        if c > 0:
            nz += 1
    return {"task_id": wf, "status": "valid", "account_count": len(rows), "nonzero_count": nz, "total_credit_cents": tot}


def _r_cms2552(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _split_rows(f.get("days"))
    fte = f.get("fte_tenths")
    if rows is None or not _is_int(fte) or fte <= 0:
        return _bad(wf)
    tot = 0
    for r in rows:
        if len(r) != 2 or not r[0]:
            return _bad(wf)
        d = _pint(r[1])
        if d is None or d < 0:
            return _bad(wf)
        tot += d
    return {"task_id": wf, "status": "valid", "unit_count": len(rows), "total_days": tot, "days_per_fte_x10": (tot * 100) // fte}


def _r_msdrg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _split_rows(f.get("dx"))
    if rows is None:
        return _bad(wf)
    mc = cc = 0
    for r in rows:
        if len(r) != 2 or not r[0]:
            return _bad(wf)
        st = r[1].upper()
        if st == "MCC":
            mc += 1
        elif st == "CC":
            cc += 1
    tier = "MCC" if mc > 0 else ("CC" if cc > 0 else "NON_CC")
    return {"task_id": wf, "status": "valid", "dx_count": len(rows), "mcc_count": mc, "cc_count": cc, "tier": tier}


def _r_pcs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    raw = f.get("pcs")
    if not _is_txt(raw):
        return _bad(wf)
    cs = [x.strip().upper() for x in raw.split("|") if x.strip()]
    if not cs:
        return _bad(wf)
    roots = sorted({c[:2] for c in cs if len(c) >= 2})
    card = sum(1 for c in cs if c.startswith("02"))
    return {"task_id": wf, "status": "valid", "proc_count": len(cs), "roots": roots, "cardiac_count": card}


REQUIRED: dict[str, list[str]] = {
    "med-cms1500-to-x12-837p-map": ["boxes"],
    "med-cob-primary-order-resolver": ["policies"],
    "med-cob-secondary-calc-modes": ["allowed_cents", "primary_paid_cents", "sec_cap_cents"],
    "med-cob-commercial-govt-msp-audit": ["emp_size", "has_egph", "age_65_plus"],
    "med-cob-commercial-deductible-credit": ["prior_paid_cents", "new_deduct_cents"],
    "med-deductible-oop-waterfall": ["claim_cents", "deduct_rem_cents", "coins_bp"],
    "med-copay-vs-preventive-rule-eval": ["is_preventive", "copay_cents"],
    "med-dme-capped-rental-tracker": ["month_num", "monthly_rate_cents"],
    "med-cpap-e0601-90day-compliance": ["days_total", "days_4h_plus"],
    "med-dnfb-hold-aging-classifier": ["claims"],
    "med-fqhc-rhc-pps-wrap-reconcile": ["pps_rate_cents", "mco_paid_cents", "visits"],
    "med-diagnostic-imaging-mppr-calc": ["proc_cents"],
    "med-co-surgeon-modifier-62-pair": ["npi_a", "npi_b", "spec_a", "spec_b"],
    "med-global-surgical-window-audit": ["surgery_day", "visit_day", "global_days"],
    "med-dental-cdt-j400-claim-audit": ["codes"],
    "med-dental-cob-annual-max-calc": ["annual_max_cents", "ytd_paid_cents", "claim_cov_cents"],
    "med-cms838-credit-balance-report": ["credits"],
    "med-cms2552-s3-patient-days-tie": ["days", "fte_tenths"],
    "med-icd10cm-msdrg-mcc-cc-tagger": ["dx"],
    "med-icd10pcs-ccsr-procedure-map": ["pcs"],
}

HANDLERS = {
    "med-cms1500-to-x12-837p-map": _r_cms1500,
    "med-cob-primary-order-resolver": _r_cob_order,
    "med-cob-secondary-calc-modes": _r_cob_sec,
    "med-cob-commercial-govt-msp-audit": _r_msp,
    "med-cob-commercial-deductible-credit": _r_ded_credit,
    "med-deductible-oop-waterfall": _r_waterfall,
    "med-copay-vs-preventive-rule-eval": _r_copay,
    "med-dme-capped-rental-tracker": _r_dme,
    "med-cpap-e0601-90day-compliance": _r_cpap,
    "med-dnfb-hold-aging-classifier": _r_dnfb,
    "med-fqhc-rhc-pps-wrap-reconcile": _r_fqhc,
    "med-diagnostic-imaging-mppr-calc": _r_mppr,
    "med-co-surgeon-modifier-62-pair": _r_mod62,
    "med-global-surgical-window-audit": _r_global,
    "med-dental-cdt-j400-claim-audit": _r_dental_cdt,
    "med-dental-cob-annual-max-calc": _r_dental_max,
    "med-cms838-credit-balance-report": _r_cms838,
    "med-cms2552-s3-patient-days-tie": _r_cms2552,
    "med-icd10cm-msdrg-mcc-cc-tagger": _r_msdrg,
    "med-icd10pcs-ccsr-procedure-map": _r_pcs,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _bad(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _bad(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
    if not raw.strip():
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
    out = render_payload(obj)
    print(json.dumps(out, separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
