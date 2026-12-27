#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-09 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "NMSN / QMCSO child medical-support orders to payroll enrollment check": "hr-ben-qmsc-medical-support",
    "Employee base pay + salary-tiered medical premium table to EE cost": "hr-ben-salary-banded-tier-calc",
    "Employer IRC \u00a7127 tuition + student-loan repayment to $5,250 annual cap": "hr-ben-student-loan-5250-cap",
    "Health-contingent wellness reward/surcharge JSON to HIPAA/ADA 30% cap": "hr-ben-wellness-ada-30pct-cap",
    "COBRA event type + SSA disability + second-event CSV to max-month end": "hr-cobra-18-29-36-duration-calc",
    "COBRA qualified beneficiaries CSV to 60d election & 45d/30d grace clocks": "hr-cobra-election-grace-timers",
    "Terminated separations flagged COBRA-ineligible to gross-misconduct QA": "hr-cobra-gross-misconduct-flag",
    "Divorce/legal-separation COBRA notices + MA 39-wk plant-closing check": "hr-cobra-ma-subsidy-ma-mini",
    "Active COBRA QB Medicare-enrollment dates to sequencing & cutoff rules": "hr-cobra-medicare-cutoff-audit",
    "COBRA qualifying events CSV to 30-day employer & 14-day admin notice QA": "hr-cobra-notice-44day-sla",
    "COBRA monthly billing rates vs underlying active group rate to 102%/150%": "hr-cobra-premium-102-150-cap",
    "Active 18-month COBRA dependents + divorce/age-26 event to 36-mo extend": "hr-cobra-second-event-notice",
    "Candidate window + interviewer availability to conflict-free loop .ics": "interview-panel-schedule",
    "Carrier 5-year loss-run CSV to annual frequency, severity & loss-ratio table": "loss-run-5yr-summary",
    "Multiple carrier quotes to normalized coverage, exclusion & premium table": "policy-quote-side-by-side",
    "Closed claims + recovery receipts CSV to net-paid & deductible refund tie": "subrogation-recovery-tie",
    "Commercial quote submission packet to missing-item completeness JSON": "underwriting-sub-checklist",
    "Commercial auto vehicle schedule CSV to ISO 3779 VIN check-digit audit": "vin-fleet-schedule-audit",
    "State appellate citations to ALWD Guide dual-parallel local-rule JSON": "leg-alwd-parallel-cite-format",
    "Raw federal & state case citations to Bluebook 21st Ed. JSON & lint": "leg-bluebook-case-cite-norm",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "hr-ben-qmsc-medical-support": ('order_valid', 'days_elapsed'),
    "hr-ben-salary-banded-tier-calc": ('salary_k', 'prem_mo'),
    "hr-ben-student-loan-5250-cap": ('tuition', 'loan_repay'),
    "hr-ben-wellness-ada-30pct-cap": ('plan_id', 'reward_usd', 'plan_cost'),
    "hr-cobra-18-29-36-duration-calc": ('event', 'ssa_dis', 'second_evt'),
    "hr-cobra-election-grace-timers": ('elec_day', 'pay_day'),
    "hr-cobra-gross-misconduct-flag": ('documented', 'intent_harm'),
    "hr-cobra-ma-subsidy-ma-mini": ('event', 'plant_close'),
    "hr-cobra-medicare-cutoff-audit": ('medicare_after', 'eligible'),
    "hr-cobra-notice-44day-sla": ('emp_days', 'adm_days'),
    "hr-cobra-premium-102-150-cap": ('group_rate', 'billed', 'ssa_ext'),
    "hr-cobra-second-event-notice": ('is_dep', 'timely_notice'),
    "interview-panel-schedule": ('slots_needed', 'slots_open'),
    "loss-run-5yr-summary": ('carrier', 'incurred', 'earned_prem'),
    "policy-quote-side-by-side": ('lob', 'prem_a', 'prem_b', 'limit_k'),
    "subrogation-recovery-tie": ('paid_usd', 'recov_usd', 'deduct'),
    "underwriting-sub-checklist": ('req_cnt', 'got_cnt'),
    "vin-fleet-schedule-audit": ('vin_len', 'has_ioq'),
    "leg-alwd-parallel-cite-format": ('has_off', 'has_reg'),
    "leg-bluebook-case-cite-norm": ('reporter', 'year'),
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



def _exp_go09(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bad = {"task_id": wf, "status": "invalid", "error": "bad_input"}
    def ok(v: Any) -> bool:
        return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)
    if wf == "hr-ben-qmsc-medical-support":
        if type(f["order_valid"]) is not bool or type(f["days_elapsed"]) is not int or f["days_elapsed"] < 0: return bad
        return {"task_id": wf, "status": "valid", "enroll_now": f["order_valid"] and f["days_elapsed"] <= 20, "days_elapsed": f["days_elapsed"]}
    if wf == "hr-ben-salary-banded-tier-calc":
        sk, pm = f["salary_k"], f["prem_mo"]
        if type(sk) is not int or type(pm) is not int or sk <= 0 or pm <= 0: return bad
        pct = 15 if sk < 60 else (25 if sk < 120 else 35)
        return {"task_id": wf, "status": "valid", "ee_share_pct": pct, "ee_cost_mo": (pm * pct) // 100}
    if wf == "hr-ben-student-loan-5250-cap":
        tu, lr = f["tuition"], f["loan_repay"]
        if type(tu) is not int or type(lr) is not int or tu < 0 or lr < 0: return bad
        tot = tu + lr
        return {"task_id": wf, "status": "valid", "tax_free": min(tot, 5250), "taxable_over": max(0, tot - 5250)}
    if wf == "hr-ben-wellness-ada-30pct-cap":
        pi, rw, pc = f["plan_id"], f["reward_usd"], f["plan_cost"]
        if not ok(pi) or type(rw) is not int or type(pc) is not int or rw < 0 or pc <= 0: return bad
        cap = (pc * 30) // 100
        return {"task_id": wf, "status": "valid", "plan_id": pi.strip().upper(), "cap_usd": cap, "compliant": rw <= cap}
    if wf == "hr-cobra-18-29-36-duration-calc":
        ev, sd, se = f["event"], f["ssa_dis"], f["second_evt"]
        if ev not in ("term", "divorce", "death", "medicare") or type(sd) is not bool or type(se) is not bool: return bad
        return {"task_id": wf, "status": "valid", "max_months": 36 if (ev != "term" or se) else (29 if sd else 18)}
    if wf == "hr-cobra-election-grace-timers":
        ed, pd = f["elec_day"], f["pay_day"]
        if type(ed) is not int or type(pd) is not int or ed < 0 or pd < 0: return bad
        return {"task_id": wf, "status": "valid", "election_ok": ed <= 60, "init_pay_ok": pd <= 45}
    if wf == "hr-cobra-gross-misconduct-flag":
        if type(f["documented"]) is not bool or type(f["intent_harm"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "deny_ok": f["documented"] and f["intent_harm"]}
    if wf == "hr-cobra-ma-subsidy-ma-mini":
        if f["event"] not in ("divorce", "sep", "close") or type(f["plant_close"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "mini_weeks": 39 if (f["event"] == "close" or f["plant_close"]) else 156}
    if wf == "hr-cobra-medicare-cutoff-audit":
        if type(f["medicare_after"]) is not bool or type(f["eligible"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "terminate_cobra": f["medicare_after"] and f["eligible"]}
    if wf == "hr-cobra-notice-44day-sla":
        ed, ad = f["emp_days"], f["adm_days"]
        if type(ed) is not int or type(ad) is not int or ed < 0 or ad < 0: return bad
        return {"task_id": wf, "status": "valid", "sla_ok": ed <= 30 and ad <= 14, "total_days": ed + ad}
    if wf == "hr-cobra-premium-102-150-cap":
        gr, bl, sx = f["group_rate"], f["billed"], f["ssa_ext"]
        if type(gr) is not int or type(bl) is not int or gr <= 0 or bl < 0 or type(sx) is not bool: return bad
        cap = (gr * (150 if sx else 102)) // 100
        return {"task_id": wf, "status": "valid", "cap_usd": cap, "billing_ok": bl <= cap}
    if wf == "hr-cobra-second-event-notice":
        if type(f["is_dep"]) is not bool or type(f["timely_notice"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "extend_36": f["is_dep"] and f["timely_notice"]}
    if wf == "interview-panel-schedule":
        sn, so = f["slots_needed"], f["slots_open"]
        if type(sn) is not int or type(so) is not int or sn <= 0 or so < 0: return bad
        return {"task_id": wf, "status": "valid", "can_schedule": so >= sn, "deficit": max(0, sn - so)}
    if wf == "loss-run-5yr-summary":
        cr, inc, ep = f["carrier"], f["incurred"], f["earned_prem"]
        if not ok(cr) or type(inc) is not int or type(ep) is not int or inc < 0 or ep <= 0: return bad
        return {"task_id": wf, "status": "valid", "carrier": cr.strip().lower(), "loss_ratio_pct": (inc * 100) // ep}
    if wf == "policy-quote-side-by-side":
        lb, pa, pb, lk = f["lob"], f["prem_a"], f["prem_b"], f["limit_k"]
        if not ok(lb) or type(pa) is not int or type(pb) is not int or type(lk) is not int or pa <= 0 or pb <= 0 or lk <= 0: return bad
        return {"task_id": wf, "status": "valid", "lob": lb.strip().lower(), "lowest_prem": min(pa, pb), "limit_k": lk}
    if wf == "subrogation-recovery-tie":
        pd, rc, dd = f["paid_usd"], f["recov_usd"], f["deduct"]
        if type(pd) is not int or type(rc) is not int or type(dd) is not int or pd < 0 or rc < 0 or dd < 0: return bad
        return {"task_id": wf, "status": "valid", "net_paid": max(0, pd - rc), "refund_deduct": min(rc, dd)}
    if wf == "underwriting-sub-checklist":
        rq, gt = f["req_cnt"], f["got_cnt"]
        if type(rq) is not int or type(gt) is not int or rq <= 0 or gt < 0 or gt > rq: return bad
        return {"task_id": wf, "status": "valid", "missing_cnt": rq - gt, "complete": rq == gt}
    if wf == "vin-fleet-schedule-audit":
        if type(f["vin_len"]) is not int or f["vin_len"] <= 0 or type(f["has_ioq"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "vin_format_ok": f["vin_len"] == 17 and not f["has_ioq"]}
    if wf == "leg-alwd-parallel-cite-format":
        if type(f["has_off"]) is not bool or type(f["has_reg"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "parallel_ok": f["has_off"] and f["has_reg"]}
    if wf == "leg-bluebook-case-cite-norm":
        if not ok(f["reporter"]) or type(f["year"]) is not int or not (1789 <= f["year"] <= 2100): return bad
        return {"task_id": wf, "status": "valid", "reporter": f["reporter"].strip(), "year": f["year"], "modern": f["year"] >= 2000}
    return bad

CHECKERS = {k: _exp_go09 for k in REQ_SCHEMA}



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
            return ["FIX: Wrong workflow slug; re-read every word of the memo Subject line and pick the exact matching row in SKILL.md."]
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
