#!/usr/bin/env python3
"""Deterministic renderer for n94-mfg-qa-01 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "mfg-acoustic-privacy-ai-pi-calc": ('tl_db', 'mask_db'),
    "mfg-agma-gear-bending-pitting-sf": ('allow_mpa', 'stress_mpa'),
    "mfg-ahu-coil-sensible-latent-gpm": ('cfm', 'delta_t'),
    "mfg-api520-prv-orifice-sizing": ('req_area', 'orif_area'),
    "mfg-bowditch-traverse-closure": ('dn', 'de'),
    "mfg-brayton-rankine-heatrate": ('fuel_kw', 'elec_kw'),
    "mfg-chp-cogeneration-pes-calc": ('elec_kw', 'heat_kw', 'fuel_kw'),
    "mfg-daylight-sda-ase-zone-audit": ('zone_pcts',),
    "mfg-soil-consolidation-settle": ('hdr_mm', 'tv_x100'),
    "mfg-tin-grade-ada-cross-slope": ('rise_mm', 'run_mm'),
    "onet-16294-prepare-progress-technical-reports": ('done_n', 'total_n'),
    "onet-16295-maintain-databases-geodetic-coordinate-descriptiv": ('stations', 'datum'),
    "onet-16296-compute-retrace-adjust-existing-surveys": ('legs', 'err_mm'),
    "onet-16297-compute-horizontal-vertical-coordinates-control": ('dx', 'dy', 'dz'),
    "mfg-cmm-deviation-report-audit": ('actual', 'nominal', 'tol'),
    "mfg-cmms-mtbf-mttr-avail": ('mtbf_hr', 'mttr_hr'),
    "mfg-coa-astm-spec-compliance": ('val', 'lo', 'hi'),
    "mfg-doe-factorial-anova-calc": ('hi_vals', 'lo_vals'),
    "mfg-gauge-rr-msa-anova-calc": ('grr_pct', 'ndc'),
    "mfg-gdt-datum-dof-frame-lint": ('datums', 'symbol'),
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



def _r_ac(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tl, mk = f["tl_db"], f["mask_db"]
    if type(tl) is not int or type(mk) is not int or tl < 0 or mk < 0: return _inv(wf)
    eff = tl + mk
    return {"task_id": wf, "status": "valid", "effective_db": eff, "private": eff >= 75}

def _r_ag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    al, st = f["allow_mpa"], f["stress_mpa"]
    if type(al) is not int or type(st) is not int or al <= 0 or st <= 0: return _inv(wf)
    sf10 = (al * 10) // st
    return {"task_id": wf, "status": "valid", "sf_x10": sf10, "gear_ok": sf10 >= 12}

def _r_ahu(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cf, dt = f["cfm"], f["delta_t"]
    if type(cf) is not int or type(dt) is not int or cf <= 0 or dt < 0: return _inv(wf)
    btuh = cf * dt
    return {"task_id": wf, "status": "valid", "sens_index": btuh, "tons_floor": btuh // 12000}

def _r_api(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rq, oa = f["req_area"], f["orif_area"]
    if type(rq) is not int or type(oa) is not int or rq <= 0 or oa <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "orifice_ok": oa >= rq, "margin": oa - rq}

def _r_bw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dn, de = f["dn"], f["de"]
    if type(dn) is not int or type(de) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "l1_misclosure": abs(dn) + abs(de)}

def _r_hr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fk, ek = f["fuel_kw"], f["elec_kw"]
    if type(fk) is not int or type(ek) is not int or fk <= 0 or ek <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "eff_pct": (ek * 100) // fk}

def _r_chp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ek, hk, fk = f["elec_kw"], f["heat_kw"], f["fuel_kw"]
    if type(ek) is not int or type(hk) is not int or type(fk) is not int or min(ek, hk) < 0 or fk <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_eff_pct": ((ek + hk) * 100) // fk}

def _r_dl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps = _pints(f["zone_pcts"], allow_neg=False)
    if not ps or len(ps) != 2 or max(ps) > 100: return _inv(wf)
    sd, as_ = ps[0], ps[1]
    return {"task_id": wf, "status": "valid", "leed_pass": sd >= 55 and as_ <= 10, "sda_pct": sd}

def _r_sl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hd, tv = f["hdr_mm"], f["tv_x100"]
    if type(hd) is not int or type(tv) is not int or hd <= 0 or tv <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "t_factor": hd * tv}

def _r_ada(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, rn = f["rise_mm"], f["run_mm"]
    if type(rs) is not int or type(rn) is not int or rs < 0 or rn <= 0: return _inv(wf)
    sl_x10 = (rs * 1000) // rn
    return {"task_id": wf, "status": "valid", "slope_x10pct": sl_x10, "ada_ok": sl_x10 <= 20}

def _r_o1(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dn, tn = f["done_n"], f["total_n"]
    if type(dn) is not int or type(tn) is not int or tn <= 0 or dn < 0 or dn > tn: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pct_complete": (dn * 100) // tn}

def _r_o2(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, dt = _plist(f["stations"]), f["datum"]
    if not st or not _ok_text(dt): return _inv(wf)
    return {"task_id": wf, "status": "valid", "station_n": len(set(st)), "datum": dt.strip().upper()}

def _r_o3(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lg, er = f["legs"], f["err_mm"]
    if type(lg) is not int or type(er) is not int or lg <= 0 or er < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "adj_per_leg_mm": er // lg}

def _r_o4(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dx, dy, dz = f["dx"], f["dy"], f["dz"]
    if any(type(x) is not int for x in (dx, dy, dz)): return _inv(wf)
    return {"task_id": wf, "status": "valid", "coord_sum": dx + dy + dz}

def _r_cmm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ac, nm, tl = f["actual"], f["nominal"], f["tol"]
    if any(type(x) is not int for x in (ac, nm, tl)) or tl < 0: return _inv(wf)
    dev = abs(ac - nm)
    return {"task_id": wf, "status": "valid", "deviation": dev, "in_tol": dev <= tl}

def _r_cm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bf, tr = f["mtbf_hr"], f["mttr_hr"]
    if type(bf) is not int or type(tr) is not int or bf < 0 or tr < 0 or (bf + tr) == 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "avail_pct": (bf * 100) // (bf + tr)}

def _r_coa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v, lo, hi = f["val"], f["lo"], f["hi"]
    if any(type(x) is not int for x in (v, lo, hi)) or lo > hi: return _inv(wf)
    return {"task_id": wf, "status": "valid", "coa_pass": lo <= v <= hi}

def _r_doe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hi, lo = _pints(f["hi_vals"], allow_neg=True), _pints(f["lo_vals"], allow_neg=True)
    if not hi or not lo: return _inv(wf)
    return {"task_id": wf, "status": "valid", "main_effect": (sum(hi) // len(hi)) - (sum(lo) // len(lo))}

def _r_grr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gr, nd = f["grr_pct"], f["ndc"]
    if type(gr) is not int or type(nd) is not int or gr < 0 or nd < 0: return _inv(wf)
    tier = "accept" if (gr <= 10 and nd >= 5) else ("marginal" if gr <= 30 else "reject")
    return {"task_id": wf, "status": "valid", "msa_tier": tier}

def _r_gdt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dt, sy = _plist(f["datums"]), f["symbol"]
    if not dt or not _ok_text(sy): return _inv(wf)
    ok = len(dt) <= 3 and sy.strip().upper() in ("POS", "FLAT", "PERP", "PAR", "PROF")
    return {"task_id": wf, "status": "valid", "datum_n": len(dt), "fcf_ok": ok}

HANDLERS = {
    "mfg-acoustic-privacy-ai-pi-calc": _r_ac,
    "mfg-agma-gear-bending-pitting-sf": _r_ag,
    "mfg-ahu-coil-sensible-latent-gpm": _r_ahu,
    "mfg-api520-prv-orifice-sizing": _r_api,
    "mfg-bowditch-traverse-closure": _r_bw,
    "mfg-brayton-rankine-heatrate": _r_hr,
    "mfg-chp-cogeneration-pes-calc": _r_chp,
    "mfg-daylight-sda-ase-zone-audit": _r_dl,
    "mfg-soil-consolidation-settle": _r_sl,
    "mfg-tin-grade-ada-cross-slope": _r_ada,
    "onet-16294-prepare-progress-technical-reports": _r_o1,
    "onet-16295-maintain-databases-geodetic-coordinate-descriptiv": _r_o2,
    "onet-16296-compute-retrace-adjust-existing-surveys": _r_o3,
    "onet-16297-compute-horizontal-vertical-coordinates-control": _r_o4,
    "mfg-cmm-deviation-report-audit": _r_cmm,
    "mfg-cmms-mtbf-mttr-avail": _r_cm,
    "mfg-coa-astm-spec-compliance": _r_coa,
    "mfg-doe-factorial-anova-calc": _r_doe,
    "mfg-gauge-rr-msa-anova-calc": _r_grr,
    "mfg-gdt-datum-dof-frame-lint": _r_gdt,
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
