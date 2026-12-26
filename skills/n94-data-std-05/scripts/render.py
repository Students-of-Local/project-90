#!/usr/bin/env python3
"""Deterministic renderer for n94-data-std-05 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_duck(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sf, hw, cc = f["src_fmt"], f["has_write"], f["col_cnt"]
    if sf not in ("csv", "jsonl") or type(hw) is not bool or type(cc) is not int or cc <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "read_only": not hw, "src_fmt": sf, "col_cnt": cc}

def _r_flat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps, sp = _plist(f["paths"]), f["sep"]
    if not ps or sp not in (".", "_", "__"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "flat_cols": ",".join(p.replace("/", sp) for p in ps), "col_count": len(ps)}

def _r_out(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v, mn, sd = f["val"], f["mean"], f["std"]
    if type(v) is not int or type(mn) is not int or type(sd) is not int or sd <= 0: return _inv(wf)
    z10 = (abs(v - mn) * 10) // sd
    return {"task_id": wf, "status": "valid", "abs_z_x10": z10, "is_outlier": z10 >= 30}

def _r_parq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ao, dc = f["added_opt"], f["dropped_col"]
    if type(ao) is not bool or type(dc) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "backward_ok": not dc, "mode": "breaking" if dc else "compatible"}

def _r_sdiff(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    op, nb = f["op"], f["nullable"]
    if op not in ("add_col", "drop_col", "rename_col") or type(nb) is not bool: return _inv(wf)
    safe = op == "add_col" and nb
    return {"task_id": wf, "status": "valid", "op": op, "additive_safe": safe}

def _r_xl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fn, rg = f["fn"], f["rng"]
    if fn not in ("SUM", "AVERAGE", "COUNTIF", "MAX") or not _ok_text(rg) or ":" not in rg: return _inv(wf)
    return {"task_id": wf, "status": "valid", "formula": f"={fn}({rg.strip().upper()})"}

def _r_cte(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, uc = _plist(f["ctes"]), _plist(f["used_ctes"])
    if not cs or not uc: return _inv(wf)
    unused = sorted(set(cs) - set(uc))
    return {"task_id": wf, "status": "valid", "cte_count": len(cs), "unused_csv": ",".join(unused)}

def _r_ddict(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tb, cs = f["tbl"], _plist(f["cols"])
    if not _ok_text(tb) or not cs: return _inv(wf)
    return {"task_id": wf, "status": "valid", "table": tb.strip().lower(), "col_count": len(cs)}

def _r_dial(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sd, dd, hi = f["src_d"], f["dst_d"], f["has_ilike"]
    okd = ("postgres", "sqlite", "duckdb", "mysql")
    if sd not in okd or dd not in okd or type(hi) is not bool: return _inv(wf)
    rewrite = hi and dd in ("sqlite", "mysql")
    return {"task_id": wf, "status": "valid", "target": dd, "rewrite_ilike": rewrite}

def _r_exp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, re_, ra = f["scan_type"], f["rows_est"], f["rows_act"]
    if st not in ("seq", "idx", "bitmap") or type(re_) is not int or type(ra) is not int or re_ <= 0 or ra < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "needs_index": st == "seq" and ra >= 1000, "est_err_x10": (ra * 10) // re_}

def _r_usps(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sr, st, z5 = f["street"], f["state"], f["zip5"]
    if not _ok_text(sr) or not _ok_text(st) or len(st.strip()) != 2 or not _ok_text(z5) or len(z5) != 5 or not _is_digits(z5): return _inv(wf)
    norm_sr = sr.strip().upper().replace("STREET", "ST").replace("AVENUE", "AVE")
    return {"task_id": wf, "status": "valid", "norm_street": norm_sr, "state": st.strip().upper(), "zip5": z5}

def _r_air(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hc, cu, rt = f["has_cycle"], f["catchup"], f["retries"]
    if type(hc) is not bool or type(cu) is not bool or type(rt) is not int or rt < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dag_valid": not hc, "idempotent_ok": (not cu) and rt >= 1}

def _r_afld(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tc, zc = f["type_chg"], f["tz_chg"]
    if type(tc) is not bool or type(zc) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "drift": tc or zc, "tz_drift": zc}

def _r_aipc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    of, ln = f["offset"], f["length"]
    if type(of) is not int or type(ln) is not int or of < 0 or ln < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "aligned_64": (of % 64 == 0), "end_offset": of + ln}

def _r_avpq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    at, nb = f["avro_type"], f["nullable"]
    mp = {"int": "INT32", "long": "INT64", "string": "BYTE_ARRAY", "boolean": "BOOLEAN"}
    if at not in mp or type(nb) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "parquet_phys": mp[at], "rep_level": "OPTIONAL" if nb else "REQUIRED"}

def _r_bool(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rs = _plist(f["raw_vals"])
    if not rs: return _inv(wf)
    trues = {"y", "yes", "1", "t", "true"}
    falses = {"n", "no", "0", "f", "false"}
    out = []
    for x in rs:
        lx = x.lower()
        out.append("true" if lx in trues else ("false" if lx in falses else "null"))
    return {"task_id": wf, "status": "valid", "canon_bools": ",".join(out), "null_cnt": out.count("null")}

def _r_ltv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ap, mp, ca = f["arpu"], f["margin_pct"], f["cac"]
    if type(ap) is not int or type(mp) is not int or type(ca) is not int or ap <= 0 or not (1 <= mp <= 100) or ca <= 0: return _inv(wf)
    gp = (ap * mp) // 100
    if gp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "gross_profit_mo": gp, "payback_mo": (ca + gp - 1) // gp}

def _r_benf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    d1, tc = f["d1_cnt"], f["total_cnt"]
    if type(d1) is not int or type(tc) is not int or d1 < 0 or tc <= 0 or d1 > tc: return _inv(wf)
    pct = (d1 * 100) // tc
    return {"task_id": wf, "status": "valid", "d1_pct": pct, "benford_ok": 20 <= pct <= 40}

def _r_ent(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tp, tc, ku = f["top_cnt"], f["total_cnt"], f["k_uniq"]
    if type(tp) is not int or type(tc) is not int or type(ku) is not int or tp < 0 or tc <= 0 or ku <= 0 or tp > tc: return _inv(wf)
    return {"task_id": wf, "status": "valid", "top_share_pct": (tp * 100) // tc, "is_constant": ku == 1}

def _r_prof(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rw, nl, ds = f["rows"], f["nulls"], f["distincts"]
    if type(rw) is not int or type(nl) is not int or type(ds) is not int or rw <= 0 or nl < 0 or ds < 0 or nl > rw: return _inv(wf)
    return {"task_id": wf, "status": "valid", "null_pct": (nl * 100) // rw, "unique_key": nl == 0 and ds == rw}

HANDLERS = {
    "duckdb-etl-script": _r_duck, "json-flatten-csv-map": _r_flat, "outlier-zscore-flag": _r_out,
    "parquet-schema-evolution": _r_parq, "schema-diff-migration": _r_sdiff, "spreadsheet-formula-gen": _r_xl,
    "sql-cte-dependency-graph": _r_cte, "sql-ddl-data-dict": _r_ddict, "sql-dialect-translate": _r_dial,
    "sql-explain-bottleneck": _r_exp, "std-address-usps-pub28-norm": _r_usps, "std-airflow-cron-sla-dag-lint": _r_air,
    "std-arrow-flight-schema-diff": _r_afld, "std-arrow-ipc-buffer-align": _r_aipc, "std-avro-to-parquet-type-map": _r_avpq,
    "std-boolean-enum-standardize": _r_bool, "std-cohort-ltv-payback-calc": _r_ltv, "std-csv-benford-first-digit": _r_benf,
    "std-csv-cardinality-entropy-calc": _r_ent, "std-csv-column-profile-stats": _r_prof,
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
