#!/usr/bin/env python3
"""Deterministic renderer for hr-offer-equity-vesting-table (15 HR comp, equity & PTO standards)."""
from __future__ import annotations

import argparse
import csv
from datetime import date, timedelta
from fractions import Fraction
import io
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

REQ_FIELDS: dict[str, tuple[str, ...]] = {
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

CSV_EMP_ONLY = frozenset({
    "hr-comp-red-green-circle-fix",
    "hr-comp-total-rewards-statement",
    "hr-pto-carryover-yearend-sweep",
})
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
WEEKDAY_SET = frozenset(WEEKDAYS)


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate key: {k}")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(f"non-finite number: {tok}")


def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)


def _ascii_digits(s: str) -> bool:
    return bool(s) and all("0" <= ch <= "9" for ch in s)


def _int_in(val: Any, lo: int, hi: int) -> int | None:
    if type(val) is not int or val < lo or val > hi:
        return None
    return val


def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if type(cell) is not str or not _ascii_digits(cell):
        return None
    sig = cell.lstrip("0") or "0"
    if len(sig) > len(str(hi)):
        return None
    v = int(sig)
    if v < lo or v > hi:
        return None
    return v


def _str_id(val: Any, max_len: int = 64) -> str | None:
    if type(val) is not str or not val or val.strip() != val or len(val) > max_len:
        return None
    return val


def _parse_date(val: Any) -> date | None:
    if type(val) is not str or len(val) != 10 or val[4] != "-" or val[7] != "-":
        return None
    ys, ms, ds = val[0:4], val[5:7], val[8:10]
    if not (_ascii_digits(ys) and _ascii_digits(ms) and _ascii_digits(ds)):
        return None
    y = int(ys)
    if not (1900 <= y <= 2200):
        return None
    try:
        return date(y, int(ms), int(ds))
    except ValueError:
        return None


def _parse_strict_csv(raw: Any, expected_header: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    """Strict RFC 4180 CSV parser rejecting stray quotes, bare CR outside quotes, and blank records."""
    if type(raw) is not str or not raw or len(raw) > 262144:
        return None
    n = len(raw)
    i = 0
    rows: list[list[str]] = []
    cur_row: list[str] = []
    while i < n:
        if raw[i] == '"':
            i += 1
            chars: list[str] = []
            closed = False
            while i < n:
                ch = raw[i]
                if ch == '"':
                    if i + 1 < n and raw[i + 1] == '"':
                        chars.append('"')
                        i += 2
                    else:
                        i += 1
                        closed = True
                        break
                else:
                    chars.append(ch)
                    i += 1
            if not closed:
                return None
            cur_row.append("".join(chars))
            if i == n:
                rows.append(cur_row)
                cur_row = []
                break
            ch = raw[i]
            if ch == ",":
                i += 1
                if i == n:
                    cur_row.append("")
                    rows.append(cur_row)
                    cur_row = []
            elif ch == "\n":
                rows.append(cur_row)
                cur_row = []
                i += 1
            elif ch == "\r":
                if i + 1 >= n or raw[i + 1] != "\n":
                    return None
                rows.append(cur_row)
                cur_row = []
                i += 2
            else:
                return None
        else:
            start = i
            while i < n and raw[i] not in (",", "\n", "\r", '"'):
                i += 1
            if i < n and raw[i] == '"':
                return None
            cur_row.append(raw[start:i])
            if i == n:
                rows.append(cur_row)
                cur_row = []
                break
            ch = raw[i]
            if ch == ",":
                i += 1
                if i == n:
                    cur_row.append("")
                    rows.append(cur_row)
                    cur_row = []
            elif ch == "\n":
                rows.append(cur_row)
                cur_row = []
                i += 1
            elif ch == "\r":
                if i + 1 >= n or raw[i + 1] != "\n":
                    return None
                rows.append(cur_row)
                cur_row = []
                i += 2
    if cur_row:
        rows.append(cur_row)
    if len(rows) < 2:
        return None
    if tuple(rows[0]) != expected_header:
        return None
    ncols = len(expected_header)
    data = rows[1:]
    if not (1 <= len(data) <= max_rows):
        return None
    for r in data:
        if len(r) != ncols or any(len(c) > 65536 for c in r):
            return None
    return data


def _format_csv_lf(rows: list[list[str]]) -> str:
    """Format rows with minimal quoting (including CR/LF) and single trailing LF."""
    records: list[str] = []
    for row in rows:
        buf = io.StringIO()
        w = csv.writer(
            buf,
            delimiter=",",
            quotechar='"',
            doublequote=True,
            quoting=csv.QUOTE_MINIMAL,
            lineterminator="\r\n",
        )
        w.writerow(row)
        rec = buf.getvalue()
        if not rec.endswith("\r\n"):
            raise ValueError("unexpected csv record separator")
        records.append(rec[:-2])
    return "\n".join(records) + "\n"


def _round_even(val: Fraction) -> int:
    return int(round(val))


def _inv(tid: str, reason: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "reason": reason}


def _check_missing(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict:
        return _inv(tid, "bad_shape")
    keys = set(payload.keys())

    if tid == "hr-comp-compa-ratio-penetration":
        if not keys.issubset({"employees", "employees_csv", "bands_csv"}):
            return _inv(tid, "bad_shape")
        has_json = "employees" in payload
        has_csv = ("employees_csv" in payload) or ("bands_csv" in payload)
        if has_json and has_csv:
            return _inv(tid, "bad_shape")
        if not has_json and not has_csv:
            return {"task_id": tid, "status": "needs_more_data", "missing": ["employees"]}
        if has_json:
            if payload["employees"] is None:
                return {"task_id": tid, "status": "needs_more_data", "missing": ["employees"]}
            return None
        missing = sorted(k for k in ("bands_csv", "employees_csv") if k not in payload or payload[k] is None)
        if missing:
            return {"task_id": tid, "status": "needs_more_data", "missing": missing}
        return None

    if tid in CSV_EMP_ONLY:
        if not keys.issubset({"employees", "employees_csv"}):
            return _inv(tid, "bad_shape")
        has_json = "employees" in payload
        has_csv = "employees_csv" in payload
        if has_json and has_csv:
            return _inv(tid, "bad_shape")
        if not has_json and not has_csv:
            return {"task_id": tid, "status": "needs_more_data", "missing": ["employees"]}
        if has_json and payload["employees"] is None:
            return {"task_id": tid, "status": "needs_more_data", "missing": ["employees"]}
        if has_csv and payload["employees_csv"] is None:
            return {"task_id": tid, "status": "needs_more_data", "missing": ["employees_csv"]}
        return None

    if tid == "hr-comp-signon-vs-merit-elig":
        if not keys.issubset({"merit_cutoff_date", "bonus_cutoff_date", "employees", "employees_csv"}):
            return _inv(tid, "bad_shape")
        has_json = "employees" in payload
        has_csv = "employees_csv" in payload
        if has_json and has_csv:
            return _inv(tid, "bad_shape")
        missing = [k for k in ("merit_cutoff_date", "bonus_cutoff_date") if k not in payload or payload[k] is None]
        if has_csv:
            if payload["employees_csv"] is None:
                missing.append("employees_csv")
        else:
            if not has_json or payload["employees"] is None:
                missing.append("employees")
        if missing:
            return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}
        return None

    if not keys.issubset(set(req)):
        return _inv(tid, "bad_shape")
    missing = sorted(k for k in req if k not in payload or payload[k] is None)
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return None


def _hr_vest_ledger(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    total_shares = _int_in(d["total_shares"], 1, 10**10)
    total_months = _int_in(d["total_months"], 1, 120)
    cadence = d["cadence"]
    if total_shares is None or total_months is None or cadence not in ("monthly", "quarterly"):
        return _inv(tid, "bad_value")
    cliff_months = _int_in(d["cliff_months"], 0, total_months)
    if cliff_months is None:
        return _inv(tid, "bad_value")
    step = 1 if cadence == "monthly" else 3
    post_months = total_months - cliff_months
    if post_months % step != 0:
        return _inv(tid, "bad_cadence")
    tranches: list[dict[str, Any]] = []
    if cliff_months == total_months:
        tranches.append({
            "month": total_months,
            "shares": total_shares,
            "cumulative_shares": total_shares,
            "is_cliff": True,
        })
        cliff_shares = total_shares
    else:
        cum = 0
        cliff_shares = 0
        if cliff_months > 0:
            cliff_shares = (total_shares * cliff_months) // total_months
            cum = cliff_shares
            tranches.append({
                "month": cliff_months,
                "shares": cliff_shares,
                "cumulative_shares": cum,
                "is_cliff": True,
            })
        n_post = post_months // step
        rem = total_shares - cliff_shares
        q, r = divmod(rem, n_post)
        for k in range(1, n_post + 1):
            sh = q + (1 if k > n_post - r else 0)
            cum += sh
            tranches.append({
                "month": cliff_months + k * step,
                "shares": sh,
                "cumulative_shares": cum,
                "is_cliff": False,
            })
    total_sum = sum(t["shares"] for t in tranches)
    return {
        "task_id": tid,
        "status": "valid",
        "cadence": cadence,
        "total_shares": total_shares,
        "cliff_shares": cliff_shares,
        "tranche_count": len(tranches),
        "sum_shares": total_sum,
        "reconciled": total_sum == total_shares,
        "tranches": tranches,
    }


def _hr_clawback(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    bonus = _int_in(d["bonus_cents"], 0, 10**12)
    term_months = _int_in(d["term_months"], 1, 60)
    method = d["method"]
    if bonus is None or term_months is None or method not in ("pro_rata", "cliff"):
        return _inv(tid, "bad_value")
    term_month = _int_in(d["term_month"], 0, term_months)
    if term_month is None:
        return _inv(tid, "bad_value")
    schedule: list[dict[str, Any]] = []
    for m in range(term_months + 1):
        if method == "cliff":
            owed = bonus if m < term_months else 0
        else:
            owed = _round_even(Fraction(bonus * (term_months - m), term_months))
        schedule.append({"completed_months": m, "repayment_cents": owed})
    return {
        "task_id": tid,
        "status": "valid",
        "method": method,
        "bonus_cents": bonus,
        "term_months": term_months,
        "term_month": term_month,
        "selected_repayment_cents": schedule[term_month]["repayment_cents"],
        "full_vest_zero_verified": schedule[term_months]["repayment_cents"] == 0,
        "schedule": schedule,
    }


def _hr_ote_ramp(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    base = _int_in(d["base_cents"], 0, 10**12)
    tvar = _int_in(d["target_var_cents"], 0, 10**12)
    ote = _int_in(d["ote_cents"], 0, 10**12)
    draw_type = d["draw_type"]
    mdraw = _int_in(d["monthly_draw_cents"], 0, 10**12)
    ramp_m = _int_in(d["ramp_months"], 0, 12)
    earned_list = d["monthly_earned_comm_cents"]
    if None in (base, tvar, ote, mdraw, ramp_m) or draw_type not in ("recoverable", "non_recoverable"):
        return _inv(tid, "bad_value")
    if type(earned_list) is not list or len(earned_list) != 12:
        return _inv(tid, "bad_value")
    earned_vals: list[int] = []
    for v in earned_list:
        iv = _int_in(v, 0, 10**12)
        if iv is None:
            return _inv(tid, "bad_value")
        earned_vals.append(iv)
    assert base is not None and tvar is not None and ote is not None
    assert mdraw is not None and ramp_m is not None
    bq, br = divmod(base, 12)
    draw_bal = 0
    tot_adv = 0
    tot_rep = 0
    tot_var = 0
    rows: list[dict[str, Any]] = []
    for idx in range(1, 13):
        mbase = bq + (1 if idx > 12 - br else 0)
        earned = earned_vals[idx - 1]
        if draw_type == "non_recoverable":
            if idx <= ramp_m:
                adv = max(0, mdraw - earned)
                vp = max(mdraw, earned)
            else:
                adv = 0
                vp = earned
            rep = 0
            tot_adv += adv
        else:
            if idx <= ramp_m:
                if earned < mdraw:
                    adv = mdraw - earned
                    rep = 0
                    draw_bal += adv
                    vp = mdraw
                else:
                    adv = 0
                    rep = min(draw_bal, earned - mdraw)
                    draw_bal -= rep
                    vp = earned - rep
            else:
                adv = 0
                rep = min(draw_bal, earned)
                draw_bal -= rep
                vp = earned - rep
            tot_adv += adv
            tot_rep += rep
        tot_var += vp
        rows.append({
            "month": idx,
            "base_cents": mbase,
            "earned_comm_cents": earned,
            "draw_advance_cents": adv,
            "draw_repaid_cents": rep,
            "var_payout_cents": vp,
            "total_cash_cents": mbase + vp,
            "ending_draw_balance_cents": draw_bal,
        })
    tot_earned = sum(earned_vals)
    tot_cash = base + tot_var
    if draw_type == "recoverable":
        cash_ok = tot_var == tot_earned + draw_bal and draw_bal == tot_adv - tot_rep
    else:
        cash_ok = tot_var == tot_earned + tot_adv and draw_bal == 0
    ote_var = ote - (base + tvar)
    return {
        "task_id": tid,
        "status": "valid",
        "draw_type": draw_type,
        "ote_variance_cents": ote_var,
        "ote_reconciled": ote_var == 0,
        "total_base_paid_cents": base,
        "total_earned_comm_cents": tot_earned,
        "total_draw_advance_cents": tot_adv,
        "total_draw_repaid_cents": tot_rep,
        "total_var_payout_cents": tot_var,
        "total_first_year_cash_cents": tot_cash,
        "ending_draw_balance_cents": draw_bal,
        "cash_reconciled": cash_ok,
        "months": rows,
    }


def _hr_fy1_bonus(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    hdate = _parse_date(d["hire_date"])
    fys = _parse_date(d["fy_start"])
    fye = _parse_date(d["fy_end"])
    cut = _parse_date(d["cutoff_date"])
    sal = _int_in(d["base_salary_cents"], 0, 10**12)
    tbp = _int_in(d["target_bonus_bp"], 0, 100000)
    if None in (hdate, fys, fye, cut, sal, tbp):
        return _inv(tid, "bad_value")
    assert hdate is not None and fys is not None and fye is not None and cut is not None
    assert sal is not None and tbp is not None
    if not (fys <= cut <= fye):
        return _inv(tid, "bad_dates")
    fy_days = (fye - fys).days + 1
    ann_target = _round_even(Fraction(sal * tbp, 10000))
    if hdate > cut:
        eligible = False
        edays = 0
        prorated = 0
    else:
        eligible = True
        eff = hdate if hdate > fys else fys
        edays = (fye - eff).days + 1
        prorated = _round_even(Fraction(sal * tbp * edays, 10000 * fy_days))
    return {
        "task_id": tid,
        "status": "valid",
        "eligible": eligible,
        "fy_total_days": fy_days,
        "eligible_days": edays,
        "annual_target_bonus_cents": ann_target,
        "prorated_bonus_cents": prorated,
    }


def _hr_hourly_fte(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rate = _int_in(d["hourly_rate_cents"], 0, 10**9)
    wk_t = _int_in(d["weekly_hours_tenths"], 1, 1680)
    s_fte = _int_in(d["stated_fte_bp"], 1, 42000)
    s_ann = _int_in(d["stated_annual_cents"], 0, 10**12)
    cls = d["stated_classification"]
    if None in (rate, wk_t, s_fte, s_ann) or cls not in ("non_exempt", "exempt"):
        return _inv(tid, "bad_value")
    assert rate is not None and wk_t is not None and s_fte is not None and s_ann is not None
    der_fte = _round_even(Fraction(wk_t * 10000, 400))
    ann_h_t = wk_t * 52
    exp_ann = _round_even(Fraction(rate * ann_h_t, 10))
    diff = s_ann - exp_ann
    parity_ok = abs(diff) <= 1
    fte_ok = s_fte == der_fte
    flsa_ok = cls == "non_exempt"
    return {
        "task_id": tid,
        "status": "valid",
        "derived_fte_bp": der_fte,
        "annual_hours_tenths": ann_h_t,
        "expected_annual_cents": exp_ann,
        "annual_diff_cents": diff,
        "parity_within_1_cent": parity_ok,
        "fte_matches": fte_ok,
        "flsa_non_exempt_ok": flsa_ok,
        "all_checks_passed": parity_ok and fte_ok and flsa_ok,
    }


def _hr_compa_ratio(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    parsed: list[tuple[str, int, int, int, int]] = []
    seen: set[str] = set()
    if "employees_csv" in d:
        b_rows = _parse_strict_csv(
            d["bands_csv"],
            ("level", "geo", "band_min_cents", "band_mid_cents", "band_max_cents"),
            max_rows=500,
        )
        e_rows = _parse_strict_csv(
            d["employees_csv"],
            ("emp_id", "level", "geo", "salary_cents"),
            max_rows=50,
        )
        if b_rows is None or e_rows is None:
            return _inv(tid, "bad_csv")
        bands: dict[tuple[str, str], tuple[int, int, int]] = {}
        for br in b_rows:
            lvl = _str_id(br[0])
            geo = _str_id(br[1])
            bmin = _csv_int(br[2], 1, 10**12)
            bmid = _csv_int(br[3], 1, 10**12)
            bmax = _csv_int(br[4], 1, 10**12)
            if lvl is None or geo is None or (lvl, geo) in bands or None in (bmin, bmid, bmax):
                return _inv(tid, "bad_band")
            assert bmin is not None and bmid is not None and bmax is not None
            if not (bmin < bmid < bmax):
                return _inv(tid, "bad_band")
            bands[(lvl, geo)] = (bmin, bmid, bmax)
        for er in e_rows:
            eid = _str_id(er[0])
            lvl = _str_id(er[1])
            geo = _str_id(er[2])
            sal = _csv_int(er[3], 0, 10**12)
            if eid is None or eid in seen or lvl is None or geo is None or sal is None:
                return _inv(tid, "bad_value")
            if (lvl, geo) not in bands:
                return _inv(tid, "bad_band")
            seen.add(eid)
            bmin, bmid, bmax = bands[(lvl, geo)]
            parsed.append((eid, sal, bmin, bmid, bmax))
    else:
        emps = d["employees"]
        if type(emps) is not list or not (1 <= len(emps) <= 50):
            return _inv(tid, "bad_value")
        req_k = {"emp_id", "salary_cents", "band_min_cents", "band_mid_cents", "band_max_cents"}
        for e in emps:
            if type(e) is not dict or set(e.keys()) != req_k:
                return _inv(tid, "bad_shape")
            eid = _str_id(e["emp_id"])
            sal = _int_in(e["salary_cents"], 0, 10**12)
            bmin = _int_in(e["band_min_cents"], 1, 10**12)
            bmid = _int_in(e["band_mid_cents"], 1, 10**12)
            bmax = _int_in(e["band_max_cents"], 1, 10**12)
            if eid is None or eid in seen or None in (sal, bmin, bmid, bmax):
                return _inv(tid, "bad_value")
            assert sal is not None and bmin is not None and bmid is not None and bmax is not None
            if not (bmin < bmid < bmax):
                return _inv(tid, "bad_band")
            seen.add(eid)
            parsed.append((eid, sal, bmin, bmid, bmax))
    rows: list[dict[str, Any]] = []
    gc = rc = ib = 0
    for eid, sal, bmin, bmid, bmax in parsed:
        cr = _round_even(Fraction(sal * 10000, bmid))
        rp = _round_even(Fraction((sal - bmin) * 10000, bmax - bmin))
        if sal < bmin:
            flag = "green_circle"
            gc += 1
        elif sal > bmax:
            flag = "red_circle"
            rc += 1
        else:
            flag = "in_band"
            ib += 1
        rows.append({
            "emp_id": eid,
            "compa_ratio_bp": cr,
            "range_penetration_bp": rp,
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


def _hr_rg_fix(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    parsed: list[tuple[str, int, int, int, int]] = []
    seen: set[str] = set()
    if "employees_csv" in d:
        crows = _parse_strict_csv(
            d["employees_csv"],
            ("emp_id", "salary_cents", "band_min_cents", "band_max_cents", "merit_bp"),
            max_rows=50,
        )
        if crows is None:
            return _inv(tid, "bad_csv")
        for r in crows:
            eid = _str_id(r[0])
            sal = _csv_int(r[1], 0, 10**12)
            bmin = _csv_int(r[2], 1, 10**12)
            bmax = _csv_int(r[3], 1, 10**12)
            mbp = _csv_int(r[4], 0, 10000)
            if eid is None or eid in seen or None in (sal, bmin, bmax, mbp):
                return _inv(tid, "bad_value")
            assert sal is not None and bmin is not None and bmax is not None and mbp is not None
            if not (bmin < bmax):
                return _inv(tid, "bad_band")
            seen.add(eid)
            parsed.append((eid, sal, bmin, bmax, mbp))
    else:
        emps = d["employees"]
        if type(emps) is not list or not (1 <= len(emps) <= 50):
            return _inv(tid, "bad_value")
        req_k = {"emp_id", "salary_cents", "band_min_cents", "band_max_cents", "merit_bp"}
        for e in emps:
            if type(e) is not dict or set(e.keys()) != req_k:
                return _inv(tid, "bad_shape")
            eid = _str_id(e["emp_id"])
            sal = _int_in(e["salary_cents"], 0, 10**12)
            bmin = _int_in(e["band_min_cents"], 1, 10**12)
            bmax = _int_in(e["band_max_cents"], 1, 10**12)
            mbp = _int_in(e["merit_bp"], 0, 10000)
            if eid is None or eid in seen or None in (sal, bmin, bmax, mbp):
                return _inv(tid, "bad_value")
            assert sal is not None and bmin is not None and bmax is not None and mbp is not None
            if not (bmin < bmax):
                return _inv(tid, "bad_band")
            seen.add(eid)
            parsed.append((eid, sal, bmin, bmax, mbp))
    rows: list[dict[str, Any]] = []
    tot_base = 0
    tot_lump = 0
    for eid, sal, bmin, bmax, mbp in parsed:
        merit = _round_even(Fraction(sal * mbp, 10000))
        if sal > bmax:
            prior = "red_circle"
            floor_adj = 0
            new_base = sal
            base_raise = 0
            lump = merit
        elif sal < bmin:
            prior = "green_circle"
            floor_adj = bmin - sal
            target = max(bmin, sal + merit)
            new_base = min(bmax, target)
            base_raise = new_base - sal
            lump = max(0, target - bmax)
        else:
            prior = "in_band"
            floor_adj = 0
            proposed = sal + merit
            new_base = min(bmax, proposed)
            base_raise = new_base - sal
            lump = max(0, proposed - bmax)
        tot_base += base_raise
        tot_lump += lump
        rows.append({
            "emp_id": eid,
            "prior_status": prior,
            "merit_award_cents": merit,
            "floor_adjustment_cents": floor_adj,
            "base_raise_cents": base_raise,
            "new_base_cents": new_base,
            "lump_sum_cents": lump,
            "total_comp_action_cents": base_raise + lump,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "total_base_raise_cents": tot_base,
        "total_lump_sum_cents": tot_lump,
        "total_cost_cents": tot_base + tot_lump,
        "employees": rows,
    }


def _hr_kpi_bonus(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    pool = _int_in(d["funded_pool_cents"], 0, 10**13)
    cf_bp = _int_in(d["company_funding_bp"], 0, 50000)
    fy_d = _int_in(d["fy_days"], 1, 366)
    emps = d["employees"]
    if None in (pool, cf_bp, fy_d) or type(emps) is not list or not (1 <= len(emps) <= 50):
        return _inv(tid, "bad_value")
    assert pool is not None and cf_bp is not None and fy_d is not None
    req_k = {"emp_id", "target_bonus_cents", "indiv_mult_bp", "eligible_days"}
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    tot_pay = 0
    for e in emps:
        if type(e) is not dict or set(e.keys()) != req_k:
            return _inv(tid, "bad_shape")
        eid = _str_id(e["emp_id"])
        tb = _int_in(e["target_bonus_cents"], 0, 10**12)
        im = _int_in(e["indiv_mult_bp"], 0, 50000)
        ed = _int_in(e["eligible_days"], 0, fy_d)
        if eid is None or eid in seen or None in (tb, im, ed):
            return _inv(tid, "bad_value")
        assert tb is not None and im is not None and ed is not None
        seen.add(eid)
        pay = _round_even(Fraction(tb * cf_bp * im * ed, 10000 * 10000 * fy_d))
        tot_pay += pay
        rows.append({"emp_id": eid, "payout_cents": pay})
    return {
        "task_id": tid,
        "status": "valid",
        "funded_pool_cents": pool,
        "total_payout_cents": tot_pay,
        "pool_variance_cents": pool - tot_pay,
        "within_pool": tot_pay <= pool,
        "employees": rows,
    }


def _hr_total_rewards(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    parsed: list[tuple[str, int, int, int, int, int, int]] = []
    seen: set[str] = set()
    if "employees_csv" in d:
        crows = _parse_strict_csv(
            d["employees_csv"],
            (
                "emp_id", "base_cents", "bonus_cents", "rsu_vest_cents",
                "match_401k_cents", "er_health_cents", "stated_total_cents",
            ),
            max_rows=50,
        )
        if crows is None:
            return _inv(tid, "bad_csv")
        for r in crows:
            eid = _str_id(r[0])
            vals = [_csv_int(r[i], 0, 10**12) for i in range(1, 7)]
            if eid is None or eid in seen or any(v is None for v in vals):
                return _inv(tid, "bad_value")
            seen.add(eid)
            base, bon, rsu, m401, hlth, stated = [v for v in vals if v is not None]
            parsed.append((eid, base, bon, rsu, m401, hlth, stated))
    else:
        emps = d["employees"]
        if type(emps) is not list or not (1 <= len(emps) <= 50):
            return _inv(tid, "bad_value")
        req_k = {
            "emp_id", "base_cents", "bonus_cents", "rsu_vest_cents",
            "match_401k_cents", "er_health_cents", "stated_total_cents",
        }
        for e in emps:
            if type(e) is not dict or set(e.keys()) != req_k:
                return _inv(tid, "bad_shape")
            eid = _str_id(e["emp_id"])
            vals = [
                _int_in(e[k], 0, 10**12)
                for k in ("base_cents", "bonus_cents", "rsu_vest_cents", "match_401k_cents", "er_health_cents", "stated_total_cents")
            ]
            if eid is None or eid in seen or any(v is None for v in vals):
                return _inv(tid, "bad_value")
            seen.add(eid)
            base, bon, rsu, m401, hlth, stated = [v for v in vals if v is not None]
            parsed.append((eid, base, bon, rsu, m401, hlth, stated))
    rows: list[dict[str, Any]] = []
    g_cash = g_eq = g_ben = g_comp = g_stat = 0
    all_ok = True
    for eid, base, bon, rsu, m401, hlth, stated in parsed:
        cash = base + bon
        eq = rsu
        ben = m401 + hlth
        comp = cash + eq + ben
        var = stated - comp
        rec = var == 0
        if not rec:
            all_ok = False
        g_cash += cash
        g_eq += eq
        g_ben += ben
        g_comp += comp
        g_stat += stated
        rows.append({
            "emp_id": eid,
            "cash_cents": cash,
            "equity_cents": eq,
            "benefits_cents": ben,
            "computed_total_cents": comp,
            "stated_total_cents": stated,
            "variance_cents": var,
            "reconciled": rec,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "total_cash_cents": g_cash,
        "total_equity_cents": g_eq,
        "total_benefits_cents": g_ben,
        "total_computed_cents": g_comp,
        "total_stated_cents": g_stat,
        "total_variance_cents": g_stat - g_comp,
        "all_reconciled": all_ok,
        "employees": rows,
    }


def _hr_refresh_grant(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    vwap = _int_in(d["vwap_30d_cents"], 1, 10**9)
    emps = d["employees"]
    if vwap is None or type(emps) is not list or not (1 <= len(emps) <= 50):
        return _inv(tid, "bad_value")
    req_k = {
        "emp_id", "level_target_cents", "rating_mult_bp",
        "unvested_overhang_cents", "overhang_credit_bp",
    }
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    tot_shares = 0
    tot_val = 0
    for e in emps:
        if type(e) is not dict or set(e.keys()) != req_k:
            return _inv(tid, "bad_shape")
        eid = _str_id(e["emp_id"])
        lt = _int_in(e["level_target_cents"], 0, 10**12)
        rm = _int_in(e["rating_mult_bp"], 0, 50000)
        oh = _int_in(e["unvested_overhang_cents"], 0, 10**12)
        oc = _int_in(e["overhang_credit_bp"], 0, 10000)
        if eid is None or eid in seen or None in (lt, rm, oh, oc):
            return _inv(tid, "bad_value")
        assert lt is not None and rm is not None and oh is not None and oc is not None
        seen.add(eid)
        gross_f = Fraction(lt * rm, 10000)
        offset_f = Fraction(oh * oc, 10000)
        net_f = gross_f - offset_f
        if net_f < 0:
            net_f = Fraction(0)
        shares = _round_even(net_f / vwap)
        implied = shares * vwap
        tot_shares += shares
        tot_val += implied
        rows.append({
            "emp_id": eid,
            "gross_target_cents": _round_even(gross_f),
            "overhang_offset_cents": _round_even(offset_f),
            "net_refresh_value_cents": _round_even(net_f),
            "refresh_shares": shares,
            "implied_grant_value_cents": implied,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "vwap_30d_cents": vwap,
        "total_refresh_shares": tot_shares,
        "total_implied_grant_value_cents": tot_val,
        "employees": rows,
    }


def _hr_merit_pool(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    db_bp = _int_in(d["dept_budget_bp"], 0, 10000)
    cstart = _parse_date(d["cycle_start"])
    cend = _parse_date(d["cycle_end"])
    mat = d["matrix_bp"]
    emps = d["employees"]
    if None in (db_bp, cstart, cend) or type(mat) is not dict or not mat or type(emps) is not list or not (1 <= len(emps) <= 50):
        return _inv(tid, "bad_value")
    assert db_bp is not None and cstart is not None and cend is not None
    if cstart > cend:
        return _inv(tid, "bad_dates")
    clean_mat: dict[str, dict[str, int]] = {}
    for rk, rv in mat.items():
        rname = _str_id(rk)
        if rname is None or type(rv) is not dict or set(rv.keys()) != {"low", "mid", "high"}:
            return _inv(tid, "bad_matrix")
        row_m: dict[str, int] = {}
        for bk in ("low", "mid", "high"):
            bv = _int_in(rv[bk], 0, 10000)
            if bv is None:
                return _inv(tid, "bad_matrix")
            row_m[bk] = bv
        clean_mat[rname] = row_m
    cycle_days = (cend - cstart).days + 1
    req_k = {"emp_id", "salary_cents", "band_mid_cents", "rating", "hire_date"}
    seen: set[str] = set()
    rows: list[dict[str, Any]] = []
    tot_base = 0
    elig_base = 0
    tot_inc = 0
    for e in emps:
        if type(e) is not dict or set(e.keys()) != req_k:
            return _inv(tid, "bad_shape")
        eid = _str_id(e["emp_id"])
        sal = _int_in(e["salary_cents"], 0, 10**12)
        bmid = _int_in(e["band_mid_cents"], 1, 10**12)
        rat = _str_id(e["rating"])
        hdate = _parse_date(e["hire_date"])
        if eid is None or eid in seen or None in (sal, bmid, rat, hdate) or rat not in clean_mat:
            return _inv(tid, "bad_value")
        assert sal is not None and bmid is not None and rat is not None and hdate is not None
        seen.add(eid)
        if sal * 100 < bmid * 95:
            bucket = "low"
        elif sal * 100 > bmid * 105:
            bucket = "high"
        else:
            bucket = "mid"
        rate_bp = clean_mat[rat][bucket]
        tot_base += sal
        if hdate > cend:
            edays = 0
            inc = 0
        else:
            elig_base += sal
            eff = hdate if hdate > cstart else cstart
            edays = (cend - eff).days + 1
            inc = _round_even(Fraction(sal * rate_bp * edays, 10000 * cycle_days))
        tot_inc += inc
        rows.append({
            "emp_id": eid,
            "compa_bucket": bucket,
            "matrix_rate_bp": rate_bp,
            "eligible_days": edays,
            "increase_cents": inc,
            "new_salary_cents": sal + inc,
        })
    pool = _round_even(Fraction(elig_base * db_bp, 10000))
    return {
        "task_id": tid,
        "status": "valid",
        "cycle_total_days": cycle_days,
        "total_base_salary_cents": tot_base,
        "eligible_base_salary_cents": elig_base,
        "approved_merit_pool_cents": pool,
        "total_increase_cents": tot_inc,
        "pool_variance_cents": pool - tot_inc,
        "within_pool": tot_inc <= pool,
        "employees": rows,
    }


def _hr_q4_elig(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    mcut = _parse_date(d["merit_cutoff_date"])
    bcut = _parse_date(d["bonus_cutoff_date"])
    if None in (mcut, bcut):
        return _inv(tid, "bad_value")
    assert mcut is not None and bcut is not None
    parsed: list[tuple[str, date]] = []
    seen: set[str] = set()
    if "employees_csv" in d:
        crows = _parse_strict_csv(d["employees_csv"], ("emp_id", "hire_date"), max_rows=50)
        if crows is None:
            return _inv(tid, "bad_csv")
        for r in crows:
            eid = _str_id(r[0])
            hd = _parse_date(r[1])
            if eid is None or eid in seen or hd is None:
                return _inv(tid, "bad_value")
            seen.add(eid)
            parsed.append((eid, hd))
    else:
        emps = d["employees"]
        if type(emps) is not list or not (1 <= len(emps) <= 50):
            return _inv(tid, "bad_value")
        req_k = {"emp_id", "hire_date"}
        for e in emps:
            if type(e) is not dict or set(e.keys()) != req_k:
                return _inv(tid, "bad_shape")
            eid = _str_id(e["emp_id"])
            hd = _parse_date(e["hire_date"])
            if eid is None or eid in seen or hd is None:
                return _inv(tid, "bad_value")
            seen.add(eid)
            parsed.append((eid, hd))
    rows: list[dict[str, Any]] = []
    me_c = mi_c = be_c = bi_c = both_c = neither_c = 0
    for eid, hd in parsed:
        me = hd <= mcut
        be = hd <= bcut
        if me:
            me_c += 1
        else:
            mi_c += 1
        if be:
            be_c += 1
        else:
            bi_c += 1
        if me and be:
            both_c += 1
        if not me and not be:
            neither_c += 1
        rows.append({"emp_id": eid, "merit_eligible": me, "bonus_eligible": be})
    return {
        "task_id": tid,
        "status": "valid",
        "employee_count": len(rows),
        "merit_eligible_count": me_c,
        "merit_ineligible_count": mi_c,
        "bonus_eligible_count": be_c,
        "bonus_ineligible_count": bi_c,
        "both_eligible_count": both_c,
        "neither_eligible_count": neither_c,
        "employees": rows,
    }


def _hr_pto_rollover(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    csv_mode = "employees_csv" in d
    parsed: list[tuple[str, str, int | None, int, int, int]] = []
    seen: set[str] = set()
    if csv_mode:
        crows = _parse_strict_csv(
            d["employees_csv"],
            ("emp_id", "policy", "cap_tenths", "beginning_tenths", "accrued_tenths", "used_tenths"),
            max_rows=50,
        )
        if crows is None:
            return _inv(tid, "bad_csv")
        for r in crows:
            eid = _str_id(r[0])
            pol = r[1]
            beg = _csv_int(r[3], 0, 10**7)
            acc = _csv_int(r[4], 0, 10**7)
            used = _csv_int(r[5], 0, 10**7)
            if eid is None or eid in seen or pol not in ("unlimited", "cap_and_forfeit", "cap_and_payout") or None in (beg, acc, used):
                return _inv(tid, "bad_value")
            assert beg is not None and acc is not None and used is not None
            if pol == "unlimited":
                if r[2] != "":
                    return _inv(tid, "bad_cap")
                cap: int | None = None
            else:
                cap = _csv_int(r[2], 0, 10**7)
                if cap is None:
                    return _inv(tid, "bad_cap")
            seen.add(eid)
            parsed.append((eid, pol, cap, beg, acc, used))
    else:
        emps = d["employees"]
        if type(emps) is not list or not (1 <= len(emps) <= 50):
            return _inv(tid, "bad_value")
        req_k = {"emp_id", "policy", "cap_tenths", "beginning_tenths", "accrued_tenths", "used_tenths"}
        for e in emps:
            if type(e) is not dict or set(e.keys()) != req_k:
                return _inv(tid, "bad_shape")
            eid = _str_id(e["emp_id"])
            pol = e["policy"]
            beg = _int_in(e["beginning_tenths"], 0, 10**7)
            acc = _int_in(e["accrued_tenths"], 0, 10**7)
            used = _int_in(e["used_tenths"], 0, 10**7)
            if eid is None or eid in seen or pol not in ("unlimited", "cap_and_forfeit", "cap_and_payout") or None in (beg, acc, used):
                return _inv(tid, "bad_value")
            assert beg is not None and acc is not None and used is not None
            if pol == "unlimited":
                if e["cap_tenths"] is not None:
                    return _inv(tid, "bad_cap")
                cap = None
            else:
                cap = _int_in(e["cap_tenths"], 0, 10**7)
                if cap is None:
                    return _inv(tid, "bad_cap")
            seen.add(eid)
            parsed.append((eid, pol, cap, beg, acc, used))
    rows: list[dict[str, Any]] = []
    t_roll = t_forf = t_pay = 0
    for eid, pol, cap, beg, acc, used in parsed:
        pre = beg + acc - used
        if pre < 0:
            return _inv(tid, "bad_value")
        if pol == "unlimited":
            roll = pre
            forf = 0
            pay = 0
        else:
            assert cap is not None
            roll = min(pre, cap)
            excess = max(0, pre - cap)
            if pol == "cap_and_forfeit":
                forf = excess
                pay = 0
            else:
                forf = 0
                pay = excess
        rec = beg + acc - used - forf - pay == roll
        t_roll += roll
        t_forf += forf
        t_pay += pay
        rows.append({
            "emp_id": eid,
            "policy": pol,
            "pre_sweep_tenths": pre,
            "rollover_tenths": roll,
            "forfeited_tenths": forf,
            "payout_tenths": pay,
            "reconciled": rec,
        })
    res: dict[str, Any] = {
        "task_id": tid,
        "status": "valid",
        "total_rollover_tenths": t_roll,
        "total_forfeited_tenths": t_forf,
        "total_payout_tenths": t_pay,
        "all_reconciled": all(r["reconciled"] for r in rows),
        "employees": rows,
    }
    if csv_mode:
        csv_rows = [
            ["emp_id", "policy", "pre_sweep_tenths", "rollover_tenths", "forfeited_tenths", "payout_tenths", "reconciled"]
        ]
        for r in rows:
            csv_rows.append([
                r["emp_id"],
                r["policy"],
                str(r["pre_sweep_tenths"]),
                str(r["rollover_tenths"]),
                str(r["forfeited_tenths"]),
                str(r["payout_tenths"]),
                "true" if r["reconciled"] else "false",
            ])
        res["rollover_csv"] = _format_csv_lf(csv_rows)
    return res


def _hr_holiday_prorate(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    fte_bp = _int_in(d["fte_bp"], 1, 10000)
    full_t = _int_in(d["full_holiday_hours_tenths"], 1, 240)
    sched = d["scheduled_weekdays"]
    hols = d["holidays"]
    if None in (fte_bp, full_t) or type(sched) is not list or not (1 <= len(sched) <= 7):
        return _inv(tid, "bad_value")
    if type(hols) is not list or not (1 <= len(hols) <= 30):
        return _inv(tid, "bad_value")
    assert fte_bp is not None and full_t is not None
    sched_set: set[str] = set()
    for w in sched:
        if type(w) is not str or w not in WEEKDAY_SET or w in sched_set:
            return _inv(tid, "bad_weekday")
        sched_set.add(w)
    prorated_h = _round_even(Fraction(full_t * 10 * fte_bp, 10000))
    req_k = {"name", "date"}
    seen_d: set[str] = set()
    rows: list[dict[str, Any]] = []
    sc_cnt = 0
    un_cnt = 0
    for h in hols:
        if type(h) is not dict or set(h.keys()) != req_k:
            return _inv(tid, "bad_shape")
        name = _str_id(h["name"])
        dt = _parse_date(h["date"])
        if name is None or dt is None or h["date"] in seen_d:
            return _inv(tid, "bad_value")
        seen_d.add(h["date"])
        wd = WEEKDAYS[dt.weekday()]
        on_sched = wd in sched_set
        if on_sched:
            sc_cnt += 1
        else:
            un_cnt += 1
        rows.append({
            "name": name,
            "date": h["date"],
            "weekday": wd,
            "on_scheduled_workday": on_sched,
            "unscheduled_flag": not on_sched,
            "paid_hours_hundredths": prorated_h,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "prorated_holiday_hours_hundredths": prorated_h,
        "scheduled_holiday_count": sc_cnt,
        "unscheduled_holiday_count": un_cnt,
        "total_paid_hours_hundredths": prorated_h * len(rows),
        "holidays": rows,
    }


def _hr_tenure_stepup(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    hdate = _parse_date(d["hire_date"])
    pstart = _parse_date(d["period_start"])
    pend = _parse_date(d["period_end"])
    tiers = d["tiers"]
    if None in (hdate, pstart, pend) or type(tiers) is not list or not (1 <= len(tiers) <= 10):
        return _inv(tid, "bad_value")
    assert hdate is not None and pstart is not None and pend is not None
    if not (hdate <= pstart <= pend):
        return _inv(tid, "bad_dates")
    pdays = (pend - pstart).days + 1
    if pdays > 366:
        return _inv(tid, "bad_period")
    req_k = {"min_years", "period_grant_hundredths"}
    parsed_tiers: list[tuple[int, int]] = []
    prev_y = -1
    for t in tiers:
        if type(t) is not dict or set(t.keys()) != req_k:
            return _inv(tid, "bad_shape")
        my = _int_in(t["min_years"], 0, 100)
        gr = _int_in(t["period_grant_hundredths"], 0, 100000)
        if my is None or gr is None or my <= prev_y:
            return _inv(tid, "bad_tier")
        prev_y = my
        parsed_tiers.append((my, gr))
    if parsed_tiers[0][0] != 0:
        return _inv(tid, "bad_tier")
    counts: dict[int, int] = {}
    for offset in range(pdays):
        cur = pstart + timedelta(days=offset)
        yrs = cur.year - hdate.year - (1 if (cur.month, cur.day) < (hdate.month, hdate.day) else 0)
        chosen_my = 0
        for my, _ in parsed_tiers:
            if my <= yrs:
                chosen_my = my
            else:
                break
        counts[chosen_my] = counts.get(chosen_my, 0) + 1
    segs: list[dict[str, Any]] = []
    weighted = 0
    for my, gr in parsed_tiers:
        dc = counts.get(my, 0)
        if dc > 0:
            segs.append({"min_years": my, "days": dc, "period_grant_hundredths": gr})
            weighted += dc * gr
    prorated = _round_even(Fraction(weighted, pdays))
    return {
        "task_id": tid,
        "status": "valid",
        "period_days": pdays,
        "crossed_tier": len(segs) > 1,
        "prorated_grant_hundredths": prorated,
        "days_reconciled": sum(s["days"] for s in segs) == pdays,
        "tier_segments": segs,
    }


HANDLERS = {
    "hr-offer-equity-vesting-table": _hr_vest_ledger,
    "hr-offer-signon-clawback-sched": _hr_clawback,
    "hr-offer-sales-ote-ramp-math": _hr_ote_ramp,
    "hr-offer-bonus-proration-calc": _hr_fy1_bonus,
    "hr-offer-hourly-fte-convert": _hr_hourly_fte,
    "hr-comp-compa-ratio-penetration": _hr_compa_ratio,
    "hr-comp-red-green-circle-fix": _hr_rg_fix,
    "hr-comp-bonus-modifier-tieout": _hr_kpi_bonus,
    "hr-comp-total-rewards-statement": _hr_total_rewards,
    "hr-comp-equity-refresh-sizing": _hr_refresh_grant,
    "hr-comp-merit-pool-prorate": _hr_merit_pool,
    "hr-comp-signon-vs-merit-elig": _hr_q4_elig,
    "hr-pto-carryover-yearend-sweep": _hr_pto_rollover,
    "hr-pto-parttime-holiday-prorate": _hr_holiday_prorate,
    "hr-pto-tenure-tier-stepup": _hr_tenure_stepup,
}


def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    miss = _check_missing(handler, payload)
    res = miss if miss is not None else HANDLERS[handler](handler, payload)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic renderer for hr-offer-equity-vesting-table")
    ap.add_argument("--input", dest="input_path", default=None, help="Path to envelope input file")
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
