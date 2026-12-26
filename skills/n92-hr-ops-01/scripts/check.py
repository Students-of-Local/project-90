#!/usr/bin/env python3
"""Independent checker for n92-hr-ops-01."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

TITLE_INDEX = {'skilled-trades resume text to apprenticeship hours & osha/epa certs': 'hr-resume-trades-certs-extract', 'candidate resume employment dates to net tenure & >90-day gap report': 'hr-resume-tenure-gap-audit', 'application intake responses to work-authorization & sponsorship json': 'hr-resume-work-auth-parse', 'illinois job posting + internal promo tracker to hb 3129 compliance json': 'hr-jd-il-hb3129-notice-check', 'job description prose to gender-coded word & neutral-alternative report': 'hr-jd-gender-coded-lexicon', 'approved hris req json vs published ats job board text to parity diff': 'hr-jd-internal-external-parity', 'req minimum qualifications + candidate json to pass/fail evidence table': 'hr-screen-min-qual-checklist', 'candidate knockout-question answers vs resume timeline to conflict audit': 'hr-screen-knockout-consistency', 'role dates tagged with skills to non-overlapping years-of-experience sum': 'hr-screen-nonoverlap-skill-yrs', 'candidate degree & years + req substitution rule to qualification result': 'hr-screen-degree-equiv-sub', 'candidate coi disclosure + org-chart csv to reporting-chain conflict': 'hr-screen-nepotism-coi-check', 'internal applicant hris csv + transfer policy to eligibility checklist': 'hr-screen-internal-mobility-gate', 'candidate structured criteria ratings + weights to ranked shortlist json': 'hr-screen-weighted-rubric-score', 'bilingual role req + actfl/alta test score json to fluency pass/fail': 'hr-screen-language-score-gate', 'dispatch/clerical typing & accuracy test log to net-wpm pass/fail csv': 'hr-screen-typed-skills-test-qa', 'ats pipeline snapshot csv to stage-aging & stalled-candidate alert list': 'hr-screen-ats-stage-sla-age', 'weekly interviewer calendar export to daily/weekly cap violation audit': 'hr-loop-burnout-load-cap', 'completed interview timestamps + debrief invites to 48-business-hr sla': 'hr-loop-48h-debrief-sla', 'standard loop template + ada accommodation json to extended-time .ics': 'hr-loop-ada-accomm-padding', 'take-home sent/submitted/graded csv to candidate & grader sla aging': 'hr-loop-takehome-sla-tracker'}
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


def _v_trades(f: dict[str, Any]) -> dict[str, Any]:
    hrs, certs = f["appr_hours"], f["certs"]
    if not bool(_ok_i(hrs) and hrs >= 0 and _ok_s(certs)): return _err("hr-resume-trades-certs-extract")
    cl = _items(certs)
    if cl is None: return _err("hr-resume-trades-certs-extract")
    return {"task_id": "hr-resume-trades-certs-extract", "status": "valid", "appr_hours": hrs, "cert_count": len(cl)}

def _v_gap(f: dict[str, Any]) -> dict[str, Any]:
    months, max_gap = f["net_months"], f["max_gap_days"]
    if not bool(_ok_i(months) and months >= 0 and _ok_i(max_gap) and max_gap >= 0): return _err("hr-resume-tenure-gap-audit")
    return {"task_id": "hr-resume-tenure-gap-audit", "status": "valid", "net_months": months, "gap_flag": max_gap > 90}

def _v_auth(f: dict[str, Any]) -> dict[str, Any]:
    auth, spon = f["work_authorized"], f["needs_sponsorship"]
    if not bool(type(auth) is bool and type(spon) is bool): return _err("hr-resume-work-auth-parse")
    return {"task_id": "hr-resume-work-auth-parse", "status": "valid", "eligible_no_spon": auth and not spon}

def _v_il(f: dict[str, Any]) -> dict[str, Any]:
    posted, days = f["internal_posted"], f["notice_days"]
    if not bool(type(posted) is bool and _ok_i(days) and days >= 0): return _err("hr-jd-il-hb3129-notice-check")
    return {"task_id": "hr-jd-il-hb3129-notice-check", "status": "valid", "hb3129_compliant": posted and days <= 14}

def _v_gender(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["terms"]
    if not _ok_s(raw): return _err("hr-jd-gender-coded-lexicon")
    ts = _items(raw)
    if ts is None: return _err("hr-jd-gender-coded-lexicon")
    hits = sum(1 for t in ts if t.lower() in ("rockstar", "ninja", "dominant", "nurturing"))
    return {"task_id": "hr-jd-gender-coded-lexicon", "status": "valid", "coded_hits": hits, "neutral": hits == 0}

def _v_parity(f: dict[str, Any]) -> dict[str, Any]:
    hr_s, ats_s = f["hris_fields"], f["ats_fields"]
    if not bool(_ok_s(hr_s) and _ok_s(ats_s)): return _err("hr-jd-internal-external-parity")
    hl, al = _items(hr_s), _items(ats_s)
    if hl is None or al is None: return _err("hr-jd-internal-external-parity")
    diff = len(set(hl) ^ set(al))
    return {"task_id": "hr-jd-internal-external-parity", "status": "valid", "diff_count": diff, "in_sync": diff == 0}

def _v_minqual(f: dict[str, Any]) -> dict[str, Any]:
    req_s, met_s = f["required"], f["met"]
    if not bool(_ok_s(req_s) and _ok_s(met_s)): return _err("hr-screen-min-qual-checklist")
    rl, ml = _items(req_s), _items(met_s)
    if rl is None or ml is None: return _err("hr-screen-min-qual-checklist")
    miss = len(set(rl) - set(ml))
    return {"task_id": "hr-screen-min-qual-checklist", "status": "valid", "missing_quals": miss, "qualified": miss == 0}

def _v_knockout(f: dict[str, Any]) -> dict[str, Any]:
    claimed, verified = f["claimed_yrs"], f["resume_yrs"]
    if not bool(_ok_i(claimed) and claimed >= 0 and _ok_i(verified) and verified >= 0): return _err("hr-screen-knockout-consistency")
    return {"task_id": "hr-screen-knockout-consistency", "status": "valid", "conflict": claimed > verified, "delta_yrs": claimed - verified}

def _v_yoe(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["ranges"]
    if not _ok_s(raw): return _err("hr-screen-nonoverlap-skill-yrs")
    rs = _tbl(raw, "-", 2)
    if rs is None: return _err("hr-screen-nonoverlap-skill-yrs")
    iv = []
    for a_s, b_s in rs:
        a, b = _to_int(a_s), _to_int(b_s)
        if a is None or b is None or b < a: return _err("hr-screen-nonoverlap-skill-yrs")
        iv.append((a, b))
    iv.sort()
    merged = [list(iv[0])]
    for a, b in iv[1:]:
        if a <= merged[-1][1]:
            if b > merged[-1][1]: merged[-1][1] = b
        else:
            merged.append([a, b])
    return {"task_id": "hr-screen-nonoverlap-skill-yrs", "status": "valid", "unique_years": sum(b - a for a, b in merged)}

def _v_degree(f: dict[str, Any]) -> dict[str, Any]:
    has_deg, yrs, sub_yrs = f["has_degree"], f["years_exp"], f["sub_years"]
    if not bool(type(has_deg) is bool and _ok_i(yrs) and yrs >= 0 and _ok_i(sub_yrs) and sub_yrs >= 0): return _err("hr-screen-degree-equiv-sub")
    return {"task_id": "hr-screen-degree-equiv-sub", "status": "valid", "qualified": has_deg or yrs >= sub_yrs}

def _v_coi(f: dict[str, Any]) -> dict[str, Any]:
    same_mgr, disclosed = f["same_chain"], f["disclosed"]
    if not bool(type(same_mgr) is bool and type(disclosed) is bool): return _err("hr-screen-nepotism-coi-check")
    return {"task_id": "hr-screen-nepotism-coi-check", "status": "valid", "conflict": same_mgr, "escalate": same_mgr and not disclosed}

def _v_mob(f: dict[str, Any]) -> dict[str, Any]:
    tenure_m, perf_ok = f["tenure_months"], f["good_standing"]
    if not bool(_ok_i(tenure_m) and tenure_m >= 0 and type(perf_ok) is bool): return _err("hr-screen-internal-mobility-gate")
    return {"task_id": "hr-screen-internal-mobility-gate", "status": "valid", "eligible": tenure_m >= 12 and perf_ok}

def _v_rubric(f: dict[str, Any]) -> dict[str, Any]:
    raw = f["scores"]
    if not _ok_s(raw): return _err("hr-screen-weighted-rubric-score")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("hr-screen-weighted-rubric-score")
    tot = wsum = 0
    for sc_s, w_s in rs:
        sc, w = _to_int(sc_s), _to_int(w_s)
        if sc is None or w is None or w <= 0: return _err("hr-screen-weighted-rubric-score")
        tot += sc * w
        wsum += w
    return {"task_id": "hr-screen-weighted-rubric-score", "status": "valid", "weighted_score": tot // wsum}

def _v_lang(f: dict[str, Any]) -> dict[str, Any]:
    score, min_s = f["level_num"], f["min_level"]
    if not bool(_ok_i(score) and score >= 0 and _ok_i(min_s) and min_s >= 0): return _err("hr-screen-language-score-gate")
    return {"task_id": "hr-screen-language-score-gate", "status": "valid", "fluent_pass": score >= min_s}

def _v_typing(f: dict[str, Any]) -> dict[str, Any]:
    gross, errs, mins = f["gross_wpm"], f["errors"], f["minutes"]
    if not bool(_ok_i(gross) and gross >= 0 and _ok_i(errs) and errs >= 0 and _ok_i(mins) and mins >= 1): return _err("hr-screen-typed-skills-test-qa")
    net = max(0, gross - (errs // mins))
    return {"task_id": "hr-screen-typed-skills-test-qa", "status": "valid", "net_wpm": net, "pass_45": net >= 45}

def _v_ats(f: dict[str, Any]) -> dict[str, Any]:
    raw, sla = f["cands"], f["sla_days"]
    if not bool(_ok_s(raw) and _ok_i(sla) and sla > 0): return _err("hr-screen-ats-stage-sla-age")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("hr-screen-ats-stage-sla-age")
    stalled = 0
    for _, d_s in rs:
        d = _to_int(d_s)
        if d is None or d < 0: return _err("hr-screen-ats-stage-sla-age")
        if d > sla: stalled += 1
    return {"task_id": "hr-screen-ats-stage-sla-age", "status": "valid", "stalled_count": stalled, "total_cands": len(rs)}

def _v_burnout(f: dict[str, Any]) -> dict[str, Any]:
    raw, cap = f["daily_counts"], f["weekly_cap"]
    if not bool(_ok_s(raw) and _ok_i(cap) and cap > 0): return _err("hr-loop-burnout-load-cap")
    cs = _items(raw)
    if cs is None: return _err("hr-loop-burnout-load-cap")
    tot = 0
    for c_s in cs:
        c = _to_int(c_s)
        if c is None or c < 0: return _err("hr-loop-burnout-load-cap")
        tot += c
    return {"task_id": "hr-loop-burnout-load-cap", "status": "valid", "weekly_total": tot, "over_cap": tot > cap}

def _v_debrief(f: dict[str, Any]) -> dict[str, Any]:
    hrs = f["elapsed_bus_hrs"]
    if not bool(_ok_i(hrs) and hrs >= 0): return _err("hr-loop-48h-debrief-sla")
    return {"task_id": "hr-loop-48h-debrief-sla", "status": "valid", "sla_ok": hrs <= 48, "overage_hrs": max(0, hrs - 48)}

def _v_ada_pad(f: dict[str, Any]) -> dict[str, Any]:
    base_m, pct = f["base_minutes"], f["extra_pct"]
    if not bool(_ok_i(base_m) and base_m > 0 and _ok_i(pct) and 0 <= pct <= 200): return _err("hr-loop-ada-accomm-padding")
    return {"task_id": "hr-loop-ada-accomm-padding", "status": "valid", "padded_minutes": base_m + (base_m * pct) // 100}

def _v_takehome(f: dict[str, Any]) -> dict[str, Any]:
    raw, sla = f["items"], f["sla_days"]
    if not bool(_ok_s(raw) and _ok_i(sla) and sla > 0): return _err("hr-loop-takehome-sla-tracker")
    rs = _tbl(raw, ":", 2)
    if rs is None: return _err("hr-loop-takehome-sla-tracker")
    late = 0
    for _, d_s in rs:
        d = _to_int(d_s)
        if d is None or d < 0: return _err("hr-loop-takehome-sla-tracker")
        if d > sla: late += 1
    return {"task_id": "hr-loop-takehome-sla-tracker", "status": "valid", "late_count": late, "item_count": len(rs)}


DISPATCH = {
    "hr-resume-trades-certs-extract": (("appr_hours", "certs"), _v_trades),
    "hr-resume-tenure-gap-audit": (("max_gap_days", "net_months"), _v_gap),
    "hr-resume-work-auth-parse": (("needs_sponsorship", "work_authorized"), _v_auth),
    "hr-jd-il-hb3129-notice-check": (("internal_posted", "notice_days"), _v_il),
    "hr-jd-gender-coded-lexicon": (("terms",), _v_gender),
    "hr-jd-internal-external-parity": (("ats_fields", "hris_fields"), _v_parity),
    "hr-screen-min-qual-checklist": (("met", "required"), _v_minqual),
    "hr-screen-knockout-consistency": (("claimed_yrs", "resume_yrs"), _v_knockout),
    "hr-screen-nonoverlap-skill-yrs": (("ranges",), _v_yoe),
    "hr-screen-degree-equiv-sub": (("has_degree", "sub_years", "years_exp"), _v_degree),
    "hr-screen-nepotism-coi-check": (("disclosed", "same_chain"), _v_coi),
    "hr-screen-internal-mobility-gate": (("good_standing", "tenure_months"), _v_mob),
    "hr-screen-weighted-rubric-score": (("scores",), _v_rubric),
    "hr-screen-language-score-gate": (("level_num", "min_level"), _v_lang),
    "hr-screen-typed-skills-test-qa": (("errors", "gross_wpm", "minutes"), _v_typing),
    "hr-screen-ats-stage-sla-age": (("cands", "sla_days"), _v_ats),
    "hr-loop-burnout-load-cap": (("daily_counts", "weekly_cap"), _v_burnout),
    "hr-loop-48h-debrief-sla": (("elapsed_bus_hrs",), _v_debrief),
    "hr-loop-ada-accomm-padding": (("base_minutes", "extra_pct"), _v_ada_pad),
    "hr-loop-takehome-sla-tracker": (("items", "sla_days"), _v_takehome),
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
