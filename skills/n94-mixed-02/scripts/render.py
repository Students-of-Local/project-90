#!/usr/bin/env python3
"""Deterministic renderer for n94-mixed-02 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "med-trial-block-randomization-audit": ('arm_a', 'arm_b'),
    "med-trial-edc-audit-trail-review": ('changes', 'missing_rsn'),
    "med-trial-fda-1572-cv-expiry-audit": ('inv_cnt', 'expired'),
    "med-trial-iwrs-kit-inventory-resupply": ('on_site', 'min_par'),
    "med-trial-lab-normal-range-shift": ('val_num', 'uln'),
    "med-trial-pill-count-adherence-pct": ('taken', 'expected'),
    "med-trial-protocol-deviation-log": ('severity', 'days_open'),
    "med-trial-sae-24h-15day-clock-sla": ('hrs_elap', 'is_fatal'),
    "mfg-u-cell-staffing-flex-table": ('work_sec', 'takt_sec'),
    "mfg-ultrasonic-wash-bath-audit": ('cond_us', 'max_us'),
    "mfg-vibration-iso20816-alarm": ('rms_x10', 'zone_lim'),
    "mfg-vsm-leadtime-pce-rollup": ('va_sec', 'lt_sec'),
    "mfg-waterjet-garnet-qtier-cost": ('perim_in', 'qtier'),
    "mfg-welder-6mo-continuity-log": ('days_since', 'welds'),
    "mfg-xray-bga-void-pct-audit": ('void_pct', 'class_no'),
    "onet-10893-read-blueprints-schematics-diagrams-technical": ('doc_type', 'steps'),
    "onet-1475-draft-detail-drawing-sketch-drafting": ('part_id', 'scale'),
    "onet-1483-evaluate-tool-drawing-designs-measuring": ('meas_mm', 'spec_mm'),
    "onet-15096-identify-document-stones-clarity-characteristics": ('grade', 'inclusions'),
    "ops-mailroom-badge-access-audit": ('active', 'offboard'),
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



def _r_rnd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["arm_a"], f["arm_b"]
    if type(a) is not int or type(b) is not int or a < 0 or b < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "delta": abs(a - b), "balanced": a == b}

def _r_edc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ch, mr = f["changes"], f["missing_rsn"]
    if type(ch) is not int or type(mr) is not int or ch < 0 or mr < 0 or mr > ch: return _inv(wf)
    return {"task_id": wf, "status": "valid", "changes": ch, "part11_ok": mr == 0}

def _r_1572(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ic, ex = f["inv_cnt"], f["expired"]
    if type(ic) is not int or type(ex) is not int or ic <= 0 or ex < 0 or ex > ic: return _inv(wf)
    return {"task_id": wf, "status": "valid", "inv_cnt": ic, "binder_ok": ex == 0}

def _r_iwrs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    os_, mp = f["on_site"], f["min_par"]
    if type(os_) is not int or type(mp) is not int or os_ < 0 or mp < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "order_kits": max(0, mp - os_), "resupply": os_ < mp}

def _r_uln(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vn, ul = f["val_num"], f["uln"]
    if type(vn) is not int or type(ul) is not int or vn < 0 or ul <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "uln_x10": (vn * 10) // ul, "elevated": vn > ul}

def _r_pill(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tk, ex = f["taken"], f["expected"]
    if type(tk) is not int or type(ex) is not int or tk < 0 or ex <= 0: return _inv(wf)
    pct = (tk * 100) // ex
    return {"task_id": wf, "status": "valid", "adherence_pct": pct, "in_range": 80 <= pct <= 120}

def _r_pd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sv, do = f["severity"], f["days_open"]
    if sv not in ("major", "minor") or type(do) is not int or do < 0: return _inv(wf)
    lim = 5 if sv == "major" else 30
    return {"task_id": wf, "status": "valid", "severity": sv, "sla_breach": do > lim}

def _r_sae(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    he, fl = f["hrs_elap"], f["is_fatal"]
    if type(he) is not int or he < 0 or type(fl) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sponsor_24h_ok": he <= 24, "fda_7d": fl}

def _r_uc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ws, ts = f["work_sec"], f["takt_sec"]
    if type(ws) is not int or type(ts) is not int or ws <= 0 or ts <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "operators": (ws + ts - 1) // ts}

def _r_bath(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cu, mu = f["cond_us"], f["max_us"]
    if type(cu) is not int or type(mu) is not int or cu < 0 or mu <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "change_bath": cu > mu}

def _r_vib(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rx, zl = f["rms_x10"], f["zone_lim"]
    if type(rx) is not int or type(zl) is not int or rx < 0 or zl <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "alarm": rx > zl, "margin_x10": zl - rx}

def _r_vsm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    va, lt = f["va_sec"], f["lt_sec"]
    if type(va) is not int or type(lt) is not int or va < 0 or lt <= 0 or va > lt: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pce_pct": (va * 100) // lt}

def _r_wj(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pi, qt = f["perim_in"], f["qtier"]
    if type(pi) is not int or pi <= 0 or qt not in ("Q1", "Q2", "Q3", "Q4", "Q5"): return _inv(wf)
    mult = {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4, "Q5": 5}[qt]
    return {"task_id": wf, "status": "valid", "est_usd": pi * mult}

def _r_wld(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, wl = f["days_since"], f["welds"]
    if type(ds) is not int or type(wl) is not int or ds < 0 or wl < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "continuous": ds <= 180 and wl >= 1}

def _r_bga(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vp, cn = f["void_pct"], f["class_no"]
    if type(vp) is not int or vp < 0 or vp > 100 or cn not in (2, 3): return _inv(wf)
    lim = 30 if cn == 2 else 25
    return {"task_id": wf, "status": "valid", "ipc_pass": vp <= lim, "limit_pct": lim}

def _r_bp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dt, st = f["doc_type"], f["steps"]
    if dt not in ("blueprint", "schematic", "diagram") or type(st) is not int or st <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "doc_type": dt, "steps": st}

def _r_drw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pi, sc = f["part_id"], f["scale"]
    if not _ok_text(pi) or not _ok_text(sc): return _inv(wf)
    return {"task_id": wf, "status": "valid", "part_id": pi.strip().upper(), "scale": sc.strip()}

def _r_tol(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mm, sm = f["meas_mm"], f["spec_mm"]
    if type(mm) is not int or type(sm) is not int or mm <= 0 or sm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "delta_mm": mm - sm, "exact": mm == sm}

def _r_gem(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gr, ic = f["grade"], f["inclusions"]
    if gr not in ("IF", "VVS", "VS", "SI", "I") or type(ic) is not int or ic < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "grade": gr, "clean_plot": ic == 0}

def _r_bdg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, ob = _plist(f["active"]), _plist(f["offboard"])
    if not ac or not ob: return _inv(wf)
    hit = len(set(ac) & set(ob))
    return {"task_id": wf, "status": "valid", "unrevoked_cnt": hit, "alert": hit > 0}

HANDLERS = {
    "med-trial-block-randomization-audit": _r_rnd,
    "med-trial-edc-audit-trail-review": _r_edc,
    "med-trial-fda-1572-cv-expiry-audit": _r_1572,
    "med-trial-iwrs-kit-inventory-resupply": _r_iwrs,
    "med-trial-lab-normal-range-shift": _r_uln,
    "med-trial-pill-count-adherence-pct": _r_pill,
    "med-trial-protocol-deviation-log": _r_pd,
    "med-trial-sae-24h-15day-clock-sla": _r_sae,
    "mfg-u-cell-staffing-flex-table": _r_uc,
    "mfg-ultrasonic-wash-bath-audit": _r_bath,
    "mfg-vibration-iso20816-alarm": _r_vib,
    "mfg-vsm-leadtime-pce-rollup": _r_vsm,
    "mfg-waterjet-garnet-qtier-cost": _r_wj,
    "mfg-welder-6mo-continuity-log": _r_wld,
    "mfg-xray-bga-void-pct-audit": _r_bga,
    "onet-10893-read-blueprints-schematics-diagrams-technical": _r_bp,
    "onet-1475-draft-detail-drawing-sketch-drafting": _r_drw,
    "onet-1483-evaluate-tool-drawing-designs-measuring": _r_tol,
    "onet-15096-identify-document-stones-clarity-characteristics": _r_gem,
    "ops-mailroom-badge-access-audit": _r_bdg,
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
