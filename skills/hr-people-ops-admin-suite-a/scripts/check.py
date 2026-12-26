#!/usr/bin/env python3
"""Independent clean-room verifier for hr-people-ops-admin-suite-a (zero AST duplicates with render.py)."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TITLE_TO_WF: dict[str, str] = {
    "Raw ATS application source & referrer notes to canonical channel CSV": "hr-resume-referral-source-norm",
    "Behavioral/medical applicant NPI + exclusion CSV to OIG/SAM match gate": "hr-screen-clinical-npi-oig-gate",
    "Grant-funded offer salary + fund codes CSV to funding-split & term notice": "hr-offer-nonprofit-grant-split",
    "Monthly active staff CSV + OIG/SAM/State Medicaid lists to sanction scan": "hr-healthcare-sanction-screen",
    "Childcare/school staff clearance CSV to FBI/state-abuse renewal queue": "hr-childcare-fingerprint-log",
    "Hired/rehired employees CSV + state directory feed to 20-day filing SLA": "hr-new-hire-state-report-lag",
    "Washington hourly punch CSV to 2nd-to-5th hr meal & 10-min rest audit": "hr-timecard-wa-meal-rest-rules",
    "Seattle retail/food shift edits CSV to 14-day predictability & clopening": "hr-timecard-seattle-secure-sched",
    "LMS completion timestamps vs clock-in CSV to off-the-clock LMS audit": "hr-timecard-training-meeting-pay",
    "Employee PTO-donation transfers CSV to IRS medical-emergency dollar bank": "hr-pto-leave-donation-pool",
    "Dec 31 employee PTO balances + policy caps CSV to Jan 1 rollover CSV": "hr-pto-carryover-yearend-sweep",
    "School-year contract teachers + sick/personal bank CSV to summer carryover": "hr-pto-school-teacher-personal",
    "California Earnings Withholding Order CSV to CA SB 1477/AB 2380 limits": "hr-garnish-ca-ewg-calc",
    "Union craft hours worked CSV + CBA H&W trust rates to monthly remit": "hr-ben-union-hw-trust-remit",
    "Adjunct faculty credit-hours CSV to IRS 2.25-hr/credit ACA FT safe harbor": "hr-aca-edu-adjunct-225hr-rule",
    "Job-group incumbency CSV vs external Census availability to AAP goals": "hr-ofccp-aap-utilization-goals",
    "Employee salaries + level/geo pay-band CSV to compa-ratio & penetration": "hr-comp-compa-ratio-penetration",
    "Out-of-band employee comp CSV to green-circle raise & red-circle lump-sum": "hr-comp-red-green-circle-fix",
    "Base, bonus, RSU vest, 401k match & ER health cost CSV to Total Rewards": "hr-comp-total-rewards-statement",
    "Q4 late-year hires CSV to merit-cycle & annual-bonus eligibility cutoff": "hr-comp-signon-vs-merit-elig",
}

REQ_MAP: dict[str, tuple[str, ...]] = {
    "hr-resume-referral-source-norm": ("apps",),
    "hr-screen-clinical-npi-oig-gate": ("applicants", "exclusions"),
    "hr-offer-nonprofit-grant-split": ("salary_cents", "splits"),
    "hr-healthcare-sanction-screen": ("staff", "sanctions"),
    "hr-childcare-fingerprint-log": ("clearances", "as_of_date", "lead_days"),
    "hr-new-hire-state-report-lag": ("hires",),
    "hr-timecard-wa-meal-rest-rules": ("shifts",),
    "hr-timecard-seattle-secure-sched": ("edits",),
    "hr-timecard-training-meeting-pay": ("completions",),
    "hr-pto-leave-donation-pool": ("transfers",),
    "hr-pto-carryover-yearend-sweep": ("balances", "cap_hrs"),
    "hr-pto-school-teacher-personal": ("teachers", "sick_cap", "personal_cap"),
    "hr-garnish-ca-ewg-calc": ("disposable_cents", "order_cents", "floor_cents"),
    "hr-ben-union-hw-trust-remit": ("crafts",),
    "hr-aca-edu-adjunct-225hr-rule": ("faculty",),
    "hr-ofccp-aap-utilization-goals": ("groups",),
    "hr-comp-compa-ratio-penetration": ("salary_cents", "band_min_cents", "band_mid_cents", "band_max_cents"),
    "hr-comp-red-green-circle-fix": ("employees",),
    "hr-comp-total-rewards-statement": ("base_cents", "bonus_cents", "rsu_cents", "match_401k_cents", "health_er_cents"),
    "hr-comp-signon-vs-merit-elig": ("hires", "cutoff_date"),
}

ID_PAT = re.compile(r"^[A-Za-z0-9._:@/-]+$")
DATE_PAT = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
INT_PAT = re.compile(r"^-?[0-9]+$")
NPI_PAT = re.compile(r"^[0-9]{10}$")


def _same(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _day_ord(txt: str) -> int | None:
    if not DATE_PAT.fullmatch(txt):
        return None
    try:
        return datetime.date.fromisoformat(txt).toordinal()
    except ValueError:
        return None


def _whole(txt: str) -> int | None:
    return int(txt) if INT_PAT.fullmatch(txt) else None


def _cells(val: Any) -> list[list[str]] | None:
    if type(val) is not str or not val.strip():
        return None
    segs = [x.strip() for x in val.split("|") if x.strip()]
    return [[c.strip() for c in seg.split(":")] for seg in segs] if segs else None


def _read_memo(text: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    out: dict[str, Any] = {}
    for ln in text.splitlines():
        st = ln.strip()
        matched = False
        for pfx in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if st.startswith(pfx):
                wf = TITLE_TO_WF.get(st[len(pfx):].strip())
                matched = True
                break
        if matched:
            continue
        if st.startswith("- ") and ":" in st[2:]:
            k, raw_v = st[2:].split(":", 1)
            k, v = k.strip(), raw_v.strip()
            if v == "":
                out[k] = ""
            elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                out[k] = v[1:-1]
            elif v in ("true", "false"):
                out[k] = (v == "true")
            elif v == "null":
                out[k] = None
            elif INT_PAT.fullmatch(v):
                out[k] = int(v)
            else:
                out[k] = v
    return wf, out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"error": err, "status": "invalid", "task_id": wf}


def _eval_wf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in REQ_MAP:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = REQ_MAP[wf]
    for k in f:
        if k not in req:
            return _inv(wf)
    missing = sorted(k for k in req if k not in f or f[k] is None)
    if missing:
        return {"missing": missing, "status": "needs_more_data", "task_id": wf}

    if wf == "hr-resume-referral-source-norm":
        cs = _cells(f["apps"])
        if cs is None:
            return _inv(wf)
        cnt = {"agency": 0, "board": 0, "career_site": 0, "other": 0, "referral": 0}
        for r in cs:
            if len(r) != 2 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            lo = r[1].lower()
            if "ref" in lo or "emp" in lo:
                cnt["referral"] += 1
            elif "indeed" in lo or "linkedin" in lo or "board" in lo:
                cnt["board"] += 1
            elif "career" in lo or "site" in lo or "direct" in lo:
                cnt["career_site"] += 1
            elif "agency" in lo or "recruiter" in lo:
                cnt["agency"] += 1
            else:
                cnt["other"] += 1
        return {**cnt, "app_count": len(cs), "status": "valid", "task_id": wf}

    if wf == "hr-screen-clinical-npi-oig-gate":
        ap, ex = _cells(f["applicants"]), _cells(f["exclusions"])
        if ap is None or ex is None:
            return _inv(wf)
        if any(len(r) != 1 or not NPI_PAT.fullmatch(r[0]) for r in ex):
            return _inv(wf)
        es = {r[0] for r in ex}
        fl = []
        for r in ap:
            if len(r) != 2 or not ID_PAT.fullmatch(r[0]) or not NPI_PAT.fullmatch(r[1]):
                return _inv(wf)
            if r[1] in es:
                fl.append(r[0])
        return {"applicant_count": len(ap), "blocked": bool(fl), "flagged_ids": sorted(fl), "status": "valid", "task_id": wf}

    if wf == "hr-offer-nonprofit-grant-split":
        sal, sp = f["salary_cents"], _cells(f["splits"])
        if type(sal) is not int or sal <= 0 or sp is None:
            return _inv(wf)
        ps = al = 0
        for r in sp:
            if len(r) != 2 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            p = _whole(r[1])
            if p is None or not (0 <= p <= 100):
                return _inv(wf)
            ps += p
            al += (sal * p) // 100
        return {"allocated_cents": al, "balanced": ps == 100, "fund_count": len(sp), "pct_total": ps, "status": "valid", "task_id": wf}

    if wf == "hr-healthcare-sanction-screen":
        st, sa = _cells(f["staff"]), _cells(f["sanctions"])
        if st is None or sa is None:
            return _inv(wf)
        if any(len(r) != 1 or not ID_PAT.fullmatch(r[0]) for r in sa):
            return _inv(wf)
        ss = {r[0].lower() for r in sa}
        ht = []
        for r in st:
            if len(r) != 2 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            if r[1].lower() in ss:
                ht.append(r[0])
        return {"hit_count": len(ht), "hit_ids": sorted(ht), "staff_count": len(st), "status": "valid", "task_id": wf}

    if wf == "hr-childcare-fingerprint-log":
        cl, ao, ld = _cells(f["clearances"]), f["as_of_date"], f["lead_days"]
        if cl is None or type(ao) is not str or type(ld) is not int or ld < 0:
            return _inv(wf)
        ao_o = _day_ord(ao)
        if ao_o is None:
            return _inv(wf)
        exp, due = [], []
        for r in cl:
            if len(r) != 2 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            eo = _day_ord(r[1])
            if eo is None:
                return _inv(wf)
            if eo < ao_o:
                exp.append(r[0])
            elif eo - ao_o <= ld:
                due.append(r[0])
        return {"due_ids": sorted(due), "expired_ids": sorted(exp), "staff_count": len(cl), "status": "valid", "task_id": wf}

    if wf == "hr-new-hire-state-report-lag":
        hs = _cells(f["hires"])
        if hs is None:
            return _inv(wf)
        late, pend = [], []
        for r in hs:
            if len(r) != 3 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            ho = _day_ord(r[1])
            if ho is None:
                return _inv(wf)
            if r[2] == "-":
                pend.append(r[0])
            else:
                fo = _day_ord(r[2])
                if fo is None or fo < ho:
                    return _inv(wf)
                if fo - ho > 20:
                    late.append(r[0])
        return {"hire_count": len(hs), "late_ids": sorted(late), "pending_ids": sorted(pend), "status": "valid", "task_id": wf}

    if wf == "hr-timecard-wa-meal-rest-rules":
        sh = _cells(f["shifts"])
        if sh is None:
            return _inv(wf)
        mv = rv = 0
        for r in sh:
            if len(r) != 4 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            h, m, rs = _whole(r[1]), _whole(r[2]), _whole(r[3])
            if h is None or m is None or rs is None or min(h, m, rs) < 0:
                return _inv(wf)
            mv += 1 if (h > 5 and m < 30) else 0
            rv += 1 if (rs < h // 4) else 0
        return {"compliant": (mv + rv) == 0, "meal_violations": mv, "rest_violations": rv, "shift_count": len(sh), "status": "valid", "task_id": wf}

    if wf == "hr-timecard-seattle-secure-sched":
        ed = _cells(f["edits"])
        if ed is None:
            return _inv(wf)
        sn = cl = 0
        for r in ed:
            if len(r) != 3 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            nd, gh = _whole(r[1]), _whole(r[2])
            if nd is None or gh is None or min(nd, gh) < 0:
                return _inv(wf)
            sn += 1 if nd < 14 else 0
            cl += 1 if gh < 10 else 0
        return {"clopening_count": cl, "edit_count": len(ed), "short_notice_count": sn, "status": "valid", "task_id": wf}

    if wf == "hr-timecard-training-meeting-pay":
        cp = _cells(f["completions"])
        if cp is None:
            return _inv(wf)
        ids, mins = [], 0
        for r in cp:
            if len(r) != 3 or not ID_PAT.fullmatch(r[0]) or r[1] not in ("in", "out"):
                return _inv(wf)
            m = _whole(r[2])
            if m is None or m < 0:
                return _inv(wf)
            if r[1] == "out":
                ids.append(r[0])
                mins += m
        return {"off_clock_ids": sorted(ids), "off_clock_minutes": mins, "record_count": len(cp), "status": "valid", "task_id": wf}

    if wf == "hr-pto-leave-donation-pool":
        tr = _cells(f["transfers"])
        if tr is None:
            return _inv(wf)
        tc = 0
        for r in tr:
            if len(r) != 3 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            h, rc = _whole(r[1]), _whole(r[2])
            if h is None or rc is None or h <= 0 or rc <= 0:
                return _inv(wf)
            tc += h * rc
        return {"bank_total_cents": tc, "status": "valid", "task_id": wf, "transfer_count": len(tr)}

    if wf == "hr-pto-carryover-yearend-sweep":
        bl, cap = _cells(f["balances"]), f["cap_hrs"]
        if bl is None or type(cap) is not int or cap < 0:
            return _inv(wf)
        rl = ff = 0
        for r in bl:
            if len(r) != 2 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            h = _whole(r[1])
            if h is None or h < 0:
                return _inv(wf)
            rl += min(h, cap)
            ff += max(0, h - cap)
        return {"employee_count": len(bl), "status": "valid", "task_id": wf, "total_forfeit_hrs": ff, "total_rollover_hrs": rl}

    if wf == "hr-pto-school-teacher-personal":
        tc, sc, pc = _cells(f["teachers"]), f["sick_cap"], f["personal_cap"]
        if tc is None or type(sc) is not int or sc < 0 or type(pc) is not int or pc < 0:
            return _inv(wf)
        ts = tp = 0
        for r in tc:
            if len(r) != 3 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            sk, pr = _whole(r[1]), _whole(r[2])
            if sk is None or pr is None or min(sk, pr) < 0:
                return _inv(wf)
            ts += min(sk, sc)
            tp += min(pr, pc)
        return {"carry_personal": tp, "carry_sick": ts, "status": "valid", "task_id": wf, "teacher_count": len(tc)}

    if wf == "hr-garnish-ca-ewg-calc":
        d, o, fl = f["disposable_cents"], f["order_cents"], f["floor_cents"]
        if any(type(x) is not int or x < 0 for x in (d, o, fl)):
            return _inv(wf)
        mw = min((d * 20) // 100, max(0, (d - fl) // 2))
        return {"capped": o > mw, "max_withhold_cents": mw, "status": "valid", "task_id": wf, "withheld_cents": min(o, mw)}

    if wf == "hr-ben-union-hw-trust-remit":
        cr = _cells(f["crafts"])
        if cr is None:
            return _inv(wf)
        th = tc = 0
        for r in cr:
            if len(r) != 3 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            h, rc = _whole(r[1]), _whole(r[2])
            if h is None or rc is None or min(h, rc) < 0:
                return _inv(wf)
            th += h
            tc += h * rc
        return {"craft_count": len(cr), "remit_cents": tc, "status": "valid", "task_id": wf, "total_hours": th}

    if wf == "hr-aca-edu-adjunct-225hr-rule":
        fa = _cells(f["faculty"])
        if fa is None:
            return _inv(wf)
        ft = []
        for r in fa:
            if len(r) != 2 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            cr = _whole(r[1])
            if cr is None or cr < 0:
                return _inv(wf)
            if cr * 225 >= 3000:
                ft.append(r[0])
        return {"faculty_count": len(fa), "ft_count": len(ft), "ft_eligible_ids": sorted(ft), "status": "valid", "task_id": wf}

    if wf == "hr-ofccp-aap-utilization-goals":
        gr = _cells(f["groups"])
        if gr is None:
            return _inv(wf)
        gl = []
        for r in gr:
            if len(r) != 4 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            tot, inc, av = _whole(r[1]), _whole(r[2]), _whole(r[3])
            if tot is None or inc is None or av is None or tot <= 0 or not (0 <= inc <= tot) or not (0 <= av <= 10000):
                return _inv(wf)
            if ((inc * 10000) // tot) * 100 < av * 80:
                gl.append(r[0])
        return {"goal_count": len(gl), "goal_group_ids": sorted(gl), "group_count": len(gr), "status": "valid", "task_id": wf}

    if wf == "hr-comp-compa-ratio-penetration":
        s, mn, md, mx = f["salary_cents"], f["band_min_cents"], f["band_mid_cents"], f["band_max_cents"]
        if any(type(x) is not int or x <= 0 for x in (s, mn, md, mx)) or mn >= mx:
            return _inv(wf)
        cb = int((Decimal(s) * Decimal(10000) / Decimal(md)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        pb = int((Decimal(s - mn) * Decimal(10000) / Decimal(mx - mn)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return {"compa_bp": cb, "penetration_bp": pb, "status": "valid", "task_id": wf}

    if wf == "hr-comp-red-green-circle-fix":
        em = _cells(f["employees"])
        if em is None:
            return _inv(wf)
        rc = lc = gn = rn = 0
        for r in em:
            if len(r) != 4 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            s, mn, mx = _whole(r[1]), _whole(r[2]), _whole(r[3])
            if s is None or mn is None or mx is None or s <= 0 or mn <= 0 or mx <= mn:
                return _inv(wf)
            if s < mn:
                gn += 1
                rc += mn - s
            elif s > mx:
                rn += 1
                lc += s - mx
        return {"employee_count": len(em), "green_count": gn, "lump_total_cents": lc, "raise_total_cents": rc, "red_count": rn, "status": "valid", "task_id": wf}

    if wf == "hr-comp-total-rewards-statement":
        keys = ("base_cents", "bonus_cents", "rsu_cents", "match_401k_cents", "health_er_cents")
        vs = [f[k] for k in keys]
        if any(type(x) is not int or x < 0 for x in vs):
            return _inv(wf)
        tot = sum(vs)
        csh = vs[0] + vs[1]
        return {"benefits_equity_cents": tot - csh, "cash_cents": csh, "status": "valid", "task_id": wf, "total_rewards_cents": tot}

    if wf == "hr-comp-signon-vs-merit-elig":
        hs, co = _cells(f["hires"]), f["cutoff_date"]
        if hs is None or type(co) is not str:
            return _inv(wf)
        co_o = _day_ord(co)
        if co_o is None:
            return _inv(wf)
        el, il = [], []
        for r in hs:
            if len(r) != 2 or not ID_PAT.fullmatch(r[0]):
                return _inv(wf)
            ho = _day_ord(r[1])
            if ho is None:
                return _inv(wf)
            (el if ho <= co_o else il).append(r[0])
        return {"eligible_ids": sorted(el), "hire_count": len(hs), "ineligible_ids": sorted(il), "status": "valid", "task_id": wf}

    return _inv(wf, "bad_shape")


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
    wf_exp, bullets = _read_memo(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        wf = obj.get("workflow")
        fields = obj.get("fields")
        if wf_exp is None or wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return ["FIX: missing an explicit input bullet key."]
        for k in fields:
            if k not in bullets:
                return ["FIX: unexpected key not listed in the input."]
        for k in bullets:
            if not _same(fields[k], bullets[k]):
                return ["FIX: a field value disagrees with the input bullet (copy quoted text verbatim with one pair of quotes, integers bare)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _eval_wf(wf_exp, bullets)
        if not _same(obj, want):
            if obj.get("status") == "needs_more_data" and bullets:
                return ["FIX: you left fields empty even though the input has a bullet line. Extract every '- key: value' bullet verbatim into fields."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input has ZERO bullet lines, so return fields as an empty object {} (do NOT put the Subject title in fields)."]
            return ["FIX: rendered output disagrees with input bullets. Copy every bullet key verbatim (never omit keys, never leave fields empty when bullets exist, keep quoted text as one JSON value)."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        got = _eval_wf(obj["workflow"], obj["fields"])
        return [] if _same(got, exp) else ["FIX: computed result does not match expected."]
    return [] if _same(obj, exp) else ["FIX: output does not match expected."]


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
