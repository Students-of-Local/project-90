#!/usr/bin/env python3
"""Deterministic renderer for n94-data-std-07 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "std-sql-upsert-staging-pattern": ('tbl', 'key_cols'),
    "std-sqlmesh-model-audit": ('kind', 'has_grain'),
    "std-substrait-plan-rel-audit": ('rels', 'max_idx'),
    "std-synthetic-tabular-copula-check": ('drift_pct', 'exact_dups'),
    "survey-likert-codebook": ('scores', 'scale_max'),
    "timeseries-gap-audit": ('steps', 'expect_cnt'),
    "bcp47-tag-canonicalize": ('tag', 'has_region'),
    "country-code-normalize": ('code', 'upper_ok'),
    "cron-eventbridge-conv": ('expr', 'target'),
    "cron-posix-schedule": ('cron_expr', 'n_fires'),
    "css-color-convert": ('hex_col', 'fmt_out'),
    "csv-rfc4180-sanitize": ('delim', 'has_bom'),
    "csv-rfc4180-serialize": ('cols', 'row_cnt'),
    "e164-phone-normalize": ('digits', 'cc'),
    "eml-mbox-header-index": ('headers', 'has_reply'),
    "fhir-r4-patient-observation": ('loinc', 'val_num'),
    "htaccess-to-nginx-caddy": ('src_path', 'target_web'),
    "http-date-imf-fixdate": ('tz_name', 'year'),
    "icao9303-mrz-check": ('doc_type', 'mrz_len'),
    "ics-rrule-expand": ('freq', 'count'),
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



def _r_sql(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tb, kc = f["tbl"], _plist(f["key_cols"])
    if not _ok_text(tb) or not kc: return _inv(wf)
    return {"task_id": wf, "status": "valid", "table": tb.strip().lower(), "pk_cnt": len(kc)}

def _r_sqlm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kd, hg = f["kind"], f["has_grain"]
    if kd not in ("FULL", "INCREMENTAL", "VIEW") or type(hg) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "kind": kd, "model_ok": hg or kd == "VIEW"}

def _r_sub(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs, mi = _plist(f["rels"]), f["max_idx"]
    if not rs or type(mi) is not int or mi < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "rel_cnt": len(rs), "max_idx": mi}

def _r_syn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dp, ed = f["drift_pct"], f["exact_dups"]
    if type(dp) is not int or type(ed) is not int or dp < 0 or ed < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_synth": dp <= 10 and ed == 0, "leaked": ed > 0}

def _r_lik(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, sm = _pints(f["scores"]), f["scale_max"]
    if not sc or type(sm) is not int or sm < 3: return _inv(wf)
    if any(x < 1 or x > sm for x in sc): return _inv(wf)
    top = sum(1 for x in sc if x == sm)
    return {"task_id": wf, "status": "valid", "top_box_cnt": top, "n_resp": len(sc)}

def _r_ts(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, ec = _pints(f["steps"]), f["expect_cnt"]
    if not st or type(ec) is not int or ec <= 0: return _inv(wf)
    uniq = len(set(st))
    return {"task_id": wf, "status": "valid", "missing_cnt": max(0, ec - uniq), "dupes": len(st) - uniq}

def _r_bcp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, hr = f["tag"], f["has_region"]
    if not _ok_text(tg) or type(hr) is not bool: return _inv(wf)
    pts = tg.strip().replace("_", "-").split("-")
    canon = "-".join([pts[0].lower()] + ([pts[1].upper()] if len(pts) > 1 and hr else [p.lower() for p in pts[1:]]))
    return {"task_id": wf, "status": "valid", "canonical": canon}

def _r_cc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cd, uo = f["code"], f["upper_ok"]
    if not _ok_text(cd) or type(uo) is not bool: return _inv(wf)
    c = cd.strip().upper()
    return {"task_id": wf, "status": "valid", "iso_alpha2": c[:2], "len_ok": len(c) in (2, 3)}

def _r_ceb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ex, tg = f["expr"], f["target"]
    if not _ok_text(ex) or tg not in ("eventbridge", "systemd"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "target": tg, "fields": len(ex.strip().split())}

def _r_crp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ce, nf = f["cron_expr"], f["n_fires"]
    if not _ok_text(ce) or type(nf) is not int or nf <= 0: return _inv(wf)
    fc = len(ce.strip().split())
    if fc != 5: return _inv(wf)
    return {"task_id": wf, "status": "valid", "valid_posix": True, "n_fires": nf}

def _r_col(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hx, fo = f["hex_col"], f["fmt_out"]
    if not _ok_text(hx) or fo not in ("rgb", "hsl", "oklch"): return _inv(wf)
    raw = hx.strip().lstrip("#")
    if len(raw) != 6: return _inv(wf)
    return {"task_id": wf, "status": "valid", "hex": f"#{raw.lower()}", "fmt_out": fo}

def _r_csan(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dl, hb = f["delim"], f["has_bom"]
    if dl not in (",", ";", "tab") or type(hb) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "needs_clean": dl != "," or hb, "delim_out": ","}

def _r_cser(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, rc = _plist(f["cols"]), f["row_cnt"]
    if not cs or type(rc) is not int or rc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "col_cnt": len(cs), "line_cnt": rc + 1}

def _r_e164(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dg, cc = f["digits"], f["cc"]
    if not _ok_text(dg) or not _is_digits(dg.strip()) or not _ok_text(cc): return _inv(wf)
    c = cc.strip().lstrip("+")
    if not _is_digits(c): return _inv(wf)
    return {"task_id": wf, "status": "valid", "e164": f"+{c}{dg.strip()}"}

def _r_eml(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hs, hr = _plist(f["headers"]), f["has_reply"]
    if not hs or type(hr) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "hdr_cnt": len(hs), "threaded": hr}

def _r_fhir(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lc, vn = f["loinc"], f["val_num"]
    if not _ok_text(lc) or type(vn) is not int or vn < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "resource": "Observation", "loinc": lc.strip(), "val": vn}

def _r_ht(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, tw = f["src_path"], f["target_web"]
    if not _ok_text(sp) or tw not in ("nginx", "caddy"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "target_web": tw, "is_regex": "^" in sp}

def _r_imf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tz, yr = f["tz_name"], f["year"]
    if not _ok_text(tz) or type(yr) is not int or not (1970 <= yr <= 2100): return _inv(wf)
    return {"task_id": wf, "status": "valid", "is_gmt": tz.strip().upper() in ("GMT", "UTC"), "year": yr}

def _r_mrz(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dt, ml = f["doc_type"], f["mrz_len"]
    if dt not in ("TD1", "TD2", "TD3") or type(ml) is not int: return _inv(wf)
    exp = {"TD1": 90, "TD2": 72, "TD3": 88}[dt]
    return {"task_id": wf, "status": "valid", "doc_type": dt, "len_ok": ml == exp}

def _r_ics(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fq, ct = f["freq"], f["count"]
    if fq not in ("DAILY", "WEEKLY", "MONTHLY") or type(ct) is not int or ct <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "freq": fq, "occurrences": ct}

HANDLERS = {
    "std-sql-upsert-staging-pattern": _r_sql,
    "std-sqlmesh-model-audit": _r_sqlm,
    "std-substrait-plan-rel-audit": _r_sub,
    "std-synthetic-tabular-copula-check": _r_syn,
    "survey-likert-codebook": _r_lik,
    "timeseries-gap-audit": _r_ts,
    "bcp47-tag-canonicalize": _r_bcp,
    "country-code-normalize": _r_cc,
    "cron-eventbridge-conv": _r_ceb,
    "cron-posix-schedule": _r_crp,
    "css-color-convert": _r_col,
    "csv-rfc4180-sanitize": _r_csan,
    "csv-rfc4180-serialize": _r_cser,
    "e164-phone-normalize": _r_e164,
    "eml-mbox-header-index": _r_eml,
    "fhir-r4-patient-observation": _r_fhir,
    "htaccess-to-nginx-caddy": _r_ht,
    "http-date-imf-fixdate": _r_imf,
    "icao9303-mrz-check": _r_mrz,
    "ics-rrule-expand": _r_ics,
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
