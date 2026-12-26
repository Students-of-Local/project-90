#!/usr/bin/env python3
"""Clean-room independent verifier for class-schedule-credit-check."""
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
    def check_schedule(tid, d, u):
        import datetime
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        required = ("secs", "min_cr", "max_cr", "start_date")
        absent = []
        for k in required:
            if k not in d or d[k] is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        min_cr = u.int_in(d.get("min_cr"), 0, 100)
        max_cr = u.int_in(d.get("max_cr"), 0, 100)
        term_start = u.parse_date(d.get("start_date"))
        if min_cr is None or max_cr is None or term_start is None or min_cr > max_cr:
            return u.inv(tid, "bad_input")
        secs = d.get("secs")
        if not isinstance(secs, list) or len(secs) < 1 or len(secs) > 50:
            return u.inv(tid, "bad_input")
        rows = []
        for item in secs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            sid = u.str_id(item.get("id"), 80)
            days = item.get("days")
            if sid is None or not isinstance(days, str) or len(days) < 1 or len(days) > 5:
                return u.inv(tid, "bad_input")
            chars = list(days)
            if not all(isinstance(c, str) and c in "MTWRF" for c in chars):
                return u.inv(tid, "bad_input")
            if len(set(chars)) != len(chars):
                return u.inv(tid, "bad_input")
            start = u.int_in(item.get("start"), 0, 1439)
            end = u.int_in(item.get("end"), 1, 1439)
            cr = u.int_in(item.get("cr"), 1, 12)
            if start is None or end is None or cr is None or start >= end:
                return u.inv(tid, "bad_input")
            rows.append((sid, days, start, end, cr))
        for day in "MTWRF":
            ints = sorted((r[2], r[3]) for r in rows if day in r[1])
            prev_end = -1
            for a, b in ints:
                if prev_end > a:
                    return u.inv(tid, "bad_input")
                prev_end = b
        total = sum(r[4] for r in rows)
        if not (min_cr <= total <= max_cr):
            return u.inv(tid, "bad_input")
        daymap = {"M": "MO", "T": "TU", "W": "WE", "R": "TH", "F": "FR"}
        idxmap = {"M": 0, "T": 1, "W": 2, "R": 3, "F": 4}
        out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//block.py//EN"]
        for sid, days, start, end, cr in sorted(rows, key=lambda x: (x[2], x[0])):
            ordered = "".join(c for c in "MTWRF" if c in days)
            delta = (idxmap[ordered[0]] - term_start.weekday()) % 7
            first = term_start + datetime.timedelta(days=delta)
            ts = f"{first:%Y%m%d}T{start // 60:02d}{start % 60:02d}00"
            te = f"{first:%Y%m%d}T{end // 60:02d}{end % 60:02d}00"
            bd = ",".join(daymap[c] for c in ordered)
            out.extend([
                "BEGIN:VEVENT", f"UID:{sid}-{term_start.isoformat()}@block", f"SUMMARY:{sid}",
                f"DTSTART:{ts}", f"DTEND:{te}",
                f"RRULE:FREQ=WEEKLY;BYDAY={bd};COUNT=16", "END:VEVENT",
            ])
        out.append("END:VCALENDAR")
        ics = "\r\n".join(out) + "\r\n"
        return {"task_id": tid, "status": "valid", "total_credits": total,
                "section_count": len(rows), "ics": ics}

    def check_1098t(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        need = []
        for k in ("tax_year", "box1_cents", "box5_cents"):
            if k not in d or d[k] is None:
                need.append(k)
        if need:
            return u.need(tid, need)
        year = u.int_in(d.get("tax_year"), 2000, 2100)
        b1 = u.int_in(d.get("box1_cents"), 0, 10 ** 12)
        b5 = u.int_in(d.get("box5_cents"), 0, 10 ** 12)
        if year is None or b1 is None or b5 is None:
            return u.inv(tid, "bad_input")
        net = b1 - b5
        if net < 0:
            net = 0
        aotc = min(250000, max(0, net))
        if 200000 < net < 400000:
            aotc = 200000 + (net - 200000) * 25 // 100
        llc = min(200000, min(net, 1000000) * 20 // 100)
        return {"task_id": tid, "status": "valid", "tax_year": year,
                "net_qualified_cents": net, "aotc_cents": aotc, "llc_cents": llc}

    def check_529(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        fields = ("dist_cents", "tuition_cents", "fees_cents", "books_cents",
                  "housing_cents", "coa_rb_cents", "aid_cents")
        lacking = [f for f in fields if f not in d or d[f] is None]
        if lacking:
            return u.need(tid, lacking)
        got = {}
        for f in fields:
            n = u.int_in(d.get(f), 0, 10 ** 12)
            if n is None:
                return u.inv(tid, "bad_input")
            got[f] = n
        housing = got["housing_cents"]
        cap = got["coa_rb_cents"]
        room = housing if housing <= cap else cap
        qualified = got["tuition_cents"] + got["fees_cents"] + got["books_cents"] + room
        after = qualified - got["aid_cents"]
        if after < 0:
            after = 0
        excess = got["dist_cents"] - after
        if excess < 0:
            excess = 0
        return {"task_id": tid, "status": "valid", "qualified_cents": qualified,
                "aid_adjusted_cents": after, "excess_529_cents": excess,
                "within_qualified": got["dist_cents"] <= after}

    def check_abet(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        if "courses" not in d or d["courses"] is None:
            return u.need(tid, ["courses"])
        courses = d.get("courses")
        if not isinstance(courses, list) or len(courses) < 1 or len(courses) > 50:
            return u.inv(tid, "bad_input")
        points = {"A": 400, "B": 300, "C": 200, "D": 100, "F": 0}
        calc = sci = lab = eng = des = 0
        qp = bcr = 0
        for row in courses:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_input")
            cat = row.get("cat")
            cr = u.int_in(row.get("cr"), 1, 12)
            gr = row.get("grade")
            lb = row.get("lb")
            ds = row.get("ds")
            if not isinstance(cat, str) or cat not in ("calc", "sci", "eng", "oth"):
                return u.inv(tid, "bad_input")
            if cr is None or not isinstance(gr, str) or gr not in points:
                return u.inv(tid, "bad_input")
            if type(lb) is not bool or type(ds) is not bool:
                return u.inv(tid, "bad_input")
            if cat == "calc":
                calc += cr
            elif cat == "sci":
                sci += cr
            elif cat == "eng":
                eng += cr
            if cat == "sci" and lb:
                lab += cr
            if cat == "eng" and ds:
                des += cr
            if cat == "calc" or cat == "sci":
                bcr += cr
                qp += cr * points[gr]
        gpa = u.div_he(qp, bcr) if bcr > 0 else 0
        return {"task_id": tid, "status": "valid",
                "calculus_math_credits": calc, "basic_science_credits": sci,
                "science_lab_credits": lab, "engineering_credits": eng,
                "design_credits": des, "bcpm_credits": bcr,
                "bcpm_gpa_hundredths": gpa, "abet_30_ok": (calc + sci) >= 30,
                "abet_45_ok": eng >= 45}

    def check_standing(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("prior_gpa_hundredths", "prior_credits", "previous_standing"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        pg = u.int_in(d.get("prior_gpa_hundredths"), 0, 400)
        pc = u.int_in(d.get("prior_credits"), 0, 300)
        prev = d.get("previous_standing")
        if pg is None or pc is None or not isinstance(prev, str) or prev not in ("good", "probation"):
            return u.inv(tid, "bad_input")
        cj = d.get("courses")
        csv_raw = d.get("courses_csv")
        if cj is None and csv_raw is None:
            return u.need(tid, ["courses", "courses_csv"])
        grade_map = {"A": 400, "B": 300, "C": 200, "D": 100, "F": 0}
        rows = []
        if cj is not None:
            if not isinstance(cj, list) or len(cj) < 1 or len(cj) > 50:
                return u.inv(tid, "bad_input")
            for c in cj:
                if not isinstance(c, dict):
                    return u.inv(tid, "bad_input")
                code = u.str_id(c.get("code"), 80)
                cr = u.int_in(c.get("cr"), 1, 12)
                gr = c.get("grade")
                ct = c.get("counted")
                if code is None or cr is None or not isinstance(gr, str) or gr not in grade_map:
                    return u.inv(tid, "bad_input")
                if type(ct) is not bool:
                    return u.inv(tid, "bad_input")
                rows.append((cr, gr, ct))
        else:
            if not isinstance(csv_raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(csv_raw, ("code", "cr", "grade", "counted"), max_rows=50)
            if parsed is None or len(parsed) == 0:
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                code = u.str_id(row[0], 80)
                cr = u.csv_int(row[1], 1, 12)
                gr = row[2]
                ct = u.csv_bool(row[3])
                if code is None or cr is None or not isinstance(gr, str) or gr not in grade_map or ct is None:
                    return u.inv(tid, "bad_input")
                rows.append((cr, gr, ct))
        attempted = sum(r[0] for r in rows)
        counted_cr = sum(r[0] for r in rows if r[2])
        qp = sum(r[0] * grade_map[r[1]] for r in rows if r[2])
        if counted_cr <= 0:
            return u.inv(tid, "bad_input")
        term_gpa = u.div_he(qp, counted_cr)
        cum_cr = pc + counted_cr
        cum_gpa = u.div_he(pg * pc + qp, cum_cr)
        full_time = attempted >= 12
        if prev == "probation":
            if term_gpa < 200 or cum_gpa < 200:
                standing = "dismissal"
            else:
                standing = "good_standing"
        elif term_gpa < 200 or cum_gpa < 200:
            standing = "probation"
        elif term_gpa >= 350 and full_time and cum_gpa >= 200:
            standing = "deans_list"
        else:
            standing = "good_standing"
        return {"task_id": tid, "status": "valid", "term_credits": attempted,
                "term_gpa_hundredths": term_gpa, "cumulative_credits": cum_cr,
                "cumulative_gpa_hundredths": cum_gpa, "full_time": full_time,
                "standing": standing}

    CHECK_FNS = {
        "class-schedule-credit-check": check_schedule,
        "gov-edu-1098t-box1-box5-aotc": check_1098t,
        "gov-edu-529-qualified-expense-tie": check_529,
        "gov-edu-abet-premed-prereq-audit": check_abet,
        "gov-edu-academic-standing-eval": check_standing,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_tvs(tid, d, u):
        fields = ("rail_nominal_mv", "rail_tol_pct", "tvs_vrwm_mv", "tvs_vclamp_mv", "ic_absmax_mv")
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        miss = sorted(f for f in fields if f not in d or d[f] is None)
        if miss:
            return u.need(tid, miss)
        nominal = u.int_in(d.get("rail_nominal_mv"), 1, 1000000)
        tol = u.int_in(d.get("rail_tol_pct"), 0, 100)
        vrwm = u.int_in(d.get("tvs_vrwm_mv"), 1, 10000000)
        vclamp = u.int_in(d.get("tvs_vclamp_mv"), 1, 10000000)
        absmax = u.int_in(d.get("ic_absmax_mv"), 1, 10000000)
        if nominal is None:
            return u.inv(tid, "bad_rail_nominal_mv")
        if tol is None:
            return u.inv(tid, "bad_rail_tol_pct")
        if vrwm is None:
            return u.inv(tid, "bad_tvs_vrwm_mv")
        if vclamp is None:
            return u.inv(tid, "bad_tvs_vclamp_mv")
        if absmax is None:
            return u.inv(tid, "bad_ic_absmax_mv")
        hi = (nominal * (100 + tol) + 99) // 100
        good = vrwm >= hi and vclamp <= absmax
        return {"task_id": tid, "status": "valid", "pass": bool(good), "max_rail_mv": hi, "vrwm_margin_mv": vrwm - hi, "clamp_margin_mv": absmax - vclamp}

    def fn_check_sdk(tid, d, u):
        names = ("secure_boot_v2", "flash_enc_release", "uart_rom_dl_disabled", "psram_errata_ok")
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = sorted(n for n in names if n not in d or d[n] is None)
        if missing:
            return u.need(tid, missing)
        for n in names:
            val = d.get(n)
            if type(val) is not bool:
                return u.inv(tid, "bad_" + n)
        results = [d.get(n) for n in names]
        return {"task_id": tid, "status": "valid", "pass": bool(all(results)), "checks_passed": sum(int(x) for x in results)}

    def fn_check_mac(tid, d, u):
        req = ("rmii_50mhz_out", "strap_ok", "mac")
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        b1 = d.get("rmii_50mhz_out")
        b2 = d.get("strap_ok")
        if not isinstance(b1, bool):
            return u.inv(tid, "bad_rmii_50mhz_out")
        if not isinstance(b2, bool):
            return u.inv(tid, "bad_strap_ok")
        mac = d.get("mac")
        if not isinstance(mac, str):
            return u.inv(tid, "bad_mac")
        clean = mac.replace(":", "").replace("-", "")
        if len(clean) != 12:
            return u.inv(tid, "bad_mac")
        for ch in clean:
            if ch not in "0123456789abcdefABCDEF":
                return u.inv(tid, "bad_mac")
        octet = int(clean[:2], 16)
        is_unicast = (octet & 1) == 0
        is_local = (octet & 2) != 0
        return {"task_id": tid, "status": "valid", "pass": bool(b1 and b2 and is_unicast and is_local), "unicast": bool(is_unicast), "local": bool(is_local), "first_octet": octet}

    def fn_check_poe(tid, d, u):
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
        vals = {}
        for key, low, high in bounds:
            val = u.int_in(d.get(key), low, high)
            if val is None:
                return u.inv(tid, "bad_" + key)
            vals[key] = val
        pse_mv = 44000 if cls == "af" else 50000
        i_ma = vals["pd_current_ma"]
        cable_mw = u.div_he(i_ma * i_ma * vals["loop_res_mohm"], 1000000)
        rect_mw = u.div_he(i_ma * vals["rectifier_drop_mv"], 1000)
        in_mw = u.div_he(pse_mv * i_ma, 1000)
        load_mw = u.div_he((in_mw - cable_mw - rect_mw) * vals["dc_dc_eff_pct"], 100)
        ok = load_mw >= vals["pd_load_mw"] and in_mw <= vals["pse_budget_mw"]
        return {"task_id": tid, "status": "valid", "pass": bool(ok), "cable_loss_mw": cable_mw, "rectifier_loss_mw": rect_mw, "input_power_mw": in_mw, "available_load_mw": load_mw}

    def fn_check_ict(tid, d, u):
        req = ("rails", "sensors")
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_dict")
        missing = sorted(k for k in req if k not in d or d[k] is None)
        if missing:
            return u.need(tid, missing)
        rails = d.get("rails")
        if not isinstance(rails, list) or len(rails) < 1 or len(rails) > 16:
            return u.inv(tid, "bad_rails")
        rail_names = set()
        tp_names = set()
        for item in rails:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_rail_item")
            name = item.get("name")
            tp = item.get("tp")
            if not isinstance(name, str) or not name or len(name) > 40:
                return u.inv(tid, "bad_rail_name")
            if not isinstance(tp, str) or not tp or len(tp) > 40:
                return u.inv(tid, "bad_tp_name")
            min_mv = u.int_in(item.get("min_mv"), 0, 1000000)
            max_mv = u.int_in(item.get("max_mv"), 0, 1000000)
            if min_mv is None or max_mv is None or min_mv > max_mv:
                return u.inv(tid, "bad_rail_bounds")
            if name in rail_names:
                return u.inv(tid, "dup_rail")
            if tp in tp_names:
                return u.inv(tid, "tp_not_bijective")
            rail_names.add(name)
            tp_names.add(tp)
        sensors = d.get("sensors")
        if not isinstance(sensors, list) or len(sensors) < 1 or len(sensors) > 16:
            return u.inv(tid, "bad_sensors")
        sensor_set = set()
        for item in sensors:
            if not isinstance(item, str) or not item or len(item) > 40:
                return u.inv(tid, "bad_sensor")
            if item in sensor_set:
                return u.inv(tid, "dup_sensor")
            sensor_set.add(item)
        order = ["continuity", "rail_voltage", "idcode", "flash", "sensor_selftest", "burnin"]
        return {"task_id": tid, "status": "valid", "pass": True, "stage_order": order, "rail_count": len(rails), "tp_count": len(tp_names), "sensor_count": len(sensors)}

    CHECK_FNS = {
        "sw-fw-esd-tvs-standoff-check": fn_check_tvs,
        "sw-fw-espidf-sdkconfig-security": fn_check_sdk,
        "sw-fw-eth-phy-mdio-mac-audit": fn_check_mac,
        "sw-fw-ethernet-poe-class-budget": fn_check_poe,
        "sw-fw-factory-ict-jig-sequence": fn_check_ict,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_kconfig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("configs", "deps", "selects", "prod")
        absent = [n for n in names if n not in d or d[n] is None]
        if absent:
            return u.need(tid, absent)
        configs, deps, selects, prod = d["configs"], d["deps"], d["selects"], d["prod"]
        if not isinstance(configs, list) or not isinstance(deps, list) or not isinstance(selects, list):
            return u.inv(tid, "bad_list")
        if len(configs) > 200 or len(deps) > 200 or len(selects) > 200:
            return u.inv(tid, "too_many")
        if not isinstance(prod, bool):
            return u.inv(tid, "bad_prod")
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_"
        def valid_name(s):
            if len(s) < 8 or len(s) > 64 or not s.startswith("CONFIG_"):
                return False
            for ch in s:
                if ch not in alphabet:
                    return False
            return True
        on_cfg = set()
        all_nodes = set()
        for row in configs:
            if not isinstance(row, str) or len(row) > 90 or row.count("=") != 1:
                return u.inv(tid, "bad_config")
            sym, val = row.split("=")
            if not valid_name(sym) or (val != "y" and val != "n"):
                return u.inv(tid, "bad_config")
            if sym in all_nodes:
                return u.inv(tid, "dup_config")
            all_nodes.add(sym)
            if val == "y":
                on_cfg.add(sym)
        def build_map(rows, code):
            out = {}
            for row in rows:
                if not isinstance(row, str) or len(row) > 140 or row.count(":") != 1:
                    return None, code
                left, right = row.split(":")
                if not valid_name(left) or not valid_name(right):
                    return None, code
                if left not in out:
                    out[left] = []
                if right not in out[left]:
                    out[left].append(right)
                all_nodes.add(left)
                all_nodes.add(right)
            return out, None
        dep_map, bad = build_map(deps, "bad_dep")
        if bad:
            return u.inv(tid, bad)
        sel_map, bad = build_map(selects, "bad_select")
        if bad:
            return u.inv(tid, bad)
        active = set()
        moved = True
        while moved:
            moved = False
            for sym in sorted(all_nodes):
                if sym in active:
                    continue
                source = sym in on_cfg
                if not source:
                    for src in sorted(sel_map):
                        if src in active and sym in sel_map[src]:
                            source = True
                            break
                if source:
                    ready = True
                    for dep in dep_map.get(sym, []):
                        if dep not in active:
                            ready = False
                            break
                    if ready:
                        active.add(sym)
                        moved = True
        ignored = []
        for sym in sorted(on_cfg):
            if sym not in active:
                ignored.append(sym)
        selected = []
        for sym in sorted(active):
            if sym not in on_cfg:
                selected.append(sym)
        unmet_set = set()
        for sym in sorted(on_cfg):
            for dep in dep_map.get(sym, []):
                if dep not in active:
                    unmet_set.add(sym + ":" + dep)
        leaks = []
        if prod:
            for sym in sorted(active):
                if "DEBUG" in sym or "UART" in sym:
                    leaks.append(sym)
        return {
            "task_id": tid, "status": "valid", "active_count": len(active),
            "active_symbols": sorted(active), "ignored_symbols": ignored,
            "selected_symbols": selected, "unmet_deps": sorted(unmet_set),
            "prod_leaks": leaks, "prod_clean": len(leaks) == 0,
        }

    def fn_check_zigbee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("wifi_channels", "wifi_width_mhz", "zigbee_channels")
        absent = [n for n in names if n not in d or d[n] is None]
        if absent:
            return u.need(tid, absent)
        raw_wifi, raw_width, raw_zigbee = d["wifi_channels"], d["wifi_width_mhz"], d["zigbee_channels"]
        if not isinstance(raw_wifi, list) or len(raw_wifi) < 1 or len(raw_wifi) > 64:
            return u.inv(tid, "bad_wifi")
        wifi = []
        used = set()
        for v in raw_wifi:
            ch = u.int_in(v, 1, 14)
            if ch is None:
                return u.inv(tid, "bad_wifi")
            if ch in used:
                return u.inv(tid, "dup_wifi")
            used.add(ch)
            wifi.append(ch)
        width = u.int_in(raw_width, 0, 1000)
        if width is None or (width != 20 and width != 40):
            return u.inv(tid, "bad_width")
        if not isinstance(raw_zigbee, list) or len(raw_zigbee) < 1 or len(raw_zigbee) > 64:
            return u.inv(tid, "bad_zigbee")
        zigbee = []
        used_z = set()
        for v in raw_zigbee:
            ch = u.int_in(v, 11, 26)
            if ch is None:
                return u.inv(tid, "bad_zigbee")
            if ch in used_z:
                return u.inv(tid, "dup_zigbee")
            used_z.add(ch)
            zigbee.append(ch)
        half = 10 if width == 20 else 20
        ranked = []
        for z in zigbee:
            zcenter = 2405 + 5 * (z - 11)
            zl, zh = zcenter - 1, zcenter + 1
            overlap = 0
            for c in wifi:
                wcenter = 2484 if c == 14 else 2407 + 5 * c
                wl, wh = wcenter - half, wcenter + half
                low = zl if zl > wl else wl
                high = zh if zh < wh else wh
                if high > low:
                    overlap += high - low
            ranked.append((overlap, z))
        ranked.sort()
        return {
            "task_id": tid, "status": "valid",
            "best_channel": ranked[0][1], "best_overlap_mhz": ranked[0][0],
            "ranked_channels": [r[1] for r in ranked],
            "overlaps_mhz": [r[0] for r in ranked],
        }

    def fn_check_uart(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("peripheral_clock_hz", "baud_rate")
        absent = [n for n in names if n not in d or d[n] is None]
        if absent:
            return u.need(tid, absent)
        clock = u.int_in(d["peripheral_clock_hz"], 1, 2000000000)
        if clock is None:
            return u.inv(tid, "bad_clock")
        rate = u.int_in(d["baud_rate"], 1, 100000000)
        if rate is None:
            return u.inv(tid, "bad_baud")
        reg = u.div_he(clock, rate)
        if reg < 1 or reg > 65535:
            return u.inv(tid, "brr_range")
        whole = reg >> 4
        frac = reg & 15
        actual = u.div_he(clock * 1000, reg)
        delta = clock - rate * reg
        if delta < 0:
            delta = -delta
        err = u.div_he(delta * 10000, reg * rate)
        ok = delta * 50 <= reg * rate
        return {
            "task_id": tid, "status": "valid", "brr": reg,
            "mantissa": whole, "fraction": frac,
            "actual_baud_mbaud": actual, "error_percent_x100": err,
            "within_tolerance": ok,
        }

    def fn_check_divider(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        names = ("vin_mv", "vout_target_mv", "current_budget_ua")
        absent = [n for n in names if n not in d or d[n] is None]
        if absent:
            return u.need(tid, absent)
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
        e96 = [100, 102, 105, 107, 110, 113, 115, 118, 121, 124, 127, 130, 133, 137, 140, 143,
               147, 150, 154, 158, 162, 165, 169, 174, 178, 182, 187, 191, 196, 200, 205, 210,
               215, 221, 226, 232, 237, 243, 249, 255, 261, 267, 274, 280, 287, 294, 301, 309,
               316, 324, 332, 340, 348, 357, 365, 374, 383, 392, 402, 412, 422, 432, 442, 453,
               464, 475, 487, 499, 511, 523, 536, 549, 562, 576, 590, 604, 619, 634, 649, 665,
               681, 698, 715, 732, 750, 768, 787, 806, 825, 845, 866, 887, 909, 931, 953, 976]
        ohms = []
        for mult in (1, 10, 100, 1000):
            for value in e96:
                ohms.append(value * mult)
        found = False
        fr1 = fr2 = fs = fdev = 0
        for r1 in ohms:
            for r2 in ohms:
                total = r1 + r2
                if vin * 1000 > budget * total:
                    continue
                delta = vin * r2 - target * total
                if delta < 0:
                    delta = -delta
                pick = False
                if not found:
                    pick = True
                else:
                    left = delta * fs
                    right = fdev * total
                    if left < right:
                        pick = True
                    elif left == right:
                        if total < fs:
                            pick = True
                        elif total == fs and (r1 < fr1 or (r1 == fr1 and r2 < fr2)):
                            pick = True
                if pick:
                    found = True
                    fr1, fr2, fs, fdev = r1, r2, total, delta
        if not found:
            return u.inv(tid, "no_pair")
        total = fs
        vout = u.div_he(vin * fr2, total)
        err100 = u.div_he(fdev * 10000, target * total)
        lo_num = vin * 99 * fr2
        hi_num = vin * 101 * fr2
        lo_den = 101 * fr1 + 99 * fr2
        hi_den = 99 * fr1 + 101 * fr2
        lo_mv = u.div_he(lo_num, lo_den)
        hi_mv = u.div_he(hi_num, hi_den)
        lo_d = lo_num - target * lo_den
        if lo_d < 0:
            lo_d = -lo_d
        hi_d = hi_num - target * hi_den
        if hi_d < 0:
            hi_d = -hi_d
        if lo_d * hi_den >= hi_d * lo_den:
            worst100 = u.div_he(lo_d * 10000, target * lo_den)
        else:
            worst100 = u.div_he(hi_d * 10000, target * hi_den)
        cur = u.div_he(vin * 1000, total)
        pw1 = u.div_he(vin * vin * fr1, total * total)
        pw2 = u.div_he(vin * vin * fr2, total * total)
        return {
            "task_id": tid, "status": "valid", "r1_ohm": fr1, "r2_ohm": fr2,
            "vout_actual_mv": vout, "error_percent_x100": err100,
            "worst_case_vout_min_mv": lo_mv, "worst_case_vout_max_mv": hi_mv,
            "worst_case_error_percent_x100": worst100, "divider_current_ua": cur,
            "r1_power_uw": pw1, "r2_power_uw": pw2,
            "within_current_budget": vin * 1000 <= budget * total,
            "within_power_rating": pw1 <= 250000 and pw2 <= 250000,
        }

    CHECK_FNS = {
        "sw-fw-zephyr-kconfig-dep-audit": fn_check_kconfig,
        "sw-fw-zigbee-channel-coex-map": fn_check_zigbee,
        "uart-baud-error-check": fn_check_uart,
        "voltage-divider-e96-pick": fn_check_divider,
    }
    return CHECK_FNS


def _init_b3():
    def chk_goodwill(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        ca = None
        if "ca" not in d or d["ca"] is None:
            miss.append("ca")
        else:
            ca = u.int_in(d["ca"], 0, 10 ** 12)
            if ca is None:
                return u.inv(tid, "bad_ca")
        fv = None
        if "fv" not in d or d["fv"] is None:
            miss.append("fv")
        else:
            fv = u.int_in(d["fv"], 0, 10 ** 12)
            if fv is None:
                return u.inv(tid, "bad_fv")
        gw = None
        if "gw" not in d or d["gw"] is None:
            miss.append("gw")
        else:
            gw = u.int_in(d["gw"], 0, 10 ** 12)
            if gw is None:
                return u.inv(tid, "bad_gw")
        if miss:
            return u.need(tid, miss)
        loss = ca - fv
        if loss <= 0:
            loss = 0
        elif loss > gw:
            loss = gw
        return {"task_id": tid, "status": "valid", "impairment": loss,
                "goodwill_after": gw - loss, "carrying_after": ca - loss}

    def chk_ias29(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        got = {}
        if "hc" not in d or d["hc"] is None:
            miss.append("hc")
        else:
            got["hc"] = u.int_in(d["hc"], 0, 10 ** 12)
            if got["hc"] is None:
                return u.inv(tid, "bad_hc")
        if "tc" not in d or d["tc"] is None:
            miss.append("tc")
        else:
            got["tc"] = u.int_in(d["tc"], 1, 10 ** 9)
            if got["tc"] is None:
                return u.inv(tid, "bad_tc")
        if "pc" not in d or d["pc"] is None:
            miss.append("pc")
        else:
            got["pc"] = u.int_in(d["pc"], 1, 10 ** 9)
            if got["pc"] is None:
                return u.inv(tid, "bad_pc")
        if "ma" not in d or d["ma"] is None:
            miss.append("ma")
        else:
            got["ma"] = u.int_in(d["ma"], 0, 10 ** 12)
            if got["ma"] is None:
                return u.inv(tid, "bad_ma")
        if "ml" not in d or d["ml"] is None:
            miss.append("ml")
        else:
            got["ml"] = u.int_in(d["ml"], 0, 10 ** 12)
            if got["ml"] is None:
                return u.inv(tid, "bad_ml")
        if miss:
            return u.need(tid, miss)
        hc, tc, pc = got["hc"], got["tc"], got["pc"]
        ma, ml = got["ma"], got["ml"]
        if pc < tc:
            return u.inv(tid, "bad_cpi_order")
        restated = u.div_he(hc * pc, tc)
        gain = u.div_he(ma * (pc - tc), tc) - u.div_he(ml * (pc - tc), tc)
        return {"task_id": tid, "status": "valid", "restated_cost": restated,
                "monetary_gain_loss": gain}

    def chk_nacha(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        rt = None
        if "rt" not in d or d["rt"] is None:
            miss.append("rt")
        else:
            rt = u.str_id(d["rt"], cap=16)
            if rt is None or len(rt) != 8:
                return u.inv(tid, "bad_rt")
            for ch in rt:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "bad_rt")
        acct = None
        if "acct" not in d or d["acct"] is None:
            miss.append("acct")
        else:
            acct = u.str_id(d["acct"], cap=80)
            if acct is None or len(acct) == 0:
                return u.inv(tid, "bad_acct")
        vals = {}
        for k, hi in (("amt", 10 ** 12), ("bt", 10 ** 12), ("ft", 10 ** 12), ("rc", 10 ** 9)):
            if k not in d or d[k] is None:
                miss.append(k)
            else:
                v = u.int_in(d[k], 0, hi)
                if v is None:
                    return u.inv(tid, "bad_" + k)
                vals[k] = v
        if miss:
            return u.need(tid, miss)
        rh = (int(rt) * 1000003) % (10 ** 10)
        blocks = (vals["rc"] + 9) // 10
        tie = vals["amt"] == vals["bt"] and vals["bt"] == vals["ft"]
        return {"task_id": tid, "status": "valid", "routing_hash": rh,
                "total_tie": tie, "block_count": blocks, "padded_records": blocks * 10}

    def chk_nostro(tid, d, u):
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
        na = None
        if "na" not in d or d["na"] is None:
            miss.append("na")
        else:
            na = u.int_in(d["na"], 0, 10 ** 12)
            if na is None:
                return u.inv(tid, "bad_na")
        va = None
        if "va" not in d or d["va"] is None:
            miss.append("va")
        else:
            va = u.int_in(d["va"], 0, 10 ** 12)
            if va is None:
                return u.inv(tid, "bad_va")
        bvd = None
        if "bvd" not in d or d["bvd"] is None:
            miss.append("bvd")
        else:
            bvd = u.parse_date(d["bvd"])
            if bvd is None:
                return u.inv(tid, "bad_bvd")
        bkd = None
        if "bkd" not in d or d["bkd"] is None:
            miss.append("bkd")
        else:
            bkd = u.parse_date(d["bkd"])
            if bkd is None:
                return u.inv(tid, "bad_bkd")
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

    def chk_sepa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        got = {}
        specs = (("gn", 10 ** 9), ("gs", 10 ** 15), ("pn", 10 ** 9),
                 ("ps", 10 ** 15), ("tn", 10 ** 9), ("ts", 10 ** 15))
        for k, hi in specs:
            if k not in d or d[k] is None:
                miss.append(k)
            else:
                v = u.int_in(d[k], 0, hi)
                if v is None:
                    return u.inv(tid, "bad_" + k)
                got[k] = v
        strs = {}
        for k in ("diban", "ciban", "bic"):
            if k not in d or d[k] is None:
                miss.append(k)
            else:
                v = u.str_id(d[k], cap=40)
                if v is None:
                    return u.inv(tid, "bad_" + k)
                strs[k] = v
        if miss:
            return u.need(tid, miss)
        def iban_ok(s):
            if not (15 <= len(s) <= 34):
                return False
            if not all(("A" <= c <= "Z") or ("0" <= c <= "9") for c in s):
                return False
            return (not ("A" <= s[0] <= "Z" and "A" <= s[1] <= "Z")) is False and \
                   ("0" <= s[2] <= "9" and "0" <= s[3] <= "9")
        def bic_ok(s):
            if len(s) not in (8, 11):
                return False
            if not all(("A" <= c <= "Z") or ("0" <= c <= "9") for c in s):
                return False
            return all("A" <= s[i] <= "Z" for i in range(6))
        if not iban_ok(strs["diban"]):
            return u.inv(tid, "bad_diban")
        if not iban_ok(strs["ciban"]):
            return u.inv(tid, "bad_ciban")
        if not bic_ok(strs["bic"]):
            return u.inv(tid, "bad_bic")
        ct = got["gn"] == got["pn"] and got["pn"] == got["tn"]
        st = got["gs"] == got["ps"] and got["ps"] == got["ts"]
        return {"task_id": tid, "status": "valid", "counts_tie": ct, "sums_tie": st}

    CHECK_FNS = {
        "fin-gl-goodwill-impair-asc350": chk_goodwill,
        "fin-gl-ias29-hyperinflation-adj": chk_ias29,
        "fin-gl-nacha-control-hash-audit": chk_nacha,
        "fin-gl-nostro-vostro-break-log": chk_nostro,
        "fin-gl-sepa-pain001-xml-check": chk_sepa,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Selected course sections (days/times/credits) to zero-overlap schedule .ics": "class-schedule-credit-check",
  "Reporting unit carrying value vs DCF/market fair value to ASC 350 test": "fin-gl-goodwill-impair-asc350",
  "Foreign non-monetary TB balances + CPI index series to IAS 29 restatement": "fin-gl-ias29-hyperinflation-adj",
  "NACHA ACH flat file (1/5/6/7/8/9 records) to entry-hash & batch-sum proof": "fin-gl-nacha-control-hash-audit",
  "Correspondent Nostro statement vs internal Vostro ledger to break aging": "fin-gl-nostro-vostro-break-log",
  "ISO 20022 pain.001 SEPA credit-transfer XML to NbOfTxs, CtrlSum & IBAN": "fin-gl-sepa-pain001-xml-check",
  "IRS Form 1098-T Box 1/5 + student ledger payments to AOTC/LLC eligible cents": "gov-edu-1098t-box1-box5-aotc",
  "529 1099-Q distributions + bursar/textbook/housing receipts to qualified tie-out": "gov-edu-529-qualified-expense-tie",
  "Engineering/pre-med transcript vs ABET/AAMC rules to lab-hour & credit audit": "gov-edu-abet-premed-prereq-audit",
  "End-of-term student GPA & attempted credits CSV to Dean's List/Probation status": "gov-edu-academic-standing-eval",
  "External port bus voltages + TVS diode specs to VRWM & Vclamp margin": "sw-fw-esd-tvs-standoff-check",
  "ESP-IDF sdkconfig production profile to Secure Boot, Flash Enc & JTAG QA": "sw-fw-espidf-sdkconfig-security",
  "Ethernet MAC/PHY init config + OUI MAC table to RMII & unicast lint": "sw-fw-eth-phy-mdio-mac-audit",
  "PoE PD class (802.3af/at/bt), cable ohm & DC-DC eff % to PSE budget": "sw-fw-ethernet-poe-class-budget",
  "Board rails, test points & bus sensors to ordered factory test-jig JSON": "sw-fw-factory-ict-jig-sequence",
  "Zephyr prj.conf + Kconfig dependency tree to unmet-symbol & drift audit": "sw-fw-zephyr-kconfig-dep-audit",
  "Deployed 2.4GHz Wi-Fi AP channels + Zigbee/Thread PANs to clean channel": "sw-fw-zigbee-channel-coex-map",
  "Peripheral clock Hz + baud rate to divisor & exact % timing error": "uart-baud-error-check",
  "V_in, target V_out & current budget to standard E24/E96 R1/R2 pair": "voltage-divider-e96-pick"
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
