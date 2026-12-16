#!/usr/bin/env python3
"""Independent verifier for ops-csv-pivot-spec-tieout (15 office operations standards)."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, localcontext
from fractions import Fraction
import json
import math
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "csv_pivot_tieout": "ops-csv-pivot-spec-tieout",
    "merged_unfill": "ops-xlsx-merged-cell-unfill",
    "xlsx_cond_fmt": "ops-xlsx-conditional-fmt-diff",
    "header_syn_norm": "ops-table-header-dedupe-norm",
    "pto_coverage": "ops-roster-pto-coverage-check",
    "expense_fx_conv": "ops-expense-fx-rate-convert",
    "lms_comp_qa": "ops-training-lms-completion-qa",
    "handbook_diff": "ops-handbook-policy-diff-index",
    "po_grn_match": "ops-procurement-po-grn-match",
    "runbook_escal": "ops-runbook-escalation-matrix",
    "archive_retent": "ops-archive-retention-purge-plan",
    "kpi_mom_yoy": "ops-kpi-scorecard-yoy-mom",
    "room_av_inv": "ops-meeting-room-av-inventory",
    "ical_busy_merge": "ops-calendar-ical-busy-merge",
    "visitor_log_qa": "ops-office-badge-visitor-log",
}

REQ_BY_TASK: dict[str, frozenset[str]] = {
    "ops-csv-pivot-spec-tieout": frozenset({"rows"}),
    "ops-xlsx-merged-cell-unfill": frozenset({"fill_cols", "rows"}),
    "ops-xlsx-conditional-fmt-diff": frozenset({"rules"}),
    "ops-table-header-dedupe-norm": frozenset({"synonyms", "tables"}),
    "ops-roster-pto-coverage-check": frozenset({"roles", "dates", "pto"}),
    "ops-expense-fx-rate-convert": frozenset({"rates", "expenses"}),
    "ops-training-lms-completion-qa": frozenset({"as_of_date", "courses", "employees", "completions"}),
    "ops-handbook-policy-diff-index": frozenset({"old_sections", "new_sections"}),
    "ops-procurement-po-grn-match": frozenset({"po_lines", "receipts"}),
    "ops-runbook-escalation-matrix": frozenset({"active_employees", "valid_channels", "runbooks"}),
    "ops-archive-retention-purge-plan": frozenset({"as_of_date", "retention_days", "documents"}),
    "ops-kpi-scorecard-yoy-mom": frozenset({"periods"}),
    "ops-meeting-room-av-inventory": frozenset({"as_of_date", "min_firmware", "devices"}),
    "ops-calendar-ical-busy-merge": frozenset({"window_start_min", "window_end_min", "events"}),
    "ops-office-badge-visitor-log": frozenset({"curfew_min", "events"}),
}

OPT_BY_TASK: dict[str, frozenset[str]] = {
    "ops-csv-pivot-spec-tieout": frozenset({"include_stats"}),
    "ops-xlsx-merged-cell-unfill": frozenset({"hierarchical"}),
    "ops-handbook-policy-diff-index": frozenset({"include_dates"}),
    "ops-archive-retention-purge-plan": frozenset({"include_expiry_dates"}),
}

ISO_EXP: dict[str, int] = {
    "JPY": 0, "KRW": 0,
    "USD": 2, "EUR": 2, "GBP": 2, "CAD": 2, "AUD": 2, "CHF": 2, "MXN": 2,
    "INR": 2, "CNY": 2, "SGD": 2, "HKD": 2, "SEK": 2, "NOK": 2, "DKK": 2,
    "NZD": 2, "BRL": 2, "ZAR": 2,
    "KWD": 3, "BHD": 3, "OMR": 3, "JOD": 3, "TND": 3,
}


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    d: dict[str, Any] = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate key")
        d[k] = v
    return d


def _no_nan(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _safe_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dups, parse_constant=_no_nan, parse_int=_safe_int)


def _exact_eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_exact_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_exact_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        return math.isfinite(a) and math.isfinite(b) and a == b
    return a == b


def _bad(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _ib(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _tok(v: Any, lim: int = 48) -> str | None:
    if type(v) is not str or not (1 <= len(v) <= lim):
        return None
    return v if all(33 <= ord(c) <= 126 for c in v) else None


def _iso_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[:4], v[5:7], v[8:10]
    if not (a.isascii() and a.isdigit() and b.isascii() and b.isdigit() and c.isascii() and c.isdigit()):
        return None
    y, mo, dy = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, mo, dy)
    except ValueError:
        return None


def _parse_semver(v: Any) -> tuple[int, int, int] | None:
    if type(v) is not str:
        return None
    parts = v.split(".")
    if len(parts) != 3:
        return None
    out: list[int] = []
    for p in parts:
        if not (1 <= len(p) <= 5) or not p.isascii() or not p.isdigit() or (len(p) > 1 and p[0] == "0"):
            return None
        out.append(int(p))
    return (out[0], out[1], out[2])


def _parse_a1(tok: str) -> tuple[int, int] | None:
    i = 0
    while i < len(tok) and "A" <= tok[i] <= "Z":
        i += 1
    if not (1 <= i <= 3) or i == len(tok):
        return None
    ds = tok[i:]
    if not (1 <= len(ds) <= 7) or ds[0] == "0" or not all("0" <= ch <= "9" for ch in ds):
        return None
    col = 0
    for ch in tok[:i]:
        col = col * 26 + (ord(ch) - ord("A") + 1)
    row = int(ds)
    return (col, row) if (col <= 16384 and row <= 1048576) else None


def _a1_box(spec: Any) -> tuple[int, int, int, int] | None:
    if type(spec) is not str:
        return None
    if ":" not in spec:
        pt = _parse_a1(spec)
        return (pt[0], pt[1], pt[0], pt[1]) if pt else None
    a, _, b = spec.partition(":")
    if ":" in b:
        return None
    p1, p2 = _parse_a1(a), _parse_a1(b)
    if p1 is None or p2 is None or p1[0] > p2[0] or p1[1] > p2[1]:
        return None
    if (p2[0] - p1[0] + 1) * (p2[1] - p1[1] + 1) > 64:
        return None
    return (p1[0], p1[1], p2[0], p2[1])


def _frac_round_half_up(f: Fraction) -> int:
    neg = f < 0
    af = -f if neg else f
    q, rem = divmod(af.numerator, af.denominator)
    if rem * 2 >= af.denominator:
        q += 1
    return -q if neg else q


def _dec_str_positive(v: Any) -> Decimal | None:
    if type(v) is not str or not v or not v.isascii():
        return None
    parts = v.split(".")
    if len(parts) > 2:
        return None
    if not (1 <= len(parts[0]) <= 9) or not parts[0].isdigit():
        return None
    if len(parts) == 2 and (not (1 <= len(parts[1]) <= 8) or not parts[1].isdigit()):
        return None
    d = Decimal(v)
    return d if (Decimal(0) < d <= Decimal(100000)) else None


def _rat_str(num: int, den: int) -> str:
    f = Fraction(num, den)
    return str(f.numerator) if f.denominator == 1 else f"{f.numerator}/{f.denominator}"


def _v_pivot(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rows = d["rows"]
    inc_stats = d.get("include_stats", False)
    if type(inc_stats) is not bool or type(rows) is not list or not (1 <= len(rows) <= 64):
        return _bad(tid, "bad_value")
    cells: Counter[str] = Counter()
    rt: Counter[str] = Counter()
    ct: Counter[str] = Counter()
    cc: Counter[str] = Counter()
    rc: Counter[str] = Counter()
    colc: Counter[str] = Counter()
    gt = 0
    for r in rows:
        if type(r) is not dict or set(r) != {"row_key", "col_key", "amount_cents"}:
            return _bad(tid, "bad_shape")
        rk, ck = _tok(r["row_key"]), _tok(r["col_key"])
        amt = _ib(r["amount_cents"], -10**11, 10**11)
        if rk is None or ck is None or "|" in rk or "|" in ck or amt is None:
            return _bad(tid, "bad_value")
        pk = f"{rk}|{ck}"
        cells[pk] += amt
        rt[rk] += amt
        ct[ck] += amt
        cc[pk] += 1
        rc[rk] += 1
        colc[ck] += 1
        gt += amt
    tie = sum(rt.values()) == gt and sum(ct.values()) == gt and sum(cells.values()) == gt
    out: dict[str, Any] = {
        "task_id": tid, "status": "valid",
        "cell_sums_cents": dict(sorted(cells.items())),
        "row_totals_cents": dict(sorted(rt.items())),
        "col_totals_cents": dict(sorted(ct.items())),
        "grand_total_cents": gt, "row_count": len(rows),
        "tieout_ok": tie,
    }
    if inc_stats:
        out["tieout_ok"] = tie and sum(cc.values()) == len(rows) and sum(rc.values()) == len(rows) and sum(colc.values()) == len(rows)
        out["cell_counts"] = dict(sorted(cc.items()))
        out["row_counts"] = dict(sorted(rc.items()))
        out["col_counts"] = dict(sorted(colc.items()))
        out["cell_avgs_cents"] = {k: _rat_str(cells[k], cc[k]) for k in sorted(cells)}
        out["row_avgs_cents"] = {k: _rat_str(rt[k], rc[k]) for k in sorted(rt)}
        out["col_avgs_cents"] = {k: _rat_str(ct[k], colc[k]) for k in sorted(ct)}
        out["grand_avg_cents"] = _rat_str(gt, len(rows))
    return out


def _v_unfill(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    fcols, rows = d["fill_cols"], d["rows"]
    hier = d.get("hierarchical", False)
    if type(hier) is not bool:
        return _bad(tid, "bad_value")
    if type(fcols) is not list or type(rows) is not list or not (1 <= len(fcols) <= 16) or not (1 <= len(rows) <= 64):
        return _bad(tid, "bad_value")
    if type(rows[0]) is not list or not (1 <= len(rows[0]) <= 16):
        return _bad(tid, "bad_value")
    w = len(rows[0])
    fc = [_ib(c, 0, w - 1) for c in fcols]
    if any(c is None for c in fc) or len(set(fc)) != len(fc):
        return _bad(tid, "bad_value")
    fc_list = [int(c) for c in fc if c is not None]
    last: dict[int, Any] = {}
    out: list[list[Any]] = []
    fills = 0
    for row in rows:
        if type(row) is not list or len(row) != w:
            return _bad(tid, "bad_shape")
        for v in row:
            if v is not None and type(v) not in (str, int):
                return _bad(tid, "bad_value")
            if type(v) is int and abs(v) > 10**11:
                return _bad(tid, "bad_value")
            if type(v) is str and (len(v) > 128 or any(ord(c) < 32 or ord(c) == 127 for c in v)):
                return _bad(tid, "bad_value")
        nr = list(row)
        for pos, idx in enumerate(fc_list):
            v = row[idx]
            blank = (v is None) or (type(v) is str and not v.strip())
            if blank:
                if idx not in last:
                    return _bad(tid, "bad_value")
                nr[idx] = last[idx]
                fills += 1
            else:
                if hier and idx in last and not (type(last[idx]) is type(v) and last[idx] == v):
                    for child in fc_list[pos + 1:]:
                        last.pop(child, None)
                last[idx] = v
                nr[idx] = v
        out.append(nr)
    return {"task_id": tid, "status": "valid", "rows": out, "row_count": len(out), "filled_cells": fills, "rectangular_ok": True}


def _v_cond_fmt(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rules = d["rules"]
    if type(rules) is not list or not (1 <= len(rules) <= 32):
        return _bad(tid, "bad_value")
    ids: set[str] = set()
    prs: set[int] = set()
    items: list[tuple[int, str, tuple[int, int, int, int], bool]] = []
    for r in rules:
        if type(r) is not dict or set(r) != {"rule_id", "priority", "range", "stop_if_true"}:
            return _bad(tid, "bad_shape")
        rid = _tok(r["rule_id"])
        pr = _ib(r["priority"], 1, 9999)
        box = _a1_box(r["range"])
        sit = r["stop_if_true"]
        if rid is None or "|" in rid or rid in ids or pr is None or pr in prs or box is None or type(sit) is not bool:
            return _bad(tid, "bad_value")
        ids.add(rid)
        prs.add(pr)
        items.append((pr, rid, box, sit))
    items.sort()
    ov: list[str] = []
    sh: set[str] = set()
    for i in range(len(items)):
        _, a, ba, sa = items[i]
        for j in range(i + 1, len(items)):
            _, b, bb, _ = items[j]
            if ba[0] <= bb[2] and bb[0] <= ba[2] and ba[1] <= bb[3] and bb[1] <= ba[3]:
                u, v = sorted((a, b))
                ov.append(f"{u}|{v}")
                if sa and ba[0] <= bb[0] and bb[2] <= ba[2] and ba[1] <= bb[1] and bb[3] <= ba[3]:
                    sh.add(b)
    return {
        "task_id": tid, "status": "valid",
        "overlapping_pairs": sorted(ov), "shadowed_rules": sorted(sh),
        "pass_all": not ov and not sh,
    }


def _v_hdr_norm(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    syns, tbls = d["synonyms"], d["tables"]
    if type(syns) is not dict or type(tbls) is not list or not (1 <= len(syns) <= 64) or not (1 <= len(tbls) <= 32):
        return _bad(tid, "bad_value")
    smap: dict[str, str] = {}
    for k, v in syns.items():
        kt, vt = _tok(k), _tok(v)
        if kt is None or vt is None:
            return _bad(tid, "bad_value")
        lk = kt.lower()
        if lk in smap and smap[lk] != vt:
            return _bad(tid, "bad_value")
        smap[lk] = vt
    seen: set[str] = set()
    norm: dict[str, list[str]] = {}
    dups: list[str] = []
    unm: set[str] = set()
    for tb in tbls:
        if type(tb) is not dict or set(tb) != {"table_id", "headers"}:
            return _bad(tid, "bad_shape")
        tbid = _tok(tb["table_id"])
        hs = tb["headers"]
        if tbid is None or tbid in seen or type(hs) is not list or not (1 <= len(hs) <= 32):
            return _bad(tid, "bad_value")
        seen.add(tbid)
        m_list: list[str] = []
        for h in hs:
            ht = _tok(h)
            if ht is None:
                return _bad(tid, "bad_value")
            if ht.lower() in smap:
                m_list.append(smap[ht.lower()])
            else:
                unm.add(ht)
                m_list.append(ht)
        if len(set(m_list)) < len(m_list):
            dups.append(tbid)
        norm[tbid] = m_list
    return {
        "task_id": tid, "status": "valid",
        "normalized_headers": dict(sorted(norm.items())),
        "duplicate_target_tables": sorted(dups), "unmapped_headers": sorted(unm),
        "pass_all": not dups and not unm,
    }


def _v_pto(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    roles, dates_r, pto = d["roles"], d["dates"], d["pto"]
    if type(roles) is not list or type(dates_r) is not list or type(pto) is not list:
        return _bad(tid, "bad_value")
    if not (1 <= len(roles) <= 32) or not (1 <= len(dates_r) <= 32) or len(pto) > 128:
        return _bad(tid, "bad_value")
    rmap: dict[str, tuple[int, int]] = {}
    for rl in roles:
        if type(rl) is not dict or set(rl) != {"role", "active_staff", "min_required"}:
            return _bad(tid, "bad_shape")
        rn, ac, mr = _tok(rl["role"]), _ib(rl["active_staff"], 0, 10000), _ib(rl["min_required"], 0, 10000)
        if rn is None or rn in rmap or ac is None or mr is None:
            return _bad(tid, "bad_value")
        rmap[rn] = (ac, mr)
    ds: set[str] = set()
    for x in dates_r:
        dt = _iso_date(x)
        if dt is None or dt.isoformat() in ds:
            return _bad(tid, "bad_date")
        ds.add(dt.isoformat())
    absent: dict[tuple[str, str], set[str]] = {}
    for p in pto:
        if type(p) is not dict or set(p) != {"employee", "role", "date"}:
            return _bad(tid, "bad_shape")
        emp, rn, dt = _tok(p["employee"]), _tok(p["role"]), _iso_date(p["date"])
        if emp is None or rn is None or dt is None:
            return _bad(tid, "bad_value")
        if rn not in rmap:
            return _bad(tid, "bad_ref")
        if dt.isoformat() in ds:
            absent.setdefault((dt.isoformat(), rn), set()).add(emp)
    under: list[dict[str, Any]] = []
    for iso in sorted(ds):
        for rn in sorted(rmap):
            ac, mr = rmap[rn]
            off = len(absent.get((iso, rn), ()))
            if off > ac:
                return _bad(tid, "bad_value")
            if ac - off < mr:
                under.append({"date": iso, "role": rn, "available": ac - off, "min_required": mr, "shortfall": mr - (ac - off)})
    return {"task_id": tid, "status": "valid", "understaffed": under, "shortfall_count": len(under), "pass_all": not under}


def _v_fx(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rates, exps = d["rates"], d["expenses"]
    if type(rates) is not list or type(exps) is not list or len(rates) > 64 or not (1 <= len(exps) <= 64):
        return _bad(tid, "bad_value")
    rmap: dict[tuple[str, str], Decimal] = {}
    for r in rates:
        if type(r) is not dict or set(r) != {"date", "currency", "usd_per_unit"}:
            return _bad(tid, "bad_shape")
        dt = _iso_date(r["date"])
        ccy = r["currency"]
        dec = _dec_str_positive(r["usd_per_unit"])
        if dt is None or dec is None or type(ccy) is not str or ccy not in ISO_EXP:
            return _bad(tid, "bad_value")
        if ccy == "USD" and dec != Decimal(1):
            return _bad(tid, "bad_value")
        k = (dt.isoformat(), ccy)
        if k in rmap:
            return _bad(tid, "bad_value")
        rmap[k] = dec
    seen: set[str] = set()
    conv: list[dict[str, Any]] = []
    miss: list[str] = []
    tot = 0
    with localcontext() as ctx:
        ctx.prec = 64
        for ex in exps:
            if type(ex) is not dict or set(ex) != {"expense_id", "date", "currency", "minor_units"}:
                return _bad(tid, "bad_shape")
            eid, dt, ccy, mu = _tok(ex["expense_id"]), _iso_date(ex["date"]), ex["currency"], _ib(ex["minor_units"], 1, 10**10)
            if eid is None or eid in seen or dt is None or mu is None or type(ccy) is not str or ccy not in ISO_EXP:
                return _bad(tid, "bad_value")
            seen.add(eid)
            if ccy == "USD":
                uc = mu
            else:
                k = (dt.isoformat(), ccy)
                if k not in rmap:
                    miss.append(eid)
                    continue
                scale = Decimal(10) ** ISO_EXP[ccy]
                uc = int((rmap[k] * Decimal(mu) * Decimal(100) / scale).quantize(Decimal(1), rounding=ROUND_HALF_UP))
            tot += uc
            conv.append({"expense_id": eid, "usd_cents": uc})
    conv.sort(key=lambda x: x["expense_id"])
    return {"task_id": tid, "status": "valid", "converted": conv, "missing_rate_ids": sorted(miss), "total_usd_cents": tot, "pass_all": not miss}


def _v_lms(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ao = _iso_date(d["as_of_date"])
    cs, emps, comps = d["courses"], d["employees"], d["completions"]
    if ao is None or type(cs) is not list or type(emps) is not list or type(comps) is not list:
        return _bad(tid, "bad_value")
    if not (1 <= len(cs) <= 16) or not (1 <= len(emps) <= 32) or len(comps) > 128:
        return _bad(tid, "bad_value")
    ao_o = ao.toordinal()
    cmap: dict[str, tuple[int, int]] = {}
    for c in cs:
        if type(c) is not dict or set(c) != {"course_id", "due_after_hire_days", "valid_days"}:
            return _bad(tid, "bad_shape")
        cid, dh, vd = _tok(c["course_id"]), _ib(c["due_after_hire_days"], 0, 3650), _ib(c["valid_days"], 1, 3650)
        if cid is None or ":" in cid or cid in cmap or dh is None or vd is None:
            return _bad(tid, "bad_value")
        cmap[cid] = (dh, vd)
    emap: dict[str, tuple[str, int]] = {}
    for e in emps:
        if type(e) is not dict or set(e) != {"emp_id", "dept", "hire_date"}:
            return _bad(tid, "bad_shape")
        eid, dept, hd = _tok(e["emp_id"]), _tok(e["dept"]), _iso_date(e["hire_date"])
        if eid is None or ":" in eid or eid in emap or dept is None or hd is None or hd.toordinal() > ao_o:
            return _bad(tid, "bad_value")
        emap[eid] = (dept, hd.toordinal())
    best: dict[tuple[str, str], int] = {}
    for cp in comps:
        if type(cp) is not dict or set(cp) != {"emp_id", "course_id", "completed_date"}:
            return _bad(tid, "bad_shape")
        eid, cid, cd = _tok(cp["emp_id"]), _tok(cp["course_id"]), _iso_date(cp["completed_date"])
        if eid is None or ":" in eid or cid is None or ":" in cid or cd is None or cd.toordinal() > ao_o:
            return _bad(tid, "bad_value")
        if eid not in emap or cid not in cmap:
            return _bad(tid, "bad_ref")
        k = (eid, cid)
        best[k] = max(best.get(k, 0), cd.toordinal())
    od: list[str] = []
    ex: list[str] = []
    by_d: Counter[str] = Counter()
    for eid in sorted(emap):
        dept, ho = emap[eid]
        for cid in sorted(cmap):
            dh, vd = cmap[cid]
            co = best.get((eid, cid))
            if co is None:
                if ho + dh < ao_o:
                    od.append(f"{eid}:{cid}")
                    by_d[dept] += 1
            elif co + vd < ao_o:
                ex.append(f"{eid}:{cid}")
                by_d[dept] += 1
    return {
        "task_id": tid, "status": "valid", "overdue_incomplete": od, "expired_certs": ex,
        "deficiencies_by_dept": dict(sorted(by_d.items())), "pass_all": not od and not ex,
    }


def _v_handbook(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    os_r, ns_r = d["old_sections"], d["new_sections"]
    inc_dates = d.get("include_dates", False)
    if type(inc_dates) is not bool or type(os_r) is not list or type(ns_r) is not list or not (1 <= len(os_r) <= 32) or not (1 <= len(ns_r) <= 32):
        return _bad(tid, "bad_value")

    def _idx(arr: list[Any]) -> dict[str, tuple[str, int]] | None:
        mp: dict[str, tuple[str, int]] = {}
        for x in arr:
            if type(x) is not dict or set(x) != {"section_id", "effective_date", "value_num"}:
                return None
            sid, ed, vn = _tok(x["section_id"]), _iso_date(x["effective_date"]), _ib(x["value_num"], -10**9, 10**9)
            if sid is None or sid in mp or ed is None or vn is None:
                return None
            mp[sid] = (ed.isoformat(), vn)
        return mp

    om, nm = _idx(os_r), _idx(ns_r)
    if om is None or nm is None:
        return _bad(tid, "bad_value")
    add = sorted(nm.keys() - om.keys())
    rem = sorted(om.keys() - nm.keys())
    mod: list[dict[str, Any]] = []
    for s in sorted(om.keys() & nm.keys()):
        if om[s] != nm[s]:
            it: dict[str, Any] = {"section_id": s, "old_value": om[s][1], "new_value": nm[s][1], "value_delta": nm[s][1] - om[s][1], "date_changed": om[s][0] != nm[s][0]}
            if inc_dates:
                it["old_effective_date"] = om[s][0]
                it["new_effective_date"] = nm[s][0]
            mod.append(it)
    out: dict[str, Any] = {"task_id": tid, "status": "valid", "added_sections": add, "removed_sections": rem, "modified_sections": mod, "change_count": len(add) + len(rem) + len(mod)}
    if inc_dates:
        out["added_effective_dates"] = {s: nm[s][0] for s in add}
        out["removed_effective_dates"] = {s: om[s][0] for s in rem}
    return out


def _v_po_grn(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    pos, grns = d["po_lines"], d["receipts"]
    if type(pos) is not list or type(grns) is not list or not (1 <= len(pos) <= 32) or len(grns) > 64:
        return _bad(tid, "bad_value")
    po: dict[str, tuple[int, int]] = {}
    for p in pos:
        if type(p) is not dict or set(p) != {"sku", "ordered_qty", "unit_price_cents"}:
            return _bad(tid, "bad_shape")
        sku, oq, up = _tok(p["sku"]), _ib(p["ordered_qty"], 1, 10**7), _ib(p["unit_price_cents"], 1, 10**9)
        if sku is None or sku in po or oq is None or up is None:
            return _bad(tid, "bad_value")
        po[sku] = (oq, up)
    rec: Counter[str] = Counter()
    pm: set[str] = set()
    for g in grns:
        if type(g) is not dict or set(g) != {"sku", "received_qty", "unit_price_cents"}:
            return _bad(tid, "bad_shape")
        sku, rq, up = _tok(g["sku"]), _ib(g["received_qty"], 0, 10**7), _ib(g["unit_price_cents"], 1, 10**9)
        if sku is None or rq is None or up is None:
            return _bad(tid, "bad_value")
        if sku not in po:
            return _bad(tid, "bad_ref")
        rec[sku] += rq
        if up != po[sku][1]:
            pm.add(sku)
    under = sorted(s for s, (oq, _) in po.items() if rec[s] < oq)
    over = sorted(s for s, (oq, _) in po.items() if rec[s] > oq)
    pml = sorted(pm)
    return {"task_id": tid, "status": "valid", "under_delivered_skus": under, "over_delivered_skus": over, "price_mismatch_skus": pml, "pass_all": not (under or over or pml)}


def _v_runbook(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    er, cr, rbs = d["active_employees"], d["valid_channels"], d["runbooks"]
    if type(er) is not list or type(cr) is not list or type(rbs) is not list:
        return _bad(tid, "bad_value")
    if not (1 <= len(er) <= 64) or not (1 <= len(cr) <= 64) or not (1 <= len(rbs) <= 32):
        return _bad(tid, "bad_value")
    es = [_tok(x) for x in er]
    cs = [_tok(x) for x in cr]
    if any(x is None for x in es) or any(x is None for x in cs):
        return _bad(tid, "bad_value")
    eset, cset = {str(x) for x in es}, {str(x) for x in cs}
    seen: set[str] = set()
    s1, s2, same, bch = [], [], [], []
    for rb in rbs:
        if type(rb) is not dict or set(rb) != {"service", "tier1_owner", "tier2_owner", "channel"}:
            return _bad(tid, "bad_shape")
        svc, t1, t2, ch = _tok(rb["service"]), _tok(rb["tier1_owner"]), _tok(rb["tier2_owner"]), _tok(rb["channel"])
        if svc is None or svc in seen or t1 is None or t2 is None or ch is None:
            return _bad(tid, "bad_value")
        seen.add(svc)
        if t1 not in eset:
            s1.append(svc)
        if t2 not in eset:
            s2.append(svc)
        if t1 == t2:
            same.append(svc)
        if ch not in cset:
            bch.append(svc)
    return {
        "task_id": tid, "status": "valid",
        "stale_tier1_services": sorted(s1), "stale_tier2_services": sorted(s2),
        "same_owner_services": sorted(same), "invalid_channel_services": sorted(bch),
        "pass_all": not (s1 or s2 or same or bch),
    }


def _v_archive(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ao = _iso_date(d["as_of_date"])
    rm, docs = d["retention_days"], d["documents"]
    inc_exp = d.get("include_expiry_dates", False)
    if type(inc_exp) is not bool or ao is None or type(rm) is not dict or type(docs) is not list or not (1 <= len(rm) <= 32) or not (1 <= len(docs) <= 64):
        return _bad(tid, "bad_value")
    pol: dict[str, int] = {}
    for k, v in rm.items():
        kt, dv = _tok(k), _ib(v, 1, 36500)
        if kt is None or dv is None:
            return _bad(tid, "bad_value")
        pol[kt] = dv
    ao_o = ao.toordinal()
    seen: set[str] = set()
    el, hl, rt = [], [], []
    exp_map: dict[str, str] = {}
    for doc in docs:
        if type(doc) is not dict or set(doc) != {"doc_id", "doc_class", "created_date", "legal_hold"}:
            return _bad(tid, "bad_shape")
        did, cls, cd, lh = _tok(doc["doc_id"]), _tok(doc["doc_class"]), _iso_date(doc["created_date"]), doc["legal_hold"]
        if did is None or did in seen or cls is None or cd is None or type(lh) is not bool or cd.toordinal() > ao_o:
            return _bad(tid, "bad_value")
        if cls not in pol:
            return _bad(tid, "bad_ref")
        seen.add(did)
        exp_ord = cd.toordinal() + pol[cls]
        exp_map[did] = date.fromordinal(exp_ord).isoformat()
        if lh:
            hl.append(did)
        elif exp_ord <= ao_o:
            el.append(did)
        else:
            rt.append(did)
    out: dict[str, Any] = {
        "task_id": tid, "status": "valid",
        "archive_eligible_ids": sorted(el), "legal_hold_ids": sorted(hl),
        "active_retained_ids": sorted(rt), "partition_ok": len(el) + len(hl) + len(rt) == len(docs),
    }
    if inc_exp:
        out["expiry_dates"] = dict(sorted(exp_map.items()))
    return out


def _v_kpi(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ps = d["periods"]
    if type(ps) is not list or not (2 <= len(ps) <= 36):
        return _bad(tid, "bad_value")
    rows: list[tuple[int, str, int]] = []
    seen: set[int] = set()
    for p in ps:
        if type(p) is not dict or set(p) != {"ym", "value"}:
            return _bad(tid, "bad_shape")
        ym, val = p["ym"], _ib(p["value"], 1, 10**11)
        if type(ym) is not str or val is None:
            return _bad(tid, "bad_value")
        if len(ym) != 7 or ym[4] != "-":
            return _bad(tid, "bad_date")
        ys, ms = ym[:4], ym[5:7]
        if not (ys.isascii() and ys.isdigit() and ms.isascii() and ms.isdigit()):
            return _bad(tid, "bad_date")
        yr, mo = int(ys), int(ms)
        if not (1900 <= yr <= 2100) or not (1 <= mo <= 12):
            return _bad(tid, "bad_date")
        idx = yr * 12 + mo - 1
        if idx in seen:
            return _bad(tid, "bad_date")
        seen.add(idx)
        rows.append((idx, ym, val))
    rows.sort()
    if any(b[0] != a[0] + 1 for a, b in zip(rows, rows[1:])):
        return _bad(tid, "bad_order")
    vals = [r[2] for r in rows]
    series = [
        {
            "ym": ym, "value": v,
            "mom_bp": None if i == 0 else _frac_round_half_up(Fraction((v - vals[i - 1]) * 10000, vals[i - 1])),
            "yoy_bp": None if i < 12 else _frac_round_half_up(Fraction((v - vals[i - 12]) * 10000, vals[i - 12])),
            "ttm_sum": None if i < 11 else sum(vals[i - 11 : i + 1]),
        }
        for i, (_, ym, v) in enumerate(rows)
    ]
    return {"task_id": tid, "status": "valid", "series": series, "period_count": len(series)}


def _v_av(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ao = _iso_date(d["as_of_date"])
    mfw, devs = d["min_firmware"], d["devices"]
    if ao is None or type(mfw) is not dict or type(devs) is not list or not (1 <= len(mfw) <= 32) or not (1 <= len(devs) <= 64):
        return _bad(tid, "bad_value")
    base: dict[str, tuple[int, int, int]] = {}
    for k, v in mfw.items():
        kt, vt = _tok(k), _parse_semver(v)
        if kt is None or vt is None:
            return _bad(tid, "bad_value")
        base[kt] = vt
    seen: set[str] = set()
    fw, eol = [], []
    for dv in devs:
        if type(dv) is not dict or set(dv) != {"device_id", "model", "firmware", "warranty_end"}:
            return _bad(tid, "bad_shape")
        did, md, fv, wd = _tok(dv["device_id"]), _tok(dv["model"]), _parse_semver(dv["firmware"]), _iso_date(dv["warranty_end"])
        if did is None or did in seen or md is None or fv is None or wd is None:
            return _bad(tid, "bad_value")
        if md not in base:
            return _bad(tid, "bad_ref")
        seen.add(did)
        if fv < base[md]:
            fw.append(did)
        if wd < ao:
            eol.append(did)
    return {"task_id": tid, "status": "valid", "outdated_firmware_ids": sorted(fw), "expired_warranty_ids": sorted(eol), "pass_all": not fw and not eol}


def _v_ical(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ws = _ib(d["window_start_min"], 0, 10080)
    we = _ib(d["window_end_min"], 1, 10080)
    evs = d["events"]
    if ws is None or we is None or we <= ws or type(evs) is not list or len(evs) > 64:
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    delta: Counter[int] = Counter()
    for ev in evs:
        if type(ev) is not dict or set(ev) != {"id", "start_min", "end_min", "transparent"}:
            return _bad(tid, "bad_shape")
        eid, st, en, tr = _tok(ev["id"]), _ib(ev["start_min"], 0, 10080), _ib(ev["end_min"], 1, 10080), ev["transparent"]
        if eid is None or eid in seen or st is None or en is None or en <= st or type(tr) is not bool:
            return _bad(tid, "bad_value")
        seen.add(eid)
        if not tr:
            cs, ce = max(st, ws), min(en, we)
            if ce > cs:
                delta[cs] += 1
                delta[ce] -= 1
    pts = sorted(delta)
    busy: list[list[int]] = []
    depth = 0
    bstart: int | None = None
    for pt in pts:
        prev_d = depth
        depth += delta[pt]
        if prev_d == 0 and depth > 0:
            bstart = pt
        elif prev_d > 0 and depth == 0 and bstart is not None:
            if busy and busy[-1][1] == bstart:
                busy[-1][1] = pt
            else:
                busy.append([bstart, pt])
            bstart = None
    free: list[list[int]] = []
    cur = ws
    for s, e in busy:
        if s > cur:
            free.append([cur, s])
        cur = e
    if cur < we:
        free.append([cur, we])
    bm = sum(e - s for s, e in busy)
    fm = sum(e - s for s, e in free)
    return {"task_id": tid, "status": "valid", "busy_slots": busy, "free_slots": free, "busy_minutes": bm, "free_minutes": fm, "tieout_ok": bm + fm == we - ws}


def _v_visitor(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    curf = _ib(d["curfew_min"], 1, 1440)
    evs = d["events"]
    if curf is None or type(evs) is not list or not (1 <= len(evs) <= 64):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    last_m = -1
    inside: set[str] = set()
    late: set[str] = set()
    anom: list[str] = []
    for ev in evs:
        if type(ev) is not dict or set(ev) != {"event_id", "badge_id", "kind", "minute"}:
            return _bad(tid, "bad_shape")
        eid, bid, k, mn = _tok(ev["event_id"]), _tok(ev["badge_id"]), ev["kind"], _ib(ev["minute"], 0, 1440)
        if eid is None or eid in seen or bid is None or type(k) is not str or k not in ("in", "out") or mn is None:
            return _bad(tid, "bad_value")
        if mn < last_m:
            return _bad(tid, "bad_order")
        last_m = mn
        seen.add(eid)
        if k == "in":
            if bid in inside:
                anom.append(f"{eid}:double_in")
            else:
                inside.add(bid)
                if mn > curf:
                    late.add(bid)
        else:
            if bid not in inside:
                anom.append(f"{eid}:orphan_out")
            else:
                inside.remove(bid)
                if mn > curf:
                    late.add(bid)
    return {
        "task_id": tid, "status": "valid",
        "unclosed_badges": sorted(inside), "after_curfew_badges": sorted(late),
        "anomalies": sorted(anom), "pass_all": not (inside or late or anom),
    }


VERIFIERS = {
    "ops-csv-pivot-spec-tieout": _v_pivot,
    "ops-xlsx-merged-cell-unfill": _v_unfill,
    "ops-xlsx-conditional-fmt-diff": _v_cond_fmt,
    "ops-table-header-dedupe-norm": _v_hdr_norm,
    "ops-roster-pto-coverage-check": _v_pto,
    "ops-expense-fx-rate-convert": _v_fx,
    "ops-training-lms-completion-qa": _v_lms,
    "ops-handbook-policy-diff-index": _v_handbook,
    "ops-procurement-po-grn-match": _v_po_grn,
    "ops-runbook-escalation-matrix": _v_runbook,
    "ops-archive-retention-purge-plan": _v_archive,
    "ops-kpi-scorecard-yoy-mom": _v_kpi,
    "ops-meeting-room-av-inventory": _v_av,
    "ops-calendar-ical-busy-merge": _v_ical,
    "ops-office-badge-visitor-log": _v_visitor,
}


def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input)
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
    allowed = req | OPT_BY_TASK.get(tid, frozenset())
    if payload is None:
        return tid, {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if type(payload) is not dict or not set(payload).issubset(allowed):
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
        return ["FIX: input payload is not a valid single-key routing object."]
    if tid != det_tid:
        return ["FIX: handler does not match the input root key; check the routing table."]
    if not _exact_eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification; copy the entire input verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _exact_eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verify ops-csv-pivot-spec-tieout output")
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
