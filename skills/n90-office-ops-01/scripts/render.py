#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-office-ops-01 (20 workflows)."""
from __future__ import annotations

import datetime
import json
import re
import sys
import unicodedata
from typing import Any

WIN_TZ = {
    "Eastern Standard Time": "America/New_York",
    "Pacific Standard Time": "America/Los_Angeles",
    "Central Standard Time": "America/Chicago",
    "UTC": "UTC",
}


def _txt(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _pos(v: Any) -> bool:
    return type(v) is int and v > 0


def _nn(v: Any) -> bool:
    return type(v) is int and v >= 0


def _pipe(v: Any) -> list[str] | None:
    if not _txt(v): return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    return ps if ps else None


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, miss: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(miss)}


def _r_enc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    es = _pipe(f.get("encodings"))
    if es is None: return _bad(wf)
    non_utf8 = sum(1 for e in es if e.lower() not in ("utf-8", "utf8"))
    return {"task_id": wf, "status": "valid", "total": len(es), "non_utf8": non_utf8}


def _r_room(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    at, cp = f.get("attendees"), f.get("capacity")
    if not _nn(at) or not _pos(cp): return _bad(wf)
    return {"task_id": wf, "status": "valid", "fits": at <= cp, "overflow": max(0, at - cp)}


def _r_pptx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wd, wpm, sm = f.get("words"), f.get("wpm"), f.get("slot_min")
    if not _nn(wd) or not _pos(wpm) or not _pos(sm): return _bad(wf)
    need_min = (wd + wpm - 1) // wpm
    return {"task_id": wf, "status": "valid", "est_min": need_min, "over_slot": need_min > sm}


def _r_pdf_sz(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ps = _pipe(f.get("page_sizes"))
    if ps is None: return _bad(wf)
    uniq = sorted(set(ps))
    return {"task_id": wf, "status": "valid", "unique_sizes": uniq, "uniform": len(uniq) == 1}


def _r_csv_dl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds = _pipe(f.get("delims"))
    if ds is None: return _bad(wf)
    mixed = len(set(ds)) > 1
    return {"task_id": wf, "status": "valid", "delim_count": len(ds), "mixed": mixed}


def _r_okr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ws = _pipe(f.get("weights"))
    if ws is None: return _bad(wf)
    tot = 0
    for w in ws:
        if not re.fullmatch(r"[0-9]+", w): return _bad(wf)
        tot += int(w)
    return {"task_id": wf, "status": "valid", "total_pct": tot, "balanced": tot == 100}


def _r_dag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    es = _pipe(f.get("edges"))
    if es is None: return _bad(wf)
    adj: dict[str, list[str]] = {}
    for e in es:
        ps = e.split(":")
        if len(ps) != 2 or not ps[0].strip() or not ps[1].strip(): return _bad(wf)
        adj.setdefault(ps[0].strip(), []).append(ps[1].strip())
    state: dict[str, int] = {}
    def dfs(u: str) -> bool:
        state[u] = 1
        for v in adj.get(u, []):
            st = state.get(v, 0)
            if st == 1 or (st == 0 and dfs(v)): return True
        state[u] = 2
        return False
    cyc = any(state.get(k, 0) == 0 and dfs(k) for k in list(adj.keys()))
    return {"task_id": wf, "status": "valid", "edge_count": len(es), "has_cycle": cyc}


def _r_redline(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bc, nc = _pipe(f.get("base_clauses")), _pipe(f.get("new_clauses"))
    if bc is None or nc is None: return _bad(wf)
    bset, nset = set(bc), set(nc)
    return {"task_id": wf, "status": "valid", "removed": sorted(bset - nset), "added": sorted(nset - bset)}


def _r_pdf_sig(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rq, fd = _pipe(f.get("req_sigs")), _pipe(f.get("found_sigs"))
    if rq is None or fd is None: return _bad(wf)
    miss = sorted(set(rq) - set(fd))
    return {"task_id": wf, "status": "valid", "missing_sigs": miss, "complete": len(miss) == 0}


def _r_e164(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cc, dg = f.get("cc"), f.get("digits")
    if not _txt(cc) or not _txt(dg): return _bad(wf)
    c = cc.strip().lstrip("+")
    d = re.sub(r"[^0-9]", "", dg)
    if not re.fullmatch(r"[0-9]{1,3}", c) or not (7 <= len(d) <= 12): return _bad(wf)
    return {"task_id": wf, "status": "valid", "e164": f"+{c}{d}"}


def _r_spf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rec = f.get("record")
    if not _txt(rec): return _bad(wf)
    toks = rec.strip().split()
    if not toks or toks[0].lower() != "v=spf1": return _bad(wf)
    lookups = sum(1 for t in toks[1:] if t.split(":", 1)[0].lstrip("+-~?") in ("include", "a", "mx", "ptr", "exists"))
    plus_all = any(t == "+all" for t in toks[1:])
    return {"task_id": wf, "status": "valid", "lookups": lookups, "safe": lookups <= 10 and not plus_all}


def _r_ics_tz(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tz = f.get("tz_name")
    if not _txt(tz) or tz.strip() not in WIN_TZ: return _bad(wf)
    return {"task_id": wf, "status": "valid", "iana_tz": WIN_TZ[tz.strip()]}


def _r_rsvp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st = _pipe(f.get("statuses"))
    if st is None: return _bad(wf)
    yes = no = 0
    for s in st:
        u = s.upper()
        if u == "ACCEPTED": yes += 1
        elif u == "DECLINED": no += 1
        elif u != "TENTATIVE": return _bad(wf)
    return {"task_id": wf, "status": "valid", "accepted": yes, "declined": no}


def _r_att_slug(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    di, sn = f.get("date_iso"), f.get("sender")
    if not _txt(di) or not _txt(sn): return _bad(wf)
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", di.strip()): return _bad(wf)
    try: datetime.date.fromisoformat(di.strip())
    except ValueError: return _bad(wf)
    slug = re.sub(r"[^a-z0-9]+", "-", sn.strip().lower()).strip("-")
    if not slug: return _bad(wf)
    return {"task_id": wf, "status": "valid", "archive_name": f"{di.strip()}_{slug}"}


def _r_bimi(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, hl = f.get("svg_profile"), f.get("has_logo")
    if not _txt(sp) or type(hl) is not bool: return _bad(wf)
    return {"task_id": wf, "status": "valid", "compliant": sp.strip() == "tiny-ps" and hl}


def _r_inv_route(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vd, fs = f.get("vendor"), _pipe(f.get("files"))
    if not _txt(vd) or fs is None: return _bad(wf)
    pdfs = sum(1 for x in fs if x.lower().endswith(".pdf"))
    return {"task_id": wf, "status": "valid", "vendor": vd.strip().lower(), "pdf_count": pdfs}


def _r_auto_ack(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    th, sh = f.get("template_hrs"), f.get("sla_hrs")
    if not _pos(th) or not _pos(sh): return _bad(wf)
    return {"task_id": wf, "status": "valid", "in_sync": th == sh}


def _r_mbox_dedupe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ms = _pipe(f.get("msg_ids"))
    if ms is None: return _bad(wf)
    u = len(set(ms))
    return {"task_id": wf, "status": "valid", "unique_count": u, "dup_count": len(ms) - u}


def _r_warmup(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sn, cp, bb = f.get("sent"), f.get("cap"), f.get("bounce_bps")
    if not _nn(sn) or not _pos(cp) or not _nn(bb): return _bad(wf)
    return {"task_id": wf, "status": "valid", "pause": sn > cp or bb >= 500}


REQUIRED: dict[str, list[str]] = {
    "ops-csv-encoding-mojibake-fix": ["encodings"],
    "ops-conference-room-conflict": ["attendees", "capacity"],
    "ops-pptx-speaker-notes-timing": ["words", "wpm", "slot_min"],
    "ops-pdf-page-size-bleed-qa": ["page_sizes"],
    "ops-csv-delimiter-quote-repair": ["delims"],
    "ops-okr-cascade-weight-check": ["weights"],
    "ops-project-gantt-critical-path": ["edges"],
    "ops-contract-redline-clause-diff": ["base_clauses", "new_clauses"],
    "ops-pdf-signature-field-audit": ["req_sigs", "found_sigs"],
    "ops-csv-phone-e164-normalize": ["cc", "digits"],
    "ops-email-spf-record-lint": ["record"],
    "ops-email-ics-timezone-repair": ["tz_name"],
    "ops-email-ics-rsvp-tally": ["statuses"],
    "ops-email-attachment-slug-rename": ["date_iso", "sender"],
    "ops-email-mime-bimi-svg-check": ["svg_profile", "has_logo"],
    "ops-email-alias-forwarding-dag": ["edges"],
    "ops-email-invoice-pdf-route": ["vendor", "files"],
    "ops-email-support-auto-ack-qa": ["template_hrs", "sla_hrs"],
    "ops-email-mbox-dedupe-msgid": ["msg_ids"],
    "ops-email-warmup-daily-cap": ["sent", "cap", "bounce_bps"],
}

HANDLERS = {
    "ops-csv-encoding-mojibake-fix": _r_enc,
    "ops-conference-room-conflict": _r_room,
    "ops-pptx-speaker-notes-timing": _r_pptx,
    "ops-pdf-page-size-bleed-qa": _r_pdf_sz,
    "ops-csv-delimiter-quote-repair": _r_csv_dl,
    "ops-okr-cascade-weight-check": _r_okr,
    "ops-project-gantt-critical-path": _r_dag,
    "ops-contract-redline-clause-diff": _r_redline,
    "ops-pdf-signature-field-audit": _r_pdf_sig,
    "ops-csv-phone-e164-normalize": _r_e164,
    "ops-email-spf-record-lint": _r_spf,
    "ops-email-ics-timezone-repair": _r_ics_tz,
    "ops-email-ics-rsvp-tally": _r_rsvp,
    "ops-email-attachment-slug-rename": _r_att_slug,
    "ops-email-mime-bimi-svg-check": _r_bimi,
    "ops-email-alias-forwarding-dag": _r_dag,
    "ops-email-invoice-pdf-route": _r_inv_route,
    "ops-email-support-auto-ack-qa": _r_auto_ack,
    "ops-email-mbox-dedupe-msgid": _r_mbox_dedupe,
    "ops-email-warmup-daily-cap": _r_warmup,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _bad(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _bad(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None or fields[k] == ""]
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
        print("FIX: empty input"); return 1
    try: obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON"); return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object"); return 1
    out = render_payload(obj)
    print(json.dumps(out, separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
