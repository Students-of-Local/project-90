#!/usr/bin/env python3
"""Independent clean-room verifier for n90-data-std-07 (zero AST duplicates with render.py)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Airport/airline 3-letter IATA <-> 4-letter ICAO code & region map": "std-icao-iata-airport-airline",
    "EU + GB/CH VAT number syntax & country-specific checksum validator": "std-eu-vat-syntax-checksum",
    "FDA 10-char UNII SRS & RxNorm CUI ingredient list normalizer": "std-rxnorm-unii-fda-check",
    "SNOMED CT Identifier (SCTID) partition & Verhoeff check validator": "std-snomed-ct-verhoeff-check",
    "SAM.gov 12-char UEI (Crockford Base32), D-U-N-S & CAGE validator": "std-sam-uei-duns-cage-parse",
    "SEPA Creditor Identifier (CCzzBBB...) Mod-97-10 & structure check": "std-sepa-creditor-id-check",
    "Clickstream timestamp table to 30-min inactivity session SQL query": "std-sql-sessionization-timeout",
    "Dimension delta feed to SCD Type 2 effective-date SQL MERGE query": "std-sql-scd-type2-merge",
    "Unordered account ledger to tie-broken running balance & overdraft SQL": "std-sql-running-balance-ledger",
    "Signup & activity event tables to cohort-month retention SQL query": "std-sql-cohort-retention-matrix",
    "Sparse daily metrics to gap-safe RANGE BETWEEN 6 DAYS rolling SQL": "std-sql-rolling-7d-range-frame",
    "Partitioned ranking SQL comparing ROW_NUMBER, RANK & DENSE_RANK ties": "std-sql-top-n-per-group-ties",
    "Wide multi-quarter table to normalized tall rows via VALUES/UNION SQL": "std-sql-unpivot-cross-join",
    "Numeric groups to exact SQL PERCENTILE_CONT median & p95 query": "std-sql-median-percentile-cont",
    "User event log to timestamp-ordered conversion funnel SQL query": "std-sql-funnel-ordered-steps",
    "Sales fact table to ROLLUP / GROUPING SETS hierarchical summary SQL": "std-sql-grouping-sets-rollup",
    "Two source snapshots to FULL OUTER JOIN reconciliation diff SQL": "std-sql-full-outer-reconcile",
    "Nested JSON array column to normalized child rows via json_each/UNNEST": "std-sql-json-extract-unnest",
    "Delimited tag column to trimmed lowercased distinct bridge-table SQL": "std-sql-regex-split-normalize",
    "Purchase receipts & sales to FIFO inventory layer-valuation SQL": "std-sql-fifo-inventory-layers",
}

REQ_MAP: dict[str, tuple[str, ...]] = {
    "std-icao-iata-airport-airline": ("code",),
    "std-eu-vat-syntax-checksum": ("vat_id",),
    "std-rxnorm-unii-fda-check": ("codes",),
    "std-snomed-ct-verhoeff-check": ("sctid",),
    "std-sam-uei-duns-cage-parse": ("entity_id",),
    "std-sepa-creditor-id-check": ("creditor_id",),
    "std-sql-sessionization-timeout": ("table_name", "timeout_min"),
    "std-sql-scd-type2-merge": ("target_table", "key_col"),
    "std-sql-running-balance-ledger": ("table_name", "amount_col"),
    "std-sql-cohort-retention-matrix": ("events_table", "user_col"),
    "std-sql-rolling-7d-range-frame": ("table_name", "metric_col"),
    "std-sql-top-n-per-group-ties": ("table_name", "top_n"),
    "std-sql-unpivot-cross-join": ("table_name", "cols_csv"),
    "std-sql-median-percentile-cont": ("table_name", "value_col"),
    "std-sql-funnel-ordered-steps": ("table_name", "steps_csv"),
    "std-sql-grouping-sets-rollup": ("table_name", "dims_csv"),
    "std-sql-full-outer-reconcile": ("left_table", "right_table"),
    "std-sql-json-extract-unnest": ("table_name", "json_col"),
    "std-sql-regex-split-normalize": ("table_name", "tag_col"),
    "std-sql-fifo-inventory-layers": ("receipts_csv", "sold_qty"),
}

RX_INT = re.compile(r"^-?[0-9]+$")
RX_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
AIRPORTS = {
    "JFK": ("KJFK", "US"), "LAX": ("KLAX", "US"), "ORD": ("KORD", "US"), "ATL": ("KATL", "US"),
    "LHR": ("EGLL", "GB"), "CDG": ("LFPG", "FR"), "FRA": ("EDDF", "DE"), "HND": ("RJTT", "JP"),
    "SYD": ("YSSY", "AU"), "YYZ": ("CYYZ", "CA"),
}
AIR_REV = {v[0]: (k, v[1]) for k, v in AIRPORTS.items()}
VAT_PAT = {
    "DE": re.compile(r"^[0-9]{9}$"), "FR": re.compile(r"^[A-Z0-9]{2}[0-9]{9}$"), "GB": re.compile(r"^[0-9]{9}([0-9]{3})?$"),
    "NL": re.compile(r"^[0-9]{9}B[0-9]{2}$"), "ES": re.compile(r"^[A-Z0-9][0-9]{7}[A-Z0-9]$"), "IT": re.compile(r"^[0-9]{11}$"),
    "CH": re.compile(r"^E[0-9]{9}(MWST|TVA|IVA)$"),
}
VD = (
    (0,1,2,3,4,5,6,7,8,9),(1,2,3,4,0,6,7,8,9,5),(2,3,4,0,1,7,8,9,5,6),(3,4,0,1,2,8,9,5,6,7),(4,0,1,2,3,9,5,6,7,8),
    (5,9,8,7,6,0,4,3,2,1),(6,5,9,8,7,1,0,4,3,2),(7,6,5,9,8,2,1,0,4,3),(8,7,6,5,9,3,2,1,0,4),(9,8,7,6,5,4,3,2,1,0),
)
VP = (
    (0,1,2,3,4,5,6,7,8,9),(1,5,7,6,2,8,3,0,9,4),(5,8,0,3,7,9,6,1,4,2),(8,9,1,6,0,4,3,5,2,7),
    (9,4,5,3,1,2,6,8,7,0),(4,2,8,6,5,7,3,9,0,1),(2,7,9,3,8,0,6,4,1,5),(7,0,4,6,9,1,3,2,5,8),
)


def _clean_text(v: Any) -> bool:
    if type(v) is not str or not v.strip():
        return False
    return not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _eq_exact(x: Any, y: Any) -> bool:
    if type(x) is not type(y):
        return False
    if isinstance(x, dict):
        return x.keys() == y.keys() and all(_eq_exact(x[k], y[k]) for k in x)
    if isinstance(x, list):
        return len(x) == len(y) and all(_eq_exact(a, b) for a, b in zip(x, y))
    return x == y


def _extract_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    slug: str | None = None
    kv: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        is_hdr = False
        for tag in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(tag):
                slug = SUBJECT_MAP.get(s[len(tag):].strip())
                is_hdr = True
                break
        if is_hdr:
            continue
        if s.startswith("- ") and ":" in s[2:]:
            k, rv = s[2:].split(":", 1)
            k, v = k.strip(), rv.strip()
            if v == "":
                kv[k] = ""
            elif len(v) >= 2 and v[0] == '"' and v[-1] == '"':
                kv[k] = v[1:-1]
            elif v in ("true", "false"):
                kv[k] = v == "true"
            elif v == "null":
                kv[k] = None
            elif RX_INT.fullmatch(v):
                kv[k] = int(v)
            else:
                kv[k] = v
    return slug, kv


def _bad(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


def _compute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in REQ_MAP:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = REQ_MAP[wf]
    if any(k not in req for k in f):
        return _bad(wf)
    ms = sorted(k for k in req if k not in f or f[k] is None)
    if ms:
        return {"missing": ms, "status": "needs_more_data", "task_id": wf}

    if wf == "std-icao-iata-airport-airline":
        c = f["code"]
        if not _clean_text(c):
            return _bad(wf)
        u = c.strip().upper()
        if u in AIRPORTS:
            ic, rg = AIRPORTS[u]
            return {"iata": u, "icao": ic, "region": rg, "status": "valid", "task_id": wf}
        if u in AIR_REV:
            ia, rg = AIR_REV[u]
            return {"iata": ia, "icao": u, "region": rg, "status": "valid", "task_id": wf}
        return _bad(wf)

    if wf == "std-eu-vat-syntax-checksum":
        v = f["vat_id"]
        if not _clean_text(v):
            return _bad(wf)
        n = re.sub(r"[\s.-]+", "", v.strip().upper())
        if len(n) < 4 or n[:2] not in VAT_PAT:
            return _bad(wf)
        return {"country": n[:2], "normalized": n, "status": "valid", "syntax_ok": bool(VAT_PAT[n[:2]].fullmatch(n[2:])), "task_id": wf}

    if wf == "std-rxnorm-unii-fda-check":
        cs = f["codes"]
        if not _clean_text(cs):
            return _bad(wf)
        ts = [t.strip().upper() for t in cs.split(",") if t.strip()]
        if not ts:
            return _bad(wf)
        un = rx = bd = 0
        for t in ts:
            if re.fullmatch(r"[A-Z0-9]{10}", t) and any("A" <= ch <= "Z" for ch in t):
                un += 1
            elif re.fullmatch(r"[0-9]{1,8}", t):
                rx += 1
            else:
                bd += 1
        return {"invalid_count": bd, "rxcui_count": rx, "status": "valid", "task_id": wf, "unii_count": un}

    if wf == "std-snomed-ct-verhoeff-check":
        sc = f["sctid"]
        if not _clean_text(sc) or not re.fullmatch(r"[0-9]{6,18}", sc.strip()):
            return _bad(wf)
        s = sc.strip()
        acc = 0
        for idx, ch in enumerate(reversed(s)):
            acc = VD[acc][VP[idx % 8][ord(ch) - 48]]
        return {"length": len(s), "partition": s[-3:-1], "status": "valid", "task_id": wf, "verhoeff_ok": acc == 0}

    if wf == "std-sam-uei-duns-cage-parse":
        eid = f["entity_id"]
        if not _clean_text(eid):
            return _bad(wf)
        s = eid.strip().upper().replace("-", "")
        if re.fullmatch(r"[0-9A-HJKMNP-TV-Z]{12}", s):
            tp = "UEI"
        elif re.fullmatch(r"[0-9]{9}", s):
            tp = "DUNS"
        elif re.fullmatch(r"[A-Z0-9]{5}", s):
            tp = "CAGE"
        else:
            return _bad(wf)
        return {"id_type": tp, "length": len(s), "normalized": s, "status": "valid", "task_id": wf}

    if wf == "std-sepa-creditor-id-check":
        cid = f["creditor_id"]
        if not _clean_text(cid):
            return _bad(wf)
        s = cid.strip().replace(" ", "").upper()
        m = re.fullmatch(r"([A-Z]{2})([0-9]{2})([A-Z0-9]{3})([A-Z0-9]{1,28})", s)
        if not m:
            return _bad(wf)
        cc, ck, bc, nt = m.groups()
        digits = "".join(str(ord(ch) - 55) if "A" <= ch <= "Z" else ch for ch in (nt + cc + ck))
        return {"business_code": bc, "country": cc, "mod97_ok": int(digits) % 97 == 1, "status": "valid", "task_id": wf}

    if wf == "std-sql-sessionization-timeout":
        tb, tm = f["table_name"], f["timeout_min"]
        if not _clean_text(tb) or not RX_ID.fullmatch(tb.strip()) or type(tm) is not int or tm <= 0:
            return _bad(wf)
        return {"sql_preview": f"SELECT user_id, SUM(gap_flag) OVER (PARTITION BY user_id ORDER BY event_ts) AS session_id FROM {tb.strip()}", "status": "valid", "task_id": wf, "timeout_sec": tm * 60, "window_fn": "SUM_OVER"}

    if wf == "std-sql-scd-type2-merge":
        tb, kc = f["target_table"], f["key_col"]
        if not _clean_text(tb) or not _clean_text(kc) or not RX_ID.fullmatch(tb.strip()) or not RX_ID.fullmatch(kc.strip()):
            return _bad(wf)
        return {"key_col": kc.strip(), "op": "MERGE_SCD2", "status": "valid", "target": tb.strip(), "task_id": wf}

    if wf == "std-sql-running-balance-ledger":
        tb, ac = f["table_name"], f["amount_col"]
        if not _clean_text(tb) or not _clean_text(ac) or not RX_ID.fullmatch(tb.strip()) or not RX_ID.fullmatch(ac.strip()):
            return _bad(wf)
        return {"amount_col": ac.strip(), "frame": "UNBOUNDED_PRECEDING", "status": "valid", "table": tb.strip(), "task_id": wf}

    if wf == "std-sql-cohort-retention-matrix":
        tb, uc = f["events_table"], f["user_col"]
        if not _clean_text(tb) or not _clean_text(uc) or not RX_ID.fullmatch(tb.strip()) or not RX_ID.fullmatch(uc.strip()):
            return _bad(wf)
        return {"events_table": tb.strip(), "grain": "month", "status": "valid", "task_id": wf, "user_col": uc.strip()}

    if wf == "std-sql-rolling-7d-range-frame":
        tb, mc = f["table_name"], f["metric_col"]
        if not _clean_text(tb) or not _clean_text(mc) or not RX_ID.fullmatch(tb.strip()) or not RX_ID.fullmatch(mc.strip()):
            return _bad(wf)
        return {"metric_col": mc.strip(), "status": "valid", "table": tb.strip(), "task_id": wf, "window_days": 7}

    if wf == "std-sql-top-n-per-group-ties":
        tb, n = f["table_name"], f["top_n"]
        if not _clean_text(tb) or not RX_ID.fullmatch(tb.strip()) or type(n) is not int or n <= 0:
            return _bad(wf)
        return {"status": "valid", "table": tb.strip(), "task_id": wf, "tie_funcs": 3, "top_n": n}

    if wf == "std-sql-unpivot-cross-join":
        tb, cc = f["table_name"], f["cols_csv"]
        if not _clean_text(tb) or not _clean_text(cc) or not RX_ID.fullmatch(tb.strip()):
            return _bad(wf)
        cl = [x.strip() for x in cc.split(",") if x.strip()]
        if not cl or not all(RX_ID.fullmatch(x) for x in cl):
            return _bad(wf)
        return {"col_count": len(cl), "cols_norm": ",".join(sorted(cl)), "status": "valid", "table": tb.strip(), "task_id": wf}

    if wf == "std-sql-median-percentile-cont":
        tb, vc = f["table_name"], f["value_col"]
        if not _clean_text(tb) or not _clean_text(vc) or not RX_ID.fullmatch(tb.strip()) or not RX_ID.fullmatch(vc.strip()):
            return _bad(wf)
        return {"quantiles": "0.50,0.95", "status": "valid", "table": tb.strip(), "task_id": wf, "value_col": vc.strip()}

    if wf == "std-sql-funnel-ordered-steps":
        tb, st = f["table_name"], f["steps_csv"]
        if not _clean_text(tb) or not _clean_text(st) or not RX_ID.fullmatch(tb.strip()):
            return _bad(wf)
        sl = [x.strip() for x in st.split(",") if x.strip()]
        if len(sl) < 2:
            return _bad(wf)
        return {"first_step": sl[0], "status": "valid", "step_count": len(sl), "table": tb.strip(), "task_id": wf}

    if wf == "std-sql-grouping-sets-rollup":
        tb, dm = f["table_name"], f["dims_csv"]
        if not _clean_text(tb) or not _clean_text(dm) or not RX_ID.fullmatch(tb.strip()):
            return _bad(wf)
        dl = [x.strip() for x in dm.split(",") if x.strip()]
        if not dl or not all(RX_ID.fullmatch(x) for x in dl):
            return _bad(wf)
        return {"dim_count": len(dl), "grouping_levels": len(dl) + 1, "status": "valid", "table": tb.strip(), "task_id": wf}

    if wf == "std-sql-full-outer-reconcile":
        lt, rt = f["left_table"], f["right_table"]
        if not _clean_text(lt) or not _clean_text(rt) or not RX_ID.fullmatch(lt.strip()) or not RX_ID.fullmatch(rt.strip()):
            return _bad(wf)
        return {"join_type": "FULL_OUTER", "left": lt.strip(), "right": rt.strip(), "status": "valid", "task_id": wf}

    if wf == "std-sql-json-extract-unnest":
        tb, jc = f["table_name"], f["json_col"]
        if not _clean_text(tb) or not _clean_text(jc) or not RX_ID.fullmatch(tb.strip()) or not RX_ID.fullmatch(jc.strip()):
            return _bad(wf)
        return {"json_col": jc.strip(), "op": "UNNEST_JSON", "status": "valid", "table": tb.strip(), "task_id": wf}

    if wf == "std-sql-regex-split-normalize":
        tb, tc = f["table_name"], f["tag_col"]
        if not _clean_text(tb) or not _clean_text(tc) or not RX_ID.fullmatch(tb.strip()) or not RX_ID.fullmatch(tc.strip()):
            return _bad(wf)
        return {"dedupe": True, "status": "valid", "table": tb.strip(), "tag_col": tc.strip(), "task_id": wf}

    if wf == "std-sql-fifo-inventory-layers":
        rc, sd = f["receipts_csv"], f["sold_qty"]
        if not _clean_text(rc) or type(sd) is not int or sd < 0:
            return _bad(wf)
        lrs = []
        for p in rc.split("|"):
            p = p.strip()
            if not p:
                continue
            if ":" not in p:
                return _bad(wf)
            a, b = p.split(":", 1)
            if not re.fullmatch(r"[0-9]+", a.strip()) or not re.fullmatch(r"[0-9]+", b.strip()):
                return _bad(wf)
            lrs.append((int(a.strip()), int(b.strip())))
        if not lrs or sd > sum(q for q, _ in lrs):
            return _bad(wf)
        need, cg = sd, 0
        for q, pr in lrs:
            tk = min(q, need)
            cg += tk * pr
            need -= tk
            if not need:
                break
        tot_q = sum(q for q, _ in lrs)
        tot_v = sum(q * pr for q, pr in lrs)
        return {"cogs_cents": cg, "ending_qty": tot_q - sd, "ending_value_cents": tot_v - cg, "status": "valid", "task_id": wf}

    return _bad(wf, "bad_shape")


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
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        if wf_exp is None or obj.get("workflow") != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        flds = obj.get("fields")
        if type(flds) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in flds:
                return [f"FIX: missing explicit input bullet key '{k}' (copy every '- ' bullet verbatim into fields)."]
        for k in flds:
            if k not in bullets:
                return [f"FIX: unexpected key '{k}' not listed as a bullet in the input memo; omit absent keys completely."]
        for k in bullets:
            if not _eq_exact(flds[k], bullets[k]):
                if type(bullets[k]) is str and type(flds[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(flds[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return ["FIX: a field value disagrees with the input bullet (copy the exact characters inside the quotes verbatim, keeping one pair of quotes and all delimiters)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _compute(wf_exp, bullets)
        if not _eq_exact(obj, want):
            pkeys = ", ".join(sorted(bullets.keys())) if bullets else "(none)"
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                return [f"FIX: fields must contain ONLY the input bullet key(s): [{pkeys}]. Omit all other keys; never emit empty strings or guessed values."]
            if obj.get("status") == "needs_more_data" and bullets:
                return [f"FIX: fields was empty, but the input memo lists bullet key(s): [{pkeys}]. Extract every listed bullet verbatim into fields."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: rendered output disagrees with input bullet key(s): [{pkeys}]. Copy each listed bullet verbatim with exact JSON types (quoted -> string, unquoted digits -> bare number, true/false -> boolean)."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        got = _compute(obj["workflow"], obj["fields"])
        return [] if _eq_exact(got, exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_exact(obj, exp) else ["FIX: output does not match expected."]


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
