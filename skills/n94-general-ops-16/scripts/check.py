#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-16 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Verified tax lines to completed official returns, schedules, attachments and payment vouchers": "us-tax-official-form-assembly",
    "Final U.S. tax packet with every filing, signer, deadline and payment accounted for": "us-tax-signature-ready-packet",
    "Tiered electric/water usage + rate tariff to verified bill tie-out": "utility-tier-bill-verify",
    "Monthly net income + fixed/variable bills to zero-based budget JSON": "zero-based-budget-plan",
    "Signup vs self-serve cancellation DOM click-step logs to FTC click-parity QA": "cx-cancel-flow-step-parity",
    "App route manifest + component test inventory to missing empty-state view QA": "cx-empty-state-coverage-qa",
    "Customer CSV/JSON self-serve export snapshots across releases to schema compat": "cx-export-schema-compat-qa",
    "NPS detractor (0-6) responses + PM/CSM follow-up tickets to 72h close-loop QA": "cx-nps-detractor-loop-tie",
    "Marketplace registered OAuth apps JSON to broad-wildcard scope & token-TTL QA": "cx-oauth-app-scope-audit",
    "Onboarding flow variant A/B cohort CSV to Day-1 setup & Day-14 retention lift": "cx-onboarding-lift-cohort",
    "Geo-targeted privacy/consent config JSON across EU/UK/CA/US-states to rule QA": "cx-privacy-banner-region-qa",
    "Mobile OS notification pre-prompt vs system-prompt logs to opt-in conversion": "cx-push-optin-prompt-funnel",
    "Quarterly Product Review slide numbers vs BI warehouse CSV to exact parity QA": "cx-qpr-deck-metric-tieout",
    "Per-tenant per-minute QPS histogram + proposed tier limits to 429-throttled list": "cx-ratelimit-429-impact-calc",
    "Role permission matrix (Owner/Admin/Editor/Viewer) vs API route ACLs to audit": "cx-rbac-seat-matrix-check",
    "Sandbox vs production tenant feature-flag & rate-limit config JSON to drift QA": "cx-sandbox-prod-flag-parity",
    "Okta/Entra SCIM provisioning logs vs active app user seats to sync mismatch": "cx-scim-seat-sync-audit",
    "User-Agent SDK version telemetry CSV + EOL policy to outdated-caller notify": "cx-sdk-version-eol-audit",
    "Production deploy tags, merged PRs & Jira tickets CSV to SOC2 2-person trail": "cx-soc2-pr-approval-trail",
    "Administrative law docket log CSV to APA hearing notice & order SLA": "leg-alj-hearing-notice-sla",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "us-tax-official-form-assembly": ('forms', 'total_tax'),
    "us-tax-signature-ready-packet": ('filings', 'signed_n'),
    "utility-tier-bill-verify": ('kwh', 'tier1_cap'),
    "zero-based-budget-plan": ('income', 'bills'),
    "cx-cancel-flow-step-parity": ('signup_n', 'cancel_n'),
    "cx-empty-state-coverage-qa": ('routes', 'covered'),
    "cx-export-schema-compat-qa": ('old_cols', 'new_cols'),
    "cx-nps-detractor-loop-tie": ('detractors', 'closed'),
    "cx-oauth-app-scope-audit": ('scopes', 'ttl_hr'),
    "cx-onboarding-lift-cohort": ('a_pct', 'b_pct'),
    "cx-privacy-banner-region-qa": ('regions', 'optin'),
    "cx-push-optin-prompt-funnel": ('shown', 'opted'),
    "cx-qpr-deck-metric-tieout": ('deck_val', 'bi_val'),
    "cx-ratelimit-429-impact-calc": ('qps_list', 'limit'),
    "cx-rbac-seat-matrix-check": ('role_perms', 'route_req'),
    "cx-sandbox-prod-flag-parity": ('sbx_flags', 'prod_flags'),
    "cx-scim-seat-sync-audit": ('scim_ids', 'app_ids'),
    "cx-sdk-version-eol-audit": ('maj_ver', 'min_eol'),
    "cx-soc2-pr-approval-trail": ('deploys', 'approved'),
    "leg-alj-hearing-notice-sla": ('notice_days', 'min_days'),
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
    if wf == "us-tax-official-form-assembly":
        fs, tx = _tok_pipe(f["forms"]), f["total_tax"]
        if not fs or type(tx) is not int or tx < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "form_count": len(fs), "tax_due": tx}
    if wf == "us-tax-signature-ready-packet":
        fl, sg = _tok_pipe(f["filings"]), f["signed_n"]
        if not fl or type(sg) is not int or sg < 0 or sg > len(fl): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "ready": sg == len(fl), "unsigned_n": len(fl) - sg}
    if wf == "utility-tier-bill-verify":
        k, c = f["kwh"], f["tier1_cap"]
        if type(k) is not int or type(c) is not int or k < 0 or c <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "tier1_kwh": min(k, c), "tier2_kwh": max(0, k - c)}
    if wf == "zero-based-budget-plan":
        inc, bs = f["income"], _num_pipe(f["bills"])
        if type(inc) is not int or inc < 0 or not bs: return _fail_rec(wf)
        rm = inc - sum(bs)
        return {"task_id": wf, "status": "valid", "unallocated": rm, "balanced": rm == 0}
    if wf == "cx-cancel-flow-step-parity":
        su, cn = f["signup_n"], f["cancel_n"]
        if type(su) is not int or type(cn) is not int or su <= 0 or cn <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "parity_ok": cn <= su, "extra_clicks": max(0, cn - su)}
    if wf == "cx-empty-state-coverage-qa":
        rt, cv = _tok_pipe(f["routes"]), _tok_pipe(f["covered"])
        if not rt or cv is None: return _fail_rec(wf)
        ms = len(set(rt) - set(cv))
        return {"task_id": wf, "status": "valid", "missing_views": ms, "qa_pass": ms == 0}
    if wf == "cx-export-schema-compat-qa":
        oc, nc = _tok_pipe(f["old_cols"]), _tok_pipe(f["new_cols"])
        if not oc or not nc: return _fail_rec(wf)
        dr = len(set(oc) - set(nc))
        return {"task_id": wf, "status": "valid", "dropped_cols": dr, "compat_ok": dr == 0}
    if wf == "cx-nps-detractor-loop-tie":
        dt, cl = _tok_pipe(f["detractors"]), _tok_pipe(f["closed"])
        if not dt or cl is None: return _fail_rec(wf)
        op = len(set(dt) - set(cl))
        return {"task_id": wf, "status": "valid", "open_detractors": op, "loop_closed": op == 0}
    if wf == "cx-oauth-app-scope-audit":
        sc, tl = _tok_pipe(f["scopes"]), f["ttl_hr"]
        if not sc or type(tl) is not int or tl <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "has_wildcard": any("*" in x for x in sc), "ttl_ok": tl <= 24}
    if wf == "cx-onboarding-lift-cohort":
        a, b = f["a_pct"], f["b_pct"]
        if type(a) is not int or type(b) is not int or min(a, b) < 0 or max(a, b) > 100: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "lift_pp": b - a}
    if wf == "cx-privacy-banner-region-qa":
        rg, oi = _tok_pipe(f["regions"]), f["optin"]
        if not rg or type(oi) is not bool: return _fail_rec(wf)
        st = any(r.upper() in ("EU", "UK") for r in rg)
        return {"task_id": wf, "status": "valid", "banner_ok": (not st) or oi}
    if wf == "cx-push-optin-prompt-funnel":
        sh, op = f["shown"], f["opted"]
        if type(sh) is not int or type(op) is not int or sh <= 0 or op < 0 or op > sh: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "optin_pct": (op * 100) // sh}
    if wf == "cx-qpr-deck-metric-tieout":
        dv, bv = f["deck_val"], f["bi_val"]
        if type(dv) is not int or type(bv) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "delta": dv - bv, "parity": dv == bv}
    if wf == "cx-ratelimit-429-impact-calc":
        qs, lm = _num_pipe(f["qps_list"]), f["limit"]
        if not qs or type(lm) is not int or lm <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "throttled_n": sum(1 for q in qs if q > lm)}
    if wf == "cx-rbac-seat-matrix-check":
        rp, rr = _tok_pipe(f["role_perms"]), _tok_pipe(f["route_req"])
        if not rp or not rr: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "authorized": set(rr).issubset(set(rp))}
    if wf == "cx-sandbox-prod-flag-parity":
        sf, pf = _tok_pipe(f["sbx_flags"]), _tok_pipe(f["prod_flags"])
        if not sf or not pf: return _fail_rec(wf)
        dr = len(set(sf) ^ set(pf))
        return {"task_id": wf, "status": "valid", "drift_count": dr, "in_sync": dr == 0}
    if wf == "cx-scim-seat-sync-audit":
        si, ai = _tok_pipe(f["scim_ids"]), _tok_pipe(f["app_ids"])
        if not si or ai is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_app": len(set(si) - set(ai)), "extra_app": len(set(ai) - set(si))}
    if wf == "cx-sdk-version-eol-audit":
        mv, me = f["maj_ver"], f["min_eol"]
        if type(mv) is not int or type(me) is not int or mv < 0 or me < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "eol_flag": mv < me}
    if wf == "cx-soc2-pr-approval-trail":
        dp, ap = _tok_pipe(f["deploys"]), _tok_pipe(f["approved"])
        if not dp or ap is None: return _fail_rec(wf)
        un = len(set(dp) - set(ap))
        return {"task_id": wf, "status": "valid", "unapproved_n": un, "soc2_ok": un == 0}
    nd, md = f["notice_days"], f["min_days"]
    if type(nd) is not int or type(md) is not int or nd < 0 or md <= 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "sla_ok": nd >= md, "shortfall": max(0, md - nd)}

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
