#!/usr/bin/env python3
"""Independent clean-room verifier for n92-office-ops-03 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Calendar meeting attendees CSV + hourly band table to team hour-cost JSON": "ops-comms-meeting-cost-rollup",
    "Webinar join/leave session CSV to deduplicated participant minutes table": "ops-comms-zoom-attendee-join-sum",
    "Impacted tenant IDs CSV + SLA tier CRM table to targeted outage notices": "ops-comms-outage-customer-tier",
    "Outbound SMS notification templates to GSM-7 vs UCS-2 segment & cost CSV": "ops-comms-sms-segment-gsm7-check",
    "Journalist inbound inquiry CSV to deadline-sorted & spokesperson-routed log": "ops-comms-media-inquiry-log",
    "Account QBR product usage CSV to exact QoQ/YoY deltas & KPI card JSON": "ops-comms-quarterly-biz-review",
    "Member/alumni list CSV + opt-out log to GDPR consent-verified send CSV": "ops-comms-alumni-directory-optout",
    "CFP talk abstracts CSV + reviewer COI list to conflict-free review grid": "ops-comms-conference-cfp-assign",
    "Queued X & LinkedIn posts CSV to spacing-gap, char-cap & UTM check": "ops-comms-social-queue-cadence",
    "Subprocessor incident notice + customer DPA hours to notify-deadline CSV": "ops-comms-vendor-incident-notify",
    "New-hire cohort CSV + buddy volunteer CSV to TZ-compatible pair table": "ops-comms-onboarding-buddy-match",
    "Hackathon registration CSV to team size bounds & orphan-hacker report": "ops-comms-hackathon-team-check",
    "Beta tester feedback CSV + feature taxonomy to deduplicated issue counts": "ops-comms-beta-feedback-dedupe",
    "Campaign donor CSV + gift-tier rules to acknowledgment & tax-receipt queue": "ops-comms-donor-thankyou-tier",
    "Episode ad-insertion CSV + CPM rate table to read-slot & payout ledger": "ops-comms-podcast-sponsor-reads",
    "Attendee badge print CSV to line-length overflow, pronoun & QR-ID QA": "ops-comms-event-badge-print-qa",
    "Channel sensitivity tags + workspace retention JSON to drift audit CSV": "ops-comms-slack-retention-policy",
    "Confirmed volunteer shift CSV to T-24h SMS reminder payloads & opt-in QA": "ops-comms-volunteer-shift-sms",
    "Monthly SaaS MRR/burn/cash CSV to investor-letter metric parity audit": "ops-comms-investor-update-metrics",
    "Community signup log CSV + disposable domain list to spam-burst triage": "ops-comms-forum-spam-domain-ban",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "ops-comms-meeting-cost-rollup": ('hourly_c', 'minutes'),
    "ops-comms-zoom-attendee-join-sum": ('spans_min',),
    "ops-comms-outage-customer-tier": ('tenants', 'tier1'),
    "ops-comms-sms-segment-gsm7-check": ('text', 'gsm7'),
    "ops-comms-media-inquiry-log": ('hours_left', 'spokesperson'),
    "ops-comms-quarterly-biz-review": ('prev_val', 'curr_val'),
    "ops-comms-alumni-directory-optout": ('members', 'optouts'),
    "ops-comms-conference-cfp-assign": ('authors', 'cois'),
    "ops-comms-social-queue-cadence": ('chars', 'platform'),
    "ops-comms-vendor-incident-notify": ('elapsed_h', 'dpa_h'),
    "ops-comms-onboarding-buddy-match": ('hire_tz', 'buddy_tz'),
    "ops-comms-hackathon-team-check": ('team_sizes',),
    "ops-comms-beta-feedback-dedupe": ('tags',),
    "ops-comms-donor-thankyou-tier": ('gift_c',),
    "ops-comms-podcast-sponsor-reads": ('downloads', 'cpm_c'),
    "ops-comms-event-badge-print-qa": ('name', 'max_len'),
    "ops-comms-slack-retention-policy": ('policy_d', 'actual_d'),
    "ops-comms-volunteer-shift-sms": ('volunteers', 'opted_in'),
    "ops-comms-investor-update-metrics": ('cash_c', 'burn_c'),
    "ops-comms-forum-spam-domain-ban": ('domains', 'banned'),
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



def _expected_render(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "ops-comms-meeting-cost-rollup":
        hs, m = _num_pipe(f["hourly_c"]), f["minutes"]
        if hs is None or type(m) is not int or m <= 0 or any(h < 0 for h in hs): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "cost_c": (sum(hs) * m + 30) // 60, "attendees": len(hs)}
    if wf == "ops-comms-zoom-attendee-join-sum":
        sp = _num_pipe(f["spans_min"])
        if sp is None or any(x < 0 for x in sp): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "total_min": sum(sp), "sessions": len(sp)}
    if wf == "ops-comms-outage-customer-tier":
        ts, t1 = _tok_pipe(f["tenants"]), _tok_pipe(f["tier1"])
        if ts is None or t1 is None: return _fail_rec(wf)
        h = sorted(set(ts) & set(t1))
        return {"task_id": wf, "status": "valid", "tier1_hit": h, "urgent": bool(h)}
    if wf == "ops-comms-sms-segment-gsm7-check":
        tx, g = f["text"], f["gsm7"]
        if type(tx) is not str or not tx or type(g) is not bool: return _fail_rec(wf)
        n = len(tx)
        sg = (1 if n <= 160 else (n + 152) // 153) if g else (1 if n <= 70 else (n + 66) // 67)
        return {"task_id": wf, "status": "valid", "chars": n, "segments": sg}
    if wf == "ops-comms-media-inquiry-log":
        h, sp = f["hours_left"], f["spokesperson"]
        if type(h) is not int or h < 0 or type(sp) is not str or not sp.strip(): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "urgent": h <= 4, "owner": sp.strip()}
    if wf == "ops-comms-quarterly-biz-review":
        p, c = f["prev_val"], f["curr_val"]
        if type(p) is not int or type(c) is not int or p < 0 or c < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "delta": c - p, "grew": c > p}
    if wf == "ops-comms-alumni-directory-optout":
        ms, oo = _tok_pipe(f["members"]), _tok_pipe(f["optouts"])
        if ms is None or oo is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "send_list": sorted(set(ms) - set(oo)), "suppressed": len(set(ms) & set(oo))}
    if wf == "ops-comms-conference-cfp-assign":
        au, ci = _tok_pipe(f["authors"]), _tok_pipe(f["cois"])
        if au is None or ci is None: return _fail_rec(wf)
        b = sorted(set(au) & set(ci))
        return {"task_id": wf, "status": "valid", "conflicts": b, "ok": not b}
    if wf == "ops-comms-social-queue-cadence":
        ch, pl = f["chars"], f["platform"]
        if type(ch) is not int or ch <= 0 or type(pl) is not str or pl not in ("X", "LINKEDIN"): return _fail_rec(wf)
        cap = 280 if pl == "X" else 3000
        return {"task_id": wf, "status": "valid", "cap": cap, "ok": ch <= cap}
    if wf == "ops-comms-vendor-incident-notify":
        el, dp = f["elapsed_h"], f["dpa_h"]
        if type(el) is not int or type(dp) is not int or el < 0 or dp <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "rem_h": max(0, dp - el), "breach": el > dp}
    if wf == "ops-comms-onboarding-buddy-match":
        ht, bt = f["hire_tz"], f["buddy_tz"]
        if type(ht) is not int or type(bt) is not int or abs(ht) > 14 or abs(bt) > 14: return _fail_rec(wf)
        df = abs(ht - bt)
        return {"task_id": wf, "status": "valid", "tz_diff": df, "compatible": df <= 3}
    if wf == "ops-comms-hackathon-team-check":
        ts = _num_pipe(f["team_sizes"])
        if ts is None or any(x <= 0 for x in ts): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "orphans": sum(1 for x in ts if x == 1), "oversized": sum(1 for x in ts if x > 5)}
    if wf == "ops-comms-beta-feedback-dedupe":
        ts = _tok_pipe(f["tags"])
        if ts is None: return _fail_rec(wf)
        nm = sorted({t.lower() for t in ts})
        return {"task_id": wf, "status": "valid", "unique": len(nm), "tags": nm}
    if wf == "ops-comms-donor-thankyou-tier":
        g = f["gift_c"]
        if type(g) is not int or g <= 0: return _fail_rec(wf)
        tr = "PLATINUM" if g >= 100000 else ("GOLD" if g >= 25000 else "SUPPORTER")
        return {"task_id": wf, "status": "valid", "tier": tr, "receipt": g >= 25000}
    if wf == "ops-comms-podcast-sponsor-reads":
        dl, cpm = f["downloads"], f["cpm_c"]
        if type(dl) is not int or type(cpm) is not int or dl < 0 or cpm < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "payout_c": (dl * cpm + 500) // 1000}
    if wf == "ops-comms-event-badge-print-qa":
        nm, mx = f["name"], f["max_len"]
        if type(nm) is not str or not nm or type(mx) is not int or mx <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "len": len(nm), "overflow": len(nm) > mx}
    if wf == "ops-comms-slack-retention-policy":
        pd, ad = f["policy_d"], f["actual_d"]
        if type(pd) is not int or type(ad) is not int or pd <= 0 or ad <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "drift": ad != pd, "delta_d": ad - pd}
    if wf == "ops-comms-volunteer-shift-sms":
        vs, oi = _tok_pipe(f["volunteers"]), _tok_pipe(f["opted_in"])
        if vs is None or oi is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "send_count": len(set(vs) & set(oi)), "skipped": len(set(vs) - set(oi))}
    if wf == "ops-comms-investor-update-metrics":
        c, b = f["cash_c"], f["burn_c"]
        if type(c) is not int or type(b) is not int or c < 0 or b <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "runway_mo": c // b}
    if wf == "ops-comms-forum-spam-domain-ban":
        ds, bn = _tok_pipe(f["domains"]), _tok_pipe(f["banned"])
        if ds is None or bn is None: return _fail_rec(wf)
        bs = {b.lower() for b in bn}
        ht = sorted({d.lower() for d in ds if d.lower() in bs})
        return {"task_id": wf, "status": "valid", "blocked": ht, "count": len(ht)}
    return _fail_rec(wf)

CHECKERS = {k: _expected_render for k in REQ_SCHEMA}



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
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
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
