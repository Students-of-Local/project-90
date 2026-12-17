#!/usr/bin/env python3
"""Clean-room independent verifier for med-pbm-ncpdp-b1-b2-reversal-tie."""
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
    def check_pbm(tid, d, u):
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
        b2 = []
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_value")
            if "t" not in row or "a" not in row or "c" not in row:
                return u.inv(tid, "bad_value")
            t = u.str_id(row.get("t"), 4)
            a = u.str_id(row.get("a"), 32)
            c = u.int_in(row.get("c"), 0, 1000000000)
            if t not in ("B1", "B2") or a is None or c is None:
                return u.inv(tid, "bad_value")
            if t == "B1":
                if a in b1:
                    return u.inv(tid, "bad_value")
                b1[a] = (c, 0)
            else:
                b2.append((a, c))
        for a, c in b2:
            if a not in b1 or b1[a][1] != 0 or b1[a][0] != c:
                return u.inv(tid, "bad_value")
            b1[a] = (b1[a][0], 1)
        net = 0
        surviving = 0
        rev = 0
        for a in b1:
            amt, flag = b1[a]
            if flag == 1:
                rev += 1
            else:
                surviving += 1
                net += amt
        if net != chk:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "cycle": cyc, "surviving": surviving,
                "reversed": rev, "net_cents": net, "check_cents": chk}

    def check_asap(tid, d, u):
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
        if len(ndc) != 11 or any(ch not in digits for ch in ndc):
            return u.inv(tid, "bad_value")
        if len(dea) != 9 or not ("A" <= dea[0] <= "Z") or not ("A" <= dea[1] <= "Z"):
            return u.inv(tid, "bad_value")
        if any(ch not in digits for ch in dea[2:]):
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

    def check_oppe(tid, d, u):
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

        def he(num, den):
            q, r = divmod(num, den)
            if 2 * r > den or (2 * r == den and q % 2 == 1):
                q += 1
            return q

        ch = seq(d.get("ch"), 100)
        bl = seq(d.get("bl"), 100)
        cm = seq(d.get("cm"), 100000)
        if ch is None or bl is None or cm is None:
            return u.inv(tid, "bad_value")
        ca = he(sum(ch), 6)
        ba = he(sum(bl), 6)
        tc = sum(cm)
        okc = ca >= 85
        okb = ba >= 60
        okm = tc == 0
        return {"task_id": tid, "status": "valid", "provider": prov, "months": 6,
                "chart_avg": ca, "blood_avg": ba, "complaints": tc,
                "chart_ok": okc, "blood_ok": okb, "complaints_ok": okm,
                "meets": okc and okb and okm}

    def check_340b(tid, d, u):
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
            if not isinstance(it, dict):
                return u.inv(tid, "bad_value")
            if "q" not in it or "m" not in it:
                return u.inv(tid, "bad_value")
            q = u.int_in(it.get("q"), 0, 1000000)
            m = it.get("m")
            if q is None or not isinstance(m, bool):
                return u.inv(tid, "bad_value")
            if m:
                return u.inv(tid, "bad_value")
            total += q
        packages = total // pkg
        rem = total % pkg
        return {"task_id": tid, "status": "valid", "ndc": ndc, "pkg": pkg,
                "total": total, "packages": packages, "remainder": rem,
                "replenish": packages > 0}

    def check_formulary(tid, d, u):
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
                if not isinstance(pa, bool) or not isinstance(st, bool):
                    return u.inv(tid, "bad_value")
                if not isinstance(r, str) or not (1 <= len(r) <= 8):
                    return u.inv(tid, "bad_value")
                if any(ch not in "0123456789" for ch in r):
                    return u.inv(tid, "bad_value")
                if not isinstance(dd, str) or len(dd) != 11:
                    return u.inv(tid, "bad_value")
                if any(ch not in "0123456789" for ch in dd):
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

    CHECK_FNS = {
        "med-pbm-ncpdp-b1-b2-reversal-tie": check_pbm,
        "med-pdmp-asap-42b-file-validator": check_asap,
        "med-peer-review-fppe-oppe-metrics": check_oppe,
        "med-pharmacy-340b-split-accumulator": check_340b,
        "med-pharmacy-formulary-rxcui-tier": check_formulary,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_fefo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("as_of", "window_days", "pick_qty", "lots")
        for k in d:
            if not isinstance(k, str) or k not in keys:
                return u.inv(tid, "bad_input")
        absent = [k for k in keys if k not in d or d[k] is None]
        if absent:
            return u.need(tid, sorted(absent))
        as_of = u.parse_date(d["as_of"])
        win = u.int_in(d["window_days"], 1, 365)
        qty = u.int_in(d["pick_qty"], 1, 1000000000)
        lots = d["lots"]
        if as_of is None or win is None or qty is None:
            return u.inv(tid, "bad_input")
        if not isinstance(lots, list) or not (0 < len(lots) <= 50):
            return u.inv(tid, "bad_input")
        rows = []
        for lot in lots:
            if not isinstance(lot, dict):
                return u.inv(tid, "bad_input")
            lkeys = ("lot_id", "expiry", "on_hand", "pack_size")
            for k in lot:
                if not isinstance(k, str) or k not in lkeys:
                    return u.inv(tid, "bad_input")
            if any(k not in lot or lot[k] is None for k in lkeys):
                return u.inv(tid, "bad_input")
            lid = u.str_id(lot["lot_id"])
            exp = u.parse_date(lot["expiry"])
            oh = u.int_in(lot["on_hand"], 0, 1000000000000)
            ps = u.int_in(lot["pack_size"], 1, 10000000)
            if lid is None or exp is None or oh is None or ps is None:
                return u.inv(tid, "bad_input")
            rows.append((exp.toordinal(), lid, lot["expiry"], oh, ps))
        rows.sort(key=lambda x: (x[0], x[1]))
        cutoff = as_of.toordinal() + win
        need = qty
        picks = []
        shorts = 0
        total = 0
        for ordv, lid, exps, oh, ps in rows:
            if ordv < as_of.toordinal():
                continue
            if need <= 0:
                break
            packs_avail = oh // ps
            if packs_avail <= 0:
                continue
            packs_need = (need + ps - 1) // ps
            take = min(packs_avail, packs_need)
            if take > 0:
                units = take * ps
                need -= units
                short = ordv <= cutoff
                if short:
                    shorts += 1
                picks.append({"lot_id": lid, "expiry": exps, "packs": take, "units": units, "short_dated": short})
                total += units
        if need > 0:
            return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "picks": picks, "short_dated_lots": shorts, "total_units": total}

    def fn_check_courier(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("packout_date", "pickup_date", "signed_date", "hold_hours", "sla_hours", "gel_packs")
        for k in d:
            if not isinstance(k, str) or k not in fields:
                return u.inv(tid, "bad_input")
        absent = [k for k in fields if k not in d or d[k] is None]
        if absent:
            return u.need(tid, sorted(absent))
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

    def fn_check_inhaler(tid, d, u):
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

    def fn_check_insulin(tid, d, u):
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

    def fn_check_ltc(tid, d, u):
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

    CHECK_FNS = {
        "med-rx-expiry-lot-fefo-pick-list": fn_check_fefo,
        "med-rx-home-delivery-courier-chain": fn_check_courier,
        "med-rx-inhaler-actuation-days-math": fn_check_inhaler,
        "med-rx-insulin-pen-vial-bud-calc": fn_check_insulin,
        "med-rx-long-term-care-cycle-fill": fn_check_ltc,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_willcall(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("as_of", "prescriptions")
        missing = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        day = u.parse_date(d.get("as_of"))
        if day is None:
            return u.inv(tid, "bad_as_of")
        items = d.get("prescriptions")
        if not isinstance(items, list):
            return u.inv(tid, "bad_prescriptions")
        rx_ids = set()
        rev = []
        soon = []
        units = 0
        for row in items:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_prescription_row")
            rid = u.str_id(row.get("rx_id"))
            if rid is None:
                return u.inv(tid, "bad_rx_id")
            fdate = u.parse_date(row.get("filled_date"))
            if fdate is None:
                return u.inv(tid, "bad_filled_date")
            quantity = u.int_in(row.get("qty"), 1, 1000000)
            if quantity is None:
                return u.inv(tid, "bad_qty")
            was_picked = row.get("picked_up")
            if not isinstance(was_picked, bool):
                return u.inv(tid, "bad_picked_up")
            if fdate > day:
                return u.inv(tid, "bad_date_order")
            if rid in rx_ids:
                return u.inv(tid, "duplicate_rx_id")
            rx_ids.add(rid)
            days_old = (day - fdate).days
            if was_picked:
                continue
            rec = {"rx_id": rid, "filled_date": fdate.isoformat(), "qty": quantity, "age_days": days_old}
            if days_old >= 14:
                rec["action"] = "return_to_stock"
                rev.append(rec)
                units = units + quantity
            elif days_old >= 10:
                rec["action"] = "review_10d"
                soon.append(rec)
        rev.sort(key=lambda x: x["rx_id"])
        soon.sort(key=lambda x: x["rx_id"])
        return {"task_id": tid, "status": "valid", "as_of": day.isoformat(), "mandatory_reversals": rev, "due_soon": soon, "restock_units": units, "mandatory_count": len(rev), "due_soon_count": len(soon)}

    def fn_check_jwks(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("client_id", "as_of", "keys")
        missing = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        cid = u.str_id(d.get("client_id"))
        if cid is None:
            return u.inv(tid, "bad_client_id")
        day = u.parse_date(d.get("as_of"))
        if day is None:
            return u.inv(tid, "bad_as_of")
        keys = d.get("keys")
        if not isinstance(keys, list) or len(keys) == 0:
            return u.inv(tid, "bad_keys")
        kid_seen = set()
        good_kids = set()
        good_algs = set()
        for key in keys:
            if not isinstance(key, dict):
                return u.inv(tid, "bad_key_row")
            kid = u.str_id(key.get("kid"))
            if kid is None:
                return u.inv(tid, "bad_kid")
            if kid in kid_seen:
                return u.inv(tid, "duplicate_kid")
            kid_seen.add(kid)
            kty = key.get("kty")
            if not (kty == "RSA" or kty == "EC"):
                return u.inv(tid, "bad_kty")
            alg = key.get("alg")
            if not (alg == "RS384" or alg == "ES384"):
                return u.inv(tid, "bad_alg")
            if kty == "RSA":
                if alg != "RS384":
                    return u.inv(tid, "alg_kty_mismatch")
            else:
                if alg != "ES384":
                    return u.inv(tid, "alg_kty_mismatch")
            if key.get("use") != "sig":
                return u.inv(tid, "bad_use")
            nb = u.parse_date(key.get("nb"))
            na = u.parse_date(key.get("na"))
            if nb is None or na is None or nb > na:
                return u.inv(tid, "bad_cert_dates")
            if day < nb or day > na:
                return u.inv(tid, "cert_date_invalid")
            priv = key.get("priv")
            if not isinstance(priv, bool):
                return u.inv(tid, "bad_priv")
            if priv:
                return u.inv(tid, "private_key_leak")
            for secret in ("d", "p", "q", "dp", "dq", "qi"):
                if secret in key:
                    return u.inv(tid, "private_key_leak")
            good_kids.add(kid)
            good_algs.add(alg)
        return {"task_id": tid, "status": "valid", "client_id": cid, "as_of": day.isoformat(), "key_count": len(keys), "kids": sorted(good_kids), "algs": sorted(good_algs)}

    def fn_check_fpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("household_size", "annual_income_cents", "standard_fee_cents", "nominal_cents")
        missing = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        hh = u.int_in(d.get("household_size"), 1, 20)
        if hh is None:
            return u.inv(tid, "bad_household_size")
        income = u.int_in(d.get("annual_income_cents"), 0, 1000000000000)
        if income is None:
            return u.inv(tid, "bad_income")
        std = u.int_in(d.get("standard_fee_cents"), 1, 1000000000)
        if std is None:
            return u.inv(tid, "bad_standard_fee")
        nom = u.int_in(d.get("nominal_cents"), 0, 1000000000)
        if nom is None or nom > std:
            return u.inv(tid, "bad_nominal_fee")
        line = 1565000 + (hh - 1) * 550000
        pct = u.div_he(income * 10000, line)
        if pct <= 10000:
            label = "nominal"
            pay = nom
        elif pct <= 15000:
            label = "discount_75"
            pay = u.div_he(std * 2500, 10000)
        elif pct <= 20000:
            label = "discount_50"
            pay = u.div_he(std * 5000, 10000)
        else:
            label = "full"
            pay = std
        return {"task_id": tid, "status": "valid", "fpl_cents": line, "fpl_pct_bps": pct, "tier": label, "standard_fee_cents": std, "charge_cents": pay, "discount_cents": std - pay}

    def fn_check_snf3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("admit_date", "discharge_date", "snf_admit_date", "observation_midnights")
        missing = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        a = u.parse_date(d.get("admit_date"))
        b = u.parse_date(d.get("discharge_date"))
        c = u.parse_date(d.get("snf_admit_date"))
        if a is None or b is None or c is None:
            return u.inv(tid, "bad_date")
        obs = u.int_in(d.get("observation_midnights"), 0, 1000)
        if obs is None:
            return u.inv(tid, "bad_observation")
        if a > b or c < b:
            return u.inv(tid, "bad_date_order")
        total_mid = (b - a).days
        if obs > total_mid:
            return u.inv(tid, "bad_observation")
        qual = total_mid - obs
        gap_days = (c - b).days
        fails = []
        if qual < 3:
            fails.append("lt_3_midnights")
        if gap_days > 30:
            fails.append("snf_gap_gt_30")
        good = qual >= 3 and gap_days <= 30
        return {"task_id": tid, "status": "valid", "inpatient_midnights": total_mid, "qualifying_midnights": qual, "snf_gap_days": gap_days, "qualifies": good, "outcome": "eligible" if good else "not_eligible", "reasons": fails}

    def fn_check_snf100(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("prior_days", "new_days", "daily_coinsurance_cents")
        missing = []
        for k in req:
            if k not in d or d[k] is None or d[k] == "":
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        prior = u.int_in(d.get("prior_days"), 0, 10000)
        if prior is None:
            return u.inv(tid, "bad_prior_days")
        added = u.int_in(d.get("new_days"), 1, 1000)
        if added is None:
            return u.inv(tid, "bad_new_days")
        rate = u.int_in(d.get("daily_coinsurance_cents"), 0, 1000000)
        if rate is None:
            return u.inv(tid, "bad_coinsurance")
        first = prior + 1
        if first < 21:
            first = 21
        last = prior + added
        if last > 100:
            last = 100
        copays = last - first + 1 if last >= first else 0
        cumulative = prior + added
        over = cumulative - 100 if cumulative > 100 else 0
        flag = cumulative > 100
        return {"task_id": tid, "status": "valid", "prior_days": prior, "new_days": added, "total_days": cumulative, "copay_days": copays, "total_coinsurance_cents": copays * rate, "exhausted_days": over, "exhausted": flag, "outcome": "exhausted" if flag else "within_benefit"}

    CHECK_FNS = {
        "med-rx-will-call-bin-14day-return": fn_check_willcall,
        "med-saml-smart-client-jwks-lint": fn_check_jwks,
        "med-sliding-fee-fpl-calc": fn_check_fpl,
        "med-snf-3day-qualifying-stay-check": fn_check_snf3,
        "med-snf-part-a-exhaust-benefit-calc": fn_check_snf100,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_consent(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = ("visit_date", "patient_state", "clinician_license_state", "license_status", "license_expiry", "consent_date", "imlc_compact")
        missing = []
        for f in need:
            if f not in d or d[f] is None:
                missing.append(f)
        if missing:
            return u.need(tid, sorted(missing))
        visit = u.parse_date(d["visit_date"])
        if visit is None:
            return u.inv(tid, "bad_visit_date")
        p_state = u.str_id(d["patient_state"], 2)
        if p_state is None or len(p_state) != 2 or any(ch < "A" or ch > "Z" for ch in p_state):
            return u.inv(tid, "bad_patient_state")
        c_state = u.str_id(d["clinician_license_state"], 2)
        if c_state is None or len(c_state) != 2 or any(ch < "A" or ch > "Z" for ch in c_state):
            return u.inv(tid, "bad_clinician_license_state")
        st = u.str_id(d["license_status"], 20)
        if st != "active" and st != "inactive":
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
        lic_ok = st == "active" and visit <= exp
        age = (visit - con).days
        con_ok = 0 <= age <= 365
        state_ok = st == "active" and (p_state == c_state or comp is True)
        return {"task_id": tid, "status": "valid", "license_valid": lic_ok, "consent_valid": con_ok, "state_authorized": state_ok, "allowed": lic_ok and con_ok and state_ok, "consent_age_days": age, "license_days_left": (exp - visit).days}

    def fn_check_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("service_mode", "pos", "modifier", "payer")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, sorted(missing))
        mode = u.str_id(d["service_mode"], 20)
        if mode != "audio_video" and mode != "audio_only":
            return u.inv(tid, "bad_service_mode")
        pos = u.str_id(d["pos"], 2)
        if pos != "02" and pos != "10":
            return u.inv(tid, "bad_pos")
        mod = u.str_id(d["modifier"], 4)
        if mod not in ("95", "GT", "FQ", "FR", "93"):
            return u.inv(tid, "bad_modifier")
        payer = u.str_id(d["payer"], 20)
        table = {
            "medicare": (("02", "10"), "95", "93", True),
            "medicaid": (("02", "10"), "95", "93", True),
            "va": (("02", "10"), "95", "93", True),
            "commercial": (("02",), "GT", "FQ", False),
        }
        if payer not in table:
            return u.inv(tid, "bad_payer")
        allowed_pos, av, ao, ao_ok = table[payer]
        if mode == "audio_video":
            expected = av
            eligible = True
        else:
            expected = ao
            eligible = ao_ok
        pos_allowed = pos in allowed_pos
        mod_ok = mod == expected
        return {"task_id": tid, "status": "valid", "mode_eligible": eligible, "pos_allowed": pos_allowed, "modifier_valid": mod_ok, "accepted": eligible and pos_allowed and mod_ok, "expected_modifier": expected}

    def fn_check_8min(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("timed_entries", "untimed_units")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, sorted(missing))
        entries = d["timed_entries"]
        if not isinstance(entries, list) or len(entries) > 20:
            return u.inv(tid, "bad_timed_entries")
        mod_min = {}
        total = 0
        for item in entries:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_timed_entry")
            if "modality" not in item or "minutes" not in item:
                return u.inv(tid, "bad_timed_entry")
            mod = u.str_id(item["modality"], 8)
            if mod != "pt" and mod != "ot" and mod != "slp":
                return u.inv(tid, "bad_modality")
            mins = u.int_in(item["minutes"], 0, 1000)
            if mins is None:
                return u.inv(tid, "bad_minutes")
            mod_min[mod] = mod_min.get(mod, 0) + mins
            total = total + mins
        untimed = u.int_in(d["untimed_units"], 0, 1000)
        if untimed is None:
            return u.inv(tid, "bad_untimed_units")
        timed_units = 0 if total < 8 else (total - 8) // 15 + 1
        mods = sorted(mod_min)
        alloc = {}
        for m in mods:
            alloc[m] = 0
        if total > 0 and timed_units > 0:
            rems = {}
            assigned = 0
            for m in mods:
                nu = timed_units * mod_min[m]
                b = nu // total
                r = nu % total
                alloc[m] = b
                rems[m] = r
                assigned += b
            extra = timed_units - assigned
            rank = sorted(mods, key=lambda m: (-rems[m], m))
            i = 0
            while i < extra:
                alloc[rank[i]] += 1
                i += 1
        allocations = []
        for m in mods:
            allocations.append({"modality": m, "units": alloc[m]})
        return {"task_id": tid, "status": "valid", "total_timed_minutes": total, "timed_units": timed_units, "untimed_units": untimed, "total_units": timed_units + untimed, "allocations": allocations}

    def fn_check_mppr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("items",)
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, sorted(missing))
        items = d["items"]
        if not isinstance(items, list) or len(items) < 1 or len(items) > 20:
            return u.inv(tid, "bad_items")
        expanded = []
        work_sum = 0
        mp_sum = 0
        pe_billed = 0
        pos = 0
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
            if len(expanded) + n > 500:
                return u.inv(tid, "too_many_units")
            work_sum = work_sum + work * n
            mp_sum = mp_sum + mp * n
            pe_billed = pe_billed + pe * n
            c = 0
            while c < n:
                expanded.append((pe, cpt, pos))
                pos += 1
                c += 1
        expanded.sort(key=lambda t: (-t[0], t[1], t[2]))
        total_units = len(expanded)
        allowed_pe = 0
        if total_units > 0:
            allowed_pe = expanded[0][0]
            for j in range(1, total_units):
                allowed_pe = allowed_pe + u.div_he(expanded[j][0], 2)
        return {"task_id": tid, "status": "valid", "total_units": total_units, "full_pe_units": 1 if total_units > 0 else 0, "reduced_pe_units": total_units - 1 if total_units > 0 else 0, "work_cents": work_sum, "mp_cents": mp_sum, "pe_billed_cents": pe_billed, "pe_allowed_cents": allowed_pe, "allowed_cents": work_sum + mp_sum + allowed_pe, "mppr_applied": total_units > 1}

    def fn_check_filing(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("dos", "discharge_date", "basis", "payer", "as_of")
        missing = [f for f in req if f not in d or d[f] is None]
        if missing:
            return u.need(tid, sorted(missing))
        dos = u.parse_date(d["dos"])
        if dos is None:
            return u.inv(tid, "bad_dos")
        discharge = u.parse_date(d["discharge_date"])
        if discharge is None:
            return u.inv(tid, "bad_discharge_date")
        basis = u.str_id(d["basis"], 12)
        if basis != "dos" and basis != "discharge":
            return u.inv(tid, "bad_basis")
        payer = u.str_id(d["payer"], 20)
        if payer == "medicare":
            limit = 365
            mode = "calendar"
        elif payer == "medicaid":
            limit = 95
            mode = "calendar"
        elif payer == "commercial":
            limit = 180
            mode = "calendar"
        elif payer == "va":
            limit = 30
            mode = "business"
        else:
            return u.inv(tid, "bad_payer")
        as_of = u.parse_date(d["as_of"])
        if as_of is None:
            return u.inv(tid, "bad_as_of")
        if discharge < dos:
            return u.inv(tid, "discharge_before_dos")
        anchor = dos if basis == "dos" else discharge
        if mode == "business":
            cur = anchor
            left = limit
            while left > 0:
                cur = cur + timedelta(days=1)
                if cur.weekday() < 5:
                    left = left - 1
            deadline = cur
        else:
            deadline = anchor + timedelta(days=limit)
        remaining = (deadline - as_of).days
        return {"task_id": tid, "status": "valid", "anchor_date": anchor.isoformat(), "deadline": deadline.isoformat(), "remaining_days": remaining, "overdue": remaining < 0, "basis": basis, "payer": payer, "limit_days": limit, "day_mode": mode}

    CHECK_FNS = {
        "med-telehealth-consent-state-lic-gate": fn_check_consent,
        "med-telehealth-pos-mod-matrix": fn_check_matrix,
        "med-therapy-8min-rule-unit-calc": fn_check_8min,
        "med-therapy-mppr-50pct-pe-calc": fn_check_mppr,
        "med-timely-filing-deadline-audit": fn_check_filing,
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
        if "handler" in out and "input" in out:
            return ["FIX: renderer rejected envelope. Set handler to the exact top-level key in the user JSON and copy the user input object unchanged into input."]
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
