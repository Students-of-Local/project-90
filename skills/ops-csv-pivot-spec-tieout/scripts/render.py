#!/usr/bin/env python3
"""Deterministic renderer for ops-csv-pivot-spec-tieout (15 office operations standards)."""
from __future__ import annotations

import argparse
from datetime import date, timedelta
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import sys
from typing import Any

ROUTE_MAP: dict[str, str] = {
    "ops-csv-pivot-spec-tieout": "csv_pivot_tieout",
    "ops-xlsx-merged-cell-unfill": "merged_unfill",
    "ops-xlsx-conditional-fmt-diff": "xlsx_cond_fmt",
    "ops-table-header-dedupe-norm": "header_syn_norm",
    "ops-roster-pto-coverage-check": "pto_coverage",
    "ops-expense-fx-rate-convert": "expense_fx_conv",
    "ops-training-lms-completion-qa": "lms_comp_qa",
    "ops-handbook-policy-diff-index": "handbook_diff",
    "ops-procurement-po-grn-match": "po_grn_match",
    "ops-runbook-escalation-matrix": "runbook_escal",
    "ops-archive-retention-purge-plan": "archive_retent",
    "ops-kpi-scorecard-yoy-mom": "kpi_mom_yoy",
    "ops-meeting-room-av-inventory": "room_av_inv",
    "ops-calendar-ical-busy-merge": "ical_busy_merge",
    "ops-office-badge-visitor-log": "visitor_log_qa",
}

REQ_FIELDS: dict[str, tuple[str, ...]] = {
    "ops-csv-pivot-spec-tieout": ("rows",),
    "ops-xlsx-merged-cell-unfill": ("fill_cols", "rows"),
    "ops-xlsx-conditional-fmt-diff": ("rules",),
    "ops-table-header-dedupe-norm": ("synonyms", "tables"),
    "ops-roster-pto-coverage-check": ("roles", "dates", "pto"),
    "ops-expense-fx-rate-convert": ("rates", "expenses"),
    "ops-training-lms-completion-qa": ("as_of_date", "courses", "employees", "completions"),
    "ops-handbook-policy-diff-index": ("old_sections", "new_sections"),
    "ops-procurement-po-grn-match": ("po_lines", "receipts"),
    "ops-runbook-escalation-matrix": ("active_employees", "valid_channels", "runbooks"),
    "ops-archive-retention-purge-plan": ("as_of_date", "retention_days", "documents"),
    "ops-kpi-scorecard-yoy-mom": ("periods",),
    "ops-meeting-room-av-inventory": ("as_of_date", "min_firmware", "devices"),
    "ops-calendar-ical-busy-merge": ("window_start_min", "window_end_min", "events"),
    "ops-office-badge-visitor-log": ("curfew_min", "events"),
}

OPT_FIELDS: dict[str, tuple[str, ...]] = {
    "ops-csv-pivot-spec-tieout": ("include_stats",),
    "ops-xlsx-merged-cell-unfill": ("hierarchical",),
    "ops-handbook-policy-diff-index": ("include_dates",),
    "ops-archive-retention-purge-plan": ("include_expiry_dates",),
}

CCY_EXP: dict[str, int] = {
    "JPY": 0, "KRW": 0,
    "USD": 2, "EUR": 2, "GBP": 2, "CAD": 2, "AUD": 2, "CHF": 2, "MXN": 2,
    "INR": 2, "CNY": 2, "SGD": 2, "HKD": 2, "SEK": 2, "NOK": 2, "DKK": 2,
    "NZD": 2, "BRL": 2, "ZAR": 2,
    "KWD": 3, "BHD": 3, "OMR": 3, "JOD": 3, "TND": 3,
}

_DATE_RE = re.compile(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})$", re.ASCII)
_YM_RE = re.compile(r"^([0-9]{4})-([0-9]{2})$", re.ASCII)
_CELL_RE = re.compile(r"^([A-Z]{1,3})([1-9][0-9]{0,6})$", re.ASCII)
_VER_RE = re.compile(r"^(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})$", re.ASCII)
_DEC_RE = re.compile(r"^[0-9]{1,9}(?:\.[0-9]{1,8})?$", re.ASCII)


def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _parse_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dup, parse_constant=_no_const, parse_int=_parse_int)


def _inv(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _tok(v: Any, max_len: int = 48) -> str | None:
    if type(v) is not str or not (1 <= len(v) <= max_len):
        return None
    return v if all(0x21 <= ord(c) <= 0x7E for c in v) else None


def _parse_date(v: Any) -> date | None:
    if type(v) is not str:
        return None
    m = _DATE_RE.fullmatch(v)
    if not m:
        return None
    y, mo, dy = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, mo, dy)
    except ValueError:
        return None


def _parse_ver(v: Any) -> tuple[int, int, int] | None:
    if type(v) is not str:
        return None
    m = _VER_RE.fullmatch(v)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def _col_num(col: str) -> int:
    n = 0
    for c in col:
        n = n * 26 + (ord(c) - 64)
    return n


def _expand_range(spec: Any) -> set[tuple[int, int]] | None:
    if type(spec) is not str:
        return None
    parts = spec.split(":")
    if len(parts) not in (1, 2):
        return None
    coords: list[tuple[int, int]] = []
    for pt in parts:
        m = _CELL_RE.fullmatch(pt)
        if not m:
            return None
        c, r = _col_num(m.group(1)), int(m.group(2))
        if c > 16384 or r > 1048576:
            return None
        coords.append((c, r))
    if len(coords) == 1:
        return {coords[0]}
    (c1, r1), (c2, r2) = coords
    if c1 > c2 or r1 > r2 or (c2 - c1 + 1) * (r2 - r1 + 1) > 64:
        return None
    return {(c, r) for c in range(c1, c2 + 1) for r in range(r1, r2 + 1)}


def _round_half_up_div(num: int, den: int) -> int:
    if num >= 0:
        return (2 * num + den) // (2 * den)
    return -((2 * (-num) + den) // (2 * den))


def _fmt_rat(num: int, den: int) -> str:
    g = math.gcd(abs(num), den)
    p, q = num // g, den // g
    return str(p) if q == 1 else f"{p}/{q}"


def _check_missing(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = set(req) | set(OPT_FIELDS.get(tid, ()))
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict or not set(payload).issubset(allowed):
        return _inv(tid, "bad_shape")
    missing = sorted(k for k in req if k not in payload or payload[k] is None)
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return None


# 1. ops-csv-pivot-spec-tieout
def _csv_pivot_tieout(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rows = d["rows"]
    inc_stats = d.get("include_stats", False)
    if type(inc_stats) is not bool or type(rows) is not list or not (1 <= len(rows) <= 64):
        return _inv(tid, "bad_value")
    cells: dict[str, int] = {}
    row_tot: dict[str, int] = {}
    col_tot: dict[str, int] = {}
    cell_cnt: dict[str, int] = {}
    row_cnt: dict[str, int] = {}
    col_cnt: dict[str, int] = {}
    grand = 0
    for r in rows:
        if type(r) is not dict or set(r) != {"row_key", "col_key", "amount_cents"}:
            return _inv(tid, "bad_shape")
        rk, ck = _tok(r["row_key"]), _tok(r["col_key"])
        amt = _int_in(r["amount_cents"], -10**11, 10**11)
        if rk is None or ck is None or "|" in rk or "|" in ck or amt is None:
            return _inv(tid, "bad_value")
        ck_pair = f"{rk}|{ck}"
        cells[ck_pair] = cells.get(ck_pair, 0) + amt
        row_tot[rk] = row_tot.get(rk, 0) + amt
        col_tot[ck] = col_tot.get(ck, 0) + amt
        cell_cnt[ck_pair] = cell_cnt.get(ck_pair, 0) + 1
        row_cnt[rk] = row_cnt.get(rk, 0) + 1
        col_cnt[ck] = col_cnt.get(ck, 0) + 1
        grand += amt
    tie = (sum(row_tot.values()) == grand) and (sum(col_tot.values()) == grand) and (sum(cells.values()) == grand)
    out: dict[str, Any] = {
        "task_id": tid, "status": "valid",
        "cell_sums_cents": dict(sorted(cells.items())),
        "row_totals_cents": dict(sorted(row_tot.items())),
        "col_totals_cents": dict(sorted(col_tot.items())),
        "grand_total_cents": grand, "row_count": len(rows), "tieout_ok": tie,
    }
    if inc_stats:
        cnt_ok = (sum(cell_cnt.values()) == len(rows)) and (sum(row_cnt.values()) == len(rows)) and (sum(col_cnt.values()) == len(rows))
        out["tieout_ok"] = tie and cnt_ok
        out["cell_counts"] = dict(sorted(cell_cnt.items()))
        out["row_counts"] = dict(sorted(row_cnt.items()))
        out["col_counts"] = dict(sorted(col_cnt.items()))
        out["cell_avgs_cents"] = {k: _fmt_rat(cells[k], cell_cnt[k]) for k in sorted(cells)}
        out["row_avgs_cents"] = {k: _fmt_rat(row_tot[k], row_cnt[k]) for k in sorted(row_tot)}
        out["col_avgs_cents"] = {k: _fmt_rat(col_tot[k], col_cnt[k]) for k in sorted(col_tot)}
        out["grand_avg_cents"] = _fmt_rat(grand, len(rows))
    return out


# 2. ops-xlsx-merged-cell-unfill
def _merged_unfill(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    fcols, rows = d["fill_cols"], d["rows"]
    hier = d.get("hierarchical", False)
    if type(hier) is not bool:
        return _inv(tid, "bad_value")
    if type(fcols) is not list or type(rows) is not list or not (1 <= len(fcols) <= 16) or not (1 <= len(rows) <= 64):
        return _inv(tid, "bad_value")
    if type(rows[0]) is not list or not (1 <= len(rows[0]) <= 16):
        return _inv(tid, "bad_value")
    width = len(rows[0])
    fc_order: list[int] = []
    fc_set: set[int] = set()
    for c in fcols:
        ci = _int_in(c, 0, width - 1)
        if ci is None or ci in fc_set:
            return _inv(tid, "bad_value")
        fc_set.add(ci)
        fc_order.append(ci)
    cur_fill: dict[int, Any] = {}
    out_rows: list[list[Any]] = []
    filled_cells = 0
    for r in rows:
        if type(r) is not list or len(r) != width:
            return _inv(tid, "bad_shape")
        for val in r:
            if val is not None and type(val) not in (str, int):
                return _inv(tid, "bad_value")
            if type(val) is int and abs(val) > 10**11:
                return _inv(tid, "bad_value")
            if type(val) is str and (len(val) > 128 or any(ord(ch) < 32 or ord(ch) == 127 for ch in val)):
                return _inv(tid, "bad_value")
        nr = list(r)
        if hier:
            for pos, ci in enumerate(fc_order):
                val = r[ci]
                is_blank = (val is None) or (type(val) is str and not val.strip())
                if is_blank:
                    if ci not in cur_fill:
                        return _inv(tid, "bad_value")
                    nr[ci] = cur_fill[ci]
                    filled_cells += 1
                else:
                    if ci in cur_fill and not (type(cur_fill[ci]) is type(val) and cur_fill[ci] == val):
                        for child_ci in fc_order[pos + 1:]:
                            cur_fill.pop(child_ci, None)
                    cur_fill[ci] = val
                    nr[ci] = val
        else:
            for ci in fc_order:
                val = r[ci]
                is_blank = (val is None) or (type(val) is str and not val.strip())
                if is_blank:
                    if ci not in cur_fill:
                        return _inv(tid, "bad_value")
                    nr[ci] = cur_fill[ci]
                    filled_cells += 1
                else:
                    cur_fill[ci] = val
                    nr[ci] = val
        out_rows.append(nr)
    return {
        "task_id": tid, "status": "valid",
        "rows": out_rows, "row_count": len(out_rows),
        "filled_cells": filled_cells, "rectangular_ok": all(len(r) == width for r in out_rows),
    }


# 3. ops-xlsx-conditional-fmt-diff
def _xlsx_cond_fmt(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rules = d["rules"]
    if type(rules) is not list or not (1 <= len(rules) <= 32):
        return _inv(tid, "bad_value")
    seen_id: set[str] = set()
    seen_pr: set[int] = set()
    parsed: list[tuple[int, str, set[tuple[int, int]], bool]] = []
    for r in rules:
        if type(r) is not dict or set(r) != {"rule_id", "priority", "range", "stop_if_true"}:
            return _inv(tid, "bad_shape")
        rid = _tok(r["rule_id"])
        pr = _int_in(r["priority"], 1, 9999)
        cells = _expand_range(r["range"])
        sit = r["stop_if_true"]
        if rid is None or "|" in rid or rid in seen_id or pr is None or pr in seen_pr or cells is None or type(sit) is not bool:
            return _inv(tid, "bad_value")
        seen_id.add(rid)
        seen_pr.add(pr)
        parsed.append((pr, rid, cells, sit))
    parsed.sort()
    overlaps: list[str] = []
    shadowed: set[str] = set()
    for i in range(len(parsed)):
        _, id_a, ca, sit_a = parsed[i]
        for j in range(i + 1, len(parsed)):
            _, id_b, cb, _ = parsed[j]
            if ca & cb:
                p1, p2 = sorted((id_a, id_b))
                overlaps.append(f"{p1}|{p2}")
                if sit_a and cb.issubset(ca):
                    shadowed.add(id_b)
    overlaps.sort()
    sh_list = sorted(shadowed)
    return {
        "task_id": tid, "status": "valid",
        "overlapping_pairs": overlaps, "shadowed_rules": sh_list,
        "pass_all": not overlaps and not sh_list,
    }


# 4. ops-table-header-dedupe-norm
def _header_syn_norm(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    syns, tables = d["synonyms"], d["tables"]
    if type(syns) is not dict or type(tables) is not list or not (1 <= len(syns) <= 64) or not (1 <= len(tables) <= 32):
        return _inv(tid, "bad_value")
    smap: dict[str, str] = {}
    for k, v in syns.items():
        kt, vt = _tok(k), _tok(v)
        if kt is None or vt is None:
            return _inv(tid, "bad_value")
        lk = kt.lower()
        if lk in smap and smap[lk] != vt:
            return _inv(tid, "bad_value")
        smap[lk] = vt
    seen_t: set[str] = set()
    normalized: dict[str, list[str]] = {}
    dup_tables: list[str] = []
    unmapped: set[str] = set()
    for tb in tables:
        if type(tb) is not dict or set(tb) != {"table_id", "headers"}:
            return _inv(tid, "bad_shape")
        tbid = _tok(tb["table_id"])
        hs = tb["headers"]
        if tbid is None or tbid in seen_t or type(hs) is not list or not (1 <= len(hs) <= 32):
            return _inv(tid, "bad_value")
        seen_t.add(tbid)
        mapped: list[str] = []
        for h in hs:
            ht = _tok(h)
            if ht is None:
                return _inv(tid, "bad_value")
            lk = ht.lower()
            if lk not in smap:
                unmapped.add(ht)
                mapped.append(ht)
            else:
                mapped.append(smap[lk])
        if len(mapped) != len(set(mapped)):
            dup_tables.append(tbid)
        normalized[tbid] = mapped
    dup_tables.sort()
    unm = sorted(unmapped)
    return {
        "task_id": tid, "status": "valid",
        "normalized_headers": dict(sorted(normalized.items())),
        "duplicate_target_tables": dup_tables, "unmapped_headers": unm,
        "pass_all": not dup_tables and not unm,
    }


# 5. ops-roster-pto-coverage-check
def _pto_coverage(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    roles, dates_raw, pto = d["roles"], d["dates"], d["pto"]
    if type(roles) is not list or type(dates_raw) is not list or type(pto) is not list:
        return _inv(tid, "bad_value")
    if not (1 <= len(roles) <= 32) or not (1 <= len(dates_raw) <= 32) or len(pto) > 128:
        return _inv(tid, "bad_value")
    role_info: dict[str, tuple[int, int]] = {}
    for rl in roles:
        if type(rl) is not dict or set(rl) != {"role", "active_staff", "min_required"}:
            return _inv(tid, "bad_shape")
        rn = _tok(rl["role"])
        ac = _int_in(rl["active_staff"], 0, 10000)
        mr = _int_in(rl["min_required"], 0, 10000)
        if rn is None or rn in role_info or ac is None or mr is None:
            return _inv(tid, "bad_value")
        role_info[rn] = (ac, mr)
    dset: list[str] = []
    seen_d: set[str] = set()
    for ds in dates_raw:
        dt = _parse_date(ds)
        if dt is None or dt.isoformat() in seen_d:
            return _inv(tid, "bad_date")
        seen_d.add(dt.isoformat())
        dset.append(dt.isoformat())
    dset.sort()
    off_map: dict[tuple[str, str], set[str]] = {}
    for p in pto:
        if type(p) is not dict or set(p) != {"employee", "role", "date"}:
            return _inv(tid, "bad_shape")
        emp, rn, dt = _tok(p["employee"]), _tok(p["role"]), _parse_date(p["date"])
        if emp is None or rn is None or dt is None:
            return _inv(tid, "bad_value")
        if rn not in role_info:
            return _inv(tid, "bad_ref")
        iso = dt.isoformat()
        if iso in seen_d:
            off_map.setdefault((iso, rn), set()).add(emp)
    under: list[dict[str, Any]] = []
    for iso in dset:
        for rn in sorted(role_info):
            ac, mr = role_info[rn]
            off_cnt = len(off_map.get((iso, rn), ()))
            if off_cnt > ac:
                return _inv(tid, "bad_value")
            avail = ac - off_cnt
            if avail < mr:
                under.append({"date": iso, "role": rn, "available": avail, "min_required": mr, "shortfall": mr - avail})
    return {"task_id": tid, "status": "valid", "understaffed": under, "shortfall_count": len(under), "pass_all": not under}


# 6. ops-expense-fx-rate-convert
def _expense_fx_conv(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rates, exps = d["rates"], d["expenses"]
    if type(rates) is not list or type(exps) is not list or len(rates) > 64 or not (1 <= len(exps) <= 64):
        return _inv(tid, "bad_value")
    rmap: dict[tuple[str, str], Fraction] = {}
    for rt in rates:
        if type(rt) is not dict or set(rt) != {"date", "currency", "usd_per_unit"}:
            return _inv(tid, "bad_shape")
        dt = _parse_date(rt["date"])
        ccy = rt["currency"]
        rstr = rt["usd_per_unit"]
        if dt is None or type(ccy) is not str or ccy not in CCY_EXP:
            return _inv(tid, "bad_value")
        if type(rstr) is not str or not _DEC_RE.fullmatch(rstr):
            return _inv(tid, "bad_value")
        f = Fraction(rstr)
        if f <= 0 or f > 100000:
            return _inv(tid, "bad_value")
        if ccy == "USD" and f != Fraction(1):
            return _inv(tid, "bad_value")
        k = (dt.isoformat(), ccy)
        if k in rmap:
            return _inv(tid, "bad_value")
        rmap[k] = f
    seen_e: set[str] = set()
    conv: list[dict[str, Any]] = []
    missing_r: list[str] = []
    total_usd = 0
    for ex in exps:
        if type(ex) is not dict or set(ex) != {"expense_id", "date", "currency", "minor_units"}:
            return _inv(tid, "bad_shape")
        eid = _tok(ex["expense_id"])
        dt = _parse_date(ex["date"])
        ccy = ex["currency"]
        mu = _int_in(ex["minor_units"], 1, 10**10)
        if eid is None or eid in seen_e or dt is None or mu is None or type(ccy) is not str or ccy not in CCY_EXP:
            return _inv(tid, "bad_value")
        seen_e.add(eid)
        if ccy == "USD":
            usd_c = mu
        else:
            k = (dt.isoformat(), ccy)
            if k not in rmap:
                missing_r.append(eid)
                continue
            exp = CCY_EXP[ccy]
            exact = Fraction(mu * 100, 10**exp) * rmap[k]
            usd_c = _round_half_up_div(exact.numerator, exact.denominator)
        total_usd += usd_c
        conv.append({"expense_id": eid, "usd_cents": usd_c})
    conv.sort(key=lambda x: x["expense_id"])
    missing_r.sort()
    return {
        "task_id": tid, "status": "valid",
        "converted": conv, "missing_rate_ids": missing_r,
        "total_usd_cents": total_usd, "pass_all": not missing_r,
    }


# 7. ops-training-lms-completion-qa
def _lms_comp_qa(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    as_of = _parse_date(d["as_of_date"])
    courses, emps, comps = d["courses"], d["employees"], d["completions"]
    if as_of is None or type(courses) is not list or type(emps) is not list or type(comps) is not list:
        return _inv(tid, "bad_value")
    if not (1 <= len(courses) <= 16) or not (1 <= len(emps) <= 32) or len(comps) > 128:
        return _inv(tid, "bad_value")
    cinfo: dict[str, tuple[int, int]] = {}
    for c in courses:
        if type(c) is not dict or set(c) != {"course_id", "due_after_hire_days", "valid_days"}:
            return _inv(tid, "bad_shape")
        cid = _tok(c["course_id"])
        dh = _int_in(c["due_after_hire_days"], 0, 3650)
        vd = _int_in(c["valid_days"], 1, 3650)
        if cid is None or ":" in cid or cid in cinfo or dh is None or vd is None:
            return _inv(tid, "bad_value")
        cinfo[cid] = (dh, vd)
    einfo: dict[str, tuple[str, date]] = {}
    for e in emps:
        if type(e) is not dict or set(e) != {"emp_id", "dept", "hire_date"}:
            return _inv(tid, "bad_shape")
        eid, dept, hd = _tok(e["emp_id"]), _tok(e["dept"]), _parse_date(e["hire_date"])
        if eid is None or ":" in eid or eid in einfo or dept is None or hd is None or hd > as_of:
            return _inv(tid, "bad_value")
        einfo[eid] = (dept, hd)
    latest: dict[tuple[str, str], date] = {}
    for cp in comps:
        if type(cp) is not dict or set(cp) != {"emp_id", "course_id", "completed_date"}:
            return _inv(tid, "bad_shape")
        eid, cid, cd = _tok(cp["emp_id"]), _tok(cp["course_id"]), _parse_date(cp["completed_date"])
        if eid is None or ":" in eid or cid is None or ":" in cid or cd is None or cd > as_of:
            return _inv(tid, "bad_value")
        if eid not in einfo or cid not in cinfo:
            return _inv(tid, "bad_ref")
        k = (eid, cid)
        if k not in latest or cd > latest[k]:
            latest[k] = cd
    overdue: list[str] = []
    expired: list[str] = []
    by_dept: dict[str, int] = {}
    for eid in sorted(einfo):
        dept, hd = einfo[eid]
        for cid in sorted(cinfo):
            dh, vd = cinfo[cid]
            cd = latest.get((eid, cid))
            if cd is None:
                if hd + timedelta(days=dh) < as_of:
                    overdue.append(f"{eid}:{cid}")
                    by_dept[dept] = by_dept.get(dept, 0) + 1
            else:
                if cd + timedelta(days=vd) < as_of:
                    expired.append(f"{eid}:{cid}")
                    by_dept[dept] = by_dept.get(dept, 0) + 1
    return {
        "task_id": tid, "status": "valid",
        "overdue_incomplete": overdue, "expired_certs": expired,
        "deficiencies_by_dept": dict(sorted(by_dept.items())),
        "pass_all": not overdue and not expired,
    }


# 8. ops-handbook-policy-diff-index
def _handbook_diff(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    old_s, new_s = d["old_sections"], d["new_sections"]
    inc_dates = d.get("include_dates", False)
    if type(inc_dates) is not bool or type(old_s) is not list or type(new_s) is not list or not (1 <= len(old_s) <= 32) or not (1 <= len(new_s) <= 32):
        return _inv(tid, "bad_value")

    def _load_secs(arr: list[Any]) -> dict[str, tuple[str, int]] | None:
        m: dict[str, tuple[str, int]] = {}
        for x in arr:
            if type(x) is not dict or set(x) != {"section_id", "effective_date", "value_num"}:
                return None
            sid = _tok(x["section_id"])
            ed = _parse_date(x["effective_date"])
            vn = _int_in(x["value_num"], -10**9, 10**9)
            if sid is None or sid in m or ed is None or vn is None:
                return None
            m[sid] = (ed.isoformat(), vn)
        return m

    om = _load_secs(old_s)
    nm = _load_secs(new_s)
    if om is None or nm is None:
        return _inv(tid, "bad_value")
    added = sorted(set(nm) - set(om))
    removed = sorted(set(om) - set(nm))
    modified: list[dict[str, Any]] = []
    for sid in sorted(set(om) & set(nm)):
        od, ov = om[sid]
        nd, nv = nm[sid]
        if od != nd or ov != nv:
            item: dict[str, Any] = {"section_id": sid, "old_value": ov, "new_value": nv, "value_delta": nv - ov, "date_changed": od != nd}
            if inc_dates:
                item["old_effective_date"] = od
                item["new_effective_date"] = nd
            modified.append(item)
    out: dict[str, Any] = {
        "task_id": tid, "status": "valid",
        "added_sections": added, "removed_sections": removed,
        "modified_sections": modified, "change_count": len(added) + len(removed) + len(modified),
    }
    if inc_dates:
        out["added_effective_dates"] = {sid: nm[sid][0] for sid in added}
        out["removed_effective_dates"] = {sid: om[sid][0] for sid in removed}
    return out


# 9. ops-procurement-po-grn-match
def _po_grn_match(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    pos, grns = d["po_lines"], d["receipts"]
    if type(pos) is not list or type(grns) is not list or not (1 <= len(pos) <= 32) or len(grns) > 64:
        return _inv(tid, "bad_value")
    po_map: dict[str, tuple[int, int]] = {}
    for p in pos:
        if type(p) is not dict or set(p) != {"sku", "ordered_qty", "unit_price_cents"}:
            return _inv(tid, "bad_shape")
        sku = _tok(p["sku"])
        oq = _int_in(p["ordered_qty"], 1, 10**7)
        up = _int_in(p["unit_price_cents"], 1, 10**9)
        if sku is None or sku in po_map or oq is None or up is None:
            return _inv(tid, "bad_value")
        po_map[sku] = (oq, up)
    rec_qty: dict[str, int] = {k: 0 for k in po_map}
    price_mis: set[str] = set()
    for g in grns:
        if type(g) is not dict or set(g) != {"sku", "received_qty", "unit_price_cents"}:
            return _inv(tid, "bad_shape")
        sku = _tok(g["sku"])
        rq = _int_in(g["received_qty"], 0, 10**7)
        up = _int_in(g["unit_price_cents"], 1, 10**9)
        if sku is None or rq is None or up is None:
            return _inv(tid, "bad_value")
        if sku not in po_map:
            return _inv(tid, "bad_ref")
        rec_qty[sku] += rq
        if up != po_map[sku][1]:
            price_mis.add(sku)
    under: list[str] = []
    over: list[str] = []
    for sku in sorted(po_map):
        oq, _ = po_map[sku]
        rq = rec_qty[sku]
        if rq < oq:
            under.append(sku)
        elif rq > oq:
            over.append(sku)
    pm = sorted(price_mis)
    return {
        "task_id": tid, "status": "valid",
        "under_delivered_skus": under, "over_delivered_skus": over,
        "price_mismatch_skus": pm, "pass_all": not (under or over or pm),
    }


# 10. ops-runbook-escalation-matrix
def _runbook_escal(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    emps_raw, chans_raw, rbs = d["active_employees"], d["valid_channels"], d["runbooks"]
    if type(emps_raw) is not list or type(chans_raw) is not list or type(rbs) is not list:
        return _inv(tid, "bad_value")
    if not (1 <= len(emps_raw) <= 64) or not (1 <= len(chans_raw) <= 64) or not (1 <= len(rbs) <= 32):
        return _inv(tid, "bad_value")
    active: set[str] = set()
    for e in emps_raw:
        et = _tok(e)
        if et is None:
            return _inv(tid, "bad_value")
        active.add(et)
    chans: set[str] = set()
    for c in chans_raw:
        ct = _tok(c)
        if ct is None:
            return _inv(tid, "bad_value")
        chans.add(ct)
    seen_s: set[str] = set()
    stale_t1: list[str] = []
    stale_t2: list[str] = []
    same_tier: list[str] = []
    bad_ch: list[str] = []
    for rb in rbs:
        if type(rb) is not dict or set(rb) != {"service", "tier1_owner", "tier2_owner", "channel"}:
            return _inv(tid, "bad_shape")
        svc, t1, t2, ch = _tok(rb["service"]), _tok(rb["tier1_owner"]), _tok(rb["tier2_owner"]), _tok(rb["channel"])
        if svc is None or svc in seen_s or t1 is None or t2 is None or ch is None:
            return _inv(tid, "bad_value")
        seen_s.add(svc)
        if t1 not in active:
            stale_t1.append(svc)
        if t2 not in active:
            stale_t2.append(svc)
        if t1 == t2:
            same_tier.append(svc)
        if ch not in chans:
            bad_ch.append(svc)
    stale_t1.sort()
    stale_t2.sort()
    same_tier.sort()
    bad_ch.sort()
    return {
        "task_id": tid, "status": "valid",
        "stale_tier1_services": stale_t1, "stale_tier2_services": stale_t2,
        "same_owner_services": same_tier, "invalid_channel_services": bad_ch,
        "pass_all": not (stale_t1 or stale_t2 or same_tier or bad_ch),
    }


# 11. ops-archive-retention-purge-plan
def _archive_retent(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    as_of = _parse_date(d["as_of_date"])
    ret_map, docs = d["retention_days"], d["documents"]
    inc_exp = d.get("include_expiry_dates", False)
    if type(inc_exp) is not bool or as_of is None or type(ret_map) is not dict or type(docs) is not list or not (1 <= len(ret_map) <= 32) or not (1 <= len(docs) <= 64):
        return _inv(tid, "bad_value")
    policy: dict[str, int] = {}
    for k, v in ret_map.items():
        kt = _tok(k)
        days = _int_in(v, 1, 36500)
        if kt is None or days is None:
            return _inv(tid, "bad_value")
        policy[kt] = days
    seen: set[str] = set()
    eligible: list[str] = []
    held: list[str] = []
    retained: list[str] = []
    exp_dates: dict[str, str] = {}
    for doc in docs:
        if type(doc) is not dict or set(doc) != {"doc_id", "doc_class", "created_date", "legal_hold"}:
            return _inv(tid, "bad_shape")
        did, cls, cd, lh = _tok(doc["doc_id"]), _tok(doc["doc_class"]), _parse_date(doc["created_date"]), doc["legal_hold"]
        if did is None or did in seen or cls is None or cd is None or type(lh) is not bool or cd > as_of:
            return _inv(tid, "bad_value")
        if cls not in policy:
            return _inv(tid, "bad_ref")
        seen.add(did)
        exp = cd + timedelta(days=policy[cls])
        exp_dates[did] = exp.isoformat()
        if lh:
            held.append(did)
        elif exp <= as_of:
            eligible.append(did)
        else:
            retained.append(did)
    eligible.sort()
    held.sort()
    retained.sort()
    out: dict[str, Any] = {
        "task_id": tid, "status": "valid",
        "archive_eligible_ids": eligible, "legal_hold_ids": held,
        "active_retained_ids": retained,
        "partition_ok": len(eligible) + len(held) + len(retained) == len(docs),
    }
    if inc_exp:
        out["expiry_dates"] = dict(sorted(exp_dates.items()))
    return out


# 12. ops-kpi-scorecard-yoy-mom
def _kpi_mom_yoy(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    periods = d["periods"]
    if type(periods) is not list or not (2 <= len(periods) <= 36):
        return _inv(tid, "bad_value")
    parsed: list[tuple[int, str, int]] = []
    seen_m: set[int] = set()
    for p in periods:
        if type(p) is not dict or set(p) != {"ym", "value"}:
            return _inv(tid, "bad_shape")
        ym = p["ym"]
        val = _int_in(p["value"], 1, 10**11)
        if type(ym) is not str or val is None:
            return _inv(tid, "bad_value")
        m = _YM_RE.fullmatch(ym)
        if not m:
            return _inv(tid, "bad_date")
        yr, mo = int(m.group(1)), int(m.group(2))
        if not (1900 <= yr <= 2100) or not (1 <= mo <= 12):
            return _inv(tid, "bad_date")
        idx = yr * 12 + (mo - 1)
        if idx in seen_m:
            return _inv(tid, "bad_date")
        seen_m.add(idx)
        parsed.append((idx, ym, val))
    parsed.sort()
    for i in range(1, len(parsed)):
        if parsed[i][0] != parsed[i - 1][0] + 1:
            return _inv(tid, "bad_order")
    vals = [x[2] for x in parsed]
    rows: list[dict[str, Any]] = []
    for i, (_idx, ym, val) in enumerate(parsed):
        mom = None if i == 0 else _round_half_up_div((val - vals[i - 1]) * 10000, vals[i - 1])
        yoy = None if i < 12 else _round_half_up_div((val - vals[i - 12]) * 10000, vals[i - 12])
        ttm = None if i < 11 else sum(vals[i - 11 : i + 1])
        rows.append({"ym": ym, "value": val, "mom_bp": mom, "yoy_bp": yoy, "ttm_sum": ttm})
    return {"task_id": tid, "status": "valid", "series": rows, "period_count": len(rows)}


# 13. ops-meeting-room-av-inventory
def _room_av_inv(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    as_of = _parse_date(d["as_of_date"])
    min_fw, devs = d["min_firmware"], d["devices"]
    if as_of is None or type(min_fw) is not dict or type(devs) is not list or not (1 <= len(min_fw) <= 32) or not (1 <= len(devs) <= 64):
        return _inv(tid, "bad_value")
    base_v: dict[str, tuple[int, int, int]] = {}
    for k, v in min_fw.items():
        kt = _tok(k)
        vt = _parse_ver(v)
        if kt is None or vt is None:
            return _inv(tid, "bad_value")
        base_v[kt] = vt
    seen: set[str] = set()
    fw_out: list[str] = []
    eol_out: list[str] = []
    for dv in devs:
        if type(dv) is not dict or set(dv) != {"device_id", "model", "firmware", "warranty_end"}:
            return _inv(tid, "bad_shape")
        did, mdl = _tok(dv["device_id"]), _tok(dv["model"])
        fv, wd = _parse_ver(dv["firmware"]), _parse_date(dv["warranty_end"])
        if did is None or did in seen or mdl is None or fv is None or wd is None:
            return _inv(tid, "bad_value")
        if mdl not in base_v:
            return _inv(tid, "bad_ref")
        seen.add(did)
        if fv < base_v[mdl]:
            fw_out.append(did)
        if wd < as_of:
            eol_out.append(did)
    fw_out.sort()
    eol_out.sort()
    return {
        "task_id": tid, "status": "valid",
        "outdated_firmware_ids": fw_out, "expired_warranty_ids": eol_out,
        "pass_all": not fw_out and not eol_out,
    }


# 14. ops-calendar-ical-busy-merge
def _ical_busy_merge(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ws = _int_in(d["window_start_min"], 0, 10080)
    we = _int_in(d["window_end_min"], 1, 10080)
    evs = d["events"]
    if ws is None or we is None or we <= ws or type(evs) is not list or len(evs) > 64:
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    spans: list[tuple[int, int]] = []
    for ev in evs:
        if type(ev) is not dict or set(ev) != {"id", "start_min", "end_min", "transparent"}:
            return _inv(tid, "bad_shape")
        eid = _tok(ev["id"])
        st = _int_in(ev["start_min"], 0, 10080)
        en = _int_in(ev["end_min"], 1, 10080)
        tr = ev["transparent"]
        if eid is None or eid in seen or st is None or en is None or en <= st or type(tr) is not bool:
            return _inv(tid, "bad_value")
        seen.add(eid)
        if not tr:
            cs, ce = max(st, ws), min(en, we)
            if ce > cs:
                spans.append((cs, ce))
    spans.sort()
    merged: list[list[int]] = []
    for s, e in spans:
        if merged and s <= merged[-1][1]:
            if e > merged[-1][1]:
                merged[-1][1] = e
        else:
            merged.append([s, e])
    free: list[list[int]] = []
    cur = ws
    for s, e in merged:
        if s > cur:
            free.append([cur, s])
        cur = e
    if cur < we:
        free.append([cur, we])
    busy_m = sum(e - s for s, e in merged)
    free_m = sum(e - s for s, e in free)
    return {
        "task_id": tid, "status": "valid",
        "busy_slots": merged, "free_slots": free,
        "busy_minutes": busy_m, "free_minutes": free_m,
        "tieout_ok": busy_m + free_m == (we - ws),
    }


# 15. ops-office-badge-visitor-log
def _visitor_log_qa(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    curfew = _int_in(d["curfew_min"], 1, 1440)
    evs = d["events"]
    if curfew is None or type(evs) is not list or not (1 <= len(evs) <= 64):
        return _inv(tid, "bad_value")
    seen_e: set[str] = set()
    prev_m = -1
    open_b: dict[str, int] = {}
    after_curf: set[str] = set()
    bad_ev: list[str] = []
    for ev in evs:
        if type(ev) is not dict or set(ev) != {"event_id", "badge_id", "kind", "minute"}:
            return _inv(tid, "bad_shape")
        eid, bid, k = _tok(ev["event_id"]), _tok(ev["badge_id"]), ev["kind"]
        mn = _int_in(ev["minute"], 0, 1440)
        if eid is None or eid in seen_e or bid is None or type(k) is not str or k not in ("in", "out") or mn is None:
            return _inv(tid, "bad_value")
        if mn < prev_m:
            return _inv(tid, "bad_order")
        prev_m = mn
        seen_e.add(eid)
        if k == "in":
            if bid in open_b:
                bad_ev.append(f"{eid}:double_in")
            else:
                open_b[bid] = mn
                if mn > curfew:
                    after_curf.add(bid)
        else:
            if bid not in open_b:
                bad_ev.append(f"{eid}:orphan_out")
            else:
                del open_b[bid]
                if mn > curfew:
                    after_curf.add(bid)
    unclosed = sorted(open_b)
    ac = sorted(after_curf)
    bad_ev.sort()
    return {
        "task_id": tid, "status": "valid",
        "unclosed_badges": unclosed, "after_curfew_badges": ac,
        "anomalies": bad_ev, "pass_all": not (unclosed or ac or bad_ev),
    }


HANDLERS = {
    "ops-csv-pivot-spec-tieout": _csv_pivot_tieout,
    "ops-xlsx-merged-cell-unfill": _merged_unfill,
    "ops-xlsx-conditional-fmt-diff": _xlsx_cond_fmt,
    "ops-table-header-dedupe-norm": _header_syn_norm,
    "ops-roster-pto-coverage-check": _pto_coverage,
    "ops-expense-fx-rate-convert": _expense_fx_conv,
    "ops-training-lms-completion-qa": _lms_comp_qa,
    "ops-handbook-policy-diff-index": _handbook_diff,
    "ops-procurement-po-grn-match": _po_grn_match,
    "ops-runbook-escalation-matrix": _runbook_escal,
    "ops-archive-retention-purge-plan": _archive_retent,
    "ops-kpi-scorecard-yoy-mom": _kpi_mom_yoy,
    "ops-meeting-room-av-inventory": _room_av_inv,
    "ops-calendar-ical-busy-merge": _ical_busy_merge,
    "ops-office-badge-visitor-log": _visitor_log_qa,
}


def parse_envelope(text: str) -> tuple[str, dict[str, Any]]:
    raw = _loads(text.strip())
    if not isinstance(raw, dict) or set(raw.keys()) != {"handler", "input"}:
        raise ValueError("INVALID_ENVELOPE")
    tid = raw["handler"]
    if not isinstance(tid, str) or tid not in ROUTE_MAP:
        raise ValueError("UNKNOWN_TASK")
    doc = raw["input"]
    if not isinstance(doc, dict) or len(doc) != 1:
        raise ValueError("INVALID_JSON_WRAPPER")
    key = ROUTE_MAP[tid]
    if key not in doc:
        raise ValueError("ROUTE_MISMATCH")
    return tid, doc


def render(text: str) -> str:
    tid, doc = parse_envelope(text)
    payload = doc[ROUTE_MAP[tid]]
    pre = _check_missing(tid, payload)
    if pre is not None:
        return json.dumps(pre, sort_keys=True, separators=(",", ":"))
    res = HANDLERS[tid](tid, payload)
    return json.dumps(res, sort_keys=True, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic renderer for ops-csv-pivot-spec-tieout")
    ap.add_argument("--input", dest="input_path", default=None, help="Path to envelope input file")
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        out = render(raw)
    except Exception as exc:
        sys.stdout.write(f"FIX: RENDER_ERROR: {exc}\n")
        return 1
    sys.stdout.write(out + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
