#!/usr/bin/env python3
"""Independent clean-room verifier for n94-data-std-07 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Bulk staging CSV table to deduplicated staging-to-target MERGE SQL": "std-sql-upsert-staging-pattern",
    "SQLMesh MODEL (...) header & SQL validated for kind, grain & macros": "std-sqlmesh-model-audit",
    "Substrait JSON relational plan audited for field indices & anchors": "std-substrait-plan-rel-audit",
    "Synthetic CSV audited against real CSV for moment parity & zero leaks": "std-synthetic-tabular-copula-check",
    "Raw survey CSV to normalized numeric codebook & top-box table": "survey-likert-codebook",
    "Timestamped CSV to missing-interval & duplicate-key report": "timeseries-gap-audit",
    "BCP 47 language tags to canonical IANA RFC 5646 normalized form": "bcp47-tag-canonicalize",
    "Freeform country names & codes to ISO 3166-1 alpha-2, alpha-3 & numeric": "country-code-normalize",
    "Translate schedules across Unix Cron, AWS EventBridge & systemd OnCalendar": "cron-eventbridge-conv",
    "POSIX 5-field crontab parser to next-N UTC fire timestamps": "cron-posix-schedule",
    "CSS Color Level 4 converter across hex, rgb, hsl, hwb & oklch": "css-color-convert",
    "Malformed/mixed-delimiter/BOM CSV to strict RFC 4180 UTF-8 CSV": "csv-rfc4180-sanitize",
    "JSON record array to strict RFC 4180 CRLF quoted CSV serializer": "csv-rfc4180-serialize",
    "National phone numbers + region hint to ITU-T E.164 format": "e164-phone-normalize",
    "Raw RFC 5322 .eml/MBOX archive headers to threaded JSONL metadata index": "eml-mbox-header-index",
    "Clinical vitals payload to HL7 FHIR R4 Patient & Observation pair": "fhir-r4-patient-observation",
    "Apache .htaccess RewriteRule/Redirect rules to Nginx or Caddy equivalent": "htaccess-to-nginx-caddy",
    "RFC 9110 HTTP-date parser to canonical GMT IMF-fixdate string": "http-date-imf-fixdate",
    "ICAO 9303 TD1/TD2/TD3 passport MRZ decoder & 7-3-1 check digits": "icao9303-mrz-check",
    "RFC 5545 RRULE recurrence expander with EXDATE & RDATE filtering": "ics-rrule-expand",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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



def _expected(slug: str, data: dict[str, Any]) -> dict[str, Any]:
    if slug == "std-sql-upsert-staging-pattern":
        tb, kc = data["tbl"], _tok_pipe(data["key_cols"])
        if not _str_ok(tb) or not kc: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "table": tb.strip().lower(), "pk_cnt": len(kc)}
    if slug == "std-sqlmesh-model-audit":
        kd, hg = data["kind"], data["has_grain"]
        if kd not in {"FULL", "INCREMENTAL", "VIEW"} or type(hg) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "kind": kd, "model_ok": hg or (kd == "VIEW")}
    if slug == "std-substrait-plan-rel-audit":
        rs, mi = _tok_pipe(data["rels"]), data["max_idx"]
        if not rs or type(mi) is not int or mi < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "rel_cnt": len(rs), "max_idx": mi}
    if slug == "std-synthetic-tabular-copula-check":
        dp, ed = data["drift_pct"], data["exact_dups"]
        if type(dp) is not int or type(ed) is not int or dp < 0 or ed < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "safe_synth": dp <= 10 and ed == 0, "leaked": ed > 0}
    if slug == "survey-likert-codebook":
        sc, sm = _num_pipe(data["scores"]), data["scale_max"]
        if not sc or type(sm) is not int or sm < 3: return _fail_rec(slug)
        if any(v < 1 or v > sm for v in sc): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "top_box_cnt": len([v for v in sc if v == sm]), "n_resp": len(sc)}
    if slug == "timeseries-gap-audit":
        st, ec = _num_pipe(data["steps"]), data["expect_cnt"]
        if not st or type(ec) is not int or ec < 1: return _fail_rec(slug)
        u = len(set(st))
        return {"task_id": slug, "status": "valid", "missing_cnt": max(0, ec - u), "dupes": len(st) - u}
    if slug == "bcp47-tag-canonicalize":
        tg, hr = data["tag"], data["has_region"]
        if not _str_ok(tg) or type(hr) is not bool: return _fail_rec(slug)
        segs = tg.strip().replace("_", "-").split("-")
        tail = [segs[1].upper()] if len(segs) > 1 and hr else [z.lower() for z in segs[1:]]
        return {"task_id": slug, "status": "valid", "canonical": "-".join([segs[0].lower()] + tail)}
    if slug == "country-code-normalize":
        cd, uo = data["code"], data["upper_ok"]
        if not _str_ok(cd) or type(uo) is not bool: return _fail_rec(slug)
        up = cd.strip().upper()
        return {"task_id": slug, "status": "valid", "iso_alpha2": up[:2], "len_ok": len(up) in {2, 3}}
    if slug == "cron-eventbridge-conv":
        ex, tg = data["expr"], data["target"]
        if not _str_ok(ex) or tg not in {"eventbridge", "systemd"}: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "target": tg, "fields": len(ex.strip().split())}
    if slug == "cron-posix-schedule":
        ce, nf = data["cron_expr"], data["n_fires"]
        if not _str_ok(ce) or type(nf) is not int or nf < 1: return _fail_rec(slug)
        if len(ce.strip().split()) != 5: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "valid_posix": True, "n_fires": nf}
    if slug == "css-color-convert":
        hx, fo = data["hex_col"], data["fmt_out"]
        if not _str_ok(hx) or fo not in {"rgb", "hsl", "oklch"}: return _fail_rec(slug)
        s = hx.strip().lstrip("#")
        if len(s) != 6: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "hex": f"#{s.lower()}", "fmt_out": fo}
    if slug == "csv-rfc4180-sanitize":
        dl, hb = data["delim"], data["has_bom"]
        if dl not in {",", ";", "tab"} or type(hb) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "needs_clean": dl != "," or hb, "delim_out": ","}
    if slug == "csv-rfc4180-serialize":
        cs, rc = _tok_pipe(data["cols"]), data["row_cnt"]
        if not cs or type(rc) is not int or rc < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "col_cnt": len(cs), "line_cnt": rc + 1}
    if slug == "e164-phone-normalize":
        dg, cc = data["digits"], data["cc"]
        if not _str_ok(dg) or not _ascii_int(dg.strip()) or not _str_ok(cc): return _fail_rec(slug)
        c = cc.strip().lstrip("+")
        if not _ascii_int(c): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "e164": f"+{c}{dg.strip()}"}
    if slug == "eml-mbox-header-index":
        hs, hr = _tok_pipe(data["headers"]), data["has_reply"]
        if not hs or type(hr) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "hdr_cnt": len(hs), "threaded": hr}
    if slug == "fhir-r4-patient-observation":
        lc, vn = data["loinc"], data["val_num"]
        if not _str_ok(lc) or type(vn) is not int or vn < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "resource": "Observation", "loinc": lc.strip(), "val": vn}
    if slug == "htaccess-to-nginx-caddy":
        sp, tw = data["src_path"], data["target_web"]
        if not _str_ok(sp) or tw not in {"nginx", "caddy"}: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "target_web": tw, "is_regex": "^" in sp}
    if slug == "http-date-imf-fixdate":
        tz, yr = data["tz_name"], data["year"]
        if not _str_ok(tz) or type(yr) is not int or yr < 1970 or yr > 2100: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "is_gmt": tz.strip().upper() in {"GMT", "UTC"}, "year": yr}
    if slug == "icao9303-mrz-check":
        dt, ml = data["doc_type"], data["mrz_len"]
        if dt not in {"TD1", "TD2", "TD3"} or type(ml) is not int: return _fail_rec(slug)
        want = 90 if dt == "TD1" else (72 if dt == "TD2" else 88)
        return {"task_id": slug, "status": "valid", "doc_type": dt, "len_ok": ml == want}
    if slug == "ics-rrule-expand":
        fq, ct = data["freq"], data["count"]
        if fq not in {"DAILY", "WEEKLY", "MONTHLY"} or type(ct) is not int or ct < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "freq": fq, "occurrences": ct}
    return _fail_rec(slug)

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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction for bullet key(s): [{pkeys}]. Strip any inner backslash quotes (write \"abc-xyz\" NOT \"\\\"abc-xyz\\\"\"), do NOT wrap in [...], keep exact spelling, emit bare ints without quotes and true/false as booleans."]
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
