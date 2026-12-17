#!/usr/bin/env python3
"""Deterministic renderer for med-pbm-ncpdp-b1-b2-reversal-tie."""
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
  "med-pbm-ncpdp-b1-b2-reversal-tie": "med-pbm-ncpdp-b1-b2-reversal-tie",
  "med-pdmp-asap-42b-file-validator": "med-pdmp-asap-42b-file-validator",
  "med-peer-review-fppe-oppe-metrics": "med-peer-review-fppe-oppe-metrics",
  "med-pharmacy-340b-split-accumulator": "med-pharmacy-340b-split-accumulator",
  "med-pharmacy-formulary-rxcui-tier": "med-pharmacy-formulary-rxcui-tier",
  "med-rx-expiry-lot-fefo-pick-list": "med-rx-expiry-lot-fefo-pick-list",
  "med-rx-home-delivery-courier-chain": "med-rx-home-delivery-courier-chain",
  "med-rx-inhaler-actuation-days-math": "med-rx-inhaler-actuation-days-math",
  "med-rx-insulin-pen-vial-bud-calc": "med-rx-insulin-pen-vial-bud-calc",
  "med-rx-long-term-care-cycle-fill": "med-rx-long-term-care-cycle-fill",
  "med-rx-will-call-bin-14day-return": "med-rx-will-call-bin-14day-return",
  "med-saml-smart-client-jwks-lint": "med-saml-smart-client-jwks-lint",
  "med-sliding-fee-fpl-calc": "med-sliding-fee-fpl-calc",
  "med-snf-3day-qualifying-stay-check": "med-snf-3day-qualifying-stay-check",
  "med-snf-part-a-exhaust-benefit-calc": "med-snf-part-a-exhaust-benefit-calc",
  "med-telehealth-consent-state-lic-gate": "med-telehealth-consent-state-lic-gate",
  "med-telehealth-pos-mod-matrix": "med-telehealth-pos-mod-matrix",
  "med-therapy-8min-rule-unit-calc": "med-therapy-8min-rule-unit-calc",
  "med-therapy-mppr-50pct-pe-calc": "med-therapy-mppr-50pct-pe-calc",
  "med-timely-filing-deadline-audit": "med-timely-filing-deadline-audit"
}
REQ_FIELDS = {
  "med-pbm-ncpdp-b1-b2-reversal-tie": [
    "cyc",
    "chk",
    "rows"
  ],
  "med-pdmp-asap-42b-file-validator": [
    "sg",
    "tt",
    "ncp",
    "dea",
    "ndc",
    "dsp",
    "rep",
    "err"
  ],
  "med-peer-review-fppe-oppe-metrics": [
    "prov",
    "ch",
    "bl",
    "cm"
  ],
  "med-pharmacy-340b-split-accumulator": [
    "ndc",
    "pkg",
    "ds"
  ],
  "med-pharmacy-formulary-rxcui-tier": [
    "drugs"
  ],
  "med-rx-expiry-lot-fefo-pick-list": [
    "as_of",
    "window_days",
    "pick_qty",
    "lots"
  ],
  "med-rx-home-delivery-courier-chain": [
    "packout_date",
    "pickup_date",
    "signed_date",
    "hold_hours",
    "sla_hours",
    "gel_packs"
  ],
  "med-rx-inhaler-actuation-days-math": [
    "total_actuations",
    "priming_actuations",
    "puffs_per_day"
  ],
  "med-rx-insulin-pen-vial-bud-calc": [
    "total_units",
    "units_per_dose",
    "doses_per_day",
    "prime_units_per_injection",
    "bud_days"
  ],
  "med-rx-long-term-care-cycle-fill": [
    "cycle_days",
    "days_remaining",
    "daily_dose"
  ],
  "med-rx-will-call-bin-14day-return": [
    "as_of",
    "prescriptions"
  ],
  "med-saml-smart-client-jwks-lint": [
    "client_id",
    "as_of",
    "keys"
  ],
  "med-sliding-fee-fpl-calc": [
    "household_size",
    "annual_income_cents",
    "standard_fee_cents",
    "nominal_cents"
  ],
  "med-snf-3day-qualifying-stay-check": [
    "admit_date",
    "discharge_date",
    "snf_admit_date",
    "observation_midnights"
  ],
  "med-snf-part-a-exhaust-benefit-calc": [
    "prior_days",
    "new_days",
    "daily_coinsurance_cents"
  ],
  "med-telehealth-consent-state-lic-gate": [
    "visit_date",
    "patient_state",
    "clinician_license_state",
    "license_status",
    "license_expiry",
    "consent_date",
    "imlc_compact"
  ],
  "med-telehealth-pos-mod-matrix": [
    "service_mode",
    "pos",
    "modifier",
    "payer"
  ],
  "med-therapy-8min-rule-unit-calc": [
    "timed_entries",
    "untimed_units"
  ],
  "med-therapy-mppr-50pct-pe-calc": [
    "items"
  ],
  "med-timely-filing-deadline-audit": [
    "dos",
    "discharge_date",
    "basis",
    "payer",
    "as_of"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-pbm-ncpdp-b1-b2-reversal-tie": [
    "chk",
    "cyc",
    "rows"
  ],
  "med-pdmp-asap-42b-file-validator": [
    "dea",
    "dsp",
    "err",
    "ncp",
    "ndc",
    "rep",
    "sg",
    "tt"
  ],
  "med-peer-review-fppe-oppe-metrics": [
    "bl",
    "ch",
    "cm",
    "prov"
  ],
  "med-pharmacy-340b-split-accumulator": [
    "ds",
    "ndc",
    "pkg"
  ],
  "med-pharmacy-formulary-rxcui-tier": [
    "drugs",
    "drugs_csv"
  ],
  "med-rx-expiry-lot-fefo-pick-list": [
    "as_of",
    "lots",
    "pick_qty",
    "window_days"
  ],
  "med-rx-home-delivery-courier-chain": [
    "gel_packs",
    "hold_hours",
    "packout_date",
    "pickup_date",
    "signed_date",
    "sla_hours"
  ],
  "med-rx-inhaler-actuation-days-math": [
    "priming_actuations",
    "puffs_per_day",
    "total_actuations"
  ],
  "med-rx-insulin-pen-vial-bud-calc": [
    "bud_days",
    "doses_per_day",
    "prime_units_per_injection",
    "total_units",
    "units_per_dose"
  ],
  "med-rx-long-term-care-cycle-fill": [
    "cycle_days",
    "daily_dose",
    "days_remaining"
  ],
  "med-rx-will-call-bin-14day-return": [
    "as_of",
    "prescriptions"
  ],
  "med-saml-smart-client-jwks-lint": [
    "as_of",
    "client_id",
    "keys"
  ],
  "med-sliding-fee-fpl-calc": [
    "annual_income_cents",
    "household_size",
    "nominal_cents",
    "standard_fee_cents"
  ],
  "med-snf-3day-qualifying-stay-check": [
    "admit_date",
    "discharge_date",
    "observation_midnights",
    "snf_admit_date"
  ],
  "med-snf-part-a-exhaust-benefit-calc": [
    "daily_coinsurance_cents",
    "new_days",
    "prior_days"
  ],
  "med-telehealth-consent-state-lic-gate": [
    "clinician_license_state",
    "consent_date",
    "imlc_compact",
    "license_expiry",
    "license_status",
    "patient_state",
    "visit_date"
  ],
  "med-telehealth-pos-mod-matrix": [
    "modifier",
    "payer",
    "pos",
    "service_mode"
  ],
  "med-therapy-8min-rule-unit-calc": [
    "timed_entries",
    "untimed_units"
  ],
  "med-therapy-mppr-50pct-pe-calc": [
    "items"
  ],
  "med-timely-filing-deadline-audit": [
    "as_of",
    "basis",
    "discharge_date",
    "dos",
    "payer"
  ]
}.items()}
CSV_MODES = {
  "med-pharmacy-formulary-rxcui-tier": [
    "drugs",
    "drugs_csv"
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
    def render_pbm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("cyc", "chk", "rows")
        miss = sorted([k for k in req if k not in d])
        if miss:
            return u.need(tid, miss)
        cyc = u.str_id(d.get("cyc"), 32)
        chk = u.int_in(d.get("chk"), -1000000000, 1000000000)
        rows = d.get("rows")
        if cyc is None or chk is None or not isinstance(rows, list) or not (1 <= len(rows) <= 100):
            return u.inv(tid, "bad_value")
        b1 = {}
        parsed = []
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_value")
            if "t" not in row or "a" not in row or "c" not in row:
                return u.inv(tid, "bad_value")
            t = u.str_id(row.get("t"), 4)
            a = u.str_id(row.get("a"), 32)
            c = u.int_in(row.get("c"), 0, 1000000000)
            if t is None or a is None or c is None or t not in ("B1", "B2"):
                return u.inv(tid, "bad_value")
            parsed.append((t, a, c))
        for t, a, c in parsed:
            if t == "B1":
                if a in b1:
                    return u.inv(tid, "bad_value")
                b1[a] = [c, False]
        rev = 0
        for t, a, c in parsed:
            if t == "B2":
                if a not in b1 or b1[a][1] or b1[a][0] != c:
                    return u.inv(tid, "bad_value")
                b1[a][1] = True
                rev += 1
        net = 0
        surviving = 0
        for a in b1:
            if not b1[a][1]:
                net += b1[a][0]
                surviving += 1
        if net != chk:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "cycle": cyc, "surviving": surviving,
                "reversed": rev, "net_cents": net, "check_cents": chk}

    def render_asap(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("sg", "tt", "ncp", "dea", "ndc", "dsp", "rep", "err")
        miss = sorted([k for k in req if k not in d])
        if miss:
            return u.need(tid, miss)
        sg = d.get("sg")
        allowed = ("TH", "IS", "PHA", "PAT", "DSP", "PRE", "TP", "TT")
        if not isinstance(sg, list) or not (1 <= len(sg) <= 1000):
            return u.inv(tid, "bad_value")
        for s in sg:
            if not isinstance(s, str) or s not in allowed:
                return u.inv(tid, "bad_value")
        if set(sg) != set(allowed):
            return u.inv(tid, "bad_value")
        tt = u.int_in(d.get("tt"), 0, 100000)
        if tt is None or tt != len(sg):
            return u.inv(tid, "bad_value")
        ncp = u.str_id(d.get("ncp"), 16)
        dea = u.str_id(d.get("dea"), 16)
        ndc = u.str_id(d.get("ndc"), 16)
        if ncp is None or dea is None or ndc is None:
            return u.inv(tid, "bad_value")
        digits = "0123456789"
        if len(ncp) != 7 or any(ch not in digits for ch in ncp):
            return u.inv(tid, "bad_value")
        if len(dea) != 9 or not ("A" <= dea[0] <= "Z") or not ("A" <= dea[1] <= "Z"):
            return u.inv(tid, "bad_value")
        if any(ch not in digits for ch in dea[2:]):
            return u.inv(tid, "bad_value")
        if len(ndc) != 11 or any(ch not in digits for ch in ndc):
            return u.inv(tid, "bad_value")
        dsp = u.parse_date(d.get("dsp"))
        rep = u.parse_date(d.get("rep"))
        err = u.int_in(d.get("err"), 0, 1000000)
        if dsp is None or rep is None or err is None or err != 0:
            return u.inv(tid, "bad_value")
        delta = (rep - dsp).days
        if delta < 0 or delta > 1:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "segments": len(sg), "tt02": tt,
                "window_days": delta, "errors": err}

    def render_oppe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("prov", "ch", "bl", "cm")
        miss = sorted([k for k in req if k not in d])
        if miss:
            return u.need(tid, miss)
        prov = u.str_id(d.get("prov"), 32)
        if prov is None:
            return u.inv(tid, "bad_value")

        def seq(v, hi):
            if not isinstance(v, list) or len(v) != 6:
                return None
            out = []
            for x in v:
                n = u.int_in(x, 0, hi)
                if n is None:
                    return None
                out.append(n)
            return out

        ch = seq(d.get("ch"), 100)
        bl = seq(d.get("bl"), 100)
        cm = seq(d.get("cm"), 100000)
        if ch is None or bl is None or cm is None:
            return u.inv(tid, "bad_value")
        ca = u.div_he(sum(ch), 6)
        ba = u.div_he(sum(bl), 6)
        tc = sum(cm)
        okc = ca >= 85
        okb = ba >= 60
        okm = tc == 0
        return {"task_id": tid, "status": "valid", "provider": prov, "months": 6,
                "chart_avg": ca, "blood_avg": ba, "complaints": tc,
                "chart_ok": okc, "blood_ok": okb, "complaints_ok": okm,
                "meets": okc and okb and okm}

    def render_340b(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        req = ("ndc", "pkg", "ds")
        miss = sorted([k for k in req if k not in d])
        if miss:
            return u.need(tid, miss)
        ndc = u.str_id(d.get("ndc"), 16)
        pkg = u.int_in(d.get("pkg"), 1, 100000)
        ds = d.get("ds")
        if ndc is None or pkg is None or not isinstance(ds, list) or not (1 <= len(ds) <= 100):
            return u.inv(tid, "bad_value")
        if len(ndc) != 11 or any(ch not in "0123456789" for ch in ndc):
            return u.inv(tid, "bad_value")
        total = 0
        for it in ds:
            if not isinstance(it, dict) or "q" not in it or "m" not in it:
                return u.inv(tid, "bad_value")
            q = u.int_in(it.get("q"), 0, 1000000)
            m = it.get("m")
            if q is None or not isinstance(m, bool) or m:
                return u.inv(tid, "bad_value")
            total += q
        packages = total // pkg
        rem = total % pkg
        return {"task_id": tid, "status": "valid", "ndc": ndc, "pkg": pkg,
                "total": total, "packages": packages, "remainder": rem,
                "replenish": packages > 0}

    def render_formulary(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_value")
        if "drugs" not in d and "drugs_csv" not in d:
            return u.need(tid, ["drugs"])
        items = []
        if "drugs" in d:
            arr = d.get("drugs")
            if not isinstance(arr, list) or not (1 <= len(arr) <= 50):
                return u.inv(tid, "bad_value")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_value")
                for k in ("n", "r", "d", "t", "pa", "st", "ql"):
                    if k not in it:
                        return u.inv(tid, "bad_value")
                n = u.str_id(it.get("n"), 80)
                r = it.get("r")
                dd = it.get("d")
                t = u.int_in(it.get("t"), 1, 5)
                pa = it.get("pa")
                st = it.get("st")
                ql = u.int_in(it.get("ql"), 0, 1000000)
                if n is None or t is None or ql is None:
                    return u.inv(tid, "bad_value")
                if not isinstance(r, str) or not (1 <= len(r) <= 8):
                    return u.inv(tid, "bad_value")
                if any(ch not in "0123456789" for ch in r):
                    return u.inv(tid, "bad_value")
                if not isinstance(dd, str) or len(dd) != 11:
                    return u.inv(tid, "bad_value")
                if any(ch not in "0123456789" for ch in dd):
                    return u.inv(tid, "bad_value")
                if not isinstance(pa, bool) or not isinstance(st, bool):
                    return u.inv(tid, "bad_value")
                items.append({"n": n, "r": r, "d": dd, "t": t, "pa": pa, "st": st, "ql": ql})
        else:
            raw = d.get("drugs_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_value")
            hdr = ("n", "r", "d", "t", "pa", "st", "ql")
            rows = u.parse_csv(raw, hdr, 50)
            if not isinstance(rows, list):
                return u.inv(tid, "bad_value")
            if rows and isinstance(rows[0], list) and [str(x) for x in rows[0]] == list(hdr):
                rows = rows[1:]
            if not (1 <= len(rows) <= 50):
                return u.inv(tid, "bad_value")
            for row in rows:
                if not isinstance(row, list) or len(row) != 7:
                    return u.inv(tid, "bad_value")
                if not all(isinstance(c, str) for c in row):
                    return u.inv(tid, "bad_value")
                n = u.str_id(row[0], 80)
                r = row[1]
                dd = row[2]
                t = u.csv_int(row[3], 1, 5)
                pa = u.csv_bool(row[4])
                st = u.csv_bool(row[5])
                ql = u.csv_int(row[6], 0, 1000000)
                if n is None or t is None or pa is None or st is None or ql is None:
                    return u.inv(tid, "bad_value")
                if not (1 <= len(r) <= 8) or any(ch not in "0123456789" for ch in r):
                    return u.inv(tid, "bad_value")
                if len(dd) != 11 or any(ch not in "0123456789" for ch in dd):
                    return u.inv(tid, "bad_value")
                items.append({"n": n, "r": r, "d": dd, "t": t, "pa": pa, "st": st, "ql": ql})
        seen = {}
        dups = 0
        for it in items:
            key = (it["r"], it["d"])
            if key in seen:
                if seen[key] != it:
                    return u.inv(tid, "bad_value")
                dups += 1
            else:
                seen[key] = it
        keys = sorted(seen.keys())
        return {"task_id": tid, "status": "valid", "count": len(keys),
                "duplicates": dups, "drugs": [seen[k] for k in keys]}

    RENDER_FNS = {
        "med-pbm-ncpdp-b1-b2-reversal-tie": render_pbm,
        "med-pdmp-asap-42b-file-validator": render_asap,
        "med-peer-review-fppe-oppe-metrics": render_oppe,
        "med-pharmacy-340b-split-accumulator": render_340b,
        "med-pharmacy-formulary-rxcui-tier": render_formulary,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_fefo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("as_of", "window_days", "pick_qty", "lots")
        allowed = req
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        as_of = u.parse_date(d["as_of"])
        window_days = u.int_in(d["window_days"], 1, 365)
        pick_qty = u.int_in(d["pick_qty"], 1, 1000000000)
        lots = d["lots"]
        if as_of is None or window_days is None or pick_qty is None:
            return u.inv(tid, "bad_input")
        if not isinstance(lots, list) or len(lots) == 0 or len(lots) > 50:
            return u.inv(tid, "bad_input")
        parsed = []
        for lot in lots:
            if not isinstance(lot, dict):
                return u.inv(tid, "bad_input")
            lkeys = ("lot_id", "expiry", "on_hand", "pack_size")
            for k in lot:
                if not isinstance(k, str) or k not in lkeys:
                    return u.inv(tid, "bad_input")
            for k in lkeys:
                if k not in lot or lot[k] is None:
                    return u.inv(tid, "bad_input")
            lid = u.str_id(lot["lot_id"])
            exp = u.parse_date(lot["expiry"])
            oh = u.int_in(lot["on_hand"], 0, 1000000000000)
            ps = u.int_in(lot["pack_size"], 1, 10000000)
            if lid is None or exp is None or oh is None or ps is None:
                return u.inv(tid, "bad_input")
            parsed.append((exp.toordinal(), lid, lot["expiry"], oh, ps))
        parsed.sort(key=lambda x: (x[0], x[1]))
        cutoff = as_of.toordinal() + window_days
        remaining = pick_qty
        picks = []
        short_dated = 0
        total_units = 0
        for ordv, lid, exps, oh, ps in parsed:
            if ordv < as_of.toordinal():
                continue
            if remaining <= 0:
                break
            avail_packs = oh // ps
            if avail_packs <= 0:
                continue
            need_packs = (remaining + ps - 1) // ps
            take = avail_packs if avail_packs < need_packs else need_packs
            if take > 0:
                units = take * ps
                remaining -= units
                sd = ordv <= cutoff
                if sd:
                    short_dated += 1
                picks.append({"lot_id": lid, "expiry": exps, "packs": take, "units": units, "short_dated": sd})
                total_units += units
        if remaining > 0:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "picks": picks, "short_dated_lots": short_dated, "total_units": total_units}

    def fn_render_courier(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("packout_date", "pickup_date", "signed_date", "hold_hours", "sla_hours", "gel_packs")
        for k in d:
            if not isinstance(k, str) or k not in req:
                return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        p = u.parse_date(d["packout_date"])
        q = u.parse_date(d["pickup_date"])
        s = u.parse_date(d["signed_date"])
        hold = u.int_in(d["hold_hours"], 1, 240)
        sla = u.int_in(d["sla_hours"], 1, 240)
        gel = u.int_in(d["gel_packs"], 0, 100)
        if p is None or q is None or s is None or hold is None or sla is None or gel is None:
            return u.inv(tid, "bad_input")
        if hold not in (24, 48, 72) or p > q or q > s:
            return u.inv(tid, "bad_input")
        transit = (s - p).days * 24
        last_leg = (s - q).days * 24
        return {"task_id": tid, "status": "valid", "transit_hours": transit, "cold_chain_ok": transit <= hold and gel >= 1, "sla_met": last_leg <= sla, "spoiled": transit > hold}

    def fn_render_inhaler(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("total_actuations", "priming_actuations", "puffs_per_day")
        for k in d:
            if not isinstance(k, str) or k not in req:
                return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        total = u.int_in(d["total_actuations"], 1, 1000000000)
        prime = u.int_in(d["priming_actuations"], 0, 1000000000)
        puffs = u.int_in(d["puffs_per_day"], 1, 100000)
        if total is None or prime is None or puffs is None:
            return u.inv(tid, "bad_input")
        usable = total - prime
        if usable <= 0 or usable % puffs != 0:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "usable_actuations": usable, "days_supply": usable // puffs}

    def fn_render_insulin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("total_units", "units_per_dose", "doses_per_day", "prime_units_per_injection", "bud_days")
        for k in d:
            if not isinstance(k, str) or k not in req:
                return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        total = u.int_in(d["total_units"], 1, 1000000000)
        upd = u.int_in(d["units_per_dose"], 1, 100000)
        dpd = u.int_in(d["doses_per_day"], 1, 1000)
        prime = u.int_in(d["prime_units_per_injection"], 0, 1000)
        bud = u.int_in(d["bud_days"], 1, 365)
        if total is None or upd is None or dpd is None or prime is None or bud is None:
            return u.inv(tid, "bad_input")
        daily = dpd * (upd + prime)
        if daily <= 0:
            return u.inv(tid, "bad_input")
        calc = total // daily
        if calc <= 0:
            return u.inv(tid, "bad_input")
        days = bud if calc > bud else calc
        return {"task_id": tid, "status": "valid", "calculated_days": calc, "days_supply": days, "bud_capped": calc > bud}

    def fn_render_ltc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("cycle_days", "days_remaining", "daily_dose")
        for k in d:
            if not isinstance(k, str) or k not in req:
                return u.inv(tid, "bad_input")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, sorted(missing))
        cycle = u.int_in(d["cycle_days"], 14, 30)
        if cycle is None or cycle not in (14, 28, 30):
            return u.inv(tid, "bad_input")
        remain = u.int_in(d["days_remaining"], 0, cycle - 1)
        dose = u.int_in(d["daily_dose"], 1, 100000)
        if remain is None or dose is None:
            return u.inv(tid, "bad_input")
        raw = cycle - remain
        bridge = 14 if raw > 14 else raw
        return {"task_id": tid, "status": "valid", "bridge_days": bridge, "bridge_units": bridge * dose, "cms_capped": raw > 14}

    RENDER_FNS = {
        "med-rx-expiry-lot-fefo-pick-list": fn_render_fefo,
        "med-rx-home-delivery-courier-chain": fn_render_courier,
        "med-rx-inhaler-actuation-days-math": fn_render_inhaler,
        "med-rx-insulin-pen-vial-bud-calc": fn_render_insulin,
        "med-rx-long-term-care-cycle-fill": fn_render_ltc,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_willcall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("as_of", "prescriptions")
        missing = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        rows = d.get("prescriptions")
        if not isinstance(rows, list):
            return u.inv(tid, "bad_prescriptions")
        seen = set()
        mandatory = []
        due = []
        restock = 0
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_prescription_row")
            rx_id = u.str_id(row.get("rx_id"))
            if rx_id is None:
                return u.inv(tid, "bad_rx_id")
            filled = u.parse_date(row.get("filled_date"))
            if filled is None:
                return u.inv(tid, "bad_filled_date")
            qty = u.int_in(row.get("qty"), 1, 1000000)
            if qty is None:
                return u.inv(tid, "bad_qty")
            picked = row.get("picked_up")
            if not isinstance(picked, bool):
                return u.inv(tid, "bad_picked_up")
            if filled > as_of:
                return u.inv(tid, "bad_date_order")
            if rx_id in seen:
                return u.inv(tid, "duplicate_rx_id")
            seen.add(rx_id)
            age = (as_of - filled).days
            if picked:
                continue
            if age >= 14:
                mandatory.append({"rx_id": rx_id, "filled_date": filled.isoformat(), "qty": qty, "age_days": age, "action": "return_to_stock"})
                restock += qty
            elif age >= 10:
                due.append({"rx_id": rx_id, "filled_date": filled.isoformat(), "qty": qty, "age_days": age, "action": "review_10d"})
        mandatory.sort(key=lambda x: x["rx_id"])
        due.sort(key=lambda x: x["rx_id"])
        return {"task_id": tid, "status": "valid", "as_of": as_of.isoformat(), "mandatory_reversals": mandatory, "due_soon": due, "restock_units": restock, "mandatory_count": len(mandatory), "due_soon_count": len(due)}

    def fn_render_jwks(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("client_id", "as_of", "keys")
        missing = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        client_id = u.str_id(d.get("client_id"))
        if client_id is None:
            return u.inv(tid, "bad_client_id")
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        keys = d.get("keys")
        if not isinstance(keys, list) or len(keys) == 0:
            return u.inv(tid, "bad_keys")
        seen = set()
        kids = set()
        algs = set()
        for item in keys:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_key_row")
            kid = u.str_id(item.get("kid"))
            if kid is None:
                return u.inv(tid, "bad_kid")
            if kid in seen:
                return u.inv(tid, "duplicate_kid")
            seen.add(kid)
            kty = item.get("kty")
            if kty != "RSA" and kty != "EC":
                return u.inv(tid, "bad_kty")
            alg = item.get("alg")
            if alg != "RS384" and alg != "ES384":
                return u.inv(tid, "bad_alg")
            if (kty == "RSA" and alg != "RS384") or (kty == "EC" and alg != "ES384"):
                return u.inv(tid, "alg_kty_mismatch")
            if item.get("use") != "sig":
                return u.inv(tid, "bad_use")
            nb = u.parse_date(item.get("nb"))
            na = u.parse_date(item.get("na"))
            if nb is None or na is None:
                return u.inv(tid, "bad_cert_dates")
            if nb > na:
                return u.inv(tid, "bad_cert_dates")
            if as_of < nb or as_of > na:
                return u.inv(tid, "cert_date_invalid")
            priv = item.get("priv")
            if not isinstance(priv, bool):
                return u.inv(tid, "bad_priv")
            if priv:
                return u.inv(tid, "private_key_leak")
            for secret in ("d", "p", "q", "dp", "dq", "qi"):
                if secret in item:
                    return u.inv(tid, "private_key_leak")
            kids.add(kid)
            algs.add(alg)
        return {"task_id": tid, "status": "valid", "client_id": client_id, "as_of": as_of.isoformat(), "key_count": len(keys), "kids": sorted(kids), "algs": sorted(algs)}

    def fn_render_fpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("household_size", "annual_income_cents", "standard_fee_cents", "nominal_cents")
        missing = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        size = u.int_in(d.get("household_size"), 1, 20)
        if size is None:
            return u.inv(tid, "bad_household_size")
        income = u.int_in(d.get("annual_income_cents"), 0, 1000000000000)
        if income is None:
            return u.inv(tid, "bad_income")
        standard = u.int_in(d.get("standard_fee_cents"), 1, 1000000000)
        if standard is None:
            return u.inv(tid, "bad_standard_fee")
        nominal = u.int_in(d.get("nominal_cents"), 0, 1000000000)
        if nominal is None:
            return u.inv(tid, "bad_nominal_fee")
        if nominal > standard:
            return u.inv(tid, "bad_nominal_fee")
        fpl = 1565000 + (size - 1) * 550000
        pct_bps = u.div_he(income * 10000, fpl)
        if pct_bps <= 10000:
            tier = "nominal"
            charge = nominal
        elif pct_bps <= 15000:
            tier = "discount_75"
            charge = u.div_he(standard * 2500, 10000)
        elif pct_bps <= 20000:
            tier = "discount_50"
            charge = u.div_he(standard * 5000, 10000)
        else:
            tier = "full"
            charge = standard
        return {"task_id": tid, "status": "valid", "fpl_cents": fpl, "fpl_pct_bps": pct_bps, "tier": tier, "standard_fee_cents": standard, "charge_cents": charge, "discount_cents": standard - charge}

    def fn_render_snf3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("admit_date", "discharge_date", "snf_admit_date", "observation_midnights")
        missing = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        admit = u.parse_date(d.get("admit_date"))
        discharge = u.parse_date(d.get("discharge_date"))
        snf = u.parse_date(d.get("snf_admit_date"))
        if admit is None or discharge is None or snf is None:
            return u.inv(tid, "bad_date")
        obs = u.int_in(d.get("observation_midnights"), 0, 1000)
        if obs is None:
            return u.inv(tid, "bad_observation")
        if admit > discharge or snf < discharge:
            return u.inv(tid, "bad_date_order")
        midnights = (discharge - admit).days
        if obs > midnights:
            return u.inv(tid, "bad_observation")
        qualifying = midnights - obs
        gap = (snf - discharge).days
        reasons = []
        if qualifying < 3:
            reasons.append("lt_3_midnights")
        if gap > 30:
            reasons.append("snf_gap_gt_30")
        ok = qualifying >= 3 and gap <= 30
        return {"task_id": tid, "status": "valid", "inpatient_midnights": midnights, "qualifying_midnights": qualifying, "snf_gap_days": gap, "qualifies": ok, "outcome": "eligible" if ok else "not_eligible", "reasons": reasons}

    def fn_render_snf100(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("prior_days", "new_days", "daily_coinsurance_cents")
        missing = [k for k in req if k not in d or d[k] is None or d[k] == ""]
        if missing:
            return u.need(tid, missing)
        prior = u.int_in(d.get("prior_days"), 0, 10000)
        if prior is None:
            return u.inv(tid, "bad_prior_days")
        new = u.int_in(d.get("new_days"), 1, 1000)
        if new is None:
            return u.inv(tid, "bad_new_days")
        coins = u.int_in(d.get("daily_coinsurance_cents"), 0, 1000000)
        if coins is None:
            return u.inv(tid, "bad_coinsurance")
        lo = prior + 1
        if lo < 21:
            lo = 21
        hi = prior + new
        if hi > 100:
            hi = 100
        copay_days = hi - lo + 1 if hi >= lo else 0
        total = prior + new
        exhausted_days = total - 100 if total > 100 else 0
        exhausted = total > 100
        return {"task_id": tid, "status": "valid", "prior_days": prior, "new_days": new, "total_days": total, "copay_days": copay_days, "total_coinsurance_cents": copay_days * coins, "exhausted_days": exhausted_days, "exhausted": exhausted, "outcome": "exhausted" if exhausted else "within_benefit"}

    RENDER_FNS = {
        "med-rx-will-call-bin-14day-return": fn_render_willcall,
        "med-saml-smart-client-jwks-lint": fn_render_jwks,
        "med-sliding-fee-fpl-calc": fn_render_fpl,
        "med-snf-3day-qualifying-stay-check": fn_render_snf3,
        "med-snf-part-a-exhaust-benefit-calc": fn_render_snf100,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_consent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("visit_date", "patient_state", "clinician_license_state", "license_status", "license_expiry", "consent_date", "imlc_compact")
        miss = sorted(f for f in req if f not in d or d[f] is None)
        if miss:
            return u.need(tid, miss)
        visit = u.parse_date(d["visit_date"])
        if visit is None:
            return u.inv(tid, "bad_visit_date")
        ps = u.str_id(d["patient_state"], 2)
        if ps is None or len(ps) != 2 or not all("A" <= ch <= "Z" for ch in ps):
            return u.inv(tid, "bad_patient_state")
        cs = u.str_id(d["clinician_license_state"], 2)
        if cs is None or len(cs) != 2 or not all("A" <= ch <= "Z" for ch in cs):
            return u.inv(tid, "bad_clinician_license_state")
        st = u.str_id(d["license_status"], 20)
        if st not in ("active", "inactive"):
            return u.inv(tid, "bad_license_status")
        exp = u.parse_date(d["license_expiry"])
        if exp is None:
            return u.inv(tid, "bad_license_expiry")
        con = u.parse_date(d["consent_date"])
        if con is None:
            return u.inv(tid, "bad_consent_date")
        comp = d["imlc_compact"]
        if type(comp) is not bool:
            return u.inv(tid, "bad_imlc_compact")
        lic_ok = (st == "active") and (visit <= exp)
        age = (visit - con).days
        con_ok = 0 <= age <= 365
        state_ok = (st == "active") and (ps == cs or comp)
        allowed = lic_ok and con_ok and state_ok
        return {"task_id": tid, "status": "valid", "license_valid": lic_ok, "consent_valid": con_ok, "state_authorized": state_ok, "allowed": allowed, "consent_age_days": age, "license_days_left": (exp - visit).days}

    def fn_render_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("service_mode", "pos", "modifier", "payer")
        miss = sorted(f for f in req if f not in d or d[f] is None)
        if miss:
            return u.need(tid, miss)
        mode = u.str_id(d["service_mode"], 20)
        if mode not in ("audio_video", "audio_only"):
            return u.inv(tid, "bad_service_mode")
        pos = u.str_id(d["pos"], 2)
        if pos not in ("02", "10"):
            return u.inv(tid, "bad_pos")
        mod = u.str_id(d["modifier"], 4)
        if mod not in ("95", "GT", "FQ", "FR", "93"):
            return u.inv(tid, "bad_modifier")
        payer = u.str_id(d["payer"], 20)
        if payer == "medicare" or payer == "medicaid" or payer == "va":
            pos_ok = ("02", "10")
            av, ao, ao_ok = "95", "93", True
        elif payer == "commercial":
            pos_ok = ("02",)
            av, ao, ao_ok = "GT", "FQ", False
        else:
            return u.inv(tid, "bad_payer")
        if mode == "audio_video":
            expected, eligible = av, True
        else:
            expected, eligible = ao, ao_ok
        pos_allowed = pos in pos_ok
        mod_ok = mod == expected
        return {"task_id": tid, "status": "valid", "mode_eligible": eligible, "pos_allowed": pos_allowed, "modifier_valid": mod_ok, "accepted": eligible and pos_allowed and mod_ok, "expected_modifier": expected}

    def fn_render_8min(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("timed_entries", "untimed_units")
        miss = sorted(f for f in req if f not in d or d[f] is None)
        if miss:
            return u.need(tid, miss)
        entries = d["timed_entries"]
        if not isinstance(entries, list) or len(entries) > 20:
            return u.inv(tid, "bad_timed_entries")
        by_mod = {}
        total = 0
        for item in entries:
            if not isinstance(item, dict) or "modality" not in item or "minutes" not in item:
                return u.inv(tid, "bad_timed_entry")
            mod = u.str_id(item["modality"], 8)
            if mod not in ("pt", "ot", "slp"):
                return u.inv(tid, "bad_modality")
            mins = u.int_in(item["minutes"], 0, 1000)
            if mins is None:
                return u.inv(tid, "bad_minutes")
            by_mod[mod] = by_mod.get(mod, 0) + mins
            total += mins
        untimed = u.int_in(d["untimed_units"], 0, 1000)
        if untimed is None:
            return u.inv(tid, "bad_untimed_units")
        timed_units = 0 if total < 8 else (total - 8) // 15 + 1
        mods = sorted(by_mod)
        alloc = {m: 0 for m in mods}
        if total > 0 and timed_units > 0:
            rems = {}
            used = 0
            for m in mods:
                num = timed_units * by_mod[m]
                alloc[m] = num // total
                rems[m] = num % total
                used += alloc[m]
            leftover = timed_units - used
            order = sorted(mods, key=lambda m: (-rems[m], m))
            for m in order[:leftover]:
                alloc[m] += 1
        allocations = [{"modality": m, "units": alloc[m]} for m in mods]
        return {"task_id": tid, "status": "valid", "total_timed_minutes": total, "timed_units": timed_units, "untimed_units": untimed, "total_units": timed_units + untimed, "allocations": allocations}

    def fn_render_mppr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("items",)
        miss = sorted(f for f in req if f not in d or d[f] is None)
        if miss:
            return u.need(tid, miss)
        items = d["items"]
        if not isinstance(items, list) or len(items) < 1 or len(items) > 20:
            return u.inv(tid, "bad_items")
        units_list = []
        work_sum = 0
        mp_sum = 0
        pe_billed = 0
        idx = 0
        for item in items:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_item")
            for k in ("cpt", "work_cents", "pe_cents", "mp_cents", "units"):
                if k not in item or item[k] is None:
                    return u.inv(tid, "bad_item")
            cpt = u.str_id(item["cpt"], 10)
            if cpt is None or cpt == "":
                return u.inv(tid, "bad_cpt")
            work = u.int_in(item["work_cents"], 0, 10000000)
            if work is None:
                return u.inv(tid, "bad_work_cents")
            pe = u.int_in(item["pe_cents"], 0, 10000000)
            if pe is None:
                return u.inv(tid, "bad_pe_cents")
            mp = u.int_in(item["mp_cents"], 0, 10000000)
            if mp is None:
                return u.inv(tid, "bad_mp_cents")
            n = u.int_in(item["units"], 1, 100)
            if n is None:
                return u.inv(tid, "bad_units")
            if len(units_list) + n > 500:
                return u.inv(tid, "too_many_units")
            work_sum += work * n
            mp_sum += mp * n
            pe_billed += pe * n
            for _ in range(n):
                units_list.append((pe, cpt, idx))
                idx += 1
        units_list.sort(key=lambda t: (-t[0], t[1], t[2]))
        total_units = len(units_list)
        allowed_pe = 0
        if total_units > 0:
            allowed_pe = units_list[0][0]
            j = 1
            while j < total_units:
                allowed_pe += u.div_he(units_list[j][0], 2)
                j += 1
        return {"task_id": tid, "status": "valid", "total_units": total_units, "full_pe_units": 1 if total_units > 0 else 0, "reduced_pe_units": total_units - 1 if total_units > 0 else 0, "work_cents": work_sum, "mp_cents": mp_sum, "pe_billed_cents": pe_billed, "pe_allowed_cents": allowed_pe, "allowed_cents": work_sum + mp_sum + allowed_pe, "mppr_applied": total_units > 1}

    def fn_render_filing(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("dos", "discharge_date", "basis", "payer", "as_of")
        miss = sorted(f for f in req if f not in d or d[f] is None)
        if miss:
            return u.need(tid, miss)
        dos = u.parse_date(d["dos"])
        if dos is None:
            return u.inv(tid, "bad_dos")
        discharge = u.parse_date(d["discharge_date"])
        if discharge is None:
            return u.inv(tid, "bad_discharge_date")
        basis = u.str_id(d["basis"], 12)
        if basis not in ("dos", "discharge"):
            return u.inv(tid, "bad_basis")
        payer = u.str_id(d["payer"], 20)
        if payer == "medicare":
            limit, mode = 365, "calendar"
        elif payer == "medicaid":
            limit, mode = 95, "calendar"
        elif payer == "commercial":
            limit, mode = 180, "calendar"
        elif payer == "va":
            limit, mode = 30, "business"
        else:
            return u.inv(tid, "bad_payer")
        as_of = u.parse_date(d["as_of"])
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        if discharge < dos:
            return u.inv(tid, "discharge_before_dos")
        anchor = dos if basis == "dos" else discharge
        if mode == "calendar":
            deadline = anchor + timedelta(days=limit)
        else:
            cur, left = anchor, limit
            while left > 0:
                cur = cur + timedelta(days=1)
                if cur.weekday() < 5:
                    left -= 1
            deadline = cur
        remaining = (deadline - as_of).days
        return {"task_id": tid, "status": "valid", "anchor_date": anchor.isoformat(), "deadline": deadline.isoformat(), "remaining_days": remaining, "overdue": remaining < 0, "basis": basis, "payer": payer, "limit_days": limit, "day_mode": mode}

    RENDER_FNS = {
        "med-telehealth-consent-state-lic-gate": fn_render_consent,
        "med-telehealth-pos-mod-matrix": fn_render_matrix,
        "med-therapy-8min-rule-unit-calc": fn_render_8min,
        "med-therapy-mppr-50pct-pe-calc": fn_render_mppr,
        "med-timely-filing-deadline-audit": fn_render_filing,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
