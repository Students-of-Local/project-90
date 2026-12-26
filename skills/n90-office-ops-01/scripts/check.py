#!/usr/bin/env python3
"""Independent clean-room verifier for n90-office-ops-01 (20 workflows)."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

TZ_MAP = {
    "Eastern Standard Time": "America/New_York",
    "Pacific Standard Time": "America/Los_Angeles",
    "Central Standard Time": "America/Chicago",
    "UTC": "UTC",
}

TITLE_TO_SLUG: dict[str, str] = {
    "Mixed UTF-8 BOM/CP1252/Latin-1 mojibake CSV to clean NFC UTF-8 CSV": "ops-csv-encoding-mojibake-fix",
    "Meeting room bookings CSV + room seat caps to collision & capacity audit": "ops-conference-room-conflict",
    "Slide speaker notes + target WPM + slot minutes to slide pacing table": "ops-pptx-speaker-notes-timing",
    "Multi-page PDF MediaBox/TrimBox dump to page-size & margin drift report": "ops-pdf-page-size-bleed-qa",
    "Broken mixed-delimiter & unescaped-quote CSV to valid RFC 4180 CSV": "ops-csv-delimiter-quote-repair",
    "Team OKR hierarchy CSV to 100%-weight conservation & orphan KR audit": "ops-okr-cascade-weight-check",
    "Task duration & predecessor CSV to forward/backward-pass critical path": "ops-project-gantt-critical-path",
    "Baseline template clauses vs counterparty redline CSV to clause-delta map": "ops-contract-redline-clause-diff",
    "Contract PDF signature-dictionary dump to missing-sig & unsigned date": "ops-pdf-signature-field-audit",
    "CRM messy phone column CSV + country codes to strict E.164 & error CSV": "ops-csv-phone-e164-normalize",
    "Domain DNS SPF TXT record to 10-lookup cap, syntax & +all safety audit": "ops-email-spf-record-lint",
    "Broken email .ics invite (Windows TZ/missing VTIMEZONE) to RFC 5545 .ics": "ops-email-ics-timezone-repair",
    "Collected iCalendar METHOD:REPLY messages to latest attendee PARTSTAT CSV": "ops-email-ics-rsvp-tally",
    "Email MIME attachment metadata to YYYY-MM-DD_sender_slug archive names": "ops-email-attachment-slug-rename",
    "BIMI DNS TXT record + brand SVG XML to SVG Tiny PS compliance audit": "ops-email-mime-bimi-svg-check",
    "Workspace email alias & forwarding JSON to cycle & dead-target audit": "ops-email-alias-forwarding-dag",
    "AP inbox message metadata + PDF attachment list to vendor filing manifest": "ops-email-invoice-pdf-route",
    "Support auto-reply templates + SLA hours JSON to stale-hours & link audit": "ops-email-support-auto-ack-qa",
    "Merged MBOX/Maildir header index to duplicate Message-ID & orphan report": "ops-email-mbox-dedupe-msgid",
    "Outbound mailbox warmup schedule CSV to daily cap & bounce circuit-breaker": "ops-email-warmup-daily-cap",
}

SPEC_KEYS: dict[str, tuple[str, ...]] = {
    "ops-csv-encoding-mojibake-fix": ("encodings",),
    "ops-conference-room-conflict": ("attendees", "capacity"),
    "ops-pptx-speaker-notes-timing": ("words", "wpm", "slot_min"),
    "ops-pdf-page-size-bleed-qa": ("page_sizes",),
    "ops-csv-delimiter-quote-repair": ("delims",),
    "ops-okr-cascade-weight-check": ("weights",),
    "ops-project-gantt-critical-path": ("edges",),
    "ops-contract-redline-clause-diff": ("base_clauses", "new_clauses"),
    "ops-pdf-signature-field-audit": ("req_sigs", "found_sigs"),
    "ops-csv-phone-e164-normalize": ("cc", "digits"),
    "ops-email-spf-record-lint": ("record",),
    "ops-email-ics-timezone-repair": ("tz_name",),
    "ops-email-ics-rsvp-tally": ("statuses",),
    "ops-email-attachment-slug-rename": ("date_iso", "sender"),
    "ops-email-mime-bimi-svg-check": ("svg_profile", "has_logo"),
    "ops-email-alias-forwarding-dag": ("edges",),
    "ops-email-invoice-pdf-route": ("vendor", "files"),
    "ops-email-support-auto-ack-qa": ("template_hrs", "sla_hrs"),
    "ops-email-mbox-dedupe-msgid": ("msg_ids",),
    "ops-email-warmup-daily-cap": ("sent", "cap", "bounce_bps"),
}


def clean_str(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def split_items(v: Any) -> list[str] | None:
    if not clean_str(v): return None
    out = [x.strip() for x in v.split("|") if x.strip()]
    return out if out else None


def err_out(slug: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": code}


def miss_out(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}


def v_enc(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    es = split_items(d.get("encodings"))
    if es is None: return err_out(slug)
    n = 0
    for item in es:
        if item.lower() not in ("utf-8", "utf8"): n += 1
    return {"task_id": slug, "status": "valid", "total": len(es), "non_utf8": n}


def v_room(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    a, c = d.get("attendees"), d.get("capacity")
    if type(a) is not int or a < 0 or type(c) is not int or c <= 0: return err_out(slug)
    return {"task_id": slug, "status": "valid", "fits": a <= c, "overflow": a - c if a > c else 0}


def v_pptx(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    w, p, s = d.get("words"), d.get("wpm"), d.get("slot_min")
    if type(w) is not int or w < 0 or type(p) is not int or p <= 0 or type(s) is not int or s <= 0: return err_out(slug)
    est = (w + p - 1) // p
    return {"task_id": slug, "status": "valid", "est_min": est, "over_slot": est > s}


def v_pdf_sz(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ps = split_items(d.get("page_sizes"))
    if ps is None: return err_out(slug)
    u = sorted(set(ps))
    return {"task_id": slug, "status": "valid", "unique_sizes": u, "uniform": len(u) == 1}


def v_csv_dl(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ds = split_items(d.get("delims"))
    if ds is None: return err_out(slug)
    return {"task_id": slug, "status": "valid", "delim_count": len(ds), "mixed": len(set(ds)) > 1}


def v_okr(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ws = split_items(d.get("weights"))
    if ws is None: return err_out(slug)
    sm = 0
    for tok in ws:
        if re.fullmatch(r"[0-9]+", tok) is None: return err_out(slug)
        sm += int(tok)
    return {"task_id": slug, "status": "valid", "total_pct": sm, "balanced": sm == 100}


def v_dag(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    es = split_items(d.get("edges"))
    if es is None: return err_out(slug)
    indeg: dict[str, int] = {}
    graph: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for row in es:
        ps = row.split(":")
        if len(ps) != 2 or not ps[0].strip() or not ps[1].strip(): return err_out(slug)
        u, v = ps[0].strip(), ps[1].strip()
        nodes.update((u, v))
        graph.setdefault(u, []).append(v)
        indeg[v] = indeg.get(v, 0) + 1
        indeg.setdefault(u, indeg.get(u, 0))
    q = [n for n in nodes if indeg[n] == 0]
    seen = 0
    while q:
        cur = q.pop()
        seen += 1
        for nxt in graph.get(cur, []):
            indeg[nxt] -= 1
            if indeg[nxt] == 0: q.append(nxt)
    return {"task_id": slug, "status": "valid", "edge_count": len(es), "has_cycle": seen != len(nodes)}


def v_redline(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    bc, nc = split_items(d.get("base_clauses")), split_items(d.get("new_clauses"))
    if bc is None or nc is None: return err_out(slug)
    bs, ns = set(bc), set(nc)
    return {"task_id": slug, "status": "valid", "removed": sorted(bs - ns), "added": sorted(ns - bs)}


def v_pdf_sig(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    rq, fd = split_items(d.get("req_sigs")), split_items(d.get("found_sigs"))
    if rq is None or fd is None: return err_out(slug)
    miss = sorted(set(rq) - set(fd))
    return {"task_id": slug, "status": "valid", "missing_sigs": miss, "complete": not miss}


def v_e164(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    cc, dg = d.get("cc"), d.get("digits")
    if not clean_str(cc) or not clean_str(dg): return err_out(slug)
    c = cc.strip().lstrip("+")
    only_d = "".join(ch for ch in dg if "0" <= ch <= "9")
    if re.fullmatch(r"[0-9]{1,3}", c) is None or not (7 <= len(only_d) <= 12): return err_out(slug)
    return {"task_id": slug, "status": "valid", "e164": "+" + c + only_d}


def v_spf(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    rec = d.get("record")
    if not clean_str(rec): return err_out(slug)
    parts = rec.strip().split()
    if not parts or parts[0].lower() != "v=spf1": return err_out(slug)
    lku = 0
    bad_all = False
    for t in parts[1:]:
        head = t.split(":", 1)[0].lstrip("+-~?")
        if head in ("include", "a", "mx", "ptr", "exists"): lku += 1
        if t == "+all": bad_all = True
    return {"task_id": slug, "status": "valid", "lookups": lku, "safe": lku <= 10 and not bad_all}


def v_ics_tz(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    tz = d.get("tz_name")
    if not clean_str(tz) or tz.strip() not in TZ_MAP: return err_out(slug)
    return {"task_id": slug, "status": "valid", "iana_tz": TZ_MAP[tz.strip()]}


def v_rsvp(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    st = split_items(d.get("statuses"))
    if st is None: return err_out(slug)
    acc = dec = 0
    for item in st:
        u = item.upper()
        if u == "ACCEPTED": acc += 1
        elif u == "DECLINED": dec += 1
        elif u != "TENTATIVE": return err_out(slug)
    return {"task_id": slug, "status": "valid", "accepted": acc, "declined": dec}


def v_att_slug(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    di, sn = d.get("date_iso"), d.get("sender")
    if not clean_str(di) or not clean_str(sn): return err_out(slug)
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", di.strip()) is None: return err_out(slug)
    try: datetime.date.fromisoformat(di.strip())
    except ValueError: return err_out(slug)
    norm = re.sub(r"[^a-z0-9]+", "-", sn.strip().lower()).strip("-")
    if not norm: return err_out(slug)
    return {"task_id": slug, "status": "valid", "archive_name": di.strip() + "_" + norm}


def v_bimi(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    sp, hl = d.get("svg_profile"), d.get("has_logo")
    if not clean_str(sp) or type(hl) is not bool: return err_out(slug)
    return {"task_id": slug, "status": "valid", "compliant": sp.strip() == "tiny-ps" and hl}


def v_inv_route(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    vd, fs = d.get("vendor"), split_items(d.get("files"))
    if not clean_str(vd) or fs is None: return err_out(slug)
    cnt = 0
    for fn in fs:
        if fn.lower().endswith(".pdf"): cnt += 1
    return {"task_id": slug, "status": "valid", "vendor": vd.strip().lower(), "pdf_count": cnt}


def v_auto_ack(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    th, sh = d.get("template_hrs"), d.get("sla_hrs")
    if type(th) is not int or th <= 0 or type(sh) is not int or sh <= 0: return err_out(slug)
    return {"task_id": slug, "status": "valid", "in_sync": th == sh}


def v_mbox_dedupe(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ms = split_items(d.get("msg_ids"))
    if ms is None: return err_out(slug)
    u = len(set(ms))
    return {"task_id": slug, "status": "valid", "unique_count": u, "dup_count": len(ms) - u}


def v_warmup(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    sn, cp, bb = d.get("sent"), d.get("cap"), d.get("bounce_bps")
    if type(sn) is not int or sn < 0 or type(cp) is not int or cp <= 0 or type(bb) is not int or bb < 0:
        return err_out(slug)
    return {"task_id": slug, "status": "valid", "pause": sn > cp or bb >= 500}


VERIFIERS = {
    "ops-csv-encoding-mojibake-fix": v_enc,
    "ops-conference-room-conflict": v_room,
    "ops-pptx-speaker-notes-timing": v_pptx,
    "ops-pdf-page-size-bleed-qa": v_pdf_sz,
    "ops-csv-delimiter-quote-repair": v_csv_dl,
    "ops-okr-cascade-weight-check": v_okr,
    "ops-project-gantt-critical-path": v_dag,
    "ops-contract-redline-clause-diff": v_redline,
    "ops-pdf-signature-field-audit": v_pdf_sig,
    "ops-csv-phone-e164-normalize": v_e164,
    "ops-email-spf-record-lint": v_spf,
    "ops-email-ics-timezone-repair": v_ics_tz,
    "ops-email-ics-rsvp-tally": v_rsvp,
    "ops-email-attachment-slug-rename": v_att_slug,
    "ops-email-mime-bimi-svg-check": v_bimi,
    "ops-email-alias-forwarding-dag": v_dag,
    "ops-email-invoice-pdf-route": v_inv_route,
    "ops-email-support-auto-ack-qa": v_auto_ack,
    "ops-email-mbox-dedupe-msgid": v_mbox_dedupe,
    "ops-email-warmup-daily-cap": v_warmup,
}


def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in VERIFIERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return err_out(slug, "bad_shape")
    allowed = set(SPEC_KEYS[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return err_out(slug, "bad_input")
    absent = [key for key in SPEC_KEYS[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return miss_out(slug, absent)
    return VERIFIERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if wf is None:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    wf = TITLE_TO_SLUG.get(s[len(pfx):].strip())
                    break
        elif s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true": bullets[k] = True
            elif rv == "false": bullets[k] = False
            elif re.fullmatch(r"-?[0-9]+", rv): bullets[k] = int(rv)
            else: bullets[k] = rv
    return wf, bullets


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str): memo = ""
    raw = output_text.strip()
    if not raw: return ["FIX: empty output; return compact JSON only."]
    try: obj = json.loads(raw)
    except Exception: return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict: return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in SPEC_KEYS: return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is not None and slug != wf_exp: return [f"FIX: workflow must match the memo Subject row ({wf_exp})."]
        if type(fields) is not dict: return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        if wf_exp is not None:
            for k in bullets:
                if k not in fields: return [f"FIX: include explicit input bullet key {k}."]
            allowed = set(SPEC_KEYS[slug])
            for k in fields:
                if k not in allowed:
                    return [f"FIX: omit unknown key {k} not in the workflow schema."]
                if k not in bullets and not (fields[k] is None or fields[k] == ""):
                    pkeys = ", ".join(f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}" for pk in sorted(bullets.keys())) if bullets else "(none)"
                    return [f"FIX: DELETE unrequested key \"{k}\" (not a bullet in the memo). Emit ONLY these keys: [{pkeys}]."]
            for k in bullets:
                if type(fields[k]) is not type(bullets[k]) or fields[k] != bullets[k]:
                    if type(bullets[k]) is str and type(fields[k]) is not str:
                        return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                    if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                        return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                    return ["FIX: a field value disagrees with the input bullet (copy the exact characters inside the quotes verbatim, keeping one pair of quotes and all delimiters)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"): return ["FIX: unrecognized status value."]
        if wf_exp is not None and obj.get("task_id") != wf_exp: return ["FIX: task_id must match the memo Subject row."]
        if wf_exp is not None and obj != compute_expected({"workflow": wf_exp, "fields": bullets}):
            pkeys = ", ".join(f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}" for pk in sorted(bullets.keys())) if bullets else "(none)"
            exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
            if exp_s.get("status") == "needs_more_data" and obj.get("status") == "valid":
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY these exact key(s) with exact JSON types: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: output disagrees with input bullet key(s): [{pkeys}]. Include ONLY these exact keys (do NOT add keys from the Subject line). Keep quoted text as ONE JSON string preserving '|' verbatim (never a JSON array [...]), unquoted integers as bare numbers, and true/false as booleans."]
        return []
    return ["FIX: output exactly {\"workflow\":\"<slug>\",\"fields\":{...}}."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt: return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict: return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if got == exp else ["FIX: computed result does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade"); return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs: print(e)
        return 1
    print("PASS"); return 0


if __name__ == "__main__":
    raise SystemExit(main())
