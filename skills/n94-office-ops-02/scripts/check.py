#!/usr/bin/env python3
"""Independent clean-room verifier for n94-office-ops-02 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Search campaign Impression Share & Lost IS (Budget/Rank) CSV to opportunity map": "cx-ppc-impr-share-loss-audit",
    "SMS/MMS campaign copy + subscriber TZ CSV to GSM-7 segment count & TCPA hours": "cx-sms-tcpa-gsm7-char-audit",
    "ESP SMTP bounce logs (550/421/554) to hard-suppress vs retryable-soft taxonomy": "cx-smtp-bounce-code-classify",
    "Organic social video/image batch + SRT captions to platform spec & timing QA": "cx-social-asset-spec-srt-qa",
    "New blog/landing launch URLs metadata dump to OG image bytes & canonical match": "cx-social-og-preview-cache-qa",
    "Conversion event JSON payloads to required value/currency/dedup-id lint": "meta-og-pixel-event-audit",
    "Team action-item tracker CSV to overdue, due-this-week & blocked rollup": "action-log-overdue-digest",
    "Multi-committee meeting minutes to unified cross-team action tracker CSV": "committee-minutes-actions",
    "Meeting/thread decision notes to numbered MADR/ADR Markdown record": "decision-log-adr-format",
    "Folder tree + file headers to auto-linked Markdown directory INDEX.md": "directory-readme-index-gen",
    "IT/AV gear check-out/check-in log CSV to overdue & custody-status JSON": "equipment-checkout-ledger",
    "Issued invoice CSV to sequential gap, duplicate-ID & void-check report": "invoice-numbering-gap-audit",
    "Monthly supply closet count + par levels to vendor-grouped cart CSV": "office-supply-reorder-csv",
    "Enter digitized data into electronic prepress system computer memory, using scanner, camera, keyboard, or mouse": "onet-2821-enter-digitized-data-electronic-prepress",
    "Enter data, such as coordinates of images and color specifications": "onet-2828-enter-data-coordinates-images-color",
    "Customer 5-digit ZIP CSV + HUD crosswalk to validated FIPS county rollup": "ops-csv-zip-fips-county-map",
    "Word document tracked-changes XML to author edit & unresolved comment CSV": "ops-docx-track-changes-ledger",
    "Employee manager-ID CSV to cycle-free org tree & span-of-control metrics": "ops-hr-orgchart-span-control",
    "Recurring .ics VEVENT + IANA TZID to DST-safe UTC occurrence CSV": "ops-ics-rrule-dst-expand",
    "Conditional mail-merge template + CSV to branch-coverage & leak audit": "ops-mail-merge-cond-branches",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "cx-ppc-impr-share-loss-audit": ('impr_pct', 'lost_bud'),
    "cx-sms-tcpa-gsm7-char-audit": ('chars', 'send_hr'),
    "cx-smtp-bounce-code-classify": ('code', 'retry_ok'),
    "cx-social-asset-spec-srt-qa": ('dur_sec', 'has_srt'),
    "cx-social-og-preview-cache-qa": ('img_kb', 'canon_ok'),
    "meta-og-pixel-event-audit": ('currency', 'has_id'),
    "action-log-overdue-digest": ('due_days', 'blocked'),
    "committee-minutes-actions": ('owners', 'item_cnt'),
    "decision-log-adr-format": ('adr_num', 'status'),
    "directory-readme-index-gen": ('files', 'has_hdr'),
    "equipment-checkout-ledger": ('days_out', 'max_days'),
    "invoice-numbering-gap-audit": ('inv_nums', 'void_cnt'),
    "office-supply-reorder-csv": ('on_hand', 'par_lvl'),
    "onet-2821-enter-digitized-data-electronic-prepress": ('src_dev', 'dpi'),
    "onet-2828-enter-data-coordinates-images-color": ('coords', 'color_mode'),
    "ops-csv-zip-fips-county-map": ('zip_code', 'fips'),
    "ops-docx-track-changes-ledger": ('edits', 'open_cmt'),
    "ops-hr-orgchart-span-control": ('reports', 'has_cycle'),
    "ops-ics-rrule-dst-expand": ('tzid', 'count'),
    "ops-mail-merge-cond-branches": ('branches', 'hit_cnt'),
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
    if slug == "cx-ppc-impr-share-loss-audit":
        ip, lb = data["impr_pct"], data["lost_bud"]
        if type(ip) is not int or type(lb) is not int or ip < 0 or ip > 100 or lb < 0 or lb > 100: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "lost_rank": max(0, 100 - ip - lb), "bud_capped": lb >= 20}
    if slug == "cx-sms-tcpa-gsm7-char-audit":
        ch, hr = data["chars"], data["send_hr"]
        if type(ch) is not int or type(hr) is not int or ch < 1 or hr < 0 or hr > 23: return _fail_rec(slug)
        sg = (ch + 159) // 160 if ch <= 160 else (ch + 152) // 153
        return {"task_id": slug, "status": "valid", "segments": sg, "tcpa_ok": 8 <= hr < 21}
    if slug == "cx-smtp-bounce-code-classify":
        cd, ro = data["code"], data["retry_ok"]
        if type(cd) is not int or cd < 200 or cd > 599 or type(ro) is not bool: return _fail_rec(slug)
        k = "hard" if cd >= 500 else ("soft" if cd >= 400 else "ok")
        return {"task_id": slug, "status": "valid", "kind": k, "suppress": k == "hard"}
    if slug == "cx-social-asset-spec-srt-qa":
        ds, hs = data["dur_sec"], data["has_srt"]
        if type(ds) is not int or ds < 1 or type(hs) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "dur_sec": ds, "ready": hs and ds <= 90}
    if slug == "cx-social-og-preview-cache-qa":
        kb, co = data["img_kb"], data["canon_ok"]
        if type(kb) is not int or kb < 0 or type(co) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "size_ok": kb <= 500, "canon_ok": co}
    if slug == "meta-og-pixel-event-audit":
        cu, hi = data["currency"], data["has_id"]
        if not _str_ok(cu) or len(cu.strip()) != 3 or type(hi) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "currency": cu.strip().upper(), "dedup_ok": hi}
    if slug == "action-log-overdue-digest":
        dd, bl = data["due_days"], data["blocked"]
        if type(dd) is not int or type(bl) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "overdue": dd < 0, "escalate": dd < 0 or bl}
    if slug == "committee-minutes-actions":
        ow, ic = _tok_pipe(data["owners"]), data["item_cnt"]
        if not ow or type(ic) is not int or ic < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "owner_cnt": len(ow), "item_cnt": ic}
    if slug == "decision-log-adr-format":
        an, st = data["adr_num"], data["status"]
        if type(an) is not int or an < 1 or st not in {"proposed", "accepted", "superseded"}: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "adr_id": f"ADR-{an:04d}", "status_lbl": st}
    if slug == "directory-readme-index-gen":
        fs, hh = _tok_pipe(data["files"]), data["has_hdr"]
        if not fs or type(hh) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "file_cnt": len(fs), "index_ok": hh}
    if slug == "equipment-checkout-ledger":
        do, md = data["days_out"], data["max_days"]
        if type(do) is not int or type(md) is not int or do < 0 or md < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "overdue": do > md, "over_by": max(0, do - md)}
    if slug == "invoice-numbering-gap-audit":
        ns, vc = _num_pipe(data["inv_nums"]), data["void_cnt"]
        if not ns or type(vc) is not int or vc < 0: return _fail_rec(slug)
        u = sorted(set(ns))
        g = (u[-1] - u[0] + 1) - len(u)
        return {"task_id": slug, "status": "valid", "gap_cnt": g, "dupes": len(ns) - len(u)}
    if slug == "office-supply-reorder-csv":
        oh, pl = data["on_hand"], data["par_lvl"]
        if type(oh) is not int or type(pl) is not int or oh < 0 or pl < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "order_qty": max(0, pl - oh), "reorder": oh < pl}
    if slug == "onet-2821-enter-digitized-data-electronic-prepress":
        sd, dp = data["src_dev"], data["dpi"]
        if sd not in {"scanner", "camera", "keyboard", "mouse"} or type(dp) is not int or dp < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "src_dev": sd, "print_ok": dp >= 300}
    if slug == "onet-2828-enter-data-coordinates-images-color":
        cs, cm = _num_pipe(data["coords"]), data["color_mode"]
        if not cs or cm not in {"CMYK", "RGB", "GRAY"}: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "coord_cnt": len(cs), "color_mode": cm}
    if slug == "ops-csv-zip-fips-county-map":
        zc, fp = data["zip_code"], data["fips"]
        if not _str_ok(zc) or not _ascii_int(zc.strip()) or len(zc.strip()) != 5 or not _str_ok(fp): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "zip": zc.strip(), "fips": fp.strip()}
    if slug == "ops-docx-track-changes-ledger":
        ed, oc = data["edits"], data["open_cmt"]
        if type(ed) is not int or type(oc) is not int or ed < 0 or oc < 0: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "edits": ed, "clean": oc == 0}
    if slug == "ops-hr-orgchart-span-control":
        rp, hc = data["reports"], data["has_cycle"]
        if type(rp) is not int or rp < 0 or type(hc) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "span": rp, "tree_ok": not hc}
    if slug == "ops-ics-rrule-dst-expand":
        tz, ct = data["tzid"], data["count"]
        if not _str_ok(tz) or type(ct) is not int or ct < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "tzid": tz.strip(), "count": ct}
    if slug == "ops-mail-merge-cond-branches":
        br, hc = data["branches"], data["hit_cnt"]
        if type(br) is not int or type(hc) is not int or br < 1 or hc < 0 or hc > br: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "cov_pct": (hc * 100) // br, "full_cov": hc == br}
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
