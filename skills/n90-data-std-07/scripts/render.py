#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-data-std-07 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any

IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
UNII_RE = re.compile(r"^[A-Z0-9]{10}$")
RXCUI_RE = re.compile(r"^[0-9]{1,8}$")
UEI_RE = re.compile(r"^[0-9A-HJKMNP-TV-Z]{12}$")
DUNS_RE = re.compile(r"^[0-9]{9}$")
CAGE_RE = re.compile(r"^[A-Z0-9]{5}$")
SEPA_RE = re.compile(r"^([A-Z]{2})([0-9]{2})([A-Z0-9]{3})([A-Za-z0-9]{1,28})$")

IATA_ICAO = {
    "JFK": ("KJFK", "US"), "LAX": ("KLAX", "US"), "ORD": ("KORD", "US"), "ATL": ("KATL", "US"),
    "LHR": ("EGLL", "GB"), "CDG": ("LFPG", "FR"), "FRA": ("EDDF", "DE"), "HND": ("RJTT", "JP"),
    "SYD": ("YSSY", "AU"), "YYZ": ("CYYZ", "CA"),
}
ICAO_IATA = {v[0]: (k, v[1]) for k, v in IATA_ICAO.items()}
VAT_RULES = {
    "DE": re.compile(r"^[0-9]{9}$"), "FR": re.compile(r"^[A-Z0-9]{2}[0-9]{9}$"), "GB": re.compile(r"^[0-9]{9}([0-9]{3})?$"),
    "NL": re.compile(r"^[0-9]{9}B[0-9]{2}$"), "ES": re.compile(r"^[A-Z0-9][0-9]{7}[A-Z0-9]$"), "IT": re.compile(r"^[0-9]{11}$"),
    "CH": re.compile(r"^E[0-9]{9}(MWST|TVA|IVA)$"),
}
_VER_D = (
    (0,1,2,3,4,5,6,7,8,9),(1,2,3,4,0,6,7,8,9,5),(2,3,4,0,1,7,8,9,5,6),(3,4,0,1,2,8,9,5,6,7),(4,0,1,2,3,9,5,6,7,8),
    (5,9,8,7,6,0,4,3,2,1),(6,5,9,8,7,1,0,4,3,2),(7,6,5,9,8,2,1,0,4,3),(8,7,6,5,9,3,2,1,0,4),(9,8,7,6,5,4,3,2,1,0),
)
_VER_P = (
    (0,1,2,3,4,5,6,7,8,9),(1,5,7,6,2,8,3,0,9,4),(5,8,0,3,7,9,6,1,4,2),(8,9,1,6,0,4,3,5,2,7),
    (9,4,5,3,1,2,6,8,7,0),(4,2,8,6,5,7,3,9,0,1),(2,7,9,3,8,0,6,4,1,5),(7,0,4,6,9,1,3,2,5,8),
)


def _bad_txt(s: str) -> bool:
    return any(unicodedata.category(c) in ("Cc", "Cf") for c in s)


def _ok_str(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not _bad_txt(v)


def _err(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _verhoeff_ok(num: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _VER_D[c][_VER_P[i % 8][ord(ch) - 48]]
    return c == 0


def _r_iata_icao(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    raw = f["code"]
    if not _ok_str(raw):
        return _err(wf)
    c = raw.strip().upper()
    if len(c) == 3 and c in IATA_ICAO:
        icao, reg = IATA_ICAO[c]
        return {"task_id": wf, "status": "valid", "iata": c, "icao": icao, "region": reg}
    if len(c) == 4 and c in ICAO_IATA:
        iata, reg = ICAO_IATA[c]
        return {"task_id": wf, "status": "valid", "iata": iata, "icao": c, "region": reg}
    return _err(wf)


def _r_eu_vat(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    raw = f["vat_id"]
    if not _ok_str(raw):
        return _err(wf)
    v = re.sub(r"[\s.-]+", "", raw.strip().upper())
    if len(v) < 4:
        return _err(wf)
    cc, body = v[:2], v[2:]
    if cc not in VAT_RULES:
        return _err(wf)
    syntax_ok = bool(VAT_RULES[cc].fullmatch(body))
    return {"task_id": wf, "status": "valid", "country": cc, "normalized": v, "syntax_ok": syntax_ok}


def _r_rxnorm_unii(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    raw = f["codes"]
    if not _ok_str(raw):
        return _err(wf)
    toks = [t.strip().upper() for t in raw.split(",") if t.strip()]
    if not toks:
        return _err(wf)
    unii_c = rxcui_c = bad_c = 0
    for t in toks:
        if UNII_RE.fullmatch(t) and any("A" <= ch <= "Z" for ch in t):
            unii_c += 1
        elif RXCUI_RE.fullmatch(t):
            rxcui_c += 1
        else:
            bad_c += 1
    return {"task_id": wf, "status": "valid", "unii_count": unii_c, "rxcui_count": rxcui_c, "invalid_count": bad_c}


def _r_snomed(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    raw = f["sctid"]
    if not _ok_str(raw):
        return _err(wf)
    s = raw.strip()
    if not re.fullmatch(r"[0-9]{6,18}", s):
        return _err(wf)
    part = s[-3:-1]
    return {"task_id": wf, "status": "valid", "partition": part, "verhoeff_ok": _verhoeff_ok(s), "length": len(s)}


def _r_sam_id(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    raw = f["entity_id"]
    if not _ok_str(raw):
        return _err(wf)
    s = raw.strip().upper().replace("-", "")
    if UEI_RE.fullmatch(s):
        kind = "UEI"
    elif DUNS_RE.fullmatch(s):
        kind = "DUNS"
    elif CAGE_RE.fullmatch(s):
        kind = "CAGE"
    else:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "id_type": kind, "normalized": s, "length": len(s)}


def _r_sepa_cid(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    raw = f["creditor_id"]
    if not _ok_str(raw):
        return _err(wf)
    s = raw.strip().replace(" ", "").upper()
    m = SEPA_RE.fullmatch(s)
    if not m:
        return _err(wf)
    cc, chk, bcode, nat = m.groups()
    rearr = nat + cc + chk
    num_str = "".join(str(ord(ch) - 55) if "A" <= ch <= "Z" else ch for ch in rearr)
    mod97_ok = int(num_str) % 97 == 1
    return {"task_id": wf, "status": "valid", "country": cc, "business_code": bcode, "mod97_ok": mod97_ok}


def _r_sql_session(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tbl, tmin = f["table_name"], f["timeout_min"]
    if not _ok_str(tbl) or not IDENT_RE.fullmatch(tbl.strip()) or type(tmin) is not int or tmin <= 0:
        return _err(wf)
    sql = f"SELECT user_id, SUM(gap_flag) OVER (PARTITION BY user_id ORDER BY event_ts) AS session_id FROM {tbl.strip()}"
    return {"task_id": wf, "status": "valid", "timeout_sec": tmin * 60, "window_fn": "SUM_OVER", "sql_preview": sql}


def _r_sql_scd2(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tbl, kcol = f["target_table"], f["key_col"]
    if not _ok_str(tbl) or not _ok_str(kcol) or not IDENT_RE.fullmatch(tbl.strip()) or not IDENT_RE.fullmatch(kcol.strip()):
        return _err(wf)
    return {"task_id": wf, "status": "valid", "target": tbl.strip(), "key_col": kcol.strip(), "op": "MERGE_SCD2"}


def _r_sql_ledger(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tbl, acol = f["table_name"], f["amount_col"]
    if not _ok_str(tbl) or not _ok_str(acol) or not IDENT_RE.fullmatch(tbl.strip()) or not IDENT_RE.fullmatch(acol.strip()):
        return _err(wf)
    return {"task_id": wf, "status": "valid", "table": tbl.strip(), "amount_col": acol.strip(), "frame": "UNBOUNDED_PRECEDING"}


def _r_sql_cohort(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tbl, ucol = f["events_table"], f["user_col"]
    if not _ok_str(tbl) or not _ok_str(ucol) or not IDENT_RE.fullmatch(tbl.strip()) or not IDENT_RE.fullmatch(ucol.strip()):
        return _err(wf)
    return {"task_id": wf, "status": "valid", "events_table": tbl.strip(), "user_col": ucol.strip(), "grain": "month"}


def _r_sql_rolling(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tbl, mcol = f["table_name"], f["metric_col"]
    if not _ok_str(tbl) or not _ok_str(mcol) or not IDENT_RE.fullmatch(tbl.strip()) or not IDENT_RE.fullmatch(mcol.strip()):
        return _err(wf)
    return {"task_id": wf, "status": "valid", "table": tbl.strip(), "metric_col": mcol.strip(), "window_days": 7}


def _r_sql_topn(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tbl, n = f["table_name"], f["top_n"]
    if not _ok_str(tbl) or not IDENT_RE.fullmatch(tbl.strip()) or type(n) is not int or n <= 0:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "table": tbl.strip(), "top_n": n, "tie_funcs": 3}


def _r_sql_unpivot(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tbl, cols = f["table_name"], f["cols_csv"]
    if not _ok_str(tbl) or not _ok_str(cols) or not IDENT_RE.fullmatch(tbl.strip()):
        return _err(wf)
    clist = [c.strip() for c in cols.split(",") if c.strip()]
    if not clist or not all(IDENT_RE.fullmatch(c) for c in clist):
        return _err(wf)
    return {"task_id": wf, "status": "valid", "table": tbl.strip(), "col_count": len(clist), "cols_norm": ",".join(sorted(clist))}


def _r_sql_pct(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tbl, vcol = f["table_name"], f["value_col"]
    if not _ok_str(tbl) or not _ok_str(vcol) or not IDENT_RE.fullmatch(tbl.strip()) or not IDENT_RE.fullmatch(vcol.strip()):
        return _err(wf)
    return {"task_id": wf, "status": "valid", "table": tbl.strip(), "value_col": vcol.strip(), "quantiles": "0.50,0.95"}


def _r_sql_funnel(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tbl, steps = f["table_name"], f["steps_csv"]
    if not _ok_str(tbl) or not _ok_str(steps) or not IDENT_RE.fullmatch(tbl.strip()):
        return _err(wf)
    slist = [x.strip() for x in steps.split(",") if x.strip()]
    if len(slist) < 2:
        return _err(wf)
    return {"task_id": wf, "status": "valid", "table": tbl.strip(), "step_count": len(slist), "first_step": slist[0]}


def _r_sql_rollup(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tbl, dims = f["table_name"], f["dims_csv"]
    if not _ok_str(tbl) or not _ok_str(dims) or not IDENT_RE.fullmatch(tbl.strip()):
        return _err(wf)
    dlist = [x.strip() for x in dims.split(",") if x.strip()]
    if not dlist or not all(IDENT_RE.fullmatch(d) for d in dlist):
        return _err(wf)
    return {"task_id": wf, "status": "valid", "table": tbl.strip(), "dim_count": len(dlist), "grouping_levels": len(dlist) + 1}


def _r_sql_reconcile(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lt, rt = f["left_table"], f["right_table"]
    if not _ok_str(lt) or not _ok_str(rt) or not IDENT_RE.fullmatch(lt.strip()) or not IDENT_RE.fullmatch(rt.strip()):
        return _err(wf)
    return {"task_id": wf, "status": "valid", "left": lt.strip(), "right": rt.strip(), "join_type": "FULL_OUTER"}


def _r_sql_json(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tbl, jcol = f["table_name"], f["json_col"]
    if not _ok_str(tbl) or not _ok_str(jcol) or not IDENT_RE.fullmatch(tbl.strip()) or not IDENT_RE.fullmatch(jcol.strip()):
        return _err(wf)
    return {"task_id": wf, "status": "valid", "table": tbl.strip(), "json_col": jcol.strip(), "op": "UNNEST_JSON"}


def _r_sql_tags(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tbl, tcol = f["table_name"], f["tag_col"]
    if not _ok_str(tbl) or not _ok_str(tcol) or not IDENT_RE.fullmatch(tbl.strip()) or not IDENT_RE.fullmatch(tcol.strip()):
        return _err(wf)
    return {"task_id": wf, "status": "valid", "table": tbl.strip(), "tag_col": tcol.strip(), "dedupe": True}


def _r_fifo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    raw, sold = f["receipts_csv"], f["sold_qty"]
    if not _ok_str(raw) or type(sold) is not int or sold < 0:
        return _err(wf)
    layers: list[tuple[int, int]] = []
    for part in raw.split("|"):
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            return _err(wf)
        qs, cs = part.split(":", 1)
        if not re.fullmatch(r"[0-9]+", qs.strip()) or not re.fullmatch(r"[0-9]+", cs.strip()):
            return _err(wf)
        layers.append((int(qs.strip()), int(cs.strip())))
    if not layers:
        return _err(wf)
    avail = sum(q for q, _ in layers)
    if sold > avail:
        return _err(wf)
    rem = sold
    cogs = 0
    for q, cost in layers:
        take = min(q, rem)
        cogs += take * cost
        rem -= take
        if rem == 0:
            break
    end_val = sum(q * c for q, c in layers) - cogs
    return {"task_id": wf, "status": "valid", "cogs_cents": cogs, "ending_qty": avail - sold, "ending_value_cents": end_val}


REQUIRED: dict[str, list[str]] = {
    "std-icao-iata-airport-airline": ["code"],
    "std-eu-vat-syntax-checksum": ["vat_id"],
    "std-rxnorm-unii-fda-check": ["codes"],
    "std-snomed-ct-verhoeff-check": ["sctid"],
    "std-sam-uei-duns-cage-parse": ["entity_id"],
    "std-sepa-creditor-id-check": ["creditor_id"],
    "std-sql-sessionization-timeout": ["table_name", "timeout_min"],
    "std-sql-scd-type2-merge": ["target_table", "key_col"],
    "std-sql-running-balance-ledger": ["table_name", "amount_col"],
    "std-sql-cohort-retention-matrix": ["events_table", "user_col"],
    "std-sql-rolling-7d-range-frame": ["table_name", "metric_col"],
    "std-sql-top-n-per-group-ties": ["table_name", "top_n"],
    "std-sql-unpivot-cross-join": ["table_name", "cols_csv"],
    "std-sql-median-percentile-cont": ["table_name", "value_col"],
    "std-sql-funnel-ordered-steps": ["table_name", "steps_csv"],
    "std-sql-grouping-sets-rollup": ["table_name", "dims_csv"],
    "std-sql-full-outer-reconcile": ["left_table", "right_table"],
    "std-sql-json-extract-unnest": ["table_name", "json_col"],
    "std-sql-regex-split-normalize": ["table_name", "tag_col"],
    "std-sql-fifo-inventory-layers": ["receipts_csv", "sold_qty"],
}

HANDLERS = {
    "std-icao-iata-airport-airline": _r_iata_icao,
    "std-eu-vat-syntax-checksum": _r_eu_vat,
    "std-rxnorm-unii-fda-check": _r_rxnorm_unii,
    "std-snomed-ct-verhoeff-check": _r_snomed,
    "std-sam-uei-duns-cage-parse": _r_sam_id,
    "std-sepa-creditor-id-check": _r_sepa_cid,
    "std-sql-sessionization-timeout": _r_sql_session,
    "std-sql-scd-type2-merge": _r_sql_scd2,
    "std-sql-running-balance-ledger": _r_sql_ledger,
    "std-sql-cohort-retention-matrix": _r_sql_cohort,
    "std-sql-rolling-7d-range-frame": _r_sql_rolling,
    "std-sql-top-n-per-group-ties": _r_sql_topn,
    "std-sql-unpivot-cross-join": _r_sql_unpivot,
    "std-sql-median-percentile-cont": _r_sql_pct,
    "std-sql-funnel-ordered-steps": _r_sql_funnel,
    "std-sql-grouping-sets-rollup": _r_sql_rollup,
    "std-sql-full-outer-reconcile": _r_sql_reconcile,
    "std-sql-json-extract-unnest": _r_sql_json,
    "std-sql-regex-split-normalize": _r_sql_tags,
    "std-sql-fifo-inventory-layers": _r_fifo,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _err(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _err(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None]
    if missing:
        return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}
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
    out = render_payload(obj)
    print(json.dumps(out, separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
