#!/usr/bin/env python3
"""Deterministic renderer for cx-release-train-freeze-ics."""
from __future__ import annotations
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
import sys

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

    def fn_render_rf(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ts, hs = d["train_spec"], d["holidays"]
        for raw in (ts, hs):
            if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
                return u.inv(tid, "bad_input")
        kv = {}
        for part in ts.strip().split(";"):
            part = part.strip()
            if "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"start", "trains", "freeze_before"}:
            return u.inv(tid, "bad_input")
        start_dt = u.parse_date(kv["start"])
        trains = u.csv_int(kv["trains"], 1, 12)
        fb = u.csv_int(kv["freeze_before"], 1, 5)
        if start_dt is None or trains is None or fb is None:
            return u.inv(tid, "bad_input")
        hol_set = set()
        hstr = hs.strip()
        if hstr != "none":
            hparts = [p.strip() for p in hstr.split(",")]
            if len(hparts) > 50 or any(not p for p in hparts):
                return u.inv(tid, "bad_input")
            for hp in hparts:
                hd = u.parse_date(hp)
                if hd is None:
                    return u.inv(tid, "bad_input")
                hol_set.add(hd)
        events = []
        shifted = 0
        first_frz = None
        last_dep = None
        for i in range(trains):
            nom_dep = start_dt + timedelta(days=14 * i)
            dep = nom_dep
            while dep.weekday() >= 5 or dep in hol_set:
                dep -= timedelta(days=1)
            if dep != nom_dep:
                shifted += 1
            nom_frz = dep - timedelta(days=fb)
            frz = nom_frz
            while frz.weekday() >= 5 or frz in hol_set:
                frz -= timedelta(days=1)
            if frz != nom_frz:
                shifted += 1
            if first_frz is None:
                first_frz = frz
            last_dep = dep
            events.append(f"DTSTART={frz.strftime('%Y%m%d')};SUMMARY=freeze-T{i + 1}")
            events.append(f"DTSTART={dep.strftime('%Y%m%d')};SUMMARY=deploy-T{i + 1}")
        return {
            "task_id": tid,
            "status": "valid",
            "train_count": trains,
            "shifted_count": shifted,
            "first_freeze": first_frz.isoformat(),
            "last_deploy": last_dep.isoformat(),
            "ics_events": events,
            "clean_cadence": shifted == 0,
        }

    def fn_render_rb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nd = u.int_in(d["nodes_n"], 1, 5000)
        ov = u.int_in(d["ovfl_n"], 0, 5000)
        st = u.int_in(d["small_tap"], 0, 5000)
        if None in (nd, ov, st) or ov > nd or st > nd:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "clean_nodes": nd - ov,
            "layout_ok": ov == 0 and st == 0,
        }

    def fn_render_rd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dd = u.int_in(d["dep_day"], 1, 365)
        td = u.int_in(d["task_day"], 1, 365)
        bf = u.int_in(d["buf_days"], 0, 60)
        if None in (dd, td, bf):
            return u.inv(tid, "bad_input")
        sl = td - dd
        return {
            "task_id": tid,
            "status": "valid",
            "slack_days": sl,
            "eta_ok": sl >= bf,
        }

    def fn_render_rr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tu = u.int_in(d["tot_users"], 1, 10000000)
        hu = u.int_in(d["hit_users"], 0, 10000000)
        sv = u.int_in(d["sev_lvl"], 1, 20)
        if None in (tu, hu, sv) or hu > tu:
            return u.inv(tid, "bad_input")
        hb = u.div_he(hu * 10000, tu)
        return {
            "task_id": tid,
            "status": "valid",
            "hit_bps": hb,
            "must_rollback": hb >= 500 or sv >= 3,
        }

    def fn_render_rc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["sessions"], 1, 10000000)
        cr = u.int_in(d["crashes"], 0, 10000000)
        mb = u.int_in(d["max_bps"], 1, 5000)
        if None in (sn, cr, mb) or cr > sn:
            return u.inv(tid, "bad_input")
        cb = u.div_he(cr * 10000, sn)
        return {
            "task_id": tid,
            "status": "valid",
            "crash_bps": cb,
            "ramp_go": cb <= mb,
        }

    RENDER_FNS = {
        "cx-release-train-freeze-ics": fn_render_rf,
        "cx-responsive-breakpoint-qa": fn_render_rb,
        "cx-roadmap-dep-eta-conflict": fn_render_rd,
        "cx-rollback-blast-radius-card": fn_render_rr,
        "cx-rollout-ramp-crash-gate": fn_render_rc,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "spr_rd": "cx-sprint-ready-gate-audit",
        "scp_cr": "cx-sprint-scope-creep-delta",
        "sts_ow": "cx-status-component-owner-map",
        "sup_ar": "cx-support-area-arr-trend",
        "ux_seq": "cx-usability-seq-task-rollup",
    }

    def fn_render_sr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tk = u.int_in(d["tickets"], 1, 500)
        rd = u.int_in(d["ready_n"], 0, 500)
        ue = u.int_in(d["unest_n"], 0, 500)
        if None in (tk, rd, ue) or rd > tk or ue > tk:
            return u.inv(tid, "bad_input")
        nr = tk - rd
        return {
            "task_id": tid,
            "status": "valid",
            "not_ready": nr,
            "ready_bps": u.div_he(rd * 10000, tk),
            "gate_pass": nr == 0 and ue == 0,
        }

    def fn_render_sc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["start_pts"], 1, 2000)
        ap = u.int_in(d["added_pts"], 0, 2000)
        dp = u.int_in(d["done_pts"], 0, 4000)
        if None in (sp, ap, dp) or dp > (sp + ap):
            return u.inv(tid, "bad_input")
        cb = u.div_he(ap * 10000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "final_pts": sp + ap,
            "creep_bps": cb,
            "high_creep": cb > 1500,
        }

    def fn_render_so(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cs, ss = d["catalog_spec"], d["status_spec"]
        for raw in (cs, ss):
            if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
                return u.inv(tid, "bad_input")
            if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
                return u.inv(tid, "bad_input")
        cat = {}
        crecs = [p.strip() for p in cs.strip().split("|")]
        if not crecs or len(crecs) > 200 or any(not p for p in crecs):
            return u.inv(tid, "bad_input")
        for rec in crecs:
            kv = {}
            for part in rec.split(";"):
                part = part.strip()
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"svc", "owner"}:
                return u.inv(tid, "bad_input")
            sv, ow = kv["svc"], kv["owner"]
            if len(sv) > 40 or len(ow) > 40 or " " in sv or " " in ow or sv in cat:
                return u.inv(tid, "bad_input")
            cat[sv] = ow
        srecs = [p.strip() for p in ss.strip().split("|")]
        if not srecs or len(srecs) > 200 or any(not p for p in srecs):
            return u.inv(tid, "bad_input")
        seen_c = set()
        omap = []
        orphans = []
        pgaps = []
        for rec in srecs:
            kv = {}
            for part in rec.split(";"):
                part = part.strip()
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"comp", "svc", "pub"}:
                return u.inv(tid, "bad_input")
            cp, sv = kv["comp"], kv["svc"]
            pb = u.csv_bool(kv["pub"])
            if pb is None or len(cp) > 40 or len(sv) > 40 or " " in cp or " " in sv or cp in seen_c:
                return u.inv(tid, "bad_input")
            seen_c.add(cp)
            ow = cat.get(sv, "none")
            if ow == "none":
                orphans.append(cp)
                if pb:
                    pgaps.append(cp)
            else:
                omap.append(f"{cp}->{ow}")
        tot = len(seen_c)
        own_n = len(omap)
        return {
            "task_id": tid,
            "status": "valid",
            "comp_count": tot,
            "owned_count": own_n,
            "own_bps": u.div_he(own_n * 10000, tot),
            "owner_map": sorted(omap),
            "orphan_comps": sorted(orphans),
            "public_gaps": sorted(pgaps),
            "map_complete": len(orphans) == 0,
        }

    def fn_render_sa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tickets_n"], 1, 100000)
        ar = u.int_in(d["arr_kusd"], 1, 1000000)
        es = u.int_in(d["esc_n"], 0, 100000)
        if None in (tn, ar, es) or es > tn:
            return u.inv(tid, "bad_input")
        eb = u.div_he(es * 10000, tn)
        return {
            "task_id": tid,
            "status": "valid",
            "esc_bps": eb,
            "hot_module": eb >= 2000 and ar >= 100,
        }

    def fn_render_us(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["runs_n"], 1, 5000)
        pn = u.int_in(d["pass_n"], 0, 5000)
        sq = u.int_in(d["seq_sum"], 1, 35000)
        if None in (rn, pn, sq) or pn > rn or sq > rn * 7 or sq < rn:
            return u.inv(tid, "bad_input")
        pb = u.div_he(pn * 10000, rn)
        av = u.div_he(sq * 10, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pb,
            "avg_seq_x10": av,
            "bench_met": pb >= 8000 and av >= 55,
        }

    RENDER_FNS = {
        "cx-sprint-ready-gate-audit": fn_render_sr,
        "cx-sprint-scope-creep-delta": fn_render_sc,
        "cx-status-component-owner-map": fn_render_so,
        "cx-support-area-arr-trend": fn_render_sa,
        "cx-usability-seq-task-rollup": fn_render_us,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "mtr_iv": "cx-usage-meter-invoice-tie",
        "uxr_py": "cx-uxr-participant-payout-tie",
        "vpt_gp": "cx-vpat-jira-gap-tracker",
        "qtr_oc": "roadmap-quarter-overcommit",
        "spr_cp": "sprint-capacity-plan",
    }

    def fn_render_mi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mt = u.int_in(d["meter_usd"], 0, 10000000)
        iv = u.int_in(d["inv_usd"], 0, 10000000)
        tl = u.int_in(d["tol_usd"], 0, 50000)
        if None in (mt, iv, tl):
            return u.inv(tid, "bad_input")
        df = mt - iv if mt >= iv else iv - mt
        return {
            "task_id": tid,
            "status": "valid",
            "diff_usd": df,
            "tied_ok": df <= tl,
        }

    def fn_render_up(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["attended"], 1, 2000)
        cu = u.int_in(d["card_usd"], 5, 1000)
        pc = u.int_in(d["paid_cnt"], 0, 2000)
        if None in (at, cu, pc) or pc > at:
            return u.inv(tid, "bad_input")
        un = at - pc
        return {
            "task_id": tid,
            "status": "valid",
            "unpaid_n": un,
            "batch_usd": at * cu,
            "all_paid": un == 0,
        }

    def fn_render_vg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["crit_n"], 1, 200)
        oa = u.int_in(d["open_a"], 0, 200)
        o2 = u.int_in(d["open_aa"], 0, 200)
        if None in (cr, oa, o2) or (oa + o2) > cr:
            return u.inv(tid, "bad_input")
        ot = oa + o2
        return {
            "task_id": tid,
            "status": "valid",
            "open_tot": ot,
            "vpat_go": ot == 0,
        }

    def fn_render_qo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ew = u.int_in(d["eng_wks"], 1, 5000)
        cw = u.int_in(d["cap_wks"], 1, 5000)
        sq = u.int_in(d["squads_n"], 1, 100)
        if None in (ew, cw, sq):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "util_bps": u.div_he(ew * 10000, cw),
            "overcommit": ew > cw,
        }

    def fn_render_sp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vp = u.int_in(d["vel_pts"], 1, 2000)
        pt = u.int_in(d["pto_pct"], 0, 90)
        pl = u.int_in(d["plan_pts"], 0, 3000)
        if None in (vp, pt, pl):
            return u.inv(tid, "bad_input")
        av = u.div_he(vp * (100 - pt), 100)
        return {
            "task_id": tid,
            "status": "valid",
            "avail_pts": av,
            "safe_plan": pl <= av,
        }

    RENDER_FNS = {
        "cx-usage-meter-invoice-tie": fn_render_mi,
        "cx-uxr-participant-payout-tie": fn_render_up,
        "cx-vpat-jira-gap-tracker": fn_render_vg,
        "roadmap-quarter-overcommit": fn_render_qo,
        "sprint-capacity-plan": fn_render_sp,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "rel_nt": "user-release-notes-filter",
        "sch_as": "onet-574-prepare-schedules-assign-duties-subordinates",
        "ord_rv": "onet-577-review-contents-written-orders-adherence",
        "nws_rl": "onet-579-prepare-news-releases-respond-police",
        "job_fd": "onet-9455-record-report-job-findings-transactions",
    }

    def fn_render_rn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prs_n"], 1, 5000)
        up = u.int_in(d["user_prs"], 0, 5000)
        cp = u.int_in(d["chore_prs"], 0, 5000)
        if None in (pr, up, cp) or (up + cp) > pr:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "other_prs": pr - up - cp,
            "user_bps": u.div_he(up * 10000, pr),
            "has_notes": up > 0,
        }

    def fn_render_sh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shifts_n"], 1, 5000)
        fl = u.int_in(d["filled_n"], 0, 5000)
        st = u.int_in(d["staff_n"], 1, 1000)
        if None in (sh, fl, st) or fl > sh:
            return u.inv(tid, "bad_input")
        op = sh - fl
        return {
            "task_id": tid,
            "status": "valid",
            "open_shifts": op,
            "per_staff": u.div_he(fl, st),
            "fully_staffed": op == 0,
        }

    def fn_render_or(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        od = u.int_in(d["orders_n"], 1, 10000)
        ok = u.int_in(d["ok_cnt"], 0, 10000)
        ct = u.int_in(d["cited_n"], 0, 10000)
        if None in (od, ok, ct) or ok > od or ct > od:
            return u.inv(tid, "bad_input")
        fl = od - ok
        return {
            "task_id": tid,
            "status": "valid",
            "flag_cnt": fl,
            "pass_bps": u.div_he(ok * 10000, od),
            "all_adhere": fl == 0,
        }

    def fn_render_nr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        iq = u.int_in(d["inqs_n"], 1, 10000)
        an = u.int_in(d["answered"], 0, 10000)
        rl = u.int_in(d["rel_sent"], 0, 1000)
        if None in (iq, an, rl) or an > iq:
            return u.inv(tid, "bad_input")
        pn = iq - an
        return {
            "task_id": tid,
            "status": "valid",
            "pending_n": pn,
            "resp_bps": u.div_he(an * 10000, iq),
            "inbox_zero": pn == 0,
        }

    def fn_render_jf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tx = u.int_in(d["txns_n"], 1, 100000)
        lg = u.int_in(d["logged_n"], 0, 100000)
        ds = u.int_in(d["disc_n"], 0, 100000)
        if None in (tx, lg, ds) or lg > tx or ds > tx:
            return u.inv(tid, "bad_input")
        ul = tx - lg
        return {
            "task_id": tid,
            "status": "valid",
            "unlogged_n": ul,
            "disc_bps": u.div_he(ds * 10000, tx),
            "ledger_ok": ul == 0 and ds == 0,
        }

    RENDER_FNS = {
        "user-release-notes-filter": fn_render_rn,
        "onet-574-prepare-schedules-assign-duties-subordinates": fn_render_sh,
        "onet-577-review-contents-written-orders-adherence": fn_render_or,
        "onet-579-prepare-news-releases-respond-police": fn_render_nr,
        "onet-9455-record-report-job-findings-transactions": fn_render_jf,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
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
