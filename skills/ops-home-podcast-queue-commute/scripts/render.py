#!/usr/bin/env python3
"""Deterministic renderer for ops-home-podcast-queue-commute."""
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
  "ops-home-podcast-queue-commute": "ops-home-podcast-queue-commute",
  "ops-home-pool-chemistry-dose": "ops-home-pool-chemistry-dose",
  "ops-home-rain-barrel-drip-timer": "ops-home-rain-barrel-drip-timer",
  "ops-home-recipe-servings-scale": "ops-home-recipe-servings-scale",
  "ops-home-rv-weight-payload-check": "ops-home-rv-weight-payload-check",
  "ops-home-school-calendar-merge": "ops-home-school-calendar-merge",
  "ops-home-soil-compost-cn-ratio": "ops-home-soil-compost-cn-ratio",
  "ops-home-water-softener-salt-log": "ops-home-water-softener-salt-log",
  "pet-vet-vaccine-ics": "pet-vet-vaccine-ics",
  "recurring-chores-ics": "recurring-chores-ics",
  "state-income-tax-prep": "state-income-tax-prep",
  "student-loan-plan-compare": "student-loan-plan-compare",
  "subscription-audit": "subscription-audit",
  "tax-form-intake-validate": "tax-form-intake-validate",
  "todo-prioritize": "todo-prioritize",
  "travel-itinerary-json": "travel-itinerary-json",
  "trial-expiry-cancel-ics": "trial-expiry-cancel-ics",
  "us-1040-tax-worksheet": "us-1040-tax-worksheet",
  "us-tax-authority-rule-refresh": "us-tax-authority-rule-refresh",
  "warranty-register": "warranty-register"
}
REQ_FIELDS = {
  "ops-home-podcast-queue-commute": [
    "comm_min",
    "ep_min",
    "spd_pct"
  ],
  "ops-home-pool-chemistry-dose": [
    "gallons",
    "cur_ppm",
    "tgt_ppm"
  ],
  "ops-home-rain-barrel-drip-timer": [
    "emit_gph",
    "area_sf",
    "tgt_gal"
  ],
  "ops-home-recipe-servings-scale": [
    "base_srv",
    "tgt_srv",
    "base_g"
  ],
  "ops-home-rv-weight-payload-check": [
    "pay_cap",
    "tongue_lb",
    "gear_lb"
  ],
  "ops-home-school-calendar-merge": [
    "events"
  ],
  "ops-home-soil-compost-cn-ratio": [
    "brown_lb",
    "green_lb",
    "tgt_ratio"
  ],
  "ops-home-water-softener-salt-log": [
    "grain_cap",
    "hard_gpg",
    "day_gal"
  ],
  "pet-vet-vaccine-ics": [
    "pet_name",
    "as_of_date",
    "records"
  ],
  "recurring-chores-ics": [
    "start_date",
    "weeks",
    "assignees",
    "chores"
  ],
  "state-income-tax-prep": [
    "taxable_usd",
    "rate_bps",
    "withheld_usd"
  ],
  "student-loan-plan-compare": [
    "bal_usd",
    "apr_bps",
    "agi_usd"
  ],
  "subscription-audit": [
    "subs_n",
    "mo_cents",
    "unused_n"
  ],
  "tax-form-intake-validate": [
    "wages_usd",
    "fed_wh",
    "forms_n"
  ],
  "todo-prioritize": [
    "tasks_n",
    "urg_imp",
    "delegate_n"
  ],
  "travel-itinerary-json": [
    "legs_n",
    "nights_n",
    "gaps_n"
  ],
  "trial-expiry-cancel-ics": [
    "as_of_date",
    "trials"
  ],
  "us-1040-tax-worksheet": [
    "gross_usd",
    "ded_usd",
    "cred_usd"
  ],
  "us-tax-authority-rule-refresh": [
    "rules_n",
    "updated_n",
    "stale_n"
  ],
  "warranty-register": [
    "term_mo",
    "used_mo",
    "item_usd"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ops-home-podcast-queue-commute": [
    "comm_min",
    "ep_min",
    "spd_pct"
  ],
  "ops-home-pool-chemistry-dose": [
    "cur_ppm",
    "gallons",
    "tgt_ppm"
  ],
  "ops-home-rain-barrel-drip-timer": [
    "area_sf",
    "emit_gph",
    "tgt_gal"
  ],
  "ops-home-recipe-servings-scale": [
    "base_g",
    "base_srv",
    "tgt_srv"
  ],
  "ops-home-rv-weight-payload-check": [
    "gear_lb",
    "pay_cap",
    "tongue_lb"
  ],
  "ops-home-school-calendar-merge": [
    "events"
  ],
  "ops-home-soil-compost-cn-ratio": [
    "brown_lb",
    "green_lb",
    "tgt_ratio"
  ],
  "ops-home-water-softener-salt-log": [
    "day_gal",
    "grain_cap",
    "hard_gpg"
  ],
  "pet-vet-vaccine-ics": [
    "as_of_date",
    "pet_name",
    "records"
  ],
  "recurring-chores-ics": [
    "assignees",
    "chores",
    "start_date",
    "weeks"
  ],
  "state-income-tax-prep": [
    "rate_bps",
    "taxable_usd",
    "withheld_usd"
  ],
  "student-loan-plan-compare": [
    "agi_usd",
    "apr_bps",
    "bal_usd"
  ],
  "subscription-audit": [
    "mo_cents",
    "subs_n",
    "unused_n"
  ],
  "tax-form-intake-validate": [
    "fed_wh",
    "forms_n",
    "wages_usd"
  ],
  "todo-prioritize": [
    "delegate_n",
    "tasks_n",
    "urg_imp"
  ],
  "travel-itinerary-json": [
    "gaps_n",
    "legs_n",
    "nights_n"
  ],
  "trial-expiry-cancel-ics": [
    "as_of_date",
    "trials"
  ],
  "us-1040-tax-worksheet": [
    "cred_usd",
    "ded_usd",
    "gross_usd"
  ],
  "us-tax-authority-rule-refresh": [
    "rules_n",
    "stale_n",
    "updated_n"
  ],
  "warranty-register": [
    "item_usd",
    "term_mo",
    "used_mo"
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
        "pod_cm": "ops-home-podcast-queue-commute",
        "pol_ch": "ops-home-pool-chemistry-dose",
        "drp_tm": "ops-home-rain-barrel-drip-timer",
        "rcp_sc": "ops-home-recipe-servings-scale",
        "rv_wt": "ops-home-rv-weight-payload-check",
    }

    def fn_render_pc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cm = u.int_in(d["comm_min"], 5, 600)
        em = u.int_in(d["ep_min"], 1, 1000)
        sp = u.int_in(d["spd_pct"], 50, 300)
        if None in (cm, em, sp):
            return u.inv(tid, "bad_input")
        pm = u.div_he(em * 100, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "play_min": pm,
            "slack_min": cm - pm,
            "fits_trip": pm <= cm,
        }

    def fn_render_pl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gl = u.int_in(d["gallons"], 500, 100000)
        cp = u.int_in(d["cur_ppm"], 0, 50)
        tp = u.int_in(d["tgt_ppm"], 0, 50)
        if None in (gl, cp, tp):
            return u.inv(tid, "bad_input")
        nd = tp - cp if tp > cp else 0
        return {
            "task_id": tid,
            "status": "valid",
            "need_ppm": nd,
            "dose_g": u.div_he(gl * nd * 38, 10000),
            "needs_dose": nd > 0,
        }

    def fn_render_dt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eg = u.int_in(d["emit_gph"], 1, 500)
        ar = u.int_in(d["area_sf"], 4, 10000)
        tg = u.int_in(d["tgt_gal"], 1, 5000)
        if None in (eg, ar, tg):
            return u.inv(tid, "bad_input")
        rm = u.div_he(tg * 60, eg)
        return {
            "task_id": tid,
            "status": "valid",
            "run_min": rm,
            "long_run": rm > 120,
        }

    def fn_render_rs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bs = u.int_in(d["base_srv"], 1, 100)
        ts = u.int_in(d["tgt_srv"], 1, 500)
        bg = u.int_in(d["base_g"], 1, 50000)
        if None in (bs, ts, bg):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "scaled_g": u.div_he(bg * ts, bs),
            "scaled_up": ts > bs,
        }

    def fn_render_rv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["pay_cap"], 500, 10000)
        tl = u.int_in(d["tongue_lb"], 0, 4000)
        gl = u.int_in(d["gear_lb"], 0, 8000)
        if None in (pc, tl, gl):
            return u.inv(tid, "bad_input")
        us = tl + gl
        return {
            "task_id": tid,
            "status": "valid",
            "used_lb": us,
            "rem_lb": pc - us,
            "safe_load": us <= pc,
        }

    RENDER_FNS = {
        "ops-home-podcast-queue-commute": fn_render_pc,
        "ops-home-pool-chemistry-dose": fn_render_pl,
        "ops-home-rain-barrel-drip-timer": fn_render_dt,
        "ops-home-recipe-servings-scale": fn_render_rs,
        "ops-home-rv-weight-payload-check": fn_render_rv,
    }
    return RENDER_FNS


def _init_b1():
    from datetime import timedelta

    ROUTES = {
        "sch_cl": "ops-home-school-calendar-merge",
        "cmp_cn": "ops-home-soil-compost-cn-ratio",
        "slt_lg": "ops-home-water-softener-salt-log",
        "pet_vx": "pet-vet-vaccine-ics",
        "chr_rt": "recurring-chores-ics",
    }

    def fn_render_sc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["events"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 30):
            return u.inv(tid, "bad_input")
        by_date_src = {}
        uniq = set()
        for r in rows:
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 3 or not ps[0] or not ps[2]:
                return u.inv(tid, "bad_input")
            dt = u.parse_date(ps[1])
            if dt is None:
                return u.inv(tid, "bad_input")
            ds = dt.isoformat()
            by_date_src.setdefault(ds, set()).add(ps[0])
            uniq.add((ds, ps[2]))
        conflicts = sorted(ds for ds, srcs in by_date_src.items() if len(srcs) >= 2)
        merged = sorted(uniq)
        ev_lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//SCHOOL-MERGE//EN"]
        for i, (ds, title) in enumerate(merged, 1):
            ev_lines.append("BEGIN:VEVENT")
            ev_lines.append(f"UID:sch-{i}")
            ev_lines.append(f"DTSTART;VALUE=DATE:{ds.replace('-', '')}")
            ev_lines.append(f"SUMMARY:{title}")
            ev_lines.append("END:VEVENT")
        ev_lines.append("END:VCALENDAR")
        res = {
            "task_id": tid,
            "status": "valid",
            "input_n": len(rows),
            "merged_n": len(merged),
            "conflict_n": len(conflicts),
            "conflict_dates": conflicts,
            "conflict_free": len(conflicts) == 0,
            "ics_text": "\n".join(ev_lines),
        }
        return res

    def fn_render_cm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        br = u.int_in(d["brown_lb"], 1, 5000)
        gr = u.int_in(d["green_lb"], 1, 5000)
        tg = u.int_in(d["tgt_ratio"], 20, 45)
        if None in (br, gr, tg):
            return u.inv(tid, "bad_input")
        ef = u.div_he(br * 60 + gr * 20, br + gr)
        df = ef - tg if ef >= tg else tg - ef
        return {
            "task_id": tid,
            "status": "valid",
            "eff_ratio": ef,
            "balanced": df <= 5,
        }

    def fn_render_sl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gc = u.int_in(d["grain_cap"], 10000, 120000)
        hg = u.int_in(d["hard_gpg"], 1, 100)
        dg = u.int_in(d["day_gal"], 20, 2000)
        if None in (gc, hg, dg):
            return u.inv(tid, "bad_input")
        gr = hg * dg
        rd = gc // gr
        return {
            "task_id": tid,
            "status": "valid",
            "day_grains": gr,
            "regen_days": rd,
            "short_cycle": rd < 7,
        }

    def fn_render_pv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pet = u.str_id(d["pet_name"], 32)
        as_of = u.parse_date(d["as_of_date"])
        raw = d["records"]
        if pet is None or as_of is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 20):
            return u.inv(tid, "bad_input")
        overdue = 0
        soon = 0
        ev = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//PET-VET//EN"]
        for i, r in enumerate(rows, 1):
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 3 or not ps[0] or not u.digits(ps[2]):
                return u.inv(tid, "bad_input")
            last_d = u.parse_date(ps[1])
            iv = int(ps[2])
            if last_d is None or not (7 <= iv <= 1095):
                return u.inv(tid, "bad_input")
            due = last_d + timedelta(days=iv)
            delta = (due - as_of).days
            if delta < 0:
                overdue += 1
            elif delta <= 30:
                soon += 1
            ev.append("BEGIN:VEVENT")
            ev.append(f"UID:pet-{i}")
            ev.append(f"DTSTART;VALUE=DATE:{due.strftime('%Y%m%d')}")
            ev.append(f"SUMMARY:{pet} {ps[0]} Due")
            ev.append("END:VEVENT")
        ev.append("END:VCALENDAR")
        res = {
            "task_id": tid,
            "status": "valid",
            "shots_n": len(rows),
            "overdue_n": overdue,
            "due_30d": soon,
            "all_current": overdue == 0,
            "ics_text": "\n".join(ev),
        }
        return res

    def fn_render_cr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sd = u.parse_date(d["start_date"])
        wks = u.int_in(d["weeks"], 1, 12)
        a_raw = d["assignees"]
        c_raw = d["chores"]
        if sd is None or wks is None or type(a_raw) is not str or type(c_raw) is not str:
            return u.inv(tid, "bad_input")
        for s in (a_raw, c_raw):
            if not s.isascii() or "\n" in s or "\r" in s or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return u.inv(tid, "bad_input")
        people = [x.strip() for x in a_raw.split("|") if x.strip()]
        chores = [x.strip() for x in c_raw.split("|") if x.strip()]
        if not (1 <= len(people) <= 12) or not (1 <= len(chores) <= 12) or len(set(people)) != len(people):
            return u.inv(tid, "bad_input")
        loads = {p: 0 for p in people}
        ev = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//CHORES//EN"]
        n_p = len(people)
        eid = 0
        for w in range(wks):
            day = sd + timedelta(days=w * 7)
            ymd = day.strftime("%Y%m%d")
            for ci, ch in enumerate(chores):
                eid += 1
                who = people[(w + ci) % n_p]
                loads[who] += 1
                ev.append("BEGIN:VEVENT")
                ev.append(f"UID:chr-{eid}")
                ev.append(f"DTSTART;VALUE=DATE:{ymd}")
                ev.append(f"SUMMARY:{ch} - {who}")
                ev.append("END:VEVENT")
        ev.append("END:VCALENDAR")
        mn_l = min(loads.values())
        mx_l = max(loads.values())
        res = {
            "task_id": tid,
            "status": "valid",
            "events_n": eid,
            "min_load": mn_l,
            "max_load": mx_l,
            "balanced": (mx_l - mn_l) <= 1,
            "ics_text": "\n".join(ev),
        }
        return res

    RENDER_FNS = {
        "ops-home-school-calendar-merge": fn_render_sc,
        "ops-home-soil-compost-cn-ratio": fn_render_cm,
        "ops-home-water-softener-salt-log": fn_render_sl,
        "pet-vet-vaccine-ics": fn_render_pv,
        "recurring-chores-ics": fn_render_cr,
    }
    return RENDER_FNS


def _init_b2():
    from datetime import timedelta

    ROUTES = {
        "tdo_pr": "todo-prioritize",
        "trv_it": "travel-itinerary-json",
        "trl_ex": "trial-expiry-cancel-ics",
        "war_rg": "warranty-register",
        "st_tx": "state-income-tax-prep",
    }

    def fn_render_tp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tasks_n"], 1, 500)
        ui = u.int_in(d["urg_imp"], 0, 500)
        dg = u.int_in(d["delegate_n"], 0, 500)
        if None in (tn, ui, dg) or (ui + dg) > tn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "do_now_bps": u.div_he(ui * 10000, tn),
            "overloaded": ui > 5,
        }

    def fn_render_ti(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lg = u.int_in(d["legs_n"], 1, 50)
        ng = u.int_in(d["nights_n"], 0, 120)
        gp = u.int_in(d["gaps_n"], 0, 50)
        if None in (lg, ng, gp):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "total_segs": lg + ng,
            "itinerary_ok": gp == 0,
        }

    def fn_render_te(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        as_of = u.parse_date(d["as_of_date"])
        raw = d["trials"]
        if as_of is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 20):
            return u.inv(tid, "bad_input")
        ann_usd = 0
        urgent = 0
        ev = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//P90//TRIAL-CANCEL//EN"]
        for i, r in enumerate(rows, 1):
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 4 or not ps[0] or not u.digits(ps[2]) or not u.digits(ps[3]):
                return u.inv(tid, "bad_input")
            st = u.parse_date(ps[1])
            tdays, mo_usd = int(ps[2]), int(ps[3])
            if st is None or not (3 <= tdays <= 180) or not (1 <= mo_usd <= 5000):
                return u.inv(tid, "bad_input")
            exp_d = st + timedelta(days=tdays)
            rem_d = exp_d - timedelta(days=2)
            ann_usd += mo_usd * 12
            if rem_d <= as_of <= exp_d:
                urgent += 1
            ev.append("BEGIN:VEVENT")
            ev.append(f"UID:trl-{i}")
            ev.append(f"DTSTART;VALUE=DATE:{rem_d.strftime('%Y%m%d')}")
            ev.append(f"SUMMARY:Cancel {ps[0]} Trial")
            ev.append("END:VEVENT")
        ev.append("END:VCALENDAR")
        res = {
            "task_id": tid,
            "status": "valid",
            "trials_n": len(rows),
            "annual_usd": ann_usd,
            "urgent_n": urgent,
            "cancel_now": urgent > 0,
            "ics_text": "\n".join(ev),
        }
        return res

    def fn_render_wr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tm = u.int_in(d["term_mo"], 1, 240)
        um = u.int_in(d["used_mo"], 0, 240)
        iu = u.int_in(d["item_usd"], 10, 500000)
        if None in (tm, um, iu) or um > tm:
            return u.inv(tid, "bad_input")
        rm = tm - um
        return {
            "task_id": tid,
            "status": "valid",
            "rem_mo": rm,
            "rem_bps": u.div_he(rm * 10000, tm),
            "active": rm > 0,
        }

    def fn_render_sx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tx = u.int_in(d["taxable_usd"], 0, 5000000)
        rb = u.int_in(d["rate_bps"], 0, 1500)
        wh = u.int_in(d["withheld_usd"], 0, 2000000)
        if None in (tx, rb, wh):
            return u.inv(tid, "bad_input")
        td = u.div_he(tx * rb, 10000)
        no = td - wh
        return {
            "task_id": tid,
            "status": "valid",
            "tax_due": td,
            "net_owed": no,
            "refund_due": no < 0,
        }

    RENDER_FNS = {
        "todo-prioritize": fn_render_tp,
        "travel-itinerary-json": fn_render_ti,
        "trial-expiry-cancel-ics": fn_render_te,
        "warranty-register": fn_render_wr,
        "state-income-tax-prep": fn_render_sx,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "ln_cmp": "student-loan-plan-compare",
        "sub_ad": "subscription-audit",
        "tx_in": "tax-form-intake-validate",
        "f1040": "us-1040-tax-worksheet",
        "tx_rl": "us-tax-authority-rule-refresh",
    }

    def fn_render_lc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bl = u.int_in(d["bal_usd"], 100, 1000000)
        ap = u.int_in(d["apr_bps"], 0, 2000)
        ag = u.int_in(d["agi_usd"], 0, 2000000)
        if None in (bl, ap, ag):
            return u.inv(tid, "bad_input")
        yi = u.div_he(bl * ap, 10000)
        disc = ag - 22500 if ag > 22500 else 0
        ic = u.div_he(disc * 1000, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "yr_int": yi,
            "idr_cap": ic,
            "idr_lower": ic < yi,
        }

    def fn_render_sa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["subs_n"], 1, 200)
        mc = u.int_in(d["mo_cents"], 100, 5000000)
        un = u.int_in(d["unused_n"], 0, 200)
        if None in (sn, mc, un) or un > sn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "yr_cents": mc * 12,
            "active_n": sn - un,
            "has_waste": un > 0,
        }

    def fn_render_tx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wg = u.int_in(d["wages_usd"], 1, 10000000)
        fw = u.int_in(d["fed_wh"], 0, 5000000)
        fm = u.int_in(d["forms_n"], 1, 100)
        if None in (wg, fw, fm) or fw > wg:
            return u.inv(tid, "bad_input")
        wb = u.div_he(fw * 10000, wg)
        return {
            "task_id": tid,
            "status": "valid",
            "wh_bps": wb,
            "intake_ok": wb <= 4500,
        }

    def fn_render_f4(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gr = u.int_in(d["gross_usd"], 0, 10000000)
        dd = u.int_in(d["ded_usd"], 0, 5000000)
        cr = u.int_in(d["cred_usd"], 0, 1000000)
        if None in (gr, dd, cr):
            return u.inv(tid, "bad_input")
        tb = gr - dd if gr > dd else 0
        bt = u.div_he(tb * 2200, 10000)
        nt = bt - cr if bt > cr else 0
        return {
            "task_id": tid,
            "status": "valid",
            "taxable_usd": tb,
            "net_tax": nt,
            "zero_tax": nt == 0,
        }

    def fn_render_tr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["rules_n"], 1, 5000)
        up = u.int_in(d["updated_n"], 0, 5000)
        st = u.int_in(d["stale_n"], 0, 5000)
        if None in (rn, up, st) or up > rn or st > rn:
            return u.inv(tid, "bad_input")
        fr = rn - st
        return {
            "task_id": tid,
            "status": "valid",
            "fresh_n": fr,
            "fresh_bps": u.div_he(fr * 10000, rn),
            "rules_current": st == 0,
        }

    RENDER_FNS = {
        "student-loan-plan-compare": fn_render_lc,
        "subscription-audit": fn_render_sa,
        "tax-form-intake-validate": fn_render_tx,
        "us-1040-tax-worksheet": fn_render_f4,
        "us-tax-authority-rule-refresh": fn_render_tr,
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
