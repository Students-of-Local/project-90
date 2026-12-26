#!/usr/bin/env python3
"""Deterministic renderer for n93-data-std-11 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "std-srtm-dem-header-extract": ('ncols', 'nrows'),
    "std-fit-tcx-activity-extract": ('sport', 'laps_n'),
    "std-musicxml-score-part-extract": ('parts', 'measures'),
    "std-ical-freebusy-gap-extract": ('busy_min', 'win_min'),
    "std-vcard-ldif-ldap-extract": ('dn', 'has_b64'),
    "std-rfc5322-mbox-thread-extract": ('msgs_n', 'threads_n'),
    "std-bing-quadkey-tile-conv": ('quadkey',),
    "std-douglas-peucker-polyline-simp": ('pts_in', 'eps_m'),
    "std-geojson-spatial-index-bbox": ('lon_min', 'lon_max'),
    "std-esri-shapefile-prj-wkt-parse": ('datum', 'epsg'),
    "std-conduction-convection-rvalue": ('r_a', 'r_b'),
    "std-acoustic-db-spl-addition": ('db_a', 'db_b'),
    "std-concrete-mix-aci-211-batch": ('fc_psi', 'slump_in'),
    "std-crc-16-32-polynomial-verify": ('alg', 'hex_buf'),
    "std-fixed-point-qformat-convert": ('m_bits', 'n_bits'),
    "std-iir-biquad-bilinear-coeffs": ('kind', 'fc_hz'),
    "std-battery-peukert-soc-coulomb": ('used_ah', 'cap_ah'),
    "std-fda-dietary-supplement-iu-mcg": ('vitamin', 'iu_val'),
    "std-sha256sum-manifest-verify": ('manifest', 'actual'),
    "std-ocfl-object-inventory-lint": ('version', 'fixity_ok'),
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



def _r_dem(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nc, nr = f["ncols"], f["nrows"]
    if type(nc) is not int or type(nr) is not int or nc <= 0 or nr <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "cell_count": nc * nr}

def _r_tcx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, ln = f["sport"], f["laps_n"]
    if not _ok_text(sp) or type(ln) is not int or ln <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sport": sp.strip().lower(), "laps_n": ln}

def _r_mxml(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, ms = _plist(f["parts"]), f["measures"]
    if not ps or type(ms) is not int or ms <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "part_count": len(set(ps)), "measures": ms}

def _r_fb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    b, w = f["busy_min"], f["win_min"]
    if type(b) is not int or type(w) is not int or b < 0 or w <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "open_min": max(0, w - b)}

def _r_ldif(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dn, b6 = f["dn"], f["has_b64"]
    if not _ok_text(dn) or type(b6) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dn": dn.strip(), "needs_decode": b6}

def _r_mbx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    m, t = f["msgs_n"], f["threads_n"]
    if type(m) is not int or type(t) is not int or m <= 0 or t <= 0 or t > m: return _inv(wf)
    return {"task_id": wf, "status": "valid", "msgs_n": m, "threads_n": t}

def _r_qk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    qk = f["quadkey"]
    if not _ok_text(qk) or any(c not in "0123" for c in qk.strip()): return _inv(wf)
    return {"task_id": wf, "status": "valid", "zoom": len(qk.strip()), "quadkey": qk.strip()}

def _r_dp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p, e = f["pts_in"], f["eps_m"]
    if type(p) is not int or type(e) is not int or p < 2 or e < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pts_in": p, "eps_m": e}

def _r_bbx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["lon_min"], f["lon_max"]
    if type(a) is not int or type(b) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "crosses_dateline": a > b}

def _r_prj(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dm, ep = f["datum"], f["epsg"]
    if not _ok_text(dm) or type(ep) is not int or ep <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "datum": dm.strip().upper(), "epsg": ep}

def _r_rv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["r_a"], f["r_b"]
    if type(a) is not int or type(b) is not int or a < 0 or b < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "r_total": a + b}

def _r_db(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    a, b = f["db_a"], f["db_b"]
    if type(a) is not int or type(b) is not int or a < 0 or b < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "peak_db": max(a, b)}

def _r_con(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fc, sl = f["fc_psi"], f["slump_in"]
    if type(fc) is not int or type(sl) is not int or fc <= 0 or sl <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "structural_ok": fc >= 3000}

def _r_crc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ag, hb = f["alg"], f["hex_buf"]
    if ag not in ("crc8", "crc16", "crc32") or not _ok_text(hb): return _inv(wf)
    return {"task_id": wf, "status": "valid", "alg": ag, "byte_len": len(hb.strip()) // 2}

def _r_qf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    m, n = f["m_bits"], f["n_bits"]
    if type(m) is not int or type(n) is not int or m <= 0 or n < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_bits": m + n}

def _r_bq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    k, fc = f["kind"], f["fc_hz"]
    if k not in ("LPF", "HPF", "BPF", "Notch") or type(fc) is not int or fc <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "kind": k, "fc_hz": fc}

def _r_bat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    u, c = f["used_ah"], f["cap_ah"]
    if type(u) is not int or type(c) is not int or u < 0 or c <= 0 or u > c: return _inv(wf)
    return {"task_id": wf, "status": "valid", "soc_pct": ((c - u) * 100) // c}

def _r_vit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v, iu = f["vitamin"], f["iu_val"]
    if v not in ("A", "D", "E") or type(iu) is not int or iu < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "vitamin": v, "iu_val": iu}

def _r_sha(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mf, ac = _plist(f["manifest"]), _plist(f["actual"])
    if not mf or ac is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_files": len(set(mf) - set(ac))}

def _r_ocfl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vr, ok = f["version"], f["fixity_ok"]
    if not _ok_text(vr) or type(ok) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "version": vr.strip(), "ocfl_ok": ok}

HANDLERS = {
    "std-srtm-dem-header-extract": _r_dem,
    "std-fit-tcx-activity-extract": _r_tcx,
    "std-musicxml-score-part-extract": _r_mxml,
    "std-ical-freebusy-gap-extract": _r_fb,
    "std-vcard-ldif-ldap-extract": _r_ldif,
    "std-rfc5322-mbox-thread-extract": _r_mbx,
    "std-bing-quadkey-tile-conv": _r_qk,
    "std-douglas-peucker-polyline-simp": _r_dp,
    "std-geojson-spatial-index-bbox": _r_bbx,
    "std-esri-shapefile-prj-wkt-parse": _r_prj,
    "std-conduction-convection-rvalue": _r_rv,
    "std-acoustic-db-spl-addition": _r_db,
    "std-concrete-mix-aci-211-batch": _r_con,
    "std-crc-16-32-polynomial-verify": _r_crc,
    "std-fixed-point-qformat-convert": _r_qf,
    "std-iir-biquad-bilinear-coeffs": _r_bq,
    "std-battery-peukert-soc-coulomb": _r_bat,
    "std-fda-dietary-supplement-iu-mcg": _r_vit,
    "std-sha256sum-manifest-verify": _r_sha,
    "std-ocfl-object-inventory-lint": _r_ocfl,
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
