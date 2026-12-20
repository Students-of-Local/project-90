#!/usr/bin/env python3
"""Independent verifier for hr-offer-relocation-grossup (15 business-ops HR arithmetic tasks)."""

from __future__ import annotations
import re

import argparse
from datetime import date
import json
from pathlib import Path
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "reloc_grossup": "hr-offer-relocation-grossup",
    "eq_pool_headroom": "hr-offer-equity-pool-headroom",
    "offer_counter_roi": "hr-offer-counteroffer-roi-calc",
    "offer_approval_gate": "hr-offer-approval-chain-gate",
    "offer_409a_strike": "hr-offer-409a-strike-validity",
    "pto_asc710_liab": "hr-pto-asc710-accrual-liability",
    "ben_eap_pepm_bill": "hr-ben-eap-utilization-bill",
    "ben_401k_topheavy": "hr-ben-401k-top-heavy-60pct",
    "cmp_spot_budget": "hr-comp-spot-award-budget-cap",
    "cmp_comm_split": "hr-comp-commission-split-cred",
    "biz_bonus_accrual": "hr-biz-bonus-accrual-monthly-gl",
    "biz_labor_burden": "hr-biz-labor-burden-rate-build",
    "biz_eq_tender": "hr-biz-employee-equity-tender",
    "biz_sow_milestone": "hr-biz-contingent-sow-milestone",
    "biz_rd_wage_split": "hr-biz-rd-tax-credit-wage-split",
}

REQ_BY_TASK: dict[str, tuple[str, ...]] = {
    "hr-offer-relocation-grossup": ("target_net_cents", "fed_supp_bp", "fica_bp", "state_bp"),
    "hr-offer-equity-pool-headroom": ("pool_available_shares", "pending_offers"),
    "hr-offer-counteroffer-roi-calc": ("candidate_level", "current_offer_cents", "counteroffer_cents", "band_mid_cents", "peers"),
    "hr-offer-approval-chain-gate": ("salary_cents", "band_max_cents", "signon_cents", "signon_threshold_cents", "equity_shares", "equity_level_cap_shares", "approvals"),
    "hr-offer-409a-strike-validity": ("grant_date", "exercise_price_cents", "valuations"),
    "hr-pto-asc710-accrual-liability": ("employer_load_bp", "balances"),
    "hr-ben-eap-utilization-bill": ("pepm_rate_cents", "months"),
    "hr-ben-401k-top-heavy-60pct": ("balances",),
    "hr-comp-spot-award-budget-cap": ("dept_budget_cents", "per_emp_quarter_cap_cents", "tax_grossup_bp", "nominations"),
    "hr-comp-commission-split-cred": ("commission_rate_bp", "deals"),
    "hr-biz-bonus-accrual-monthly-gl": ("ytd_months_elapsed", "forecast_attainment_bp", "prior_gl_accrual_cents", "employees"),
    "hr-biz-labor-burden-rate-build": ("rates",),
    "hr-biz-employee-equity-tender": ("offer_price_cents", "max_vested_cap_bp", "withholding_bp", "holders"),
    "hr-biz-contingent-sow-milestone": ("nte_ceiling_cents", "milestones", "invoices"),
    "hr-biz-rd-tax-credit-wage-split": ("engineers",),
}

ROLES_ORDER = ("vp", "cfo", "comp_committee")


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("dup")
        out[k] = v
    return out


def _no_const(_tok: str) -> Any:
    raise ValueError("const")


def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)


def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b


def _bad(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _miss(tid: str, fields: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(fields))}


def _digits_only(s: str) -> bool:
    return len(s) > 0 and all("0" <= ch <= "9" for ch in s)


def _chk_int(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None


def _chk_str(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str:
        return None
    if not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v


def _chk_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits_only(a) and _digits_only(b) and _digits_only(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _chk_ym(v: Any) -> str | None:
    if type(v) is not str or len(v) != 7 or v[4] != "-":
        return None
    a, b = v[0:4], v[5:7]
    if not (_digits_only(a) and _digits_only(b)):
        return None
    y, m = int(a), int(b)
    return v if (1900 <= y <= 2100 and 1 <= m <= 12) else None


def _div_even(num: int, den: int) -> int:
    neg = num < 0
    an = -num if neg else num
    q, rem = divmod(an, den)
    doubled = rem + rem
    if doubled > den or (doubled == den and (q % 2 == 1)):
        q += 1
    return -q if neg else q


def _chk_csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg = False
    s = cell
    if cell[0] == "-":
        if lo >= 0 or len(cell) == 1:
            return None
        neg = True
        s = cell[1:]
    if not _digits_only(s):
        return None
    sig = s.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    v = -int(sig) if neg else int(sig)
    return v if lo <= v <= hi else None


def _chk_csv_bool(cell: str) -> bool | None:
    if cell == "true":
        return True
    if cell == "false":
        return False
    return None


def _scan_csv(raw: Any, hdr: tuple[str, ...], limit: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    out: list[list[str]] = []
    cur_row: list[str] = []
    cur_cell: list[str] = []
    quoted = False
    at_start = True
    closed_q = False
    idx = 0
    total = len(raw)
    width = len(hdr)
    while idx < total:
        c = raw[idx]
        if quoted:
            if c == '"':
                if idx + 1 < total and raw[idx + 1] == '"':
                    cur_cell.append('"')
                    if len(cur_cell) > 4096:
                        return None
                    idx += 2
                else:
                    quoted = False
                    closed_q = True
                    idx += 1
            else:
                cur_cell.append(c)
                if len(cur_cell) > 4096:
                    return None
                idx += 1
        else:
            if closed_q:
                if c == ",":
                    cur_row.append("".join(cur_cell))
                    cur_cell = []
                    closed_q = False
                    at_start = True
                    idx += 1
                elif c == "\n":
                    cur_row.append("".join(cur_cell))
                    cur_cell = []
                    out.append(cur_row)
                    cur_row = []
                    closed_q = False
                    at_start = True
                    idx += 1
                elif c == "\r":
                    if idx + 1 < total and raw[idx + 1] == "\n":
                        cur_row.append("".join(cur_cell))
                        cur_cell = []
                        out.append(cur_row)
                        cur_row = []
                        closed_q = False
                        at_start = True
                        idx += 2
                    else:
                        return None
                else:
                    return None
            elif at_start and c == '"':
                quoted = True
                at_start = False
                idx += 1
            elif c == '"':
                return None
            elif c == ",":
                cur_row.append("".join(cur_cell))
                cur_cell = []
                at_start = True
                idx += 1
            elif c == "\n":
                if not cur_row and not cur_cell:
                    return None
                cur_row.append("".join(cur_cell))
                cur_cell = []
                out.append(cur_row)
                cur_row = []
                at_start = True
                idx += 1
            elif c == "\r":
                if idx + 1 < total and raw[idx + 1] == "\n":
                    if not cur_row and not cur_cell:
                        return None
                    cur_row.append("".join(cur_cell))
                    cur_cell = []
                    out.append(cur_row)
                    cur_row = []
                    at_start = True
                    idx += 2
                else:
                    return None
            else:
                cur_cell.append(c)
                if len(cur_cell) > 4096:
                    return None
                at_start = False
                idx += 1
        if len(out) > limit + 1:
            return None
    if quoted:
        return None
    if cur_row or cur_cell or closed_q:
        cur_row.append("".join(cur_cell))
        out.append(cur_row)
    if len(out) < 2 or len(out) > limit + 1 or tuple(out[0]) != hdr:
        return None
    body = out[1:]
    if any(len(r) != width for r in body):
        return None
    return body


def _v_reloc(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    net = _chk_int(p["target_net_cents"], 1, 10**11)
    f = _chk_int(p["fed_supp_bp"], 0, 9999)
    fi = _chk_int(p["fica_bp"], 0, 9999)
    st = _chk_int(p["state_bp"], 0, 9999)
    lr = p.get("local_bp", 0)
    loc = _chk_int(0 if lr is None else lr, 0, 9999)
    if None in (net, f, fi, st, loc):
        return _bad(tid, "bad_value")
    assert net is not None and f is not None and fi is not None and st is not None and loc is not None
    tbp = f + fi + st + loc
    if tbp > 9000:
        return _bad(tid, "bad_rates")
    g0 = _div_even(net * 10000, 10000 - tbp)
    rad = (30000 // (10000 - tbp)) + 4
    exact_hit = None
    over_hit = None
    for g in range(max(net, g0 - rad), g0 + rad + 1):
        tf = _div_even(g * f, 10000)
        ti = _div_even(g * fi, 10000)
        ts = _div_even(g * st, 10000)
        tl = _div_even(g * loc, 10000)
        tt = tf + ti + ts + tl
        na = g - tt
        if na == net:
            exact_hit = (g, tf, ti, ts, tl, tt, na)
            break
        if na > net and over_hit is None:
            over_hit = (g, tf, ti, ts, tl, tt, na)
    pick = exact_hit if exact_hit is not None else over_hit
    if pick is None:
        tf = _div_even(g0 * f, 10000)
        ti = _div_even(g0 * fi, 10000)
        ts = _div_even(g0 * st, 10000)
        tl = _div_even(g0 * loc, 10000)
        tt = tf + ti + ts + tl
        pick = (g0, tf, ti, ts, tl, tt, g0 - tt)
    g, tf, ti, ts, tl, tt, na = pick
    return {
        "task_id": tid, "status": "valid", "target_net_cents": net, "total_tax_bp": tbp,
        "gross_cents": g, "fed_tax_cents": tf, "fica_tax_cents": ti, "state_tax_cents": ts,
        "local_tax_cents": tl, "total_tax_cents": tt, "net_after_tax_cents": na,
        "exact_net_match": na == net, "net_residual_cents": na - net,
    }


def _v_pool(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    av = _chk_int(p["pool_available_shares"], 0, 10**12)
    rfr = p.get("reserve_floor_shares", 0)
    rf = _chk_int(0 if rfr is None else rfr, 0, 10**12)
    offs = p["pending_offers"]
    if None in (av, rf) or type(offs) is not list or not (1 <= len(offs) <= 50):
        return _bad(tid, "bad_value")
    assert av is not None and rf is not None
    seen: set[str] = set()
    tot = 0
    for o in offs:
        if type(o) is not dict or set(o.keys()) != {"offer_id", "shares"}:
            return _bad(tid, "bad_shape")
        oid = _chk_str(o["offer_id"])
        sh = _chk_int(o["shares"], 0, 10**12)
        if oid is None or oid in seen or sh is None:
            return _bad(tid, "bad_value")
        seen.add(oid)
        tot += sh
    rem = av - tot
    return {
        "task_id": tid, "status": "valid", "pool_available_shares": av,
        "offer_count": len(seen), "total_pending_shares": tot,
        "remaining_after_pending_shares": rem, "pool_sufficient": rem >= 0,
        "meets_reserve_floor": rem >= rf, "shortfall_shares": max(0, -rem),
    }


def _v_counter(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    cl = _chk_str(p["candidate_level"])
    cu = _chk_int(p["current_offer_cents"], 1, 10**11)
    cn = _chk_int(p["counteroffer_cents"], 1, 10**11)
    md = _chk_int(p["band_mid_cents"], 1, 10**11)
    if cl is None or None in (cu, cn, md):
        return _bad(tid, "bad_value")
    assert cu is not None and cn is not None and md is not None
    seen: set[str] = set()
    sals: list[int] = []
    if "peers_csv" in p:
        cr = _scan_csv(p["peers_csv"], ("emp_id", "level", "salary_cents"), 50)
        if cr is None:
            return _bad(tid, "bad_csv")
        for r in cr:
            e, lv, sa = _chk_str(r[0]), _chk_str(r[1]), _chk_csv_int(r[2], 1, 10**11)
            if e is None or e in seen or lv is None or sa is None:
                return _bad(tid, "bad_value")
            seen.add(e)
            if lv == cl:
                sals.append(sa)
    else:
        ps = p["peers"]
        if type(ps) is not list or not (1 <= len(ps) <= 50):
            return _bad(tid, "bad_value")
        for it in ps:
            if type(it) is not dict or set(it.keys()) != {"emp_id", "level", "salary_cents"}:
                return _bad(tid, "bad_shape")
            e, lv, sa = _chk_str(it["emp_id"]), _chk_str(it["level"]), _chk_int(it["salary_cents"], 1, 10**11)
            if e is None or e in seen or lv is None or sa is None:
                return _bad(tid, "bad_value")
            seen.add(e)
            if lv == cl:
                sals.append(sa)
    if not sals:
        return _miss(tid, ["same_level_peers"])
    c_bp = _div_even(cu * 10000, md)
    n_bp = _div_even(cn * 10000, md)
    pa = _div_even(sum(sals), len(sals))
    pm = max(sals)
    return {
        "task_id": tid, "status": "valid", "candidate_level": cl,
        "delta_vs_offer_cents": cn - cu, "current_compa_bp": c_bp,
        "counter_compa_bp": n_bp, "compa_shift_bp": n_bp - c_bp,
        "pct_above_mid_bp": _div_even((cn - md) * 10000, md),
        "peer_count": len(sals), "peer_avg_cents": pa, "peer_max_cents": pm,
        "delta_vs_peer_avg_cents": cn - pa, "delta_vs_peer_max_cents": cn - pm,
        "exceeds_peer_max": cn > pm,
    }


def _v_approval(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    sal = _chk_int(p["salary_cents"], 0, 10**11)
    bm = _chk_int(p["band_max_cents"], 1, 10**11)
    so = _chk_int(p["signon_cents"], 0, 10**11)
    st = _chk_int(p["signon_threshold_cents"], 0, 10**11)
    eq = _chk_int(p["equity_shares"], 0, 10**12)
    ec = _chk_int(p["equity_level_cap_shares"], 0, 10**12)
    if None in (sal, bm, so, st, eq, ec):
        return _bad(tid, "bad_value")
    assert sal is not None and bm is not None and so is not None and st is not None and eq is not None and ec is not None
    seen: set[tuple[str, str]] = set()
    ok_roles: set[str] = set()
    if "approvals_csv" in p:
        cr = _scan_csv(p["approvals_csv"], ("approver_role", "approval_id", "approved"), 50)
        if cr is None:
            return _bad(tid, "bad_csv")
        for r in cr:
            rl, aid, ap = _chk_str(r[0]), _chk_str(r[1]), _chk_csv_bool(r[2])
            if rl not in ROLES_ORDER or aid is None or ap is None or (rl, aid) in seen:
                return _bad(tid, "bad_value")
            seen.add((rl, aid))
            if ap:
                ok_roles.add(rl)
    else:
        aps = p["approvals"]
        if type(aps) is not list or len(aps) > 50:
            return _bad(tid, "bad_value")
        for a in aps:
            if type(a) is not dict or set(a.keys()) != {"approver_role", "approval_id", "approved"}:
                return _bad(tid, "bad_shape")
            rl, aid, ap = _chk_str(a["approver_role"]), _chk_str(a["approval_id"]), a["approved"]
            if rl not in ROLES_ORDER or aid is None or type(ap) is not bool or (rl, aid) in seen:
                return _bad(tid, "bad_value")
            seen.add((rl, aid))
            if ap:
                ok_roles.add(rl)
    req = []
    if sal > bm:
        req.append("vp")
    if so > st:
        req.append("cfo")
    if eq > ec:
        req.append("comp_committee")
    miss = [r for r in req if r not in ok_roles]
    return {
        "task_id": tid, "status": "valid",
        "required_roles": req,
        "approved_roles": [r for r in ROLES_ORDER if r in ok_roles],
        "missing_roles": miss,
        "ready_to_send": len(miss) == 0,
    }


def _v_409a(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    gd = _chk_date(p["grant_date"])
    pr = _chk_int(p["exercise_price_cents"], 1, 10**10)
    vs = p["valuations"]
    if gd is None or pr is None or type(vs) is not list or not (1 <= len(vs) <= 20):
        return _bad(tid, "bad_value")
    s_id: set[str] = set()
    s_ef: set[date] = set()
    recs: list[tuple[date, date, int, date | None, str]] = []
    for v in vs:
        if type(v) is not dict or set(v.keys()) != {"valuation_id", "effective_date", "expiration_date", "fmv_cents", "material_event_date"}:
            return _bad(tid, "bad_shape")
        vid = _chk_str(v["valuation_id"])
        ef = _chk_date(v["effective_date"])
        ex = _chk_date(v["expiration_date"])
        fmv = _chk_int(v["fmv_cents"], 1, 10**10)
        mr = v["material_event_date"]
        md = None if mr is None else _chk_date(mr)
        if vid is None or vid in s_id or ef is None or ex is None or fmv is None or ef > ex or ef in s_ef:
            return _bad(tid, "bad_value")
        if mr is not None and (md is None or md < ef):
            return _bad(tid, "bad_value")
        s_id.add(vid)
        s_ef.add(ef)
        recs.append((ef, ex, fmv, md, vid))
    el = [r for r in recs if r[0] <= gd]
    if not el:
        return _miss(tid, ["active_409a_valuation"])
    ef, ex, fmv, md, vid = max(el, key=lambda x: x[0])
    exp_f = gd > ex
    mat_f = md is not None and gd >= md
    vv = not exp_f and not mat_f
    sok = pr >= fmv
    return {
        "task_id": tid, "status": "valid", "active_valuation_id": vid, "active_fmv_cents": fmv,
        "expired": exp_f, "material_event_triggered": mat_f, "valuation_valid": vv,
        "strike_meets_fmv": sok, "strike_shortfall_cents": max(0, fmv - pr), "compliant": vv and sok,
    }


def _v_asc710(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    lbp = _chk_int(p["employer_load_bp"], 0, 5000)
    glr = p.get("gl_recorded_cents")
    glv = None if glr is None else _chk_int(glr, 0, 10**12)
    if lbp is None or (glr is not None and glv is None):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    its: list[tuple[str, int, int]] = []
    if "balances_csv" in p:
        cr = _scan_csv(p["balances_csv"], ("emp_id", "vested_hours_hundredths", "hourly_rate_cents"), 50)
        if cr is None:
            return _bad(tid, "bad_csv")
        for r in cr:
            e, h, rt = _chk_str(r[0]), _chk_csv_int(r[1], 0, 10**7), _chk_csv_int(r[2], 1, 10**9)
            if e is None or e in seen or None in (h, rt):
                return _bad(tid, "bad_value")
            assert h is not None and rt is not None
            seen.add(e)
            its.append((e, h, rt))
    else:
        bs = p["balances"]
        if type(bs) is not list or not (1 <= len(bs) <= 50):
            return _bad(tid, "bad_value")
        for b in bs:
            if type(b) is not dict or set(b.keys()) != {"emp_id", "vested_hours_hundredths", "hourly_rate_cents"}:
                return _bad(tid, "bad_shape")
            e, h, rt = _chk_str(b["emp_id"]), _chk_int(b["vested_hours_hundredths"], 0, 10**7), _chk_int(b["hourly_rate_cents"], 1, 10**9)
            if e is None or e in seen or None in (h, rt):
                return _bad(tid, "bad_value")
            assert h is not None and rt is not None
            seen.add(e)
            its.append((e, h, rt))
    rows = []
    tb = tl = tt = 0
    for e, h, rt in sorted(its):
        b_c = _div_even(h * rt, 100)
        l_c = _div_even(b_c * lbp, 10000)
        t_c = b_c + l_c
        tb += b_c
        tl += l_c
        tt += t_c
        rows.append({"emp_id": e, "base_liability_cents": b_c, "load_cents": l_c, "total_liability_cents": t_c})
    var = (tt - glv) if glv is not None else None
    return {
        "task_id": tid, "status": "valid", "employee_count": len(rows),
        "total_base_cents": tb, "total_load_cents": tl, "total_accrual_cents": tt,
        "gl_variance_cents": var, "tied_out": (var == 0) if var is not None else None,
        "employees": rows,
    }


def _v_eap(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    rt = _chk_int(p["pepm_rate_cents"], 1, 10**8)
    ms = p["months"]
    if rt is None or type(ms) is not list or not (1 <= len(ms) <= 24):
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    its: list[tuple[str, int, int, int]] = []
    for m in ms:
        if type(m) is not dict or set(m.keys()) != {"month", "active_headcount", "billed_seats", "billed_amount_cents"}:
            return _bad(tid, "bad_shape")
        ym = _chk_ym(m["month"])
        hc = _chk_int(m["active_headcount"], 0, 10**7)
        bs = _chk_int(m["billed_seats"], 0, 10**7)
        ba = _chk_int(m["billed_amount_cents"], 0, 10**12)
        if ym is None or ym in seen or None in (hc, bs, ba):
            return _bad(tid, "bad_value")
        assert hc is not None and bs is not None and ba is not None
        seen.add(ym)
        its.append((ym, hc, bs, ba))
    rows = []
    te = tb = 0
    ovm = []
    for ym, hc, bs, ba in sorted(its):
        ex = hc * rt
        sv = bs - hc
        av = ba - ex
        ov = av > 0 or sv > 0
        if ov:
            ovm.append(ym)
        te += ex
        tb += ba
        rows.append({"month": ym, "expected_amount_cents": ex, "billed_amount_cents": ba, "seat_variance": sv, "amount_variance_cents": av, "overbilled": ov})
    return {
        "task_id": tid, "status": "valid", "total_expected_cents": te, "total_billed_cents": tb,
        "total_variance_cents": tb - te, "overbilled_months": ovm, "zero_overbilling": len(ovm) == 0, "months": rows,
    }


def _v_topheavy(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    mcr = p.get("min_contrib_bp", 300)
    mcbp = _chk_int(300 if mcr is None else mcr, 0, 1000)
    if mcbp is None:
        return _bad(tid, "bad_value")
    seen: set[str] = set()
    its: list[tuple[str, bool, int, int]] = []
    if "balances_csv" in p:
        cr = _scan_csv(p["balances_csv"], ("emp_id", "is_key", "balance_cents", "eligible_comp_cents"), 50)
        if cr is None:
            return _bad(tid, "bad_csv")
        for r in cr:
            e, ik, bl, cp = _chk_str(r[0]), _chk_csv_bool(r[1]), _chk_csv_int(r[2], 0, 10**12), _chk_csv_int(r[3], 0, 10**12)
            if e is None or e in seen or ik is None or None in (bl, cp):
                return _bad(tid, "bad_value")
            assert bl is not None and cp is not None
            seen.add(e)
            its.append((e, ik, bl, cp))
    else:
        bs = p["balances"]
        if type(bs) is not list or not (1 <= len(bs) <= 50):
            return _bad(tid, "bad_value")
        for b in bs:
            if type(b) is not dict or set(b.keys()) != {"emp_id", "is_key", "balance_cents", "eligible_comp_cents"}:
                return _bad(tid, "bad_shape")
            e, ik, bl, cp = _chk_str(b["emp_id"]), b["is_key"], _chk_int(b["balance_cents"], 0, 10**12), _chk_int(b["eligible_comp_cents"], 0, 10**12)
            if e is None or e in seen or type(ik) is not bool or None in (bl, cp):
                return _bad(tid, "bad_value")
            assert bl is not None and cp is not None
            seen.add(e)
            its.append((e, ik, bl, cp))
    tb = sum(x[2] for x in its)
    if tb == 0:
        return _miss(tid, ["positive_plan_balances"])
    kb = sum(x[2] for x in its if x[1])
    th = kb * 100 > tb * 60
    nk = []
    tm = 0
    for e, ik, _bl, cp in sorted(its):
        if not ik:
            mc = _div_even(cp * mcbp, 10000) if th else 0
            tm += mc
            nk.append({"emp_id": e, "min_contrib_cents": mc})
    return {
        "task_id": tid, "status": "valid", "key_balance_cents": kb, "total_balance_cents": tb,
        "key_share_bp": _div_even(kb * 10000, tb), "is_top_heavy": th,
        "non_key_count": len(nk), "total_min_contrib_cents": tm, "non_key_minimums": nk,
    }


def _v_spot(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    bd = _chk_int(p["dept_budget_cents"], 0, 10**12)
    ec = _chk_int(p["per_emp_quarter_cap_cents"], 1, 10**11)
    gb = _chk_int(p["tax_grossup_bp"], 0, 5000)
    ns = p["nominations"]
    if None in (bd, ec, gb) or type(ns) is not list or not (1 <= len(ns) <= 50):
        return _bad(tid, "bad_value")
    assert bd is not None and ec is not None and gb is not None
    sn: set[str] = set()
    ep: dict[str, int] = {}
    eb: dict[str, int] = {}
    tn = tg = 0
    for nm in ns:
        if type(nm) is not dict or set(nm.keys()) != {"nom_id", "emp_id", "prior_quarter_awards_cents", "award_net_cents"}:
            return _bad(tid, "bad_shape")
        ni, ei = _chk_str(nm["nom_id"]), _chk_str(nm["emp_id"])
        pr, nt = _chk_int(nm["prior_quarter_awards_cents"], 0, 10**11), _chk_int(nm["award_net_cents"], 1, 10**11)
        if ni is None or ni in sn or ei is None or None in (pr, nt):
            return _bad(tid, "bad_value")
        assert pr is not None and nt is not None
        if ei in ep and ep[ei] != pr:
            return _bad(tid, "bad_value")
        sn.add(ni)
        ep[ei] = pr
        eb[ei] = eb.get(ei, 0) + nt
        gr = nt if gb == 0 else _div_even(nt * 10000, 10000 - gb)
        tn += nt
        tg += gr
    br = sorted(e for e in eb if ep[e] + eb[e] > ec)
    wb = tg <= bd
    return {
        "task_id": tid, "status": "valid", "nomination_count": len(sn),
        "total_net_cents": tn, "total_gross_cents": tg, "budget_variance_cents": bd - tg,
        "within_budget": wb, "emp_cap_breaches": br, "compliant": wb and len(br) == 0,
    }


def _v_comm(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    cr = _chk_int(p["commission_rate_bp"], 0, 5000)
    if cr is None:
        return _bad(tid, "bad_value")
    seen: set[tuple[str, str, str]] = set()
    lns: list[tuple[str, int, str, str, int]] = []
    if "deals_csv" in p:
        rows = _scan_csv(p["deals_csv"], ("deal_id", "acv_cents", "rep_id", "role", "split_bp"), 50)
        if rows is None:
            return _bad(tid, "bad_csv")
        for r in rows:
            di, acv, ri, rl, sb = _chk_str(r[0]), _chk_csv_int(r[1], 1, 10**12), _chk_str(r[2]), _chk_str(r[3]), _chk_csv_int(r[4], 1, 10000)
            if di is None or acv is None or ri is None or rl not in ("primary", "overlay") or sb is None or (di, ri, rl) in seen:
                return _bad(tid, "bad_value")
            seen.add((di, ri, rl))
            lns.append((di, acv, ri, rl, sb))
    else:
        ds = p["deals"]
        if type(ds) is not list or not (1 <= len(ds) <= 50):
            return _bad(tid, "bad_value")
        for dl in ds:
            if type(dl) is not dict or set(dl.keys()) != {"deal_id", "acv_cents", "rep_id", "role", "split_bp"}:
                return _bad(tid, "bad_shape")
            di, acv, ri, rl, sb = _chk_str(dl["deal_id"]), _chk_int(dl["acv_cents"], 1, 10**12), _chk_str(dl["rep_id"]), _chk_str(dl["role"]), _chk_int(dl["split_bp"], 1, 10000)
            if di is None or acv is None or ri is None or rl not in ("primary", "overlay") or sb is None or (di, ri, rl) in seen:
                return _bad(tid, "bad_value")
            seen.add((di, ri, rl))
            lns.append((di, acv, ri, rl, sb))
    da: dict[str, int] = {}
    dp: dict[str, int] = {}
    ra: dict[str, list[int]] = {}
    for di, acv, ri, rl, sb in lns:
        if di in da and da[di] != acv:
            return _bad(tid, "bad_value")
        da[di] = acv
        if rl == "primary":
            dp[di] = dp.get(di, 0) + sb
        qc = _div_even(acv * sb, 10000)
        cm = _div_even(qc * cr, 10000)
        ag = ra.setdefault(ri, [0, 0, 0])
        ag[0 if rl == "primary" else 1] += qc
        ag[2] += cm
    inv_d = sorted(di for di in da if dp.get(di, 0) != 10000)
    reps = [{"rep_id": k, "primary_quota_credit_cents": v[0], "overlay_quota_credit_cents": v[1], "total_commission_cents": v[2]} for k, v in sorted(ra.items())]
    return {
        "task_id": tid, "status": "valid", "total_deal_acv_cents": sum(da.values()),
        "total_commission_cents": sum(r["total_commission_cents"] for r in reps),
        "all_splits_valid": len(inv_d) == 0, "invalid_split_deals": inv_d, "reps": reps,
    }


def _v_bonus(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ym = _chk_int(p["ytd_months_elapsed"], 1, 12)
    at = _chk_int(p["forecast_attainment_bp"], 0, 30000)
    pr = _chk_int(p["prior_gl_accrual_cents"], 0, 10**13)
    es = p["employees"]
    if None in (ym, at, pr) or type(es) is not list or not (1 <= len(es) <= 50):
        return _bad(tid, "bad_value")
    assert ym is not None and at is not None and pr is not None
    seen: set[str] = set()
    its: list[tuple[str, int, int, int]] = []
    for e in es:
        if type(e) is not dict or set(e.keys()) != {"emp_id", "annual_salary_cents", "target_bonus_bp", "eligible_months_ytd"}:
            return _bad(tid, "bad_shape")
        ei = _chk_str(e["emp_id"])
        sa = _chk_int(e["annual_salary_cents"], 1, 10**11)
        tb = _chk_int(e["target_bonus_bp"], 0, 10000)
        em = _chk_int(e["eligible_months_ytd"], 0, ym)
        if ei is None or ei in seen or None in (sa, tb, em):
            return _bad(tid, "bad_value")
        assert sa is not None and tb is not None and em is not None
        seen.add(ei)
        its.append((ei, sa, tb, em))
    rows = []
    ty = 0
    for ei, sa, tb, em in sorted(its):
        ac = _div_even(sa * tb * at * em, 1200000000)
        ty += ac
        rows.append({"emp_id": ei, "ytd_accrual_cents": ac})
    return {
        "task_id": tid, "status": "valid", "employee_count": len(rows),
        "total_ytd_accrual_cents": ty, "prior_gl_accrual_cents": pr,
        "monthly_gl_entry_cents": ty - pr, "employees": rows,
    }


def _v_burden(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    seen: set[str] = set()
    its: list[tuple[str, int, int, int, int, int, int]] = []
    if "rates_csv" in p:
        rows = _scan_csv(p["rates_csv"], ("dept", "base_wage_cents", "fica_bp", "futa_suta_bp", "wc_bp", "match_401k_bp", "health_cents"), 50)
        if rows is None:
            return _bad(tid, "bad_csv")
        for r in rows:
            dp = _chk_str(r[0])
            bw, fi, fu, wc, m4, hl = _chk_csv_int(r[1], 1, 10**12), _chk_csv_int(r[2], 0, 5000), _chk_csv_int(r[3], 0, 5000), _chk_csv_int(r[4], 0, 5000), _chk_csv_int(r[5], 0, 5000), _chk_csv_int(r[6], 0, 10**11)
            if dp is None or dp in seen or None in (bw, fi, fu, wc, m4, hl):
                return _bad(tid, "bad_value")
            assert bw is not None and fi is not None and fu is not None and wc is not None and m4 is not None and hl is not None
            seen.add(dp)
            its.append((dp, bw, fi, fu, wc, m4, hl))
    else:
        rs = p["rates"]
        if type(rs) is not list or not (1 <= len(rs) <= 50):
            return _bad(tid, "bad_value")
        for r in rs:
            if type(r) is not dict or set(r.keys()) != {"dept", "base_wage_cents", "fica_bp", "futa_suta_bp", "wc_bp", "match_401k_bp", "health_cents"}:
                return _bad(tid, "bad_shape")
            dp = _chk_str(r["dept"])
            bw, fi, fu, wc, m4, hl = _chk_int(r["base_wage_cents"], 1, 10**12), _chk_int(r["fica_bp"], 0, 5000), _chk_int(r["futa_suta_bp"], 0, 5000), _chk_int(r["wc_bp"], 0, 5000), _chk_int(r["match_401k_bp"], 0, 5000), _chk_int(r["health_cents"], 0, 10**11)
            if dp is None or dp in seen or None in (bw, fi, fu, wc, m4, hl):
                return _bad(tid, "bad_value")
            assert bw is not None and fi is not None and fu is not None and wc is not None and m4 is not None and hl is not None
            seen.add(dp)
            its.append((dp, bw, fi, fu, wc, m4, hl))
    rows = []
    tbw = tbd = 0
    for dp, bw, fi, fu, wc, m4, hl in sorted(its):
        bd = _div_even(bw * fi, 10000) + _div_even(bw * fu, 10000) + _div_even(bw * wc, 10000) + _div_even(bw * m4, 10000) + hl
        bp = _div_even(bd * 10000, bw)
        tbw += bw
        tbd += bd
        rows.append({"dept": dp, "base_wage_cents": bw, "total_burden_cents": bd, "fully_burdened_cents": bw + bd, "burden_rate_bp": bp, "multiplier_bp": 10000 + bp})
    return {
        "task_id": tid, "status": "valid", "total_base_wage_cents": tbw, "total_burden_cents": tbd,
        "total_fully_burdened_cents": tbw + tbd, "blended_burden_rate_bp": _div_even(tbd * 10000, tbw), "departments": rows,
    }


def _v_tender(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    pr = _chk_int(p["offer_price_cents"], 1, 10**9)
    cb = _chk_int(p["max_vested_cap_bp"], 1, 10000)
    wb = _chk_int(p["withholding_bp"], 0, 6000)
    hs = p["holders"]
    if None in (pr, cb, wb) or type(hs) is not list or not (1 <= len(hs) <= 50):
        return _bad(tid, "bad_value")
    assert pr is not None and cb is not None and wb is not None
    seen: set[str] = set()
    its: list[tuple[str, int, int]] = []
    for h in hs:
        if type(h) is not dict or set(h.keys()) != {"emp_id", "vested_shares", "requested_shares"}:
            return _bad(tid, "bad_shape")
        ei, vs, rs = _chk_str(h["emp_id"]), _chk_int(h["vested_shares"], 0, 10**10), _chk_int(h["requested_shares"], 0, 10**10)
        if ei is None or ei in seen or None in (vs, rs):
            return _bad(tid, "bad_value")
        assert vs is not None and rs is not None
        seen.add(ei)
        its.append((ei, vs, rs))
    rows = []
    ts = tg = tw = tn = 0
    cids = []
    for ei, vs, rs in sorted(its):
        cs = (vs * cb) // 10000
        el = min(rs, cs)
        cf = rs > cs
        if cf:
            cids.append(ei)
        gr = el * pr
        wh = _div_even(gr * wb, 10000)
        nw = gr - wh
        ts += el
        tg += gr
        tw += wh
        tn += nw
        rows.append({"emp_id": ei, "cap_shares": cs, "eligible_shares": el, "capped": cf, "gross_proceeds_cents": gr, "tax_withheld_cents": wh, "net_wire_cents": nw})
    return {
        "task_id": tid, "status": "valid", "total_eligible_shares": ts, "total_gross_proceeds_cents": tg,
        "total_tax_withheld_cents": tw, "total_net_wire_cents": tn, "capped_emp_ids": cids, "holders": rows,
    }


def _v_sow(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    nte = _chk_int(p["nte_ceiling_cents"], 1, 10**12)
    ms = p["milestones"]
    ivs = p["invoices"]
    if nte is None or type(ms) is not list or not (1 <= len(ms) <= 50) or type(ivs) is not list or not (1 <= len(ivs) <= 50):
        return _bad(tid, "bad_value")
    mm: dict[str, tuple[int, bool]] = {}
    for m in ms:
        if type(m) is not dict or set(m.keys()) != {"milestone_id", "contract_cents", "signed_off"}:
            return _bad(tid, "bad_shape")
        mi, cc, so = _chk_str(m["milestone_id"]), _chk_int(m["contract_cents"], 1, 10**12), m["signed_off"]
        if mi is None or mi in mm or cc is None or type(so) is not bool:
            return _bad(tid, "bad_value")
        mm[mi] = (cc, so)
    si: set[str] = set()
    pi: list[tuple[str, str, int]] = []
    bm: dict[str, int] = {}
    for iv in ivs:
        if type(iv) is not dict or set(iv.keys()) != {"invoice_id", "milestone_id", "billed_cents"}:
            return _bad(tid, "bad_shape")
        ii, mi, bc = _chk_str(iv["invoice_id"]), _chk_str(iv["milestone_id"]), _chk_int(iv["billed_cents"], 1, 10**12)
        if ii is None or ii in si or mi is None or bc is None:
            return _bad(tid, "bad_value")
        si.add(ii)
        pi.append((ii, mi, bc))
        bm[mi] = bm.get(mi, 0) + bc
    tot = sum(x[2] for x in pi)
    blk = []
    rows = []
    for ii, mi, bc in sorted(pi):
        if mi not in mm:
            disp = "unknown_milestone"
        else:
            cc, so = mm[mi]
            if not so:
                disp = "unsigned_milestone"
            elif bm[mi] > cc:
                disp = "over_milestone_cap"
            else:
                disp = "approved"
        if disp != "approved":
            blk.append(ii)
        rows.append({"invoice_id": ii, "milestone_id": mi, "billed_cents": bc, "disposition": disp})
    wn = tot <= nte
    return {
        "task_id": tid, "status": "valid", "total_invoiced_cents": tot, "nte_remaining_cents": nte - tot,
        "within_nte": wn, "blocked_invoice_ids": blk, "all_compliant": wn and len(blk) == 0, "invoices": rows,
    }


def _v_rd(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    es = p["engineers"]
    if type(es) is not list or not (1 <= len(es) <= 50):
        return _bad(tid, "bad_value")
    se: set[str] = set()
    its: list[tuple[str, int, int, int]] = []
    for e in es:
        if type(e) is not dict or set(e.keys()) != {"emp_id", "w2_box1_cents", "allocations"}:
            return _bad(tid, "bad_shape")
        ei, w2, al = _chk_str(e["emp_id"]), _chk_int(e["w2_box1_cents"], 0, 10**11), e["allocations"]
        if ei is None or ei in se or w2 is None or type(al) is not list or not (1 <= len(al) <= 20):
            return _bad(tid, "bad_value")
        sp: set[str] = set()
        tb = qb = 0
        for a in al:
            if type(a) is not dict or set(a.keys()) != {"project_id", "pct_bp", "qualified_us_rd"}:
                return _bad(tid, "bad_shape")
            pi, pb, qr = _chk_str(a["project_id"]), _chk_int(a["pct_bp"], 0, 10000), a["qualified_us_rd"]
            if pi is None or pi in sp or pb is None or type(qr) is not bool:
                return _bad(tid, "bad_value")
            sp.add(pi)
            tb += pb
            if qr:
                qb += pb
        se.add(ei)
        its.append((ei, w2, tb, qb))
    rows = []
    ov = []
    tw = tq = 0
    for ei, w2, tb, qb in sorted(its):
        o = tb > 10000
        if o:
            ov.append(ei)
        qre = 0 if o else _div_even(w2 * qb, 10000)
        tw += w2
        tq += qre
        rows.append({"emp_id": ei, "total_alloc_bp": tb, "qualified_bp": qb, "over_100_pct": o, "qre_wage_cents": qre})
    return {
        "task_id": tid, "status": "valid", "total_w2_cents": tw, "total_qre_wage_cents": tq,
        "over_allocated_emp_ids": ov, "all_allocations_valid": len(ov) == 0, "engineers": rows,
    }


VERIFIERS = {
    "hr-offer-relocation-grossup": _v_reloc,
    "hr-offer-equity-pool-headroom": _v_pool,
    "hr-offer-counteroffer-roi-calc": _v_counter,
    "hr-offer-approval-chain-gate": _v_approval,
    "hr-offer-409a-strike-validity": _v_409a,
    "hr-pto-asc710-accrual-liability": _v_asc710,
    "hr-ben-eap-utilization-bill": _v_eap,
    "hr-ben-401k-top-heavy-60pct": _v_topheavy,
    "hr-comp-spot-award-budget-cap": _v_spot,
    "hr-comp-commission-split-cred": _v_comm,
    "hr-biz-bonus-accrual-monthly-gl": _v_bonus,
    "hr-biz-labor-burden-rate-build": _v_burden,
    "hr-biz-employee-equity-tender": _v_tender,
    "hr-biz-contingent-sow-milestone": _v_sow,
    "hr-biz-rd-tax-credit-wage-split": _v_rd,
}


def _compute_expected_json(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    p = doc[rk]
    if p is None:
        return tid, _miss(tid, list(REQ_BY_TASK[tid]))
    if type(p) is not dict:
        return tid, _bad(tid, "bad_shape")
    ks = set(p.keys())

    if tid == "hr-offer-relocation-grossup":
        if not ks.issubset({"target_net_cents", "fed_supp_bp", "fica_bp", "state_bp", "local_bp"}):
            return tid, _bad(tid, "bad_shape")
        ms = [k for k in ("target_net_cents", "fed_supp_bp", "fica_bp", "state_bp") if k not in p or p[k] is None]
        return (tid, _miss(tid, ms)) if ms else (tid, VERIFIERS[tid](tid, p))

    if tid == "hr-offer-equity-pool-headroom":
        if not ks.issubset({"pool_available_shares", "pending_offers", "reserve_floor_shares"}):
            return tid, _bad(tid, "bad_shape")
        ms = [k for k in ("pool_available_shares", "pending_offers") if k not in p or p[k] is None]
        return (tid, _miss(tid, ms)) if ms else (tid, VERIFIERS[tid](tid, p))

    if tid == "hr-offer-counteroffer-roi-calc":
        if not ks.issubset({"candidate_level", "current_offer_cents", "counteroffer_cents", "band_mid_cents", "peers", "peers_csv"}) or ("peers" in p and "peers_csv" in p):
            return tid, _bad(tid, "bad_shape")
        ms = [k for k in ("candidate_level", "current_offer_cents", "counteroffer_cents", "band_mid_cents") if k not in p or p[k] is None]
        if "peers_csv" in p:
            if p["peers_csv"] is None:
                ms.append("peers_csv")
        elif "peers" not in p or p["peers"] is None:
            ms.append("peers")
        return (tid, _miss(tid, ms)) if ms else (tid, VERIFIERS[tid](tid, p))

    if tid == "hr-offer-approval-chain-gate":
        al = {"salary_cents", "band_max_cents", "signon_cents", "signon_threshold_cents", "equity_shares", "equity_level_cap_shares", "approvals", "approvals_csv"}
        if not ks.issubset(al) or ("approvals" in p and "approvals_csv" in p):
            return tid, _bad(tid, "bad_shape")
        ms = [k for k in ("salary_cents", "band_max_cents", "signon_cents", "signon_threshold_cents", "equity_shares", "equity_level_cap_shares") if k not in p or p[k] is None]
        if "approvals_csv" in p:
            if p["approvals_csv"] is None:
                ms.append("approvals_csv")
        elif "approvals" not in p or p["approvals"] is None:
            ms.append("approvals")
        return (tid, _miss(tid, ms)) if ms else (tid, VERIFIERS[tid](tid, p))

    if tid == "hr-pto-asc710-accrual-liability":
        if not ks.issubset({"employer_load_bp", "gl_recorded_cents", "balances", "balances_csv"}) or ("balances" in p and "balances_csv" in p):
            return tid, _bad(tid, "bad_shape")
        ms = [k for k in ("employer_load_bp",) if k not in p or p[k] is None]
        if "balances_csv" in p:
            if p["balances_csv"] is None:
                ms.append("balances_csv")
        elif "balances" not in p or p["balances"] is None:
            ms.append("balances")
        return (tid, _miss(tid, ms)) if ms else (tid, VERIFIERS[tid](tid, p))

    if tid == "hr-ben-401k-top-heavy-60pct":
        if not ks.issubset({"min_contrib_bp", "balances", "balances_csv"}) or ("balances" in p and "balances_csv" in p):
            return tid, _bad(tid, "bad_shape")
        if "balances_csv" in p:
            return (tid, _miss(tid, ["balances_csv"])) if p["balances_csv"] is None else (tid, VERIFIERS[tid](tid, p))
        if "balances" not in p or p["balances"] is None:
            return tid, _miss(tid, ["balances"])
        return tid, VERIFIERS[tid](tid, p)

    if tid == "hr-comp-commission-split-cred":
        if not ks.issubset({"commission_rate_bp", "deals", "deals_csv"}) or ("deals" in p and "deals_csv" in p):
            return tid, _bad(tid, "bad_shape")
        ms = [k for k in ("commission_rate_bp",) if k not in p or p[k] is None]
        if "deals_csv" in p:
            if p["deals_csv"] is None:
                ms.append("deals_csv")
        elif "deals" not in p or p["deals"] is None:
            ms.append("deals")
        return (tid, _miss(tid, ms)) if ms else (tid, VERIFIERS[tid](tid, p))

    if tid == "hr-biz-labor-burden-rate-build":
        if not ks.issubset({"rates", "rates_csv"}) or ("rates" in p and "rates_csv" in p):
            return tid, _bad(tid, "bad_shape")
        if "rates_csv" in p:
            return (tid, _miss(tid, ["rates_csv"])) if p["rates_csv"] is None else (tid, VERIFIERS[tid](tid, p))
        if "rates" not in p or p["rates"] is None:
            return tid, _miss(tid, ["rates"])
        return tid, VERIFIERS[tid](tid, p)

    req = REQ_BY_TASK[tid]
    if not ks.issubset(set(req)):
        return tid, _bad(tid, "bad_shape")
    ms = [k for k in req if k not in p or p[k] is None]
    return (tid, _miss(tid, ms)) if ms else (tid, VERIFIERS[tid](tid, p))



TITLE_TO_TASK: dict[str, str] = {
  "401(k) year-end account balances CSV to Key-Employee >60% top-heavy QA": "hr-ben-401k-top-heavy-60pct",
  "Active headcount snapshots + PEPM EAP/wellness vendor bill to variance QA": "hr-ben-eap-utilization-bill",
  "Active bonus-eligible roster + KPI attainment % to monthly GL accrual": "hr-biz-bonus-accrual-monthly-gl",
  "Fixed-fee contractor SOW deliverables + invoices to acceptance & spend": "hr-biz-contingent-sow-milestone",
  "Vested employee equity holdings + tender-offer % cap to sellable shares": "hr-biz-employee-equity-tender",
  "Payroll tax, WC, 401k match & health rates CSV to fully-burdened rate": "hr-biz-labor-burden-rate-build",
  "Engineering/science payroll W-2 Box 1 + Jira/project % to IRC §41 R&D": "hr-biz-rd-tax-credit-wage-split",
  "Co-sold enterprise deals CSV + split-credit rules to exact rep payout": "hr-comp-commission-split-cred",
  "Quarterly peer/manager spot-bonus nominations to budget & cap audit": "hr-comp-spot-award-budget-cap",
  "Proposed option grant date + 409A valuation log to strike-price audit": "hr-offer-409a-strike-validity",
  "Offer comp vs band midpoint + approval log CSV to CFO/VP sign-off gate": "hr-offer-approval-chain-gate",
  "Counteroffer request + internal peer comp CSV to compression & delta math": "hr-offer-counteroffer-roi-calc",
  "Cap table option pool balance + pending offers JSON to pool depletion QA": "hr-offer-equity-pool-headroom",
  "Relocation net benefit + marginal tax rates to tax-assisted gross-up JSON": "hr-offer-relocation-grossup",
  "Year-end employee PTO balance + wage CSV to ASC 710 balance-sheet tie": "hr-pto-asc710-accrual-liability"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    task_to_key = {v: k for k, v in KEY_TO_TASK.items()}
    rk = task_to_key.get(tid, tid)
    return _compute_expected_json(json.dumps({rk: payload}, separators=(',', ':'), ensure_ascii=False))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Emit ONLY the explicit memo bullets verbatim and never invent extra null keys from the title line."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include EVERY explicit memo bullet literally, even unusual or double-underscore keys."]
        return ["FIX: payload disagrees with memo bullets. Keep every bracketed list as a JSON array, keep every quoted value as a single JSON string verbatim without unquoting or splitting, and keep unquoted numbers/booleans exact."]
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
    ap = argparse.ArgumentParser(description="Verify hr-offer-relocation-grossup output")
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
