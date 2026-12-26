#!/usr/bin/env python3
"""Deterministic renderer for n92-general-ops-06 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_242(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cid, n = f["client_id"], f["items_cnt"]
    if not _ok_text(cid) or type(n) is not int or n < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "client_id": cid.strip(), "items_cnt": n}

def _r_254(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    inc, cap = f["income_usd"], f["cap_usd"]
    if type(inc) is not int or type(cap) is not int or inc < 0 or cap <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "eligible": inc <= cap}

def _r_264(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fl, ok = _plist(f["flags"]), f["review_ok"]
    if not fl or type(ok) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "flag_count": len(set(fl)), "review_ok": ok}

def _r_267(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    m, t = f["goals_met"], f["goals_tot"]
    if type(m) is not int or type(t) is not int or m < 0 or t <= 0 or m > t: return _inv(wf)
    return {"task_id": wf, "status": "valid", "progress_pct": (m * 100) // t}

def _r_276(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, tg = f["score_pct"], f["target_pct"]
    if type(sc) is not int or type(tg) is not int or sc < 0 or tg <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "on_track": sc >= tg}

def _r_3757(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rid, n = f["report_id"], f["issues_n"]
    if not _ok_text(rid) or type(n) is not int or n < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "report_id": rid.strip(), "needs_review": n > 0}

def _r_5584(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pid, n = f["patient_id"], f["entries_n"]
    if not _ok_text(pid) or type(n) is not int or n < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "patient_id": pid.strip(), "entries_n": n}

def _r_5602(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pg, att = f["program"], f["attendees"]
    if not _ok_text(pg) or type(att) is not int or att < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "program": pg.strip(), "attendees": att}

def _r_5631(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cr, rq = f["credits"], f["req_credits"]
    if type(cr) is not int or type(rq) is not int or cr < 0 or rq <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "grad_ok": cr >= rq, "short_by": max(0, rq - cr)}

def _r_9187(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cid, n = f["case_id"], f["notes_n"]
    if not _ok_text(cid) or type(n) is not int or n < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "case_id": cid.strip(), "notes_n": n}

def _r_9200(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    m, o = f["met_cnt"], f["open_cnt"]
    if type(m) is not int or type(o) is not int or m < 0 or o < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "all_met": o == 0, "total_goals": m + o}

def _r_9202(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fs, d = _plist(f["file_ids"]), f["docs_n"]
    if not fs or type(d) is not int or d < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "file_count": len(set(fs)), "docs_n": d}

def _r_ach(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dr, cr = f["debits_c"], f["credits_c"]
    if type(dr) is not int or type(cr) is not int or dr < 0 or cr < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "balanced": dr == cr, "diff_c": dr - cr}

def _r_iso(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    op, cl, nt = f["open_c"], f["close_c"], f["net_c"]
    if type(op) is not int or type(cl) is not int or type(nt) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "reconciled": (op + nt) == cl}

def _r_ofx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fs = _plist(f["fitids"])
    if not fs: return _inv(wf)
    return {"task_id": wf, "status": "valid", "unique_tx": len(set(fs)), "dup_tx": len(fs) - len(set(fs))}

def _r_hl7(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sg = _plist(f["segments"])
    if not sg: return _inv(wf)
    return {"task_id": wf, "status": "valid", "has_msh": "MSH" in sg, "seg_count": len(sg)}

def _r_fhr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rt, ok = _plist(f["res_types"]), f["refs_ok"]
    if not rt or type(ok) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "res_count": len(set(rt)), "bundle_ok": ok}

def _r_mt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cu, dc = f["currency"], f["delta_c"]
    if not _ok_text(cu) or len(cu.strip()) != 3 or type(dc) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "currency": cu.strip().upper(), "balanced": dc == 0}

def _r_csl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sf, df = f["src_fmt"], f["dst_fmt"]
    ok = ("bibtex", "ris", "csl")
    if sf not in ok or df not in ok: return _inv(wf)
    return {"task_id": wf, "status": "valid", "src_fmt": sf, "dst_fmt": df, "needs_convert": sf != df}

def _r_ics(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ll, cr = f["line_len"], f["has_crlf"]
    if type(ll) is not int or ll < 0 or type(cr) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "fold_needed": ll > 75, "rfc_ok": ll <= 75 and cr}

HANDLERS = {
    "onet-242-collect-supplementary-assist-client-employment": _r_242,
    "onet-254-clients-eligibility-financial-assistance": _r_254,
    "onet-264-identify-environmental-impediments-client-patient": _r_264,
    "onet-267-monitor-evaluate-record-client-progress": _r_267,
    "onet-276-monitor-evaluate-record-client-progress": _r_276,
    "onet-3757-submit-reports-review-reports-problems": _r_3757,
    "onet-5584-complete-maintain-accurate-records-reports": _r_5584,
    "onet-5602-develop-implement-evaluate-public-education": _r_5602,
    "onet-5631-review-transcripts-students-meet-graduation": _r_5631,
    "onet-9187-maintain-case-files-include-progress": _r_9187,
    "onet-9200-monitor-record-clients-progress-goals": _r_9200,
    "onet-9202-prepare-maintain-records-case-files": _r_9202,
    "nacha-ach-file-audit": _r_ach,
    "iso20022-camt053-parse": _r_iso,
    "ofx-qfx-to-csv": _r_ofx,
    "hl7v2-message-to-json": _r_hl7,
    "fhir-r4-bundle-lint": _r_fhr,
    "swift-mt940-reconcile": _r_mt,
    "csl-bibtex-ris-convert": _r_csl,
    "ics-rfc5545-sanitize": _r_ics,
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
