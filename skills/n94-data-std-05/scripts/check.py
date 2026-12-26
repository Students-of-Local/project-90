#!/usr/bin/env python3
"""Independent clean-room verifier for n94-data-std-05 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "CSV/JSONL transform spec to verified read-only DuckDB SQL": "duckdb-etl-script",
    "Nested JSONL records to deterministic flat CSV mapping spec": "json-flatten-csv-map",
    "Numeric dataset CSV to IQR/z-score anomaly flag report": "outlier-zscore-flag",
    "v1 vs v2 Parquet/Avro schema JSON to backward/forward compatibility check": "parquet-schema-evolution",
    "Old vs new SQL DDL to safe additive-vs-breaking diff report": "schema-diff-migration",
    "Plain-English column rule to verified Excel/Sheets formula": "spreadsheet-formula-gen",
    "Complex multi-CTE SQL query to Mermaid DAG & unused-CTE audit": "sql-cte-dependency-graph",
    "SQL CREATE TABLE DDL to structured data dictionary Markdown/JSON": "sql-ddl-data-dict",
    "SQL query dialect translation (Postgres/SQLite/DuckDB/MySQL)": "sql-dialect-translate",
    "EXPLAIN ANALYZE plan to index & scan-bottleneck JSON": "sql-explain-bottleneck",
    "US street addresses normalized to USPS Publication 28 standard form": "std-address-usps-pub28-norm",
    "Airflow DAG task graph & config audited for cycles & idempotency": "std-airflow-cron-sla-dag-lint",
    "Two Apache Arrow schema JSON specs audited for type/null/tz drift": "std-arrow-flight-schema-diff",
    "Arrow IPC record-batch layout metadata 64-byte alignment & offset audit": "std-arrow-ipc-buffer-align",
    "Avro logical types mapped to Parquet physical & logical annotations": "std-avro-to-parquet-type-map",
    "Dirty boolean CSV columns (Y/N/1/0/t/f/Yes) to strict true/false/null": "std-boolean-enum-standardize",
    "Cohort retention, ARPU, margin & CAC CSV to exact LTV & payback month": "std-cohort-ltv-payback-calc",
    "Transaction amount CSV audited against Benford's Law 1st-digit math": "std-csv-benford-first-digit",
    "Categorical CSV columns to Shannon entropy, Gini & top-K share JSON": "std-csv-cardinality-entropy-calc",
    "CSV profiler computing nulls, distincts, min/max, p50/p95 & types": "std-csv-column-profile-stats",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "duckdb-etl-script": ('src_fmt', 'has_write', 'col_cnt'),
    "json-flatten-csv-map": ('paths', 'sep'),
    "outlier-zscore-flag": ('val', 'mean', 'std'),
    "parquet-schema-evolution": ('added_opt', 'dropped_col'),
    "schema-diff-migration": ('op', 'nullable'),
    "spreadsheet-formula-gen": ('fn', 'rng'),
    "sql-cte-dependency-graph": ('ctes', 'used_ctes'),
    "sql-ddl-data-dict": ('tbl', 'cols'),
    "sql-dialect-translate": ('src_d', 'dst_d', 'has_ilike'),
    "sql-explain-bottleneck": ('scan_type', 'rows_est', 'rows_act'),
    "std-address-usps-pub28-norm": ('street', 'state', 'zip5'),
    "std-airflow-cron-sla-dag-lint": ('has_cycle', 'catchup', 'retries'),
    "std-arrow-flight-schema-diff": ('type_chg', 'tz_chg'),
    "std-arrow-ipc-buffer-align": ('offset', 'length'),
    "std-avro-to-parquet-type-map": ('avro_type', 'nullable'),
    "std-boolean-enum-standardize": ('raw_vals',),
    "std-cohort-ltv-payback-calc": ('arpu', 'margin_pct', 'cac'),
    "std-csv-benford-first-digit": ('d1_cnt', 'total_cnt'),
    "std-csv-cardinality-entropy-calc": ('top_cnt', 'total_cnt', 'k_uniq'),
    "std-csv-column-profile-stats": ('rows', 'nulls', 'distincts'),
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



def _exp_ds05(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bad = {"task_id": wf, "status": "invalid", "error": "bad_input"}
    def ok(v: Any) -> bool:
        return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)
    def parts(v: Any) -> list[str] | None:
        if not ok(v): return None
        ps = [p.strip() for p in v.split("|")]
        return ps if ps and all(ps) else None
    def digits(v: str) -> bool:
        return bool(v) and all("0" <= c <= "9" for c in v)
    if wf == "duckdb-etl-script":
        if f["src_fmt"] not in ("csv", "jsonl") or type(f["has_write"]) is not bool or type(f["col_cnt"]) is not int or f["col_cnt"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "read_only": not f["has_write"], "src_fmt": f["src_fmt"], "col_cnt": f["col_cnt"]}
    if wf == "json-flatten-csv-map":
        ps = parts(f["paths"])
        if not ps or f["sep"] not in (".", "_", "__"): return bad
        return {"task_id": wf, "status": "valid", "flat_cols": ",".join(p.replace("/", f["sep"]) for p in ps), "col_count": len(ps)}
    if wf == "outlier-zscore-flag":
        v, mn, sd = f["val"], f["mean"], f["std"]
        if type(v) is not int or type(mn) is not int or type(sd) is not int or sd <= 0: return bad
        z10 = (abs(v - mn) * 10) // sd
        return {"task_id": wf, "status": "valid", "abs_z_x10": z10, "is_outlier": z10 >= 30}
    if wf == "parquet-schema-evolution":
        if type(f["added_opt"]) is not bool or type(f["dropped_col"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "backward_ok": not f["dropped_col"], "mode": "breaking" if f["dropped_col"] else "compatible"}
    if wf == "schema-diff-migration":
        if f["op"] not in ("add_col", "drop_col", "rename_col") or type(f["nullable"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "op": f["op"], "additive_safe": f["op"] == "add_col" and f["nullable"]}
    if wf == "spreadsheet-formula-gen":
        if f["fn"] not in ("SUM", "AVERAGE", "COUNTIF", "MAX") or not ok(f["rng"]) or ":" not in f["rng"]: return bad
        return {"task_id": wf, "status": "valid", "formula": f"={f['fn']}({f['rng'].strip().upper()})"}
    if wf == "sql-cte-dependency-graph":
        cs, uc = parts(f["ctes"]), parts(f["used_ctes"])
        if not cs or not uc: return bad
        return {"task_id": wf, "status": "valid", "cte_count": len(cs), "unused_csv": ",".join(sorted(set(cs) - set(uc)))}
    if wf == "sql-ddl-data-dict":
        cs = parts(f["cols"])
        if not ok(f["tbl"]) or not cs: return bad
        return {"task_id": wf, "status": "valid", "table": f["tbl"].strip().lower(), "col_count": len(cs)}
    if wf == "sql-dialect-translate":
        okd = ("postgres", "sqlite", "duckdb", "mysql")
        if f["src_d"] not in okd or f["dst_d"] not in okd or type(f["has_ilike"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "target": f["dst_d"], "rewrite_ilike": f["has_ilike"] and f["dst_d"] in ("sqlite", "mysql")}
    if wf == "sql-explain-bottleneck":
        st, re_, ra = f["scan_type"], f["rows_est"], f["rows_act"]
        if st not in ("seq", "idx", "bitmap") or type(re_) is not int or type(ra) is not int or re_ <= 0 or ra < 0: return bad
        return {"task_id": wf, "status": "valid", "needs_index": st == "seq" and ra >= 1000, "est_err_x10": (ra * 10) // re_}
    if wf == "std-address-usps-pub28-norm":
        sr, st, z5 = f["street"], f["state"], f["zip5"]
        if not ok(sr) or not ok(st) or len(st.strip()) != 2 or not ok(z5) or len(z5) != 5 or not digits(z5): return bad
        return {"task_id": wf, "status": "valid", "norm_street": sr.strip().upper().replace("STREET", "ST").replace("AVENUE", "AVE"), "state": st.strip().upper(), "zip5": z5}
    if wf == "std-airflow-cron-sla-dag-lint":
        hc, cu, rt = f["has_cycle"], f["catchup"], f["retries"]
        if type(hc) is not bool or type(cu) is not bool or type(rt) is not int or rt < 0: return bad
        return {"task_id": wf, "status": "valid", "dag_valid": not hc, "idempotent_ok": (not cu) and rt >= 1}
    if wf == "std-arrow-flight-schema-diff":
        if type(f["type_chg"]) is not bool or type(f["tz_chg"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "drift": f["type_chg"] or f["tz_chg"], "tz_drift": f["tz_chg"]}
    if wf == "std-arrow-ipc-buffer-align":
        of, ln = f["offset"], f["length"]
        if type(of) is not int or type(ln) is not int or of < 0 or ln < 0: return bad
        return {"task_id": wf, "status": "valid", "aligned_64": (of % 64 == 0), "end_offset": of + ln}
    if wf == "std-avro-to-parquet-type-map":
        mp = {"int": "INT32", "long": "INT64", "string": "BYTE_ARRAY", "boolean": "BOOLEAN"}
        if f["avro_type"] not in mp or type(f["nullable"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "parquet_phys": mp[f["avro_type"]], "rep_level": "OPTIONAL" if f["nullable"] else "REQUIRED"}
    if wf == "std-boolean-enum-standardize":
        rs = parts(f["raw_vals"])
        if not rs: return bad
        tr = {"y", "yes", "1", "t", "true"}
        fa = {"n", "no", "0", "f", "false"}
        out = ["true" if x.lower() in tr else ("false" if x.lower() in fa else "null") for x in rs]
        return {"task_id": wf, "status": "valid", "canon_bools": ",".join(out), "null_cnt": out.count("null")}
    if wf == "std-cohort-ltv-payback-calc":
        ap, mp, ca = f["arpu"], f["margin_pct"], f["cac"]
        if type(ap) is not int or type(mp) is not int or type(ca) is not int or ap <= 0 or not (1 <= mp <= 100) or ca <= 0: return bad
        gp = (ap * mp) // 100
        if gp <= 0: return bad
        return {"task_id": wf, "status": "valid", "gross_profit_mo": gp, "payback_mo": (ca + gp - 1) // gp}
    if wf == "std-csv-benford-first-digit":
        d1, tc = f["d1_cnt"], f["total_cnt"]
        if type(d1) is not int or type(tc) is not int or d1 < 0 or tc <= 0 or d1 > tc: return bad
        pct = (d1 * 100) // tc
        return {"task_id": wf, "status": "valid", "d1_pct": pct, "benford_ok": 20 <= pct <= 40}
    if wf == "std-csv-cardinality-entropy-calc":
        tp, tc, ku = f["top_cnt"], f["total_cnt"], f["k_uniq"]
        if type(tp) is not int or type(tc) is not int or type(ku) is not int or tp < 0 or tc <= 0 or ku <= 0 or tp > tc: return bad
        return {"task_id": wf, "status": "valid", "top_share_pct": (tp * 100) // tc, "is_constant": ku == 1}
    if wf == "std-csv-column-profile-stats":
        rw, nl, ds = f["rows"], f["nulls"], f["distincts"]
        if type(rw) is not int or type(nl) is not int or type(ds) is not int or rw <= 0 or nl < 0 or ds < 0 or nl > rw: return bad
        return {"task_id": wf, "status": "valid", "null_pct": (nl * 100) // rw, "unique_key": nl == 0 and ds == rw}
    return bad

CHECKERS = {k: _exp_ds05 for k in REQ_SCHEMA}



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
        if line.startswith("- ") and ": " in line:
            k, rv = line[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if k in bullets:
                return None, {}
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
