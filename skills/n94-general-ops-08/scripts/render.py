#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-08 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "ops-email-ooo-coverage-verify": ('pto_ids', 'covered_ids'),
    "ops-email-signature-contact-sync": ('sig_ph', 'vcard_ph'),
    "ops-email-vip-sla-breach-log": ('wait_min', 'sla_min'),
    "sw-fw-crc32-bootloader-vectors": ('poly', 'data_len'),
    "fin-tres-hist-param-var-cvar": ('rets_bp',),
    "fin-tres-lp-moic-tvpi-dpi-pme": ('called', 'dist', 'nav'),
    "fin-tres-xirr-xnpv-dated-cf": ('cfs',),
    "golf-handicap-index-calc": ('score', 'rating', 'slope'),
    "ops-fit-race-bib-chip-timing": ('gun_s', 'start_s'),
    "onet-18525-develop-individual-group-programs-schools": ('students', 'sessions'),
    "onet-1885-conduct-direct-research-speech-hearing": ('sample_n', 'p_milli'),
    "onet-19141-assess-client-needs-disorders-drawing": ('domains', 'flag_n'),
    "hr-ben-domestic-partner-impute": ('fmv', 'emp_paid'),
    "hr-ben-ehb-oop-max-family-embed": ('fam_oop', 'ind_cap'),
    "hr-ben-eoi-pending-cap-hold": ('elected_k', 'gi_cap_k', 'eoi_ok'),
    "hr-ben-hra-qsehra-ichra-caps": ('monthly', 'cap'),
    "hr-ben-life-gi-age-reduction": ('base_k', 'age'),
    "hr-ben-oe-payroll-deduct-diff": ('oe_c', 'pay_c'),
    "hr-ben-passive-rollover-audit": ('staff', 'submitted'),
    "hr-ben-qle-30d-tagalong-check": ('event_type', 'days_ago'),
}


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_ooo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p, c = _plist(f["pto_ids"]), _plist(f["covered_ids"])
    if not p or c is None: return _inv(wf)
    miss = len(set(p) - set(c))
    return {"task_id": wf, "status": "valid", "missing_backup": miss, "coverage_ok": miss == 0}

def _r_sig(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["sig_ph"], f["vcard_ph"]
    if not (_ok_text(a) and _ok_text(b)): return _inv(wf)
    da = "".join(c for c in a if "0" <= c <= "9")
    db = "".join(c for c in b if "0" <= c <= "9")
    return {"task_id": wf, "status": "valid", "phone_match": da == db}

def _r_vip(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w, s = f["wait_min"], f["sla_min"]
    if type(w) is not int or type(s) is not int or w < 0 or s <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "breached": w > s, "excess_min": max(0, w - s)}

def _r_crc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pl, dl = f["poly"], f["data_len"]
    if not _ok_text(pl) or type(dl) is not int or dl < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "poly_norm": pl.strip().lower(), "vector_bytes": dl + 4}

def _r_var(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _pints(f["rets_bp"], allow_neg=True)
    if not rs: return _inv(wf)
    s = sorted(rs)
    return {"task_id": wf, "status": "valid", "worst_bp": s[0], "obs_n": len(s)}

def _r_lp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    c, d, n = f["called"], f["dist"], f["nav"]
    if type(c) is not int or type(d) is not int or type(n) is not int or c <= 0 or d < 0 or n < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dpi_pct": (d * 100) // c, "tvpi_pct": ((d + n) * 100) // c}

def _r_cf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs = _pints(f["cfs"], allow_neg=True)
    if not cs: return _inv(wf)
    return {"task_id": wf, "status": "valid", "net_cf": sum(cs), "periods": len(cs)}

def _r_gf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, rt, sl = f["score"], f["rating"], f["slope"]
    if type(sc) is not int or type(rt) is not int or type(sl) is not int or sl < 55 or sl > 155: return _inv(wf)
    diff10 = ((sc - rt) * 1130) // sl
    return {"task_id": wf, "status": "valid", "diff_tenths": diff10}

def _r_bib(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    g, s = f["gun_s"], f["start_s"]
    if type(g) is not int or type(s) is not int or g < 0 or s < 0 or g < s: return _inv(wf)
    return {"task_id": wf, "status": "valid", "net_s": g - s}

def _r_o1(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, se = f["students"], f["sessions"]
    if type(st) is not int or type(se) is not int or st <= 0 or se < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_slots": st * se}

def _r_o2(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, pm = f["sample_n"], f["p_milli"]
    if type(sn) is not int or type(pm) is not int or sn <= 0 or pm < 0 or pm > 1000: return _inv(wf)
    return {"task_id": wf, "status": "valid", "significant": pm < 50, "sample_n": sn}

def _r_o3(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dm, fl = _plist(f["domains"]), f["flag_n"]
    if not dm or type(fl) is not int or fl < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "domain_n": len(dm), "needs_review": fl > 0}

def _r_dp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fmv, ep = f["fmv"], f["emp_paid"]
    if type(fmv) is not int or type(ep) is not int or fmv < 0 or ep < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "imputed_income": max(0, fmv - ep)}

def _r_ehb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fo, ic = f["fam_oop"], f["ind_cap"]
    if type(fo) is not int or type(ic) is not int or fo < 0 or ic <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "embed_ok": fo <= ic * 2, "limit_used": min(fo, ic)}

def _r_eoi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    el, gi, ok = f["elected_k"], f["gi_cap_k"], f["eoi_ok"]
    if type(el) is not int or type(gi) is not int or el < 0 or gi < 0 or type(ok) is not bool: return _inv(wf)
    held = max(0, el - gi) if not ok else 0
    return {"task_id": wf, "status": "valid", "held_k": held, "approved_k": el - held}

def _r_hra(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    m, c = f["monthly"], f["cap"]
    if type(m) is not int or type(c) is not int or m < 0 or c <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "annual_amt": m * 12, "over_cap": m > c}

def _r_ag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bk, ag = f["base_k"], f["age"]
    if type(bk) is not int or type(ag) is not int or bk < 0 or ag < 18: return _inv(wf)
    pct = 50 if ag >= 70 else (65 if ag >= 65 else 100)
    return {"task_id": wf, "status": "valid", "benefit_k": (bk * pct) // 100, "pct": pct}

def _r_oe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    o, p = f["oe_c"], f["pay_c"]
    if type(o) is not int or type(p) is not int or o < 0 or p < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "delta_c": p - o, "match": o == p}

def _r_pr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, sb = _plist(f["staff"]), _plist(f["submitted"])
    if not st or sb is None: return _inv(wf)
    roll = len(set(st) - set(sb))
    return {"task_id": wf, "status": "valid", "rollover_n": roll}

def _r_qle(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    et, da = f["event_type"], f["days_ago"]
    if not _ok_text(et) or type(da) is not int or da < 0: return _inv(wf)
    win = 60 if et.strip().lower() in ("medicaid", "chip") else 30
    return {"task_id": wf, "status": "valid", "window_days": win, "eligible": da <= win}

HANDLERS = {
    "ops-email-ooo-coverage-verify": _r_ooo,
    "ops-email-signature-contact-sync": _r_sig,
    "ops-email-vip-sla-breach-log": _r_vip,
    "sw-fw-crc32-bootloader-vectors": _r_crc,
    "fin-tres-hist-param-var-cvar": _r_var,
    "fin-tres-lp-moic-tvpi-dpi-pme": _r_lp,
    "fin-tres-xirr-xnpv-dated-cf": _r_cf,
    "golf-handicap-index-calc": _r_gf,
    "ops-fit-race-bib-chip-timing": _r_bib,
    "onet-18525-develop-individual-group-programs-schools": _r_o1,
    "onet-1885-conduct-direct-research-speech-hearing": _r_o2,
    "onet-19141-assess-client-needs-disorders-drawing": _r_o3,
    "hr-ben-domestic-partner-impute": _r_dp,
    "hr-ben-ehb-oop-max-family-embed": _r_ehb,
    "hr-ben-eoi-pending-cap-hold": _r_eoi,
    "hr-ben-hra-qsehra-ichra-caps": _r_hra,
    "hr-ben-life-gi-age-reduction": _r_ag,
    "hr-ben-oe-payroll-deduct-diff": _r_oe,
    "hr-ben-passive-rollover-audit": _r_pr,
    "hr-ben-qle-30d-tagalong-check": _r_qle,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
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
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
