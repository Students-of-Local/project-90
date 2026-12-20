#!/usr/bin/env python3
"""Deterministic renderer for ops-email-travel-confirm-ics."""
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
  "onet-8856-prepare-direct-preparation-financial-statements": "onet-8856-prepare-direct-preparation-financial-statements",
  "onet-8859-maintain-current-knowledge-organizational-policies": "onet-8859-maintain-current-knowledge-organizational-policies",
  "onet-8860-conduct-coordinate-audits-company-accounts": "onet-8860-conduct-coordinate-audits-company-accounts",
  "onet-8861-receive-record-authorize-requests-disbursements": "onet-8861-receive-record-authorize-requests-disbursements",
  "onet-8863-monitor-evaluate-performance-accounting-financial": "onet-8863-monitor-evaluate-performance-accounting-financial",
  "onet-8866-develop-internal-control-policies-guidelines": "onet-8866-develop-internal-control-policies-guidelines",
  "onet-8867-analyze-financial-details-past-present": "onet-8867-analyze-financial-details-past-present",
  "onet-8873-compute-withhold-account-payroll-deductions": "onet-8873-compute-withhold-account-payroll-deductions",
  "onet-8874-perform-tax-planning": "onet-8874-perform-tax-planning",
  "onet-8875-depreciation-rates-apply-capitalized-advise": "onet-8875-depreciation-rates-apply-capitalized-advise",
  "onet-9-prepare-budgets-approve-budget-expenditures": "onet-9-prepare-budgets-approve-budget-expenditures",
  "onet-91-conduct-special-studies-develop-establish": "onet-91-conduct-special-studies-develop-establish",
  "ops-email-travel-confirm-ics": "ops-email-travel-confirm-ics",
  "ops-email-unsubscribe-compliance": "ops-email-unsubscribe-compliance",
  "ops-email-unsubscribe-rfc8058": "ops-email-unsubscribe-rfc8058",
  "sw-fw-lin-bus-frame-sched-audit": "sw-fw-lin-bus-frame-sched-audit",
  "sw-fw-neopixel-dma-buffer-calc": "sw-fw-neopixel-dma-buffer-calc",
  "sw-fw-nmea0183-checksum-vectors": "sw-fw-nmea0183-checksum-vectors",
  "sw-fw-ntc-steinhart-lut-gen": "sw-fw-ntc-steinhart-lut-gen",
  "sw-fw-optocoupler-ctr-margin": "sw-fw-optocoupler-ctr-margin"
}
REQ_FIELDS = {
  "onet-8856-prepare-direct-preparation-financial-statements": [
    "rev_usd",
    "exp_usd",
    "assets_usd",
    "liab_usd"
  ],
  "onet-8859-maintain-current-knowledge-organizational-policies": [
    "policies_n",
    "reviewed_n",
    "reg_updates"
  ],
  "onet-8860-conduct-coordinate-audits-company-accounts": [
    "accts_n",
    "sampled_n",
    "findings_n"
  ],
  "onet-8861-receive-record-authorize-requests-disbursements": [
    "req_usd",
    "auth_lim_usd",
    "signoffs_n"
  ],
  "onet-8863-monitor-evaluate-performance-accounting-financial": [
    "close_days",
    "target_days",
    "rework_cnt"
  ],
  "onet-8866-develop-internal-control-policies-guidelines": [
    "controls_n",
    "tested_n",
    "defic_n"
  ],
  "onet-8867-analyze-financial-details-past-present": [
    "prior_usd",
    "curr_usd"
  ],
  "onet-8873-compute-withhold-account-payroll-deductions": [
    "gross_c",
    "tax_bps",
    "ben_c"
  ],
  "onet-8874-perform-tax-planning": [
    "income_usd",
    "deduct_usd",
    "rate_bps"
  ],
  "onet-8875-depreciation-rates-apply-capitalized-advise": [
    "cost_usd",
    "salvage_usd",
    "life_yr"
  ],
  "onet-9-prepare-budgets-approve-budget-expenditures": [
    "budget_usd",
    "actual_usd",
    "commit_usd"
  ],
  "onet-91-conduct-special-studies-develop-establish": [
    "std_min",
    "act_min",
    "rate_hr_usd"
  ],
  "ops-email-travel-confirm-ics": [
    "booking_spec"
  ],
  "ops-email-unsubscribe-compliance": [
    "email_spec",
    "brand_domain"
  ],
  "ops-email-unsubscribe-rfc8058": [
    "total_hdrs",
    "oneclick_n",
    "mailto_n"
  ],
  "sw-fw-lin-bus-frame-sched-audit": [
    "frames_n",
    "slot_ms",
    "frame_ms"
  ],
  "sw-fw-neopixel-dma-buffer-calc": [
    "led_cnt",
    "bpp",
    "bit_ns"
  ],
  "sw-fw-nmea0183-checksum-vectors": [
    "b1",
    "b2",
    "b3",
    "given_xor"
  ],
  "sw-fw-ntc-steinhart-lut-gen": [
    "adc_bits",
    "r_ntc_ohm",
    "r_pull_ohm"
  ],
  "sw-fw-optocoupler-ctr-margin": [
    "ctr_pct",
    "if_ma",
    "ic_req_ma"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-8856-prepare-direct-preparation-financial-statements": [
    "assets_usd",
    "exp_usd",
    "liab_usd",
    "rev_usd"
  ],
  "onet-8859-maintain-current-knowledge-organizational-policies": [
    "policies_n",
    "reg_updates",
    "reviewed_n"
  ],
  "onet-8860-conduct-coordinate-audits-company-accounts": [
    "accts_n",
    "findings_n",
    "sampled_n"
  ],
  "onet-8861-receive-record-authorize-requests-disbursements": [
    "auth_lim_usd",
    "req_usd",
    "signoffs_n"
  ],
  "onet-8863-monitor-evaluate-performance-accounting-financial": [
    "close_days",
    "rework_cnt",
    "target_days"
  ],
  "onet-8866-develop-internal-control-policies-guidelines": [
    "controls_n",
    "defic_n",
    "tested_n"
  ],
  "onet-8867-analyze-financial-details-past-present": [
    "curr_usd",
    "prior_usd"
  ],
  "onet-8873-compute-withhold-account-payroll-deductions": [
    "ben_c",
    "gross_c",
    "tax_bps"
  ],
  "onet-8874-perform-tax-planning": [
    "deduct_usd",
    "income_usd",
    "rate_bps"
  ],
  "onet-8875-depreciation-rates-apply-capitalized-advise": [
    "cost_usd",
    "life_yr",
    "salvage_usd"
  ],
  "onet-9-prepare-budgets-approve-budget-expenditures": [
    "actual_usd",
    "budget_usd",
    "commit_usd"
  ],
  "onet-91-conduct-special-studies-develop-establish": [
    "act_min",
    "rate_hr_usd",
    "std_min"
  ],
  "ops-email-travel-confirm-ics": [
    "booking_spec"
  ],
  "ops-email-unsubscribe-compliance": [
    "brand_domain",
    "email_spec"
  ],
  "ops-email-unsubscribe-rfc8058": [
    "mailto_n",
    "oneclick_n",
    "total_hdrs"
  ],
  "sw-fw-lin-bus-frame-sched-audit": [
    "frame_ms",
    "frames_n",
    "slot_ms"
  ],
  "sw-fw-neopixel-dma-buffer-calc": [
    "bit_ns",
    "bpp",
    "led_cnt"
  ],
  "sw-fw-nmea0183-checksum-vectors": [
    "b1",
    "b2",
    "b3",
    "given_xor"
  ],
  "sw-fw-ntc-steinhart-lut-gen": [
    "adc_bits",
    "r_ntc_ohm",
    "r_pull_ohm"
  ],
  "sw-fw-optocoupler-ctr-margin": [
    "ctr_pct",
    "ic_req_ma",
    "if_ma"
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
        "trv_ic": "ops-email-travel-confirm-ics",
        "can_sp": "ops-email-unsubscribe-compliance",
        "un_805": "ops-email-unsubscribe-rfc8058",
        "lin_bs": "sw-fw-lin-bus-frame-sched-audit",
        "neo_dm": "sw-fw-neopixel-dma-buffer-calc",
    }

    def fn_render_tv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["booking_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        entries = [e.strip() for e in s.split(";") if e.strip()]
        if not entries:
            return u.inv(tid, "bad_input")
        seen_refs = set()
        ev_list = []
        total_min = 0
        for ent in entries:
            cols = [c.strip() for c in ent.split("|")]
            if len(cols) != 5:
                return u.inv(tid, "bad_input")
            mode, ref, st_s, en_s, tz_s = cols
            if mode not in ("flight", "rail", "hotel"):
                return u.inv(tid, "bad_input")
            if not ref or len(ref) > 24 or ref in seen_refs or not all(ch.isalnum() or ch in "_-" for ch in ref):
                return u.inv(tid, "bad_input")
            tz_off = u.csv_int(tz_s, -720, 840)
            if tz_off is None:
                return u.inv(tid, "bad_input")
            if len(st_s) != 15 or len(en_s) != 15 or st_s[10] != "T" or en_s[10] != "T":
                return u.inv(tid, "bad_input")
            sd = u.parse_date(st_s[:10])
            ed = u.parse_date(en_s[:10])
            sh = u.csv_int(st_s[11:13], 0, 23)
            sm = u.csv_int(st_s[13:15], 0, 59)
            eh = u.csv_int(en_s[11:13], 0, 23)
            em = u.csv_int(en_s[13:15], 0, 59)
            if None in (sd, ed, sh, sm, eh, em):
                return u.inv(tid, "bad_input")
            st_utc = sd.toordinal() * 1440 + sh * 60 + sm - tz_off
            en_utc = ed.toordinal() * 1440 + eh * 60 + em - tz_off
            if en_utc <= st_utc or st_utc < 1440:
                return u.inv(tid, "bad_input")
            seen_refs.add(ref)
            total_min += en_utc - st_utc
            s_day, s_rem = divmod(st_utc, 1440)
            e_day, e_rem = divmod(en_utc, 1440)
            s_iso = type(sd).fromordinal(s_day).isoformat().replace("-", "") + "T" + str(s_rem // 60).zfill(2) + str(s_rem % 60).zfill(2) + "Z"
            e_iso = type(ed).fromordinal(e_day).isoformat().replace("-", "") + "T" + str(e_rem // 60).zfill(2) + str(e_rem % 60).zfill(2) + "Z"
            ev_list.append((st_utc, en_utc, ref, "VEVENT/" + mode + "/" + ref + "/" + s_iso + "/" + e_iso))
        ev_list.sort(key=lambda x: (x[0], x[2]))
        overlap = False
        for i in range(1, len(ev_list)):
            if ev_list[i - 1][1] > ev_list[i][0]:
                overlap = True
                break
        return {
            "task_id": tid,
            "status": "valid",
            "leg_count": len(ev_list),
            "total_min": total_min,
            "has_overlap": overlap,
            "ics_events": [e[3] for e in ev_list],
        }

    def fn_render_cs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["email_spec"]
        dom = d["brand_domain"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if type(dom) is not str or not dom.isascii() or "\n" in dom or "\r" in dom:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        bdom = dom.strip().lower()
        if not s or len(s) > 2000 or len(bdom) < 3 or len(bdom) > 80 or "." not in bdom or any(c.isspace() for c in bdom):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in [p.strip() for p in s.split(";") if p.strip()]:
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            k, v = seg.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"from_addr", "unsub_url", "postal_addr", "unsub_ttl_days", "deceptive_subj"}:
            return u.inv(tid, "bad_input")
        fa = kv["from_addr"]
        uu = kv["unsub_url"]
        pa = kv["postal_addr"]
        ttl = u.csv_int(kv["unsub_ttl_days"], 1, 365)
        dec = u.csv_bool(kv["deceptive_subj"])
        if fa.count("@") != 1 or any(c.isspace() for c in fa):
            return u.inv(tid, "bad_input")
        f_user, f_dom = fa.split("@", 1)
        if not f_user or not f_dom or "." not in f_dom:
            return u.inv(tid, "bad_input")
        if not (uu.startswith("https://") or uu.startswith("http://")) or any(c.isspace() for c in uu):
            return u.inv(tid, "bad_input")
        if ttl is None or dec is None:
            return u.inv(tid, "bad_input")
        fails = []
        f_dom_l = f_dom.lower()
        if f_dom_l != bdom and not f_dom_l.endswith("." + bdom):
            fails.append("from_domain_mismatch")
        if not uu.startswith("https://"):
            fails.append("insecure_unsub")
        if pa.lower() in ("none", "missing", "-") or len(pa) < 8:
            fails.append("missing_postal_addr")
        if ttl < 30:
            fails.append("short_unsub_ttl")
        if dec:
            fails.append("deceptive_subject")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "failed_checks": fails,
            "fail_count": len(fails),
            "canspam_ok": len(fails) == 0,
        }

    def fn_render_u8(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        th = u.int_in(d["total_hdrs"], 1, 10000)
        oc = u.int_in(d["oneclick_n"], 0, 10000)
        mt = u.int_in(d["mailto_n"], 0, 10000)
        if None in (th, oc, mt) or oc > th or mt > th:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "oneclick_bps": u.div_he(oc * 10000, th),
            "rfc8058_full": oc == th,
        }

    def fn_render_ln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["frames_n"], 1, 64)
        sm = u.int_in(d["slot_ms"], 5, 200)
        fm = u.int_in(d["frame_ms"], 1, 200)
        if None in (fn, sm, fm):
            return u.inv(tid, "bad_input")
        cyc = fn * sm
        load = u.div_he(fm * 10000, sm)
        return {
            "task_id": tid,
            "status": "valid",
            "cycle_ms": cyc,
            "bus_load_bps": load,
            "sched_ok": fm <= sm and load <= 8000,
        }

    def fn_render_np(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["led_cnt"], 1, 5000)
        bp = u.int_in(d["bpp"], 3, 4)
        bn = u.int_in(d["bit_ns"], 500, 3000)
        if None in (lc, bp, bn):
            return u.inv(tid, "bad_input")
        bits = lc * bp * 8
        frame_us = u.div_he(bits * bn, 1000) + 50
        fps = 1000000 // frame_us
        return {
            "task_id": tid,
            "status": "valid",
            "dma_bytes": lc * bp,
            "frame_us": frame_us,
            "max_fps": fps,
        }

    RENDER_FNS = {
        "ops-email-travel-confirm-ics": fn_render_tv,
        "ops-email-unsubscribe-compliance": fn_render_cs,
        "ops-email-unsubscribe-rfc8058": fn_render_u8,
        "sw-fw-lin-bus-frame-sched-audit": fn_render_ln,
        "sw-fw-neopixel-dma-buffer-calc": fn_render_np,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "nmea_x": "sw-fw-nmea0183-checksum-vectors",
        "ntc_lt": "sw-fw-ntc-steinhart-lut-gen",
        "opt_ct": "sw-fw-optocoupler-ctr-margin",
        "fin_st": "onet-8856-prepare-direct-preparation-financial-statements",
        "pol_kn": "onet-8859-maintain-current-knowledge-organizational-policies",
    }

    def fn_render_nm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["b1"], 32, 126)
        b = u.int_in(d["b2"], 32, 126)
        c = u.int_in(d["b3"], 32, 126)
        gx = u.int_in(d["given_xor"], 0, 255)
        if None in (a, b, c, gx):
            return u.inv(tid, "bad_input")
        xr = a ^ b ^ c
        return {
            "task_id": tid,
            "status": "valid",
            "calc_xor": xr,
            "checksum_ok": xr == gx,
        }

    def fn_render_nt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ab = u.int_in(d["adc_bits"], 8, 16)
        rn = u.int_in(d["r_ntc_ohm"], 100, 1000000)
        rp = u.int_in(d["r_pull_ohm"], 100, 1000000)
        if None in (ab, rn, rp):
            return u.inv(tid, "bad_input")
        fs = (1 << ab) - 1
        code = u.div_he(fs * rn, rn + rp)
        return {
            "task_id": tid,
            "status": "valid",
            "adc_max": fs,
            "adc_code": code,
        }

    def fn_render_op(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["ctr_pct"], 10, 600)
        im = u.int_in(d["if_ma"], 1, 50)
        ir = u.int_in(d["ic_req_ma"], 1, 50)
        if None in (ct, im, ir):
            return u.inv(tid, "bad_input")
        # 50% aging derate -> effective CTR = ctr_pct / 2
        ic_max_x10 = u.div_he(im * ct * 10, 200)
        return {
            "task_id": tid,
            "status": "valid",
            "ic_derated_x10": ic_max_x10,
            "saturated": ic_max_x10 >= ir * 10,
        }

    def fn_render_fs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rv = u.int_in(d["rev_usd"], 0, 100000000)
        ex = u.int_in(d["exp_usd"], 0, 100000000)
        as_u = u.int_in(d["assets_usd"], 0, 100000000)
        lb = u.int_in(d["liab_usd"], 0, 100000000)
        if None in (rv, ex, as_u, lb):
            return u.inv(tid, "bad_input")
        ni = rv - ex
        eq = as_u - lb
        return {
            "task_id": tid,
            "status": "valid",
            "net_income_usd": ni,
            "equity_usd": eq,
            "solvent": eq >= 0,
        }

    def fn_render_pk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pn = u.int_in(d["policies_n"], 1, 5000)
        rn = u.int_in(d["reviewed_n"], 0, 5000)
        ru = u.int_in(d["reg_updates"], 0, 1000)
        if None in (pn, rn, ru) or rn > pn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "review_bps": u.div_he(rn * 10000, pn),
            "current_pol": rn == pn and ru == 0,
        }

    RENDER_FNS = {
        "sw-fw-nmea0183-checksum-vectors": fn_render_nm,
        "sw-fw-ntc-steinhart-lut-gen": fn_render_nt,
        "sw-fw-optocoupler-ctr-margin": fn_render_op,
        "onet-8856-prepare-direct-preparation-financial-statements": fn_render_fs,
        "onet-8859-maintain-current-knowledge-organizational-policies": fn_render_pk,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "acc_au": "onet-8860-conduct-coordinate-audits-company-accounts",
        "dsb_au": "onet-8861-receive-record-authorize-requests-disbursements",
        "stf_ev": "onet-8863-monitor-evaluate-performance-accounting-financial",
        "int_ct": "onet-8866-develop-internal-control-policies-guidelines",
        "fin_dt": "onet-8867-analyze-financial-details-past-present",
    }

    def fn_render_aa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        an = u.int_in(d["accts_n"], 1, 50000)
        sn = u.int_in(d["sampled_n"], 1, 50000)
        fn = u.int_in(d["findings_n"], 0, 50000)
        if None in (an, sn, fn) or sn > an or fn > sn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "sample_bps": u.div_he(sn * 10000, an),
            "finding_bps": u.div_he(fn * 10000, sn),
            "clean_opinion": fn == 0,
        }

    def fn_render_db(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["req_usd"], 1, 100000000)
        al = u.int_in(d["auth_lim_usd"], 1, 100000000)
        sg = u.int_in(d["signoffs_n"], 0, 10)
        if None in (rq, al, sg):
            return u.inv(tid, "bad_input")
        req_sig = 2 if rq > al else 1
        return {
            "task_id": tid,
            "status": "valid",
            "req_signoffs": req_sig,
            "authorized": sg >= req_sig,
        }

    def fn_render_se(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cd = u.int_in(d["close_days"], 1, 90)
        td = u.int_in(d["target_days"], 1, 90)
        rw = u.int_in(d["rework_cnt"], 0, 500)
        if None in (cd, td, rw):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "day_var": cd - td,
            "on_time_clean": cd <= td and rw == 0,
        }

    def fn_render_ic(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["controls_n"], 1, 5000)
        tn = u.int_in(d["tested_n"], 0, 5000)
        dn = u.int_in(d["defic_n"], 0, 5000)
        if None in (cn, tn, dn) or tn > cn or dn > tn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "tested_bps": u.div_he(tn * 10000, cn),
            "effective_ctl": tn - dn,
            "sox_ready": tn == cn and dn == 0,
        }

    def fn_render_fd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prior_usd"], 1, 100000000)
        cr = u.int_in(d["curr_usd"], 0, 100000000)
        if None in (pr, cr):
            return u.inv(tid, "bad_input")
        diff = cr - pr
        sgn = -1 if diff < 0 else 1
        gr = sgn * u.div_he(abs(diff) * 10000, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "delta_usd": diff,
            "growth_bps": gr,
            "growing": diff > 0,
        }

    RENDER_FNS = {
        "onet-8860-conduct-coordinate-audits-company-accounts": fn_render_aa,
        "onet-8861-receive-record-authorize-requests-disbursements": fn_render_db,
        "onet-8863-monitor-evaluate-performance-accounting-financial": fn_render_se,
        "onet-8866-develop-internal-control-policies-guidelines": fn_render_ic,
        "onet-8867-analyze-financial-details-past-present": fn_render_fd,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "pay_dd": "onet-8873-compute-withhold-account-payroll-deductions",
        "tax_pl": "onet-8874-perform-tax-planning",
        "dep_rt": "onet-8875-depreciation-rates-apply-capitalized-advise",
        "bdg_ap": "onet-9-prepare-budgets-approve-budget-expenditures",
        "std_hr": "onet-91-conduct-special-studies-develop-establish",
    }

    def fn_render_py(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gc = u.int_in(d["gross_c"], 100, 100000000)
        tb = u.int_in(d["tax_bps"], 0, 5000)
        bc = u.int_in(d["ben_c"], 0, 50000000)
        if None in (gc, tb, bc):
            return u.inv(tid, "bad_input")
        tx = u.div_he(gc * tb, 10000)
        if tx + bc > gc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "tax_c": tx,
            "net_pay_c": gc - tx - bc,
        }

    def fn_render_tx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ic = u.int_in(d["income_usd"], 1, 100000000)
        dd = u.int_in(d["deduct_usd"], 0, 100000000)
        rb = u.int_in(d["rate_bps"], 0, 6000)
        if None in (ic, dd, rb):
            return u.inv(tid, "bad_input")
        taxable = max(0, ic - dd)
        tax = u.div_he(taxable * rb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "taxable_usd": taxable,
            "est_tax_usd": tax,
            "eff_bps": u.div_he(tax * 10000, ic),
        }

    def fn_render_dp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cost_usd"], 100, 100000000)
        sv = u.int_in(d["salvage_usd"], 0, 100000000)
        lf = u.int_in(d["life_yr"], 1, 50)
        if None in (cs, sv, lf) or sv > cs:
            return u.inv(tid, "bad_input")
        dep = cs - sv
        return {
            "task_id": tid,
            "status": "valid",
            "depreciable_usd": dep,
            "annual_sl_usd": u.div_he(dep, lf),
            "sl_rate_bps": u.div_he(10000, lf),
        }

    def fn_render_bg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bd = u.int_in(d["budget_usd"], 1, 100000000)
        ac = u.int_in(d["actual_usd"], 0, 100000000)
        cm = u.int_in(d["commit_usd"], 0, 100000000)
        if None in (bd, ac, cm):
            return u.inv(tid, "bad_input")
        tot = ac + cm
        return {
            "task_id": tid,
            "status": "valid",
            "avail_usd": bd - tot,
            "burn_bps": u.div_he(tot * 10000, bd),
            "within_budget": tot <= bd,
        }

    def fn_render_sh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = u.int_in(d["std_min"], 1, 10000)
        am = u.int_in(d["act_min"], 1, 10000)
        rh = u.int_in(d["rate_hr_usd"], 1, 1000)
        if None in (sm, am, rh):
            return u.inv(tid, "bad_input")
        eff = u.div_he(sm * 10000, am)
        std_c = u.div_he(sm * rh * 100, 60)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bps": eff,
            "std_cost_c": std_c,
            "on_std": am <= sm,
        }

    RENDER_FNS = {
        "onet-8873-compute-withhold-account-payroll-deductions": fn_render_py,
        "onet-8874-perform-tax-planning": fn_render_tx,
        "onet-8875-depreciation-rates-apply-capitalized-advise": fn_render_dp,
        "onet-9-prepare-budgets-approve-budget-expenditures": fn_render_bg,
        "onet-91-conduct-special-studies-develop-establish": fn_render_sh,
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
