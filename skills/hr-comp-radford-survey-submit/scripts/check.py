#!/usr/bin/env python3
"""Clean-room independent verifier for hr-comp-radford-survey-submit."""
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

KEY_TO_TASK = {
  "hr-comp-radford-survey-submit": "hr-comp-radford-survey-submit",
  "hr-comp-shift-diff-market-audit": "hr-comp-shift-diff-market-audit",
  "hr-compliance-labor-poster-audit": "hr-compliance-labor-poster-audit",
  "hr-compliance-minor-work-audit": "hr-compliance-minor-work-audit",
  "hr-compliance-ofccp-internet-app": "hr-compliance-ofccp-internet-app",
  "hr-immig-h1b-cap-lottery-elig": "hr-immig-h1b-cap-lottery-elig",
  "hr-immig-h1b-lca-wage-level-qa": "hr-immig-h1b-lca-wage-level-qa",
  "hr-immig-h1b-paf-10day-posting": "hr-immig-h1b-paf-10day-posting",
  "hr-immig-h1b-shortterm-30-60d": "hr-immig-h1b-shortterm-30-60d",
  "hr-immig-i140-priority-date-vb": "hr-immig-i140-priority-date-vb",
  "hr-jd-ada-physical-demands": "hr-jd-ada-physical-demands",
  "hr-jd-age-bias-phrase-lint": "hr-jd-age-bias-phrase-lint",
  "hr-jd-bfoq-language-audit": "hr-jd-bfoq-language-audit",
  "hr-jd-ca-sb1162-pay-scale": "hr-jd-ca-sb1162-pay-scale",
  "hr-jd-co-epewa-audit": "hr-jd-co-epewa-audit",
  "hr-offer-ca-2810-notice-qa": "hr-offer-ca-2810-notice-qa",
  "hr-offer-commission-7i-test": "hr-offer-commission-7i-test",
  "hr-offer-computer-exempt-test": "hr-offer-computer-exempt-test",
  "hr-offer-contingent-bg-clause": "hr-offer-contingent-bg-clause",
  "hr-offer-declined-reason-rollup": "hr-offer-declined-reason-rollup"
}
REQ_FIELDS = {
  "hr-comp-radford-survey-submit": [
    "job_code",
    "match_code",
    "currency",
    "base",
    "bonus",
    "equity",
    "peers"
  ],
  "hr-comp-shift-diff-market-audit": [
    "job_family",
    "shift",
    "rule_type",
    "base_cents",
    "diff",
    "min_wage_cents"
  ],
  "hr-compliance-labor-poster-audit": [
    "state",
    "city",
    "headcount",
    "remote"
  ],
  "hr-compliance-minor-work-audit": [
    "employee_id",
    "age",
    "permit_status",
    "permit_expires",
    "work_date",
    "prohibited_ack",
    "shift_minutes",
    "break_minutes"
  ],
  "hr-compliance-ofccp-internet-app": [
    "req_id"
  ],
  "hr-immig-h1b-cap-lottery-elig": [
    "filing_date",
    "registrations"
  ],
  "hr-immig-h1b-lca-wage-level-qa": [
    "employees"
  ],
  "hr-immig-h1b-paf-10day-posting": [
    "posting_start",
    "posting_end",
    "signed_lca",
    "msa_match",
    "paf_docs"
  ],
  "hr-immig-h1b-shortterm-30-60d": [
    "worker",
    "permanent_ties",
    "non_msa_workdays"
  ],
  "hr-immig-i140-priority-date-vb": [
    "employee",
    "bulletin"
  ],
  "hr-jd-ada-physical-demands": [
    "job_text",
    "role_category",
    "has_accommodation"
  ],
  "hr-jd-age-bias-phrase-lint": [
    "job_text"
  ],
  "hr-jd-bfoq-language-audit": [
    "job_text",
    "bfoq_tag",
    "business_necessity_tag"
  ],
  "hr-jd-ca-sb1162-pay-scale": [
    "pay_min",
    "pay_max",
    "unit",
    "exempt"
  ],
  "hr-jd-co-epewa-audit": [
    "pay_min",
    "pay_max",
    "pay_unit",
    "benefits_text",
    "deadline",
    "excludes_colorado"
  ],
  "hr-offer-ca-2810-notice-qa": [
    "emp",
    "rate",
    "ot",
    "wc_car",
    "wc_pol",
    "sick"
  ],
  "hr-offer-commission-7i-test": [
    "hrs",
    "base",
    "comm",
    "mw"
  ],
  "hr-offer-computer-exempt-test": [
    "st",
    "mode",
    "rate",
    "sal"
  ],
  "hr-offer-contingent-bg-clause": [
    "role",
    "cl"
  ],
  "hr-offer-declined-reason-rollup": [
    "rows"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-comp-radford-survey-submit": [
    "base",
    "bonus",
    "currency",
    "equity",
    "job_code",
    "match_code",
    "peers"
  ],
  "hr-comp-shift-diff-market-audit": [
    "base_cents",
    "diff",
    "job_family",
    "min_wage_cents",
    "rule_type",
    "shift"
  ],
  "hr-compliance-labor-poster-audit": [
    "city",
    "headcount",
    "remote",
    "state"
  ],
  "hr-compliance-minor-work-audit": [
    "age",
    "break_minutes",
    "employee_id",
    "permit_expires",
    "permit_status",
    "prohibited_ack",
    "shift_minutes",
    "work_date"
  ],
  "hr-compliance-ofccp-internet-app": [
    "applicants",
    "applicants_csv",
    "req_id"
  ],
  "hr-immig-h1b-cap-lottery-elig": [
    "filing_date",
    "registrations",
    "registrations_csv"
  ],
  "hr-immig-h1b-lca-wage-level-qa": [
    "employees",
    "employees_csv"
  ],
  "hr-immig-h1b-paf-10day-posting": [
    "msa_match",
    "paf_docs",
    "posting_end",
    "posting_start",
    "signed_lca"
  ],
  "hr-immig-h1b-shortterm-30-60d": [
    "non_msa_workdays",
    "permanent_ties",
    "worker"
  ],
  "hr-immig-i140-priority-date-vb": [
    "bulletin",
    "employee"
  ],
  "hr-jd-ada-physical-demands": [
    "has_accommodation",
    "job_text",
    "role_category"
  ],
  "hr-jd-age-bias-phrase-lint": [
    "job_text",
    "max_years_experience"
  ],
  "hr-jd-bfoq-language-audit": [
    "bfoq_tag",
    "business_necessity_tag",
    "job_text"
  ],
  "hr-jd-ca-sb1162-pay-scale": [
    "exempt",
    "pay_max",
    "pay_min",
    "unit"
  ],
  "hr-jd-co-epewa-audit": [
    "benefits_text",
    "deadline",
    "excludes_colorado",
    "pay_max",
    "pay_min",
    "pay_unit"
  ],
  "hr-offer-ca-2810-notice-qa": [
    "emp",
    "ot",
    "rate",
    "sick",
    "wc_car",
    "wc_pol"
  ],
  "hr-offer-commission-7i-test": [
    "base",
    "comm",
    "hrs",
    "mw"
  ],
  "hr-offer-computer-exempt-test": [
    "mode",
    "rate",
    "sal",
    "st"
  ],
  "hr-offer-contingent-bg-clause": [
    "cl",
    "role"
  ],
  "hr-offer-declined-reason-rollup": [
    "rows",
    "rows_csv"
  ]
}.items()}
CSV_MODES = {
  "hr-compliance-ofccp-internet-app": [
    "applicants",
    "applicants_csv"
  ],
  "hr-immig-h1b-cap-lottery-elig": [
    "registrations",
    "registrations_csv"
  ],
  "hr-immig-h1b-lca-wage-level-qa": [
    "employees",
    "employees_csv"
  ],
  "hr-offer-declined-reason-rollup": [
    "rows",
    "rows_csv"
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
        return _H.need(tid, list(req))
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k != jf and (k not in payload or payload[k] is None)]
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    T1 = "hr-comp-radford-survey-submit"

    T2 = "hr-comp-shift-diff-market-audit"

    T3 = "hr-compliance-labor-poster-audit"

    T4 = "hr-compliance-minor-work-audit"

    T5 = "hr-compliance-ofccp-internet-app"

    def fn_check_survey(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        allowed = {"job_code", "match_code", "currency", "base", "bonus", "equity", "peers"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        req = ("job_code", "match_code", "currency", "base", "bonus", "equity", "peers")
        miss = [f for f in req if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        jc = u.str_id(d["job_code"], 32)
        mc = u.str_id(d["match_code"], 32)
        cur = d["currency"]
        if not isinstance(cur, str) or cur not in ("USD", "CAD", "EUR", "GBP"):
            return u.inv(tid, "invalid_input")
        if jc is None or mc is None:
            return u.inv(tid, "invalid_input")
        base = u.int_in(d["base"], 0, 100000000)
        bonus = u.int_in(d["bonus"], 0, 100000000)
        eq = u.int_in(d["equity"], 0, 100000000)
        if base is None or bonus is None or eq is None:
            return u.inv(tid, "invalid_input")
        peers = d["peers"]
        if not isinstance(peers, (list, tuple)) or len(peers) < 4 or len(peers) > 100:
            return u.inv(tid, "invalid_input")
        vals = []
        for x in peers:
            v = u.int_in(x, 0, 100000000)
            if v is None:
                return u.inv(tid, "invalid_input")
            vals.append(v)
        vals = sorted(vals)
        n = len(vals)
        q1 = vals[n // 4]
        q3 = vals[(3 * n) // 4]
        iqr = q3 - q1
        fence = q3 + 3 * iqr
        return {"task_id": tid, "status": "valid", "total_comp": base + bonus + eq,
                "outlier": base > fence, "missing_flag": base == 0 or bonus == 0 or eq == 0,
                "iqr": iqr, "upper_fence": fence, "peer_count": n}

    def fn_check_shift(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        allowed = {"job_family", "shift", "rule_type", "base_cents", "diff", "min_wage_cents"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        req = ("job_family", "shift", "rule_type", "base_cents", "diff", "min_wage_cents")
        miss = [f for f in req if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        jf = u.str_id(d["job_family"], 40)
        shift = d["shift"]
        rule = d["rule_type"]
        if jf is None or shift not in ("2nd", "3rd", "weekend") or rule not in ("flat", "pct"):
            return u.inv(tid, "invalid_input")
        base = u.int_in(d["base_cents"], 0, 100000000)
        diff = u.int_in(d["diff"], 0, 100000)
        mw = u.int_in(d["min_wage_cents"], 1, 1000000)
        if base is None or diff is None or mw is None or base < mw:
            return u.inv(tid, "invalid_input")
        extra = u.div_he(base * diff, 100) if rule == "pct" else diff
        eff = base + extra
        lag = True if (rule == "flat" and diff < u.div_he(mw, 10)) else False
        return {"task_id": tid, "status": "valid", "effective_cents": eff,
                "diff_cents": eff - base, "flat_lag": lag}

    def fn_check_poster(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        allowed = {"state", "city", "headcount", "remote"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        req = ("state", "city", "headcount", "remote")
        miss = [f for f in req if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        st = u.str_id(d["state"], 2)
        city = u.str_id(d["city"], 64)
        hc = u.int_in(d["headcount"], 1, 10000000)
        rem = d["remote"]
        if st is None or len(st) != 2 or not st.isalpha() or not st.isupper():
            return u.inv(tid, "invalid_input")
        if city is None or not isinstance(rem, bool) or hc is None:
            return u.inv(tid, "invalid_input")
        sp = hc >= 10
        cp = hc >= 50
        en = True if (rem or hc >= 25) else False
        return {"task_id": tid, "status": "valid", "headcount": hc,
                "federal_poster": True, "state_poster": sp, "city_poster": cp,
                "electronic_notice": en, "notice_count": 1 + int(sp) + int(cp)}

    def fn_check_minor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        allowed = {"employee_id", "age", "permit_status", "permit_expires", "work_date",
                   "prohibited_ack", "shift_minutes", "break_minutes"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        req = ("employee_id", "age", "permit_status", "permit_expires", "work_date",
               "prohibited_ack", "shift_minutes", "break_minutes")
        miss = [f for f in req if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        eid = u.str_id(d["employee_id"], 40)
        age = u.int_in(d["age"], 14, 18)
        ps = d["permit_status"]
        pe = u.parse_date(d["permit_expires"])
        wd = u.parse_date(d["work_date"])
        ack = d["prohibited_ack"]
        sm = u.int_in(d["shift_minutes"], 0, 1440)
        bm = u.int_in(d["break_minutes"], 0, 240)
        if eid is None or age is None or ps not in ("active", "expired", "pending"):
            return u.inv(tid, "invalid_input")
        if pe is None or wd is None or not isinstance(ack, bool) or sm is None or bm is None:
            return u.inv(tid, "invalid_input")
        permit_ok = True if (ps == "active" and pe >= wd) else False
        prohib_ok = ack is True
        break_ok = True if (sm <= 240 or bm >= 30) else False
        return {"task_id": tid, "status": "valid", "permit_ok": permit_ok,
                "prohibited_ok": prohib_ok, "break_ok": break_ok,
                "compliant": permit_ok and prohib_ok and break_ok, "age": age}

    def fn_check_ofccp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        allowed = {"req_id", "applicants", "applicants_csv"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid_input")
        miss = [f for f in ("req_id",) if d.get(f) is None]
        if miss:
            return u.need(tid, miss)
        rid = u.str_id(d["req_id"], 40)
        if rid is None:
            return u.inv(tid, "invalid_input")
        header = ("id", "online", "specific_req", "basic_qual", "withdrawn")
        rows = []
        if d.get("applicants_csv") is not None:
            raw = d["applicants_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "invalid_input")
            parsed = u.parse_csv(raw, header, max_rows=50)
            if parsed is None:
                return u.inv(tid, "invalid_input")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "invalid_input")
                i = u.csv_int(r[0], 1, 1000000000)
                fs = [u.csv_bool(r[1]), u.csv_bool(r[2]), u.csv_bool(r[3]), u.csv_bool(r[4])]
                if i is None or any(x is None for x in fs):
                    return u.inv(tid, "invalid_input")
                rows.append((i, fs[0], fs[1], fs[2], fs[3]))
        elif d.get("applicants") is not None:
            val = d["applicants"]
            if not isinstance(val, (list, tuple)) or len(val) > 50:
                return u.inv(tid, "invalid_input")
            keys = ("id", "online", "specific_req", "basic_qual", "withdrawn")
            for r in val:
                if isinstance(r, dict):
                    if any(k not in r for k in keys):
                        return u.inv(tid, "invalid_input")
                    i = u.int_in(r["id"], 1, 1000000000)
                    fs = [r["online"], r["specific_req"], r["basic_qual"], r["withdrawn"]]
                    if i is None or any(not isinstance(x, bool) for x in fs):
                        return u.inv(tid, "invalid_input")
                    rows.append((i, fs[0], fs[1], fs[2], fs[3]))
                elif isinstance(r, (list, tuple)) and len(r) == 5:
                    i = u.int_in(r[0], 1, 1000000000)
                    fs = [r[1], r[2], r[3], r[4]]
                    if i is None or any(not isinstance(x, bool) for x in fs):
                        return u.inv(tid, "invalid_input")
                    rows.append((i, fs[0], fs[1], fs[2], fs[3]))
                else:
                    return u.inv(tid, "invalid_input")
        else:
            return u.need(tid, ["applicants"])
        ids = [row[0] for row in rows]
        if len(set(ids)) != len(ids):
            return u.inv(tid, "invalid_input")
        elig = sorted([row[0] for row in rows if row[1] and row[2] and row[3] and not row[4]])
        return {"task_id": tid, "status": "valid", "total": len(rows),
                "eligible": len(elig), "eligible_ids": elig}

    CHECK_FNS = {T1: fn_check_survey, T2: fn_check_shift, T3: fn_check_poster,
                 T4: fn_check_minor, T5: fn_check_ofccp}
    return CHECK_FNS


def _init_b1():
    def check_cap(tid, d, u):
        fd = u.parse_date(d.get("filing_date"))
        if fd is None:
            return u.inv(tid, "bad_date")
        if "registrations_csv" in d:
            rows = u.parse_csv(d.get("registrations_csv"), ("passport", "degree", "accredited", "expires"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            recs = []
            for r in rows:
                p = u.str_id(r[0], 80)
                dg = r[1]
                ac = u.csv_bool(r[2])
                ex = u.parse_date(r[3])
                if p is None or dg not in ("ms", "phd", "bachelor") or ac is None or ex is None:
                    return u.inv(tid, "bad_row")
                recs.append((p, dg, ac, ex))
        else:
            src = d.get("registrations")
            if type(src) is not list or len(src) < 1 or len(src) > 50:
                return u.inv(tid, "bad_list")
            recs = []
            for x in src:
                if type(x) is not dict or set(x.keys()) != {"passport", "degree", "accredited", "expires"}:
                    return u.inv(tid, "bad_row")
                p = u.str_id(x.get("passport"), 80)
                dg = x.get("degree")
                ac = x.get("accredited")
                ex = u.parse_date(x.get("expires"))
                if p is None or type(dg) is not str or dg not in ("ms", "phd", "bachelor") or type(ac) is not bool or ex is None:
                    return u.inv(tid, "bad_row")
                recs.append((p, dg, ac, ex))
        seen = set()
        adv = 0
        for p, dg, ac, ex in recs:
            if p in seen:
                return u.inv(tid, "dup_pass")
            seen.add(p)
            if ex <= fd:
                return u.inv(tid, "bad_exp")
            if dg in ("ms", "phd") and ac:
                adv += 1
        return {"task_id": tid, "status": "valid", "total": len(recs), "advanced": adv, "regular": len(recs) - adv}

    def check_wage(tid, d, u):
        hdr = ("emp", "soc", "msa", "pw_level", "pw_cents", "peer_cents", "actual_cents")
        if "employees_csv" in d:
            rows = u.parse_csv(d.get("employees_csv"), hdr, 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            recs = []
            for r in rows:
                emp = u.str_id(r[0], 80)
                soc = u.str_id(r[1], 80)
                msa = u.str_id(r[2], 80)
                lvl = u.csv_int(r[3], 1, 4)
                pwc = u.csv_int(r[4], 0, 1000000000)
                peerc = u.csv_int(r[5], 0, 1000000000)
                act = u.csv_int(r[6], 0, 1000000000)
                if emp is None or soc is None or msa is None or lvl is None or pwc is None or peerc is None or act is None:
                    return u.inv(tid, "bad_row")
                recs.append((emp, soc, msa, lvl, pwc, peerc, act))
        else:
            src = d.get("employees")
            if type(src) is not list or len(src) < 1 or len(src) > 50:
                return u.inv(tid, "bad_list")
            keys = {"emp", "soc", "msa", "pw_level", "pw_cents", "peer_cents", "actual_cents"}
            recs = []
            for x in src:
                if type(x) is not dict or set(x.keys()) != keys:
                    return u.inv(tid, "bad_row")
                emp = u.str_id(x.get("emp"), 80)
                soc = u.str_id(x.get("soc"), 80)
                msa = u.str_id(x.get("msa"), 80)
                lvl = u.int_in(x.get("pw_level"), 1, 4)
                pwc = u.int_in(x.get("pw_cents"), 0, 1000000000)
                peerc = u.int_in(x.get("peer_cents"), 0, 1000000000)
                act = u.int_in(x.get("actual_cents"), 0, 1000000000)
                if emp is None or soc is None or msa is None or lvl is None or pwc is None or peerc is None or act is None:
                    return u.inv(tid, "bad_row")
                recs.append((emp, soc, msa, lvl, pwc, peerc, act))
        seen = set()
        minm = None
        for emp, soc, msa, lvl, pwc, peerc, act in recs:
            if emp in seen:
                return u.inv(tid, "dup_emp")
            seen.add(emp)
            floor = pwc if pwc >= peerc else peerc
            if act < floor:
                return u.inv(tid, "low_wage")
            m = act - floor
            if minm is None or m < minm:
                minm = m
        return {"task_id": tid, "status": "valid", "rows": len(recs), "min_margin_cents": minm}

    def check_paf(tid, d, u):
        from datetime import timedelta
        s = u.parse_date(d.get("posting_start"))
        e = u.parse_date(d.get("posting_end"))
        if s is None or e is None:
            return u.inv(tid, "bad_date")
        signed = d.get("signed_lca")
        msa = d.get("msa_match")
        if type(signed) is not bool or type(msa) is not bool:
            return u.inv(tid, "bad_flag")
        docs = d.get("paf_docs")
        if type(docs) is not list or any(type(x) is not str for x in docs):
            return u.inv(tid, "bad_docs")
        if len(docs) != 6 or set(docs) != {"lca", "wage_memo", "notice", "pw", "recruit", "benefits"}:
            return u.inv(tid, "missing_doc")
        if not signed:
            return u.inv(tid, "unsigned")
        if not msa:
            return u.inv(tid, "bad_msa")
        if e < s:
            return u.inv(tid, "bad_span")
        n = 0
        cur = s
        while cur <= e:
            if cur.weekday() < 5:
                n += 1
            cur += timedelta(days=1)
        if n < 10:
            return u.inv(tid, "short_post")
        return {"task_id": tid, "status": "valid", "business_days": n, "docs": len(docs)}

    def check_travel(tid, d, u):
        w = u.str_id(d.get("worker"), 80)
        if w is None:
            return u.inv(tid, "bad_id")
        pt = d.get("permanent_ties")
        if type(pt) is not bool:
            return u.inv(tid, "bad_flag")
        days = u.int_in(d.get("non_msa_workdays"), 0, 366)
        if days is None:
            return u.inv(tid, "bad_days")
        cap = 60 if pt else 30
        breach = days > cap
        return {"task_id": tid, "status": "valid", "cap": cap, "breach": breach, "amended_lca_required": breach}

    def check_vb(tid, d, u):
        emp = d.get("employee")
        vb = d.get("bulletin")
        if type(emp) is not dict or set(emp.keys()) != {"cat", "country", "pd", "approved"}:
            return u.inv(tid, "bad_emp")
        cat = emp.get("cat")
        if type(cat) is not str or cat not in ("EB-1", "EB-2", "EB-3"):
            return u.inv(tid, "bad_cat")
        country = u.str_id(emp.get("country"), 80)
        if country is None:
            return u.inv(tid, "bad_emp")
        pd = u.parse_date(emp.get("pd"))
        approved = u.parse_date(emp.get("approved"))
        if pd is None or approved is None:
            return u.inv(tid, "bad_date")
        if type(vb) is not dict or set(vb.keys()) != {"fad", "dff"}:
            return u.inv(tid, "bad_vb")
        fadmap = vb.get("fad")
        dffmap = vb.get("dff")
        if type(fadmap) is not dict or type(dffmap) is not dict:
            return u.inv(tid, "bad_vb")
        key = cat + "|" + country
        if key not in fadmap or key not in dffmap:
            return u.inv(tid, "bad_key")
        fv = fadmap[key]
        if fv == "current":
            fad_cur = True
        else:
            fd = u.parse_date(fv)
            if fd is None:
                return u.inv(tid, "bad_date")
            fad_cur = pd <= fd
        dv = dffmap[key]
        if dv == "current":
            dff_cur = True
        else:
            dd = u.parse_date(dv)
            if dd is None:
                return u.inv(tid, "bad_date")
            dff_cur = pd <= dd
        return {"task_id": tid, "status": "valid", "fad_current": fad_cur, "dff_current": dff_cur, "ead_gate": dff_cur, "ac21_3yr": not fad_cur}

    CHECK_FNS = {
        "hr-immig-h1b-cap-lottery-elig": check_cap,
        "hr-immig-h1b-lca-wage-level-qa": check_wage,
        "hr-immig-h1b-paf-10day-posting": check_paf,
        "hr-immig-h1b-shortterm-30-60d": check_travel,
        "hr-immig-i140-priority-date-vb": check_vb,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_ada(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("job_text", "role_category", "has_accommodation") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        text = d["job_text"]
        if not isinstance(text, str):
            return u.inv(tid, "bad_job_text")
        role = d["role_category"]
        if not isinstance(role, str) or role not in ("desk", "field", "warehouse"):
            return u.inv(tid, "bad_role_category")
        acc = d["has_accommodation"]
        if not isinstance(acc, bool):
            return u.inv(tid, "bad_accommodation_flag")
        flags = []
        if role == "desk" and not acc:
            low = text.lower()
            if "must lift 50 lbs" in low:
                flags.append("lift_50_boilerplate")
            if "valid driver's license" in low:
                flags.append("driver_license_boilerplate")
        flags.sort()
        return {"task_id": tid, "status": "valid", "role_category": role, "flags": flags, "flag_count": len(flags)}

    def fn_check_adea(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "job_text" not in d or d["job_text"] is None:
            return u.need(tid, ["job_text"])
        text = d["job_text"]
        if not isinstance(text, str):
            return u.inv(tid, "bad_job_text")
        max_exp = d.get("max_years_experience")
        if max_exp is not None:
            if isinstance(max_exp, bool) or not isinstance(max_exp, int) or max_exp < 0 or max_exp > 80:
                return u.inv(tid, "bad_max_experience")
        patterns = (("digital native", "digital tool fluency"), ("recent grad", "early-career candidate"), ("energetic young", "energetic"))
        spans = []
        low = text.lower()
        for phrase, edit in patterns:
            start = 0
            while True:
                idx = low.find(phrase, start)
                if idx < 0:
                    break
                spans.append({"start": idx, "end": idx + len(phrase), "phrase": phrase, "neutral_edit": edit})
                start = idx + len(phrase)
        if max_exp is not None and max_exp <= 5:
            spans.append({"start": 0, "end": 0, "phrase": "max_years_experience", "neutral_edit": "remove maximum experience cap"})
        spans.sort(key=lambda x: (x["start"], x["end"], x["phrase"]))
        return {"task_id": tid, "status": "valid", "spans": spans, "span_count": len(spans), "has_age_risk": len(spans) > 0}

    def fn_check_bfoq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("job_text", "bfoq_tag", "business_necessity_tag") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        text = d["job_text"]
        if not isinstance(text, str):
            return u.inv(tid, "bad_job_text")
        bfoq = d["bfoq_tag"]
        necessity = d["business_necessity_tag"]
        if not isinstance(bfoq, bool) or not isinstance(necessity, bool):
            return u.inv(tid, "bad_tag_flag")
        patterns = (
            ("must be female", "protected", "gender_preference"),
            ("must be male", "protected", "gender_preference"),
            ("must be bilingual", "schedule", "bilingual_mandate"),
            ("must be fluent in spanish", "schedule", "bilingual_mandate"),
            ("must work weekends", "schedule", "schedule_mandate"),
            ("must work nights", "schedule", "schedule_mandate"),
        )
        flags = []
        low = text.lower()
        for phrase, kind, code in patterns:
            if phrase in low:
                if kind == "protected" and not bfoq:
                    if code not in flags:
                        flags.append(code)
                elif kind == "schedule" and not (bfoq or necessity):
                    if code not in flags:
                        flags.append(code)
        flags.sort()
        return {"task_id": tid, "status": "valid", "flags": flags, "flag_count": len(flags)}

    def fn_check_ca(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("pay_min", "pay_max", "unit", "exempt") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        pay_min = u.int_in(d["pay_min"], 0, 100000000)
        pay_max = u.int_in(d["pay_max"], 0, 100000000)
        if pay_min is None or pay_max is None:
            return u.inv(tid, "bad_pay_bounds")
        unit = d["unit"]
        if not isinstance(unit, str) or unit not in ("hourly", "yearly"):
            return u.inv(tid, "bad_unit")
        exempt = d["exempt"]
        if not isinstance(exempt, bool):
            return u.inv(tid, "bad_exempt_flag")
        if pay_min > pay_max:
            return u.inv(tid, "min_exceeds_max")
        spread_pct = u.div_he((pay_max - pay_min) * 100, pay_min) if pay_min > 0 else 0
        flags = []
        if (exempt and unit != "yearly") or (not exempt and unit != "hourly"):
            flags.append("unit_exemption_mismatch")
        if pay_min > 0 and (pay_max - pay_min) * 100 > 50 * pay_min:
            flags.append("wide_range_gt_50pct")
        flags.sort()
        return {"task_id": tid, "status": "valid", "pay_min": pay_min, "pay_max": pay_max, "unit": unit,
                "exempt": exempt, "spread_pct": spread_pct, "flags": flags, "flag_count": len(flags)}

    def fn_check_co(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("pay_min", "pay_max", "pay_unit", "benefits_text", "deadline", "excludes_colorado") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        pay_min = u.int_in(d["pay_min"], 0, 100000000)
        pay_max = u.int_in(d["pay_max"], 0, 100000000)
        if pay_min is None or pay_max is None:
            return u.inv(tid, "bad_pay_bounds")
        pay_unit = d["pay_unit"]
        if not isinstance(pay_unit, str) or pay_unit not in ("hourly", "salary"):
            return u.inv(tid, "bad_pay_unit")
        benefits = d["benefits_text"]
        if not isinstance(benefits, str) or not benefits.strip():
            return u.inv(tid, "bad_benefits_text")
        deadline = u.parse_date(d["deadline"])
        if deadline is None:
            return u.inv(tid, "bad_deadline")
        excludes = d["excludes_colorado"]
        if not isinstance(excludes, bool):
            return u.inv(tid, "bad_excludes_flag")
        if pay_min > pay_max:
            return u.inv(tid, "min_exceeds_max")
        flags = []
        if excludes:
            flags.append("colorado_excluded")
        flags.sort()
        return {"task_id": tid, "status": "valid", "pay_min": pay_min, "pay_max": pay_max,
                "pay_unit": pay_unit, "deadline": deadline.isoformat(), "flags": flags, "flag_count": len(flags)}

    CHECK_FNS = {
        "hr-jd-ada-physical-demands": fn_check_ada,
        "hr-jd-age-bias-phrase-lint": fn_check_adea,
        "hr-jd-bfoq-language-audit": fn_check_bfoq,
        "hr-jd-ca-sb1162-pay-scale": fn_check_ca,
        "hr-jd-co-epewa-audit": fn_check_co,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_ca(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_val")
        vals = {}
        for k in ("emp", "wc_car", "wc_pol", "sick"):
            x = d.get(k)
            if type(x) is not str:
                return u.inv(tid, "bad_val")
            vals[k] = u.str_id(x, cap=80)
        for k, hi in (("rate", 10000000), ("ot", 100000000)):
            x = d.get(k)
            if type(x) is not int:
                return u.inv(tid, "bad_val")
            vals[k] = u.int_in(x, 1, hi)
        if any(vals[k] is None for k in ("emp", "rate", "ot", "wc_car", "wc_pol", "sick")):
            return u.inv(tid, "bad_val")
        need_ot = u.div_he(vals["rate"] * 3, 2)
        return {"task_id": tid, "status": "valid", "ot_ok": vals["ot"] == need_ot, "exp_ot": need_ot}

    def fn_check_7i(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_val")
        x = d.get("hrs")
        if type(x) is not int:
            return u.inv(tid, "bad_val")
        hrs = u.int_in(x, 1, 10000)
        x = d.get("base")
        if type(x) is not int:
            return u.inv(tid, "bad_val")
        base = u.int_in(x, 0, 10**12)
        x = d.get("comm")
        if type(x) is not int:
            return u.inv(tid, "bad_val")
        comm = u.int_in(x, 0, 10**12)
        x = d.get("mw")
        if type(x) is not int:
            return u.inv(tid, "bad_val")
        mw = u.int_in(x, 100, 100000)
        if None in (hrs, base, comm, mw):
            return u.inv(tid, "bad_val")
        tot = base + comm
        if tot <= 0:
            return u.inv(tid, "bad_val")
        rate = u.div_he(tot, hrs)
        a = rate * 2 > mw * 3
        b = comm * 2 > tot
        return {"task_id": tid, "status": "valid", "reg": rate, "pass": a and b, "min_ok": a, "comm_ok": b}

    def fn_check_exempt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_val")
        x = d.get("st")
        if type(x) is not str:
            return u.inv(tid, "bad_val")
        st = u.str_id(x, cap=16)
        x = d.get("mode")
        if type(x) is not str:
            return u.inv(tid, "bad_val")
        mode = u.str_id(x, cap=16)
        x = d.get("rate")
        if type(x) is not int:
            return u.inv(tid, "bad_val")
        rate = u.int_in(x, 0, 10000000)
        x = d.get("sal")
        if type(x) is not int:
            return u.inv(tid, "bad_val")
        sal = u.int_in(x, 0, 10**10)
        if st is None or mode is None or rate is None or sal is None:
            return u.inv(tid, "bad_val")
        if st not in ("CA", "WA", "US") or mode not in ("hourly", "salary"):
            return u.inv(tid, "bad_val")
        if mode == "hourly":
            floor = 5625 if st == "CA" else (3270 if st == "WA" else 2763)
            ok = rate >= floor
        else:
            floor = 3556800
            ok = sal >= floor
        return {"task_id": tid, "status": "valid", "pass": ok, "floor": floor}

    def fn_check_clause(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_val")
        x = d.get("role")
        if type(x) is not str:
            return u.inv(tid, "bad_val")
        role = u.str_id(x, cap=16)
        x = d.get("cl")
        if type(x) is not str:
            return u.inv(tid, "bad_val")
        cl = u.str_id(x, cap=200)
        if role is None or cl is None:
            return u.inv(tid, "bad_val")
        table = {"soft": {"bg", "i9"}, "drv": {"bg", "i9", "drug"}, "nur": {"bg", "i9", "lic"}, "gen": {"i9"}}
        if role not in table:
            return u.inv(tid, "bad_val")
        req = table[role]
        got = set()
        for t in cl.split(","):
            if t not in ("bg", "i9", "drug", "lic"):
                return u.inv(tid, "bad_val")
            got.add(t)
        return {"task_id": tid, "status": "valid", "ok": got == req, "miss": sorted(req - got), "extra": sorted(got - req)}

    def fn_check_decline(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_val")
        if "rows_csv" in d:
            raw = d.get("rows_csv")
            if type(raw) is not str:
                return u.inv(tid, "bad_val")
            rows = u.parse_csv(raw, ("id", "dept", "lvl", "acc", "cat", "gap", "won"), max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
        else:
            rows = d.get("rows")
            if type(rows) is not list or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "bad_val")
        seen = set()
        accepted = 0
        declined = 0
        gaps = 0
        dids = []
        for row in rows:
            if type(row) is not list or len(row) != 7:
                return u.inv(tid, "bad_val")
            for cell in row:
                if type(cell) is not str:
                    return u.inv(tid, "bad_val")
            rid = u.str_id(row[0], cap=80)
            dept = u.str_id(row[1], cap=80)
            lvl = u.str_id(row[2], cap=80)
            acc = u.csv_bool(row[3])
            if rid is None or dept is None or lvl is None or acc is None or rid in seen:
                return u.inv(tid, "bad_val")
            seen.add(rid)
            if acc:
                accepted += 1
                continue
            cat = u.str_id(row[4], cap=80)
            gap = u.csv_int(row[5], 0, 1000000000)
            won = u.str_id(row[6], cap=80)
            if cat is None or gap is None or won is None:
                return u.inv(tid, "bad_val")
            declined += 1
            gaps += gap
            dids.append(rid)
        total = accepted + declined
        if total == 0:
            return u.inv(tid, "bad_val")
        pct = u.div_he(accepted * 100, total)
        mg = u.div_he(gaps, declined) if declined else 0
        dids.sort()
        return {"task_id": tid, "status": "valid", "acc_pct": pct, "mean_gap": mg, "declined": declined, "ids": dids}

    CHECK_FNS = {
        "hr-offer-ca-2810-notice-qa": fn_check_ca,
        "hr-offer-commission-7i-test": fn_check_7i,
        "hr-offer-computer-exempt-test": fn_check_exempt,
        "hr-offer-contingent-bg-clause": fn_check_clause,
        "hr-offer-declined-reason-rollup": fn_check_decline,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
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
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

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
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
