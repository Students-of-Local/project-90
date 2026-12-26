#!/usr/bin/env python3
"""Independent clean-room verifier for n90-health-adm-01 (zero AST duplicates with render.py)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

TITLE_MAP: dict[str, str] = {
    "CMS-1500 structured JSON to X12 837P loop/segment crosswalk verifier": "med-cms1500-to-x12-837p-map",
    "Multi-policy patient coverage table to deterministic COB primary-payer rank": "med-cob-primary-order-resolver",
    "Primary ERA + secondary benefit contract to COB payout & writeoff math": "med-cob-secondary-calc-modes",
    "Active Medicare beneficiary intake questionnaire to MSP conflict detector": "med-cob-commercial-govt-msp-audit",
    "Mid-year employer plan switch prior-deductible carryover credit calc": "med-cob-commercial-deductible-credit",
    "Sequential allowed claims vs embedded/aggregate family deductible waterfall": "med-deductible-oop-waterfall",
    "Benefit schedule + CPT/ICD-10 preventive flags to cost-share assignment": "med-copay-vs-preventive-rule-eval",
    "DME capped-rental claim history to month 1-13 rate & purchase conversion": "med-dme-capped-rental-tracker",
    "CPAP E0601 90-day adherence telemetry (>=4h/night 70% of 30d) billing gate": "med-cpap-e0601-90day-compliance",
    "Hospital DNFB (Discharged Not Final Billed) queue aging & hold-reason rollup": "med-dnfb-hold-aging-classifier",
    "FQHC G0466-G0470 qualifying visit + Medicaid PPS wraparound payment tie": "med-fqhc-rhc-pps-wrap-reconcile",
    "CMS Multiple Procedure Payment Reduction (MPPR) on contiguous imaging CT/MR": "med-diagnostic-imaging-mppr-calc",
    "Co-surgeon modifier 62 paired claims across two different-specialty NPIs": "med-co-surgeon-modifier-62-pair",
    "Follow-up E/M claims vs index surgery 0/10/90-day global period detector": "med-global-surgical-window-audit",
    "Dental ADA J400 claim CDT D-codes, tooth/surface/quadrant & freq check": "med-dental-cdt-j400-claim-audit",
    "Dental preventive/basic/major coinsurance tiers & annual-maximum tracker": "med-dental-cob-annual-max-calc",
    "Quarterly Medicare credit-balance accounts to CMS-838 report table tie": "med-cms838-credit-balance-report",
    "Hospital cost-report CMS-2552-10 Worksheet S-3 patient days & FTE tieout": "med-cms2552-s3-patient-days-tie",
    "ICD-10-CM secondary diagnosis list to CMS MCC / CC / Non-CC status table": "med-icd10cm-msdrg-mcc-cc-tagger",
    "Inpatient ICD-10-PCS codes to AHRQ PRCCSR procedure-domain rollup CSV": "med-icd10pcs-ccsr-procedure-map",
}

REQ_KEYS: dict[str, tuple[str, ...]] = {
    "med-cms1500-to-x12-837p-map": ("boxes",),
    "med-cob-primary-order-resolver": ("policies",),
    "med-cob-secondary-calc-modes": ("allowed_cents", "primary_paid_cents", "sec_cap_cents"),
    "med-cob-commercial-govt-msp-audit": ("emp_size", "has_egph", "age_65_plus"),
    "med-cob-commercial-deductible-credit": ("prior_paid_cents", "new_deduct_cents"),
    "med-deductible-oop-waterfall": ("claim_cents", "deduct_rem_cents", "coins_bp"),
    "med-copay-vs-preventive-rule-eval": ("is_preventive", "copay_cents"),
    "med-dme-capped-rental-tracker": ("month_num", "monthly_rate_cents"),
    "med-cpap-e0601-90day-compliance": ("days_total", "days_4h_plus"),
    "med-dnfb-hold-aging-classifier": ("claims",),
    "med-fqhc-rhc-pps-wrap-reconcile": ("pps_rate_cents", "mco_paid_cents", "visits"),
    "med-diagnostic-imaging-mppr-calc": ("proc_cents",),
    "med-co-surgeon-modifier-62-pair": ("npi_a", "npi_b", "spec_a", "spec_b"),
    "med-global-surgical-window-audit": ("surgery_day", "visit_day", "global_days"),
    "med-dental-cdt-j400-claim-audit": ("codes",),
    "med-dental-cob-annual-max-calc": ("annual_max_cents", "ytd_paid_cents", "claim_cov_cents"),
    "med-cms838-credit-balance-report": ("credits",),
    "med-cms2552-s3-patient-days-tie": ("days", "fte_tenths"),
    "med-icd10cm-msdrg-mcc-cc-tagger": ("dx",),
    "med-icd10pcs-ccsr-procedure-map": ("pcs",),
}

IN_RX = re.compile(r"^-?[0-9]+$")
CD_RX = re.compile(r"^D[0-9]{4}$")


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _ok_s(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and all(32 <= ord(c) != 127 for c in v)


def _ival(s: str) -> int | None:
    return int(s) if IN_RX.fullmatch(s) else None


def _tbl(v: Any) -> list[list[str]] | None:
    if not _ok_s(v):
        return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    return [[c.strip() for c in ch.split(":")] for ch in ps] if ps else None


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    kv: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        hit = False
        for pfx in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(pfx):
                wf = TITLE_MAP.get(s[len(pfx):].strip())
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
    return wf, kv


def _err(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"error": code, "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in REQ_KEYS:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = REQ_KEYS[wf]
    if any(k not in req for k in f):
        return _err(wf)
    miss = sorted(k for k in req if k not in f or f[k] is None)
    if miss:
        return {"missing": miss, "status": "needs_more_data", "task_id": wf}

    if wf == "med-cms1500-to-x12-837p-map":
        tb = _tbl(f["boxes"])
        if tb is None or any(len(r) != 2 or not r[0] or not r[1] for r in tb):
            return _err(wf)
        tg = {r[1] for r in tb}
        return {"box_count": len(tb), "complete": ("dx" in tg and "svc" in tg), "has_dx": "dx" in tg, "has_svc": "svc" in tg, "status": "valid", "task_id": wf}

    if wf == "med-cob-primary-order-resolver":
        tb = _tbl(f["policies"])
        if tb is None:
            return _err(wf)
        ps = []
        for r in tb:
            if len(r) != 2 or not r[0]:
                return _err(wf)
            rk = _ival(r[1])
            if rk is None or rk <= 0:
                return _err(wf)
            ps.append((rk, r[0]))
        mn, pid = min(ps)
        return {"min_rank": mn, "policy_count": len(tb), "primary_id": pid, "status": "valid", "task_id": wf}

    if wf == "med-cob-secondary-calc-modes":
        al, p1, cp = f["allowed_cents"], f["primary_paid_cents"], f["sec_cap_cents"]
        if any(type(x) is not int or x < 0 for x in (al, p1, cp)):
            return _err(wf)
        rm = max(0, al - p1)
        p2 = min(rm, cp)
        return {"remaining_cents": rm, "sec_paid_cents": p2, "status": "valid", "task_id": wf, "writeoff_cents": rm - p2}

    if wf == "med-cob-commercial-govt-msp-audit":
        es, eg, a6 = f["emp_size"], f["has_egph"], f["age_65_plus"]
        if type(es) is not int or es < 0 or type(eg) is not bool or type(a6) is not bool:
            return _err(wf)
        ep = a6 and eg and es >= 20
        return {"egph_primary": ep, "medicare_primary": not ep, "msp_conflict": ep, "status": "valid", "task_id": wf}

    if wf == "med-cob-commercial-deductible-credit":
        pp, nd = f["prior_paid_cents"], f["new_deduct_cents"]
        if type(pp) is not int or type(nd) is not int or pp < 0 or nd < 0:
            return _err(wf)
        cr = min(pp, nd)
        return {"credit_cents": cr, "deduct_met": nd == cr, "remaining_deduct_cents": nd - cr, "status": "valid", "task_id": wf}

    if wf == "med-deductible-oop-waterfall":
        cl, dr, cb = f["claim_cents"], f["deduct_rem_cents"], f["coins_bp"]
        if any(type(x) is not int or x < 0 for x in (cl, dr, cb)) or cb > 10000:
            return _err(wf)
        da = min(cl, dr)
        af = cl - da
        ca = (af * cb) // 10000
        return {"coins_applied": ca, "deduct_applied": da, "payer_paid": af - ca, "status": "valid", "task_id": wf}

    if wf == "med-copay-vs-preventive-rule-eval":
        pv, cp = f["is_preventive"], f["copay_cents"]
        if type(pv) is not bool or type(cp) is not int or cp < 0:
            return _err(wf)
        return {"benefit_tier": "preventive" if pv else "standard", "patient_owes_cents": 0 if pv else cp, "status": "valid", "task_id": wf, "waived": pv}

    if wf == "med-dme-capped-rental-tracker":
        mo, rt = f["month_num"], f["monthly_rate_cents"]
        if type(mo) is not int or type(rt) is not int or mo <= 0 or rt < 0:
            return _err(wf)
        ef = rt if mo <= 3 else ((rt * 75) // 100 if mo <= 13 else 0)
        return {"cap_reached": mo > 13, "is_purchase_month": mo >= 13, "rate_cents": ef, "status": "valid", "task_id": wf}

    if wf == "med-cpap-e0601-90day-compliance":
        tt, ok = f["days_total"], f["days_4h_plus"]
        if type(tt) is not int or type(ok) is not int or tt <= 0 or ok < 0 or ok > tt:
            return _err(wf)
        bp = (ok * 10000) // tt
        return {"compliant": bp >= 7000, "pct_bp": bp, "short_days": max(0, (tt * 7 + 9) // 10 - ok), "status": "valid", "task_id": wf}

    if wf == "med-dnfb-hold-aging-classifier":
        tb = _tbl(f["claims"])
        if tb is None:
            return _err(wf)
        o14, o30 = [], 0
        for r in tb:
            if len(r) != 2 or not r[0]:
                return _err(wf)
            d = _ival(r[1])
            if d is None or d < 0:
                return _err(wf)
            if d > 14:
                o14.append(r[0])
            o30 += 1 if d > 30 else 0
        return {"claim_count": len(tb), "over_14_ids": sorted(o14), "over_30_count": o30, "status": "valid", "task_id": wf}

    if wf == "med-fqhc-rhc-pps-wrap-reconcile":
        pp, mc, vs = f["pps_rate_cents"], f["mco_paid_cents"], f["visits"]
        if any(type(x) is not int or x < 0 for x in (pp, mc, vs)):
            return _err(wf)
        tp, tm = pp * vs, mc * vs
        return {"status": "valid", "task_id": wf, "total_mco_cents": tm, "total_pps_cents": tp, "wrap_due_cents": max(0, tp - tm)}

    if wf == "med-diagnostic-imaging-mppr-calc":
        rw = f["proc_cents"]
        if not _ok_s(rw):
            return _err(wf)
        vs = []
        for p in [x.strip() for x in rw.split("|") if x.strip()]:
            v = _ival(p)
            if v is None or v < 0:
                return _err(wf)
            vs.append(v)
        if not vs:
            return _err(wf)
        vs.sort(reverse=True)
        return {"highest_cents": vs[0], "proc_count": len(vs), "status": "valid", "task_id": wf, "total_allowed_cents": vs[0] + sum(x // 2 for x in vs[1:])}

    if wf == "med-co-surgeon-modifier-62-pair":
        na, nb, sa, sb = f["npi_a"], f["npi_b"], f["spec_a"], f["spec_b"]
        if not all(_ok_s(x) for x in (na, nb, sa, sb)):
            return _err(wf)
        dn, ds = na.strip() != nb.strip(), sa.strip().lower() != sb.strip().lower()
        return {"distinct_npi": dn, "distinct_spec": ds, "mod62_valid": dn and ds, "status": "valid", "task_id": wf}

    if wf == "med-global-surgical-window-audit":
        sd, vd, gd = f["surgery_day"], f["visit_day"], f["global_days"]
        if any(type(x) is not int for x in (sd, vd, gd)) or vd < sd or gd not in (0, 10, 90):
            return _err(wf)
        dp = vd - sd
        iw = dp <= gd
        return {"billable_separate": not iw, "days_post": dp, "in_window": iw, "status": "valid", "task_id": wf}

    if wf == "med-dental-cdt-j400-claim-audit":
        rw = f["codes"]
        if not _ok_s(rw):
            return _err(wf)
        cs = [x.strip().upper() for x in rw.split("|") if x.strip()]
        if not cs:
            return _err(wf)
        bd = sorted(c for c in cs if not CD_RX.fullmatch(c))
        return {"code_count": len(cs), "invalid_codes": bd, "status": "valid", "task_id": wf, "valid_cdt_count": len(cs) - len(bd)}

    if wf == "med-dental-cob-annual-max-calc":
        am, yt, cl = f["annual_max_cents"], f["ytd_paid_cents"], f["claim_cov_cents"]
        if any(type(x) is not int or x < 0 for x in (am, yt, cl)):
            return _err(wf)
        rm = max(0, am - yt)
        py = min(rm, cl)
        return {"patient_excess_cents": cl - py, "plan_pays_cents": py, "remaining_max_cents": rm, "status": "valid", "task_id": wf}

    if wf == "med-cms838-credit-balance-report":
        tb = _tbl(f["credits"])
        if tb is None:
            return _err(wf)
        nz = sm = 0
        for r in tb:
            if len(r) != 2 or not r[0]:
                return _err(wf)
            c = _ival(r[1])
            if c is None or c < 0:
                return _err(wf)
            sm += c; nz += 1 if c > 0 else 0
        return {"account_count": len(tb), "nonzero_count": nz, "status": "valid", "task_id": wf, "total_credit_cents": sm}

    if wf == "med-cms2552-s3-patient-days-tie":
        tb, ft = _tbl(f["days"]), f["fte_tenths"]
        if tb is None or type(ft) is not int or ft <= 0:
            return _err(wf)
        sm = 0
        for r in tb:
            if len(r) != 2 or not r[0]:
                return _err(wf)
            d = _ival(r[1])
            if d is None or d < 0:
                return _err(wf)
            sm += d
        return {"days_per_fte_x10": (sm * 100) // ft, "status": "valid", "task_id": wf, "total_days": sm, "unit_count": len(tb)}

    if wf == "med-icd10cm-msdrg-mcc-cc-tagger":
        tb = _tbl(f["dx"])
        if tb is None or any(len(r) != 2 or not r[0] for r in tb):
            return _err(wf)
        mc = sum(1 for r in tb if r[1].upper() == "MCC")
        cc = sum(1 for r in tb if r[1].upper() == "CC")
        tr = "MCC" if mc else ("CC" if cc else "NON_CC")
        return {"cc_count": cc, "dx_count": len(tb), "mcc_count": mc, "status": "valid", "task_id": wf, "tier": tr}

    if wf == "med-icd10pcs-ccsr-procedure-map":
        rw = f["pcs"]
        if not _ok_s(rw):
            return _err(wf)
        cs = [x.strip().upper() for x in rw.split("|") if x.strip()]
        if not cs:
            return _err(wf)
        return {"cardiac_count": sum(1 for c in cs if c.startswith("02")), "proc_count": len(cs), "roots": sorted({c[:2] for c in cs if len(c) >= 2}), "status": "valid", "task_id": wf}

    return _err(wf, "bad_shape")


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
                return ["FIX: a field value disagrees with the input bullet (copy quoted text verbatim with one pair of quotes, integers bare)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_strict(obj, want):
            if obj.get("status") == "needs_more_data" and bullets:
                return ["FIX: you left fields empty even though the input has a bullet line. Extract every listed bullet verbatim into fields."]
            if obj.get("status") == "invalid" and bullets:
                return ["FIX: do NOT put nested quotes inside a string value and do NOT invent extra keys (copy quoted text verbatim with one pair of JSON quotes only)."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input has ZERO bullet lines, so return fields as an empty object {}."]
            return ["FIX: rendered output disagrees with input bullets. Copy every bullet key verbatim with one pair of JSON quotes only (no nested backslash quotes inside the value; never omit keys; keep integers bare)."]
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
        got = _compute(obj["workflow"], obj["fields"])
        return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]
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
