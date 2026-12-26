#!/usr/bin/env python3
"""Independent clean-room verifier for n93-data-std-11 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "ESRI ASCII Grid (.asc) DEM & .prj metadata to raster grid & min/max": "std-srtm-dem-header-extract",
    "Garmin TCX / GPX fitness activity XML to lap splits & HR/power summary": "std-fit-tcx-activity-extract",
    "MusicXML score-partwise XML to parts, measures & key/time sig JSON": "std-musicxml-score-part-extract",
    "Multiple .ics VEVENT/VFREEBUSY exports to mutual open meeting windows": "std-ical-freebusy-gap-extract",
    "RFC 2849 LDAP LDIF directory export (with :: base64) to clean CSV": "std-vcard-ldif-ldap-extract",
    ".mbox email archive to RFC 5322 JWZ conversation thread tree JSON": "std-rfc5322-mbox-thread-extract",
    "Bing Maps QuadKey string <-> XYZ (z, x, y) & parent/child hierarchy": "std-bing-quadkey-tile-conv",
    "GPS polyline simplified via Ramer-Douglas-Peucker within epsilon": "std-douglas-peucker-polyline-simp",
    "GeoJSON FeatureCollection bbox accuracy & antimeridian audit": "std-geojson-spatial-index-bbox",
    "ESRI .prj WKT1 projection strings parsed to datum & PROJ params": "std-esri-shapefile-prj-wkt-parse",
    "Multi-layer wall/pipe insulation specs to R-value, U-value & W/m^2": "std-conduction-convection-rvalue",
    "Sound sources in dBA/dBC combined logarithmically & distance drop": "std-acoustic-db-spl-addition",
    "Target concrete f'c, slump & aggregate moisture to ACI 211 batch": "std-concrete-mix-aci-211-batch",
    "Hex byte buffers to CRC-8, CRC-16/MODBUS/CCITT, CRC-32 & CRC-32C": "std-crc-16-32-polynomial-verify",
    "Signed/unsigned Qm.n fixed-point integers <-> real values & error": "std-fixed-point-qformat-convert",
    "Audio/DSP biquad specs (LPF/HPF/BPF/Notch, fc, Q, fs) to [b0..a2]": "std-iir-biquad-bilinear-coeffs",
    "Discharge current log + Peukert exponent to effective Ah & SoC %": "std-battery-peukert-soc-coulomb",
    "Vitamin A/D/E legacy IU amounts converted to FDA 2020 mcg RAE / mg": "std-fda-dietary-supplement-iu-mcg",
    "SHA256SUMS / BLAKE3 manifest vs file inventory audit for mismatches": "std-sha256sum-manifest-verify",
    "OCFL 1.1 inventory.json validator (versions, fixity & path map)": "std-ocfl-object-inventory-lint",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a.keys()) == set(b.keys()) and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _ascii_int(tok: str, signed: bool = False) -> bool:
    if not tok:
        return False
    seg = tok[1:] if (signed and tok[0] == "-") else tok
    return len(seg) > 0 and all("0" <= c <= "9" for c in seg)


def _str_ok(val: Any) -> bool:
    return type(val) is str and len(val.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in val)


def _tok_pipe(val: Any) -> list[str] | None:
    if not _str_ok(val):
        return None
    arr = [p.strip() for p in val.split("|")]
    return arr if all(arr) else None


def _num_pipe(val: Any, signed: bool = False) -> list[int] | None:
    arr = _tok_pipe(val)
    if arr is None:
        return None
    res: list[int] = []
    for p in arr:
        if not _ascii_int(p, signed):
            return None
        res.append(int(p))
    return res


def _fail_rec(slug: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": reason}


def _pend_rec(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}



def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "std-srtm-dem-header-extract":
        nc, nr = f["ncols"], f["nrows"]
        if type(nc) is not int or type(nr) is not int or nc <= 0 or nr <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cell_count": nc * nr}
    if wf == "std-fit-tcx-activity-extract":
        sp, ln = f["sport"], f["laps_n"]
        if not _str_ok(sp) or type(ln) is not int or ln <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "sport": sp.strip().lower(), "laps_n": ln}
    if wf == "std-musicxml-score-part-extract":
        ps, ms = _tok_pipe(f["parts"]), f["measures"]
        if not ps or type(ms) is not int or ms <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "part_count": len(set(ps)), "measures": ms}
    if wf == "std-ical-freebusy-gap-extract":
        b, w = f["busy_min"], f["win_min"]
        if type(b) is not int or type(w) is not int or b < 0 or w <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "open_min": max(0, w - b)}
    if wf == "std-vcard-ldif-ldap-extract":
        dn, b6 = f["dn"], f["has_b64"]
        if not _str_ok(dn) or type(b6) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "dn": dn.strip(), "needs_decode": b6}
    if wf == "std-rfc5322-mbox-thread-extract":
        m, t = f["msgs_n"], f["threads_n"]
        if type(m) is not int or type(t) is not int or m <= 0 or t <= 0 or t > m: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "msgs_n": m, "threads_n": t}
    if wf == "std-bing-quadkey-tile-conv":
        qk = f["quadkey"]
        if not _str_ok(qk) or any(c not in "0123" for c in qk.strip()): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "zoom": len(qk.strip()), "quadkey": qk.strip()}
    if wf == "std-douglas-peucker-polyline-simp":
        p, e = f["pts_in"], f["eps_m"]
        if type(p) is not int or type(e) is not int or p < 2 or e < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pts_in": p, "eps_m": e}
    if wf == "std-geojson-spatial-index-bbox":
        a, b = f["lon_min"], f["lon_max"]
        if type(a) is not int or type(b) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "crosses_dateline": a > b}
    if wf == "std-esri-shapefile-prj-wkt-parse":
        dm, ep = f["datum"], f["epsg"]
        if not _str_ok(dm) or type(ep) is not int or ep <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "datum": dm.strip().upper(), "epsg": ep}
    if wf == "std-conduction-convection-rvalue":
        a, b = f["r_a"], f["r_b"]
        if type(a) is not int or type(b) is not int or a < 0 or b < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "r_total": a + b}
    if wf == "std-acoustic-db-spl-addition":
        a, b = f["db_a"], f["db_b"]
        if type(a) is not int or type(b) is not int or a < 0 or b < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "peak_db": max(a, b)}
    if wf == "std-concrete-mix-aci-211-batch":
        fc, sl = f["fc_psi"], f["slump_in"]
        if type(fc) is not int or type(sl) is not int or fc <= 0 or sl <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "structural_ok": fc >= 3000}
    if wf == "std-crc-16-32-polynomial-verify":
        ag, hb = f["alg"], f["hex_buf"]
        if ag not in ("crc8", "crc16", "crc32") or not _str_ok(hb): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "alg": ag, "byte_len": len(hb.strip()) // 2}
    if wf == "std-fixed-point-qformat-convert":
        m, n = f["m_bits"], f["n_bits"]
        if type(m) is not int or type(n) is not int or m <= 0 or n < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "total_bits": m + n}
    if wf == "std-iir-biquad-bilinear-coeffs":
        k, fc = f["kind"], f["fc_hz"]
        if k not in ("LPF", "HPF", "BPF", "Notch") or type(fc) is not int or fc <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "kind": k, "fc_hz": fc}
    if wf == "std-battery-peukert-soc-coulomb":
        u, c = f["used_ah"], f["cap_ah"]
        if type(u) is not int or type(c) is not int or u < 0 or c <= 0 or u > c: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "soc_pct": ((c - u) * 100) // c}
    if wf == "std-fda-dietary-supplement-iu-mcg":
        v, iu = f["vitamin"], f["iu_val"]
        if v not in ("A", "D", "E") or type(iu) is not int or iu < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "vitamin": v, "iu_val": iu}
    if wf == "std-sha256sum-manifest-verify":
        mf, ac = _tok_pipe(f["manifest"]), _tok_pipe(f["actual"])
        if not mf or ac is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_files": len(set(mf) - set(ac))}
    if wf == "std-ocfl-object-inventory-lint":
        vr, ok = f["version"], f["fixity_ok"]
        if not _str_ok(vr) or type(ok) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "version": vr.strip(), "ocfl_ok": ok}
    return _fail_rec(wf)

CHECKERS = {k: _expected for k in REQ_SCHEMA}



def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHECKERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _fail_rec(slug, "bad_shape")
    allowed = set(REQ_SCHEMA[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return _fail_rec(slug, "bad_input")
    absent = [key for key in REQ_SCHEMA[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return _pend_rec(slug, absent)
    return CHECKERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if not header_seen:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    header_seen = True
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
            continue
        if s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif _ascii_int(rv, signed=True):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


def _typed_pkeys(bullets: dict[str, Any]) -> str:
    if not bullets:
        return "(none)"
    return ", ".join(
        f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}"
        for pk in sorted(bullets.keys())
    )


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
        return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    pkeys = _typed_pkeys(bullets)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in REQ_SCHEMA:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is None or slug != wf_exp:
            return ["FIX: workflow must match the memo Subject row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: include explicit input bullet key {k}. Emit ONLY: [{pkeys}]."]
        allowed = set(REQ_SCHEMA[slug])
        for k in fields:
            if k not in allowed:
                return [f"FIX: omit unknown key {k} not in the workflow schema."]
            if k not in bullets:
                return [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                return [f"FIX: Wrong value for '{k}'. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the memo Subject row."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Use plain JSON string \"abc|def\" (NO backslash-escaped quotes inside the string, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints without quotes, true/false=booleans."]
        return []
    return ['FIX: output exactly {"workflow":"<slug>","fields":{...}}.']


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]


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
