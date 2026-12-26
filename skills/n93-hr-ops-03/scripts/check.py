#!/usr/bin/env python3
"""Independent clean-room verifier for n93-hr-ops-03 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "COBRA active QB roster + plan OE changes to same-as-active OE rights": "hr-cobra-open-enrollment-rights",
    "COBRA participant ACH payment & NSF bounce log to insignificant shortfall": "hr-cobra-ach-autopay-nsf-grace",
    "ADA accommodation requests CSV to interactive-process SLA & review": "hr-ada-interactive-process-log",
    "Workers'-comp restricted-duty timecards + TPD rate to wage-diff pay": "hr-workers-comp-light-duty-pay",
    "HRIS document folder metadata CSV to ADA medical-file segregation QA": "hr-ada-medical-privacy-segreg",
    "Federal contractor workforce & hire CSV to VETS-4212 annual counts": "hr-vets-4212-contractor-rollup",
    "CA payroll W-2 Box 5 & hours CSV to SB 973/SB 1162 pay-band quartiles": "hr-ca-paydata-sb973-quartiles",
    "Illinois >=100-EE payroll & demographic CSV to IDOL EPRC filing check": "hr-il-eprc-pay-cert-audit",
    "Employee state/supervisor roster + LMS logs to CA/NY/IL/CT training QA": "hr-safety-harassment-train-cad",
    "Insurer WC loss-run claims CSV vs OSHA 300 log to unreported-claim audit": "hr-workers-comp-loss-run-tie",
    "Active PIP milestones CSV to overdue check-in & outcome-decision queue": "hr-perf-pip-30-60-90-tracker",
    "Proposed promotion nominations CSV to tenure, rating & band-jump QA": "hr-perf-promotion-gate-audit",
    "Survey benchmark P50 CSV + aging % + geo-tier table to refreshed bands": "hr-comp-market-band-aging-geo",
    "Newly promoted/hired managers CSV to 90-day leadership training & survey": "hr-perf-new-mgr-90d-upward-check",
    "M&A / critical-talent retention bonus agreements to milestone payout schedule": "hr-comp-retention-bonus-tranche",
    "HRIS hierarchy CSV to manager span-of-control <3 and >12 outlier table": "hr-org-span-outlier-audit",
    "Primary + dotted-line matrix reporting CSV to multi-edge cycle check": "hr-org-matrix-dotted-cycle",
    "Active employees + LOA/terminated managers CSV to orphaned-report alert": "hr-org-inactive-mgr-orphans",
    "Key leadership roles + succession candidates CSV to bench-depth report": "hr-org-succession-bench-matrix",
    "Hire & termination cohort CSV to 30/60/90-day early turnover scorecard": "hr-analytics-90d-early-attrition",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "hr-cobra-open-enrollment-rights": ('qb_ids', 'notified_ids'),
    "hr-cobra-ach-autopay-nsf-grace": ('due_c', 'paid_c'),
    "hr-ada-interactive-process-log": ('days_open', 'sla_days'),
    "hr-workers-comp-light-duty-pay": ('pre_c', 'curr_c'),
    "hr-ada-medical-privacy-segreg": ('med_docs', 'seg_docs'),
    "hr-vets-4212-contractor-rollup": ('headcounts',),
    "hr-ca-paydata-sb973-quartiles": ('wages_c',),
    "hr-il-eprc-pay-cert-audit": ('ee_count', 'filed'),
    "hr-safety-harassment-train-cad": ('req_ids', 'done_ids'),
    "hr-workers-comp-loss-run-tie": ('wc_ids', 'osha_ids'),
    "hr-perf-pip-30-60-90-tracker": ('check_days', 'cap_days'),
    "hr-perf-promotion-gate-audit": ('tenure_mo', 'rating'),
    "hr-comp-market-band-aging-geo": ('p50_c', 'age_pct'),
    "hr-perf-new-mgr-90d-upward-check": ('new_mgrs', 'trained'),
    "hr-comp-retention-bonus-tranche": ('total_c', 'tranches'),
    "hr-org-span-outlier-audit": ('spans',),
    "hr-org-matrix-dotted-cycle": ('edges',),
    "hr-org-inactive-mgr-orphans": ('mgr_refs', 'active_mgrs'),
    "hr-org-succession-bench-matrix": ('roles', 'covered'),
    "hr-analytics-90d-early-attrition": ('term_days',),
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



def _detect_loop(edges: list[str]) -> bool | None:
    g: dict[str, list[str]] = {}
    all_n: set[str] = set()
    for row in edges:
        parts = row.split(">")
        if len(parts) != 2:
            return None
        src, dst = parts[0].strip(), parts[1].strip()
        if not src or not dst:
            return None
        g.setdefault(src, []).append(dst)
        all_n.update((src, dst))
    state: dict[str, int] = {}
    for root in sorted(all_n):
        if state.get(root, 0) != 0:
            continue
        dfs: list[tuple[str, int]] = [(root, 0)]
        state[root] = 1
        while dfs:
            cur, pos = dfs[-1]
            outs = g.get(cur, [])
            if pos < len(outs):
                dfs[-1] = (cur, pos + 1)
                nxt = outs[pos]
                val = state.get(nxt, 0)
                if val == 1:
                    return True
                if val == 0:
                    state[nxt] = 1
                    dfs.append((nxt, 0))
            else:
                state[cur] = 2
                dfs.pop()
    return False

def v_oe(s: str, d: dict[str, Any]) -> dict[str, Any]:
    q, n = _tok_pipe(d["qb_ids"]), _tok_pipe(d["notified_ids"])
    if q is None or n is None: return _fail_rec(s)
    ms = sorted(set(q).difference(n))
    return {"task_id": s, "status": "valid", "missing": ms, "compliant": len(ms) == 0}

def v_nsf(s: str, d: dict[str, Any]) -> dict[str, Any]:
    du, pd = d["due_c"], d["paid_c"]
    if type(du) is not int or type(pd) is not int or du <= 0 or pd < 0: return _fail_rec(s)
    sh = du - pd if du > pd else 0
    return {"task_id": s, "status": "valid", "shortfall_c": sh, "insignificant": (sh <= 5000 or sh * 10 <= du)}

def v_ada(s: str, d: dict[str, Any]) -> dict[str, Any]:
    do, sd = _num_pipe(d["days_open"]), d["sla_days"]
    if do is None or type(sd) is not int or sd <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "overdue": len([x for x in do if x > sd])}

def v_wc(s: str, d: dict[str, Any]) -> dict[str, Any]:
    pr, cr = d["pre_c"], d["curr_c"]
    if type(pr) is not int or type(cr) is not int or pr < 0 or cr < 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "diff_c": (pr - cr if pr > cr else 0)}

def v_seg(s: str, d: dict[str, Any]) -> dict[str, Any]:
    md, sd = _tok_pipe(d["med_docs"]), _tok_pipe(d["seg_docs"])
    if md is None or sd is None: return _fail_rec(s)
    ms = sorted(set(md).difference(sd))
    return {"task_id": s, "status": "valid", "unsegregated": ms, "ok": len(ms) == 0}

def v_vets(s: str, d: dict[str, Any]) -> dict[str, Any]:
    hc = _num_pipe(d["headcounts"])
    if hc is None: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "total": sum(hc), "groups": len(hc)}

def v_sb973(s: str, d: dict[str, Any]) -> dict[str, Any]:
    wg = _num_pipe(d["wages_c"])
    if wg is None: return _fail_rec(s)
    arr = sorted(wg)
    return {"task_id": s, "status": "valid", "median_c": arr[len(arr) // 2], "count": len(arr)}

def v_eprc(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ec, fl = d["ee_count"], d["filed"]
    if type(ec) is not int or ec < 0 or type(fl) is not bool: return _fail_rec(s)
    rq = ec >= 100
    return {"task_id": s, "status": "valid", "required": rq, "compliant": (True if not rq else fl)}

def v_tr(s: str, d: dict[str, Any]) -> dict[str, Any]:
    rq, dn = _tok_pipe(d["req_ids"]), _tok_pipe(d["done_ids"])
    if rq is None or dn is None: return _fail_rec(s)
    ms = sorted(set(rq).difference(dn))
    return {"task_id": s, "status": "valid", "missing": ms, "ok": len(ms) == 0}

def v_lr(s: str, d: dict[str, Any]) -> dict[str, Any]:
    wc, os_l = _tok_pipe(d["wc_ids"]), _tok_pipe(d["osha_ids"])
    if wc is None or os_l is None: return _fail_rec(s)
    ms = sorted(set(wc).difference(os_l))
    return {"task_id": s, "status": "valid", "unreported": ms, "ok": len(ms) == 0}

def v_pip(s: str, d: dict[str, Any]) -> dict[str, Any]:
    cd, cp = _num_pipe(d["check_days"]), d["cap_days"]
    if cd is None or type(cp) is not int or cp <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "overdue": len([x for x in cd if x > cp])}

def v_pro(s: str, d: dict[str, Any]) -> dict[str, Any]:
    tn, rt = d["tenure_mo"], d["rating"]
    if type(tn) is not int or type(rt) is not int or tn < 0 or rt < 1 or rt > 5: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "eligible": (tn >= 12 and rt >= 4)}

def v_bnd(s: str, d: dict[str, Any]) -> dict[str, Any]:
    p5, ap = d["p50_c"], d["age_pct"]
    if type(p5) is not int or type(ap) is not int or p5 <= 0 or ap < 0 or ap > 25: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "new_p50_c": p5 + (p5 * ap) // 100}

def v_nm(s: str, d: dict[str, Any]) -> dict[str, Any]:
    nm, tr = _tok_pipe(d["new_mgrs"]), _tok_pipe(d["trained"])
    if nm is None or tr is None: return _fail_rec(s)
    ms = sorted(set(nm).difference(tr))
    return {"task_id": s, "status": "valid", "untrained": ms, "ok": len(ms) == 0}

def v_ret(s: str, d: dict[str, Any]) -> dict[str, Any]:
    tc, tr = d["total_c"], d["tranches"]
    if type(tc) is not int or type(tr) is not int or tc < 0 or tr <= 0: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "per_tranche_c": tc // tr}

def v_spn(s: str, d: dict[str, Any]) -> dict[str, Any]:
    sp = _num_pipe(d["spans"])
    if sp is None: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "outliers": len([x for x in sp if x < 3 or x > 12])}

def v_cyc(s: str, d: dict[str, Any]) -> dict[str, Any]:
    ed = _tok_pipe(d["edges"])
    if ed is None: return _fail_rec(s)
    hc = _detect_loop(ed)
    if hc is None: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "has_cycle": hc, "edge_count": len(ed)}

def v_orp(s: str, d: dict[str, Any]) -> dict[str, Any]:
    mr, am = _tok_pipe(d["mgr_refs"]), _tok_pipe(d["active_mgrs"])
    if mr is None or am is None: return _fail_rec(s)
    bd = sorted(set(mr).difference(am))
    return {"task_id": s, "status": "valid", "orphans": bd, "ok": len(bd) == 0}

def v_suc(s: str, d: dict[str, Any]) -> dict[str, Any]:
    rl, cv = _tok_pipe(d["roles"]), _tok_pipe(d["covered"])
    if rl is None or cv is None: return _fail_rec(s)
    ms = sorted(set(rl).difference(cv))
    return {"task_id": s, "status": "valid", "gaps": ms, "ready": len(ms) == 0}

def v_att(s: str, d: dict[str, Any]) -> dict[str, Any]:
    td = _num_pipe(d["term_days"])
    if td is None: return _fail_rec(s)
    return {"task_id": s, "status": "valid", "early_90d": len([x for x in td if x <= 90]), "total": len(td)}

CHECKERS = {
    "hr-cobra-open-enrollment-rights": v_oe,
    "hr-cobra-ach-autopay-nsf-grace": v_nsf,
    "hr-ada-interactive-process-log": v_ada,
    "hr-workers-comp-light-duty-pay": v_wc,
    "hr-ada-medical-privacy-segreg": v_seg,
    "hr-vets-4212-contractor-rollup": v_vets,
    "hr-ca-paydata-sb973-quartiles": v_sb973,
    "hr-il-eprc-pay-cert-audit": v_eprc,
    "hr-safety-harassment-train-cad": v_tr,
    "hr-workers-comp-loss-run-tie": v_lr,
    "hr-perf-pip-30-60-90-tracker": v_pip,
    "hr-perf-promotion-gate-audit": v_pro,
    "hr-comp-market-band-aging-geo": v_bnd,
    "hr-perf-new-mgr-90d-upward-check": v_nm,
    "hr-comp-retention-bonus-tranche": v_ret,
    "hr-org-span-outlier-audit": v_spn,
    "hr-org-matrix-dotted-cycle": v_cyc,
    "hr-org-inactive-mgr-orphans": v_orp,
    "hr-org-succession-bench-matrix": v_suc,
    "hr-analytics-90d-early-attrition": v_att,
}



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
