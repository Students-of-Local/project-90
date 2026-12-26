#!/usr/bin/env python3
"""Deterministic pure-Python renderer for hr-people-ops-ext-a (20 workflows)."""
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


def _is_nonneg(v: Any) -> bool:
    return type(v) is int and v >= 0


def _is_pos(v: Any) -> bool:
    return type(v) is int and v > 0


def _is_txt(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0


def _pint(s: str) -> int | None:
    s = s.strip()
    return int(s) if INT_RE.fullmatch(s) else None


def _pday(s: str) -> int | None:
    s = s.strip()
    if not DATE_RE.fullmatch(s):
        return None
    try:
        return datetime.date.fromisoformat(s).toordinal()
    except ValueError:
        return None


def _rows(s: Any) -> list[list[str]] | None:
    if not _is_txt(s):
        return None
    parts = [p.strip() for p in s.split("|") if p.strip()]
    return [[c.strip() for c in p.split(":")] for p in parts] if parts else None


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, miss: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(miss)}


def _r_ramp_days(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("hires"))
    if recs is None:
        return _bad(wf)
    total = 0
    max_d = 0
    for r in recs:
        if len(r) != 3 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        s_o, m_o = _pday(r[1]), _pday(r[2])
        if s_o is None or m_o is None or m_o < s_o:
            return _bad(wf)
        d = m_o - s_o
        total += d
        if d > max_d:
            max_d = d
    return {"task_id": wf, "status": "valid", "hire_count": len(recs), "avg_ramp_days": total // len(recs), "max_ramp_days": max_d}


def _r_exit_themes(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("exits"))
    if recs is None:
        return _bad(wf)
    counts: dict[str, int] = {}
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]) or not SAFE_ID_RE.fullmatch(r[1]):
            return _bad(wf)
        counts[r[1]] = counts.get(r[1], 0) + 1
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0]
    return {"task_id": wf, "status": "valid", "exit_count": len(recs), "top_driver": top[0], "top_count": top[1]}


def _r_ot_wheel(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("workers"))
    if recs is None:
        return _bad(wf)
    best: list[tuple[int, str]] = []
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        hrs = _pint(r[1])
        if hrs is None or hrs < 0:
            return _bad(wf)
        best.append((hrs, r[0]))
    best.sort()
    return {"task_id": wf, "status": "valid", "worker_count": len(recs), "callout_id": best[0][1], "min_ot_hours": best[0][0]}


def _r_prn_min(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("workers"))
    min_s = f.get("min_shifts")
    if recs is None or not _is_pos(min_s):
        return _bad(wf)
    short = []
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        cnt = _pint(r[1])
        if cnt is None or cnt < 0:
            return _bad(wf)
        if cnt < min_s:
            short.append(r[0])
    return {"task_id": wf, "status": "valid", "worker_count": len(recs), "short_ids": sorted(short), "short_count": len(short)}


def _r_travel_taxhome(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    miles = f.get("miles")
    stipend_c = f.get("stipend_cents")
    gsa_c = f.get("gsa_cap_cents")
    if not _is_nonneg(miles) or not _is_nonneg(stipend_c) or not _is_pos(gsa_c):
        return _bad(wf)
    taxable = max(0, stipend_c - gsa_c)
    return {"task_id": wf, "status": "valid", "distance_ok": miles >= 50, "gsa_ok": stipend_c <= gsa_c, "taxable_cents": taxable}


def _r_caseload(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("workers"))
    cap = f.get("max_cases")
    if recs is None or not _is_pos(cap):
        return _bad(wf)
    over = []
    total = 0
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        cnt = _pint(r[1])
        if cnt is None or cnt < 0:
            return _bad(wf)
        total += cnt
        if cnt > cap:
            over.append(r[0])
    return {"task_id": wf, "status": "valid", "worker_count": len(recs), "total_cases": total, "over_cap_ids": sorted(over)}


def _r_mandated_rep(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("staff"))
    as_of = f.get("as_of_date")
    if recs is None or not _is_txt(as_of):
        return _bad(wf)
    ao = _pday(as_of)
    if ao is None:
        return _bad(wf)
    expired = []
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        eo = _pday(r[1])
        if eo is None:
            return _bad(wf)
        if eo < ao:
            expired.append(r[0])
    return {"task_id": wf, "status": "valid", "staff_count": len(recs), "expired_ids": sorted(expired), "compliant": len(expired) == 0}


def _r_bilingual(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("staff"))
    as_of = f.get("as_of_date")
    if recs is None or not _is_txt(as_of):
        return _bad(wf)
    ao = _pday(as_of)
    if ao is None:
        return _bad(wf)
    due = []
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        co = _pday(r[1])
        if co is None or co > ao:
            return _bad(wf)
        if ao - co > 1095:
            due.append(r[0])
    return {"task_id": wf, "status": "valid", "staff_count": len(recs), "recert_due_ids": sorted(due), "due_count": len(due)}


def _r_pslf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("employees"))
    if recs is None:
        return _bad(wf)
    qual = []
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        hrs = _pint(r[1])
        if hrs is None or hrs < 0:
            return _bad(wf)
        if hrs >= 30:
            qual.append(r[0])
    return {"task_id": wf, "status": "valid", "employee_count": len(recs), "qualifying_ids": sorted(qual), "qualifying_count": len(qual)}


def _r_sub_teacher(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("subs"))
    if recs is None:
        return _bad(wf)
    over = []
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        days = _pint(r[1])
        if days is None or days < 0:
            return _bad(wf)
        if days > 20:
            over.append(r[0])
    return {"task_id": wf, "status": "valid", "sub_count": len(recs), "over_cap_ids": sorted(over), "over_count": len(over)}


def _r_headstart(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("teachers"))
    if recs is None:
        return _bad(wf)
    ba = 0
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        deg = r[1].upper()
        if deg not in ("AA", "BA", "MA", "CDA"):
            return _bad(wf)
        if deg in ("BA", "MA"):
            ba += 1
    pct_bp = (ba * 10000) // len(recs)
    return {"task_id": wf, "status": "valid", "teacher_count": len(recs), "ba_plus_count": ba, "pct_bp": pct_bp, "gate_pass": pct_bp >= 5000}


def _r_longevity(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("employees"))
    if recs is None:
        return _bad(wf)
    tot_c = 0
    tier_counts = {"t0": 0, "t5": 0, "t10": 0, "t15": 0}
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        yrs = _pint(r[1])
        if yrs is None or yrs < 0:
            return _bad(wf)
        if yrs >= 15:
            tier_counts["t15"] += 1
            tot_c += 150000
        elif yrs >= 10:
            tier_counts["t10"] += 1
            tot_c += 100000
        elif yrs >= 5:
            tier_counts["t5"] += 1
            tot_c += 50000
        else:
            tier_counts["t0"] += 1
    return {"task_id": wf, "status": "valid", "employee_count": len(recs), "bonus_total_cents": tot_c, **tier_counts}


def _r_grant_nicra(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wages = f.get("wages_cents")
    fringe_bp = f.get("fringe_bp")
    indirect_bp = f.get("indirect_bp")
    if not _is_nonneg(wages) or not _is_nonneg(fringe_bp) or not _is_nonneg(indirect_bp):
        return _bad(wf)
    fringe = int((Decimal(wages) * Decimal(fringe_bp) / Decimal(10000)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    direct = wages + fringe
    indirect = int((Decimal(direct) * Decimal(indirect_bp) / Decimal(10000)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return {"task_id": wf, "status": "valid", "fringe_cents": fringe, "indirect_cents": indirect, "total_bill_cents": direct + indirect}


def _r_hcbs_80(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rev = f.get("medicaid_rev_cents")
    wages = f.get("direct_care_cents")
    if not _is_pos(rev) or not _is_nonneg(wages) or wages > rev:
        return _bad(wf)
    pct_bp = (wages * 10000) // rev
    return {"task_id": wf, "status": "valid", "wage_share_bp": pct_bp, "meets_80_rule": pct_bp >= 8000}


def _r_crisis_247(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("hours"))
    if recs is None:
        return _bad(wf)
    covered = set()
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[1]):
            return _bad(wf)
        hr = _pint(r[0])
        if hr is None or not (0 <= hr <= 23):
            return _bad(wf)
        covered.add(hr)
    gaps = [h for h in range(24) if h not in covered]
    return {"task_id": wf, "status": "valid", "covered_hours": len(covered), "gap_count": len(gaps), "sla_ok": len(gaps) == 0}


def _r_parapro(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("paras"))
    if recs is None:
        return _bad(wf)
    nonqual = []
    for r in recs:
        if len(r) != 3 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        creds = _pint(r[1])
        passed = r[2].lower()
        if creds is None or creds < 0 or passed not in ("yes", "no"):
            return _bad(wf)
        if creds < 48 and passed != "yes":
            nonqual.append(r[0])
    return {"task_id": wf, "status": "valid", "para_count": len(recs), "nonqual_ids": sorted(nonqual), "compliant": len(nonqual) == 0}


def _r_library_pt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("staff"))
    if recs is None:
        return _bad(wf)
    over = []
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        hrs = _pint(r[1])
        if hrs is None or hrs < 0:
            return _bad(wf)
        if hrs >= 1000:
            over.append(r[0])
    return {"task_id": wf, "status": "valid", "staff_count": len(recs), "at_or_over_1000_ids": sorted(over), "flag_count": len(over)}


def _r_servsafe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("staff"))
    as_of = f.get("as_of_date")
    if recs is None or not _is_txt(as_of):
        return _bad(wf)
    ao = _pday(as_of)
    if ao is None:
        return _bad(wf)
    expired = []
    for r in recs:
        if len(r) != 2 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        eo = _pday(r[1])
        if eo is None:
            return _bad(wf)
        if eo < ao:
            expired.append(r[0])
    return {"task_id": wf, "status": "valid", "staff_count": len(recs), "expired_ids": sorted(expired), "expired_count": len(expired)}


def _r_grievance_sla(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("cases"))
    as_of = f.get("as_of_date")
    if recs is None or not _is_txt(as_of):
        return _bad(wf)
    ao = _pday(as_of)
    if ao is None:
        return _bad(wf)
    caps = {"1": 10, "2": 15, "3": 30}
    overdue = []
    for r in recs:
        if len(r) != 3 or not SAFE_ID_RE.fullmatch(r[0]) or r[1] not in caps:
            return _bad(wf)
        fo = _pday(r[2])
        if fo is None or fo > ao:
            return _bad(wf)
        if ao - fo > caps[r[1]]:
            overdue.append(r[0])
    return {"task_id": wf, "status": "valid", "case_count": len(recs), "overdue_ids": sorted(overdue), "overdue_count": len(overdue)}


def _r_ethics_conflict(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    recs = _rows(f.get("assignments"))
    if recs is None:
        return _bad(wf)
    conflicts = []
    for r in recs:
        if len(r) != 3 or not SAFE_ID_RE.fullmatch(r[0]) or not SAFE_ID_RE.fullmatch(r[1]) or not SAFE_ID_RE.fullmatch(r[2]):
            return _bad(wf)
        if r[1].lower() == r[2].lower():
            conflicts.append(r[0])
    return {"task_id": wf, "status": "valid", "assignment_count": len(recs), "conflict_ids": sorted(conflicts), "conflict_count": len(conflicts)}


REQUIRED: dict[str, list[str]] = {
    "hr-analytics-time-to-productivity": ["hires"],
    "hr-analytics-stay-vs-exit-themes": ["exits"],
    "hr-wfm-ot-equalization-wheel": ["workers"],
    "hr-wfm-prn-perdiem-min-shifts": ["workers", "min_shifts"],
    "hr-wfm-travel-nurse-stipend-tax": ["miles", "stipend_cents", "gsa_cap_cents"],
    "hr-soc-caseworker-caseload-cap": ["workers", "max_cases"],
    "hr-soc-mandated-reporter-train": ["staff", "as_of_date"],
    "hr-soc-bilingual-stipend-recert": ["staff", "as_of_date"],
    "hr-soc-pslf-30h-qualifying-cert": ["employees"],
    "hr-soc-sub-teacher-cert-daycap": ["subs"],
    "hr-soc-headstart-credential-pct": ["teachers"],
    "hr-soc-longevity-pay-anniv-tier": ["employees"],
    "hr-soc-grant-indirect-fringe-rate": ["wages_cents", "fringe_bp", "indirect_bp"],
    "hr-soc-medicaid-direct-care-wage": ["medicaid_rev_cents", "direct_care_cents"],
    "hr-soc-crisis-line-247-coverage": ["hours"],
    "hr-soc-title-i-parapro-qual-qa": ["paras"],
    "hr-soc-library-page-parttime-cap": ["staff"],
    "hr-soc-food-handler-serve-safe": ["staff", "as_of_date"],
    "hr-soc-union-grievance-step-sla": ["cases", "as_of_date"],
    "hr-soc-ombudsman-ethics-conflict": ["assignments"],
}

HANDLERS = {
    "hr-analytics-time-to-productivity": _r_ramp_days,
    "hr-analytics-stay-vs-exit-themes": _r_exit_themes,
    "hr-wfm-ot-equalization-wheel": _r_ot_wheel,
    "hr-wfm-prn-perdiem-min-shifts": _r_prn_min,
    "hr-wfm-travel-nurse-stipend-tax": _r_travel_taxhome,
    "hr-soc-caseworker-caseload-cap": _r_caseload,
    "hr-soc-mandated-reporter-train": _r_mandated_rep,
    "hr-soc-bilingual-stipend-recert": _r_bilingual,
    "hr-soc-pslf-30h-qualifying-cert": _r_pslf,
    "hr-soc-sub-teacher-cert-daycap": _r_sub_teacher,
    "hr-soc-headstart-credential-pct": _r_headstart,
    "hr-soc-longevity-pay-anniv-tier": _r_longevity,
    "hr-soc-grant-indirect-fringe-rate": _r_grant_nicra,
    "hr-soc-medicaid-direct-care-wage": _r_hcbs_80,
    "hr-soc-crisis-line-247-coverage": _r_crisis_247,
    "hr-soc-title-i-parapro-qual-qa": _r_parapro,
    "hr-soc-library-page-parttime-cap": _r_library_pt,
    "hr-soc-food-handler-serve-safe": _r_servsafe,
    "hr-soc-union-grievance-step-sla": _r_grievance_sla,
    "hr-soc-ombudsman-ethics-conflict": _r_ethics_conflict,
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
