#!/usr/bin/env python3
"""Independent checker for n92-hr-ops-05."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'separations + performance ratings csv to regrettable vs non-regret rate': 'hr-analytics-regret-turnover', 'unplanned sick/absence spell csv to bradford factor (s^2 * d) scoring': 'hr-analytics-bradford-absence', 'employee engagement survey scores csv to enps & k>=5 slice suppression': 'hr-analytics-enps-k5-anonymity', 'retroactive hris manager/cost-center edits to timesheet & approval diff': 'hr-org-transfer-retro-cascade', 'job-level history log csv to median time-in-level & promotion rate': 'hr-org-promo-velocity-cohort', 'hris business titles vs canonical job-catalog codes to title-drift qa': 'hr-org-job-arch-title-drift', 'closed requisitions csv (internal transfer vs external hire) to fill %': 'hr-analytics-internal-fill-ratio', 'rolling 8-week non-exempt hours csv to chronic-ot & burnout risk flag': 'hr-analytics-overtime-burn-alert', 'aggregated anonymized ats stage counts by eeo group to funnel parity': 'hr-analytics-dei-pipeline-yield', 'master employee hris export csv to missing manager/dob/state/email qa': 'hr-analytics-hris-data-hygiene', 'hospital/plant weekly shift grid + worker license csv to expired gate': 'hr-wfm-credential-gated-shifts', 'union worker seniority ranks + shift/vacation bids csv to award table': 'hr-wfm-union-seniority-bid-alloc', 'production line / unit shifts + break windows to floater coverage plan': 'hr-wfm-break-relief-floater-sim', 'store hourly pos sales + scheduled vs actual labor csv to splh audit': 'hr-wfm-splh-labor-variance', 'retail/hospitality published schedule csv to <11h clopening conflict qa': 'hr-wfm-clopening-11h-gap-lint', 'transit/school-bus split-shift routes csv to unpaid-gap & bidding check': 'hr-wfm-split-shift-commute-min', 'morning sick call-outs + standby pool csv to zero-ot replacement match': 'hr-wfm-standby-pool-call-fill', '24/7 plant night/day rotating shifts to forward-rotation fatigue qa': 'hr-wfm-fatigue-night-rotation', 'armed/unarmed security post schedule to bsis guard card & firearm qa': 'hr-wfm-security-guard-card-post', 'scheduled shifts vs punch logs csv to ncns / tardy / early-out classify': 'hr-wfm-attendance-no-call-noshow'}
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


def _v_regret(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["exits"]
    if not _ok_s(raw): return _err("hr-analytics-regret-turnover")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("hr-analytics-regret-turnover")
    reg = sum(1 for _, r in rs if r.lower() in ("high", "top"))
    return {"task_id": "hr-analytics-regret-turnover", "status": "valid", "regrettable_count": reg, "total_exits": len(rs)}

def _v_bradford(f: dict[str, Any]) -> dict[str, Any]:
    spells, days = f["spells"], f["total_days"]
    if not bool(_ok_i(spells) and spells >= 0 and _ok_i(days) and days >= 0): return _err("hr-analytics-bradford-absence")
    score = spells * spells * days
    return {"task_id": "hr-analytics-bradford-absence", "status": "valid", "bradford_score": score, "alert": score >= 250}

def _v_enps(f: dict[str, Any]) -> dict[str, Any]:
    pro, det, tot = f["promoters"], f["detractors"], f["respondents"]
    if not bool(_ok_i(pro) and pro >= 0 and _ok_i(det) and det >= 0 and _ok_i(tot) and tot >= 1 and pro + det <= tot): return _err("hr-analytics-enps-k5-anonymity")
    supp = tot < 5
    return {"task_id": "hr-analytics-enps-k5-anonymity", "status": "valid", "suppressed": supp, "enps": 0 if supp else ((pro - det) * 100) // tot}

def _v_retro(f: dict[str, Any]) -> dict[str, Any]:
    days, open_ts = f["retro_days"], f["pending_timesheets"]
    if not bool(_ok_i(days) and days >= 0 and _ok_i(open_ts) and open_ts >= 0): return _err("hr-org-transfer-retro-cascade")
    return {"task_id": "hr-org-transfer-retro-cascade", "status": "valid", "cascade_needed": open_ts > 0 and days > 0, "pending_timesheets": open_ts}

def _v_promo(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["months"]
    if not _ok_s(raw): return _err("hr-org-promo-velocity-cohort")
    ms = _items(raw)
    if ms is None: return _err("hr-org-promo-velocity-cohort")
    vals = []
    for m_s in ms:
        m = _to_int(m_s)
        if m is None or m < 0: return _err("hr-org-promo-velocity-cohort")
        vals.append(m)
    vals.sort()
    return {"task_id": "hr-org-promo-velocity-cohort", "status": "valid", "median_months": vals[len(vals) // 2], "cohort_size": len(vals)}

def _v_drift(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["titles"]
    if not _ok_s(raw): return _err("hr-org-job-arch-title-drift")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("hr-org-job-arch-title-drift")
    drift = sum(1 for a, b in rs if a.lower() != b.lower())
    return {"task_id": "hr-org-job-arch-title-drift", "status": "valid", "drift_count": drift, "total_roles": len(rs)}

def _v_intfill(f: dict[str, Any]) -> dict[str, Any]:
    internal, external = f["internal_hires"], f["external_hires"]
    if not bool(_ok_i(internal) and internal >= 0 and _ok_i(external) and external >= 0 and internal + external > 0): return _err("hr-analytics-internal-fill-ratio")
    return {"task_id": "hr-analytics-internal-fill-ratio", "status": "valid", "internal_pct": (internal * 100) // (internal + external)}

def _v_ot(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["weekly_hrs"]
    if not _ok_s(raw): return _err("hr-analytics-overtime-burn-alert")
    ws = _items(raw)
    if ws is None: return _err("hr-analytics-overtime-burn-alert")
    ot_wks = 0
    for w_s in ws:
        w = _to_int(w_s)
        if w is None or w < 0: return _err("hr-analytics-overtime-burn-alert")
        if w > 40: ot_wks += 1
    return {"task_id": "hr-analytics-overtime-burn-alert", "status": "valid", "ot_weeks": ot_wks, "burn_alert": ot_wks >= 4}

def _v_yield(f: dict[str, Any]) -> dict[str, Any]:
    applied, offered = f["applied"], f["offered"]
    if not bool(_ok_i(applied) and applied > 0 and _ok_i(offered) and 0 <= offered <= applied): return _err("hr-analytics-dei-pipeline-yield")
    return {"task_id": "hr-analytics-dei-pipeline-yield", "status": "valid", "yield_bps": (offered * 10000) // applied}

def _v_hygiene(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["missing_counts"]
    if not _ok_s(raw): return _err("hr-analytics-hris-data-hygiene")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("hr-analytics-hris-data-hygiene")
    tot = 0
    for _, c_s in rs:
        c = _to_int(c_s)
        if c is None or c < 0: return _err("hr-analytics-hris-data-hygiene")
        tot += c
    return {"task_id": "hr-analytics-hris-data-hygiene", "status": "valid", "total_missing": tot, "clean": tot == 0}

def _v_cred(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["shifts"]
    if not _ok_s(raw): return _err("hr-wfm-credential-gated-shifts")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("hr-wfm-credential-gated-shifts")
    exp = sum(1 for _, st in rs if st.lower() == "expired")
    return {"task_id": "hr-wfm-credential-gated-shifts", "status": "valid", "blocked_shifts": exp, "compliant": exp == 0}

def _v_bid(f: dict[str, Any]) -> dict[str, Any]:
    r1, r2 = f["bid_a_rank"], f["bid_b_rank"]
    if not bool(_ok_i(r1) and r1 >= 1 and _ok_i(r2) and r2 >= 1): return _err("hr-wfm-union-seniority-bid-alloc")
    win = "bid_a" if r1 < r2 else ("bid_b" if r2 < r1 else "tie")
    return {"task_id": "hr-wfm-union-seniority-bid-alloc", "status": "valid", "winner": win}

def _v_floater(f: dict[str, Any]) -> dict[str, Any]:
    breaks, cov = f["concurrent_breaks"], f["floaters"]
    if not bool(_ok_i(breaks) and breaks >= 0 and _ok_i(cov) and cov >= 0): return _err("hr-wfm-break-relief-floater-sim")
    return {"task_id": "hr-wfm-break-relief-floater-sim", "status": "valid", "covered": cov >= breaks, "shortfall": max(0, breaks - cov)}

def _v_splh(f: dict[str, Any]) -> dict[str, Any]:
    sales, hrs = f["sales_usd"], f["labor_hrs"]
    if not bool(_ok_i(sales) and sales >= 0 and _ok_i(hrs) and hrs > 0): return _err("hr-wfm-splh-labor-variance")
    return {"task_id": "hr-wfm-splh-labor-variance", "status": "valid", "splh_usd": sales // hrs}

def _v_clopen(f: dict[str, Any]) -> dict[str, Any]:
    gap = f["rest_hours"]
    if not bool(_ok_i(gap) and gap >= 0): return _err("hr-wfm-clopening-11h-gap-lint")
    return {"task_id": "hr-wfm-clopening-11h-gap-lint", "status": "valid", "clopening_violation": gap < 11, "short_hrs": max(0, 11 - gap)}

def _v_split(f: dict[str, Any]) -> dict[str, Any]:
    gap_m, max_m = f["unpaid_gap_min"], f["max_gap_min"]
    if not bool(_ok_i(gap_m) and gap_m >= 0 and _ok_i(max_m) and max_m > 0): return _err("hr-wfm-split-shift-commute-min")
    return {"task_id": "hr-wfm-split-shift-commute-min", "status": "valid", "within_limit": gap_m <= max_m}

def _v_standby(f: dict[str, Any]) -> dict[str, Any]:
    callouts, pool = f["callouts"], f["standby_available"]
    if not bool(_ok_i(callouts) and callouts >= 0 and _ok_i(pool) and pool >= 0): return _err("hr-wfm-standby-pool-call-fill")
    return {"task_id": "hr-wfm-standby-pool-call-fill", "status": "valid", "zero_ot_filled": min(callouts, pool), "ot_needed": max(0, callouts - pool)}

def _v_rot(f: dict[str, Any]) -> dict[str, Any]:
    seq = f["rotation"]
    if not _ok_s(seq): return _err("hr-wfm-fatigue-night-rotation")
    ss = _items(seq)
    if ss is None: return _err("hr-wfm-fatigue-night-rotation")
    order = {"D": 0, "E": 1, "N": 2}
    back = 0
    for i in range(len(ss) - 1):
        a, b = ss[i].upper(), ss[i + 1].upper()
        if a in order and b in order and order[b] < order[a]: back += 1
    return {"task_id": "hr-wfm-fatigue-night-rotation", "status": "valid", "backward_jumps": back, "forward_safe": back == 0}

def _v_guard(f: dict[str, Any]) -> dict[str, Any]:
    card, armed, permit = f["guard_card_ok"], f["armed_post"], f["firearm_permit_ok"]
    if not bool(type(card) is bool and type(armed) is bool and type(permit) is bool): return _err("hr-wfm-security-guard-card-post")
    return {"task_id": "hr-wfm-security-guard-card-post", "status": "valid", "post_cleared": card and (not armed or permit)}

def _v_ncns(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["logs"]
    if not _ok_s(raw): return _err("hr-wfm-attendance-no-call-noshow")
    rs = _items(raw)
    if rs is None: return _err("hr-wfm-attendance-no-call-noshow")
    ncns = sum(1 for x in rs if x.upper() == "NCNS")
    return {"task_id": "hr-wfm-attendance-no-call-noshow", "status": "valid", "ncns_count": ncns, "log_count": len(rs)}


DISPATCH = {
    "hr-analytics-regret-turnover": (("exits",), _v_regret),
    "hr-analytics-bradford-absence": (("spells", "total_days"), _v_bradford),
    "hr-analytics-enps-k5-anonymity": (("detractors", "promoters", "respondents"), _v_enps),
    "hr-org-transfer-retro-cascade": (("pending_timesheets", "retro_days"), _v_retro),
    "hr-org-promo-velocity-cohort": (("months",), _v_promo),
    "hr-org-job-arch-title-drift": (("titles",), _v_drift),
    "hr-analytics-internal-fill-ratio": (("external_hires", "internal_hires"), _v_intfill),
    "hr-analytics-overtime-burn-alert": (("weekly_hrs",), _v_ot),
    "hr-analytics-dei-pipeline-yield": (("applied", "offered"), _v_yield),
    "hr-analytics-hris-data-hygiene": (("missing_counts",), _v_hygiene),
    "hr-wfm-credential-gated-shifts": (("shifts",), _v_cred),
    "hr-wfm-union-seniority-bid-alloc": (("bid_a_rank", "bid_b_rank"), _v_bid),
    "hr-wfm-break-relief-floater-sim": (("concurrent_breaks", "floaters"), _v_floater),
    "hr-wfm-splh-labor-variance": (("labor_hrs", "sales_usd"), _v_splh),
    "hr-wfm-clopening-11h-gap-lint": (("rest_hours",), _v_clopen),
    "hr-wfm-split-shift-commute-min": (("max_gap_min", "unpaid_gap_min"), _v_split),
    "hr-wfm-standby-pool-call-fill": (("callouts", "standby_available"), _v_standby),
    "hr-wfm-fatigue-night-rotation": (("rotation",), _v_rot),
    "hr-wfm-security-guard-card-post": (("armed_post", "firearm_permit_ok", "guard_card_ok"), _v_guard),
    "hr-wfm-attendance-no-call-noshow": (("logs",), _v_ncns),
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
