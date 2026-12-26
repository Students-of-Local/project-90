#!/usr/bin/env python3
"""Independent clean-room verifier for n93-data-std-07 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "GS1 EAN-8 & EAN-13 barcode Mod-10 check & GS1 prefix country map": "std-ean8-ean13-check-digit",
    "GS1 18-digit SSCC-18 pallet/carton ID parser & Mod-10 validator": "std-sscc18-gs1-check-digit",
    "Monthly user activity to new/retained/churned/resurrected state SQL": "std-sql-churn-reactivation-state",
    "Monthly revenue series to calendar-safe MoM & YoY delta SQL query": "std-sql-yoy-mom-growth-cte",
    "SQL aggregate metrics with NULLIF zero-div & decimal-cast safety": "std-sql-weighted-avg-zero-div-safe",
    "Idempotent INSERT ON CONFLICT DO UPDATE updating changed rows only": "std-sql-upsert-conflict-preserve",
    "Spatial lat/lon bounding-box & Haversine top-K nearest-store SQL": "std-sql-lat-lon-bounding-filter",
    "Deterministic ordered STRING_AGG / GROUP_CONCAT SQL query": "std-sql-string-agg-ordered",
    "SQLite queries (strftime/iif/json_extract) ported to DuckDB SQL": "std-sql-sqlite-to-duckdb-port",
    "MySQL queries (backticks/IFNULL/DATE_FORMAT) ported to PostgreSQL": "std-sql-mysql-to-postgres-port",
    "BigQuery SQL (SAFE_DIVIDE/STRUCT/TIMESTAMP_TRUNC) to DuckDB SQL": "std-sql-bigquery-to-duckdb-port",
    "Snowflake SQL (IFF/NVL/QUALIFY/DATEADD) ported to PostgreSQL CTEs": "std-sql-snowflake-to-postgres-port",
    "Correlated scalar subquery rewritten as single-pass GROUP BY JOIN": "std-sql-correlate-to-join-rewrite",
    "Non-sargable WHERE YEAR(dt)/SUBSTR() predicates to range bounds": "std-sql-sargable-predicate-fix",
    "SQLite FTS5 virtual table, sync triggers & BM25 ranked search SQL": "std-sql-sqlite-fts5-query-build",
    "DuckDB native PIVOT/UNPIVOT & COLUMNS(*) SQL query synthesis": "std-sql-duckdb-pivot-unpivot-sql",
    "Multi-CTE / INSERT SELECT SQL parsed to column-level lineage DAG": "std-sql-column-lineage-extract",
    "String-concatenated SQL templates converted to bound $1/? parameters": "std-sql-injection-param-rewrite",
    "Costly SQL VIEW converted to Postgres MATERIALIZED VIEW + UNIQUE INDEX": "std-sql-view-to-matview-refresh",
    "SQLite PRAGMA & sqlite_master dump audited for WAL, FK & dup indexes": "std-sqlite-pragma-integrity-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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
    if wf == "std-ean8-ean13-check-digit":
        ds = f["digits"]
        if not _str_ok(ds) or any(not ("0" <= c <= "9") for c in ds) or len(ds) not in (8, 13): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "len_ok": True, "kind": "ean8" if len(ds) == 8 else "ean13"}
    if wf == "std-sscc18-gs1-check-digit":
        s = f["sscc"]
        if not _str_ok(s) or any(not ("0" <= c <= "9") for c in s) or len(s) != 18: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ext_digit": int(s[0]), "len_ok": True}
    if wf == "std-sql-churn-reactivation-state":
        p, c = f["prev_active"], f["curr_active"]
        if type(p) is not bool or type(c) is not bool: return _fail_rec(wf)
        st = "retained" if (p and c) else ("churned" if p else ("new" if c else "inactive"))
        return {"task_id": wf, "status": "valid", "state": st}
    if wf == "std-sql-yoy-mom-growth-cte":
        cr, pr = f["curr_rev"], f["prev_rev"]
        if type(cr) is not int or type(pr) is not int or cr < 0 or pr < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "delta": cr - pr}
    if wf == "std-sql-weighted-avg-zero-div-safe":
        ns, ds = f["num_sum"], f["den_sum"]
        if type(ns) is not int or type(ds) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "safe_div": ds != 0, "quot_int": (ns // ds) if ds != 0 else 0}
    if wf == "std-sql-upsert-conflict-preserve":
        cc, ch = f["conflict_col"], f["changed"]
        if not _str_ok(cc) or type(ch) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "conflict_col": cc.strip(), "do_update": ch}
    if wf == "std-sql-lat-lon-bounding-filter":
        lt, ln = f["lat_d"], f["lon_d"]
        if type(lt) is not int or type(ln) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "bounds_ok": (-90 <= lt <= 90) and (-180 <= ln <= 180)}
    if wf == "std-sql-string-agg-ordered":
        dm, cn = f["delim"], f["col_name"]
        if not _str_ok(dm) or not _str_ok(cn): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "delim": dm.strip(), "col_name": cn.strip()}
    if wf == "std-sql-sqlite-to-duckdb-port":
        fn = f["fn_name"]
        mp = {"strftime": "strftime", "iif": "CASE", "json_extract": "json_extract_string"}
        if fn not in mp: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "duckdb_fn": mp[fn]}
    if wf == "std-sql-mysql-to-postgres-port":
        hb, fn = f["has_backticks"], f["fn_name"]
        if type(hb) is not bool or not _str_ok(fn): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "quote_fix": hb, "fn_name": fn.strip().upper()}
    if wf == "std-sql-bigquery-to-duckdb-port":
        fn = f["bq_fn"]
        mp = {"SAFE_DIVIDE": "TRY_DIV", "TIMESTAMP_TRUNC": "DATE_TRUNC", "STRUCT": "ROW"}
        if fn not in mp: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "target_fn": mp[fn]}
    if wf == "std-sql-snowflake-to-postgres-port":
        fn = f["sf_fn"]
        mp = {"IFF": "CASE", "NVL": "COALESCE", "QUALIFY": "CTE", "DATEADD": "INTERVAL"}
        if fn not in mp: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pg_form": mp[fn]}
    if wf == "std-sql-correlate-to-join-rewrite":
        jk, hg = f["join_key"], f["has_group"]
        if not _str_ok(jk) or type(hg) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "join_key": jk.strip(), "rewritable": hg}
    if wf == "std-sql-sargable-predicate-fix":
        pf, ix = f["pred_fn"], f["indexed"]
        if not _str_ok(pf) or type(ix) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "rewrite_needed": ix, "pred_fn": pf.strip().upper()}
    if wf == "std-sql-sqlite-fts5-query-build":
        tn, bm = f["table_name"], f["rank_bm25"]
        if not _str_ok(tn) or type(bm) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "table_name": tn.strip(), "rank_bm25": bm}
    if wf == "std-sql-duckdb-pivot-unpivot-sql":
        md, cc = f["mode"], f["col_cnt"]
        if md not in ("pivot", "unpivot") or type(cc) is not int or cc <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "mode": md, "col_cnt": cc}
    if wf == "std-sql-column-lineage-extract":
        es = _tok_pipe(f["edges"])
        if not es: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "edge_count": len(es)}
    if wf == "std-sql-injection-param-rewrite":
        pc, st = f["param_cnt"], f["style"]
        if type(pc) is not int or pc <= 0 or st not in ("dollar", "qmark"): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "param_cnt": pc, "style": st}
    if wf == "std-sql-view-to-matview-refresh":
        vn, uq = f["view_name"], f["has_unique"]
        if not _str_ok(vn) or type(uq) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "view_name": vn.strip(), "concurrent_ok": uq}
    if wf == "std-sqlite-pragma-integrity-audit":
        w, fk = f["wal_on"], f["fk_on"]
        if type(w) is not bool or type(fk) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "audit_ok": w and fk}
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
