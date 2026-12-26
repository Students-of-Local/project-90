#!/usr/bin/env python3
"""Deterministic renderer for class-schedule-credit-check."""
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
  "class-schedule-credit-check": "class-schedule-credit-check",
  "fin-gl-goodwill-impair-asc350": "fin-gl-goodwill-impair-asc350",
  "fin-gl-ias29-hyperinflation-adj": "fin-gl-ias29-hyperinflation-adj",
  "fin-gl-nacha-control-hash-audit": "fin-gl-nacha-control-hash-audit",
  "fin-gl-nostro-vostro-break-log": "fin-gl-nostro-vostro-break-log",
  "fin-gl-sepa-pain001-xml-check": "fin-gl-sepa-pain001-xml-check",
  "gov-edu-1098t-box1-box5-aotc": "gov-edu-1098t-box1-box5-aotc",
  "gov-edu-529-qualified-expense-tie": "gov-edu-529-qualified-expense-tie",
  "gov-edu-abet-premed-prereq-audit": "gov-edu-abet-premed-prereq-audit",
  "gov-edu-academic-standing-eval": "gov-edu-academic-standing-eval",
  "sw-fw-esd-tvs-standoff-check": "sw-fw-esd-tvs-standoff-check",
  "sw-fw-espidf-sdkconfig-security": "sw-fw-espidf-sdkconfig-security",
  "sw-fw-eth-phy-mdio-mac-audit": "sw-fw-eth-phy-mdio-mac-audit",
  "sw-fw-ethernet-poe-class-budget": "sw-fw-ethernet-poe-class-budget",
  "sw-fw-factory-ict-jig-sequence": "sw-fw-factory-ict-jig-sequence",
  "sw-fw-zephyr-kconfig-dep-audit": "sw-fw-zephyr-kconfig-dep-audit",
  "sw-fw-zigbee-channel-coex-map": "sw-fw-zigbee-channel-coex-map",
  "uart-baud-error-check": "uart-baud-error-check",
  "voltage-divider-e96-pick": "voltage-divider-e96-pick"
}
REQ_FIELDS = {
  "class-schedule-credit-check": [
    "secs",
    "min_cr",
    "max_cr",
    "start_date"
  ],
  "fin-gl-goodwill-impair-asc350": [
    "ca",
    "fv",
    "gw"
  ],
  "fin-gl-ias29-hyperinflation-adj": [
    "hc",
    "tc",
    "pc",
    "ma",
    "ml"
  ],
  "fin-gl-nacha-control-hash-audit": [
    "rt",
    "acct",
    "amt",
    "bt",
    "ft",
    "rc"
  ],
  "fin-gl-nostro-vostro-break-log": [
    "ref",
    "na",
    "va",
    "bvd",
    "bkd",
    "fee"
  ],
  "fin-gl-sepa-pain001-xml-check": [
    "gn",
    "gs",
    "pn",
    "ps",
    "tn",
    "ts",
    "diban",
    "ciban",
    "bic"
  ],
  "gov-edu-1098t-box1-box5-aotc": [
    "tax_year",
    "box1_cents",
    "box5_cents"
  ],
  "gov-edu-529-qualified-expense-tie": [
    "dist_cents",
    "tuition_cents",
    "fees_cents",
    "books_cents",
    "housing_cents",
    "coa_rb_cents",
    "aid_cents"
  ],
  "gov-edu-abet-premed-prereq-audit": [
    "courses"
  ],
  "gov-edu-academic-standing-eval": [
    "prior_gpa_hundredths",
    "prior_credits",
    "previous_standing"
  ],
  "sw-fw-esd-tvs-standoff-check": [
    "rail_nominal_mv",
    "rail_tol_pct",
    "tvs_vrwm_mv",
    "tvs_vclamp_mv",
    "ic_absmax_mv"
  ],
  "sw-fw-espidf-sdkconfig-security": [
    "secure_boot_v2",
    "flash_enc_release",
    "uart_rom_dl_disabled",
    "psram_errata_ok"
  ],
  "sw-fw-eth-phy-mdio-mac-audit": [
    "rmii_50mhz_out",
    "strap_ok",
    "mac"
  ],
  "sw-fw-ethernet-poe-class-budget": [
    "poe_class",
    "pd_current_ma",
    "loop_res_mohm",
    "pd_load_mw",
    "dc_dc_eff_pct",
    "rectifier_drop_mv",
    "pse_budget_mw"
  ],
  "sw-fw-factory-ict-jig-sequence": [
    "rails",
    "sensors"
  ],
  "sw-fw-zephyr-kconfig-dep-audit": [
    "configs",
    "deps",
    "selects",
    "prod"
  ],
  "sw-fw-zigbee-channel-coex-map": [
    "wifi_channels",
    "wifi_width_mhz",
    "zigbee_channels"
  ],
  "uart-baud-error-check": [
    "peripheral_clock_hz",
    "baud_rate"
  ],
  "voltage-divider-e96-pick": [
    "vin_mv",
    "vout_target_mv",
    "current_budget_ua"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "class-schedule-credit-check": [
    "max_cr",
    "min_cr",
    "secs",
    "start_date"
  ],
  "fin-gl-goodwill-impair-asc350": [
    "ca",
    "fv",
    "gw"
  ],
  "fin-gl-ias29-hyperinflation-adj": [
    "hc",
    "ma",
    "ml",
    "pc",
    "tc"
  ],
  "fin-gl-nacha-control-hash-audit": [
    "acct",
    "amt",
    "bt",
    "ft",
    "rc",
    "rt"
  ],
  "fin-gl-nostro-vostro-break-log": [
    "bkd",
    "bvd",
    "fee",
    "na",
    "ref",
    "va"
  ],
  "fin-gl-sepa-pain001-xml-check": [
    "bic",
    "ciban",
    "diban",
    "gn",
    "gs",
    "pn",
    "ps",
    "tn",
    "ts"
  ],
  "gov-edu-1098t-box1-box5-aotc": [
    "box1_cents",
    "box5_cents",
    "tax_year"
  ],
  "gov-edu-529-qualified-expense-tie": [
    "aid_cents",
    "books_cents",
    "coa_rb_cents",
    "dist_cents",
    "fees_cents",
    "housing_cents",
    "tuition_cents"
  ],
  "gov-edu-abet-premed-prereq-audit": [
    "courses"
  ],
  "gov-edu-academic-standing-eval": [
    "courses",
    "courses_csv",
    "previous_standing",
    "prior_credits",
    "prior_gpa_hundredths"
  ],
  "sw-fw-esd-tvs-standoff-check": [
    "ic_absmax_mv",
    "rail_nominal_mv",
    "rail_tol_pct",
    "tvs_vclamp_mv",
    "tvs_vrwm_mv"
  ],
  "sw-fw-espidf-sdkconfig-security": [
    "flash_enc_release",
    "psram_errata_ok",
    "secure_boot_v2",
    "uart_rom_dl_disabled"
  ],
  "sw-fw-eth-phy-mdio-mac-audit": [
    "mac",
    "rmii_50mhz_out",
    "strap_ok"
  ],
  "sw-fw-ethernet-poe-class-budget": [
    "dc_dc_eff_pct",
    "loop_res_mohm",
    "pd_current_ma",
    "pd_load_mw",
    "poe_class",
    "pse_budget_mw",
    "rectifier_drop_mv"
  ],
  "sw-fw-factory-ict-jig-sequence": [
    "rails",
    "sensors"
  ],
  "sw-fw-zephyr-kconfig-dep-audit": [
    "configs",
    "deps",
    "prod",
    "selects"
  ],
  "sw-fw-zigbee-channel-coex-map": [
    "wifi_channels",
    "wifi_width_mhz",
    "zigbee_channels"
  ],
  "uart-baud-error-check": [
    "baud_rate",
    "peripheral_clock_hz"
  ],
  "voltage-divider-e96-pick": [
    "current_budget_ua",
    "vin_mv",
    "vout_target_mv"
  ]
}.items()}
CSV_MODES = {
  "gov-edu-academic-standing-eval": [
    "courses",
    "courses_csv"
  ]
}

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
    def render_schedule(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("secs", "min_cr", "max_cr", "start_date")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        lo = u.int_in(d.get("min_cr"), 0, 100)
        hi = u.int_in(d.get("max_cr"), 0, 100)
        start = u.parse_date(d.get("start_date"))
        if lo is None or hi is None or start is None or lo > hi:
            return u.inv(tid, "bad_input")
        secs = d.get("secs")
        if not isinstance(secs, list) or not (1 <= len(secs) <= 50):
            return u.inv(tid, "bad_input")
        parsed = []
        for s in secs:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_input")
            sid = u.str_id(s.get("id"), 80)
            days = s.get("days")
            if sid is None or not isinstance(days, str) or not (1 <= len(days) <= 5):
                return u.inv(tid, "bad_input")
            if any((not isinstance(c, str)) or c not in "MTWRF" for c in days):
                return u.inv(tid, "bad_input")
            if len(set(days)) != len(days):
                return u.inv(tid, "bad_input")
            st = u.int_in(s.get("start"), 0, 1439)
            en = u.int_in(s.get("end"), 1, 1439)
            cr = u.int_in(s.get("cr"), 1, 12)
            if st is None or en is None or cr is None or st >= en:
                return u.inv(tid, "bad_input")
            parsed.append((sid, days, st, en, cr))
        for day in "MTWRF":
            iv = sorted((p[2], p[3]) for p in parsed if day in p[1])
            for i in range(1, len(iv)):
                if iv[i][0] < iv[i - 1][1]:
                    return u.inv(tid, "bad_input")
        total = sum(p[4] for p in parsed)
        if total < lo or total > hi:
            return u.inv(tid, "bad_input")
        dmap = {"M": "MO", "T": "TU", "W": "WE", "R": "TH", "F": "FR"}
        imap = {"M": 0, "T": 1, "W": 2, "R": 3, "F": 4}
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//block.py//EN"]
        for sid, days, st, en, cr in sorted(parsed, key=lambda x: (x[2], x[0])):
            ds = "".join(c for c in "MTWRF" if c in days)
            off = (imap[ds[0]] - start.weekday()) % 7
            d0 = start + datetime.timedelta(days=off)
            dt0 = f"{d0:%Y%m%d}T{st // 60:02d}{st % 60:02d}00"
            dt1 = f"{d0:%Y%m%d}T{en // 60:02d}{en % 60:02d}00"
            byday = ",".join(dmap[c] for c in ds)
            lines += [
                "BEGIN:VEVENT", f"UID:{sid}-{start.isoformat()}@block", f"SUMMARY:{sid}",
                f"DTSTART:{dt0}", f"DTEND:{dt1}",
                f"RRULE:FREQ=WEEKLY;BYDAY={byday};COUNT=16", "END:VEVENT",
            ]
        lines.append("END:VCALENDAR")
        return {"task_id": tid, "status": "valid", "total_credits": total,
                "section_count": len(parsed), "ics": "\r\n".join(lines) + "\r\n"}

    def render_1098t(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("tax_year", "box1_cents", "box5_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        year = u.int_in(d.get("tax_year"), 2000, 2100)
        box1 = u.int_in(d.get("box1_cents"), 0, 10 ** 12)
        box5 = u.int_in(d.get("box5_cents"), 0, 10 ** 12)
        if year is None or box1 is None or box5 is None:
            return u.inv(tid, "bad_input")
        net = box1 - box5
        if net < 0:
            net = 0
        if net <= 200000:
            aotc = net
        elif net >= 400000:
            aotc = 250000
        else:
            aotc = 200000 + (net - 200000) * 25 // 100
        cap = net if net < 1000000 else 1000000
        llc = cap * 20 // 100
        if llc > 200000:
            llc = 200000
        return {"task_id": tid, "status": "valid", "tax_year": year,
                "net_qualified_cents": net, "aotc_cents": aotc, "llc_cents": llc}

    def render_529(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("dist_cents", "tuition_cents", "fees_cents", "books_cents",
               "housing_cents", "coa_rb_cents", "aid_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in req:
            v = u.int_in(d.get(k), 0, 10 ** 12)
            if v is None:
                return u.inv(tid, "bad_input")
            vals[k] = v
        room = min(vals["housing_cents"], vals["coa_rb_cents"])
        qual = vals["tuition_cents"] + vals["fees_cents"] + vals["books_cents"] + room
        adjusted = qual - vals["aid_cents"]
        if adjusted < 0:
            adjusted = 0
        excess = vals["dist_cents"] - adjusted
        if excess < 0:
            excess = 0
        return {"task_id": tid, "status": "valid", "qualified_cents": qual,
                "aid_adjusted_cents": adjusted, "excess_529_cents": excess,
                "within_qualified": vals["dist_cents"] <= adjusted}

    def render_abet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "courses" not in d or d["courses"] is None:
            return u.need(tid, ["courses"])
        courses = d.get("courses")
        if not isinstance(courses, list) or not (1 <= len(courses) <= 50):
            return u.inv(tid, "bad_input")
        gmap = {"A": 400, "B": 300, "C": 200, "D": 100, "F": 0}
        calc = sci = lab = eng = des = 0
        bqp = bcr = 0
        for c in courses:
            if not isinstance(c, dict):
                return u.inv(tid, "bad_input")
            cat = c.get("cat")
            cr = u.int_in(c.get("cr"), 1, 12)
            gr = c.get("grade")
            lb = c.get("lb")
            ds = c.get("ds")
            if not isinstance(cat, str) or cat not in ("calc", "sci", "eng", "oth"):
                return u.inv(tid, "bad_input")
            if cr is None or not isinstance(gr, str) or gr not in gmap:
                return u.inv(tid, "bad_input")
            if not isinstance(lb, bool) or not isinstance(ds, bool):
                return u.inv(tid, "bad_input")
            if cat == "calc":
                calc += cr
            elif cat == "sci":
                sci += cr
            elif cat == "eng":
                eng += cr
            if lb and cat == "sci":
                lab += cr
            if ds and cat == "eng":
                des += cr
            if cat in ("calc", "sci"):
                bcr += cr
                bqp += cr * gmap[gr]
        gpa = u.div_he(bqp, bcr) if bcr > 0 else 0
        return {"task_id": tid, "status": "valid",
                "calculus_math_credits": calc, "basic_science_credits": sci,
                "science_lab_credits": lab, "engineering_credits": eng,
                "design_credits": des, "bcpm_credits": bcr,
                "bcpm_gpa_hundredths": gpa, "abet_30_ok": (calc + sci) >= 30,
                "abet_45_ok": eng >= 45}

    def render_standing(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("prior_gpa_hundredths", "prior_credits", "previous_standing")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        pg = u.int_in(d.get("prior_gpa_hundredths"), 0, 400)
        pc = u.int_in(d.get("prior_credits"), 0, 300)
        prev = d.get("previous_standing")
        if pg is None or pc is None or not isinstance(prev, str) or prev not in ("good", "probation"):
            return u.inv(tid, "bad_input")
        courses = d.get("courses")
        raw = d.get("courses_csv")
        if courses is None and raw is None:
            return u.need(tid, ["courses", "courses_csv"])
        gmap = {"A": 400, "B": 300, "C": 200, "D": 100, "F": 0}
        rows = []
        if courses is not None:
            if not isinstance(courses, list) or not (1 <= len(courses) <= 50):
                return u.inv(tid, "bad_input")
            for c in courses:
                if not isinstance(c, dict):
                    return u.inv(tid, "bad_input")
                code = u.str_id(c.get("code"), 80)
                cr = u.int_in(c.get("cr"), 1, 12)
                gr = c.get("grade")
                ct = c.get("counted")
                if code is None or cr is None or not isinstance(gr, str) or gr not in gmap:
                    return u.inv(tid, "bad_input")
                if not isinstance(ct, bool):
                    return u.inv(tid, "bad_input")
                rows.append((cr, gr, ct))
        else:
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("code", "cr", "grade", "counted"), max_rows=50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                code = u.str_id(row[0], 80)
                cr = u.csv_int(row[1], 1, 12)
                gr = row[2]
                ct = u.csv_bool(row[3])
                if code is None or cr is None or not isinstance(gr, str) or gr not in gmap or ct is None:
                    return u.inv(tid, "bad_input")
                rows.append((cr, gr, ct))
        attempted = sum(r[0] for r in rows)
        gc = sum(r[0] for r in rows if r[2])
        qp = sum(r[0] * gmap[r[1]] for r in rows if r[2])
        if gc <= 0:
            return u.inv(tid, "bad_input")
        tg = u.div_he(qp, gc)
        ccr = pc + gc
        cg = u.div_he(pg * pc + qp, ccr)
        ft = attempted >= 12
        if prev == "probation":
            st = "dismissal" if (tg < 200 or cg < 200) else "good_standing"
        elif tg < 200 or cg < 200:
            st = "probation"
        elif tg >= 350 and ft and cg >= 200:
            st = "deans_list"
        else:
            st = "good_standing"
        return {"task_id": tid, "status": "valid", "term_credits": attempted,
                "term_gpa_hundredths": tg, "cumulative_credits": ccr,
                "cumulative_gpa_hundredths": cg, "full_time": ft, "standing": st}

    RENDER_FNS = {
        "class-schedule-credit-check": render_schedule,
        "gov-edu-1098t-box1-box5-aotc": render_1098t,
        "gov-edu-529-qualified-expense-tie": render_529,
        "gov-edu-abet-premed-prereq-audit": render_abet,
        "gov-edu-academic-standing-eval": render_standing,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_tvs(tid, d, u):
        req = ("rail_nominal_mv", "rail_tol_pct", "tvs_vrwm_mv", "tvs_vclamp_mv", "ic_absmax_mv")
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        rn = u.int_in(d.get("rail_nominal_mv"), 1, 1000000)
        if rn is None:
            return u.inv(tid, "bad_rail_nominal_mv")
        rt = u.int_in(d.get("rail_tol_pct"), 0, 100)
        if rt is None:
            return u.inv(tid, "bad_rail_tol_pct")
        vw = u.int_in(d.get("tvs_vrwm_mv"), 1, 10000000)
        if vw is None:
            return u.inv(tid, "bad_tvs_vrwm_mv")
        vc = u.int_in(d.get("tvs_vclamp_mv"), 1, 10000000)
        if vc is None:
            return u.inv(tid, "bad_tvs_vclamp_mv")
        ic = u.int_in(d.get("ic_absmax_mv"), 1, 10000000)
        if ic is None:
            return u.inv(tid, "bad_ic_absmax_mv")
        max_rail = (rn * (100 + rt) + 99) // 100
        return {"task_id": tid, "status": "valid", "pass": bool(vw >= max_rail and vc <= ic), "max_rail_mv": max_rail, "vrwm_margin_mv": vw - max_rail, "clamp_margin_mv": ic - vc}

    def fn_render_sdk(tid, d, u):
        req = ("secure_boot_v2", "flash_enc_release", "uart_rom_dl_disabled", "psram_errata_ok")
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        for k in req:
            if not isinstance(d.get(k), bool):
                return u.inv(tid, "bad_" + k)
        vals = [d.get(k) for k in req]
        return {"task_id": tid, "status": "valid", "pass": bool(all(vals)), "checks_passed": sum(int(v) for v in vals)}

    def fn_render_mac(tid, d, u):
        req = ("rmii_50mhz_out", "strap_ok", "mac")
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        rmii = d.get("rmii_50mhz_out")
        strap = d.get("strap_ok")
        if not isinstance(rmii, bool):
            return u.inv(tid, "bad_rmii_50mhz_out")
        if not isinstance(strap, bool):
            return u.inv(tid, "bad_strap_ok")
        mac = d.get("mac")
        if not isinstance(mac, str):
            return u.inv(tid, "bad_mac")
        raw = mac.replace(":", "").replace("-", "")
        if len(raw) != 12 or any(c not in "0123456789abcdefABCDEF" for c in raw):
            return u.inv(tid, "bad_mac")
        first = int(raw[:2], 16)
        unicast = (first & 1) == 0
        local = (first & 2) != 0
        return {"task_id": tid, "status": "valid", "pass": bool(rmii and strap and unicast and local), "unicast": bool(unicast), "local": bool(local), "first_octet": first}

    def fn_render_poe(tid, d, u):
        req = ("poe_class", "pd_current_ma", "loop_res_mohm", "pd_load_mw", "dc_dc_eff_pct", "rectifier_drop_mv", "pse_budget_mw")
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        cls = d.get("poe_class")
        if not isinstance(cls, str) or cls not in ("af", "at", "bt"):
            return u.inv(tid, "bad_poe_class")
        bounds = (("pd_current_ma", 1, 2000), ("loop_res_mohm", 0, 100000), ("pd_load_mw", 0, 100000), ("dc_dc_eff_pct", 1, 100), ("rectifier_drop_mv", 0, 5000), ("pse_budget_mw", 0, 200000))
        v = {}
        for k, lo, hi in bounds:
            x = u.int_in(d.get(k), lo, hi)
            if x is None:
                return u.inv(tid, "bad_" + k)
            v[k] = x
        pse_min = 44000 if cls == "af" else 50000
        cur = v["pd_current_ma"]
        cable = u.div_he(cur * cur * v["loop_res_mohm"], 1000000)
        rect = u.div_he(cur * v["rectifier_drop_mv"], 1000)
        input_mw = u.div_he(pse_min * cur, 1000)
        avail = u.div_he((input_mw - cable - rect) * v["dc_dc_eff_pct"], 100)
        return {"task_id": tid, "status": "valid", "pass": bool(avail >= v["pd_load_mw"] and input_mw <= v["pse_budget_mw"]), "cable_loss_mw": cable, "rectifier_loss_mw": rect, "input_power_mw": input_mw, "available_load_mw": avail}

    def fn_render_ict(tid, d, u):
        req = ("rails", "sensors")
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        rails = d.get("rails")
        if not isinstance(rails, list) or len(rails) < 1 or len(rails) > 16:
            return u.inv(tid, "bad_rails")
        names = set()
        tps = set()
        for r in rails:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_rail_item")
            nm = r.get("name")
            tp = r.get("tp")
            if not isinstance(nm, str) or not nm or len(nm) > 40:
                return u.inv(tid, "bad_rail_name")
            if not isinstance(tp, str) or not tp or len(tp) > 40:
                return u.inv(tid, "bad_tp_name")
            lo = u.int_in(r.get("min_mv"), 0, 1000000)
            hi = u.int_in(r.get("max_mv"), 0, 1000000)
            if lo is None or hi is None or lo > hi:
                return u.inv(tid, "bad_rail_bounds")
            if nm in names:
                return u.inv(tid, "dup_rail")
            if tp in tps:
                return u.inv(tid, "tp_not_bijective")
            names.add(nm)
            tps.add(tp)
        sensors = d.get("sensors")
        if not isinstance(sensors, list) or len(sensors) < 1 or len(sensors) > 16:
            return u.inv(tid, "bad_sensors")
        seen = set()
        for s in sensors:
            if not isinstance(s, str) or not s or len(s) > 40:
                return u.inv(tid, "bad_sensor")
            if s in seen:
                return u.inv(tid, "dup_sensor")
            seen.add(s)
        stages = ["continuity", "rail_voltage", "idcode", "flash", "sensor_selftest", "burnin"]
        return {"task_id": tid, "status": "valid", "pass": True, "stage_order": stages, "rail_count": len(rails), "tp_count": len(tps), "sensor_count": len(sensors)}

    RENDER_FNS = {
        "sw-fw-esd-tvs-standoff-check": fn_render_tvs,
        "sw-fw-espidf-sdkconfig-security": fn_render_sdk,
        "sw-fw-eth-phy-mdio-mac-audit": fn_render_mac,
        "sw-fw-ethernet-poe-class-budget": fn_render_poe,
        "sw-fw-factory-ict-jig-sequence": fn_render_ict,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_kconfig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("configs", "deps", "selects", "prod")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        cfg, deps, sels, prod = d["configs"], d["deps"], d["selects"], d["prod"]
        if not isinstance(cfg, list) or not isinstance(deps, list) or not isinstance(sels, list):
            return u.inv(tid, "bad_list")
        if len(cfg) > 200 or len(deps) > 200 or len(sels) > 200:
            return u.inv(tid, "too_many")
        if not isinstance(prod, bool):
            return u.inv(tid, "bad_prod")
        chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_"
        def ok_sym(s):
            if len(s) < 8 or len(s) > 64 or not s.startswith("CONFIG_"):
                return False
            for ch in s:
                if ch not in chars:
                    return False
            return True
        yset = set()
        nodes = set()
        for item in cfg:
            if not isinstance(item, str) or len(item) > 90 or item.count("=") != 1:
                return u.inv(tid, "bad_config")
            a, b = item.split("=")
            if not ok_sym(a) or (b != "y" and b != "n"):
                return u.inv(tid, "bad_config")
            if a in nodes:
                return u.inv(tid, "dup_config")
            nodes.add(a)
            if b == "y":
                yset.add(a)
        def parse_edges(rows, code):
            m = {}
            for item in rows:
                if not isinstance(item, str) or len(item) > 140 or item.count(":") != 1:
                    return None, code
                a, b = item.split(":")
                if not ok_sym(a) or not ok_sym(b):
                    return None, code
                if a not in m:
                    m[a] = []
                if b not in m[a]:
                    m[a].append(b)
                nodes.add(a)
                nodes.add(b)
            return m, None
        dep_map, err = parse_edges(deps, "bad_dep")
        if err:
            return u.inv(tid, err)
        sel_map, err = parse_edges(sels, "bad_select")
        if err:
            return u.inv(tid, err)
        on = set()
        changed = True
        while changed:
            changed = False
            for s in sorted(nodes):
                if s in on:
                    continue
                trig = s in yset or any((src in on and s in sel_map[src]) for src in sel_map)
                if trig and all(dep in on for dep in dep_map.get(s, [])):
                    on.add(s)
                    changed = True
        ignored = [s for s in sorted(yset) if s not in on]
        selected = [s for s in sorted(on) if s not in yset]
        unmet = sorted(set(s + ":" + dep for s in sorted(yset) for dep in dep_map.get(s, []) if dep not in on))
        leaks = [s for s in sorted(on) if prod and ("DEBUG" in s or "UART" in s)]
        return {
            "task_id": tid, "status": "valid", "active_count": len(on),
            "active_symbols": sorted(on), "ignored_symbols": ignored,
            "selected_symbols": selected, "unmet_deps": unmet,
            "prod_leaks": leaks, "prod_clean": len(leaks) == 0,
        }

    def fn_render_zigbee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("wifi_channels", "wifi_width_mhz", "zigbee_channels")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        wc, width, zc = d["wifi_channels"], d["wifi_width_mhz"], d["zigbee_channels"]
        if not isinstance(wc, list) or len(wc) < 1 or len(wc) > 64:
            return u.inv(tid, "bad_wifi")
        wifi = []
        seen = set()
        for item in wc:
            ch = u.int_in(item, 1, 14)
            if ch is None:
                return u.inv(tid, "bad_wifi")
            if ch in seen:
                return u.inv(tid, "dup_wifi")
            seen.add(ch)
            wifi.append(ch)
        w = u.int_in(width, 0, 1000)
        if w is None or (w != 20 and w != 40):
            return u.inv(tid, "bad_width")
        if not isinstance(zc, list) or len(zc) < 1 or len(zc) > 64:
            return u.inv(tid, "bad_zigbee")
        zigbee = []
        seen_z = set()
        for item in zc:
            ch = u.int_in(item, 11, 26)
            if ch is None:
                return u.inv(tid, "bad_zigbee")
            if ch in seen_z:
                return u.inv(tid, "dup_zigbee")
            seen_z.add(ch)
            zigbee.append(ch)
        half = 10 if w == 20 else 20
        rows = []
        for z in zigbee:
            zf = 2405 + 5 * (z - 11)
            zlo, zhi = zf - 1, zf + 1
            total = 0
            for c in wifi:
                fc = 2407 + 5 * c if c < 14 else 2484
                wlo, whi = fc - half, fc + half
                lo = zlo if zlo > wlo else wlo
                hi = zhi if zhi < whi else whi
                if hi > lo:
                    total += hi - lo
            rows.append((total, z))
        rows.sort()
        return {
            "task_id": tid, "status": "valid",
            "best_channel": rows[0][1], "best_overlap_mhz": rows[0][0],
            "ranked_channels": [r[1] for r in rows],
            "overlaps_mhz": [r[0] for r in rows],
        }

    def fn_render_uart(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("peripheral_clock_hz", "baud_rate")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        clk = u.int_in(d["peripheral_clock_hz"], 1, 2000000000)
        if clk is None:
            return u.inv(tid, "bad_clock")
        baud = u.int_in(d["baud_rate"], 1, 100000000)
        if baud is None:
            return u.inv(tid, "bad_baud")
        brr = u.div_he(clk, baud)
        if brr < 1 or brr > 65535:
            return u.inv(tid, "brr_range")
        mantissa = brr >> 4
        fraction = brr & 15
        actual = u.div_he(clk * 1000, brr)
        diff = clk - baud * brr
        if diff < 0:
            diff = -diff
        err = u.div_he(diff * 10000, brr * baud)
        ok = diff * 50 <= brr * baud
        return {
            "task_id": tid, "status": "valid", "brr": brr,
            "mantissa": mantissa, "fraction": fraction,
            "actual_baud_mbaud": actual, "error_percent_x100": err,
            "within_tolerance": ok,
        }

    def fn_render_divider(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("vin_mv", "vout_target_mv", "current_budget_ua")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vin = u.int_in(d["vin_mv"], 100, 100000)
        if vin is None:
            return u.inv(tid, "bad_vin")
        target = u.int_in(d["vout_target_mv"], 1, 100000)
        if target is None:
            return u.inv(tid, "bad_vout")
        budget = u.int_in(d["current_budget_ua"], 1, 100000000)
        if budget is None:
            return u.inv(tid, "bad_budget")
        if target >= vin:
            return u.inv(tid, "bad_ratio")
        base = [100, 102, 105, 107, 110, 113, 115, 118, 121, 124, 127, 130, 133, 137, 140, 143,
                147, 150, 154, 158, 162, 165, 169, 174, 178, 182, 187, 191, 196, 200, 205, 210,
                215, 221, 226, 232, 237, 243, 249, 255, 261, 267, 274, 280, 287, 294, 301, 309,
                316, 324, 332, 340, 348, 357, 365, 374, 383, 392, 402, 412, 422, 432, 442, 453,
                464, 475, 487, 499, 511, 523, 536, 549, 562, 576, 590, 604, 619, 634, 649, 665,
                681, 698, 715, 732, 750, 768, 787, 806, 825, 845, 866, 887, 909, 931, 953, 976]
        vals = [b * m for m in (1, 10, 100, 1000) for b in base]
        best_r1 = best_r2 = best_s = best_dev = 0
        for r1 in vals:
            for r2 in vals:
                s = r1 + r2
                if vin * 1000 > budget * s:
                    continue
                dev = vin * r2 - target * s
                if dev < 0:
                    dev = -dev
                take = False
                if best_r1 == 0:
                    take = True
                else:
                    lhs = dev * best_s
                    rhs = best_dev * s
                    if lhs < rhs:
                        take = True
                    elif lhs == rhs:
                        if s < best_s:
                            take = True
                        elif s == best_s and (r1 < best_r1 or (r1 == best_r1 and r2 < best_r2)):
                            take = True
                if take:
                    best_r1, best_r2, best_s, best_dev = r1, r2, s, dev
        if best_r1 == 0:
            return u.inv(tid, "no_pair")
        s = best_s
        actual = u.div_he(vin * best_r2, s)
        err_x100 = u.div_he(best_dev * 10000, target * s)
        dmin_num = vin * 99 * best_r2
        dmax_num = vin * 101 * best_r2
        dmin_den = 101 * best_r1 + 99 * best_r2
        dmax_den = 99 * best_r1 + 101 * best_r2
        vmin = u.div_he(dmin_num, dmin_den)
        vmax = u.div_he(dmax_num, dmax_den)
        dmin = dmin_num - target * dmin_den
        if dmin < 0:
            dmin = -dmin
        dmax = dmax_num - target * dmax_den
        if dmax < 0:
            dmax = -dmax
        if dmin * dmax_den >= dmax * dmin_den:
            worst = u.div_he(dmin * 10000, target * dmin_den)
        else:
            worst = u.div_he(dmax * 10000, target * dmax_den)
        current = u.div_he(vin * 1000, s)
        p1 = u.div_he(vin * vin * best_r1, s * s)
        p2 = u.div_he(vin * vin * best_r2, s * s)
        return {
            "task_id": tid, "status": "valid", "r1_ohm": best_r1, "r2_ohm": best_r2,
            "vout_actual_mv": actual, "error_percent_x100": err_x100,
            "worst_case_vout_min_mv": vmin, "worst_case_vout_max_mv": vmax,
            "worst_case_error_percent_x100": worst, "divider_current_ua": current,
            "r1_power_uw": p1, "r2_power_uw": p2,
            "within_current_budget": vin * 1000 <= budget * s,
            "within_power_rating": p1 <= 250000 and p2 <= 250000,
        }

    RENDER_FNS = {
        "sw-fw-zephyr-kconfig-dep-audit": fn_render_kconfig,
        "sw-fw-zigbee-channel-coex-map": fn_render_zigbee,
        "uart-baud-error-check": fn_render_uart,
        "voltage-divider-e96-pick": fn_render_divider,
    }
    return RENDER_FNS


def _init_b3():
    def fn_goodwill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        got = {}
        for k in ("ca", "fv", "gw"):
            if k not in d or d[k] is None:
                miss.append(k)
                continue
            v = u.int_in(d[k], 0, 10 ** 12)
            if v is None:
                return u.inv(tid, "bad_" + k)
            got[k] = v
        if miss:
            return u.need(tid, miss)
        ca, fv, gw = got["ca"], got["fv"], got["gw"]
        loss = ca - fv
        if loss < 0:
            loss = 0
        if loss > gw:
            loss = gw
        return {"task_id": tid, "status": "valid", "impairment": loss,
                "goodwill_after": gw - loss, "carrying_after": ca - loss}

    def fn_ias29(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        specs = (("hc", 0, 10 ** 12), ("tc", 1, 10 ** 9), ("pc", 1, 10 ** 9),
                 ("ma", 0, 10 ** 12), ("ml", 0, 10 ** 12))
        miss = []
        got = {}
        for k, lo, hi in specs:
            if k not in d or d[k] is None:
                miss.append(k)
                continue
            v = u.int_in(d[k], lo, hi)
            if v is None:
                return u.inv(tid, "bad_" + k)
            got[k] = v
        if miss:
            return u.need(tid, miss)
        hc, tc, pc, ma, ml = got["hc"], got["tc"], got["pc"], got["ma"], got["ml"]
        if pc < tc:
            return u.inv(tid, "bad_cpi_order")
        restated = u.div_he(hc * pc, tc)
        ga = u.div_he(ma * (pc - tc), tc)
        gl = u.div_he(ml * (pc - tc), tc)
        return {"task_id": tid, "status": "valid", "restated_cost": restated,
                "monetary_gain_loss": ga - gl}

    def fn_nacha(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        rt = None
        if "rt" not in d or d["rt"] is None:
            miss.append("rt")
        else:
            rt = u.str_id(d["rt"], cap=16)
            if rt is None or len(rt) != 8 or not all("0" <= c <= "9" for c in rt):
                return u.inv(tid, "bad_rt")
        acct = None
        if "acct" not in d or d["acct"] is None:
            miss.append("acct")
        else:
            acct = u.str_id(d["acct"], cap=80)
            if acct is None or len(acct) == 0:
                return u.inv(tid, "bad_acct")
        got = {}
        for k, hi in (("amt", 10 ** 12), ("bt", 10 ** 12), ("ft", 10 ** 12), ("rc", 10 ** 9)):
            if k not in d or d[k] is None:
                miss.append(k)
                continue
            v = u.int_in(d[k], 0, hi)
            if v is None:
                return u.inv(tid, "bad_" + k)
            got[k] = v
        if miss:
            return u.need(tid, miss)
        rh = (int(rt) * 1000003) % (10 ** 10)
        blocks = (got["rc"] + 9) // 10
        return {"task_id": tid, "status": "valid", "routing_hash": rh,
                "total_tie": got["amt"] == got["bt"] and got["bt"] == got["ft"],
                "block_count": blocks, "padded_records": blocks * 10}

    def fn_nostro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        ref = None
        if "ref" not in d or d["ref"] is None:
            miss.append("ref")
        else:
            ref = u.str_id(d["ref"], cap=80)
            if ref is None or len(ref) == 0:
                return u.inv(tid, "bad_ref")
        na = va = None
        for k in ("na", "va"):
            if k not in d or d[k] is None:
                miss.append(k)
                continue
            v = u.int_in(d[k], 0, 10 ** 12)
            if v is None:
                return u.inv(tid, "bad_" + k)
            if k == "na":
                na = v
            else:
                va = v
        bvd = bkd = None
        for k in ("bvd", "bkd"):
            if k not in d or d[k] is None:
                miss.append(k)
                continue
            v = u.parse_date(d[k])
            if v is None:
                return u.inv(tid, "bad_" + k)
            if k == "bvd":
                bvd = v
            else:
                bkd = v
        fee = None
        if "fee" not in d or d["fee"] is None:
            miss.append("fee")
        else:
            fee = u.int_in(d["fee"], 0, 10 ** 12)
            if fee is None:
                return u.inv(tid, "bad_fee")
        if miss:
            return u.need(tid, miss)
        diff = na - va
        gap = (bvd - bkd).days
        if diff == 0 and gap == 0:
            cls = "matched"
        elif diff == 0:
            cls = "value_date_float"
        elif diff == fee and gap == 0:
            cls = "unbooked_fee"
        elif diff == fee:
            cls = "fee_and_float"
        else:
            cls = "missing_cover_wire"
        return {"task_id": tid, "status": "valid", "classification": cls,
                "diff": diff, "date_gap_days": gap, "residual": diff - fee}

    def fn_sepa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        got = {}
        for k, hi in (("gn", 10 ** 9), ("gs", 10 ** 15), ("pn", 10 ** 9),
                      ("ps", 10 ** 15), ("tn", 10 ** 9), ("ts", 10 ** 15)):
            if k not in d or d[k] is None:
                miss.append(k)
                continue
            v = u.int_in(d[k], 0, hi)
            if v is None:
                return u.inv(tid, "bad_" + k)
            got[k] = v
        strs = {}
        for k in ("diban", "ciban", "bic"):
            if k not in d or d[k] is None:
                miss.append(k)
                continue
            v = u.str_id(d[k], cap=40)
            if v is None:
                return u.inv(tid, "bad_" + k)
            strs[k] = v
        if miss:
            return u.need(tid, miss)
        def iban_ok(s):
            if len(s) < 15 or len(s) > 34:
                return False
            for c in s:
                if not ("A" <= c <= "Z" or "0" <= c <= "9"):
                    return False
            return ("A" <= s[0] <= "Z" and "A" <= s[1] <= "Z" and
                    "0" <= s[2] <= "9" and "0" <= s[3] <= "9")
        def bic_ok(s):
            if len(s) != 8 and len(s) != 11:
                return False
            for c in s:
                if not ("A" <= c <= "Z" or "0" <= c <= "9"):
                    return False
            for i in range(6):
                if not ("A" <= s[i] <= "Z"):
                    return False
            if len(s) == 11:
                return True
            return True
        if not iban_ok(strs["diban"]):
            return u.inv(tid, "bad_diban")
        if not iban_ok(strs["ciban"]):
            return u.inv(tid, "bad_ciban")
        if not bic_ok(strs["bic"]):
            return u.inv(tid, "bad_bic")
        counts_tie = got["gn"] == got["pn"] and got["pn"] == got["tn"]
        sums_tie = got["gs"] == got["ps"] and got["ps"] == got["ts"]
        return {"task_id": tid, "status": "valid", "counts_tie": counts_tie,
                "sums_tie": sums_tie}

    RENDER_FNS = {
        "fin-gl-goodwill-impair-asc350": fn_goodwill,
        "fin-gl-ias29-hyperinflation-adj": fn_ias29,
        "fin-gl-nacha-control-hash-audit": fn_nacha,
        "fin-gl-nostro-vostro-break-log": fn_nostro,
        "fin-gl-sepa-pain001-xml-check": fn_sepa,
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
