#!/usr/bin/env python3
"""Independent clean-room verifier for hr-offer-equity-vesting-table (15 HR comp, equity & PTO standards)."""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "hr_clawback": "hr-offer-signon-clawback-sched",
    "hr_compa_ratio": "hr-comp-compa-ratio-penetration",
    "hr_fy1_bonus": "hr-offer-bonus-proration-calc",
    "hr_holiday_prorate": "hr-pto-parttime-holiday-prorate",
    "hr_hourly_fte": "hr-offer-hourly-fte-convert",
    "hr_kpi_bonus": "hr-comp-bonus-modifier-tieout",
    "hr_merit_pool": "hr-comp-merit-pool-prorate",
    "hr_ote_ramp": "hr-offer-sales-ote-ramp-math",
    "hr_pto_rollover": "hr-pto-carryover-yearend-sweep",
    "hr_q4_elig": "hr-comp-signon-vs-merit-elig",
    "hr_refresh_grant": "hr-comp-equity-refresh-sizing",
    "hr_rg_fix": "hr-comp-red-green-circle-fix",
    "hr_tenure_stepup": "hr-pto-tenure-tier-stepup",
    "hr_total_rewards": "hr-comp-total-rewards-statement",
    "hr_vest_ledger": "hr-offer-equity-vesting-table",
}

REQ_BY_TASK: dict[str, tuple[str, ...]] = {
    "hr-offer-equity-vesting-table": ("total_shares", "total_months", "cliff_months", "cadence"),
    "hr-offer-signon-clawback-sched": ("bonus_cents", "term_months", "method", "term_month"),
    "hr-offer-sales-ote-ramp-math": (
        "base_cents", "target_var_cents", "ote_cents", "draw_type",
        "monthly_draw_cents", "ramp_months", "monthly_earned_comm_cents",
    ),
    "hr-offer-bonus-proration-calc": (
        "hire_date", "fy_start", "fy_end", "cutoff_date", "base_salary_cents", "target_bonus_bp",
    ),
    "hr-offer-hourly-fte-convert": (
        "hourly_rate_cents", "weekly_hours_tenths", "stated_fte_bp",
        "stated_annual_cents", "stated_classification",
    ),
    "hr-comp-compa-ratio-penetration": ("employees",),
    "hr-comp-red-green-circle-fix": ("employees",),
    "hr-comp-bonus-modifier-tieout": ("funded_pool_cents", "company_funding_bp", "fy_days", "employees"),
    "hr-comp-total-rewards-statement": ("employees",),
    "hr-comp-equity-refresh-sizing": ("vwap_30d_cents", "employees"),
    "hr-comp-merit-pool-prorate": ("dept_budget_bp", "cycle_start", "cycle_end", "matrix_bp", "employees"),
    "hr-comp-signon-vs-merit-elig": ("merit_cutoff_date", "bonus_cutoff_date", "employees"),
    "hr-pto-carryover-yearend-sweep": ("employees",),
    "hr-pto-parttime-holiday-prorate": (
        "fte_bp", "full_holiday_hours_tenths", "scheduled_weekdays", "holidays",
    ),
    "hr-pto-tenure-tier-stepup": ("hire_date", "period_start", "period_end", "tiers"),
}

CSV_SINGLE_EMP = frozenset({
    "hr-comp-red-green-circle-fix",
    "hr-comp-total-rewards-statement",
    "hr-pto-carryover-yearend-sweep",
})
DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _reject_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    res: dict[str, Any] = {}
    for k, v in pairs:
        if k in res:
            raise ValueError(f"duplicate key: {k}")
        res[k] = v
    return res


def _reject_const(tok: str) -> Any:
    raise ValueError(f"invalid constant: {tok}")


def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_reject_dups, parse_constant=_reject_const)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        if a.keys() != b.keys():
            return False
        return all(_eq(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _is_ascii_uint(s: str) -> bool:
    return len(s) > 0 and all("0" <= c <= "9" for c in s)


def _div_even(num: int, den: int) -> int:
    """Pure-integer half-to-even rounding for num / den with den > 0."""
    if den <= 0:
        raise ValueError("denominator must be positive")
    neg = num < 0
    anum = -num if neg else num
    q, r = divmod(anum, den)
    twice_r = r * 2
    if twice_r > den or (twice_r == den and (q & 1) == 1):
        q += 1
    return -q if neg else q


def _chk_int(v: Any, lo: int, hi: int) -> int | None:
    if type(v) is not int or v < lo or v > hi:
        return None
    return v


def _chk_csv_int(s: str, lo: int, hi: int) -> int | None:
    if type(s) is not str or not _is_ascii_uint(s):
        return None
    sig = s.lstrip("0") or "0"
    if len(sig) > len(str(hi)):
        return None
    val = int(sig)
    return val if lo <= val <= hi else None


def _chk_str(v: Any, max_len: int = 64) -> str | None:
    if type(v) is not str or not v or v.strip() != v or len(v) > max_len:
        return None
    return v


def _chk_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    parts = (v[0:4], v[5:7], v[8:10])
    if not all(_is_ascii_uint(p) for p in parts):
        return None
    y = int(parts[0])
    if not (1900 <= y <= 2200):
        return None
    try:
        return date(y, int(parts[1]), int(parts[2]))
    except ValueError:
        return None


def _scan_csv(text: Any, header: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    """Independent strict RFC 4180 CSV state machine."""
    if type(text) is not str or len(text) == 0 or len(text) > 262144:
        return None
    records: list[list[str]] = []
    rec: list[str] = []
    field: list[str] = []
    state = "START_FIELD"
    idx = 0
    n = len(text)
    while idx < n:
        ch = text[idx]
        if state == "START_FIELD":
            if ch == '"':
                state = "IN_QUOTES"
            elif ch == ",":
                rec.append("")
            elif ch == "\n":
                rec.append("")
                records.append(rec)
                rec = []
            elif ch == "\r":
                if idx + 1 >= n or text[idx + 1] != "\n":
                    return None
                rec.append("")
                records.append(rec)
                rec = []
                idx += 1
            else:
                field.append(ch)
                state = "IN_PLAIN"
        elif state == "IN_PLAIN":
            if ch == '"':
                return None
            if ch == ",":
                rec.append("".join(field))
                field = []
                state = "START_FIELD"
            elif ch == "\n":
                rec.append("".join(field))
                field = []
                records.append(rec)
                rec = []
                state = "START_FIELD"
            elif ch == "\r":
                if idx + 1 >= n or text[idx + 1] != "\n":
                    return None
                rec.append("".join(field))
                field = []
                records.append(rec)
                rec = []
                state = "START_FIELD"
                idx += 1
            else:
                field.append(ch)
        elif state == "IN_QUOTES":
            if ch == '"':
                if idx + 1 < n and text[idx + 1] == '"':
                    field.append('"')
                    idx += 1
                else:
                    state = "AFTER_QUOTE"
            else:
                field.append(ch)
        else:  # AFTER_QUOTE
            if ch == ",":
                rec.append("".join(field))
                field = []
                state = "START_FIELD"
            elif ch == "\n":
                rec.append("".join(field))
                field = []
                records.append(rec)
                rec = []
                state = "START_FIELD"
            elif ch == "\r":
                if idx + 1 >= n or text[idx + 1] != "\n":
                    return None
                rec.append("".join(field))
                field = []
                records.append(rec)
                rec = []
                state = "START_FIELD"
                idx += 1
            else:
                return None
        idx += 1

    if state == "IN_QUOTES":
        return None
    if state in ("IN_PLAIN", "AFTER_QUOTE"):
        rec.append("".join(field))
        records.append(rec)
    elif state == "START_FIELD" and rec:
        rec.append("")
        records.append(rec)

    if len(records) < 2 or tuple(records[0]) != header:
        return None
    body = records[1:]
    if not (1 <= len(body) <= max_rows):
        return None
    width = len(header)
    if any(len(r) != width or any(len(c) > 65536 for c in r) for r in body):
        return None
    return body


def _emit_csv_lf(rows: list[list[str]]) -> str:
    """Independent minimal-quoting RFC 4180 CSV serializer with single trailing LF."""
    lines: list[str] = []
    for row in rows:
        cells: list[str] = []
        for cell in row:
            if any(c in cell for c in (",", '"', "\r", "\n")):
                cells.append('"' + cell.replace('"', '""') + '"')
            else:
                cells.append(cell)
        lines.append(",".join(cells))
    return "\n".join(lines) + "\n"


def _bad(tid: str, reason: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "reason": reason}


def _anniversary_date(hire: date, years: int) -> date:
    """Analytical anniversary date (Feb 29 steps up on Mar 1 in non-leap years)."""
    y = hire.year + years
    if hire.month == 2 and hire.day == 29:
        is_leap = (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)
        return date(y, 2, 29) if is_leap else date(y, 3, 1)
    return date(y, hire.month, hire.day)


def _v_vest_ledger(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ts = _chk_int(p["total_shares"], 1, 10**10)
    tm = _chk_int(p["total_months"], 1, 120)
    cad = p["cadence"]
    if ts is None or tm is None or cad not in ("monthly", "quarterly"):
        return _bad(tid, "bad_value")
    cm = _chk_int(p["cliff_months"], 0, tm)
    if cm is None:
        return _bad(tid, "bad_value")
    step = 1 if cad == "monthly" else 3
    if (tm - cm) % step != 0:
        return _bad(tid, "bad_cadence")
    tranches: list[dict[str, Any]] = []
    if cm == tm:
        c_sh = ts
        tranches.append({"month": tm, "shares": ts, "cumulative_shares": ts, "is_cliff": True})
    else:
        c_sh = (ts * cm) // tm if cm > 0 else 0
        cum = 0
        if cm > 0:
            cum = c_sh
            tranches.append({"month": cm, "shares": c_sh, "cumulative_shares": cum, "is_cliff": True})
        cnt = (tm - cm) // step
        rem = ts - c_sh
        base = rem // cnt
        extra = rem - base * cnt
        for i in range(cnt):
            sh = base + (1 if i >= cnt - extra else 0)
            cum += sh
            tranches.append({
                "month": cm + (i + 1) * step,
                "shares": sh,
                "cumulative_shares": cum,
                "is_cliff": False,
            })
    s_tot = sum(x["shares"] for x in tranches)
    return {
        "task_id": tid,
        "status": "valid",
        "cadence": cad,
        "total_shares": ts,
        "cliff_shares": c_sh,
        "tranche_count": len(tranches),
        "sum_shares": s_tot,
        "reconciled": s_tot == ts,
        "tranches": tranches,
    }


def _v_clawback(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    bon = _chk_int(p["bonus_cents"], 0, 10**12)
    tm = _chk_int(p["term_months"], 1, 60)
    meth = p["method"]
    if bon is None or tm is None or meth not in ("pro_rata", "cliff"):
        return _bad(tid, "bad_value")
    sel = _chk_int(p["term_month"], 0, tm)
    if sel is None:
        return _bad(tid, "bad_value")
    sched = [
        {
            "completed_months": m,
            "repayment_cents": (bon if m < tm else 0) if meth == "cliff" else _div_even(bon * (tm - m), tm),
        }
        for m in range(tm + 1)
    ]
    return {
        "task_id": tid,
        "status": "valid",
        "method": meth,
        "bonus_cents": bon,
        "term_months": tm,
        "term_month": sel,
        "selected_repayment_cents": sched[sel]["repayment_cents"],
        "full_vest_zero_verified": sched[tm]["repayment_cents"] == 0,
        "schedule": sched,
    }


def _v_ote_ramp(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    base = _chk_int(p["base_cents"], 0, 10**12)
    tvar = _chk_int(p["target_var_cents"], 0, 10**12)
    ote = _chk_int(p["ote_cents"], 0, 10**12)
    dt = p["draw_type"]
    md = _chk_int(p["monthly_draw_cents"], 0, 10**12)
    rm = _chk_int(p["ramp_months"], 0, 12)
    el = p["monthly_earned_comm_cents"]
    if None in (base, tvar, ote, md, rm) or dt not in ("recoverable", "non_recoverable"):
        return _bad(tid, "bad_value")
    if type(el) is not list or len(el) != 12:
        return _bad(tid, "bad_value")
    earned: list[int] = []
    for x in el:
        ix = _chk_int(x, 0, 10**12)
        if ix is None:
            return _bad(tid, "bad_value")
        earned.append(ix)
    assert base is not None and tvar is not None and ote is not None
    assert md is not None and rm is not None
    b_floor = base // 12
    b_rem = base - b_floor * 12
    bal = 0
    adv_tot = rep_tot = var_tot = 0
    months: list[dict[str, Any]] = []
    for m in range(1, 13):
        mb = b_floor + (1 if m > 12 - b_rem else 0)
        ec = earned[m - 1]
        in_ramp = m <= rm
        if dt == "non_recoverable":
            adv = max(0, md - ec) if in_ramp else 0
            rep = 0
            vp = ec + adv
        else:
            if in_ramp and ec < md:
                adv = md - ec
                rep = 0
                bal += adv
                vp = md
            elif in_ramp:
                adv = 0
                rep = min(bal, ec - md)
                bal -= rep
                vp = ec - rep
            else:
                adv = 0
                rep = min(bal, ec)
                bal -= rep
                vp = ec - rep
        adv_tot += adv
        rep_tot += rep
        var_tot += vp
        months.append({
            "month": m,
            "base_cents": mb,
            "earned_comm_cents": ec,
            "draw_advance_cents": adv,
            "draw_repaid_cents": rep,
            "var_payout_cents": vp,
            "total_cash_cents": mb + vp,
            "ending_draw_balance_cents": bal,
        })
    e_tot = sum(earned)
    cash_ok = (var_tot == e_tot + bal and bal == adv_tot - rep_tot) if dt == "recoverable" else (var_tot == e_tot + adv_tot and bal == 0)
    return {
        "task_id": tid,
        "status": "valid",
        "draw_type": dt,
        "ote_variance_cents": ote - base - tvar,
        "ote_reconciled": ote == base + tvar,
        "total_base_paid_cents": base,
        "total_earned_comm_cents": e_tot,
        "total_draw_advance_cents": adv_tot,
        "total_draw_repaid_cents": rep_tot,
        "total_var_payout_cents": var_tot,
        "total_first_year_cash_cents": base + var_tot,
        "ending_draw_balance_cents": bal,
        "cash_reconciled": cash_ok,
        "months": months,
    }


def _v_fy1_bonus(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    hd = _chk_date(p["hire_date"])
    fs = _chk_date(p["fy_start"])
    fe = _chk_date(p["fy_end"])
    cd = _chk_date(p["cutoff_date"])
    sal = _chk_int(p["base_salary_cents"], 0, 10**12)
    tbp = _chk_int(p["target_bonus_bp"], 0, 100000)
    if None in (hd, fs, fe, cd, sal, tbp):
        return _bad(tid, "bad_value")
    assert hd is not None and fs is not None and fe is not None and cd is not None
    assert sal is not None and tbp is not None
    if fs > cd or cd > fe:
        return _bad(tid, "bad_dates")
    fy_d = fe.toordinal() - fs.toordinal() + 1
    ann = _div_even(sal * tbp, 10000)
    if hd > cd:
        elig, ed, pro = False, 0, 0
    else:
        elig = True
        start_ord = max(hd.toordinal(), fs.toordinal())
        ed = fe.toordinal() - start_ord + 1
        pro = _div_even(sal * tbp * ed, 10000 * fy_d)
    return {
        "task_id": tid,
        "status": "valid",
        "eligible": elig,
        "fy_total_days": fy_d,
        "eligible_days": ed,
        "annual_target_bonus_cents": ann,
        "prorated_bonus_cents": pro,
    }


def _v_hourly_fte(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    hr = _chk_int(p["hourly_rate_cents"], 0, 10**9)
    wk = _chk_int(p["weekly_hours_tenths"], 1, 1680)
    sf = _chk_int(p["stated_fte_bp"], 1, 42000)
    sa = _chk_int(p["stated_annual_cents"], 0, 10**12)
    cl = p["stated_classification"]
    if None in (hr, wk, sf, sa) or cl not in ("non_exempt", "exempt"):
        return _bad(tid, "bad_value")
    assert hr is not None and wk is not None and sf is not None and sa is not None
    df = _div_even(wk * 10000, 400)
    ah = wk * 52
    ea = _div_even(hr * ah, 10)
    diff = sa - ea
    p_ok = -1 <= diff <= 1
    f_ok = sf == df
    c_ok = cl == "non_exempt"
    return {
        "task_id": tid,
        "status": "valid",
        "derived_fte_bp": df,
        "annual_hours_tenths": ah,
        "expected_annual_cents": ea,
        "annual_diff_cents": diff,
        "parity_within_1_cent": p_ok,
        "fte_matches": f_ok,
        "flsa_non_exempt_ok": c_ok,
        "all_checks_passed": p_ok and f_ok and c_ok,
    }


def _v_compa_ratio(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    items: list[tuple[str, int, int, int, int]] = []
    seen: set[str] = set()
    if "employees_csv" in p:
        brows = _scan_csv(
            p["bands_csv"],
            ("level", "geo", "band_min_cents", "band_mid_cents", "band_max_cents"),
            max_rows=500,
        )
        erows = _scan_csv(
            p["employees_csv"],
            ("emp_id", "level", "geo", "salary_cents"),
            max_rows=50,
        )
        if brows is None or erows is None:
            return _bad(tid, "bad_csv")
        bmap: dict[tuple[str, str], tuple[int, int, int]] = {}
        for br in brows:
            lv = _chk_str(br[0])
            ge = _chk_str(br[1])
            lo = _chk_csv_int(br[2], 1, 10**12)
            md = _chk_csv_int(br[3], 1, 10**12)
            hi = _chk_csv_int(br[4], 1, 10**12)
            if lv is None or ge is None or (lv, ge) in bmap or None in (lo, md, hi):
                return _bad(tid, "bad_band")
            assert lo is not None and md is not None and hi is not None
            if not (lo < md < hi):
                return _bad(tid, "bad_band")
            bmap[(lv, ge)] = (lo, md, hi)
        for er in erows:
            eid = _chk_str(er[0])
            lv = _chk_str(er[1])
            ge = _chk_str(er[2])
            s = _chk_csv_int(er[3], 0, 10**12)
            if eid is None or eid in seen or lv is None or ge is None or s is None:
                return _bad(tid, "bad_value")
            if (lv, ge) not in bmap:
                return _bad(tid, "bad_band")
            seen.add(eid)
            lo, md, hi = bmap[(lv, ge)]
            items.append((eid, s, lo, md, hi))
    else:
        emps = p["employees"]
        if type(emps) is not list or not (1 <= len(emps) <= 50):
            return _bad(tid, "bad_value")
        keys = {"emp_id", "salary_cents", "band_min_cents", "band_mid_cents", "band_max_cents"}
        for e in emps:
            if type(e) is not dict or set(e.keys()) != keys:
                return _bad(tid, "bad_shape")
            eid = _chk_str(e["emp_id"])
            s = _chk_int(e["salary_cents"], 0, 10**12)
            lo = _chk_int(e["band_min_cents"], 1, 10**12)
            md = _chk_int(e["band_mid_cents"], 1, 10**12)
            hi = _chk_int(e["band_max_cents"], 1, 10**12)
            if eid is None or eid in seen or None in (s, lo, md, hi):
                return _bad(tid, "bad_value")
            assert s is not None and lo is not None and md is not None and hi is not None
            if not (lo < md < hi):
                return _bad(tid, "bad_band")
            seen.add(eid)
            items.append((eid, s, lo, md, hi))
    rows: list[dict[str, Any]] = []
    gc = rc = ib = 0
    for eid, s, lo, md, hi in items:
        flag = "green_circle" if s < lo else ("red_circle" if s > hi else "in_band")
        if flag == "green_circle":
            gc += 1
        elif flag == "red_circle":
            rc += 1
        else:
            ib += 1
        rows.append({
            "emp_id": eid,
            "compa_ratio_bp": _div_even(s * 10000, md),
            "range_penetration_bp": _div_even((s - lo) * 10000, hi - lo),
            "outlier_flag": flag,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "employee_count": len(rows),
        "green_circle_count": gc,
        "red_circle_count": rc,
        "in_band_count": ib,
        "employees": rows,
    }


def _v_rg_fix(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    items: list[tuple[str, int, int, int, int]] = []
    seen: set[str] = set()
    if "employees_csv" in p:
        crows = _scan_csv(
            p["employees_csv"],
            ("emp_id", "salary_cents", "band_min_cents", "band_max_cents", "merit_bp"),
            max_rows=50,
        )
        if crows is None:
            return _bad(tid, "bad_csv")
        for r in crows:
            eid = _chk_str(r[0])
            s = _chk_csv_int(r[1], 0, 10**12)
            lo = _chk_csv_int(r[2], 1, 10**12)
            hi = _chk_csv_int(r[3], 1, 10**12)
            mb = _chk_csv_int(r[4], 0, 10000)
            if eid is None or eid in seen or None in (s, lo, hi, mb):
                return _bad(tid, "bad_value")
            assert s is not None and lo is not None and hi is not None and mb is not None
            if lo >= hi:
                return _bad(tid, "bad_band")
            seen.add(eid)
            items.append((eid, s, lo, hi, mb))
    else:
        emps = p["employees"]
        if type(emps) is not list or not (1 <= len(emps) <= 50):
            return _bad(tid, "bad_value")
        keys = {"emp_id", "salary_cents", "band_min_cents", "band_max_cents", "merit_bp"}
        for e in emps:
            if type(e) is not dict or set(e.keys()) != keys:
                return _bad(tid, "bad_shape")
            eid = _chk_str(e["emp_id"])
            s = _chk_int(e["salary_cents"], 0, 10**12)
            lo = _chk_int(e["band_min_cents"], 1, 10**12)
            hi = _chk_int(e["band_max_cents"], 1, 10**12)
            mb = _chk_int(e["merit_bp"], 0, 10000)
            if eid is None or eid in seen or None in (s, lo, hi, mb):
                return _bad(tid, "bad_value")
            assert s is not None and lo is not None and hi is not None and mb is not None
            if lo >= hi:
                return _bad(tid, "bad_band")
            seen.add(eid)
            items.append((eid, s, lo, hi, mb))
    rows: list[dict[str, Any]] = []
    tb = tl = 0
    for eid, s, lo, hi, mb in items:
        ma = _div_even(s * mb, 10000)
        if s > hi:
            st, fa, nb, br, ls = "red_circle", 0, s, 0, ma
        elif s < lo:
            st = "green_circle"
            fa = lo - s
            tgt = lo if s + ma < lo else s + ma
            nb = hi if tgt > hi else tgt
            br = nb - s
            ls = tgt - hi if tgt > hi else 0
        else:
            st = "in_band"
            fa = 0
            prop = s + ma
            nb = hi if prop > hi else prop
            br = nb - s
            ls = prop - hi if prop > hi else 0
        tb += br
        tl += ls
        rows.append({
            "emp_id": eid,
            "prior_status": st,
            "merit_award_cents": ma,
            "floor_adjustment_cents": fa,
            "base_raise_cents": br,
            "new_base_cents": nb,
            "lump_sum_cents": ls,
            "total_comp_action_cents": br + ls,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "total_base_raise_cents": tb,
        "total_lump_sum_cents": tl,
        "total_cost_cents": tb + tl,
        "employees": rows,
    }


def _v_kpi_bonus(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    pool = _chk_int(p["funded_pool_cents"], 0, 10**13)
    cf = _chk_int(p["company_funding_bp"], 0, 50000)
    fyd = _chk_int(p["fy_days"], 1, 366)
    emps = p["employees"]
    if None in (pool, cf, fyd) or type(emps) is not list or not (1 <= len(emps) <= 50):
        return _bad(tid, "bad_value")
    assert pool is not None and cf is not None and fyd is not None
    keys = {"emp_id", "target_bonus_cents", "indiv_mult_bp", "eligible_days"}
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    tot = 0
    for e in emps:
        if type(e) is not dict or set(e.keys()) != keys:
            return _bad(tid, "bad_shape")
        eid = _chk_str(e["emp_id"])
        tb = _chk_int(e["target_bonus_cents"], 0, 10**12)
        im = _chk_int(e["indiv_mult_bp"], 0, 50000)
        ed = _chk_int(e["eligible_days"], 0, fyd)
        if eid is None or eid in seen or None in (tb, im, ed):
            return _bad(tid, "bad_value")
        assert tb is not None and im is not None and ed is not None
        seen.add(eid)
        pay = _div_even(tb * cf * im * ed, 100000000 * fyd)
        tot += pay
        rows.append({"emp_id": eid, "payout_cents": pay})
    return {
        "task_id": tid,
        "status": "valid",
        "funded_pool_cents": pool,
        "total_payout_cents": tot,
        "pool_variance_cents": pool - tot,
        "within_pool": tot <= pool,
        "employees": rows,
    }


def _v_total_rewards(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    items: list[tuple[str, int, int, int, int, int, int]] = []
    seen: set[str] = set()
    if "employees_csv" in p:
        crows = _scan_csv(
            p["employees_csv"],
            (
                "emp_id", "base_cents", "bonus_cents", "rsu_vest_cents",
                "match_401k_cents", "er_health_cents", "stated_total_cents",
            ),
            max_rows=50,
        )
        if crows is None:
            return _bad(tid, "bad_csv")
        for r in crows:
            eid = _chk_str(r[0])
            b = _chk_csv_int(r[1], 0, 10**12)
            bo = _chk_csv_int(r[2], 0, 10**12)
            rs = _chk_csv_int(r[3], 0, 10**12)
            m4 = _chk_csv_int(r[4], 0, 10**12)
            hl = _chk_csv_int(r[5], 0, 10**12)
            st = _chk_csv_int(r[6], 0, 10**12)
            if eid is None or eid in seen or None in (b, bo, rs, m4, hl, st):
                return _bad(tid, "bad_value")
            assert b is not None and bo is not None and rs is not None
            assert m4 is not None and hl is not None and st is not None
            seen.add(eid)
            items.append((eid, b, bo, rs, m4, hl, st))
    else:
        emps = p["employees"]
        if type(emps) is not list or not (1 <= len(emps) <= 50):
            return _bad(tid, "bad_value")
        keys = {
            "emp_id", "base_cents", "bonus_cents", "rsu_vest_cents",
            "match_401k_cents", "er_health_cents", "stated_total_cents",
        }
        for e in emps:
            if type(e) is not dict or set(e.keys()) != keys:
                return _bad(tid, "bad_shape")
            eid = _chk_str(e["emp_id"])
            b = _chk_int(e["base_cents"], 0, 10**12)
            bo = _chk_int(e["bonus_cents"], 0, 10**12)
            rs = _chk_int(e["rsu_vest_cents"], 0, 10**12)
            m4 = _chk_int(e["match_401k_cents"], 0, 10**12)
            hl = _chk_int(e["er_health_cents"], 0, 10**12)
            st = _chk_int(e["stated_total_cents"], 0, 10**12)
            if eid is None or eid in seen or None in (b, bo, rs, m4, hl, st):
                return _bad(tid, "bad_value")
            assert b is not None and bo is not None and rs is not None
            assert m4 is not None and hl is not None and st is not None
            seen.add(eid)
            items.append((eid, b, bo, rs, m4, hl, st))
    rows: list[dict[str, Any]] = []
    tc = te = tb = tcomp = tst = 0
    ok = True
    for eid, b, bo, rs, m4, hl, st in items:
        cash = b + bo
        ben = m4 + hl
        comp = cash + rs + ben
        var = st - comp
        rec = var == 0
        ok = ok and rec
        tc += cash
        te += rs
        tb += ben
        tcomp += comp
        tst += st
        rows.append({
            "emp_id": eid,
            "cash_cents": cash,
            "equity_cents": rs,
            "benefits_cents": ben,
            "computed_total_cents": comp,
            "stated_total_cents": st,
            "variance_cents": var,
            "reconciled": rec,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "total_cash_cents": tc,
        "total_equity_cents": te,
        "total_benefits_cents": tb,
        "total_computed_cents": tcomp,
        "total_stated_cents": tst,
        "total_variance_cents": tst - tcomp,
        "all_reconciled": ok,
        "employees": rows,
    }


def _v_refresh_grant(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    vwap = _chk_int(p["vwap_30d_cents"], 1, 10**9)
    emps = p["employees"]
    if vwap is None or type(emps) is not list or not (1 <= len(emps) <= 50):
        return _bad(tid, "bad_value")
    keys = {
        "emp_id", "level_target_cents", "rating_mult_bp",
        "unvested_overhang_cents", "overhang_credit_bp",
    }
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    tsh = tval = 0
    for e in emps:
        if type(e) is not dict or set(e.keys()) != keys:
            return _bad(tid, "bad_shape")
        eid = _chk_str(e["emp_id"])
        lt = _chk_int(e["level_target_cents"], 0, 10**12)
        rm = _chk_int(e["rating_mult_bp"], 0, 50000)
        oh = _chk_int(e["unvested_overhang_cents"], 0, 10**12)
        oc = _chk_int(e["overhang_credit_bp"], 0, 10000)
        if eid is None or eid in seen or None in (lt, rm, oh, oc):
            return _bad(tid, "bad_value")
        assert lt is not None and rm is not None and oh is not None and oc is not None
        seen.add(eid)
        g_num = lt * rm
        o_num = oh * oc
        n_num = g_num - o_num if g_num > o_num else 0
        sh = _div_even(n_num, 10000 * vwap)
        imp = sh * vwap
        tsh += sh
        tval += imp
        rows.append({
            "emp_id": eid,
            "gross_target_cents": _div_even(g_num, 10000),
            "overhang_offset_cents": _div_even(o_num, 10000),
            "net_refresh_value_cents": _div_even(n_num, 10000),
            "refresh_shares": sh,
            "implied_grant_value_cents": imp,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "vwap_30d_cents": vwap,
        "total_refresh_shares": tsh,
        "total_implied_grant_value_cents": tval,
        "employees": rows,
    }


def _v_merit_pool(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    db = _chk_int(p["dept_budget_bp"], 0, 10000)
    cs = _chk_date(p["cycle_start"])
    ce = _chk_date(p["cycle_end"])
    mat = p["matrix_bp"]
    emps = p["employees"]
    if None in (db, cs, ce) or type(mat) is not dict or not mat or type(emps) is not list or not (1 <= len(emps) <= 50):
        return _bad(tid, "bad_value")
    assert db is not None and cs is not None and ce is not None
    if cs > ce:
        return _bad(tid, "bad_dates")
    parsed_mat: dict[str, dict[str, int]] = {}
    for k, v in mat.items():
        rk = _chk_str(k)
        if rk is None or type(v) is not dict or set(v.keys()) != {"low", "mid", "high"}:
            return _bad(tid, "bad_matrix")
        lo = _chk_int(v["low"], 0, 10000)
        md = _chk_int(v["mid"], 0, 10000)
        hi = _chk_int(v["high"], 0, 10000)
        if None in (lo, md, hi):
            return _bad(tid, "bad_matrix")
        assert lo is not None and md is not None and hi is not None
        parsed_mat[rk] = {"low": lo, "mid": md, "high": hi}
    cdays = ce.toordinal() - cs.toordinal() + 1
    keys = {"emp_id", "salary_cents", "band_mid_cents", "rating", "hire_date"}
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    tbase = ebase = tinc = 0
    for e in emps:
        if type(e) is not dict or set(e.keys()) != keys:
            return _bad(tid, "bad_shape")
        eid = _chk_str(e["emp_id"])
        sal = _chk_int(e["salary_cents"], 0, 10**12)
        mid = _chk_int(e["band_mid_cents"], 1, 10**12)
        rat = _chk_str(e["rating"])
        hd = _chk_date(e["hire_date"])
        if eid is None or eid in seen or None in (sal, mid, rat, hd) or rat not in parsed_mat:
            return _bad(tid, "bad_value")
        assert sal is not None and mid is not None and rat is not None and hd is not None
        seen.add(eid)
        bkt = "low" if sal * 20 < mid * 19 else ("high" if sal * 20 > mid * 21 else "mid")
        rbp = parsed_mat[rat][bkt]
        tbase += sal
        if hd > ce:
            ed, inc = 0, 0
        else:
            ebase += sal
            ed = ce.toordinal() - max(hd.toordinal(), cs.toordinal()) + 1
            inc = _div_even(sal * rbp * ed, 10000 * cdays)
        tinc += inc
        rows.append({
            "emp_id": eid,
            "compa_bucket": bkt,
            "matrix_rate_bp": rbp,
            "eligible_days": ed,
            "increase_cents": inc,
            "new_salary_cents": sal + inc,
        })
    pool = _div_even(ebase * db, 10000)
    return {
        "task_id": tid,
        "status": "valid",
        "cycle_total_days": cdays,
        "total_base_salary_cents": tbase,
        "eligible_base_salary_cents": ebase,
        "approved_merit_pool_cents": pool,
        "total_increase_cents": tinc,
        "pool_variance_cents": pool - tinc,
        "within_pool": tinc <= pool,
        "employees": rows,
    }


def _v_q4_elig(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    mc = _chk_date(p["merit_cutoff_date"])
    bc = _chk_date(p["bonus_cutoff_date"])
    if None in (mc, bc):
        return _bad(tid, "bad_value")
    assert mc is not None and bc is not None
    items: list[tuple[str, date]] = []
    seen: set[str] = set()
    if "employees_csv" in p:
        crows = _scan_csv(p["employees_csv"], ("emp_id", "hire_date"), max_rows=50)
        if crows is None:
            return _bad(tid, "bad_csv")
        for r in crows:
            eid = _chk_str(r[0])
            hd = _chk_date(r[1])
            if eid is None or eid in seen or hd is None:
                return _bad(tid, "bad_value")
            seen.add(eid)
            items.append((eid, hd))
    else:
        emps = p["employees"]
        if type(emps) is not list or not (1 <= len(emps) <= 50):
            return _bad(tid, "bad_value")
        for e in emps:
            if type(e) is not dict or set(e.keys()) != {"emp_id", "hire_date"}:
                return _bad(tid, "bad_shape")
            eid = _chk_str(e["emp_id"])
            hd = _chk_date(e["hire_date"])
            if eid is None or eid in seen or hd is None:
                return _bad(tid, "bad_value")
            seen.add(eid)
            items.append((eid, hd))
    rows = [{"emp_id": eid, "merit_eligible": hd <= mc, "bonus_eligible": hd <= bc} for eid, hd in items]
    me_c = sum(1 for r in rows if r["merit_eligible"])
    be_c = sum(1 for r in rows if r["bonus_eligible"])
    return {
        "task_id": tid,
        "status": "valid",
        "employee_count": len(rows),
        "merit_eligible_count": me_c,
        "merit_ineligible_count": len(rows) - me_c,
        "bonus_eligible_count": be_c,
        "bonus_ineligible_count": len(rows) - be_c,
        "both_eligible_count": sum(1 for r in rows if r["merit_eligible"] and r["bonus_eligible"]),
        "neither_eligible_count": sum(1 for r in rows if not r["merit_eligible"] and not r["bonus_eligible"]),
        "employees": rows,
    }


def _v_pto_rollover(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    csv_mode = "employees_csv" in p
    items: list[tuple[str, str, int | None, int, int, int]] = []
    seen: set[str] = set()
    if csv_mode:
        crows = _scan_csv(
            p["employees_csv"],
            ("emp_id", "policy", "cap_tenths", "beginning_tenths", "accrued_tenths", "used_tenths"),
            max_rows=50,
        )
        if crows is None:
            return _bad(tid, "bad_csv")
        for r in crows:
            eid = _chk_str(r[0])
            pol = r[1]
            beg = _chk_csv_int(r[3], 0, 10**7)
            acc = _chk_csv_int(r[4], 0, 10**7)
            usd = _chk_csv_int(r[5], 0, 10**7)
            if eid is None or eid in seen or pol not in ("unlimited", "cap_and_forfeit", "cap_and_payout") or None in (beg, acc, usd):
                return _bad(tid, "bad_value")
            assert beg is not None and acc is not None and usd is not None
            if pol == "unlimited":
                if r[2] != "":
                    return _bad(tid, "bad_cap")
                cap: int | None = None
            else:
                cap = _chk_csv_int(r[2], 0, 10**7)
                if cap is None:
                    return _bad(tid, "bad_cap")
            seen.add(eid)
            items.append((eid, pol, cap, beg, acc, usd))
    else:
        emps = p["employees"]
        if type(emps) is not list or not (1 <= len(emps) <= 50):
            return _bad(tid, "bad_value")
        keys = {"emp_id", "policy", "cap_tenths", "beginning_tenths", "accrued_tenths", "used_tenths"}
        for e in emps:
            if type(e) is not dict or set(e.keys()) != keys:
                return _bad(tid, "bad_shape")
            eid = _chk_str(e["emp_id"])
            pol = e["policy"]
            beg = _chk_int(e["beginning_tenths"], 0, 10**7)
            acc = _chk_int(e["accrued_tenths"], 0, 10**7)
            usd = _chk_int(e["used_tenths"], 0, 10**7)
            if eid is None or eid in seen or pol not in ("unlimited", "cap_and_forfeit", "cap_and_payout") or None in (beg, acc, usd):
                return _bad(tid, "bad_value")
            assert beg is not None and acc is not None and usd is not None
            if pol == "unlimited":
                if e["cap_tenths"] is not None:
                    return _bad(tid, "bad_cap")
                cap = None
            else:
                cap = _chk_int(e["cap_tenths"], 0, 10**7)
                if cap is None:
                    return _bad(tid, "bad_cap")
            seen.add(eid)
            items.append((eid, pol, cap, beg, acc, usd))
    rows: list[dict[str, Any]] = []
    for eid, pol, cap, beg, acc, usd in items:
        pre = beg + acc - usd
        if pre < 0:
            return _bad(tid, "bad_value")
        if pol == "unlimited":
            roll, forf, pay = pre, 0, 0
        else:
            assert cap is not None
            roll = pre if pre < cap else cap
            ov = pre - roll
            forf = ov if pol == "cap_and_forfeit" else 0
            pay = ov if pol == "cap_and_payout" else 0
        rows.append({
            "emp_id": eid,
            "policy": pol,
            "pre_sweep_tenths": pre,
            "rollover_tenths": roll,
            "forfeited_tenths": forf,
            "payout_tenths": pay,
            "reconciled": beg + acc - usd - forf - pay == roll,
        })
    res: dict[str, Any] = {
        "task_id": tid,
        "status": "valid",
        "total_rollover_tenths": sum(r["rollover_tenths"] for r in rows),
        "total_forfeited_tenths": sum(r["forfeited_tenths"] for r in rows),
        "total_payout_tenths": sum(r["payout_tenths"] for r in rows),
        "all_reconciled": all(r["reconciled"] for r in rows),
        "employees": rows,
    }
    if csv_mode:
        out_rows = [
            ["emp_id", "policy", "pre_sweep_tenths", "rollover_tenths", "forfeited_tenths", "payout_tenths", "reconciled"]
        ] + [
            [
                r["emp_id"],
                r["policy"],
                str(r["pre_sweep_tenths"]),
                str(r["rollover_tenths"]),
                str(r["forfeited_tenths"]),
                str(r["payout_tenths"]),
                "true" if r["reconciled"] else "false",
            ]
            for r in rows
        ]
        res["rollover_csv"] = _emit_csv_lf(out_rows)
    return res


def _v_holiday_prorate(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    fte = _chk_int(p["fte_bp"], 1, 10000)
    ft = _chk_int(p["full_holiday_hours_tenths"], 1, 240)
    sc = p["scheduled_weekdays"]
    hl = p["holidays"]
    if None in (fte, ft) or type(sc) is not list or not (1 <= len(sc) <= 7):
        return _bad(tid, "bad_value")
    if type(hl) is not list or not (1 <= len(hl) <= 30):
        return _bad(tid, "bad_value")
    assert fte is not None and ft is not None
    if any(type(w) is not str or w not in DAY_NAMES for w in sc):
        return _bad(tid, "bad_weekday")
    sc_set = set(sc)
    if len(sc_set) != len(sc):
        return _bad(tid, "bad_weekday")
    pro = _div_even(ft * fte, 1000)
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    for h in hl:
        if type(h) is not dict or set(h.keys()) != {"name", "date"}:
            return _bad(tid, "bad_shape")
        nm = _chk_str(h["name"])
        dt = _chk_date(h["date"])
        if nm is None or dt is None or h["date"] in seen:
            return _bad(tid, "bad_value")
        seen.add(h["date"])
        wd = DAY_NAMES[dt.weekday()]
        on = wd in sc_set
        rows.append({
            "name": nm,
            "date": h["date"],
            "weekday": wd,
            "on_scheduled_workday": on,
            "unscheduled_flag": not on,
            "paid_hours_hundredths": pro,
        })
    s_cnt = sum(1 for r in rows if r["on_scheduled_workday"])
    return {
        "task_id": tid,
        "status": "valid",
        "prorated_holiday_hours_hundredths": pro,
        "scheduled_holiday_count": s_cnt,
        "unscheduled_holiday_count": len(rows) - s_cnt,
        "total_paid_hours_hundredths": pro * len(rows),
        "holidays": rows,
    }


def _v_tenure_stepup(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    hd = _chk_date(p["hire_date"])
    ps = _chk_date(p["period_start"])
    pe = _chk_date(p["period_end"])
    tiers = p["tiers"]
    if None in (hd, ps, pe) or type(tiers) is not list or not (1 <= len(tiers) <= 10):
        return _bad(tid, "bad_value")
    assert hd is not None and ps is not None and pe is not None
    if hd > ps or ps > pe:
        return _bad(tid, "bad_dates")
    pdays = pe.toordinal() - ps.toordinal() + 1
    if pdays > 366:
        return _bad(tid, "bad_period")
    ptiers: list[tuple[int, int]] = []
    for i, t in enumerate(tiers):
        if type(t) is not dict or set(t.keys()) != {"min_years", "period_grant_hundredths"}:
            return _bad(tid, "bad_shape")
        my = _chk_int(t["min_years"], 0, 100)
        gr = _chk_int(t["period_grant_hundredths"], 0, 100000)
        if my is None or gr is None:
            return _bad(tid, "bad_tier")
        if i == 0 and my != 0:
            return _bad(tid, "bad_tier")
        if i > 0 and my <= ptiers[-1][0]:
            return _bad(tid, "bad_tier")
        ptiers.append((my, gr))
    p_lo = ps.toordinal()
    p_hi = pe.toordinal() + 1
    segs: list[dict[str, Any]] = []
    weighted = 0
    for idx, (my, gr) in enumerate(ptiers):
        t_lo = _anniversary_date(hd, my).toordinal()
        t_hi = _anniversary_date(hd, ptiers[idx + 1][0]).toordinal() if idx + 1 < len(ptiers) else p_hi + 1
        ov_lo = max(p_lo, t_lo)
        ov_hi = min(p_hi, t_hi)
        if ov_hi > ov_lo:
            dc = ov_hi - ov_lo
            segs.append({"min_years": my, "days": dc, "period_grant_hundredths": gr})
            weighted += dc * gr
    return {
        "task_id": tid,
        "status": "valid",
        "period_days": pdays,
        "crossed_tier": len(segs) > 1,
        "prorated_grant_hundredths": _div_even(weighted, pdays),
        "days_reconciled": sum(s["days"] for s in segs) == pdays,
        "tier_segments": segs,
    }


VERIFIERS = {
    "hr-offer-equity-vesting-table": _v_vest_ledger,
    "hr-offer-signon-clawback-sched": _v_clawback,
    "hr-offer-sales-ote-ramp-math": _v_ote_ramp,
    "hr-offer-bonus-proration-calc": _v_fy1_bonus,
    "hr-offer-hourly-fte-convert": _v_hourly_fte,
    "hr-comp-compa-ratio-penetration": _v_compa_ratio,
    "hr-comp-red-green-circle-fix": _v_rg_fix,
    "hr-comp-bonus-modifier-tieout": _v_kpi_bonus,
    "hr-comp-total-rewards-statement": _v_total_rewards,
    "hr-comp-equity-refresh-sizing": _v_refresh_grant,
    "hr-comp-merit-pool-prorate": _v_merit_pool,
    "hr-comp-signon-vs-merit-elig": _v_q4_elig,
    "hr-pto-carryover-yearend-sweep": _v_pto_rollover,
    "hr-pto-parttime-holiday-prorate": _v_holiday_prorate,
    "hr-pto-tenure-tier-stepup": _v_tenure_stepup,
}


def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    key = next(iter(doc))
    tid = KEY_TO_TASK.get(key)
    if tid is None:
        return None, None
    payload = doc[key]
    req = REQ_BY_TASK[tid]
    if payload is None:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict:
        return tid, _bad(tid, "bad_shape")
    keys = set(payload.keys())

    if tid == "hr-comp-compa-ratio-penetration":
        if not keys.issubset({"employees", "employees_csv", "bands_csv"}):
            return tid, _bad(tid, "bad_shape")
        has_json = "employees" in payload
        has_csv = ("employees_csv" in payload) or ("bands_csv" in payload)
        if has_json and has_csv:
            return tid, _bad(tid, "bad_shape")
        if not has_json and not has_csv:
            return tid, {"task_id": tid, "status": "needs_more_data", "missing": ["employees"]}
        if has_json:
            if payload["employees"] is None:
                return tid, {"task_id": tid, "status": "needs_more_data", "missing": ["employees"]}
            return tid, VERIFIERS[tid](tid, payload)
        missing = sorted(k for k in ("bands_csv", "employees_csv") if k not in payload or payload[k] is None)
        if missing:
            return tid, {"task_id": tid, "status": "needs_more_data", "missing": missing}
        return tid, VERIFIERS[tid](tid, payload)

    if tid in CSV_SINGLE_EMP:
        if not keys.issubset({"employees", "employees_csv"}):
            return tid, _bad(tid, "bad_shape")
        has_json = "employees" in payload
        has_csv = "employees_csv" in payload
        if has_json and has_csv:
            return tid, _bad(tid, "bad_shape")
        if not has_json and not has_csv:
            return tid, {"task_id": tid, "status": "needs_more_data", "missing": ["employees"]}
        if has_json and payload["employees"] is None:
            return tid, {"task_id": tid, "status": "needs_more_data", "missing": ["employees"]}
        if has_csv and payload["employees_csv"] is None:
            return tid, {"task_id": tid, "status": "needs_more_data", "missing": ["employees_csv"]}
        return tid, VERIFIERS[tid](tid, payload)

    if tid == "hr-comp-signon-vs-merit-elig":
        if not keys.issubset({"merit_cutoff_date", "bonus_cutoff_date", "employees", "employees_csv"}):
            return tid, _bad(tid, "bad_shape")
        has_json = "employees" in payload
        has_csv = "employees_csv" in payload
        if has_json and has_csv:
            return tid, _bad(tid, "bad_shape")
        missing = [k for k in ("merit_cutoff_date", "bonus_cutoff_date") if k not in payload or payload[k] is None]
        if has_csv:
            if payload["employees_csv"] is None:
                missing.append("employees_csv")
        else:
            if not has_json or payload["employees"] is None:
                missing.append("employees")
        if missing:
            return tid, {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}
        return tid, VERIFIERS[tid](tid, payload)

    if not keys.issubset(set(req)):
        return tid, _bad(tid, "bad_shape")
    missing = sorted(k for k in req if k not in payload or payload[k] is None)
    if missing:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return tid, VERIFIERS[tid](tid, payload)


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        return ["FIX: task_id is missing or not in the 15 supported standards."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match the input route tag; check the routing table."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification; copy the entire input verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify hr-offer-equity-vesting-table output")
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
