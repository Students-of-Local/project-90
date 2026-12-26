#!/usr/bin/env python3
"""Deterministic renderer for n93-data-std-07 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "std-ean8-ean13-check-digit": ('digits',),
    "std-sscc18-gs1-check-digit": ('sscc',),
    "std-sql-churn-reactivation-state": ('prev_active', 'curr_active'),
    "std-sql-yoy-mom-growth-cte": ('curr_rev', 'prev_rev'),
    "std-sql-weighted-avg-zero-div-safe": ('num_sum', 'den_sum'),
    "std-sql-upsert-conflict-preserve": ('conflict_col', 'changed'),
    "std-sql-lat-lon-bounding-filter": ('lat_d', 'lon_d'),
    "std-sql-string-agg-ordered": ('delim', 'col_name'),
    "std-sql-sqlite-to-duckdb-port": ('fn_name',),
    "std-sql-mysql-to-postgres-port": ('has_backticks', 'fn_name'),
    "std-sql-bigquery-to-duckdb-port": ('bq_fn',),
    "std-sql-snowflake-to-postgres-port": ('sf_fn',),
    "std-sql-correlate-to-join-rewrite": ('join_key', 'has_group'),
    "std-sql-sargable-predicate-fix": ('pred_fn', 'indexed'),
    "std-sql-sqlite-fts5-query-build": ('table_name', 'rank_bm25'),
    "std-sql-duckdb-pivot-unpivot-sql": ('mode', 'col_cnt'),
    "std-sql-column-lineage-extract": ('edges',),
    "std-sql-injection-param-rewrite": ('param_cnt', 'style'),
    "std-sql-view-to-matview-refresh": ('view_name', 'has_unique'),
    "std-sqlite-pragma-integrity-audit": ('wal_on', 'fk_on'),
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



def _r_ean(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds = f["digits"]
    if not _ok_text(ds) or any(not ("0" <= c <= "9") for c in ds) or len(ds) not in (8, 13): return _inv(wf)
    return {"task_id": wf, "status": "valid", "len_ok": True, "kind": "ean8" if len(ds) == 8 else "ean13"}

def _r_sscc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    s = f["sscc"]
    if not _ok_text(s) or any(not ("0" <= c <= "9") for c in s) or len(s) != 18: return _inv(wf)
    return {"task_id": wf, "status": "valid", "ext_digit": int(s[0]), "len_ok": True}

def _r_ch(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p, c = f["prev_active"], f["curr_active"]
    if type(p) is not bool or type(c) is not bool: return _inv(wf)
    st = "retained" if (p and c) else ("churned" if p else ("new" if c else "inactive"))
    return {"task_id": wf, "status": "valid", "state": st}

def _r_yoy(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cr, pr = f["curr_rev"], f["prev_rev"]
    if type(cr) is not int or type(pr) is not int or cr < 0 or pr < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "delta": cr - pr}

def _r_wavg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ns, ds = f["num_sum"], f["den_sum"]
    if type(ns) is not int or type(ds) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_div": ds != 0, "quot_int": (ns // ds) if ds != 0 else 0}

def _r_ups(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cc, ch = f["conflict_col"], f["changed"]
    if not _ok_text(cc) or type(ch) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "conflict_col": cc.strip(), "do_update": ch}

def _r_geo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lt, ln = f["lat_d"], f["lon_d"]
    if type(lt) is not int or type(ln) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "bounds_ok": (-90 <= lt <= 90) and (-180 <= ln <= 180)}

def _r_sagg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dm, cn = f["delim"], f["col_name"]
    if not _ok_text(dm) or not _ok_text(cn): return _inv(wf)
    return {"task_id": wf, "status": "valid", "delim": dm.strip(), "col_name": cn.strip()}

def _r_sqd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn = f["fn_name"]
    mp = {"strftime": "strftime", "iif": "CASE", "json_extract": "json_extract_string"}
    if fn not in mp: return _inv(wf)
    return {"task_id": wf, "status": "valid", "duckdb_fn": mp[fn]}

def _r_mypg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hb, fn = f["has_backticks"], f["fn_name"]
    if type(hb) is not bool or not _ok_text(fn): return _inv(wf)
    return {"task_id": wf, "status": "valid", "quote_fix": hb, "fn_name": fn.strip().upper()}

def _r_bq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn = f["bq_fn"]
    mp = {"SAFE_DIVIDE": "TRY_DIV", "TIMESTAMP_TRUNC": "DATE_TRUNC", "STRUCT": "ROW"}
    if fn not in mp: return _inv(wf)
    return {"task_id": wf, "status": "valid", "target_fn": mp[fn]}

def _r_sf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn = f["sf_fn"]
    mp = {"IFF": "CASE", "NVL": "COALESCE", "QUALIFY": "CTE", "DATEADD": "INTERVAL"}
    if fn not in mp: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pg_form": mp[fn]}

def _r_cor(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    jk, hg = f["join_key"], f["has_group"]
    if not _ok_text(jk) or type(hg) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "join_key": jk.strip(), "rewritable": hg}

def _r_sarg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pf, ix = f["pred_fn"], f["indexed"]
    if not _ok_text(pf) or type(ix) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "rewrite_needed": ix, "pred_fn": pf.strip().upper()}

def _r_fts(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tn, bm = f["table_name"], f["rank_bm25"]
    if not _ok_text(tn) or type(bm) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "table_name": tn.strip(), "rank_bm25": bm}

def _r_piv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    md, cc = f["mode"], f["col_cnt"]
    if md not in ("pivot", "unpivot") or type(cc) is not int or cc <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "mode": md, "col_cnt": cc}

def _r_lin(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    es = _plist(f["edges"])
    if not es: return _inv(wf)
    return {"task_id": wf, "status": "valid", "edge_count": len(es)}

def _r_inj(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pc, st = f["param_cnt"], f["style"]
    if type(pc) is not int or pc <= 0 or st not in ("dollar", "qmark"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "param_cnt": pc, "style": st}

def _r_mv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vn, uq = f["view_name"], f["has_unique"]
    if not _ok_text(vn) or type(uq) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "view_name": vn.strip(), "concurrent_ok": uq}

def _r_prg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w, fk = f["wal_on"], f["fk_on"]
    if type(w) is not bool or type(fk) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "audit_ok": w and fk}

HANDLERS = {
    "std-ean8-ean13-check-digit": _r_ean,
    "std-sscc18-gs1-check-digit": _r_sscc,
    "std-sql-churn-reactivation-state": _r_ch,
    "std-sql-yoy-mom-growth-cte": _r_yoy,
    "std-sql-weighted-avg-zero-div-safe": _r_wavg,
    "std-sql-upsert-conflict-preserve": _r_ups,
    "std-sql-lat-lon-bounding-filter": _r_geo,
    "std-sql-string-agg-ordered": _r_sagg,
    "std-sql-sqlite-to-duckdb-port": _r_sqd,
    "std-sql-mysql-to-postgres-port": _r_mypg,
    "std-sql-bigquery-to-duckdb-port": _r_bq,
    "std-sql-snowflake-to-postgres-port": _r_sf,
    "std-sql-correlate-to-join-rewrite": _r_cor,
    "std-sql-sargable-predicate-fix": _r_sarg,
    "std-sql-sqlite-fts5-query-build": _r_fts,
    "std-sql-duckdb-pivot-unpivot-sql": _r_piv,
    "std-sql-column-lineage-extract": _r_lin,
    "std-sql-injection-param-rewrite": _r_inj,
    "std-sql-view-to-matview-refresh": _r_mv,
    "std-sqlite-pragma-integrity-audit": _r_prg,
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
