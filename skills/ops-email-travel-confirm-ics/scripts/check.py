#!/usr/bin/env python3
"""Clean-room independent verifier for ops-email-travel-confirm-ics."""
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

    def fn_check_tv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        val = d["booking_spec"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split(";") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        refs = set()
        legs = []
        sum_m = 0
        for row in rows:
            parts = [p.strip() for p in row.split("|")]
            if len(parts) != 5:
                return u.inv(tid, "bad_input")
            kind, code, a_ts, b_ts, off_s = parts
            if kind not in ("flight", "rail", "hotel"):
                return u.inv(tid, "bad_input")
            if not code or len(code) > 24 or code in refs:
                return u.inv(tid, "bad_input")
            if not all(ch.isalnum() or ch in ("_", "-") for ch in code):
                return u.inv(tid, "bad_input")
            off_m = u.csv_int(off_s, -720, 840)
            if off_m is None or len(a_ts) != 15 or len(b_ts) != 15 or a_ts[10] != "T" or b_ts[10] != "T":
                return u.inv(tid, "bad_input")
            d1 = u.parse_date(a_ts[:10])
            d2 = u.parse_date(b_ts[:10])
            h1 = u.csv_int(a_ts[11:13], 0, 23)
            m1 = u.csv_int(a_ts[13:15], 0, 59)
            h2 = u.csv_int(b_ts[11:13], 0, 23)
            m2 = u.csv_int(b_ts[13:15], 0, 59)
            if any(x is None for x in (d1, d2, h1, m1, h2, m2)):
                return u.inv(tid, "bad_input")
            u1 = d1.toordinal() * 1440 + h1 * 60 + m1 - off_m
            u2 = d2.toordinal() * 1440 + h2 * 60 + m2 - off_m
            if u2 <= u1 or u1 < 1440:
                return u.inv(tid, "bad_input")
            refs.add(code)
            sum_m += u2 - u1
            ord1, rem1 = divmod(u1, 1440)
            ord2, rem2 = divmod(u2, 1440)
            t1 = f"{type(d1).fromordinal(ord1).isoformat().replace('-', '')}T{rem1 // 60:02d}{rem1 % 60:02d}Z"
            t2 = f"{type(d2).fromordinal(ord2).isoformat().replace('-', '')}T{rem2 // 60:02d}{rem2 % 60:02d}Z"
            legs.append((u1, u2, code, f"VEVENT/{kind}/{code}/{t1}/{t2}"))
        legs.sort(key=lambda item: (item[0], item[2]))
        ovlp = any(legs[i - 1][1] > legs[i][0] for i in range(1, len(legs)))
        return {
            "task_id": tid,
            "status": "valid",
            "leg_count": len(legs),
            "total_min": sum_m,
            "has_overlap": ovlp,
            "ics_events": [item[3] for item in legs],
        }

    def fn_check_cs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        es = d["email_spec"]
        bd = d["brand_domain"]
        if not isinstance(es, str) or not es.isascii() or "\n" in es or "\r" in es:
            return u.inv(tid, "bad_input")
        if not isinstance(bd, str) or not bd.isascii() or "\n" in bd or "\r" in bd:
            return u.inv(tid, "bad_input")
        body = es.strip()
        brand = bd.strip().lower()
        if len(body) < 1 or len(body) > 2000 or len(brand) < 3 or len(brand) > 80 or "." not in brand or (" " in brand) or ("\t" in brand):
            return u.inv(tid, "bad_input")
        cfg = {}
        for item in [x.strip() for x in body.split(";") if x.strip()]:
            if "=" not in item:
                return u.inv(tid, "bad_input")
            k, v = item.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in cfg:
                return u.inv(tid, "bad_input")
            cfg[k] = v
        if set(cfg) != {"from_addr", "unsub_url", "postal_addr", "unsub_ttl_days", "deceptive_subj"}:
            return u.inv(tid, "bad_input")
        frm = cfg["from_addr"]
        lnk = cfg["unsub_url"]
        adr = cfg["postal_addr"]
        days = u.csv_int(cfg["unsub_ttl_days"], 1, 365)
        decp = u.csv_bool(cfg["deceptive_subj"])
        if frm.count("@") != 1 or (" " in frm) or ("\t" in frm):
            return u.inv(tid, "bad_input")
        lhs, rhs = frm.split("@", 1)
        if not lhs or not rhs or "." not in rhs:
            return u.inv(tid, "bad_input")
        if (not (lnk.startswith("https://") or lnk.startswith("http://"))) or (" " in lnk) or ("\t" in lnk):
            return u.inv(tid, "bad_input")
        if days is None or decp is None:
            return u.inv(tid, "bad_input")
        bad = []
        rl = rhs.lower()
        if rl != brand and (not rl.endswith("." + brand)):
            bad.append("from_domain_mismatch")
        if not lnk.startswith("https://"):
            bad.append("insecure_unsub")
        if adr.lower() in ("none", "missing", "-") or len(adr) < 8:
            bad.append("missing_postal_addr")
        if days < 30:
            bad.append("short_unsub_ttl")
        if decp:
            bad.append("deceptive_subject")
        bad_s = sorted(bad)
        return {
            "task_id": tid,
            "status": "valid",
            "failed_checks": bad_s,
            "fail_count": len(bad_s),
            "canspam_ok": not bad_s,
        }

    def fn_check_u8(tid, d, u):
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
        t = u.int_in(d["total_hdrs"], 1, 10000)
        o = u.int_in(d["oneclick_n"], 0, 10000)
        m = u.int_in(d["mailto_n"], 0, 10000)
        if any(x is None for x in (t, o, m)) or o > t or m > t:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "oneclick_bps": rhe(o * 10000, t),
            "rfc8058_full": t == o,
        }

    def fn_check_ln(tid, d, u):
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
        n = u.int_in(d["frames_n"], 1, 64)
        s = u.int_in(d["slot_ms"], 5, 200)
        f = u.int_in(d["frame_ms"], 1, 200)
        if any(x is None for x in (n, s, f)):
            return u.inv(tid, "bad_input")
        ld = rhe(f * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "cycle_ms": n * s,
            "bus_load_bps": ld,
            "sched_ok": (f <= s) and (ld <= 8000),
        }

    def fn_check_np(tid, d, u):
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
        l = u.int_in(d["led_cnt"], 1, 5000)
        b = u.int_in(d["bpp"], 3, 4)
        ns = u.int_in(d["bit_ns"], 500, 3000)
        if any(x is None for x in (l, b, ns)):
            return u.inv(tid, "bad_input")
        by = l * b
        us = rhe(by * 8 * ns, 1000) + 50
        return {
            "task_id": tid,
            "status": "valid",
            "dma_bytes": by,
            "frame_us": us,
            "max_fps": 1000000 // us,
        }

    CHECK_FNS = {
        "ops-email-travel-confirm-ics": fn_check_tv,
        "ops-email-unsubscribe-compliance": fn_check_cs,
        "ops-email-unsubscribe-rfc8058": fn_check_u8,
        "sw-fw-lin-bus-frame-sched-audit": fn_check_ln,
        "sw-fw-neopixel-dma-buffer-calc": fn_check_np,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "nmea_x": "sw-fw-nmea0183-checksum-vectors",
        "ntc_lt": "sw-fw-ntc-steinhart-lut-gen",
        "opt_ct": "sw-fw-optocoupler-ctr-margin",
        "fin_st": "onet-8856-prepare-direct-preparation-financial-statements",
        "pol_kn": "onet-8859-maintain-current-knowledge-organizational-policies",
    }

    def fn_check_nm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        x1 = u.int_in(d["b1"], 32, 126)
        x2 = u.int_in(d["b2"], 32, 126)
        x3 = u.int_in(d["b3"], 32, 126)
        gv = u.int_in(d["given_xor"], 0, 255)
        if any(v is None for v in (x1, x2, x3, gv)):
            return u.inv(tid, "bad_input")
        acc = 0
        for v in (x1, x2, x3):
            acc ^= v
        return {
            "task_id": tid,
            "status": "valid",
            "calc_xor": acc,
            "checksum_ok": acc == gv,
        }

    def fn_check_nt(tid, d, u):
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
        b = u.int_in(d["adc_bits"], 8, 16)
        r1 = u.int_in(d["r_ntc_ohm"], 100, 1000000)
        r2 = u.int_in(d["r_pull_ohm"], 100, 1000000)
        if any(x is None for x in (b, r1, r2)):
            return u.inv(tid, "bad_input")
        mx = (2 ** b) - 1
        return {
            "task_id": tid,
            "status": "valid",
            "adc_max": mx,
            "adc_code": rhe(mx * r1, r1 + r2),
        }

    def fn_check_op(tid, d, u):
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
        c = u.int_in(d["ctr_pct"], 10, 600)
        f = u.int_in(d["if_ma"], 1, 50)
        r = u.int_in(d["ic_req_ma"], 1, 50)
        if any(x is None for x in (c, f, r)):
            return u.inv(tid, "bad_input")
        ic = rhe(f * c * 10, 200)
        return {
            "task_id": tid,
            "status": "valid",
            "ic_derated_x10": ic,
            "saturated": ic >= 10 * r,
        }

    def fn_check_fs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rev_usd"], 0, 100000000)
        e = u.int_in(d["exp_usd"], 0, 100000000)
        a = u.int_in(d["assets_usd"], 0, 100000000)
        l = u.int_in(d["liab_usd"], 0, 100000000)
        if any(x is None for x in (r, e, a, l)):
            return u.inv(tid, "bad_input")
        eq = a - l
        return {
            "task_id": tid,
            "status": "valid",
            "net_income_usd": r - e,
            "equity_usd": eq,
            "solvent": eq >= 0,
        }

    def fn_check_pk(tid, d, u):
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
        p = u.int_in(d["policies_n"], 1, 5000)
        r = u.int_in(d["reviewed_n"], 0, 5000)
        ur = u.int_in(d["reg_updates"], 0, 1000)
        if any(x is None for x in (p, r, ur)) or r > p:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "review_bps": rhe(r * 10000, p),
            "current_pol": (p == r) and (ur == 0),
        }

    CHECK_FNS = {
        "sw-fw-nmea0183-checksum-vectors": fn_check_nm,
        "sw-fw-ntc-steinhart-lut-gen": fn_check_nt,
        "sw-fw-optocoupler-ctr-margin": fn_check_op,
        "onet-8856-prepare-direct-preparation-financial-statements": fn_check_fs,
        "onet-8859-maintain-current-knowledge-organizational-policies": fn_check_pk,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "acc_au": "onet-8860-conduct-coordinate-audits-company-accounts",
        "dsb_au": "onet-8861-receive-record-authorize-requests-disbursements",
        "stf_ev": "onet-8863-monitor-evaluate-performance-accounting-financial",
        "int_ct": "onet-8866-develop-internal-control-policies-guidelines",
        "fin_dt": "onet-8867-analyze-financial-details-past-present",
    }

    def fn_check_aa(tid, d, u):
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
        a = u.int_in(d["accts_n"], 1, 50000)
        s = u.int_in(d["sampled_n"], 1, 50000)
        f = u.int_in(d["findings_n"], 0, 50000)
        if any(x is None for x in (a, s, f)) or s > a or f > s:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "sample_bps": rhe(s * 10000, a),
            "finding_bps": rhe(f * 10000, s),
            "clean_opinion": f == 0,
        }

    def fn_check_db(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_usd"], 1, 100000000)
        l = u.int_in(d["auth_lim_usd"], 1, 100000000)
        s = u.int_in(d["signoffs_n"], 0, 10)
        if any(x is None for x in (r, l, s)):
            return u.inv(tid, "bad_input")
        nd = 2 if r > l else 1
        return {
            "task_id": tid,
            "status": "valid",
            "req_signoffs": nd,
            "authorized": s >= nd,
        }

    def fn_check_se(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["close_days"], 1, 90)
        t = u.int_in(d["target_days"], 1, 90)
        r = u.int_in(d["rework_cnt"], 0, 500)
        if any(x is None for x in (c, t, r)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "day_var": c - t,
            "on_time_clean": (c <= t) and (r == 0),
        }

    def fn_check_ic(tid, d, u):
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
        c = u.int_in(d["controls_n"], 1, 5000)
        t = u.int_in(d["tested_n"], 0, 5000)
        df = u.int_in(d["defic_n"], 0, 5000)
        if any(x is None for x in (c, t, df)) or t > c or df > t:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "tested_bps": rhe(t * 10000, c),
            "effective_ctl": t - df,
            "sox_ready": (c == t) and (df == 0),
        }

    def fn_check_fd(tid, d, u):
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
        p = u.int_in(d["prior_usd"], 1, 100000000)
        c = u.int_in(d["curr_usd"], 0, 100000000)
        if p is None or c is None:
            return u.inv(tid, "bad_input")
        df = c - p
        g = -rhe((-df) * 10000, p) if df < 0 else rhe(df * 10000, p)
        return {
            "task_id": tid,
            "status": "valid",
            "delta_usd": df,
            "growth_bps": g,
            "growing": df > 0,
        }

    CHECK_FNS = {
        "onet-8860-conduct-coordinate-audits-company-accounts": fn_check_aa,
        "onet-8861-receive-record-authorize-requests-disbursements": fn_check_db,
        "onet-8863-monitor-evaluate-performance-accounting-financial": fn_check_se,
        "onet-8866-develop-internal-control-policies-guidelines": fn_check_ic,
        "onet-8867-analyze-financial-details-past-present": fn_check_fd,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "pay_dd": "onet-8873-compute-withhold-account-payroll-deductions",
        "tax_pl": "onet-8874-perform-tax-planning",
        "dep_rt": "onet-8875-depreciation-rates-apply-capitalized-advise",
        "bdg_ap": "onet-9-prepare-budgets-approve-budget-expenditures",
        "std_hr": "onet-91-conduct-special-studies-develop-establish",
    }

    def fn_check_py(tid, d, u):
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
        g = u.int_in(d["gross_c"], 100, 100000000)
        t = u.int_in(d["tax_bps"], 0, 5000)
        b = u.int_in(d["ben_c"], 0, 50000000)
        if any(x is None for x in (g, t, b)):
            return u.inv(tid, "bad_input")
        w = rhe(g * t, 10000)
        if w + b > g:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "tax_c": w,
            "net_pay_c": g - (w + b),
        }

    def fn_check_tx(tid, d, u):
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
        i = u.int_in(d["income_usd"], 1, 100000000)
        dd = u.int_in(d["deduct_usd"], 0, 100000000)
        r = u.int_in(d["rate_bps"], 0, 6000)
        if any(x is None for x in (i, dd, r)):
            return u.inv(tid, "bad_input")
        tb = i - dd if i > dd else 0
        tx = rhe(tb * r, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "taxable_usd": tb,
            "est_tax_usd": tx,
            "eff_bps": rhe(tx * 10000, i),
        }

    def fn_check_dp(tid, d, u):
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
        c = u.int_in(d["cost_usd"], 100, 100000000)
        s = u.int_in(d["salvage_usd"], 0, 100000000)
        y = u.int_in(d["life_yr"], 1, 50)
        if any(x is None for x in (c, s, y)) or s > c:
            return u.inv(tid, "bad_input")
        bs = c - s
        return {
            "task_id": tid,
            "status": "valid",
            "depreciable_usd": bs,
            "annual_sl_usd": rhe(bs, y),
            "sl_rate_bps": rhe(10000, y),
        }

    def fn_check_bg(tid, d, u):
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
        b = u.int_in(d["budget_usd"], 1, 100000000)
        a = u.int_in(d["actual_usd"], 0, 100000000)
        c = u.int_in(d["commit_usd"], 0, 100000000)
        if any(x is None for x in (b, a, c)):
            return u.inv(tid, "bad_input")
        sp = a + c
        return {
            "task_id": tid,
            "status": "valid",
            "avail_usd": b - sp,
            "burn_bps": rhe(sp * 10000, b),
            "within_budget": sp <= b,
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
        s = u.int_in(d["std_min"], 1, 10000)
        a = u.int_in(d["act_min"], 1, 10000)
        r = u.int_in(d["rate_hr_usd"], 1, 1000)
        if any(x is None for x in (s, a, r)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bps": rhe(s * 10000, a),
            "std_cost_c": rhe(s * r * 100, 60),
            "on_std": a <= s,
        }

    CHECK_FNS = {
        "onet-8873-compute-withhold-account-payroll-deductions": fn_check_py,
        "onet-8874-perform-tax-planning": fn_check_tx,
        "onet-8875-depreciation-rates-apply-capitalized-advise": fn_check_dp,
        "onet-9-prepare-budgets-approve-budget-expenditures": fn_check_bg,
        "onet-91-conduct-special-studies-develop-establish": fn_check_sh,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prepare or direct preparation of financial statements, business activity reports, financial position forecasts": "onet-8856-prepare-direct-preparation-financial-statements",
  "Maintain current knowledge of organizational policies and procedures, federal and state policies and directives": "onet-8859-maintain-current-knowledge-organizational-policies",
  "Conduct or coordinate audits of company accounts and financial transactions to ensure compliance": "onet-8860-conduct-coordinate-audits-company-accounts",
  "Receive, record, and authorize requests for disbursements in accordance with company policies and procedures": "onet-8861-receive-record-authorize-requests-disbursements",
  "Monitor and evaluate the performance of accounting and other financial staff": "onet-8863-monitor-evaluate-performance-accounting-financial",
  "Develop internal control policies, guidelines, and procedures for activities": "onet-8866-develop-internal-control-policies-guidelines",
  "Analyze the financial details of past, present": "onet-8867-analyze-financial-details-past-present",
  "Compute, withhold, and account for all payroll deductions": "onet-8873-compute-withhold-account-payroll-deductions",
  "Perform tax planning work": "onet-8874-perform-tax-planning",
  "Determine depreciation rates to apply to capitalized items and advise management": "onet-8875-depreciation-rates-apply-capitalized-advise",
  "Prepare budgets and approve budget expenditures": "onet-9-prepare-budgets-approve-budget-expenditures",
  "Conduct special studies to develop and establish standard hour and related cost data or to reduce cost": "onet-91-conduct-special-studies-develop-establish",
  "Airline, rail & hotel confirmation emails to TZ-exact .ics itinerary": "ops-email-travel-confirm-ics",
  "Marketing email HTML + brand registry to CAN-SPAM footer & link audit": "ops-email-unsubscribe-compliance",
  "Bulk email headers dump to RFC 8058 one-click vs mailto unsubscribe table": "ops-email-unsubscribe-rfc8058",
  "LIN 2.x LDF frame IDs, byte lengths & schedule slots to bus load audit": "sw-fw-lin-bus-frame-sched-audit",
  "WS2812/SK6812 LED count, bpp & SPI/PWM clock to DMA RAM & max FPS": "sw-fw-neopixel-dma-buffer-calc",
  "GPS GGA/RMC fields to valid NMEA-0183 sentences & XOR checksum suite": "sw-fw-nmea0183-checksum-vectors",
  "NTC thermistor R25/Beta + pullup + ADC bits to C int16 LUT & max error": "sw-fw-ntc-steinhart-lut-gen",
  "Optocoupler min CTR %, aging derate, LED If & pullup to saturation proof": "sw-fw-optocoupler-ctr-margin"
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
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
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
