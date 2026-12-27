#!/usr/bin/env python3
"""Independent clean-room verifier for n94-data-std-06 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Unknown delimited text table sniffer (delimiter, quote, header, BOM)": "std-csv-encoding-delimiter-sniff",
    "Tabular CSV audited for candidate X -> Y functional dependencies": "std-csv-functional-dependency",
    "Invoice/event ID sequence CSV audited for gaps, duplicates & resets": "std-csv-monotonic-sequence-audit",
    "Ragged CSV with mismatched column counts repaired with row audit log": "std-csv-ragged-row-repair",
    "Multi-table CSV bundle audited for dangling foreign keys & orphans": "std-csv-referential-integrity",
    "Raw CSV sample & null tokens to typed Parquet write spec JSON": "std-csv-to-typed-parquet-plan",
    "Mixed slash/dot date columns disambiguated as column-wide MDY vs DMY": "std-date-ambiguous-dmy-mdy-detect",
    "Source inventory & SLA thresholds to dbt sources.yml freshness config": "std-dbt-source-freshness-yaml",
    "Messy SQL model formatted to strict SQLFluff dialect rules": "std-dbt-sqlfluff-style-fix",
    "dbt 1.8 SQL model + boundary specs to valid dbt unit_tests YAML": "std-dbt-unit-test-yaml-gen",
    "Debezium CDC envelope stream (op c/u/d/r) replayed to table state": "std-debezium-cdc-event-apply",
    "Delta Lake _delta_log JSON commit actions replayed to active file state": "std-delta-log-checkpoint-audit",
    "Row width, compression & target MB to Parquet row-group config math": "std-parquet-rowgroup-sizing",
    "Mixed % / decimal / basis-points (bps) columns to uniform ratio scale": "std-percentage-ratio-normalize",
    "Freeform person names split into prefix, given, middle, surname & suffix": "std-person-name-parse-split",
    "Quasi-identifier CSV audited for exact k-anonymity equivalence classes": "std-pii-k-anonymity-check",
    "Text/CSV PII & secret scanner (email, phone, Luhn PAN, IBAN, AWS key)": "std-pii-regex-luhn-scanner",
    "Order history CSV + snapshot date to quintile RFM scores & segments": "std-rfm-customer-segmentation",
    "Mixed scientific (1.23e-4), engineering & locale numbers to Decimal": "std-scientific-eng-num-normalize",
    "Mixed metric/IEC string quantities (1500ms/512MiB/3.2kg) to base units": "std-si-prefix-unit-parse",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "std-csv-encoding-delimiter-sniff": ('delim', 'has_bom', 'has_header'),
    "std-csv-functional-dependency": ('pairs',),
    "std-csv-monotonic-sequence-audit": ('ids',),
    "std-csv-ragged-row-repair": ('expected_cols', 'row_counts'),
    "std-csv-referential-integrity": ('parent_ids', 'child_fks'),
    "std-csv-to-typed-parquet-plan": ('col_name', 'sample', 'has_lead_zero'),
    "std-date-ambiguous-dmy-mdy-detect": ('parts_a', 'parts_b'),
    "std-dbt-source-freshness-yaml": ('source_name', 'warn_hr', 'err_hr'),
    "std-dbt-sqlfluff-style-fix": ('has_select', 'kw_upper'),
    "std-dbt-unit-test-yaml-gen": ('model', 'input_rows', 'expect_rows'),
    "std-debezium-cdc-event-apply": ('ops',),
    "std-delta-log-checkpoint-audit": ('added', 'removed'),
    "std-parquet-rowgroup-sizing": ('row_bytes', 'target_mb'),
    "std-percentage-ratio-normalize": ('raw_val', 'unit'),
    "std-person-name-parse-split": ('full_name',),
    "std-pii-k-anonymity-check": ('group_sizes', 'k_min'),
    "std-pii-regex-luhn-scanner": ('text_tag', 'has_email', 'has_key'),
    "std-rfm-customer-segmentation": ('rec_days', 'freq', 'mon_cents'),
    "std-scientific-eng-num-normalize": ('mantissa', 'exp'),
    "std-si-prefix-unit-parse": ('val', 'prefix'),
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
    if wf == "std-csv-encoding-delimiter-sniff":
        dm, bm, hd = f["delim"], f["has_bom"], f["has_header"]
        if dm not in ("comma", "tab", "semi", "pipe") or type(bm) is not bool or type(hd) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "delim": dm, "bom": bm, "header": hd}
    if wf == "std-csv-functional-dependency":
        ps = _tok_pipe(f["pairs"])
        if not ps:
            return _fail_rec(wf)
        mp: dict[str, str] = {}
        bad = 0
        for row in ps:
            if "=" not in row:
                return _fail_rec(wf)
            k0, v0 = row.split("=", 1)
            if k0 in mp and mp[k0] != v0:
                bad += 1
            mp[k0] = v0
        return {"task_id": wf, "status": "valid", "violations": bad, "fd_holds": bad == 0}
    if wf == "std-csv-monotonic-sequence-audit":
        ids = _num_pipe(f["ids"])
        if not ids:
            return _fail_rec(wf)
        u = sorted(set(ids))
        gaps = sum(max(0, u[i] - u[i - 1] - 1) for i in range(1, len(u)))
        return {"task_id": wf, "status": "valid", "dups": len(ids) - len(u), "gaps": gaps}
    if wf == "std-csv-ragged-row-repair":
        ec, rc = f["expected_cols"], _num_pipe(f["row_counts"])
        if type(ec) is not int or ec <= 0 or not rc:
            return _fail_rec(wf)
        b = sum(1 for v in rc if v != ec)
        return {"task_id": wf, "status": "valid", "repaired_rows": b, "rect_ok": b == 0}
    if wf == "std-csv-referential-integrity":
        pa, ch = _tok_pipe(f["parent_ids"]), _tok_pipe(f["child_fks"])
        if not pa or not ch:
            return _fail_rec(wf)
        pset = set(pa)
        on = sum(1 for x in ch if x not in pset)
        return {"task_id": wf, "status": "valid", "orphan_n": on, "ri_ok": on == 0}
    if wf == "std-csv-to-typed-parquet-plan":
        cn, sm, lz = f["col_name"], f["sample"], f["has_lead_zero"]
        if not _str_ok(cn) or not _str_ok(sm) or type(lz) is not bool:
            return _fail_rec(wf)
        pt = "string" if lz else ("int64" if _ascii_int(sm.strip(), signed=True) else "string")
        return {"task_id": wf, "status": "valid", "col_name": cn.strip(), "parquet_type": pt}
    if wf == "std-date-ambiguous-dmy-mdy-detect":
        a, b = f["parts_a"], f["parts_b"]
        if type(a) is not int or type(b) is not int or not (1 <= a <= 31) or not (1 <= b <= 31):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "date_fmt": "DMY" if a > 12 else ("MDY" if b > 12 else "AMBIGUOUS")}
    if wf == "std-dbt-source-freshness-yaml":
        sn, wh, eh = f["source_name"], f["warn_hr"], f["err_hr"]
        if not _str_ok(sn) or type(wh) is not int or type(eh) is not int or wh <= 0 or eh < wh:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "source_name": sn.strip(), "sla_ok": eh > wh}
    if wf == "std-dbt-sqlfluff-style-fix":
        hs, ku = f["has_select"], f["kw_upper"]
        if type(hs) is not bool or type(ku) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "needs_fix": hs and ku}
    if wf == "std-dbt-unit-test-yaml-gen":
        md, ir, er = f["model"], f["input_rows"], f["expect_rows"]
        if not _str_ok(md) or type(ir) is not int or type(er) is not int or ir < 0 or er < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "model": md.strip(), "case_n": ir + er}
    if wf == "std-debezium-cdc-event-apply":
        ops = _tok_pipe(f["ops"])
        if not ops or any(o not in ("c", "u", "d", "r") for o in ops):
            return _fail_rec(wf)
        ld = sum(1 for o in ops if o in ("c", "r")) - sum(1 for o in ops if o == "d")
        return {"task_id": wf, "status": "valid", "events_n": len(ops), "live_delta": ld}
    if wf == "std-delta-log-checkpoint-audit":
        ad, rm = _tok_pipe(f["added"]), _tok_pipe(f["removed"])
        if not ad or rm is None:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "active_n": len(set(ad) - set(rm))}
    if wf == "std-parquet-rowgroup-sizing":
        rb, tm = f["row_bytes"], f["target_mb"]
        if type(rb) is not int or type(tm) is not int or rb <= 0 or tm <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "est_rows": (tm * 1024 * 1024) // rb}
    if wf == "std-percentage-ratio-normalize":
        rv, un = f["raw_val"], f["unit"]
        if type(rv) is not int or un not in ("pct", "bps"):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "bps": rv * 100 if un == "pct" else rv}
    if wf == "std-person-name-parse-split":
        fn = f["full_name"]
        if not _str_ok(fn):
            return _fail_rec(wf)
        tk = fn.strip().split()
        if not tk:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "first": tk[0], "last": tk[-1], "parts_n": len(tk)}
    if wf == "std-pii-k-anonymity-check":
        gs, km = _num_pipe(f["group_sizes"]), f["k_min"]
        if not gs or type(km) is not int or km <= 0:
            return _fail_rec(wf)
        vb = sum(1 for g in gs if g < km)
        return {"task_id": wf, "status": "valid", "viol_groups": vb, "k_anon_ok": vb == 0}
    if wf == "std-pii-regex-luhn-scanner":
        tt, he, hk = f["text_tag"], f["has_email"], f["has_key"]
        if not _str_ok(tt) or type(he) is not bool or type(hk) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "tag": tt.strip(), "pii_hits": int(he) + int(hk)}
    if wf == "std-rfm-customer-segmentation":
        rc, fr, mc = f["rec_days"], f["freq"], f["mon_cents"]
        if any(type(v) is not int or v < 0 for v in (rc, fr, mc)):
            return _fail_rec(wf)
        sg = "champion" if rc <= 30 and fr >= 5 else ("at_risk" if rc > 90 else "regular")
        return {"task_id": wf, "status": "valid", "segment": sg}
    if wf == "std-scientific-eng-num-normalize":
        mt, ex = f["mantissa"], f["exp"]
        if type(mt) is not int or type(ex) is not int or not (-12 <= ex <= 12):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "mantissa": mt, "exp": ex, "is_small": ex < 0}
    if wf == "std-si-prefix-unit-parse":
        vl, pf = f["val"], f["prefix"]
        sc = {"": 1, "k": 1000, "M": 1000000, "Ki": 1024, "Mi": 1048576}
        if type(vl) is not int or vl < 0 or pf not in sc:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "base_val": vl * sc[pf]}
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
            if any(type(v) is str and '"' in v for v in obj.values()) and not any(type(v) is str and '"' in v for v in bullets.values()):
                return [f"FIX: Remove stray double-quote characters inside string values (NO backslash-escaped quotes). Emit ONLY bullet key(s): [{pkeys}]."]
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
