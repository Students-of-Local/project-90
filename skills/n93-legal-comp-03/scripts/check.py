#!/usr/bin/env python3
"""Independent checker for n93-legal-comp-03."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'de-identified clinical dataset csv to safe harbor 18-identifier scan': 'leg-hipaa-safeharbor-csv-audit', 'workspace/entra oauth grant csv + approved app list to risk register': 'leg-shadow-oauth-app-triage', 'cloud drive/sharepoint file inventory csv to missing sensitivity label': 'leg-drive-label-coverage-audit', 'pseudonymization key-vault metadata csv to key-separation & rotation audit': 'leg-pseudo-salt-rotation-audit', 'audit control population counts csv to aicpa soc 2 sampling plan json': 'leg-soc2-sample-size-calc', 'merged github pr json + jira ticket csv to soc 2 cc8.1 parity report': 'leg-soc2-pr-change-mgmt-tieout', 'idp/aws user entitlements csv + manager signoffs to soc 2 uar audit': 'leg-soc2-quarterly-uar-audit', 'critical vendor register csv + soc 2 report dates to 365d overdue audit': 'leg-soc2-vendor-annual-review', 'enterprise risk register csv to inherent/residual score & owner lint json': 'leg-soc2-risk-register-math', 'active employee roster csv vs lms policy-ack csv to 100% completion diff': 'leg-soc2-policy-ack-reconcile', 'iso 27001:2022 statement of applicability csv to 93-control gap report': 'leg-iso27001-soa-93-audit', 'hipaa security rule matrix csv to required vs addressable audit json': 'leg-hipaa-safeguard-eval-lint', 'covered-entity workforce csv + hipaa lms log to annual compliance audit': 'leg-hipaa-training-sanction-log', 'ephi asset inventory csv vs security risk analysis rows to coverage audit': 'leg-hipaa-sra-ephi-coverage', 'nist csf 2.0 subcategory assessment csv to tier gap & priority json': 'leg-nist-csf-2-tier-gap', 'nis2 security incident log csv to 24h early-warning & 72h csirt clock': 'leg-nis2-24h-72h-notice-calc', 'erp/github/aws user-role csv + sod rule pairs to segregation conflict json': 'leg-sox-sod-conflict-matrix', 'cash/wire transaction alerts csv to $10k structuring & 30d sar deadline': 'leg-aml-structuring-sar-clock', 'sanctions alert queue csv + sdn export to fuzzy score & signoff audit': 'leg-ofac-sdn-disposition-audit', 'broker-dealer archive manifest json to finra 4511 / 17a-4 worm check': 'leg-finra-17a4-worm-audit'}
_HEAD_RX = re.compile(r"^(?:(?:Subject|Ticket|Work Request):\s*|Memo\s*-\s*)(.+?)\s*$", re.IGNORECASE)
_BUL_RX = re.compile(r"^-\s*([a-z][a-z0-9_]*):\s*(.*?)\s*$")
_INT_RX = re.compile(r"^-?[0-9]+$")


def _ok_i(v: Any) -> bool:
    return type(v) is int

def _ctrl_hit(s: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in s)

def _ok_s(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0 and not _ctrl_hit(v)

def _err(tid: str) -> dict[str, Any]:
    out = {"status": "invalid", "error": "bad_input", "task_id": tid}
    return out

def _need(tid: str, missing: list[str]) -> dict[str, Any]:
    out = {"missing": sorted(missing), "status": "needs_more_data", "task_id": tid}
    return out

def _to_int(s: str) -> int | None:
    neg = s.startswith("-")
    dg = s[1:] if neg else s
    if len(dg) == 0:
        return None
    for ch in dg:
        if ch < "0" or ch > "9":
            return None
    val = int(dg)
    return -val if neg else val

def _items(raw: str) -> list[str] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    return parts

def _tbl(raw: str, sep: str = ":", width: int = 2) -> list[list[str]] | None:
    parts = [seg.strip() for seg in raw.split("|")]
    if len(parts) == 0 or any(len(seg) == 0 for seg in parts):
        return None
    out: list[list[str]] = []
    for p in parts:
        cols = p.split(sep)
        if len(cols) != width or any(not c.strip() for c in cols):
            return None
        out.append([c.strip() for c in cols])
    return out

def _cycle_found(pairs: list[list[str]]) -> bool:
    adj: dict[str, list[str]] = {}
    nodes: set[str] = set()
    for a, b in pairs:
        adj.setdefault(a, []).append(b)
        nodes.add(a)
        nodes.add(b)
    st: dict[str, int] = {}
    for start in nodes:
        if st.get(start, 0) != 0:
            continue
        stack: list[tuple[str, int]] = [(start, 0)]
        st[start] = 1
        while stack:
            u, idx = stack[-1]
            nbrs = adj.get(u, [])
            if idx < len(nbrs):
                stack[-1] = (u, idx + 1)
                v = nbrs[idx]
                c = st.get(v, 0)
                if c == 1:
                    return True
                if c == 0:
                    st[v] = 1
                    stack.append((v, 0))
            else:
                st[u] = 2
                stack.pop()
    return False


def _v_safeharbor(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["scan_flags"]
    if not _ok_s(raw): return _err("leg-hipaa-safeharbor-csv-audit")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-hipaa-safeharbor-csv-audit")
    hits = sum(1 for _, st in rs if st.lower() == "hit")
    return {"task_id": "leg-hipaa-safeharbor-csv-audit", "status": "valid", "compliant": hits == 0, "total_flags": hits}

def _v_oauth(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["grants"]
    if not _ok_s(raw): return _err("leg-shadow-oauth-app-triage")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-shadow-oauth-app-triage")
    shad = sum(1 for _, st in rs if st.lower() != "ok")
    return {"task_id": "leg-shadow-oauth-app-triage", "status": "valid", "shadow_cnt": shad, "risk": shad > 0}

def _v_label(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["labels"]
    if not _ok_s(raw): return _err("leg-drive-label-coverage-audit")
    rs = _items(raw)
    if rs is None: return _err("leg-drive-label-coverage-audit")
    labeled = sum(1 for x in rs if x.lower() != "none")
    return {"task_id": "leg-drive-label-coverage-audit", "status": "valid", "unlabeled": len(rs) - labeled, "pct": (labeled * 100) // len(rs)}

def _v_salt(f: dict[str, Any]) -> dict[str, Any]:
    age_days, max_days = f["age_days"], f["max_days"]
    if not bool(_ok_i(age_days) and age_days >= 0 and _ok_i(max_days) and max_days >= 1): return _err("leg-pseudo-salt-rotation-audit")
    return {"task_id": "leg-pseudo-salt-rotation-audit", "status": "valid", "overdue": age_days > max_days, "days_over": max(0, age_days - max_days)}

def _v_soc2samp(f: dict[str, Any]) -> dict[str, Any]:
    pop = f["population"]
    if not bool(_ok_i(pop) and pop >= 1): return _err("leg-soc2-sample-size-calc")
    samp = 1 if pop == 1 else (5 if pop <= 12 else (15 if pop <= 52 else 25))
    return {"task_id": "leg-soc2-sample-size-calc", "status": "valid", "sample_size": samp}

def _v_cc81(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["pr_links"]
    if not _ok_s(raw): return _err("leg-soc2-pr-change-mgmt-tieout")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-soc2-pr-change-mgmt-tieout")
    un = sum(1 for _, t in rs if t.lower() == "none")
    return {"task_id": "leg-soc2-pr-change-mgmt-tieout", "status": "valid", "unlinked": un, "parity_ok": un == 0}

def _v_uar(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["reviews"]
    if not _ok_s(raw): return _err("leg-soc2-quarterly-uar-audit")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-soc2-quarterly-uar-audit")
    pend = sum(1 for _, st in rs if st.lower() != "ok")
    return {"task_id": "leg-soc2-quarterly-uar-audit", "status": "valid", "pending": pend, "complete": pend == 0}

def _v_vendor(f: dict[str, Any]) -> dict[str, Any]:
    days_since = f["days_since_review"]
    if not bool(_ok_i(days_since) and days_since >= 0): return _err("leg-soc2-vendor-annual-review")
    return {"task_id": "leg-soc2-vendor-annual-review", "status": "valid", "overdue": days_since > 365, "days_over": max(0, days_since - 365)}

def _v_risk(f: dict[str, Any]) -> dict[str, Any]:
    like, imp = f["likelihood"], f["impact"]
    if not bool(_ok_i(like) and 1 <= like <= 5 and _ok_i(imp) and 1 <= imp <= 5): return _err("leg-soc2-risk-register-math")
    sc = like * imp
    tier = "high" if sc >= 15 else ("medium" if sc >= 8 else "low")
    return {"task_id": "leg-soc2-risk-register-math", "status": "valid", "score": sc, "tier": tier}

def _v_polack(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["acks"]
    if not _ok_s(raw): return _err("leg-soc2-policy-ack-reconcile")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-soc2-policy-ack-reconcile")
    acked = sum(1 for _, st in rs if st.lower() == "ok")
    return {"task_id": "leg-soc2-policy-ack-reconcile", "status": "valid", "missing": len(rs) - acked, "pct": (acked * 100) // len(rs)}

def _v_iso(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["controls"]
    if not _ok_s(raw): return _err("leg-iso27001-soa-93-audit")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-iso27001-soa-93-audit")
    app = [st for _, st in rs if st.lower() != "na"]
    impl = sum(1 for st in app if st.lower() == "ok")
    return {"task_id": "leg-iso27001-soa-93-audit", "status": "valid", "gap_cnt": len(app) - impl, "complete": len(app) == impl}

def _v_hipaasg(f: dict[str, Any]) -> dict[str, Any]:
    req_ok, addr_ok = f["req_met"], f["addr_met"]
    if not bool(type(req_ok) is bool and type(addr_ok) is bool): return _err("leg-hipaa-safeguard-eval-lint")
    return {"task_id": "leg-hipaa-safeguard-eval-lint", "status": "valid", "pass_rule": req_ok and addr_ok}

def _v_hipaatrn(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["roster"]
    if not _ok_s(raw): return _err("leg-hipaa-training-sanction-log")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-hipaa-training-sanction-log")
    over = sum(1 for _, st in rs if st.lower() != "ok")
    return {"task_id": "leg-hipaa-training-sanction-log", "status": "valid", "overdue": over, "compliant": over == 0}

def _v_sra(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["assets"]
    if not _ok_s(raw): return _err("leg-hipaa-sra-ephi-coverage")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("leg-hipaa-sra-ephi-coverage")
    cov = sum(1 for _, st in rs if st.lower() == "ok")
    return {"task_id": "leg-hipaa-sra-ephi-coverage", "status": "valid", "uncovered": len(rs) - cov, "pct": (cov * 100) // len(rs)}

def _v_nist(f: dict[str, Any]) -> dict[str, Any]:
    current, target = f["current_tier"], f["target_tier"]
    if not bool(_ok_i(current) and 1 <= current <= 4 and _ok_i(target) and 1 <= target <= 4): return _err("leg-nist-csf-2-tier-gap")
    return {"task_id": "leg-nist-csf-2-tier-gap", "status": "valid", "gap": max(0, target - current), "on_target": current >= target}

def _v_nis2(f: dict[str, Any]) -> dict[str, Any]:
    hrs = f["hours_elapsed"]
    if not bool(_ok_i(hrs) and hrs >= 0): return _err("leg-nis2-24h-72h-notice-calc")
    return {"task_id": "leg-nis2-24h-72h-notice-calc", "status": "valid", "past_24h": hrs > 24, "past_72h": hrs > 72}

def _v_sod(f: dict[str, Any]) -> dict[str, Any]:
    roles, pair_a, pair_b = f["user_roles"], f["sod_a"], f["sod_b"]
    if not bool(_ok_s(roles) and _ok_s(pair_a) and _ok_s(pair_b)): return _err("leg-sox-sod-conflict-matrix")
    rs = _items(roles)
    if rs is None: return _err("leg-sox-sod-conflict-matrix")
    hit = (pair_a in rs) and (pair_b in rs)
    return {"task_id": "leg-sox-sod-conflict-matrix", "status": "valid", "conflict": hit}

def _v_aml(f: dict[str, Any]) -> dict[str, Any]:
    tx_sum, days_since = f["tx_sum_usd"], f["days_since_alert"]
    if not bool(_ok_i(tx_sum) and tx_sum >= 0 and _ok_i(days_since) and days_since >= 0): return _err("leg-aml-structuring-sar-clock")
    return {"task_id": "leg-aml-structuring-sar-clock", "status": "valid", "near_10k": 8000 <= tx_sum < 10000, "sar_overdue": days_since > 30}

def _v_ofac(f: dict[str, Any]) -> dict[str, Any]:
    score, signed = f["match_score"], f["signed_off"]
    if not bool(_ok_i(score) and 0 <= score <= 100 and type(signed) is bool): return _err("leg-ofac-sdn-disposition-audit")
    return {"task_id": "leg-ofac-sdn-disposition-audit", "status": "valid", "escalate": score >= 85 and not signed}

def _v_finra(f: dict[str, Any]) -> dict[str, Any]:
    worm_ok, retain_yrs = f["worm_locked"], f["retain_yrs"]
    if not bool(type(worm_ok) is bool and _ok_i(retain_yrs) and retain_yrs >= 0): return _err("leg-finra-17a4-worm-audit")
    return {"task_id": "leg-finra-17a4-worm-audit", "status": "valid", "compliant": worm_ok and retain_yrs >= 6}


DISPATCH = {
    "leg-hipaa-safeharbor-csv-audit": (("scan_flags",), _v_safeharbor),
    "leg-shadow-oauth-app-triage": (("grants",), _v_oauth),
    "leg-drive-label-coverage-audit": (("labels",), _v_label),
    "leg-pseudo-salt-rotation-audit": (("age_days", "max_days"), _v_salt),
    "leg-soc2-sample-size-calc": (("population",), _v_soc2samp),
    "leg-soc2-pr-change-mgmt-tieout": (("pr_links",), _v_cc81),
    "leg-soc2-quarterly-uar-audit": (("reviews",), _v_uar),
    "leg-soc2-vendor-annual-review": (("days_since_review",), _v_vendor),
    "leg-soc2-risk-register-math": (("impact", "likelihood"), _v_risk),
    "leg-soc2-policy-ack-reconcile": (("acks",), _v_polack),
    "leg-iso27001-soa-93-audit": (("controls",), _v_iso),
    "leg-hipaa-safeguard-eval-lint": (("addr_met", "req_met"), _v_hipaasg),
    "leg-hipaa-training-sanction-log": (("roster",), _v_hipaatrn),
    "leg-hipaa-sra-ephi-coverage": (("assets",), _v_sra),
    "leg-nist-csf-2-tier-gap": (("current_tier", "target_tier"), _v_nist),
    "leg-nis2-24h-72h-notice-calc": (("hours_elapsed",), _v_nis2),
    "leg-sox-sod-conflict-matrix": (("sod_a", "sod_b", "user_roles"), _v_sod),
    "leg-aml-structuring-sar-clock": (("days_since_alert", "tx_sum_usd"), _v_aml),
    "leg-ofac-sdn-disposition-audit": (("match_score", "signed_off"), _v_ofac),
    "leg-finra-17a4-worm-audit": (("retain_yrs", "worm_locked"), _v_finra),
}

def _eval_wf(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    if wf not in DISPATCH:
        return {"task_id": str(wf), "status": "invalid", "error": "unknown_workflow"}
    req, fn = DISPATCH[wf]
    for k in tuple(fields.keys()):
        if k not in req:
            return _err(wf)
    missing = [k for k in req if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return fn(fields)

def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b

def _extract_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf = None
    header_seen = False
    fields: dict[str, Any] = {}
    for line in text.splitlines():
        s = line.strip()
        if not header_seen:
            m = _HEAD_RX.match(s)
            if m:
                header_seen = True
                wf = TITLE_INDEX.get(m.group(1).strip().lower())
            continue
        mb = _BUL_RX.match(s)
        if mb:
            k, rv = mb.group(1), mb.group(2)
            if rv in ("true", "false"):
                fields[k] = (rv == "true")
            elif _INT_RX.match(rv):
                fields[k] = int(rv)
            elif len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                fields[k] = rv[1:-1]
            else:
                fields[k] = rv
    return wf, fields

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
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _extract_memo(memo)
    pkeys = ", ".join(f"{k}:{type(bullets[k]).__name__}" for k in sorted(bullets.keys())) if bullets else "(none)"
    if set(obj.keys()) == {"workflow", "fields"}:
        wf, fields = obj.get("workflow"), obj.get("fields")
        if wf_exp is None:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if wf != wf_exp:
            return ["FIX: workflow disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        if not bullets and fields:
            return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: missing explicit input bullet key(s). Emit ONLY: [{pkeys}] with exact JSON types."]
        for k in fields:
            if k not in bullets:
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return ["FIX: a quoted memo bullet must be emitted as a JSON string, not a number, boolean, or array."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return ["FIX: an unquoted numeric/boolean memo bullet must be emitted as a bare JSON number/boolean, not a quoted string."]
                return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        if obj.get("task_id") != wf_exp:
            return ["FIX: task_id disagrees with the Subject title row; re-read the exact Subject line and match its exact SKILL.md table row."]
        want = _eval_wf(wf_exp, bullets)
        if not _eq_strict(obj, want):
            if obj.get("status") in ("invalid", "valid") and want.get("status") == "needs_more_data":
                if not bullets:
                    return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
                return [f"FIX: EXTRA HALLUCINATED KEY! Omit every key not listed in the input memo. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data" and want.get("status") != "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Extract EVERY listed bullet key verbatim: [{pkeys}]."]
            if not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy EXACT literal characters inside quotes verbatim (NO extra backslash quotes, NO array [...], preserve | verbatim, NO autocorrect/renaming). Unquoted digits=bare ints, true/false=bools."]
        return []
    return ["FIX: unexpected top-level JSON keys."]

def check_grade(case_or_input: Any, output_text: str) -> list[str]:
    rt_errs = check_runtime(case_or_input, output_text)
    if rt_errs:
        return rt_errs
    try:
        obj = json.loads(output_text.strip())
    except Exception:
        return ["FIX: output is not valid JSON."]
    exp = case_or_input.get("expected") if isinstance(case_or_input, dict) else None
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if type(obj) is dict and set(obj.keys()) == {"workflow", "fields"} and type(obj.get("workflow")) is str and type(obj.get("fields")) is dict:
        return [] if _eq_strict(_eval_wf(obj["workflow"], obj["fields"]), exp) else ["FIX: computed result does not match expected."]
    return [] if _eq_strict(obj, exp) else ["FIX: output does not match expected."]

def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] not in ("runtime", "grade"):
        print("FIX: specify runtime or grade", file=sys.stderr)
        return 1
    mode = args[0]
    cp = Path(args[args.index("--case") + 1])
    op = Path(args[args.index("--output") + 1])
    case = json.loads(cp.read_text(encoding="utf-8"))
    out = op.read_text(encoding="utf-8")
    errs = check_runtime(case, out) if mode == "runtime" else check_grade(case, out)
    for e in errs:
        print(e)
    return 0 if not errs else 1

if __name__ == "__main__":
    raise SystemExit(main())
