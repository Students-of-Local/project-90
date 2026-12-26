#!/usr/bin/env python3
"""Independent clean-room verifier for n93-legal-comp-04 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Jamf/Intune device inventory CSV to encryption, EDR & OS-patch compliance": "leg-mdm-endpoint-posture-audit",
    "Vault/AWS Secrets Manager metadata CSV to >90d rotation & static-key audit": "leg-secrets-rotation-cadence",
    "Datacenter badge-swipe CSV vs approved visitor tickets to unescorted audit": "leg-dc-visitor-badge-reconcile",
    "Business Impact Analysis CSV + dependency graph to Tier-0 RTO consistency": "leg-bia-critical-tier-audit",
    "Incident escalation & regulator contact CSV to 90-day verification audit": "leg-crisis-contact-roster-fresh",
    "Weighted domain maturity scores CSV to CMMI/NIST composite score JSON": "leg-cyber-maturity-rollup",
    "Domain DNS TXT/MX dump to SPF, DKIM, DMARC p=reject & BIMI compliance JSON": "leg-email-dmarc-bimi-audit",
    "SaaS app auth config CSV + Okta app roster to local-password bypass audit": "leg-saas-sso-local-bypass",
    "Installed endpoint software CSV vs license entitlements to compliance diff": "leg-sam-license-trueup-audit",
    "Decommissioned laptop asset CSV vs ITAD wipe/shred certs to serial gap": "leg-itad-serial-custody-audit",
    "Temporary firewall exception CSV to expired rule & missing-ticket audit": "leg-firewall-rule-expiry-audit",
    "P1/P2 security incident tickets CSV to 5-day postmortem & action SLA": "leg-soc2-incident-postmortem",
    "IdP/VPN auth logs + MDM device posture CSV to unmanaged-device login": "leg-zero-trust-device-posture",
    "Clean-room SQL query template set to min-aggregation-threshold lint": "leg-data-clean-room-reid-audit",
    "Biometric privacy notice & release text to Illinois BIPA 5-element audit": "leg-bipa-biometric-policy-lint",
    "Active litigation-hold custodian CSV vs scheduled retention purge queue": "leg-legal-hold-purge-conflict",
    "Federal agency IT system metadata to OMB M-03-22 PIA & SORN checklist": "leg-omb-m0322-sorn-pia-audit",
    "OSHA Form 300 injury log CSV + hours worked to 300A & TRIR/DART math": "leg-osha-300a-trir-dart-calc",
    "VPAT 2.5 ACR Markdown/DOCX table to WCAG 2.1 AA / Section 508 audit": "leg-ada-508-vpat-conformance",
    "Covered-associate political donations CSV vs public-fund mandate dates": "leg-pay-to-play-20645-audit",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "leg-mdm-endpoint-posture-audit": ('devices', 'compliant'),
    "leg-secrets-rotation-cadence": ('secret_id', 'age_days'),
    "leg-dc-visitor-badge-reconcile": ('swipes', 'approved'),
    "leg-bia-critical-tier-audit": ('rto_hrs', 'max_hrs'),
    "leg-crisis-contact-roster-fresh": ('roster_id', 'age_days'),
    "leg-cyber-maturity-rollup": ('score_a', 'score_b'),
    "leg-email-dmarc-bimi-audit": ('dmarc_pol', 'has_bimi'),
    "leg-saas-sso-local-bypass": ('app_name', 'sso_only'),
    "leg-sam-license-trueup-audit": ('installed', 'licensed'),
    "leg-itad-serial-custody-audit": ('assets', 'certs'),
    "leg-firewall-rule-expiry-audit": ('rule_id', 'days_left'),
    "leg-soc2-incident-postmortem": ('sev', 'days_taken'),
    "leg-zero-trust-device-posture": ('logins', 'managed'),
    "leg-data-clean-room-reid-audit": ('min_k', 'req_k'),
    "leg-bipa-biometric-policy-lint": ('elements_n', 'has_consent'),
    "leg-legal-hold-purge-conflict": ('held', 'purge_q'),
    "leg-omb-m0322-sorn-pia-audit": ('has_pia', 'has_sorn'),
    "leg-osha-300a-trir-dart-calc": ('cases', 'hours_k'),
    "leg-ada-508-vpat-conformance": ('criteria_n', 'pass_n'),
    "leg-pay-to-play-20645-audit": ('amt_usd', 'limit_usd'),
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
    if wf == "leg-mdm-endpoint-posture-audit":
        dv, cp = f["devices"], f["compliant"]
        if type(dv) is not int or type(cp) is not int or dv <= 0 or cp < 0 or cp > dv: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pct_compliant": (cp * 100) // dv}
    if wf == "leg-secrets-rotation-cadence":
        sid, ag = f["secret_id"], f["age_days"]
        if not _str_ok(sid) or type(ag) is not int or ag < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "secret_id": sid.strip(), "overdue": ag > 90}
    if wf == "leg-dc-visitor-badge-reconcile":
        sw, ap = _tok_pipe(f["swipes"]), _tok_pipe(f["approved"])
        if not sw or ap is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unescorted": len(set(sw) - set(ap))}
    if wf == "leg-bia-critical-tier-audit":
        r, m = f["rto_hrs"], f["max_hrs"]
        if type(r) is not int or type(m) is not int or r < 0 or m <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "rto_ok": r <= m}
    if wf == "leg-crisis-contact-roster-fresh":
        rid, ag = f["roster_id"], f["age_days"]
        if not _str_ok(rid) or type(ag) is not int or ag < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "roster_id": rid.strip(), "stale": ag > 90}
    if wf == "leg-cyber-maturity-rollup":
        a, b = f["score_a"], f["score_b"]
        if type(a) is not int or type(b) is not int or not (0 <= a <= 5) or not (0 <= b <= 5): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "avg_x10": (a + b) * 5}
    if wf == "leg-email-dmarc-bimi-audit":
        dp, bm = f["dmarc_pol"], f["has_bimi"]
        if dp not in ("none", "quarantine", "reject") or type(bm) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "strict_ok": dp == "reject" and bm}
    if wf == "leg-saas-sso-local-bypass":
        an, so = f["app_name"], f["sso_only"]
        if not _str_ok(an) or type(so) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "app_name": an.strip(), "bypass_risk": not so}
    if wf == "leg-sam-license-trueup-audit":
        ins, lic = f["installed"], f["licensed"]
        if type(ins) is not int or type(lic) is not int or ins < 0 or lic < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "shortfall": max(0, ins - lic)}
    if wf == "leg-itad-serial-custody-audit":
        as_, ct = _tok_pipe(f["assets"]), _tok_pipe(f["certs"])
        if not as_ or ct is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "missing_certs": len(set(as_) - set(ct))}
    if wf == "leg-firewall-rule-expiry-audit":
        rid, dl = f["rule_id"], f["days_left"]
        if not _str_ok(rid) or type(dl) is not int: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "rule_id": rid.strip(), "expired": dl < 0}
    if wf == "leg-soc2-incident-postmortem":
        sv, dy = f["sev"], f["days_taken"]
        if sv not in ("P1", "P2") or type(dy) is not int or dy < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "sla_ok": dy <= 5}
    if wf == "leg-zero-trust-device-posture":
        lg, mg = _tok_pipe(f["logins"]), _tok_pipe(f["managed"])
        if not lg or mg is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "unmanaged_n": len(set(lg) - set(mg))}
    if wf == "leg-data-clean-room-reid-audit":
        mk, rk = f["min_k"], f["req_k"]
        if type(mk) is not int or type(rk) is not int or mk < 0 or rk <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "k_ok": mk >= rk}
    if wf == "leg-bipa-biometric-policy-lint":
        en, hc = f["elements_n"], f["has_consent"]
        if type(en) is not int or en < 0 or type(hc) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "bipa_ok": en >= 5 and hc}
    if wf == "leg-legal-hold-purge-conflict":
        hd, pq = _tok_pipe(f["held"]), _tok_pipe(f["purge_q"])
        if not hd or pq is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "conflict_count": len(set(hd) & set(pq))}
    if wf == "leg-omb-m0322-sorn-pia-audit":
        p, s = f["has_pia"], f["has_sorn"]
        if type(p) is not bool or type(s) is not bool: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "omb_ok": p and s}
    if wf == "leg-osha-300a-trir-dart-calc":
        cs, hk = f["cases"], f["hours_k"]
        if type(cs) is not int or type(hk) is not int or cs < 0 or hk <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "trir_x100": (cs * 20000) // hk}
    if wf == "leg-ada-508-vpat-conformance":
        cn, pn = f["criteria_n"], f["pass_n"]
        if type(cn) is not int or type(pn) is not int or cn <= 0 or pn < 0 or pn > cn: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "pass_pct": (pn * 100) // cn}
    if wf == "leg-pay-to-play-20645-audit":
        am, lm = f["amt_usd"], f["limit_usd"]
        if type(am) is not int or type(lm) is not int or am < 0 or lm <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "violation": am > lm}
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
