#!/usr/bin/env python3
"""Independent clean-room verifier for n92-general-ops-06 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Collect supplementary information needed to assist client": "onet-242-collect-supplementary-assist-client-employment",
    "Determine clients' eligibility for financial assistance": "onet-254-clients-eligibility-financial-assistance",
    "Identify environmental impediments to client or patient progress through interviews and review of patient records": "onet-264-identify-environmental-impediments-client-patient",
    "Monitor, evaluate, and record client progress according to measurable goals described in treatment and care plan": "onet-267-monitor-evaluate-record-client-progress",
    "Monitor, evaluate, and record client progress with respect to treatment goals": "onet-276-monitor-evaluate-record-client-progress",
    "Submit reports and review reports or problems with superior": "onet-3757-submit-reports-review-reports-problems",
    "Complete and maintain accurate records or reports regarding the patients' histories and progress": "onet-5584-complete-maintain-accurate-records-reports",
    "Develop, implement, or evaluate public education, prevention, or health promotion programs": "onet-5602-develop-implement-evaluate-public-education",
    "Review transcripts to ensure that students meet graduation or college entrance requirements": "onet-5631-review-transcripts-students-meet-graduation",
    "Maintain case files that include activities, progress notes, evaluations, and recommendations": "onet-9187-maintain-case-files-include-progress",
    "Monitor and record clients' progress to ensure that goals and objectives are met": "onet-9200-monitor-record-clients-progress-goals",
    "Prepare and maintain records and case files, including documentation": "onet-9202-prepare-maintain-records-case-files",
    "NACHA ACH payment file (94-char lines) to entry-hash & balanced-sum audit": "nacha-ach-file-audit",
    "ISO 20022 camt.053/pain.001 XML to cent-reconciled transaction CSV": "iso20022-camt053-parse",
    "Bank OFX/QFX/QIF download to deduplicated FITID-keyed CSV": "ofx-qfx-to-csv",
    "Raw HL7 v2 pipe-delimited message to structured MSH/PID/OBX JSON": "hl7v2-message-to-json",
    "FHIR R4 Bundle JSON to required-element & fullUrl reference-integrity audit": "fhir-r4-bundle-lint",
    "SWIFT MT940 bank statement text to reconciled multi-currency JSON": "swift-mt940-reconcile",
    "BibTeX / RIS / CSL-JSON bibliography lossless cross-format conversion": "csl-bibtex-ris-convert",
    "Broken .ics calendar file to strict RFC 5545 CRLF & 75-octet folded .ics": "ics-rfc5545-sanitize",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "onet-242-collect-supplementary-assist-client-employment": ('client_id', 'items_cnt'),
    "onet-254-clients-eligibility-financial-assistance": ('income_usd', 'cap_usd'),
    "onet-264-identify-environmental-impediments-client-patient": ('flags', 'review_ok'),
    "onet-267-monitor-evaluate-record-client-progress": ('goals_met', 'goals_tot'),
    "onet-276-monitor-evaluate-record-client-progress": ('score_pct', 'target_pct'),
    "onet-3757-submit-reports-review-reports-problems": ('report_id', 'issues_n'),
    "onet-5584-complete-maintain-accurate-records-reports": ('patient_id', 'entries_n'),
    "onet-5602-develop-implement-evaluate-public-education": ('program', 'attendees'),
    "onet-5631-review-transcripts-students-meet-graduation": ('credits', 'req_credits'),
    "onet-9187-maintain-case-files-include-progress": ('case_id', 'notes_n'),
    "onet-9200-monitor-record-clients-progress-goals": ('met_cnt', 'open_cnt'),
    "onet-9202-prepare-maintain-records-case-files": ('file_ids', 'docs_n'),
    "nacha-ach-file-audit": ('debits_c', 'credits_c'),
    "iso20022-camt053-parse": ('open_c', 'close_c', 'net_c'),
    "ofx-qfx-to-csv": ('fitids',),
    "hl7v2-message-to-json": ('segments',),
    "fhir-r4-bundle-lint": ('res_types', 'refs_ok'),
    "swift-mt940-reconcile": ('currency', 'delta_c'),
    "csl-bibtex-ris-convert": ('src_fmt', 'dst_fmt'),
    "ics-rfc5545-sanitize": ('line_len', 'has_crlf'),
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
    if wf == "onet-242-collect-supplementary-assist-client-employment":
        cid, n = f["client_id"], f["items_cnt"]
        if not _str_ok(cid) or type(n) is not int or n < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "client_id": cid.strip(), "items_cnt": n}
    if wf == "onet-254-clients-eligibility-financial-assistance":
        inc, cap = f["income_usd"], f["cap_usd"]
        if type(inc) is not int or type(cap) is not int or inc < 0 or cap <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "eligible": inc <= cap}
    if wf == "onet-264-identify-environmental-impediments-client-patient":
        fl, ok = _tok_pipe(f["flags"]), f["review_ok"]
        if not fl or type(ok) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "flag_count": len(set(fl)), "review_ok": ok}
    if wf == "onet-267-monitor-evaluate-record-client-progress":
        m, t = f["goals_met"], f["goals_tot"]
        if type(m) is not int or type(t) is not int or m < 0 or t <= 0 or m > t: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "progress_pct": (m * 100) // t}
    if wf == "onet-276-monitor-evaluate-record-client-progress":
        sc, tg = f["score_pct"], f["target_pct"]
        if type(sc) is not int or type(tg) is not int or sc < 0 or tg <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "on_track": sc >= tg}
    if wf == "onet-3757-submit-reports-review-reports-problems":
        rid, n = f["report_id"], f["issues_n"]
        if not _str_ok(rid) or type(n) is not int or n < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "report_id": rid.strip(), "needs_review": n > 0}
    if wf == "onet-5584-complete-maintain-accurate-records-reports":
        pid, n = f["patient_id"], f["entries_n"]
        if not _str_ok(pid) or type(n) is not int or n < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "patient_id": pid.strip(), "entries_n": n}
    if wf == "onet-5602-develop-implement-evaluate-public-education":
        pg, att = f["program"], f["attendees"]
        if not _str_ok(pg) or type(att) is not int or att < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "program": pg.strip(), "attendees": att}
    if wf == "onet-5631-review-transcripts-students-meet-graduation":
        cr, rq = f["credits"], f["req_credits"]
        if type(cr) is not int or type(rq) is not int or cr < 0 or rq <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "grad_ok": cr >= rq, "short_by": max(0, rq - cr)}
    if wf == "onet-9187-maintain-case-files-include-progress":
        cid, n = f["case_id"], f["notes_n"]
        if not _str_ok(cid) or type(n) is not int or n < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "case_id": cid.strip(), "notes_n": n}
    if wf == "onet-9200-monitor-record-clients-progress-goals":
        m, o = f["met_cnt"], f["open_cnt"]
        if type(m) is not int or type(o) is not int or m < 0 or o < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "all_met": o == 0, "total_goals": m + o}
    if wf == "onet-9202-prepare-maintain-records-case-files":
        fs, d = _tok_pipe(f["file_ids"]), f["docs_n"]
        if not fs or type(d) is not int or d < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "file_count": len(set(fs)), "docs_n": d}
    if wf == "nacha-ach-file-audit":
        dr, cr = f["debits_c"], f["credits_c"]
        if type(dr) is not int or type(cr) is not int or dr < 0 or cr < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "balanced": dr == cr, "diff_c": dr - cr}
    if wf == "iso20022-camt053-parse":
        op, cl, nt = f["open_c"], f["close_c"], f["net_c"]
        if type(op) is not int or type(cl) is not int or type(nt) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "reconciled": (op + nt) == cl}
    if wf == "ofx-qfx-to-csv":
        fs = _tok_pipe(f["fitids"])
        if not fs: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unique_tx": len(set(fs)), "dup_tx": len(fs) - len(set(fs))}
    if wf == "hl7v2-message-to-json":
        sg = _tok_pipe(f["segments"])
        if not sg: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "has_msh": "MSH" in sg, "seg_count": len(sg)}
    if wf == "fhir-r4-bundle-lint":
        rt, ok = _tok_pipe(f["res_types"]), f["refs_ok"]
        if not rt or type(ok) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "res_count": len(set(rt)), "bundle_ok": ok}
    if wf == "swift-mt940-reconcile":
        cu, dc = f["currency"], f["delta_c"]
        if not _str_ok(cu) or len(cu.strip()) != 3 or type(dc) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "currency": cu.strip().upper(), "balanced": dc == 0}
    if wf == "csl-bibtex-ris-convert":
        sf, df = f["src_fmt"], f["dst_fmt"]
        ok = ("bibtex", "ris", "csl")
        if sf not in ok or df not in ok: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "src_fmt": sf, "dst_fmt": df, "needs_convert": sf != df}
    if wf == "ics-rfc5545-sanitize":
        ll, cr = f["line_len"], f["has_crlf"]
        if type(ll) is not int or ll < 0 or type(cr) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "fold_needed": ll > 75, "rfc_ok": ll <= 75 and cr}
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
