#!/usr/bin/env python3
"""Independent clean-room verifier for n93-legal-comp-02 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Agency PO lines vs GSA Schedule / NASPO price-list CSV to overcharge audit": "leg-gsa-naspo-price-ceiling",
    "Federal contract packet + SF-LLL disclosure to Byrd Amendment audit JSON": "leg-byrd-lobbying-cert-check",
    "Prime contractor spend CSV vs DBE/WBE/SDVOSB goals to attainment % JSON": "leg-dbe-sdvosb-goal-reconcile",
    "Utility/cable gross-receipts CSV + franchise ordinance to fee remittance JSON": "leg-municipal-franchise-fee",
    "Vendor bid disclosures + former-official roster to cooling-off audit JSON": "leg-procurement-coi-coolingoff",
    "Subrecipient federal expenditure CSV to $1M Single Audit risk tier JSON": "leg-grant-single-audit-screen",
    "Public union CBA text + employee seniority CSV to step-raise & longevity": "leg-municipal-cba-step-pay",
    "Agency/nonprofit exemption certificates + invoice CSV to tax-exempt audit": "leg-gov-tax-exempt-cert-audit",
    "GovCon GL expense CSV to FAR Part 31 unallowable cost segregation JSON": "leg-dcaa-unallowable-cost-flag",
    "RFP debriefing & award notice dates to 5d/10d GAO protest & CICA stay .ics": "leg-bid-protest-gao-clock",
    "Sealed RFP bid submissions + mandatory checklist to responsive/reject JSON": "leg-municipal-rfp-responsiveness",
    "Economic-development PILOT agreement + headcount CSV to clawback check": "leg-municipal-tax-abatement-kpi",
    "GDPR DSAR intake log CSV to 1-month & Art. 12(3) 2-month extension .ics": "leg-gdpr-dsar-extension-calc",
    "CCPA/CPRA privacy ticket log CSV to 10-biz-day ack & 45-day SLA audit": "leg-cpra-dsar-clock-audit",
    "Erasure queue CSV + legal-hold & tax-retention flags to safe purge plan": "leg-dsar-legal-hold-filter",
    "Sensitive-PI opt-out events CSV vs downstream CRM/ad webhook logs diff": "leg-spi-limit-use-propagate",
    "CMP banner DOM & button-metrics JSON to symmetric consent-UX audit": "leg-dark-pattern-consent-audit",
    "Email, SMS & web CMP consent logs CSV to timestamped latest-wins table": "leg-preference-center-merge",
    "Controller RoPA CSV/JSON inventory to GDPR Article 30(1) gap report": "leg-ropa-art30-controller-lint",
    "Retention schedule CSV vs S3/GCS Terraform lifecycle JSON to TTL drift": "leg-s3-retention-lifecycle-sync",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "leg-gsa-naspo-price-ceiling": ('po_c', 'ceil_c'),
    "leg-byrd-lobbying-cert-check": ('award_c', 'sflll'),
    "leg-dbe-sdvosb-goal-reconcile": ('sub_c', 'tot_c', 'goal_pct'),
    "leg-municipal-franchise-fee": ('gross_c', 'rate_pct'),
    "leg-procurement-coi-coolingoff": ('bidders', 'former'),
    "leg-grant-single-audit-screen": ('exp_c',),
    "leg-municipal-cba-step-pay": ('years', 'base_c'),
    "leg-gov-tax-exempt-cert-audit": ('inv_ids', 'cert_ids'),
    "leg-dcaa-unallowable-cost-flag": ('cats',),
    "leg-bid-protest-gao-clock": ('days_since',),
    "leg-municipal-rfp-responsiveness": ('items', 'req_items'),
    "leg-municipal-tax-abatement-kpi": ('actual_hc', 'min_hc'),
    "leg-gdpr-dsar-extension-calc": ('days_open', 'extended'),
    "leg-cpra-dsar-clock-audit": ('ack_d', 'close_d'),
    "leg-dsar-legal-hold-filter": ('req_ids', 'hold_ids'),
    "leg-spi-limit-use-propagate": ('optouts', 'synced'),
    "leg-dark-pattern-consent-audit": ('accept_px', 'reject_px'),
    "leg-preference-center-merge": ('channels', 'opted_in'),
    "leg-ropa-art30-controller-lint": ('attrs',),
    "leg-s3-retention-lifecycle-sync": ('pol_d', 'tf_d'),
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



_C_UNALLOW = {"alcohol", "entertainment", "lobbying", "fines"}

def _expected_render(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "leg-gsa-naspo-price-ceiling":
        po, cl = f["po_c"], f["ceil_c"]
        if type(po) is not int or type(cl) is not int or po < 0 or cl <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "over_c": max(0, po - cl), "ok": po <= cl}
    if wf == "leg-byrd-lobbying-cert-check":
        aw, sf = f["award_c"], f["sflll"]
        if type(aw) is not int or aw < 0 or type(sf) is not bool: return _fail_rec(wf)
        rq = aw >= 10000000
        return {"task_id": wf, "status": "valid", "required": rq, "ok": (not rq) or sf}
    if wf == "leg-dbe-sdvosb-goal-reconcile":
        sb, tt, gp = f["sub_c"], f["tot_c"], f["goal_pct"]
        if any(type(x) is not int for x in (sb, tt, gp)) or tt <= 0 or sb < 0 or gp < 0 or gp > 100: return _fail_rec(wf)
        at = (sb * 100) // tt
        return {"task_id": wf, "status": "valid", "att_pct": at, "met": at >= gp}
    if wf == "leg-municipal-franchise-fee":
        gr, rt = f["gross_c"], f["rate_pct"]
        if type(gr) is not int or type(rt) is not int or gr < 0 or rt < 0 or rt > 20: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "fee_c": (gr * rt + 50) // 100}
    if wf == "leg-procurement-coi-coolingoff":
        bd, fm = _tok_pipe(f["bidders"]), _tok_pipe(f["former"])
        if bd is None or fm is None: return _fail_rec(wf)
        ht = sorted(set(bd) & set(fm))
        return {"task_id": wf, "status": "valid", "conflicts": ht, "ok": not ht}
    if wf == "leg-grant-single-audit-screen":
        ex = _num_pipe(f["exp_c"])
        if ex is None or any(x < 0 for x in ex): return _fail_rec(wf)
        tot = sum(ex)
        return {"task_id": wf, "status": "valid", "total_c": tot, "single_audit": tot >= 100000000}
    if wf == "leg-municipal-cba-step-pay":
        yr, bs = f["years"], f["base_c"]
        if type(yr) is not int or type(bs) is not int or yr < 0 or bs <= 0: return _fail_rec(wf)
        st = min(yr, 10)
        return {"task_id": wf, "status": "valid", "step": st, "pay_c": bs + st * 200000}
    if wf == "leg-gov-tax-exempt-cert-audit":
        iv, ct = _tok_pipe(f["inv_ids"]), _tok_pipe(f["cert_ids"])
        if iv is None or ct is None: return _fail_rec(wf)
        ms = sorted(set(iv) - set(ct))
        return {"task_id": wf, "status": "valid", "missing": ms, "ok": not ms}
    if wf == "leg-dcaa-unallowable-cost-flag":
        cs = _tok_pipe(f["cats"])
        if cs is None: return _fail_rec(wf)
        bd = sorted({c.lower() for c in cs if c.lower() in _C_UNALLOW})
        return {"task_id": wf, "status": "valid", "unallowable": bd, "ok": not bd}
    if wf == "leg-bid-protest-gao-clock":
        dy = f["days_since"]
        if type(dy) is not int or dy < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "stay_ok": dy <= 5, "timely": dy <= 10}
    if wf == "leg-municipal-rfp-responsiveness":
        it, rq = _tok_pipe(f["items"]), _tok_pipe(f["req_items"])
        if it is None or rq is None: return _fail_rec(wf)
        ms = sorted(set(rq) - set(it))
        return {"task_id": wf, "status": "valid", "missing": ms, "responsive": not ms}
    if wf == "leg-municipal-tax-abatement-kpi":
        ac, mn = f["actual_hc"], f["min_hc"]
        if type(ac) is not int or type(mn) is not int or ac < 0 or mn <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "shortfall": max(0, mn - ac), "clawback": ac < mn}
    if wf == "leg-gdpr-dsar-extension-calc":
        do, ex = f["days_open"], f["extended"]
        if type(do) is not int or do < 0 or type(ex) is not bool: return _fail_rec(wf)
        cp = 90 if ex else 30
        return {"task_id": wf, "status": "valid", "cap_d": cp, "overdue": do > cp}
    if wf == "leg-cpra-dsar-clock-audit":
        ak, cl = f["ack_d"], f["close_d"]
        if type(ak) is not int or type(cl) is not int or ak < 0 or cl < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ack_ok": ak <= 10, "close_ok": cl <= 45}
    if wf == "leg-dsar-legal-hold-filter":
        rq, hl = _tok_pipe(f["req_ids"]), _tok_pipe(f["hold_ids"])
        if rq is None or hl is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "purge": sorted(set(rq) - set(hl)), "held": len(set(rq) & set(hl))}
    if wf == "leg-spi-limit-use-propagate":
        op, sy = _tok_pipe(f["optouts"]), _tok_pipe(f["synced"])
        if op is None or sy is None: return _fail_rec(wf)
        ms = sorted(set(op) - set(sy))
        return {"task_id": wf, "status": "valid", "unsynced": ms, "ok": not ms}
    if wf == "leg-dark-pattern-consent-audit":
        ap, rp = f["accept_px"], f["reject_px"]
        if type(ap) is not int or type(rp) is not int or ap <= 0 or rp <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "symmetric": ap == rp, "diff_px": ap - rp}
    if wf == "leg-preference-center-merge":
        ch, oi = _tok_pipe(f["channels"]), _tok_pipe(f["opted_in"])
        if ch is None or oi is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "opted_out": sorted(set(ch) - set(oi)), "active_n": len(set(ch) & set(oi))}
    if wf == "leg-ropa-art30-controller-lint":
        at = _tok_pipe(f["attrs"])
        if at is None: return _fail_rec(wf)
        ms = sorted({"purpose", "categories", "retention"} - set(at))
        return {"task_id": wf, "status": "valid", "missing": ms, "ok": not ms}
    if wf == "leg-s3-retention-lifecycle-sync":
        pd, td = f["pol_d"], f["tf_d"]
        if type(pd) is not int or type(td) is not int or pd <= 0 or td <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "drift": pd != td, "delta_d": td - pd}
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
