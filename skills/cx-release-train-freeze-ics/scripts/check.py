#!/usr/bin/env python3
"""Clean-room independent verifier for cx-release-train-freeze-ics."""
from __future__ import annotations
import re
from datetime import date
import json
from typing import Any

def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out

def _no_const(tok: str) -> Any:
    raise ValueError(f"const:{tok}")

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

def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)

def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None

def _str_id(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits(a) and _digits(b) and _digits(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None

def _div_he(num: int, den: int) -> int:
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q

def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg, body = (True, cell[1:]) if (cell[0] == "-" and lo < 0 and len(cell) > 1) else (False, cell)
    if not _digits(body):
        return None
    sig = body.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    val = -int(sig) if neg else int(sig)
    return val if lo <= val <= hi else None

def _csv_bool(cell: str) -> bool | None:
    return True if cell == "true" else (False if cell == "false" else None)

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = closed_q = False
    start = True
    i, n, w = 0, len(raw), len(hdr)
    while i < n:
        c = raw[i]
        if in_q:
            if c == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"'); i += 2
                else:
                    in_q, closed_q = False, True; i += 1
            else:
                buf.append(c); i += 1
            if len(buf) > 4096: return None
        else:
            if closed_q:
                if c == ",": row.append("".join(buf)); buf = []; closed_q = False; start = True; i += 1
                elif c == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 1
                elif c == "\r" and i + 1 < n and raw[i + 1] == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 2
                else: return None
            elif start and c == '"': in_q, start = True, False; i += 1
            elif c == '"': return None
            elif c == ",": row.append("".join(buf)); buf = []; start = True; i += 1
            elif c == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 1
            elif c == "\r" and i + 1 < n and raw[i + 1] == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 2
            elif c == "\r": return None
            else:
                buf.append(c); start = False; i += 1
                if len(buf) > 4096: return None
        if len(rows) > max_rows + 1: return None
    if in_q: return None
    if row or buf or closed_q: row.append("".join(buf)); rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path

KEY_TO_TASK = {
  "cx-release-train-freeze-ics": "cx-release-train-freeze-ics",
  "cx-responsive-breakpoint-qa": "cx-responsive-breakpoint-qa",
  "cx-roadmap-dep-eta-conflict": "cx-roadmap-dep-eta-conflict",
  "cx-rollback-blast-radius-card": "cx-rollback-blast-radius-card",
  "cx-rollout-ramp-crash-gate": "cx-rollout-ramp-crash-gate",
  "cx-sprint-ready-gate-audit": "cx-sprint-ready-gate-audit",
  "cx-sprint-scope-creep-delta": "cx-sprint-scope-creep-delta",
  "cx-status-component-owner-map": "cx-status-component-owner-map",
  "cx-support-area-arr-trend": "cx-support-area-arr-trend",
  "cx-usability-seq-task-rollup": "cx-usability-seq-task-rollup",
  "cx-usage-meter-invoice-tie": "cx-usage-meter-invoice-tie",
  "cx-uxr-participant-payout-tie": "cx-uxr-participant-payout-tie",
  "cx-vpat-jira-gap-tracker": "cx-vpat-jira-gap-tracker",
  "onet-574-prepare-schedules-assign-duties-subordinates": "onet-574-prepare-schedules-assign-duties-subordinates",
  "onet-577-review-contents-written-orders-adherence": "onet-577-review-contents-written-orders-adherence",
  "onet-579-prepare-news-releases-respond-police": "onet-579-prepare-news-releases-respond-police",
  "onet-9455-record-report-job-findings-transactions": "onet-9455-record-report-job-findings-transactions",
  "roadmap-quarter-overcommit": "roadmap-quarter-overcommit",
  "sprint-capacity-plan": "sprint-capacity-plan",
  "user-release-notes-filter": "user-release-notes-filter"
}
REQ_FIELDS = {
  "cx-release-train-freeze-ics": [
    "train_spec",
    "holidays"
  ],
  "cx-responsive-breakpoint-qa": [
    "nodes_n",
    "ovfl_n",
    "small_tap"
  ],
  "cx-roadmap-dep-eta-conflict": [
    "dep_day",
    "task_day",
    "buf_days"
  ],
  "cx-rollback-blast-radius-card": [
    "tot_users",
    "hit_users",
    "sev_lvl"
  ],
  "cx-rollout-ramp-crash-gate": [
    "sessions",
    "crashes",
    "max_bps"
  ],
  "cx-sprint-ready-gate-audit": [
    "tickets",
    "ready_n",
    "unest_n"
  ],
  "cx-sprint-scope-creep-delta": [
    "start_pts",
    "added_pts",
    "done_pts"
  ],
  "cx-status-component-owner-map": [
    "catalog_spec",
    "status_spec"
  ],
  "cx-support-area-arr-trend": [
    "tickets_n",
    "arr_kusd",
    "esc_n"
  ],
  "cx-usability-seq-task-rollup": [
    "runs_n",
    "pass_n",
    "seq_sum"
  ],
  "cx-usage-meter-invoice-tie": [
    "meter_usd",
    "inv_usd",
    "tol_usd"
  ],
  "cx-uxr-participant-payout-tie": [
    "attended",
    "card_usd",
    "paid_cnt"
  ],
  "cx-vpat-jira-gap-tracker": [
    "crit_n",
    "open_a",
    "open_aa"
  ],
  "onet-574-prepare-schedules-assign-duties-subordinates": [
    "shifts_n",
    "filled_n",
    "staff_n"
  ],
  "onet-577-review-contents-written-orders-adherence": [
    "orders_n",
    "ok_cnt",
    "cited_n"
  ],
  "onet-579-prepare-news-releases-respond-police": [
    "inqs_n",
    "answered",
    "rel_sent"
  ],
  "onet-9455-record-report-job-findings-transactions": [
    "txns_n",
    "logged_n",
    "disc_n"
  ],
  "roadmap-quarter-overcommit": [
    "eng_wks",
    "cap_wks",
    "squads_n"
  ],
  "sprint-capacity-plan": [
    "vel_pts",
    "pto_pct",
    "plan_pts"
  ],
  "user-release-notes-filter": [
    "prs_n",
    "user_prs",
    "chore_prs"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-release-train-freeze-ics": [
    "holidays",
    "train_spec"
  ],
  "cx-responsive-breakpoint-qa": [
    "nodes_n",
    "ovfl_n",
    "small_tap"
  ],
  "cx-roadmap-dep-eta-conflict": [
    "buf_days",
    "dep_day",
    "task_day"
  ],
  "cx-rollback-blast-radius-card": [
    "hit_users",
    "sev_lvl",
    "tot_users"
  ],
  "cx-rollout-ramp-crash-gate": [
    "crashes",
    "max_bps",
    "sessions"
  ],
  "cx-sprint-ready-gate-audit": [
    "ready_n",
    "tickets",
    "unest_n"
  ],
  "cx-sprint-scope-creep-delta": [
    "added_pts",
    "done_pts",
    "start_pts"
  ],
  "cx-status-component-owner-map": [
    "catalog_spec",
    "status_spec"
  ],
  "cx-support-area-arr-trend": [
    "arr_kusd",
    "esc_n",
    "tickets_n"
  ],
  "cx-usability-seq-task-rollup": [
    "pass_n",
    "runs_n",
    "seq_sum"
  ],
  "cx-usage-meter-invoice-tie": [
    "inv_usd",
    "meter_usd",
    "tol_usd"
  ],
  "cx-uxr-participant-payout-tie": [
    "attended",
    "card_usd",
    "paid_cnt"
  ],
  "cx-vpat-jira-gap-tracker": [
    "crit_n",
    "open_a",
    "open_aa"
  ],
  "onet-574-prepare-schedules-assign-duties-subordinates": [
    "filled_n",
    "shifts_n",
    "staff_n"
  ],
  "onet-577-review-contents-written-orders-adherence": [
    "cited_n",
    "ok_cnt",
    "orders_n"
  ],
  "onet-579-prepare-news-releases-respond-police": [
    "answered",
    "inqs_n",
    "rel_sent"
  ],
  "onet-9455-record-report-job-findings-transactions": [
    "disc_n",
    "logged_n",
    "txns_n"
  ],
  "roadmap-quarter-overcommit": [
    "cap_wks",
    "eng_wks",
    "squads_n"
  ],
  "sprint-capacity-plan": [
    "plan_pts",
    "pto_pct",
    "vel_pts"
  ],
  "user-release-notes-filter": [
    "chore_prs",
    "prs_n",
    "user_prs"
  ]
}.items()}
CSV_MODES = {}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)
    csv_int = staticmethod(_csv_int)
    csv_bool = staticmethod(_csv_bool)
    parse_csv = staticmethod(_parse_strict_csv)

    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}

_H = _HelperNS()

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _check_envelope(tid, {})
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    ROUTES = {
        "rel_fz": "cx-release-train-freeze-ics",
        "rsp_bp": "cx-responsive-breakpoint-qa",
        "rmp_dp": "cx-roadmap-dep-eta-conflict",
        "rlb_br": "cx-rollback-blast-radius-card",
        "rmp_cg": "cx-rollout-ramp-crash-gate",
    }

    def fn_check_rf(tid, d, u):
        from datetime import timedelta
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        t_raw, h_raw = d["train_spec"], d["holidays"]
        for txt in (t_raw, h_raw):
            if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
                return u.inv(tid, "bad_input")
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
                return u.inv(tid, "bad_input")
            st = txt.strip()
            if len(st) < 1 or len(st) > 2000:
                return u.inv(tid, "bad_input")
        mp = {}
        for seg in t_raw.strip().split(";"):
            sg = seg.strip()
            pos = sg.find("=")
            if pos <= 0:
                return u.inv(tid, "bad_input")
            fk, fv = sg[:pos].strip(), sg[pos + 1 :].strip()
            if not fk or not fv or fk in mp:
                return u.inv(tid, "bad_input")
            mp[fk] = fv
        if len(mp) != 3 or not all(k in mp for k in ("start", "trains", "freeze_before")):
            return u.inv(tid, "bad_input")
        s0 = u.parse_date(mp["start"])
        tr_n = u.csv_int(mp["trains"], 1, 12)
        f_d = u.csv_int(mp["freeze_before"], 1, 5)
        if s0 is None or tr_n is None or f_d is None:
            return u.inv(tid, "bad_input")
        hols = set()
        hb = h_raw.strip()
        if hb != "none":
            toks = hb.split(",")
            if len(toks) > 50:
                return u.inv(tid, "bad_input")
            for tok in toks:
                tk = tok.strip()
                dt = u.parse_date(tk)
                if dt is None:
                    return u.inv(tid, "bad_input")
                hols.add(dt)
        ev_list = []
        sh_cnt = 0
        f0 = None
        d_last = None
        for idx in range(tr_n):
            d_nom = s0 + timedelta(days=idx * 14)
            d_act = d_nom
            while d_act.weekday() in (5, 6) or d_act in hols:
                d_act = d_act - timedelta(days=1)
            if d_act != d_nom:
                sh_cnt += 1
            f_nom = d_act - timedelta(days=f_d)
            f_act = f_nom
            while f_act.weekday() in (5, 6) or f_act in hols:
                f_act = f_act - timedelta(days=1)
            if f_act != f_nom:
                sh_cnt += 1
            if idx == 0:
                f0 = f_act
            d_last = d_act
            ev_list.append(f"DTSTART={f_act.year:04d}{f_act.month:02d}{f_act.day:02d};SUMMARY=freeze-T{idx + 1}")
            ev_list.append(f"DTSTART={d_act.year:04d}{d_act.month:02d}{d_act.day:02d};SUMMARY=deploy-T{idx + 1}")
        return {
            "task_id": tid,
            "status": "valid",
            "train_count": tr_n,
            "shifted_count": sh_cnt,
            "first_freeze": f0.isoformat(),
            "last_deploy": d_last.isoformat(),
            "ics_events": ev_list,
            "clean_cadence": sh_cnt == 0,
        }

    def fn_check_rb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["nodes_n"], 1, 5000)
        o = u.int_in(d["ovfl_n"], 0, 5000)
        s = u.int_in(d["small_tap"], 0, 5000)
        if any(x is None for x in (n, o, s)) or o > n or s > n:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "clean_nodes": n - o,
            "layout_ok": not (o > 0 or s > 0),
        }

    def fn_check_rd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["dep_day"], 1, 365)
        b = u.int_in(d["task_day"], 1, 365)
        f = u.int_in(d["buf_days"], 0, 60)
        if any(x is None for x in (a, b, f)):
            return u.inv(tid, "bad_input")
        gap = b - a
        return {
            "task_id": tid,
            "status": "valid",
            "slack_days": gap,
            "eta_ok": not (gap < f),
        }

    def fn_check_rr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tot_users"], 1, 10000000)
        h = u.int_in(d["hit_users"], 0, 10000000)
        s = u.int_in(d["sev_lvl"], 1, 20)
        if any(x is None for x in (t, h, s)) or h > t:
            return u.inv(tid, "bad_input")
        bps = rhe(h * 10000, t)
        rb = False
        if bps >= 500 or s >= 3:
            rb = True
        return {
            "task_id": tid,
            "status": "valid",
            "hit_bps": bps,
            "must_rollback": rb,
        }

    def fn_check_rc(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sessions"], 1, 10000000)
        c = u.int_in(d["crashes"], 0, 10000000)
        m = u.int_in(d["max_bps"], 1, 5000)
        if any(x is None for x in (s, c, m)) or c > s:
            return u.inv(tid, "bad_input")
        bps = rhe(c * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "crash_bps": bps,
            "ramp_go": not (bps > m),
        }

    CHECK_FNS = {
        "cx-release-train-freeze-ics": fn_check_rf,
        "cx-responsive-breakpoint-qa": fn_check_rb,
        "cx-roadmap-dep-eta-conflict": fn_check_rd,
        "cx-rollback-blast-radius-card": fn_check_rr,
        "cx-rollout-ramp-crash-gate": fn_check_rc,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "spr_rd": "cx-sprint-ready-gate-audit",
        "scp_cr": "cx-sprint-scope-creep-delta",
        "sts_ow": "cx-status-component-owner-map",
        "sup_ar": "cx-support-area-arr-trend",
        "ux_seq": "cx-usability-seq-task-rollup",
    }

    def fn_check_sr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tickets"], 1, 500)
        r = u.int_in(d["ready_n"], 0, 500)
        e = u.int_in(d["unest_n"], 0, 500)
        if any(x is None for x in (t, r, e)) or r > t or e > t:
            return u.inv(tid, "bad_input")
        gap = t - r
        bps = rhe(r * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "not_ready": gap,
            "ready_bps": bps,
            "gate_pass": not (gap > 0 or e > 0),
        }

    def fn_check_sc(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["start_pts"], 1, 2000)
        a = u.int_in(d["added_pts"], 0, 2000)
        p = u.int_in(d["done_pts"], 0, 4000)
        if any(x is None for x in (s, a, p)) or p > s + a:
            return u.inv(tid, "bad_input")
        tot = s + a
        bps = rhe(a * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "final_pts": tot,
            "creep_bps": bps,
            "high_creep": bps >= 1501,
        }

    def fn_check_so(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        c_raw, s_raw = d["catalog_spec"], d["status_spec"]
        for txt in (c_raw, s_raw):
            if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
                return u.inv(tid, "bad_input")
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
                return u.inv(tid, "bad_input")
            st = txt.strip()
            if len(st) < 1 or len(st) > 2000:
                return u.inv(tid, "bad_input")
        owners = {}
        c_chunks = c_raw.strip().split("|")
        if len(c_chunks) > 200:
            return u.inv(tid, "bad_input")
        for ch in c_chunks:
            c = ch.strip()
            if not c:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in c.split(";"):
                t = tok.strip()
                pos = t.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                if not fk or not fv or fk in mp:
                    return u.inv(tid, "bad_input")
                mp[fk] = fv
            if len(mp) != 2 or "svc" not in mp or "owner" not in mp:
                return u.inv(tid, "bad_input")
            sv, ow = mp["svc"], mp["owner"]
            if len(sv) > 40 or len(ow) > 40 or " " in sv or " " in ow or sv in owners:
                return u.inv(tid, "bad_input")
            owners[sv] = ow
        s_chunks = s_raw.strip().split("|")
        if len(s_chunks) > 200:
            return u.inv(tid, "bad_input")
        comps = set()
        mapped = []
        unowned = []
        pub_un = []
        for ch in s_chunks:
            c = ch.strip()
            if not c:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in c.split(";"):
                t = tok.strip()
                pos = t.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                if not fk or not fv or fk in mp:
                    return u.inv(tid, "bad_input")
                mp[fk] = fv
            if len(mp) != 3 or not all(k in mp for k in ("comp", "svc", "pub")):
                return u.inv(tid, "bad_input")
            cp, sv = mp["comp"], mp["svc"]
            is_pub = u.csv_bool(mp["pub"])
            if is_pub is None or len(cp) > 40 or len(sv) > 40 or " " in cp or " " in sv or cp in comps:
                return u.inv(tid, "bad_input")
            comps.add(cp)
            ow = owners.get(sv, "none")
            if ow == "none":
                unowned.append(cp)
                if is_pub:
                    pub_un.append(cp)
            else:
                mapped.append(cp + "->" + ow)
        n_c = len(comps)
        n_o = len(mapped)
        return {
            "task_id": tid,
            "status": "valid",
            "comp_count": n_c,
            "owned_count": n_o,
            "own_bps": rhe(n_o * 10000, n_c),
            "owner_map": sorted(mapped),
            "orphan_comps": sorted(unowned),
            "public_gaps": sorted(pub_un),
            "map_complete": len(unowned) == 0,
        }

    def fn_check_sa(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tickets_n"], 1, 100000)
        a = u.int_in(d["arr_kusd"], 1, 1000000)
        e = u.int_in(d["esc_n"], 0, 100000)
        if any(x is None for x in (t, a, e)) or e > t:
            return u.inv(tid, "bad_input")
        bps = rhe(e * 10000, t)
        hot = False
        if bps >= 2000 and a >= 100:
            hot = True
        return {
            "task_id": tid,
            "status": "valid",
            "esc_bps": bps,
            "hot_module": hot,
        }

    def fn_check_us(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["runs_n"], 1, 5000)
        p = u.int_in(d["pass_n"], 0, 5000)
        s = u.int_in(d["seq_sum"], 1, 35000)
        if any(x is None for x in (r, p, s)) or p > r or s < r or s > 7 * r:
            return u.inv(tid, "bad_input")
        bps = rhe(p * 10000, r)
        avg = rhe(s * 10, r)
        ok = False
        if bps >= 8000 and avg >= 55:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": bps,
            "avg_seq_x10": avg,
            "bench_met": ok,
        }

    CHECK_FNS = {
        "cx-sprint-ready-gate-audit": fn_check_sr,
        "cx-sprint-scope-creep-delta": fn_check_sc,
        "cx-status-component-owner-map": fn_check_so,
        "cx-support-area-arr-trend": fn_check_sa,
        "cx-usability-seq-task-rollup": fn_check_us,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "mtr_iv": "cx-usage-meter-invoice-tie",
        "uxr_py": "cx-uxr-participant-payout-tie",
        "vpt_gp": "cx-vpat-jira-gap-tracker",
        "qtr_oc": "roadmap-quarter-overcommit",
        "spr_cp": "sprint-capacity-plan",
    }

    def fn_check_mi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["meter_usd"], 0, 10000000)
        i = u.int_in(d["inv_usd"], 0, 10000000)
        t = u.int_in(d["tol_usd"], 0, 50000)
        if any(x is None for x in (m, i, t)):
            return u.inv(tid, "bad_input")
        gap = abs(m - i)
        return {
            "task_id": tid,
            "status": "valid",
            "diff_usd": gap,
            "tied_ok": not (gap > t),
        }

    def fn_check_up(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["attended"], 1, 2000)
        c = u.int_in(d["card_usd"], 5, 1000)
        p = u.int_in(d["paid_cnt"], 0, 2000)
        if any(x is None for x in (a, c, p)) or p > a:
            return u.inv(tid, "bad_input")
        rem = a - p
        return {
            "task_id": tid,
            "status": "valid",
            "unpaid_n": rem,
            "batch_usd": c * a,
            "all_paid": not (rem > 0),
        }

    def fn_check_vg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["crit_n"], 1, 200)
        a = u.int_in(d["open_a"], 0, 200)
        b = u.int_in(d["open_aa"], 0, 200)
        if any(x is None for x in (c, a, b)) or (a + b) > c:
            return u.inv(tid, "bad_input")
        tot = a + b
        return {
            "task_id": tid,
            "status": "valid",
            "open_tot": tot,
            "vpat_go": not (tot > 0),
        }

    def fn_check_qo(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["eng_wks"], 1, 5000)
        c = u.int_in(d["cap_wks"], 1, 5000)
        s = u.int_in(d["squads_n"], 1, 100)
        if any(x is None for x in (e, c, s)):
            return u.inv(tid, "bad_input")
        bps = rhe(e * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "util_bps": bps,
            "overcommit": c < e,
        }

    def fn_check_sp(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vel_pts"], 1, 2000)
        p = u.int_in(d["pto_pct"], 0, 90)
        l = u.int_in(d["plan_pts"], 0, 3000)
        if any(x is None for x in (v, p, l)):
            return u.inv(tid, "bad_input")
        cap = rhe(v * (100 - p), 100)
        return {
            "task_id": tid,
            "status": "valid",
            "avail_pts": cap,
            "safe_plan": not (l > cap),
        }

    CHECK_FNS = {
        "cx-usage-meter-invoice-tie": fn_check_mi,
        "cx-uxr-participant-payout-tie": fn_check_up,
        "cx-vpat-jira-gap-tracker": fn_check_vg,
        "roadmap-quarter-overcommit": fn_check_qo,
        "sprint-capacity-plan": fn_check_sp,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "rel_nt": "user-release-notes-filter",
        "sch_as": "onet-574-prepare-schedules-assign-duties-subordinates",
        "ord_rv": "onet-577-review-contents-written-orders-adherence",
        "nws_rl": "onet-579-prepare-news-releases-respond-police",
        "job_fd": "onet-9455-record-report-job-findings-transactions",
    }

    def fn_check_rn(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["prs_n"], 1, 5000)
        f = u.int_in(d["user_prs"], 0, 5000)
        c = u.int_in(d["chore_prs"], 0, 5000)
        if any(x is None for x in (p, f, c)) or (f + c) > p:
            return u.inv(tid, "bad_input")
        rem = p - (f + c)
        bps = rhe(f * 10000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "other_prs": rem,
            "user_bps": bps,
            "has_notes": f != 0,
        }

    def fn_check_sh(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["shifts_n"], 1, 5000)
        f = u.int_in(d["filled_n"], 0, 5000)
        s = u.int_in(d["staff_n"], 1, 1000)
        if any(x is None for x in (n, f, s)) or f > n:
            return u.inv(tid, "bad_input")
        gap = n - f
        avg = rhe(f, s)
        return {
            "task_id": tid,
            "status": "valid",
            "open_shifts": gap,
            "per_staff": avg,
            "fully_staffed": not (gap > 0),
        }

    def fn_check_or(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["orders_n"], 1, 10000)
        k = u.int_in(d["ok_cnt"], 0, 10000)
        c = u.int_in(d["cited_n"], 0, 10000)
        if any(x is None for x in (o, k, c)) or k > o or c > o:
            return u.inv(tid, "bad_input")
        bad = o - k
        bps = rhe(k * 10000, o)
        return {
            "task_id": tid,
            "status": "valid",
            "flag_cnt": bad,
            "pass_bps": bps,
            "all_adhere": not (bad > 0),
        }

    def fn_check_nr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        q = u.int_in(d["inqs_n"], 1, 10000)
        a = u.int_in(d["answered"], 0, 10000)
        r = u.int_in(d["rel_sent"], 0, 1000)
        if any(x is None for x in (q, a, r)) or a > q:
            return u.inv(tid, "bad_input")
        left = q - a
        bps = rhe(a * 10000, q)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_n": left,
            "resp_bps": bps,
            "inbox_zero": not (left > 0),
        }

    def fn_check_jf(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["txns_n"], 1, 100000)
        l = u.int_in(d["logged_n"], 0, 100000)
        s = u.int_in(d["disc_n"], 0, 100000)
        if any(x is None for x in (t, l, s)) or l > t or s > t:
            return u.inv(tid, "bad_input")
        gap = t - l
        bps = rhe(s * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged_n": gap,
            "disc_bps": bps,
            "ledger_ok": not (gap > 0 or s > 0),
        }

    CHECK_FNS = {
        "user-release-notes-filter": fn_check_rn,
        "onet-574-prepare-schedules-assign-duties-subordinates": fn_check_sh,
        "onet-577-review-contents-written-orders-adherence": fn_check_or,
        "onet-579-prepare-news-releases-respond-police": fn_check_nr,
        "onet-9455-record-report-job-findings-transactions": fn_check_jf,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Biweekly release cadence + company holidays to code-freeze & deploy .ics pack": "cx-release-train-freeze-ics",
  "Playwright layout bounding-box dump across 390/768/1280px to overflow & tap QA": "cx-responsive-breakpoint-qa",
  "Quarterly multi-team roadmap milestones + dependency dates to ETA collision": "cx-roadmap-dep-eta-conflict",
  "Production release incident telemetry JSON to impacted users & rollback brief": "cx-rollback-blast-radius-card",
  "Progressive 1%->10%->50%->100% rollout telemetry JSON to automatic ramp gate": "cx-rollout-ramp-crash-gate",
  "Next-sprint candidate tickets JSON to Definition-of-Ready completeness check": "cx-sprint-ready-gate-audit",
  "Sprint day-0 commitment snapshot vs sprint-end Jira log to scope-creep delta": "cx-sprint-scope-creep-delta",
  "Service catalog YAML vs public Statuspage components JSON to owner & gap map": "cx-status-component-owner-map",
  "Monthly helpdesk tickets tagged by product module + account ARR to heat table": "cx-support-area-arr-trend",
  "Moderated usability test log (pass/fail, seconds, 1-7 SEQ) to benchmark JSON": "cx-usability-seq-task-rollup",
  "Raw API/compute metering events vs monthly customer usage invoices to tie-out": "cx-usage-meter-invoice-tie",
  "UX research interview screening & attendance log to incentive gift-card batch": "cx-uxr-participant-payout-tie",
  "WCAG 2.2 accessibility audit findings + Jira bug statuses to VPAT release gate": "cx-vpat-jira-gap-tracker",
  "Prepare work schedules and assign duties to subordinates": "onet-574-prepare-schedules-assign-duties-subordinates",
  "Review contents of written orders to ensure adherence to legal requirements": "onet-577-review-contents-written-orders-adherence",
  "Prepare news releases and respond to police correspondence": "onet-579-prepare-news-releases-respond-police",
  "Record and report job-related activities, findings, transactions, violations, discrepancies, and decisions": "onet-9455-record-report-job-findings-transactions",
  "Quarterly initiatives + eng-week estimates to squad overload audit": "roadmap-quarter-overcommit",
  "Team PTO/holidays + velocity + backlog points to overcommit-safe sprint": "sprint-capacity-plan",
  "Merged PR list to user-facing vs internal-chore release-notes split": "user-release-notes-filter"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            _under_keys = sorted(k for k in raw_pay if isinstance(k, str) and k.startswith("__"))
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if _under_keys:
                hints.append("Underscore-prefixed memo keys (" + ", ".join(_under_keys) + ") are ordinary data fields: copy them verbatim and never drop them.")
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
    ap = argparse.ArgumentParser()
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
