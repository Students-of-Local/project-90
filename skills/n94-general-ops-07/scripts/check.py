#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-07 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Image-occlusion / TTS flashcard deck + media folder listing to missing-asset QA": "gov-edu-flashcard-media-manifest",
    "Federal Work-Study (FWS) award limits vs biweekly timesheets to remaining cap": "gov-edu-fws-award-timesheet-cap",
    "IACUC approved protocol species counts vs vivarium census log to overrun audit": "gov-edu-iacuc-animal-headcount",
    "Biosafety IBC BSL-1/2/3 lab roster CSV to bloodborne/rDNA training expiry audit": "gov-edu-ibc-biosafety-training-qa",
    "Active Incomplete ('I') grade contracts CSV to deadline & auto-F revert audit": "gov-edu-incomplete-grade-revert",
    "IRB approved-protocol registry CSV to exempt/expedited/full category & expiry .ics": "gov-edu-irb-continuing-review-ics",
    "Markdown lecture notes to source-cited Anki Q&A & cloze TSV with line anchors": "gov-edu-md-notes-to-cited-anki",
    "Sponsored-research budget lines CSV to 2 CFR 200 MTDC base & F&A indirect tie": "gov-edu-mtdc-indirect-base-calc",
    "NIH R01/modular grant budget worksheet to salary-cap, fringe & F&A tie-out": "gov-edu-nih-r01-budget-cap-tie",
    "NSF proposal budget JSON to 2-month senior-personnel cap & participant F&A check": "gov-edu-nsf-2mo-salary-partic",
    "Financial-aid offer + late outside scholarship to COA over-award reduction": "gov-edu-overaward-coa-waterfall",
    "Forwarded message ARC-Seal & ARC-AMS headers to chain integrity audit": "ops-email-arc-chain-verify",
    "SMTP DSN bounce logs CSV to hard-vs-soft bounce & suppression roster": "ops-email-bounce-suppression-csv",
    "Prospect CSV + per-mailbox daily cap to staggered send-window schedule": "ops-email-cold-sequence-throttle",
    "Active HR roster CSV vs Google/M365 group members to stale-member diff": "ops-email-distribution-list-diff",
    "DNS DKIM selector inventory + key ages to >180-day overdue rotation plan": "ops-email-dkim-key-rotation-log",
    "ISP ARF Feedback Loop reports to complainant address & campaign CSV": "ops-email-feedback-loop-fbl",
    "Sent vs received thread CSV to aged awaiting-reply & SLA-breach queue": "ops-email-followup-sla-aging",
    "Outbound HTML email body to missing alt-text, image-ratio & size QA JSON": "ops-email-html-alt-text-lint",
    "Custodian email header export + legal-hold criteria to preservation index": "ops-email-legal-hold-preserve",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "gov-edu-flashcard-media-manifest": ('refs', 'media'),
    "gov-edu-fws-award-timesheet-cap": ('award_usd', 'used_usd'),
    "gov-edu-iacuc-animal-headcount": ('approved', 'census'),
    "gov-edu-ibc-biosafety-training-qa": ('bsl', 'expired'),
    "gov-edu-incomplete-grade-revert": ('days_left', 'submitted'),
    "gov-edu-irb-continuing-review-ics": ('category', 'days_due'),
    "gov-edu-md-notes-to-cited-anki": ('cards', 'cited'),
    "gov-edu-mtdc-indirect-base-calc": ('direct_usd', 'excl_usd'),
    "gov-edu-nih-r01-budget-cap-tie": ('direct_usd', 'modular'),
    "gov-edu-nsf-2mo-salary-partic": ('months', 'partic_ok'),
    "gov-edu-overaward-coa-waterfall": ('coa_usd', 'aid_usd'),
    "ops-email-arc-chain-verify": ('hops', 'cv_state'),
    "ops-email-bounce-suppression-csv": ('dsn_codes', 'min_hard'),
    "ops-email-cold-sequence-throttle": ('prospects', 'daily_cap'),
    "ops-email-distribution-list-diff": ('hr_ids', 'grp_ids'),
    "ops-email-dkim-key-rotation-log": ('selector', 'age_days'),
    "ops-email-feedback-loop-fbl": ('reports', 'camp_id'),
    "ops-email-followup-sla-aging": ('wait_hrs', 'sla_hrs'),
    "ops-email-html-alt-text-lint": ('imgs', 'alts'),
    "ops-email-legal-hold-preserve": ('custodian', 'msg_cnt'),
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
    if slug == "gov-edu-flashcard-media-manifest":
        rf, md = _tok_pipe(data["refs"]), _tok_pipe(data["media"])
        if not rf or not md: return _fail_rec(slug)
        m = len(set(rf) - set(md))
        return {"task_id": slug, "status": "valid", "missing_cnt": m, "deck_ok": m == 0}
    if slug == "gov-edu-fws-award-timesheet-cap":
        aw, us = data["award_usd"], data["used_usd"]
        if type(aw) is not int or type(us) is not int or aw < 1 or us < 0: return _fail_rec(slug)
        r = aw - us
        return {"task_id": slug, "status": "valid", "remain_usd": r, "over_cap": r < 0}
    if slug == "gov-edu-iacuc-animal-headcount":
        ap, cn = data["approved"], data["census"]
        if type(ap) is not int or type(cn) is not int or ap < 0 or cn < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "delta": cn - ap, "overrun": cn > ap}
    if slug == "gov-edu-ibc-biosafety-training-qa":
        bs, ex = data["bsl"], data["expired"]
        if bs not in {1, 2, 3} or type(ex) is not int or ex < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "bsl": bs, "compliant": ex == 0}
    if slug == "gov-edu-incomplete-grade-revert":
        dl, sub = data["days_left"], data["submitted"]
        if type(dl) is not int or type(sub) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "revert_f": (not sub) and dl < 0}
    if slug == "gov-edu-irb-continuing-review-ics":
        cat, dd = data["category"], data["days_due"]
        if cat not in {"exempt", "expedited", "full"} or type(dd) is not int: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "category": cat, "urgent": dd <= 30}
    if slug == "gov-edu-md-notes-to-cited-anki":
        cd, ct = data["cards"], data["cited"]
        if type(cd) is not int or cd < 0 or type(ct) is not int or ct < 0 or ct > cd: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "cards": cd, "all_cited": ct == cd}
    if slug == "gov-edu-mtdc-indirect-base-calc":
        dr, ex = data["direct_usd"], data["excl_usd"]
        if type(dr) is not int or type(ex) is not int or dr < 0 or ex < 0 or ex > dr: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "mtdc_base": dr - ex}
    if slug == "gov-edu-nih-r01-budget-cap-tie":
        dr, md = data["direct_usd"], data["modular"]
        if type(dr) is not int or dr < 0 or type(md) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "modular_ok": (not md) or dr <= 250000}
    if slug == "gov-edu-nsf-2mo-salary-partic":
        mo, pk = data["months"], data["partic_ok"]
        if type(mo) is not int or mo < 0 or type(pk) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "cap_ok": mo <= 2, "partic_ok": pk}
    if slug == "gov-edu-overaward-coa-waterfall":
        ca, ai = data["coa_usd"], data["aid_usd"]
        if type(ca) is not int or type(ai) is not int or ca < 0 or ai < 0: return _fail_rec(slug)
        d = max(0, ai - ca)
        return {"task_id": slug, "status": "valid", "over_award": d, "reduce_req": d > 0}
    if slug == "ops-email-arc-chain-verify":
        hp, cv = data["hops"], data["cv_state"]
        if type(hp) is not int or hp < 1 or cv not in {"pass", "fail", "none"}: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "hops": hp, "arc_valid": cv == "pass"}
    if slug == "ops-email-bounce-suppression-csv":
        ds, mh = _num_pipe(data["dsn_codes"]), data["min_hard"]
        if not ds or type(mh) is not int or mh < 0: return _fail_rec(slug)
        h = len([x for x in ds if x >= 500])
        return {"task_id": slug, "status": "valid", "hard_cnt": h, "suppress": h >= mh}
    if slug == "ops-email-cold-sequence-throttle":
        pr, dc = data["prospects"], data["daily_cap"]
        if type(pr) is not int or type(dc) is not int or pr < 0 or dc < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "days_needed": 0 if pr == 0 else (pr + dc - 1) // dc}
    if slug == "ops-email-distribution-list-diff":
        hr, gp = _tok_pipe(data["hr_ids"]), _tok_pipe(data["grp_ids"])
        if not hr or not gp: return _fail_rec(slug)
        st = len(set(gp) - set(hr))
        return {"task_id": slug, "status": "valid", "stale_cnt": st, "clean": st == 0}
    if slug == "ops-email-dkim-key-rotation-log":
        sel, ad = data["selector"], data["age_days"]
        if not _str_ok(sel) or type(ad) is not int or ad < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "selector": sel.strip().lower(), "rotate": ad > 180}
    if slug == "ops-email-feedback-loop-fbl":
        rp, cid = data["reports"], data["camp_id"]
        if type(rp) is not int or rp < 0 or not _str_ok(cid): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "campaign": cid.strip().lower(), "alert": rp >= 5}
    if slug == "ops-email-followup-sla-aging":
        wh, sh = data["wait_hrs"], data["sla_hrs"]
        if type(wh) is not int or type(sh) is not int or wh < 0 or sh < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "breached": wh > sh, "wait_hrs": wh}
    if slug == "ops-email-html-alt-text-lint":
        im, al = data["imgs"], data["alts"]
        if type(im) is not int or type(al) is not int or im < 0 or al < 0 or al > im: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "missing_alt": im - al, "a11y_ok": im == al}
    if slug == "ops-email-legal-hold-preserve":
        cu, mc = data["custodian"], data["msg_cnt"]
        if not _str_ok(cu) or type(mc) is not int or mc < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "custodian": cu.strip().lower(), "preserved": mc}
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
