#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-14 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "APNs/FCM notification JSON to 4096-byte UTF-8 & schema validator": "push-payload-size-lint",
    "Multilingual What's New text to 500-char Play / 4000-char iOS lint": "release-notes-locale-lint",
    "Rich push image/video attachments spec to APNs/FCM byte & dim limits": "sw-mob-push-rich-media-cap-audit",
    "Beta signup CSV vs TestFlight groups to deduped import & cap CSV": "testflight-tester-sync",
    "Annual board conflict-of-interest forms to Form 990 compliance register": "board-coi-disclosure-log",
    "Weekly offering count (cash bills/coins + checks) to deposit-slip tie-out": "church-tithe-batch-tieout",
    "Public meeting motions & roll-call votes to sunshine-act minutes JSON": "civic-agenda-minutes-pack",
    "Street address list to odd/even walk-order route sheets without skips": "civic-precinct-canvass-csv",
    "Annual donor gift CSV to IRS 501(c)(3) tax-acknowledgment JSON": "donor-501c3-receipt-batch",
    "Fundraiser sponsor & ticket CSV to gross/cost/net & perk fulfillment list": "event-sponsor-tier-ledger",
    "Pantry shelf inventory CSV to best-by FIFO priority & lb-distribution log": "food-pantry-fifo-audit",
    "Nonprofit ledger CSV to With-vs-Without Donor Restrictions statement": "fund-accounting-rollup",
    "Donor gifts by state CSV + state solicitation thresholds to renewal .ics pack": "gov-np-state-charity-reg-ics",
    "Capital-campaign pledges vs gifts CSV to balance & overdue schedule": "pledge-fulfillment-tracker",
    "Fill-up odometer, gallons & price CSV to exact MPG & $/mile ledger": "car-mpg-cost-per-mile",
    "Contacts CSV/vCard with BDAY fields to annual recurring .ics calendar": "contact-birthday-ics",
    "Packed box notes to numbered room-label & fragile manifest CSV": "moving-box-manifest",
    "Family yearly photo ratings CSV to 12-month balanced album page quota": "ops-home-photo-yearbook-select",
    "Goodreads/StoryGraph/notes export to deduplicated reading log CSV": "reading-tracker-normalize",
    "Shared gas, tolls, lodging & passenger-leg CSV to exact per-person split": "roadtrip-expense-split",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "push-payload-size-lint": ('byte_len', 'has_aps'),
    "release-notes-locale-lint": ('locale', 'char_len', 'store'),
    "sw-mob-push-rich-media-cap-audit": ('size_mb', 'platform', 'is_https'),
    "testflight-tester-sync": ('emails', 'cap'),
    "board-coi-disclosure-log": ('members_n', 'signed_n'),
    "church-tithe-batch-tieout": ('cash_c', 'checks_c', 'slip_c'),
    "civic-agenda-minutes-pack": ('aye', 'nay', 'abstain'),
    "civic-precinct-canvass-csv": ('house_nums',),
    "donor-501c3-receipt-batch": ('gift_c', 'fmv_c'),
    "event-sponsor-tier-ledger": ('gross_c', 'cost_c', 'fees_c'),
    "food-pantry-fifo-audit": ('lbs', 'expired_n'),
    "fund-accounting-rollup": ('restricted', 'unrestricted'),
    "gov-np-state-charity-reg-ics": ('gifts', 'threshold'),
    "pledge-fulfillment-tracker": ('pledged', 'paid'),
    "car-mpg-cost-per-mile": ('miles', 'gallons'),
    "contact-birthday-ics": ('contacts', 'feb29_n'),
    "moving-box-manifest": ('room', 'fragile', 'items_n'),
    "ops-home-photo-yearbook-select": ('months_n', 'selected_n'),
    "reading-tracker-normalize": ('pages_list',),
    "roadtrip-expense-split": ('total_c', 'riders'),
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
    if wf == "push-payload-size-lint":
        bl, ha = f["byte_len"], f["has_aps"]
        if type(bl) is not int or bl < 0 or type(ha) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "push_ok": bl <= 4096 and ha}
    if wf == "release-notes-locale-lint":
        lc, cl, st = f["locale"], f["char_len"], f["store"]
        if not _str_ok(lc) or type(cl) is not int or cl < 0 or st not in ("play", "ios"):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "locale": lc.strip(), "within_cap": cl <= (500 if st == "play" else 4000)}
    if wf == "sw-mob-push-rich-media-cap-audit":
        sm, pf, ht = f["size_mb"], f["platform"], f["is_https"]
        if type(sm) is not int or sm < 0 or pf not in ("fcm", "apns") or type(ht) is not bool:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "media_ok": sm <= (1 if pf == "fcm" else 10) and ht}
    if wf == "testflight-tester-sync":
        em, cp = _tok_pipe(f["emails"]), f["cap"]
        if not em or type(cp) is not int or cp <= 0:
            return _fail_rec(wf)
        u = len({x.lower() for x in em})
        return {"task_id": wf, "status": "valid", "uniq_n": u, "over_cap": u > cp}
    if wf == "board-coi-disclosure-log":
        mn, sn = f["members_n"], f["signed_n"]
        if type(mn) is not int or type(sn) is not int or mn < 0 or sn < 0 or sn > mn:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_n": mn - sn, "form990_ok": mn == sn}
    if wf == "church-tithe-batch-tieout":
        ca, ck, sl = f["cash_c"], f["checks_c"], f["slip_c"]
        if any(type(v) is not int or v < 0 for v in (ca, ck, sl)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "diff_c": sl - (ca + ck), "tied": (ca + ck) == sl}
    if wf == "civic-agenda-minutes-pack":
        a, n, ab = f["aye"], f["nay"], f["abstain"]
        if any(type(v) is not int or v < 0 for v in (a, n, ab)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "passed": a > n, "total_votes": a + n + ab}
    if wf == "civic-precinct-canvass-csv":
        hn = _num_pipe(f["house_nums"])
        if not hn or any(v <= 0 for v in hn):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "odd_n": sum(1 for v in hn if v % 2), "even_n": sum(1 for v in hn if not v % 2)}
    if wf == "donor-501c3-receipt-batch":
        gc, fc = f["gift_c"], f["fmv_c"]
        if type(gc) is not int or type(fc) is not int or gc < 0 or fc < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "deductible_c": max(0, gc - fc), "irs_250_flag": gc >= 25000}
    if wf == "event-sponsor-tier-ledger":
        g, c, fe = f["gross_c"], f["cost_c"], f["fees_c"]
        if any(type(v) is not int or v < 0 for v in (g, c, fe)):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "net_c": g - c - fe}
    if wf == "food-pantry-fifo-audit":
        lb, ex = _num_pipe(f["lbs"]), f["expired_n"]
        if not lb or type(ex) is not int or ex < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "total_lb": sum(lb), "remove_n": ex}
    if wf == "fund-accounting-rollup":
        rs, un = f["restricted"], f["unrestricted"]
        if type(rs) is not int or type(un) is not int:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "net_assets": rs + un}
    if wf == "gov-np-state-charity-reg-ics":
        gf, th = f["gifts"], f["threshold"]
        if type(gf) is not int or type(th) is not int or gf < 0 or th <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "reg_required": gf >= th}
    if wf == "pledge-fulfillment-tracker":
        pl, pd = f["pledged"], f["paid"]
        if type(pl) is not int or type(pd) is not int or pl < 0 or pd < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "remaining": max(0, pl - pd), "fulfilled": pd >= pl}
    if wf == "car-mpg-cost-per-mile":
        mi, ga = f["miles"], f["gallons"]
        if type(mi) is not int or type(ga) is not int or mi < 0 or ga <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "mpg": mi // ga}
    if wf == "contact-birthday-ics":
        ct, f29 = _tok_pipe(f["contacts"]), f["feb29_n"]
        if not ct or type(f29) is not int or f29 < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "events_n": len(ct), "feb29_n": f29}
    if wf == "moving-box-manifest":
        rm, fr, it = f["room"], f["fragile"], f["items_n"]
        if not _str_ok(rm) or type(fr) is not bool or type(it) is not int or it < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "room": rm.strip().upper(), "fragile": fr, "items_n": it}
    if wf == "ops-home-photo-yearbook-select":
        mn, sn = f["months_n"], f["selected_n"]
        if type(mn) is not int or type(sn) is not int or mn <= 0 or sn < 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "full_year": mn == 12, "per_month": sn // mn}
    if wf == "reading-tracker-normalize":
        pg = _num_pipe(f["pages_list"])
        if not pg or any(v <= 0 for v in pg):
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "books_n": len(pg), "total_pages": sum(pg)}
    if wf == "roadtrip-expense-split":
        tc, rd = f["total_c"], f["riders"]
        if type(tc) is not int or type(rd) is not int or tc < 0 or rd <= 0:
            return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "per_person_c": tc // rd, "rem_c": tc % rd}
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
