#!/usr/bin/env python3
"""Deterministic pure-Python renderer for hr-people-ops-admin-suite-a (20 workflows)."""
from __future__ import annotations

import datetime
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._:@/-]+$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
INT_RE = re.compile(r"^-?[0-9]+$")


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_nonneg_int(v: Any) -> bool:
    return type(v) is int and v >= 0


def _is_pos_int(v: Any) -> bool:
    return type(v) is int and v > 0


def _is_str(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0


def _to_int(s: str) -> int | None:
    s = s.strip()
    return int(s) if INT_RE.fullmatch(s) else None


def _iso_ord(s: str) -> int | None:
    s = s.strip()
    if not DATE_RE.fullmatch(s):
        return None
    try:
        return datetime.date.fromisoformat(s).toordinal()
    except ValueError:
        return None


def _rows(s: Any) -> list[list[str]] | None:
    if not _is_str(s):
        return None
    parts = [p.strip() for p in s.split("|") if p.strip()]
    return [[c.strip() for c in p.split(":")] for p in parts] if parts else None


def _rhu(num: Decimal) -> int:
    return int(num.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, miss: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(miss)}


def _r_referral_norm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("apps"))
    if recs is None:
        return _bad(wf)
    counts = {"referral": 0, "board": 0, "career_site": 0, "agency": 0, "other": 0}
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        raw = r[1].lower()
        if "ref" in raw or "emp" in raw:
            counts["referral"] += 1
        elif "indeed" in raw or "linkedin" in raw or "board" in raw:
            counts["board"] += 1
        elif "career" in raw or "site" in raw or "direct" in raw:
            counts["career_site"] += 1
        elif "agency" in raw or "recruiter" in raw:
            counts["agency"] += 1
        else:
            counts["other"] += 1
    return {"task_id": wf, "status": "valid", "app_count": len(recs), **counts}


def _r_npi_oig(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("applicants"))
    excl = _rows(f.get("exclusions"))
    if recs is None or excl is None:
        return _bad(wf)
    excl_set = set()
    for r in excl:
        if len(r) != 1 or not re.fullmatch(r"[0-9]{10}", r[0]):
            return _bad(wf)
        excl_set.add(r[0])
    flagged = []
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]) or not re.fullmatch(r"[0-9]{10}", r[1]):
            return _bad(wf)
        if r[1] in excl_set:
            flagged.append(r[0])
    return {"task_id": wf, "status": "valid", "applicant_count": len(recs), "flagged_ids": sorted(flagged), "blocked": len(flagged) > 0}


def _r_grant_split(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    salary = f.get("salary_cents")
    recs = _rows(f.get("splits"))
    if not _is_pos_int(salary) or recs is None:
        return _bad(wf)
    pct_sum = 0
    total_alloc = 0
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        pct = _to_int(r[1])
        if pct is None or pct < 0 or pct > 100:
            return _bad(wf)
        pct_sum += pct
        total_alloc += (salary * pct) // 100
    return {"task_id": wf, "status": "valid", "fund_count": len(recs), "pct_total": pct_sum, "balanced": pct_sum == 100, "allocated_cents": total_alloc}


def _r_sanction_scan(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    staff = _rows(f.get("staff"))
    sanct = _rows(f.get("sanctions"))
    if staff is None or sanct is None:
        return _bad(wf)
    s_set = set()
    for r in sanct:
        if len(r) != 1 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        s_set.add(r[0].lower())
    hits = []
    for r in staff:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        if r[1].lower() in s_set:
            hits.append(r[0])
    return {"task_id": wf, "status": "valid", "staff_count": len(staff), "hit_ids": sorted(hits), "hit_count": len(hits)}


def _r_clearance(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("clearances"))
    as_of = f.get("as_of_date")
    lead = f.get("lead_days")
    if recs is None or not _is_str(as_of) or not _is_nonneg_int(lead):
        return _bad(wf)
    ao = _iso_ord(as_of)
    if ao is None:
        return _bad(wf)
    expired = []
    due = []
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        eo = _iso_ord(r[1])
        if eo is None:
            return _bad(wf)
        if eo < ao:
            expired.append(r[0])
        elif eo - ao <= lead:
            due.append(r[0])
    return {"task_id": wf, "status": "valid", "staff_count": len(recs), "expired_ids": sorted(expired), "due_ids": sorted(due)}


def _r_newhire_sla(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("hires"))
    if recs is None:
        return _bad(wf)
    late = []
    pending = []
    for r in recs:
        if len(r) != 3 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        ho = _iso_ord(r[1])
        if ho is None:
            return _bad(wf)
        if r[2] == "-":
            pending.append(r[0])
        else:
            fo = _iso_ord(r[2])
            if fo is None or fo < ho:
                return _bad(wf)
            if fo - ho > 20:
                late.append(r[0])
    return {"task_id": wf, "status": "valid", "hire_count": len(recs), "late_ids": sorted(late), "pending_ids": sorted(pending)}


def _r_wa_meal_rest(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("shifts"))
    if recs is None:
        return _bad(wf)
    meal_v = rest_v = 0
    for r in recs:
        if len(r) != 4 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        hrs, meal_m, rests = _to_int(r[1]), _to_int(r[2]), _to_int(r[3])
        if hrs is None or meal_m is None or rests is None or hrs < 0 or meal_m < 0 or rests < 0:
            return _bad(wf)
        if hrs > 5 and meal_m < 30:
            meal_v += 1
        req_rests = hrs // 4
        if rests < req_rests:
            rest_v += 1
    return {"task_id": wf, "status": "valid", "shift_count": len(recs), "meal_violations": meal_v, "rest_violations": rest_v, "compliant": (meal_v + rest_v) == 0}


def _r_seattle_sched(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("edits"))
    if recs is None:
        return _bad(wf)
    late_edits = clopen = 0
    for r in recs:
        if len(r) != 3 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        notice_d, gap_h = _to_int(r[1]), _to_int(r[2])
        if notice_d is None or gap_h is None or notice_d < 0 or gap_h < 0:
            return _bad(wf)
        if notice_d < 14:
            late_edits += 1
        if gap_h < 10:
            clopen += 1
    return {"task_id": wf, "status": "valid", "edit_count": len(recs), "short_notice_count": late_edits, "clopening_count": clopen}


def _r_lms_otc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("completions"))
    if recs is None:
        return _bad(wf)
    otc_ids = []
    otc_mins = 0
    for r in recs:
        if len(r) != 3 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        clocked, mins = r[1], _to_int(r[2])
        if clocked not in ("in", "out") or mins is None or mins < 0:
            return _bad(wf)
        if clocked == "out":
            otc_ids.append(r[0])
            otc_mins += mins
    return {"task_id": wf, "status": "valid", "record_count": len(recs), "off_clock_ids": sorted(otc_ids), "off_clock_minutes": otc_mins}


def _r_pto_donate(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("transfers"))
    if recs is None:
        return _bad(wf)
    total_c = 0
    for r in recs:
        if len(r) != 3 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        hrs, rate_c = _to_int(r[1]), _to_int(r[2])
        if hrs is None or rate_c is None or hrs <= 0 or rate_c <= 0:
            return _bad(wf)
        total_c += hrs * rate_c
    return {"task_id": wf, "status": "valid", "transfer_count": len(recs), "bank_total_cents": total_c}


def _r_pto_carryover(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("balances"))
    cap = f.get("cap_hrs")
    if recs is None or not _is_nonneg_int(cap):
        return _bad(wf)
    roll = forfeit = 0
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        hrs = _to_int(r[1])
        if hrs is None or hrs < 0:
            return _bad(wf)
        if hrs > cap:
            roll += cap
            forfeit += hrs - cap
        else:
            roll += hrs
    return {"task_id": wf, "status": "valid", "employee_count": len(recs), "total_rollover_hrs": roll, "total_forfeit_hrs": forfeit}


def _r_teacher_pto(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("teachers"))
    sick_cap = f.get("sick_cap")
    pers_cap = f.get("personal_cap")
    if recs is None or not _is_nonneg_int(sick_cap) or not _is_nonneg_int(pers_cap):
        return _bad(wf)
    tot_sick = tot_pers = 0
    for r in recs:
        if len(r) != 3 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        sk, pr = _to_int(r[1]), _to_int(r[2])
        if sk is None or pr is None or sk < 0 or pr < 0:
            return _bad(wf)
        tot_sick += min(sk, sick_cap)
        tot_pers += min(pr, pers_cap)
    return {"task_id": wf, "status": "valid", "teacher_count": len(recs), "carry_sick": tot_sick, "carry_personal": tot_pers}


def _r_ca_garnish(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    disp = f.get("disposable_cents")
    order_c = f.get("order_cents")
    min_wage_floor = f.get("floor_cents")
    if not all(_is_nonneg_int(x) for x in (disp, order_c, min_wage_floor)):
        return _bad(wf)
    cap_20 = (disp * 20) // 100
    cap_floor = max(0, (disp - min_wage_floor) // 2)
    max_withhold = min(cap_20, cap_floor)
    withheld = min(order_c, max_withhold)
    return {"task_id": wf, "status": "valid", "max_withhold_cents": max_withhold, "withheld_cents": withheld, "capped": order_c > max_withhold}


def _r_union_hw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("crafts"))
    if recs is None:
        return _bad(wf)
    tot_hrs = tot_c = 0
    for r in recs:
        if len(r) != 3 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        hrs, rate_c = _to_int(r[1]), _to_int(r[2])
        if hrs is None or rate_c is None or hrs < 0 or rate_c < 0:
            return _bad(wf)
        tot_hrs += hrs
        tot_c += hrs * rate_c
    return {"task_id": wf, "status": "valid", "craft_count": len(recs), "total_hours": tot_hrs, "remit_cents": tot_c}


def _r_adjunct_aca(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("faculty"))
    if recs is None:
        return _bad(wf)
    ft_ids = []
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        credits = _to_int(r[1])
        if credits is None or credits < 0:
            return _bad(wf)
        # 2.25 hrs/credit >= 30 hrs/wk <=> credits * 225 >= 3000
        if credits * 225 >= 3000:
            ft_ids.append(r[0])
    return {"task_id": wf, "status": "valid", "faculty_count": len(recs), "ft_eligible_ids": sorted(ft_ids), "ft_count": len(ft_ids)}


def _r_ofccp_aap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("groups"))
    if recs is None:
        return _bad(wf)
    goals = []
    for r in recs:
        if len(r) != 4 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        tot, inc, avail_bp = _to_int(r[1]), _to_int(r[2]), _to_int(r[3])
        if tot is None or inc is None or avail_bp is None or tot <= 0 or inc < 0 or inc > tot or not (0 <= avail_bp <= 10000):
            return _bad(wf)
        inc_bp = (inc * 10000) // tot
        # 80% rule: inc_bp * 100 < avail_bp * 80
        if inc_bp * 100 < avail_bp * 80:
            goals.append(r[0])
    return {"task_id": wf, "status": "valid", "group_count": len(recs), "goal_group_ids": sorted(goals), "goal_count": len(goals)}


def _r_compa_ratio(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sal = f.get("salary_cents")
    bmin = f.get("band_min_cents")
    bmid = f.get("band_mid_cents")
    bmax = f.get("band_max_cents")
    if not all(_is_pos_int(x) for x in (sal, bmin, bmid, bmax)) or not (bmin < bmax):
        return _bad(wf)
    compa_bp = _rhu(Decimal(sal) * Decimal(10000) / Decimal(bmid))
    pen_bp = _rhu(Decimal(sal - bmin) * Decimal(10000) / Decimal(bmax - bmin))
    return {"task_id": wf, "status": "valid", "compa_bp": compa_bp, "penetration_bp": pen_bp}


def _r_red_green(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("employees"))
    if recs is None:
        return _bad(wf)
    raise_c = lump_c = green_n = red_n = 0
    for r in recs:
        if len(r) != 4 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        sal, mn, mx = _to_int(r[1]), _to_int(r[2]), _to_int(r[3])
        if sal is None or mn is None or mx is None or sal <= 0 or mn <= 0 or mx <= mn:
            return _bad(wf)
        if sal < mn:
            green_n += 1
            raise_c += mn - sal
        elif sal > mx:
            red_n += 1
            lump_c += sal - mx
    return {"task_id": wf, "status": "valid", "employee_count": len(recs), "green_count": green_n, "red_count": red_n, "raise_total_cents": raise_c, "lump_total_cents": lump_c}


def _r_total_rewards(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vals = [f.get(k) for k in ("base_cents", "bonus_cents", "rsu_cents", "match_401k_cents", "health_er_cents")]
    if not all(_is_nonneg_int(x) for x in vals):
        return _bad(wf)
    tot = sum(vals)
    cash = vals[0] + vals[1]
    return {"task_id": wf, "status": "valid", "cash_cents": cash, "benefits_equity_cents": tot - cash, "total_rewards_cents": tot}


def _r_merit_elig(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("hires"))
    cutoff = f.get("cutoff_date")
    if recs is None or not _is_str(cutoff):
        return _bad(wf)
    co = _iso_ord(cutoff)
    if co is None:
        return _bad(wf)
    elig = []
    inelig = []
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        ho = _iso_ord(r[1])
        if ho is None:
            return _bad(wf)
        if ho <= co:
            elig.append(r[0])
        else:
            inelig.append(r[0])
    return {"task_id": wf, "status": "valid", "hire_count": len(recs), "eligible_ids": sorted(elig), "ineligible_ids": sorted(inelig)}


REQUIRED: dict[str, list[str]] = {
    "hr-resume-referral-source-norm": ["apps"],
    "hr-screen-clinical-npi-oig-gate": ["applicants", "exclusions"],
    "hr-offer-nonprofit-grant-split": ["salary_cents", "splits"],
    "hr-healthcare-sanction-screen": ["staff", "sanctions"],
    "hr-childcare-fingerprint-log": ["clearances", "as_of_date", "lead_days"],
    "hr-new-hire-state-report-lag": ["hires"],
    "hr-timecard-wa-meal-rest-rules": ["shifts"],
    "hr-timecard-seattle-secure-sched": ["edits"],
    "hr-timecard-training-meeting-pay": ["completions"],
    "hr-pto-leave-donation-pool": ["transfers"],
    "hr-pto-carryover-yearend-sweep": ["balances", "cap_hrs"],
    "hr-pto-school-teacher-personal": ["teachers", "sick_cap", "personal_cap"],
    "hr-garnish-ca-ewg-calc": ["disposable_cents", "order_cents", "floor_cents"],
    "hr-ben-union-hw-trust-remit": ["crafts"],
    "hr-aca-edu-adjunct-225hr-rule": ["faculty"],
    "hr-ofccp-aap-utilization-goals": ["groups"],
    "hr-comp-compa-ratio-penetration": ["salary_cents", "band_min_cents", "band_mid_cents", "band_max_cents"],
    "hr-comp-red-green-circle-fix": ["employees"],
    "hr-comp-total-rewards-statement": ["base_cents", "bonus_cents", "rsu_cents", "match_401k_cents", "health_er_cents"],
    "hr-comp-signon-vs-merit-elig": ["hires", "cutoff_date"],
}

HANDLERS = {
    "hr-resume-referral-source-norm": _r_referral_norm,
    "hr-screen-clinical-npi-oig-gate": _r_npi_oig,
    "hr-offer-nonprofit-grant-split": _r_grant_split,
    "hr-healthcare-sanction-screen": _r_sanction_scan,
    "hr-childcare-fingerprint-log": _r_clearance,
    "hr-new-hire-state-report-lag": _r_newhire_sla,
    "hr-timecard-wa-meal-rest-rules": _r_wa_meal_rest,
    "hr-timecard-seattle-secure-sched": _r_seattle_sched,
    "hr-timecard-training-meeting-pay": _r_lms_otc,
    "hr-pto-leave-donation-pool": _r_pto_donate,
    "hr-pto-carryover-yearend-sweep": _r_pto_carryover,
    "hr-pto-school-teacher-personal": _r_teacher_pto,
    "hr-garnish-ca-ewg-calc": _r_ca_garnish,
    "hr-ben-union-hw-trust-remit": _r_union_hw,
    "hr-aca-edu-adjunct-225hr-rule": _r_adjunct_aca,
    "hr-ofccp-aap-utilization-goals": _r_ofccp_aap,
    "hr-comp-compa-ratio-penetration": _r_compa_ratio,
    "hr-comp-red-green-circle-fix": _r_red_green,
    "hr-comp-total-rewards-statement": _r_total_rewards,
    "hr-comp-signon-vs-merit-elig": _r_merit_elig,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _bad(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _bad(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    out = render_payload(obj)
    print(json.dumps(out, separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
