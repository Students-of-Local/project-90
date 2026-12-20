#!/usr/bin/env python3
"""Deterministic renderer for hr-offer-relocation-grossup (15 business-ops HR arithmetic tasks)."""

from __future__ import annotations

import argparse
from datetime import date
from fractions import Fraction
import json
from pathlib import Path
import sys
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

REQ_FIELDS: dict[str, tuple[str, ...]] = {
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

APPROVER_ROLES = ("vp", "cfo", "comp_committee")


def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"duplicate key: {k}")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(f"non-standard constant: {tok}")


def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dup_pairs, parse_constant=_no_const)


def _inv(tid: str, code: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": code}


def _need(tid: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}


def _ascii_digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)


def _int_in(v: Any, lo: int, hi: int) -> int | None:
    if type(v) is not int:
        return None
    return v if lo <= v <= hi else None


def _str_id(v: Any, max_len: int = 80) -> str | None:
    if type(v) is not str:
        return None
    s = v.strip()
    if not s or len(s) > max_len or s != v:
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in s):
        return None
    return s


def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    ys, ms, ds = v[0:4], v[5:7], v[8:10]
    if not (_ascii_digits(ys) and _ascii_digits(ms) and _ascii_digits(ds)):
        return None
    y, m, d = int(ys), int(ms), int(ds)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _parse_ym(v: Any) -> str | None:
    if type(v) is not str or len(v) != 7 or v[4] != "-":
        return None
    ys, ms = v[0:4], v[5:7]
    if not (_ascii_digits(ys) and _ascii_digits(ms)):
        return None
    y, m = int(ys), int(ms)
    if not (1900 <= y <= 2100 and 1 <= m <= 12):
        return None
    return v


def _round_even(f: Fraction) -> int:
    n, d = f.numerator, f.denominator
    neg = n < 0
    an = -n if neg else n
    q, r = divmod(an, d)
    two_r = r * 2
    if two_r > d or (two_r == d and (q & 1) == 1):
        q += 1
    return -q if neg else q


def _div_he(num: int, den: int) -> int:
    return _round_even(Fraction(num, den))


def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg = False
    body = cell
    if cell[0] == "-":
        if lo >= 0 or len(cell) == 1:
            return None
        neg = True
        body = cell[1:]
    if not _ascii_digits(body):
        return None
    sig = body.lstrip("0") or "0"
    max_sig_len = max(len(str(abs(lo))), len(str(abs(hi))))
    if len(sig) > max_sig_len:
        return None
    val = int(sig)
    if neg:
        val = -val
    return val if lo <= val <= hi else None


def _csv_bool(cell: str) -> bool | None:
    if cell == "true":
        return True
    if cell == "false":
        return False
    return None


def _parse_strict_csv(raw: Any, header: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = False
    field_start = True
    just_closed_q = False
    i = 0
    n = len(raw)
    ncols = len(header)
    while i < n:
        ch = raw[i]
        if in_q:
            if ch == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"')
                    if len(buf) > 4096:
                        return None
                    i += 2
                else:
                    in_q = False
                    just_closed_q = True
                    i += 1
            else:
                buf.append(ch)
                if len(buf) > 4096:
                    return None
                i += 1
        else:
            if just_closed_q:
                if ch == ",":
                    row.append("".join(buf))
                    buf = []
                    just_closed_q = False
                    field_start = True
                    i += 1
                elif ch == "\n":
                    row.append("".join(buf))
                    buf = []
                    rows.append(row)
                    row = []
                    just_closed_q = False
                    field_start = True
                    i += 1
                elif ch == "\r":
                    if i + 1 < n and raw[i + 1] == "\n":
                        row.append("".join(buf))
                        buf = []
                        rows.append(row)
                        row = []
                        just_closed_q = False
                        field_start = True
                        i += 2
                    else:
                        return None
                else:
                    return None
            elif field_start and ch == '"':
                in_q = True
                field_start = False
                i += 1
            elif ch == '"':
                return None
            elif ch == ",":
                row.append("".join(buf))
                buf = []
                field_start = True
                i += 1
            elif ch == "\n":
                if not row and not buf:
                    return None
                row.append("".join(buf))
                buf = []
                rows.append(row)
                row = []
                field_start = True
                i += 1
            elif ch == "\r":
                if i + 1 < n and raw[i + 1] == "\n":
                    if not row and not buf:
                        return None
                    row.append("".join(buf))
                    buf = []
                    rows.append(row)
                    row = []
                    field_start = True
                    i += 2
                else:
                    return None
            else:
                buf.append(ch)
                if len(buf) > 4096:
                    return None
                field_start = False
                i += 1
        if len(rows) > max_rows + 1:
            return None
    if in_q:
        return None
    if row or buf or just_closed_q:
        row.append("".join(buf))
        rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1:
        return None
    if tuple(rows[0]) != header:
        return None
    data = rows[1:]
    for r in data:
        if len(r) != ncols:
            return None
    return data


def _check_missing(tid: str, payload: Any) -> dict[str, Any] | None:
    if payload is None:
        return _need(tid, list(REQ_FIELDS[tid]))
    if type(payload) is not dict:
        return _inv(tid, "bad_shape")
    ks = set(payload.keys())

    if tid == "hr-offer-relocation-grossup":
        if not ks.issubset({"target_net_cents", "fed_supp_bp", "fica_bp", "state_bp", "local_bp"}):
            return _inv(tid, "bad_shape")
        miss = [k for k in ("target_net_cents", "fed_supp_bp", "fica_bp", "state_bp") if k not in payload or payload[k] is None]
        return _need(tid, miss) if miss else None

    if tid == "hr-offer-equity-pool-headroom":
        if not ks.issubset({"pool_available_shares", "pending_offers", "reserve_floor_shares"}):
            return _inv(tid, "bad_shape")
        miss = [k for k in ("pool_available_shares", "pending_offers") if k not in payload or payload[k] is None]
        return _need(tid, miss) if miss else None

    if tid == "hr-offer-counteroffer-roi-calc":
        if not ks.issubset({"candidate_level", "current_offer_cents", "counteroffer_cents", "band_mid_cents", "peers", "peers_csv"}):
            return _inv(tid, "bad_shape")
        if "peers" in payload and "peers_csv" in payload:
            return _inv(tid, "bad_shape")
        miss = [k for k in ("candidate_level", "current_offer_cents", "counteroffer_cents", "band_mid_cents") if k not in payload or payload[k] is None]
        if "peers_csv" in payload:
            if payload["peers_csv"] is None:
                miss.append("peers_csv")
        elif "peers" not in payload or payload["peers"] is None:
            miss.append("peers")
        return _need(tid, miss) if miss else None

    if tid == "hr-offer-approval-chain-gate":
        allowed = {"salary_cents", "band_max_cents", "signon_cents", "signon_threshold_cents", "equity_shares", "equity_level_cap_shares", "approvals", "approvals_csv"}
        if not ks.issubset(allowed) or ("approvals" in payload and "approvals_csv" in payload):
            return _inv(tid, "bad_shape")
        miss = [k for k in ("salary_cents", "band_max_cents", "signon_cents", "signon_threshold_cents", "equity_shares", "equity_level_cap_shares") if k not in payload or payload[k] is None]
        if "approvals_csv" in payload:
            if payload["approvals_csv"] is None:
                miss.append("approvals_csv")
        elif "approvals" not in payload or payload["approvals"] is None:
            miss.append("approvals")
        return _need(tid, miss) if miss else None

    if tid == "hr-pto-asc710-accrual-liability":
        if not ks.issubset({"employer_load_bp", "gl_recorded_cents", "balances", "balances_csv"}):
            return _inv(tid, "bad_shape")
        if "balances" in payload and "balances_csv" in payload:
            return _inv(tid, "bad_shape")
        miss = [k for k in ("employer_load_bp",) if k not in payload or payload[k] is None]
        if "balances_csv" in payload:
            if payload["balances_csv"] is None:
                miss.append("balances_csv")
        elif "balances" not in payload or payload["balances"] is None:
            miss.append("balances")
        return _need(tid, miss) if miss else None

    if tid == "hr-ben-401k-top-heavy-60pct":
        if not ks.issubset({"min_contrib_bp", "balances", "balances_csv"}):
            return _inv(tid, "bad_shape")
        if "balances" in payload and "balances_csv" in payload:
            return _inv(tid, "bad_shape")
        if "balances_csv" in payload:
            return _need(tid, ["balances_csv"]) if payload["balances_csv"] is None else None
        if "balances" not in payload or payload["balances"] is None:
            return _need(tid, ["balances"])
        return None

    if tid == "hr-comp-commission-split-cred":
        if not ks.issubset({"commission_rate_bp", "deals", "deals_csv"}):
            return _inv(tid, "bad_shape")
        if "deals" in payload and "deals_csv" in payload:
            return _inv(tid, "bad_shape")
        miss = [k for k in ("commission_rate_bp",) if k not in payload or payload[k] is None]
        if "deals_csv" in payload:
            if payload["deals_csv"] is None:
                miss.append("deals_csv")
        elif "deals" not in payload or payload["deals"] is None:
            miss.append("deals")
        return _need(tid, miss) if miss else None

    if tid == "hr-biz-labor-burden-rate-build":
        if not ks.issubset({"rates", "rates_csv"}) or ("rates" in payload and "rates_csv" in payload):
            return _inv(tid, "bad_shape")
        if "rates_csv" in payload:
            return _need(tid, ["rates_csv"]) if payload["rates_csv"] is None else None
        if "rates" not in payload or payload["rates"] is None:
            return _need(tid, ["rates"])
        return None

    req = REQ_FIELDS[tid]
    if not ks.issubset(set(req)):
        return _inv(tid, "bad_shape")
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _need(tid, miss) if miss else None


def _reloc_grossup(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    net = _int_in(d["target_net_cents"], 1, 10**11)
    fed_bp = _int_in(d["fed_supp_bp"], 0, 9999)
    fica_bp = _int_in(d["fica_bp"], 0, 9999)
    state_bp = _int_in(d["state_bp"], 0, 9999)
    loc_raw = d.get("local_bp", 0)
    if loc_raw is None:
        loc_raw = 0
    loc_bp = _int_in(loc_raw, 0, 9999)
    if None in (net, fed_bp, fica_bp, state_bp, loc_bp):
        return _inv(tid, "bad_value")
    assert net is not None and fed_bp is not None and fica_bp is not None and state_bp is not None and loc_bp is not None
    tot_bp = fed_bp + fica_bp + state_bp + loc_bp
    if tot_bp > 9000:
        return _inv(tid, "bad_rates")
    g0 = _div_he(net * 10000, 10000 - tot_bp)

    def _eval_g(g: int) -> tuple[int, int, int, int, int, int]:
        tf = _div_he(g * fed_bp, 10000)
        ti = _div_he(g * fica_bp, 10000)
        ts = _div_he(g * state_bp, 10000)
        tl = _div_he(g * loc_bp, 10000)
        tt = tf + ti + ts + tl
        return tf, ti, ts, tl, tt, g - tt

    radius = (3 * 10000) // (10000 - tot_bp) + 4
    lo = max(net, g0 - radius)
    hi = g0 + radius
    chosen: tuple[int, int, int, int, int, int, int] | None = None
    best_over: tuple[int, int, int, int, int, int, int] | None = None
    for g in range(lo, hi + 1):
        tf, ti, ts, tl, tt, na = _eval_g(g)
        if na == net:
            chosen = (g, tf, ti, ts, tl, tt, na)
            break
        if na > net and best_over is None:
            best_over = (g, tf, ti, ts, tl, tt, na)
    if chosen is None:
        if best_over is not None:
            chosen = best_over
        else:
            tf, ti, ts, tl, tt, na = _eval_g(g0)
            chosen = (g0, tf, ti, ts, tl, tt, na)
    g, tf, ti, ts, tl, tt, na = chosen
    return {
        "task_id": tid,
        "status": "valid",
        "target_net_cents": net,
        "total_tax_bp": tot_bp,
        "gross_cents": g,
        "fed_tax_cents": tf,
        "fica_tax_cents": ti,
        "state_tax_cents": ts,
        "local_tax_cents": tl,
        "total_tax_cents": tt,
        "net_after_tax_cents": na,
        "exact_net_match": na == net,
        "net_residual_cents": na - net,
    }


def _eq_pool_headroom(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    avail = _int_in(d["pool_available_shares"], 0, 10**12)
    rfloor_raw = d.get("reserve_floor_shares", 0)
    if rfloor_raw is None:
        rfloor_raw = 0
    rfloor = _int_in(rfloor_raw, 0, 10**12)
    offers = d["pending_offers"]
    if None in (avail, rfloor) or type(offers) is not list or not (1 <= len(offers) <= 50):
        return _inv(tid, "bad_value")
    assert avail is not None and rfloor is not None
    seen: set[str] = set()
    tot = 0
    for o in offers:
        if type(o) is not dict or set(o.keys()) != {"offer_id", "shares"}:
            return _inv(tid, "bad_shape")
        oid = _str_id(o["offer_id"])
        sh = _int_in(o["shares"], 0, 10**12)
        if oid is None or oid in seen or sh is None:
            return _inv(tid, "bad_value")
        seen.add(oid)
        tot += sh
    rem = avail - tot
    return {
        "task_id": tid,
        "status": "valid",
        "pool_available_shares": avail,
        "offer_count": len(seen),
        "total_pending_shares": tot,
        "remaining_after_pending_shares": rem,
        "pool_sufficient": rem >= 0,
        "meets_reserve_floor": rem >= rfloor,
        "shortfall_shares": max(0, -rem),
    }


def _offer_counter_roi(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    clvl = _str_id(d["candidate_level"])
    cur = _int_in(d["current_offer_cents"], 1, 10**11)
    cnt = _int_in(d["counteroffer_cents"], 1, 10**11)
    mid = _int_in(d["band_mid_cents"], 1, 10**11)
    if clvl is None or None in (cur, cnt, mid):
        return _inv(tid, "bad_value")
    assert cur is not None and cnt is not None and mid is not None
    seen: set[str] = set()
    same_lvl: list[int] = []
    if "peers_csv" in d:
        crows = _parse_strict_csv(d["peers_csv"], ("emp_id", "level", "salary_cents"), max_rows=50)
        if crows is None:
            return _inv(tid, "bad_csv")
        for r in crows:
            eid = _str_id(r[0])
            lvl = _str_id(r[1])
            sal = _csv_int(r[2], 1, 10**11)
            if eid is None or eid in seen or lvl is None or sal is None:
                return _inv(tid, "bad_value")
            seen.add(eid)
            if lvl == clvl:
                same_lvl.append(sal)
    else:
        peers = d["peers"]
        if type(peers) is not list or not (1 <= len(peers) <= 50):
            return _inv(tid, "bad_value")
        for p in peers:
            if type(p) is not dict or set(p.keys()) != {"emp_id", "level", "salary_cents"}:
                return _inv(tid, "bad_shape")
            eid = _str_id(p["emp_id"])
            lvl = _str_id(p["level"])
            sal = _int_in(p["salary_cents"], 1, 10**11)
            if eid is None or eid in seen or lvl is None or sal is None:
                return _inv(tid, "bad_value")
            seen.add(eid)
            if lvl == clvl:
                same_lvl.append(sal)
    if not same_lvl:
        return _need(tid, ["same_level_peers"])
    cur_bp = _div_he(cur * 10000, mid)
    cnt_bp = _div_he(cnt * 10000, mid)
    pct_above = _div_he((cnt - mid) * 10000, mid)
    pavg = _div_he(sum(same_lvl), len(same_lvl))
    pmax = max(same_lvl)
    return {
        "task_id": tid,
        "status": "valid",
        "candidate_level": clvl,
        "delta_vs_offer_cents": cnt - cur,
        "current_compa_bp": cur_bp,
        "counter_compa_bp": cnt_bp,
        "compa_shift_bp": cnt_bp - cur_bp,
        "pct_above_mid_bp": pct_above,
        "peer_count": len(same_lvl),
        "peer_avg_cents": pavg,
        "peer_max_cents": pmax,
        "delta_vs_peer_avg_cents": cnt - pavg,
        "delta_vs_peer_max_cents": cnt - pmax,
        "exceeds_peer_max": cnt > pmax,
    }


def _offer_approval_gate(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    sal = _int_in(d["salary_cents"], 0, 10**11)
    bmax = _int_in(d["band_max_cents"], 1, 10**11)
    signon = _int_in(d["signon_cents"], 0, 10**11)
    sthresh = _int_in(d["signon_threshold_cents"], 0, 10**11)
    eq = _int_in(d["equity_shares"], 0, 10**12)
    ecap = _int_in(d["equity_level_cap_shares"], 0, 10**12)
    if None in (sal, bmax, signon, sthresh, eq, ecap):
        return _inv(tid, "bad_value")
    assert sal is not None and bmax is not None and signon is not None and sthresh is not None and eq is not None and ecap is not None
    seen: set[tuple[str, str]] = set()
    approved_set: set[str] = set()
    if "approvals_csv" in d:
        crows = _parse_strict_csv(d["approvals_csv"], ("approver_role", "approval_id", "approved"), max_rows=50)
        if crows is None:
            return _inv(tid, "bad_csv")
        for r in crows:
            role = _str_id(r[0])
            aid = _str_id(r[1])
            app = _csv_bool(r[2])
            if role not in APPROVER_ROLES or aid is None or app is None or (role, aid) in seen:
                return _inv(tid, "bad_value")
            seen.add((role, aid))
            if app:
                approved_set.add(role)
    else:
        apps = d["approvals"]
        if type(apps) is not list or len(apps) > 50:
            return _inv(tid, "bad_value")
        for a in apps:
            if type(a) is not dict or set(a.keys()) != {"approver_role", "approval_id", "approved"}:
                return _inv(tid, "bad_shape")
            role = _str_id(a["approver_role"])
            aid = _str_id(a["approval_id"])
            app = a["approved"]
            if role not in APPROVER_ROLES or aid is None or type(app) is not bool or (role, aid) in seen:
                return _inv(tid, "bad_value")
            seen.add((role, aid))
            if app:
                approved_set.add(role)
    req_roles: list[str] = []
    if sal > bmax:
        req_roles.append("vp")
    if signon > sthresh:
        req_roles.append("cfo")
    if eq > ecap:
        req_roles.append("comp_committee")
    approved_roles = [r for r in APPROVER_ROLES if r in approved_set]
    missing_roles = [r for r in req_roles if r not in approved_set]
    return {
        "task_id": tid,
        "status": "valid",
        "required_roles": req_roles,
        "approved_roles": approved_roles,
        "missing_roles": missing_roles,
        "ready_to_send": len(missing_roles) == 0,
    }


def _offer_409a_strike(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    gdt = _parse_date(d["grant_date"])
    strike = _int_in(d["exercise_price_cents"], 1, 10**10)
    vals = d["valuations"]
    if gdt is None or strike is None or type(vals) is not list or not (1 <= len(vals) <= 20):
        return _inv(tid, "bad_value")
    seen_id: set[str] = set()
    seen_eff: set[date] = set()
    parsed: list[tuple[date, date, int, date | None, str]] = []
    for v in vals:
        if type(v) is not dict or set(v.keys()) != {"valuation_id", "effective_date", "expiration_date", "fmv_cents", "material_event_date"}:
            return _inv(tid, "bad_shape")
        vid = _str_id(v["valuation_id"])
        eff = _parse_date(v["effective_date"])
        exp = _parse_date(v["expiration_date"])
        fmv = _int_in(v["fmv_cents"], 1, 10**10)
        mraw = v["material_event_date"]
        med = None if mraw is None else _parse_date(mraw)
        if vid is None or vid in seen_id or eff is None or exp is None or fmv is None or eff > exp or eff in seen_eff:
            return _inv(tid, "bad_value")
        if mraw is not None and (med is None or med < eff):
            return _inv(tid, "bad_value")
        seen_id.add(vid)
        seen_eff.add(eff)
        parsed.append((eff, exp, fmv, med, vid))
    eligible = [x for x in parsed if x[0] <= gdt]
    if not eligible:
        return _need(tid, ["active_409a_valuation"])
    eff, exp, fmv, med, vid = max(eligible, key=lambda x: x[0])
    expired = gdt > exp
    mat_trig = med is not None and gdt >= med
    val_valid = not expired and not mat_trig
    strike_ok = strike >= fmv
    return {
        "task_id": tid,
        "status": "valid",
        "active_valuation_id": vid,
        "active_fmv_cents": fmv,
        "expired": expired,
        "material_event_triggered": mat_trig,
        "valuation_valid": val_valid,
        "strike_meets_fmv": strike_ok,
        "strike_shortfall_cents": max(0, fmv - strike),
        "compliant": val_valid and strike_ok,
    }


def _pto_asc710_liab(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    load_bp = _int_in(d["employer_load_bp"], 0, 5000)
    gl_raw = d.get("gl_recorded_cents")
    gl_rec = None if gl_raw is None else _int_in(gl_raw, 0, 10**12)
    if load_bp is None or (gl_raw is not None and gl_rec is None):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    items: list[tuple[str, int, int]] = []
    if "balances_csv" in d:
        crows = _parse_strict_csv(d["balances_csv"], ("emp_id", "vested_hours_hundredths", "hourly_rate_cents"), max_rows=50)
        if crows is None:
            return _inv(tid, "bad_csv")
        for r in crows:
            eid = _str_id(r[0])
            hrs = _csv_int(r[1], 0, 10**7)
            rate = _csv_int(r[2], 1, 10**9)
            if eid is None or eid in seen or None in (hrs, rate):
                return _inv(tid, "bad_value")
            assert hrs is not None and rate is not None
            seen.add(eid)
            items.append((eid, hrs, rate))
    else:
        bals = d["balances"]
        if type(bals) is not list or not (1 <= len(bals) <= 50):
            return _inv(tid, "bad_value")
        for b in bals:
            if type(b) is not dict or set(b.keys()) != {"emp_id", "vested_hours_hundredths", "hourly_rate_cents"}:
                return _inv(tid, "bad_shape")
            eid = _str_id(b["emp_id"])
            hrs = _int_in(b["vested_hours_hundredths"], 0, 10**7)
            rate = _int_in(b["hourly_rate_cents"], 1, 10**9)
            if eid is None or eid in seen or None in (hrs, rate):
                return _inv(tid, "bad_value")
            assert hrs is not None and rate is not None
            seen.add(eid)
            items.append((eid, hrs, rate))
    rows: list[dict[str, Any]] = []
    t_base = t_load = t_tot = 0
    for eid, hrs, rate in sorted(items, key=lambda x: x[0]):
        base = _div_he(hrs * rate, 100)
        ld = _div_he(base * load_bp, 10000)
        tot = base + ld
        t_base += base
        t_load += ld
        t_tot += tot
        rows.append({"emp_id": eid, "base_liability_cents": base, "load_cents": ld, "total_liability_cents": tot})
    gl_var = (t_tot - gl_rec) if gl_rec is not None else None
    return {
        "task_id": tid,
        "status": "valid",
        "employee_count": len(rows),
        "total_base_cents": t_base,
        "total_load_cents": t_load,
        "total_accrual_cents": t_tot,
        "gl_variance_cents": gl_var,
        "tied_out": (gl_var == 0) if gl_var is not None else None,
        "employees": rows,
    }


def _ben_eap_pepm_bill(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    rate = _int_in(d["pepm_rate_cents"], 1, 10**8)
    months = d["months"]
    if rate is None or type(months) is not list or not (1 <= len(months) <= 24):
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    parsed: list[tuple[str, int, int, int]] = []
    for m in months:
        if type(m) is not dict or set(m.keys()) != {"month", "active_headcount", "billed_seats", "billed_amount_cents"}:
            return _inv(tid, "bad_shape")
        ym = _parse_ym(m["month"])
        hc = _int_in(m["active_headcount"], 0, 10**7)
        bs = _int_in(m["billed_seats"], 0, 10**7)
        ba = _int_in(m["billed_amount_cents"], 0, 10**12)
        if ym is None or ym in seen or None in (hc, bs, ba):
            return _inv(tid, "bad_value")
        assert hc is not None and bs is not None and ba is not None
        seen.add(ym)
        parsed.append((ym, hc, bs, ba))
    rows: list[dict[str, Any]] = []
    t_exp = t_bill = 0
    over_m: list[str] = []
    for ym, hc, bs, ba in sorted(parsed, key=lambda x: x[0]):
        exp = hc * rate
        svar = bs - hc
        avar = ba - exp
        ov = avar > 0 or svar > 0
        if ov:
            over_m.append(ym)
        t_exp += exp
        t_bill += ba
        rows.append({
            "month": ym, "expected_amount_cents": exp, "billed_amount_cents": ba,
            "seat_variance": svar, "amount_variance_cents": avar, "overbilled": ov,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "total_expected_cents": t_exp,
        "total_billed_cents": t_bill,
        "total_variance_cents": t_bill - t_exp,
        "overbilled_months": over_m,
        "zero_overbilling": len(over_m) == 0,
        "months": rows,
    }


def _ben_401k_topheavy(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    mc_raw = d.get("min_contrib_bp", 300)
    if mc_raw is None:
        mc_raw = 300
    mc_bp = _int_in(mc_raw, 0, 1000)
    if mc_bp is None:
        return _inv(tid, "bad_value")
    seen: set[str] = set()
    items: list[tuple[str, bool, int, int]] = []
    if "balances_csv" in d:
        crows = _parse_strict_csv(d["balances_csv"], ("emp_id", "is_key", "balance_cents", "eligible_comp_cents"), max_rows=50)
        if crows is None:
            return _inv(tid, "bad_csv")
        for r in crows:
            eid = _str_id(r[0])
            ik = _csv_bool(r[1])
            bal = _csv_int(r[2], 0, 10**12)
            comp = _csv_int(r[3], 0, 10**12)
            if eid is None or eid in seen or ik is None or None in (bal, comp):
                return _inv(tid, "bad_value")
            assert bal is not None and comp is not None
            seen.add(eid)
            items.append((eid, ik, bal, comp))
    else:
        bals = d["balances"]
        if type(bals) is not list or not (1 <= len(bals) <= 50):
            return _inv(tid, "bad_value")
        for b in bals:
            if type(b) is not dict or set(b.keys()) != {"emp_id", "is_key", "balance_cents", "eligible_comp_cents"}:
                return _inv(tid, "bad_shape")
            eid = _str_id(b["emp_id"])
            ik = b["is_key"]
            bal = _int_in(b["balance_cents"], 0, 10**12)
            comp = _int_in(b["eligible_comp_cents"], 0, 10**12)
            if eid is None or eid in seen or type(ik) is not bool or None in (bal, comp):
                return _inv(tid, "bad_value")
            assert bal is not None and comp is not None
            seen.add(eid)
            items.append((eid, ik, bal, comp))
    tot_bal = sum(x[2] for x in items)
    if tot_bal == 0:
        return _need(tid, ["positive_plan_balances"])
    key_bal = sum(x[2] for x in items if x[1])
    top_heavy = key_bal * 100 > tot_bal * 60
    key_bp = _div_he(key_bal * 10000, tot_bal)
    nk_rows: list[dict[str, Any]] = []
    tot_min = 0
    for eid, ik, _bal, comp in sorted(items, key=lambda x: x[0]):
        if not ik:
            mc = _div_he(comp * mc_bp, 10000) if top_heavy else 0
            tot_min += mc
            nk_rows.append({"emp_id": eid, "min_contrib_cents": mc})
    return {
        "task_id": tid,
        "status": "valid",
        "key_balance_cents": key_bal,
        "total_balance_cents": tot_bal,
        "key_share_bp": key_bp,
        "is_top_heavy": top_heavy,
        "non_key_count": len(nk_rows),
        "total_min_contrib_cents": tot_min,
        "non_key_minimums": nk_rows,
    }


def _cmp_spot_budget(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    bud = _int_in(d["dept_budget_cents"], 0, 10**12)
    ecap = _int_in(d["per_emp_quarter_cap_cents"], 1, 10**11)
    tbp = _int_in(d["tax_grossup_bp"], 0, 5000)
    noms = d["nominations"]
    if None in (bud, ecap, tbp) or type(noms) is not list or not (1 <= len(noms) <= 50):
        return _inv(tid, "bad_value")
    assert bud is not None and ecap is not None and tbp is not None
    seen_nom: set[str] = set()
    emp_prior: dict[str, int] = {}
    emp_batch: dict[str, int] = {}
    t_net = t_gross = 0
    for nm in noms:
        if type(nm) is not dict or set(nm.keys()) != {"nom_id", "emp_id", "prior_quarter_awards_cents", "award_net_cents"}:
            return _inv(tid, "bad_shape")
        nid = _str_id(nm["nom_id"])
        eid = _str_id(nm["emp_id"])
        pr = _int_in(nm["prior_quarter_awards_cents"], 0, 10**11)
        net = _int_in(nm["award_net_cents"], 1, 10**11)
        if nid is None or nid in seen_nom or eid is None or None in (pr, net):
            return _inv(tid, "bad_value")
        assert pr is not None and net is not None
        if eid in emp_prior and emp_prior[eid] != pr:
            return _inv(tid, "bad_value")
        seen_nom.add(nid)
        emp_prior[eid] = pr
        emp_batch[eid] = emp_batch.get(eid, 0) + net
        gross = net if tbp == 0 else _div_he(net * 10000, 10000 - tbp)
        t_net += net
        t_gross += gross
    breaches = sorted(eid for eid in emp_batch if emp_prior[eid] + emp_batch[eid] > ecap)
    within = t_gross <= bud
    return {
        "task_id": tid,
        "status": "valid",
        "nomination_count": len(seen_nom),
        "total_net_cents": t_net,
        "total_gross_cents": t_gross,
        "budget_variance_cents": bud - t_gross,
        "within_budget": within,
        "emp_cap_breaches": breaches,
        "compliant": within and len(breaches) == 0,
    }


def _cmp_comm_split(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    crate = _int_in(d["commission_rate_bp"], 0, 5000)
    if crate is None:
        return _inv(tid, "bad_value")
    seen: set[tuple[str, str, str]] = set()
    lines: list[tuple[str, int, str, str, int]] = []
    if "deals_csv" in d:
        crows = _parse_strict_csv(d["deals_csv"], ("deal_id", "acv_cents", "rep_id", "role", "split_bp"), max_rows=50)
        if crows is None:
            return _inv(tid, "bad_csv")
        for r in crows:
            did = _str_id(r[0])
            acv = _csv_int(r[1], 1, 10**12)
            rid = _str_id(r[2])
            role = _str_id(r[3])
            sbp = _csv_int(r[4], 1, 10000)
            if did is None or acv is None or rid is None or role not in ("primary", "overlay") or sbp is None or (did, rid, role) in seen:
                return _inv(tid, "bad_value")
            seen.add((did, rid, role))
            lines.append((did, acv, rid, role, sbp))
    else:
        deals = d["deals"]
        if type(deals) is not list or not (1 <= len(deals) <= 50):
            return _inv(tid, "bad_value")
        for dl in deals:
            if type(dl) is not dict or set(dl.keys()) != {"deal_id", "acv_cents", "rep_id", "role", "split_bp"}:
                return _inv(tid, "bad_shape")
            did = _str_id(dl["deal_id"])
            acv = _int_in(dl["acv_cents"], 1, 10**12)
            rid = _str_id(dl["rep_id"])
            role = _str_id(dl["role"])
            sbp = _int_in(dl["split_bp"], 1, 10000)
            if did is None or acv is None or rid is None or role not in ("primary", "overlay") or sbp is None or (did, rid, role) in seen:
                return _inv(tid, "bad_value")
            seen.add((did, rid, role))
            lines.append((did, acv, rid, role, sbp))
    deal_acv: dict[str, int] = {}
    deal_prim_bp: dict[str, int] = {}
    rep_agg: dict[str, list[int]] = {}
    for did, acv, rid, role, sbp in lines:
        if did in deal_acv and deal_acv[did] != acv:
            return _inv(tid, "bad_value")
        deal_acv[did] = acv
        if role == "primary":
            deal_prim_bp[did] = deal_prim_bp.get(did, 0) + sbp
        qc = _div_he(acv * sbp, 10000)
        cm = _div_he(qc * crate, 10000)
        ag = rep_agg.setdefault(rid, [0, 0, 0])
        if role == "primary":
            ag[0] += qc
        else:
            ag[1] += qc
        ag[2] += cm
    inv_deals = sorted(did for did in deal_acv if deal_prim_bp.get(did, 0) != 10000)
    reps = [
        {"rep_id": rid, "primary_quota_credit_cents": v[0], "overlay_quota_credit_cents": v[1], "total_commission_cents": v[2]}
        for rid, v in sorted(rep_agg.items())
    ]
    return {
        "task_id": tid,
        "status": "valid",
        "total_deal_acv_cents": sum(deal_acv.values()),
        "total_commission_cents": sum(r["total_commission_cents"] for r in reps),
        "all_splits_valid": len(inv_deals) == 0,
        "invalid_split_deals": inv_deals,
        "reps": reps,
    }


def _biz_bonus_accrual(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    ym = _int_in(d["ytd_months_elapsed"], 1, 12)
    att = _int_in(d["forecast_attainment_bp"], 0, 30000)
    prior = _int_in(d["prior_gl_accrual_cents"], 0, 10**13)
    emps = d["employees"]
    if None in (ym, att, prior) or type(emps) is not list or not (1 <= len(emps) <= 50):
        return _inv(tid, "bad_value")
    assert ym is not None and att is not None and prior is not None
    seen: set[str] = set()
    parsed: list[tuple[str, int, int, int]] = []
    for e in emps:
        if type(e) is not dict or set(e.keys()) != {"emp_id", "annual_salary_cents", "target_bonus_bp", "eligible_months_ytd"}:
            return _inv(tid, "bad_shape")
        eid = _str_id(e["emp_id"])
        sal = _int_in(e["annual_salary_cents"], 1, 10**11)
        tbp = _int_in(e["target_bonus_bp"], 0, 10000)
        em = _int_in(e["eligible_months_ytd"], 0, ym)
        if eid is None or eid in seen or None in (sal, tbp, em):
            return _inv(tid, "bad_value")
        assert sal is not None and tbp is not None and em is not None
        seen.add(eid)
        parsed.append((eid, sal, tbp, em))
    rows: list[dict[str, Any]] = []
    tot_ytd = 0
    for eid, sal, tbp, em in sorted(parsed, key=lambda x: x[0]):
        acc = _div_he(sal * tbp * att * em, 1200000000)
        tot_ytd += acc
        rows.append({"emp_id": eid, "ytd_accrual_cents": acc})
    return {
        "task_id": tid,
        "status": "valid",
        "employee_count": len(rows),
        "total_ytd_accrual_cents": tot_ytd,
        "prior_gl_accrual_cents": prior,
        "monthly_gl_entry_cents": tot_ytd - prior,
        "employees": rows,
    }


def _biz_labor_burden(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    seen: set[str] = set()
    items: list[tuple[str, int, int, int, int, int, int]] = []
    if "rates_csv" in d:
        crows = _parse_strict_csv(d["rates_csv"], ("dept", "base_wage_cents", "fica_bp", "futa_suta_bp", "wc_bp", "match_401k_bp", "health_cents"), max_rows=50)
        if crows is None:
            return _inv(tid, "bad_csv")
        for r in crows:
            dp = _str_id(r[0])
            bw = _csv_int(r[1], 1, 10**12)
            fi = _csv_int(r[2], 0, 5000)
            fu = _csv_int(r[3], 0, 5000)
            wc = _csv_int(r[4], 0, 5000)
            m4 = _csv_int(r[5], 0, 5000)
            hl = _csv_int(r[6], 0, 10**11)
            if dp is None or dp in seen or None in (bw, fi, fu, wc, m4, hl):
                return _inv(tid, "bad_value")
            assert bw is not None and fi is not None and fu is not None and wc is not None and m4 is not None and hl is not None
            seen.add(dp)
            items.append((dp, bw, fi, fu, wc, m4, hl))
    else:
        rates = d["rates"]
        if type(rates) is not list or not (1 <= len(rates) <= 50):
            return _inv(tid, "bad_value")
        for r in rates:
            if type(r) is not dict or set(r.keys()) != {"dept", "base_wage_cents", "fica_bp", "futa_suta_bp", "wc_bp", "match_401k_bp", "health_cents"}:
                return _inv(tid, "bad_shape")
            dp = _str_id(r["dept"])
            bw = _int_in(r["base_wage_cents"], 1, 10**12)
            fi = _int_in(r["fica_bp"], 0, 5000)
            fu = _int_in(r["futa_suta_bp"], 0, 5000)
            wc = _int_in(r["wc_bp"], 0, 5000)
            m4 = _int_in(r["match_401k_bp"], 0, 5000)
            hl = _int_in(r["health_cents"], 0, 10**11)
            if dp is None or dp in seen or None in (bw, fi, fu, wc, m4, hl):
                return _inv(tid, "bad_value")
            assert bw is not None and fi is not None and fu is not None and wc is not None and m4 is not None and hl is not None
            seen.add(dp)
            items.append((dp, bw, fi, fu, wc, m4, hl))
    rows: list[dict[str, Any]] = []
    t_bw = t_bd = 0
    for dp, bw, fi, fu, wc, m4, hl in sorted(items, key=lambda x: x[0]):
        c_fi = _div_he(bw * fi, 10000)
        c_fu = _div_he(bw * fu, 10000)
        c_wc = _div_he(bw * wc, 10000)
        c_m4 = _div_he(bw * m4, 10000)
        bd = c_fi + c_fu + c_wc + c_m4 + hl
        fb = bw + bd
        bbp = _div_he(bd * 10000, bw)
        t_bw += bw
        t_bd += bd
        rows.append({
            "dept": dp, "base_wage_cents": bw, "total_burden_cents": bd,
            "fully_burdened_cents": fb, "burden_rate_bp": bbp, "multiplier_bp": 10000 + bbp,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "total_base_wage_cents": t_bw,
        "total_burden_cents": t_bd,
        "total_fully_burdened_cents": t_bw + t_bd,
        "blended_burden_rate_bp": _div_he(t_bd * 10000, t_bw),
        "departments": rows,
    }


def _biz_eq_tender(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    price = _int_in(d["offer_price_cents"], 1, 10**9)
    cbp = _int_in(d["max_vested_cap_bp"], 1, 10000)
    wbp = _int_in(d["withholding_bp"], 0, 6000)
    holders = d["holders"]
    if None in (price, cbp, wbp) or type(holders) is not list or not (1 <= len(holders) <= 50):
        return _inv(tid, "bad_value")
    assert price is not None and cbp is not None and wbp is not None
    seen: set[str] = set()
    parsed: list[tuple[str, int, int]] = []
    for h in holders:
        if type(h) is not dict or set(h.keys()) != {"emp_id", "vested_shares", "requested_shares"}:
            return _inv(tid, "bad_shape")
        eid = _str_id(h["emp_id"])
        vs = _int_in(h["vested_shares"], 0, 10**10)
        rs = _int_in(h["requested_shares"], 0, 10**10)
        if eid is None or eid in seen or None in (vs, rs):
            return _inv(tid, "bad_value")
        assert vs is not None and rs is not None
        seen.add(eid)
        parsed.append((eid, vs, rs))
    rows: list[dict[str, Any]] = []
    t_sh = t_gr = t_wh = t_net = 0
    capped_ids: list[str] = []
    for eid, vs, rs in sorted(parsed, key=lambda x: x[0]):
        cap_sh = (vs * cbp) // 10000
        elig = min(rs, cap_sh)
        cap_f = rs > cap_sh
        if cap_f:
            capped_ids.append(eid)
        gr = elig * price
        wh = _div_he(gr * wbp, 10000)
        nw = gr - wh
        t_sh += elig
        t_gr += gr
        t_wh += wh
        t_net += nw
        rows.append({
            "emp_id": eid, "cap_shares": cap_sh, "eligible_shares": elig,
            "capped": cap_f, "gross_proceeds_cents": gr, "tax_withheld_cents": wh, "net_wire_cents": nw,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "total_eligible_shares": t_sh,
        "total_gross_proceeds_cents": t_gr,
        "total_tax_withheld_cents": t_wh,
        "total_net_wire_cents": t_net,
        "capped_emp_ids": capped_ids,
        "holders": rows,
    }


def _biz_sow_milestone(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    nte = _int_in(d["nte_ceiling_cents"], 1, 10**12)
    miles = d["milestones"]
    invs = d["invoices"]
    if nte is None or type(miles) is not list or not (1 <= len(miles) <= 50) or type(invs) is not list or not (1 <= len(invs) <= 50):
        return _inv(tid, "bad_value")
    m_map: dict[str, tuple[int, bool]] = {}
    for m in miles:
        if type(m) is not dict or set(m.keys()) != {"milestone_id", "contract_cents", "signed_off"}:
            return _inv(tid, "bad_shape")
        mid = _str_id(m["milestone_id"])
        cc = _int_in(m["contract_cents"], 1, 10**12)
        so = m["signed_off"]
        if mid is None or mid in m_map or cc is None or type(so) is not bool:
            return _inv(tid, "bad_value")
        m_map[mid] = (cc, so)
    seen_inv: set[str] = set()
    parsed_inv: list[tuple[str, str, int]] = []
    billed_by_m: dict[str, int] = {}
    for iv in invs:
        if type(iv) is not dict or set(iv.keys()) != {"invoice_id", "milestone_id", "billed_cents"}:
            return _inv(tid, "bad_shape")
        iid = _str_id(iv["invoice_id"])
        mid = _str_id(iv["milestone_id"])
        bc = _int_in(iv["billed_cents"], 1, 10**12)
        if iid is None or iid in seen_inv or mid is None or bc is None:
            return _inv(tid, "bad_value")
        seen_inv.add(iid)
        parsed_inv.append((iid, mid, bc))
        billed_by_m[mid] = billed_by_m.get(mid, 0) + bc
    tot_inv = sum(x[2] for x in parsed_inv)
    blocked: list[str] = []
    rows: list[dict[str, Any]] = []
    for iid, mid, bc in sorted(parsed_inv, key=lambda x: x[0]):
        if mid not in m_map:
            reason = "unknown_milestone"
        else:
            cc, so = m_map[mid]
            if not so:
                reason = "unsigned_milestone"
            elif billed_by_m[mid] > cc:
                reason = "over_milestone_cap"
            else:
                reason = "approved"
        if reason != "approved":
            blocked.append(iid)
        rows.append({"invoice_id": iid, "milestone_id": mid, "billed_cents": bc, "disposition": reason})
    within_nte = tot_inv <= nte
    return {
        "task_id": tid,
        "status": "valid",
        "total_invoiced_cents": tot_inv,
        "nte_remaining_cents": nte - tot_inv,
        "within_nte": within_nte,
        "blocked_invoice_ids": blocked,
        "all_compliant": within_nte and len(blocked) == 0,
        "invoices": rows,
    }


def _biz_rd_wage_split(tid: str, d: dict[str, Any]) -> dict[str, Any]:
    engs = d["engineers"]
    if type(engs) is not list or not (1 <= len(engs) <= 50):
        return _inv(tid, "bad_value")
    seen_e: set[str] = set()
    parsed: list[tuple[str, int, int, int]] = []
    for e in engs:
        if type(e) is not dict or set(e.keys()) != {"emp_id", "w2_box1_cents", "allocations"}:
            return _inv(tid, "bad_shape")
        eid = _str_id(e["emp_id"])
        w2 = _int_in(e["w2_box1_cents"], 0, 10**11)
        allocs = e["allocations"]
        if eid is None or eid in seen_e or w2 is None or type(allocs) is not list or not (1 <= len(allocs) <= 20):
            return _inv(tid, "bad_value")
        seen_p: set[str] = set()
        tot_bp = qual_bp = 0
        for a in allocs:
            if type(a) is not dict or set(a.keys()) != {"project_id", "pct_bp", "qualified_us_rd"}:
                return _inv(tid, "bad_shape")
            pid = _str_id(a["project_id"])
            pbp = _int_in(a["pct_bp"], 0, 10000)
            qrd = a["qualified_us_rd"]
            if pid is None or pid in seen_p or pbp is None or type(qrd) is not bool:
                return _inv(tid, "bad_value")
            seen_p.add(pid)
            tot_bp += pbp
            if qrd:
                qual_bp += pbp
        seen_e.add(eid)
        parsed.append((eid, w2, tot_bp, qual_bp))
    rows: list[dict[str, Any]] = []
    over_ids: list[str] = []
    t_w2 = t_qre = 0
    for eid, w2, tot_bp, qual_bp in sorted(parsed, key=lambda x: x[0]):
        over = tot_bp > 10000
        if over:
            over_ids.append(eid)
        qre = 0 if over else _div_he(w2 * qual_bp, 10000)
        t_w2 += w2
        t_qre += qre
        rows.append({
            "emp_id": eid, "total_alloc_bp": tot_bp, "qualified_bp": qual_bp,
            "over_100_pct": over, "qre_wage_cents": qre,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "total_w2_cents": t_w2,
        "total_qre_wage_cents": t_qre,
        "over_allocated_emp_ids": over_ids,
        "all_allocations_valid": len(over_ids) == 0,
        "engineers": rows,
    }


HANDLERS = {
    "hr-offer-relocation-grossup": _reloc_grossup,
    "hr-offer-equity-pool-headroom": _eq_pool_headroom,
    "hr-offer-counteroffer-roi-calc": _offer_counter_roi,
    "hr-offer-approval-chain-gate": _offer_approval_gate,
    "hr-offer-409a-strike-validity": _offer_409a_strike,
    "hr-pto-asc710-accrual-liability": _pto_asc710_liab,
    "hr-ben-eap-utilization-bill": _ben_eap_pepm_bill,
    "hr-ben-401k-top-heavy-60pct": _ben_401k_topheavy,
    "hr-comp-spot-award-budget-cap": _cmp_spot_budget,
    "hr-comp-commission-split-cred": _cmp_comm_split,
    "hr-biz-bonus-accrual-monthly-gl": _biz_bonus_accrual,
    "hr-biz-labor-burden-rate-build": _biz_labor_burden,
    "hr-biz-employee-equity-tender": _biz_eq_tender,
    "hr-biz-contingent-sow-milestone": _biz_sow_milestone,
    "hr-biz-rd-tax-credit-wage-split": _biz_rd_wage_split,
}


def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_missing(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic renderer for hr-offer-relocation-grossup")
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
