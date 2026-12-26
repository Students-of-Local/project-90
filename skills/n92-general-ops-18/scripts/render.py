#!/usr/bin/env python3
"""Deterministic renderer for n92-general-ops-18 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "key-rotation-age-audit": ('key_id', 'age_days'),
    "sql-null-join-trap-audit": ('has_not_in', 'nullable'),
    "csv-primary-key-finder": ('cols', 'null_cnt'),
    "eoq-safety-stock-calc": ('daily_use', 'lead_days'),
    "fleet-ifta-fuel-rollup": ('state', 'miles'),
    "freight-invoice-audit": ('billed_c', 'rate_c'),
    "spc-control-chart-audit": ('val_mm', 'ucl_mm'),
    "sheet-metal-bend-calc": ('flange_a', 'flange_b', 'deduct'),
    "ncr-capa-triage-log": ('codes', 'scrap_c'),
    "rohs-reach-bom-audit": ('parts', 'certs'),
    "oee-production-rollup": ('good_qty', 'total_qty'),
    "haccp-temp-log-audit": ('temp_f',),
    "csa-harvest-pack-list": ('size', 'shares'),
    "voice-standup-update": ('blockers', 'done_cnt'),
    "voice-car-service-entry": ('odometer_mi', 'cost_c'),
    "voice-recipe-timers-json": ('steps', 'sec_sum'),
    "voice-property-showing": ('pros', 'defects'),
    "voice-attendance-roll": ('roster', 'present'),
    "voice-field-ticket-log": ('parts', 'hours'),
    "voice-contact-capture": ('full_name', 'org'),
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



def _r_key(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kid, age = f["key_id"], f["age_days"]
    if not _ok_text(kid) or type(age) is not int or age < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "overdue": age > 90, "key_id": kid.strip()}

def _r_sql(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    h, n = f["has_not_in"], f["nullable"]
    if type(h) is not bool or type(n) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "trap_found": h and n}

def _r_pk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, nc = _plist(f["cols"]), f["null_cnt"]
    if not cs or type(nc) is not int or nc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "col_count": len(set(cs)), "eligible": nc == 0}

def _r_eoq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    du, ld = f["daily_use"], f["lead_days"]
    if type(du) is not int or type(ld) is not int or du <= 0 or ld <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "reorder_point": du * ld}

def _r_ift(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, mi = f["state"], f["miles"]
    if not _ok_text(st) or len(st.strip()) != 2 or type(mi) is not int or mi < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "state": st.strip().upper(), "miles": mi}

def _r_frt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    b, r = f["billed_c"], f["rate_c"]
    if type(b) is not int or type(r) is not int or b < 0 or r < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "overcharge_c": max(0, b - r)}

def _r_spc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v, u = f["val_mm"], f["ucl_mm"]
    if type(v) is not int or type(u) is not int or u <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "out_of_control": v > u}

def _r_bnd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b, d = f["flange_a"], f["flange_b"], f["deduct"]
    if type(a) is not int or type(b) is not int or type(d) is not int or a <= 0 or b <= 0 or d < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "flat_len": a + b - d}

def _r_ncr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, sc = _plist(f["codes"]), f["scrap_c"]
    if not cs or type(sc) is not int or sc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "defect_types": len(set(cs)), "scrap_c": sc}

def _r_roh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, ct = _plist(f["parts"]), _plist(f["certs"])
    if not ps or ct is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_certs": len(set(ps) - set(ct))}

def _r_oee(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    g, t = f["good_qty"], f["total_qty"]
    if type(g) is not int or type(t) is not int or g < 0 or t <= 0 or g > t: return _inv(wf)
    return {"task_id": wf, "status": "valid", "quality_pct": (g * 100) // t}

def _r_hac(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tf = f["temp_f"]
    if type(tf) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "danger_zone": 41 <= tf <= 135}

def _r_csa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sz, sh = f["size"], f["shares"]
    if sz not in ("S", "M", "L") or type(sh) is not int or sh <= 0: return _inv(wf)
    wt = {"S": 2, "M": 4, "L": 6}[sz]
    return {"task_id": wf, "status": "valid", "total_lbs": wt * sh}

def _r_vst(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bl, dn = f["blockers"], f["done_cnt"]
    if type(bl) is not int or type(dn) is not int or bl < 0 or dn < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "needs_help": bl > 0, "done_cnt": dn}

def _r_vcr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    od, cs = f["odometer_mi"], f["cost_c"]
    if type(od) is not int or type(cs) is not int or od < 0 or cs < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "odometer_mi": od, "cost_c": cs}

def _r_vrc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, ss = _plist(f["steps"]), f["sec_sum"]
    if not st or type(ss) is not int or ss <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "timer_count": len(st), "sec_sum": ss}

def _r_vpr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, df = _plist(f["pros"]), _plist(f["defects"])
    if pr is None or df is None or (not pr and not df): return _inv(wf)
    return {"task_id": wf, "status": "valid", "pro_count": len(set(pr)), "defect_count": len(set(df))}

def _r_vat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, pr = _plist(f["roster"]), f["present"]
    if not rs or type(pr) is not int or pr < 0 or pr > len(set(rs)): return _inv(wf)
    return {"task_id": wf, "status": "valid", "absent_count": len(set(rs)) - pr}

def _r_vft(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, hr = _plist(f["parts"]), f["hours"]
    if not ps or type(hr) is not int or hr < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "part_count": len(set(ps)), "hours": hr}

def _r_vcn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn, og = f["full_name"], f["org"]
    if not _ok_text(fn) or not _ok_text(og): return _inv(wf)
    return {"task_id": wf, "status": "valid", "full_name": fn.strip(), "org": og.strip()}

HANDLERS = {
    "key-rotation-age-audit": _r_key,
    "sql-null-join-trap-audit": _r_sql,
    "csv-primary-key-finder": _r_pk,
    "eoq-safety-stock-calc": _r_eoq,
    "fleet-ifta-fuel-rollup": _r_ift,
    "freight-invoice-audit": _r_frt,
    "spc-control-chart-audit": _r_spc,
    "sheet-metal-bend-calc": _r_bnd,
    "ncr-capa-triage-log": _r_ncr,
    "rohs-reach-bom-audit": _r_roh,
    "oee-production-rollup": _r_oee,
    "haccp-temp-log-audit": _r_hac,
    "csa-harvest-pack-list": _r_csa,
    "voice-standup-update": _r_vst,
    "voice-car-service-entry": _r_vcr,
    "voice-recipe-timers-json": _r_vrc,
    "voice-property-showing": _r_vpr,
    "voice-attendance-roll": _r_vat,
    "voice-field-ticket-log": _r_vft,
    "voice-contact-capture": _r_vcn,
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
