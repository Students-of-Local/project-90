#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-17 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "leg-bill-text-amendment-diff": ('bill_id', 'added_sec', 'struck_sec'),
    "leg-municipal-bail-forfeit-tie": ('docket', 'bail_in', 'forfeit_out', 'refund_out'),
    "leg-nara-grs-retention-map": ('grs_code', 'years'),
    "leg-pra-omb-control-expiry": ('omb_ok', 'days_left'),
    "gherkin-feature-gen": ('has_given', 'has_when', 'has_then'),
    "sw-qa-canary-progression-gate": ('svc', 'err_bp', 'max_bp'),
    "sw-qa-container-image-bloat-gate": ('img', 'base_mb', 'pr_mb'),
    "sw-qa-soak-memory-slope-audit": ('start_mb', 'end_mb', 'hours'),
    "hoa-reserve-study-rollup": ('cost_usd', 'life_yr'),
    "crm-pipeline-hygiene": ('age_days', 'has_owner'),
    "onet-16577-program-complex-robotic-vision": ('fps', 'latency_ms'),
    "onet-16984-develop-specialized-computer-software-routines": ('bands', 'tile_px'),
    "onet-16986-verify-integrity-accuracy-data-contained": ('total_px', 'bad_px'),
    "onet-16997-adjust-remotely-sensed-images-optimum": ('gamma_x10', 'gain_x10'),
    "onet-18265-compile-format-image-data-increase": ('fmt', 'layers'),
    "std-psychrometric-dewpoint-rh": ('temp_c', 'rh_pct'),
    "onet-19040-collect-individuals-compile-vital-statistics": ('births', 'deaths'),
    "onet-19041-develop-plans-formal-contracts-individuals": ('goals_cnt', 'signed'),
    "onet-19042-report-incidences-child-elder-abuse": ('urgent', 'filed_hr'),
    "onet-20235-develop-educational-programs-community-agencies": ('modules', 'audience'),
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



def _r_bill(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bi, a, s = f["bill_id"], f["added_sec"], f["struck_sec"]
    if not _ok_text(bi) or type(a) is not int or type(s) is not int or a < 0 or s < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "bill_id": bi.strip().upper(), "net_sections": a - s}

def _r_bail(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dk, bi, fo, ro = f["docket"], f["bail_in"], f["forfeit_out"], f["refund_out"]
    if not _ok_text(dk) or type(bi) is not int or type(fo) is not int or type(ro) is not int or bi < 0 or fo < 0 or ro < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "docket": dk.strip().upper(), "reconciled": bi == (fo + ro), "variance": bi - (fo + ro)}

def _r_nara(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gc, yr = f["grs_code"], f["years"]
    if not _ok_text(gc) or type(yr) is not int or yr < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "grs_code": gc.strip().upper(), "permanent": yr == 0}

def _r_pra(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    oo, dl = f["omb_ok"], f["days_left"]
    if type(oo) is not bool or type(dl) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "compliant": oo and dl > 0, "renew_soon": 0 < dl <= 60}

def _r_ghk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    g, w, t = f["has_given"], f["has_when"], f["has_then"]
    if type(g) is not bool or type(w) is not bool or type(t) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "gherkin_ok": g and w and t}

def _r_can(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sv, eb, mb = f["svc"], f["err_bp"], f["max_bp"]
    if not _ok_text(sv) or type(eb) is not int or type(mb) is not int or eb < 0 or mb <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "svc": sv.strip().lower(), "action": "promote" if eb <= mb else "rollback"}

def _r_oci(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    im, bm, pm = f["img"], f["base_mb"], f["pr_mb"]
    if not _ok_text(im) or type(bm) is not int or type(pm) is not int or bm <= 0 or pm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "img": im.strip().lower(), "delta_mb": pm - bm, "bloat_warn": (pm - bm) > 50}

def _r_soak(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sm, em, hr = f["start_mb"], f["end_mb"], f["hours"]
    if type(sm) is not int or type(em) is not int or type(hr) is not int or sm < 0 or em < 0 or hr <= 0: return _inv(wf)
    slope = (em - sm) // hr
    return {"task_id": wf, "status": "valid", "mb_per_hr": slope, "leak_flag": slope >= 5}

def _r_hoa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cu, ly = f["cost_usd"], f["life_yr"]
    if type(cu) is not int or type(ly) is not int or cu <= 0 or ly <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "annual_reserve": cu // ly}

def _r_crm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ad, ho = f["age_days"], f["has_owner"]
    if type(ad) is not int or ad < 0 or type(ho) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "stale": ad > 30, "hygiene_ok": ad <= 30 and ho}

def _r_rob(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fp, lm = f["fps"], f["latency_ms"]
    if type(fp) is not int or type(lm) is not int or fp <= 0 or lm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "realtime_ok": fp >= 30 and lm <= 50}

def _r_rsr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bn, tp = f["bands"], f["tile_px"]
    if type(bn) is not int or type(tp) is not int or bn <= 0 or tp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "multispectral": bn >= 4, "tile_px": tp}

def _r_rsq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tp, bp = f["total_px"], f["bad_px"]
    if type(tp) is not int or type(bp) is not int or tp <= 0 or bp < 0 or bp > tp: return _inv(wf)
    return {"task_id": wf, "status": "valid", "valid_pct": ((tp - bp) * 100) // tp}

def _r_rsa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gm, gn = f["gamma_x10"], f["gain_x10"]
    if type(gm) is not int or type(gn) is not int or gm <= 0 or gn <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "brighten": gm > 10 or gn > 10}

def _r_rsf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fm, ly = f["fmt"], f["layers"]
    if fm not in ("geotiff", "cog", "netcdf") or type(ly) is not int or ly <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "fmt": fm, "cloud_ready": fm == "cog"}

def _r_psy(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tc, rh = f["temp_c"], f["rh_pct"]
    if type(tc) is not int or type(rh) is not int or not (-40 <= tc <= 60) or not (1 <= rh <= 100): return _inv(wf)
    dp = tc - ((100 - rh) // 5)
    return {"task_id": wf, "status": "valid", "dewpoint_c_approx": dp, "condense_risk": (tc - dp) <= 2}

def _r_vit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    b, d = f["births"], f["deaths"]
    if type(b) is not int or type(d) is not int or b < 0 or d < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "natural_change": b - d}

def _r_pln(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gc, sg = f["goals_cnt"], f["signed"]
    if type(gc) is not int or gc <= 0 or type(sg) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "active_plan": sg and gc >= 1}

def _r_rep(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ur, fh = f["urgent"], f["filed_hr"]
    if type(ur) is not bool or type(fh) is not int or fh < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sla_ok": fh <= (24 if ur else 72)}

def _r_edu(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    md, au = f["modules"], f["audience"]
    if type(md) is not int or md <= 0 or au not in ("agency", "local", "state"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "modules": md, "audience": au}

HANDLERS = {
    "leg-bill-text-amendment-diff": _r_bill, "leg-municipal-bail-forfeit-tie": _r_bail,
    "leg-nara-grs-retention-map": _r_nara, "leg-pra-omb-control-expiry": _r_pra,
    "gherkin-feature-gen": _r_ghk, "sw-qa-canary-progression-gate": _r_can,
    "sw-qa-container-image-bloat-gate": _r_oci, "sw-qa-soak-memory-slope-audit": _r_soak,
    "hoa-reserve-study-rollup": _r_hoa, "crm-pipeline-hygiene": _r_crm,
    "onet-16577-program-complex-robotic-vision": _r_rob,
    "onet-16984-develop-specialized-computer-software-routines": _r_rsr,
    "onet-16986-verify-integrity-accuracy-data-contained": _r_rsq,
    "onet-16997-adjust-remotely-sensed-images-optimum": _r_rsa,
    "onet-18265-compile-format-image-data-increase": _r_rsf,
    "std-psychrometric-dewpoint-rh": _r_psy,
    "onet-19040-collect-individuals-compile-vital-statistics": _r_vit,
    "onet-19041-develop-plans-formal-contracts-individuals": _r_pln,
    "onet-19042-report-incidences-child-elder-abuse": _r_rep,
    "onet-20235-develop-educational-programs-community-agencies": _r_edu,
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
