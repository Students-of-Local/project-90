#!/usr/bin/env python3
"""Clean-room independent verifier for bates-stamp-index-plan."""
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
  "bates-stamp-index-plan": "bates-stamp-index-plan",
  "contract-crossref-audit": "contract-crossref-audit",
  "contract-defined-terms-lint": "contract-defined-terms-lint",
  "court-docket-deadlines": "court-docket-deadlines",
  "lease-key-dates": "lease-key-dates",
  "leg-ai-authorship-human-log": "leg-ai-authorship-human-log",
  "leg-deed-metes-bounds-closure": "leg-deed-metes-bounds-closure",
  "leg-defined-term-glossary-sort": "leg-defined-term-glossary-sort",
  "leg-lia-three-part-test-audit": "leg-lia-three-part-test-audit",
  "leg-liability-cap-deviation": "leg-liability-cap-deviation",
  "leg-license-metric-normalize": "leg-license-metric-normalize",
  "leg-liquidated-damages-calc": "leg-liquidated-damages-calc",
  "leg-mechanics-lien-notice-ics": "leg-mechanics-lien-notice-ics",
  "leg-media-sync-license-matrix": "leg-media-sync-license-matrix",
  "leg-mfn-price-protect-extract": "leg-mfn-price-protect-extract",
  "leg-mhmda-health-auth-check": "leg-mhmda-health-auth-check",
  "leg-nonsolicit-scope-extract": "leg-nonsolicit-scope-extract",
  "leg-novation-assignment-audit": "leg-novation-assignment-audit",
  "leg-ocg-billing-guidelines-qa": "leg-ocg-billing-guidelines-qa",
  "leg-subcontracting-flowdown": "leg-subcontracting-flowdown"
}
REQ_FIELDS = {
  "bates-stamp-index-plan": [
    "start_no",
    "docs_n",
    "pages_n",
    "gaps_n"
  ],
  "contract-crossref-audit": [
    "refs_n",
    "res_ok",
    "exh_n",
    "exh_ok"
  ],
  "contract-defined-terms-lint": [
    "terms_n",
    "undef_n",
    "unused",
    "dups_n"
  ],
  "court-docket-deadlines": [
    "trigger_date",
    "rules_spec",
    "holidays"
  ],
  "lease-key-dates": [
    "rent_usd",
    "term_mo",
    "dep_usd",
    "not_d"
  ],
  "leg-ai-authorship-human-log": [
    "tot_ed",
    "hum_ed",
    "prompts",
    "min_bps"
  ],
  "leg-deed-metes-bounds-closure": [
    "perim_ft",
    "err_x",
    "err_y",
    "tol_in"
  ],
  "leg-defined-term-glossary-sort": [
    "terms_n",
    "sorted_n",
    "sec_ref",
    "miss_sec"
  ],
  "leg-lia-three-part-test-audit": [
    "purp_pt",
    "necs_pt",
    "bal_pt",
    "min_tot"
  ],
  "leg-liability-cap-deviation": [
    "req_k",
    "flr_k",
    "acv_k",
    "esc_k"
  ],
  "leg-license-metric-normalize": [
    "seats",
    "cores",
    "ratio_x",
    "cap_u"
  ],
  "leg-liquidated-damages-calc": [
    "late_d",
    "grace_d",
    "day_usd",
    "cap_usd"
  ],
  "leg-mechanics-lien-notice-ics": [
    "project_spec",
    "holidays"
  ],
  "leg-media-sync-license-matrix": [
    "terr_n",
    "term_yr",
    "tracks",
    "fee_tr"
  ],
  "leg-mfn-price-protect-extract": [
    "cust_p",
    "peer_p",
    "units",
    "look_d"
  ],
  "leg-mhmda-health-auth-check": [
    "flows_n",
    "auth_ok",
    "not_ok",
    "geof_n"
  ],
  "leg-nonsolicit-scope-extract": [
    "dur_mo",
    "max_mo",
    "carve_n",
    "geo_mi"
  ],
  "leg-novation-assignment-audit": [
    "ptys_n",
    "signed",
    "rel_ok",
    "obl_k"
  ],
  "leg-ocg-billing-guidelines-qa": [
    "tot_usd",
    "dis_usd",
    "lines_n",
    "blk_n"
  ],
  "leg-subcontracting-flowdown": [
    "subs_n",
    "cons_n",
    "flw_ok",
    "liab_n"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "bates-stamp-index-plan": [
    "docs_n",
    "gaps_n",
    "pages_n",
    "start_no"
  ],
  "contract-crossref-audit": [
    "exh_n",
    "exh_ok",
    "refs_n",
    "res_ok"
  ],
  "contract-defined-terms-lint": [
    "dups_n",
    "terms_n",
    "undef_n",
    "unused"
  ],
  "court-docket-deadlines": [
    "holidays",
    "rules_spec",
    "trigger_date"
  ],
  "lease-key-dates": [
    "dep_usd",
    "not_d",
    "rent_usd",
    "term_mo"
  ],
  "leg-ai-authorship-human-log": [
    "hum_ed",
    "min_bps",
    "prompts",
    "tot_ed"
  ],
  "leg-deed-metes-bounds-closure": [
    "err_x",
    "err_y",
    "perim_ft",
    "tol_in"
  ],
  "leg-defined-term-glossary-sort": [
    "miss_sec",
    "sec_ref",
    "sorted_n",
    "terms_n"
  ],
  "leg-lia-three-part-test-audit": [
    "bal_pt",
    "min_tot",
    "necs_pt",
    "purp_pt"
  ],
  "leg-liability-cap-deviation": [
    "acv_k",
    "esc_k",
    "flr_k",
    "req_k"
  ],
  "leg-license-metric-normalize": [
    "cap_u",
    "cores",
    "ratio_x",
    "seats"
  ],
  "leg-liquidated-damages-calc": [
    "cap_usd",
    "day_usd",
    "grace_d",
    "late_d"
  ],
  "leg-mechanics-lien-notice-ics": [
    "holidays",
    "project_spec"
  ],
  "leg-media-sync-license-matrix": [
    "fee_tr",
    "term_yr",
    "terr_n",
    "tracks"
  ],
  "leg-mfn-price-protect-extract": [
    "cust_p",
    "look_d",
    "peer_p",
    "units"
  ],
  "leg-mhmda-health-auth-check": [
    "auth_ok",
    "flows_n",
    "geof_n",
    "not_ok"
  ],
  "leg-nonsolicit-scope-extract": [
    "carve_n",
    "dur_mo",
    "geo_mi",
    "max_mo"
  ],
  "leg-novation-assignment-audit": [
    "obl_k",
    "ptys_n",
    "rel_ok",
    "signed"
  ],
  "leg-ocg-billing-guidelines-qa": [
    "blk_n",
    "dis_usd",
    "lines_n",
    "tot_usd"
  ],
  "leg-subcontracting-flowdown": [
    "cons_n",
    "flw_ok",
    "liab_n",
    "subs_n"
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
        "bat_idx": "bates-stamp-index-plan",
        "ctr_xrf": "contract-crossref-audit",
        "def_trm": "contract-defined-terms-lint",
        "frcp_dl": "court-docket-deadlines",
        "lse_dat": "lease-key-dates",
    }

    def fn_check_btx(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["start_no"], 1, 1000000)
        d0 = u.int_in(d["docs_n"], 1, 10000)
        p = u.int_in(d["pages_n"], 1, 1000000)
        g = u.int_in(d["gaps_n"], 0, 5000)
        if any(v is None for v in (s, d0, p, g)):
            return u.inv(tid, "bad_input")
        last = p + s - 1
        mean = rhe(p, d0)
        res = {"task_id": tid, "status": "valid"}
        res["end_no"] = last
        res["avg_pg"] = mean
        res["gap_free"] = not (g > 0)
        return res

    def fn_check_xrf(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["refs_n"], 1, 10000)
        o = u.int_in(d["res_ok"], 0, 10000)
        e = u.int_in(d["exh_n"], 0, 500)
        k = u.int_in(d["exh_ok"], 0, 500)
        if any(v is None for v in (r, o, e, k)) or o > r or k > e:
            return u.inv(tid, "bad_input")
        miss_x = (r - o) + (e - k)
        rate = rhe(10000 * o, r)
        out = {"task_id": tid, "status": "valid"}
        out["broken_n"] = miss_x
        out["ref_bps"] = rate
        out["xref_ok"] = (o == r) and (k == e)
        return out

    def fn_check_dtr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["terms_n"], 1, 5000)
        u0 = u.int_in(d["undef_n"], 0, 5000)
        w = u.int_in(d["unused"], 0, 5000)
        d0 = u.int_in(d["dups_n"], 0, 500)
        if any(v is None for v in (t, u0, w, d0)) or w > t:
            return u.inv(tid, "bad_input")
        errs = d0 + w + u0
        rate = rhe(10000 * (t - w), t)
        res = {"task_id": tid, "status": "valid"}
        res["issues_n"] = errs
        res["used_bps"] = rate
        res["lint_ok"] = not (errs > 0)
        return res

    def fn_check_dkt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t_dt = u.parse_date(d["trigger_date"])
        if t_dt is None:
            return u.inv(tid, "bad_input")
        def _chk_s(val):
            if type(val) is not str or not val.isascii() or "\n" in val or "\r" in val:
                return None
            t = val.strip()
            if len(t) < 1 or len(t) > 2000:
                return None
            for ch in t:
                if ord(ch) < 32 or ord(ch) == 127:
                    return None
            return t
        r_str = _chk_s(d["rules_spec"])
        h_str = _chk_s(d["holidays"])
        if r_str is None or h_str is None:
            return u.inv(tid, "bad_input")
        hols = set()
        if h_str != "none":
            for piece in h_str.split("|"):
                d_obj = u.parse_date(piece.strip())
                if d_obj is None:
                    return u.inv(tid, "bad_input")
                hols.add(d_obj.toordinal())
        out_rows = []
        codes = set()
        rolled = 0
        for item in r_str.split(";"):
            line = item.strip()
            if not line:
                return u.inv(tid, "bad_input")
            flds = line.split("|")
            if len(flds) != 3:
                return u.inv(tid, "bad_input")
            code, d_off, d_mail = flds[0].strip(), flds[1].strip(), flds[2].strip()
            if not code or len(code) > 32 or code in codes:
                return u.inv(tid, "bad_input")
            if any(not (ch.isalnum() or ch in "_.-") for ch in code):
                return u.inv(tid, "bad_input")
            if not (u.digits(d_off) and u.digits(d_mail)):
                return u.inv(tid, "bad_input")
            n_off, n_mail = int(d_off), int(d_mail)
            if n_off < 1 or n_off > 365 or n_mail < 0 or n_mail > 15:
                return u.inv(tid, "bad_input")
            codes.add(code)
            raw_d = t_dt.toordinal() + n_off + n_mail
            fin_d = raw_d
            while True:
                cand = type(t_dt).fromordinal(fin_d)
                if cand.weekday() in (5, 6) or fin_d in hols:
                    fin_d += 1
                else:
                    break
            if fin_d > raw_d:
                rolled += 1
            out_rows.append((fin_d, code, type(t_dt).fromordinal(fin_d).isoformat()))
        if len(out_rows) < 1 or len(out_rows) > 20:
            return u.inv(tid, "bad_input")
        out_rows.sort(key=lambda x: (x[0], x[1]))
        ics = ["BEGIN:VCALENDAR", "VERSION:2.0"]
        for _, code, iso in out_rows:
            ics.append(f"VEVENT/{code}/{iso[0:4]}{iso[5:7]}{iso[8:10]}")
        ics.append("END:VCALENDAR")
        return {
            "task_id": tid,
            "status": "valid",
            "event_count": len(out_rows),
            "adjusted_cnt": rolled,
            "next_due": out_rows[0][2],
            "ics_pack": ";".join(ics),
        }

    def fn_check_lsd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rent_usd"], 100, 100000)
        t = u.int_in(d["term_mo"], 1, 120)
        d0 = u.int_in(d["dep_usd"], 0, 200000)
        n = u.int_in(d["not_d"], 10, 180)
        if any(v is None for v in (r, t, d0, n)):
            return u.inv(tid, "bad_input")
        gross = t * r
        lim = 2 * r
        res = {"task_id": tid, "status": "valid"}
        res["term_usd"] = gross
        res["dep_cap"] = lim
        res["dep_ok"] = not (d0 > lim)
        return res

    CHECK_FNS = {
        "bates-stamp-index-plan": fn_check_btx,
        "contract-crossref-audit": fn_check_xrf,
        "contract-defined-terms-lint": fn_check_dtr,
        "court-docket-deadlines": fn_check_dkt,
        "lease-key-dates": fn_check_lsd,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "ai_auth": "leg-ai-authorship-human-log",
        "met_cls": "leg-deed-metes-bounds-closure",
        "gls_srt": "leg-defined-term-glossary-sort",
        "lia_tst": "leg-lia-three-part-test-audit",
        "cap_dev": "leg-liability-cap-deviation",
    }

    def fn_check_aia(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tot_ed"], 1, 10000)
        h = u.int_in(d["hum_ed"], 0, 10000)
        p = u.int_in(d["prompts"], 0, 5000)
        m = u.int_in(d["min_bps"], 1000, 9000)
        if any(v is None for v in (t, h, p, m)) or h > t:
            return u.inv(tid, "bad_input")
        rate = rhe(10000 * h, t)
        gen = t - h
        res = {"task_id": tid, "status": "valid"}
        res["hum_bps"] = rate
        res["ai_ed"] = gen
        res["hum_dom"] = not (rate < m)
        return res

    def fn_check_mtb(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["perim_ft"], 10, 1000000)
        x = u.int_in(d["err_x"], 0, 10000)
        y = u.int_in(d["err_y"], 0, 10000)
        t = u.int_in(d["tol_in"], 1, 5000)
        if any(v is None for v in (p, x, y, t)):
            return u.inv(tid, "bad_input")
        tot = y + x
        prec = 999999 if tot == 0 else rhe(12 * p, tot)
        out = {"task_id": tid, "status": "valid"}
        out["mis_in"] = tot
        out["cls_rat"] = prec
        out["closed"] = not (tot > t)
        return out

    def fn_check_gls(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["terms_n"], 1, 5000)
        s = u.int_in(d["sorted_n"], 0, 5000)
        r = u.int_in(d["sec_ref"], 0, 5000)
        m = u.int_in(d["miss_sec"], 0, 5000)
        if any(v is None for v in (t, s, r, m)) or s > t or r > t:
            return u.inv(tid, "bad_input")
        gap = t - s
        rate = rhe(10000 * r, t)
        res = {"task_id": tid, "status": "valid"}
        res["unsorted"] = gap
        res["ref_bps"] = rate
        res["gloss_ok"] = (s == t) and (m == 0)
        return res

    def fn_check_lia(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["purp_pt"], 0, 100)
        n = u.int_in(d["necs_pt"], 0, 100)
        b = u.int_in(d["bal_pt"], 0, 100)
        m = u.int_in(d["min_tot"], 50, 300)
        if any(v is None for v in (p, n, b, m)):
            return u.inv(tid, "bad_input")
        sm = b + n + p
        mean = rhe(sm, 3)
        out = {"task_id": tid, "status": "valid"}
        out["tot_pts"] = sm
        out["avg_pts"] = mean
        out["lia_pass"] = (sm >= m) and (p >= 50) and (n >= 50) and (b >= 50)
        return out

    def fn_check_cpd(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_k"], 1, 10000000)
        f = u.int_in(d["flr_k"], 1, 10000000)
        a = u.int_in(d["acv_k"], 1, 10000000)
        e = u.int_in(d["esc_k"], 1, 10000000)
        if any(v is None for v in (r, f, a, e)):
            return u.inv(tid, "bad_input")
        short = f - r if f > r else 0
        mult = rhe(10000 * r, a)
        res = {"task_id": tid, "status": "valid"}
        res["gap_k"] = short
        res["acv_bps"] = mult
        res["needs_esc"] = (short > 0) and (short >= e)
        return res

    CHECK_FNS = {
        "leg-ai-authorship-human-log": fn_check_aia,
        "leg-deed-metes-bounds-closure": fn_check_mtb,
        "leg-defined-term-glossary-sort": fn_check_gls,
        "leg-lia-three-part-test-audit": fn_check_lia,
        "leg-liability-cap-deviation": fn_check_cpd,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "lic_met": "leg-license-metric-normalize",
        "liq_dmg": "leg-liquidated-damages-calc",
        "mch_lin": "leg-mechanics-lien-notice-ics",
        "med_syn": "leg-media-sync-license-matrix",
        "mfn_prc": "leg-mfn-price-protect-extract",
    }

    def fn_check_lmc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["seats"], 1, 100000)
        c = u.int_in(d["cores"], 1, 100000)
        r = u.int_in(d["ratio_x"], 1, 64)
        k = u.int_in(d["cap_u"], 1, 1000000)
        if any(v is None for v in (s, c, r, k)):
            return u.inv(tid, "bad_input")
        tot = r * c + s
        ex = tot - k if tot > k else 0
        res = {"task_id": tid, "status": "valid"}
        res["norm_u"] = tot
        res["over_u"] = ex
        res["in_cap"] = tot <= k
        return res

    def fn_check_ldm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["late_d"], 0, 1000)
        g = u.int_in(d["grace_d"], 0, 180)
        d0 = u.int_in(d["day_usd"], 10, 500000)
        c = u.int_in(d["cap_usd"], 100, 10000000)
        if any(v is None for v in (l, g, d0, c)):
            return u.inv(tid, "bad_input")
        bill_d = l - g if l > g else 0
        gross = d0 * bill_d
        due = gross if gross <= c else c
        out = {"task_id": tid, "status": "valid"}
        out["chg_days"] = bill_d
        out["dmg_usd"] = due
        out["capped"] = gross > c
        return out

    def fn_check_mln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        def _clean_s(x):
            if type(x) is not str or not x.isascii() or "\n" in x or "\r" in x:
                return None
            s = x.strip()
            if len(s) < 1 or len(s) > 2000:
                return None
            for c in s:
                if ord(c) < 32 or ord(c) == 127:
                    return None
            return s
        p_raw_s = _clean_s(d["project_spec"])
        h_raw_s = _clean_s(d["holidays"])
        if p_raw_s is None or h_raw_s is None:
            return u.inv(tid, "bad_input")
        hols = set()
        if h_raw_s != "none":
            for item in h_raw_s.split("|"):
                hd = u.parse_date(item.strip())
                if hd is None:
                    return u.inv(tid, "bad_input")
                hols.add(hd.toordinal())
        cfg = {}
        for part in p_raw_s.split(";"):
            bit = part.strip()
            if not bit or "=" not in bit:
                return u.inv(tid, "bad_input")
            k, val = bit.split("=", 1)
            k, val = k.strip(), val.strip()
            if not k or not val or k in cfg:
                return u.inv(tid, "bad_input")
            cfg[k] = val
        if set(cfg) != {"project", "first_furnish", "completion", "prelim_days", "lien_days"}:
            return u.inv(tid, "bad_input")
        pid = cfg["project"]
        if len(pid) > 40 or any(not (c.isalnum() or c in "-_") for c in pid):
            return u.inv(tid, "bad_input")
        d_ff = u.parse_date(cfg["first_furnish"])
        d_cp = u.parse_date(cfg["completion"])
        if d_ff is None or d_cp is None or d_cp < d_ff:
            return u.inv(tid, "bad_input")
        if not (u.digits(cfg["prelim_days"]) and u.digits(cfg["lien_days"])):
            return u.inv(tid, "bad_input")
        pr_d, ln_d = int(cfg["prelim_days"]), int(cfg["lien_days"])
        if pr_d < 10 or pr_d > 120 or ln_d < 30 or ln_d > 365:
            return u.inv(tid, "bad_input")
        def _roll(start_ord, dt_cls):
            cur = start_ord
            while dt_cls.fromordinal(cur).weekday() in (5, 6) or cur in hols:
                cur += 1
            return cur, (1 if cur > start_ord else 0)
        pr_ord, a1 = _roll(d_ff.toordinal() + pr_d, type(d_ff))
        ln_ord, a2 = _roll(d_cp.toordinal() + ln_d, type(d_cp))
        pr_iso = type(d_ff).fromordinal(pr_ord).isoformat()
        ln_iso = type(d_cp).fromordinal(ln_ord).isoformat()
        p_ymd = pr_iso[0:4] + pr_iso[5:7] + pr_iso[8:10]
        l_ymd = ln_iso[0:4] + ln_iso[5:7] + ln_iso[8:10]
        return {
            "task_id": tid,
            "status": "valid",
            "prelim_due": pr_iso,
            "lien_due": ln_iso,
            "adjusted_cnt": a1 + a2,
            "ics_pack": f"BEGIN:VCALENDAR;VERSION:2.0;VEVENT/{pid}-PRELIM/{p_ymd};VEVENT/{pid}-LIEN/{l_ymd};END:VCALENDAR",
        }

    def fn_check_msy(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["terr_n"], 1, 250)
        y = u.int_in(d["term_yr"], 1, 50)
        k = u.int_in(d["tracks"], 1, 500)
        f = u.int_in(d["fee_tr"], 50, 100000)
        if any(v is None for v in (t, y, k, f)):
            return u.inv(tid, "bad_input")
        amt = f * k
        ann = rhe(amt, y)
        out = {"task_id": tid, "status": "valid"}
        out["total_usd"] = amt
        out["yr_usd"] = ann
        out["worldwide"] = not (t < 190)
        return out

    def fn_check_mfn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cust_p"], 10, 1000000)
        p = u.int_in(d["peer_p"], 10, 1000000)
        u0 = u.int_in(d["units"], 1, 100000)
        l = u.int_in(d["look_d"], 30, 730)
        if any(v is None for v in (c, p, u0, l)):
            return u.inv(tid, "bad_input")
        diff = c - p if c > p else 0
        cred = u0 * diff
        res = {"task_id": tid, "status": "valid"}
        res["unit_gap"] = diff
        res["reb_usd"] = cred
        res["mfn_trig"] = c > p
        return res

    CHECK_FNS = {
        "leg-license-metric-normalize": fn_check_lmc,
        "leg-liquidated-damages-calc": fn_check_ldm,
        "leg-mechanics-lien-notice-ics": fn_check_mln,
        "leg-media-sync-license-matrix": fn_check_msy,
        "leg-mfn-price-protect-extract": fn_check_mfn,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "mhm_chk": "leg-mhmda-health-auth-check",
        "non_sol": "leg-nonsolicit-scope-extract",
        "nov_asg": "leg-novation-assignment-audit",
        "ocg_bil": "leg-ocg-billing-guidelines-qa",
        "sub_flw": "leg-subcontracting-flowdown",
    }

    def fn_check_mhm(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["flows_n"], 1, 500)
        a = u.int_in(d["auth_ok"], 0, 500)
        n = u.int_in(d["not_ok"], 0, 500)
        g = u.int_in(d["geof_n"], 0, 500)
        if any(v is None for v in (f, a, n, g)) or a > f or n > f:
            return u.inv(tid, "bad_input")
        gap = f - a
        rate = rhe(10000 * a, f)
        res = {"task_id": tid, "status": "valid"}
        res["miss_auth"] = gap
        res["auth_bps"] = rate
        res["mhmda_ok"] = (a == f) and (n == f) and (g == 0)
        return res

    def fn_check_nsl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        d0 = u.int_in(d["dur_mo"], 1, 120)
        m = u.int_in(d["max_mo"], 6, 60)
        c = u.int_in(d["carve_n"], 0, 50)
        g = u.int_in(d["geo_mi"], 1, 5000)
        if any(v is None for v in (d0, m, c, g)):
            return u.inv(tid, "bad_input")
        ex = d0 - m if d0 > m else 0
        out = {"task_id": tid, "status": "valid"}
        out["over_mo"] = ex
        out["has_crv"] = c > 0
        out["scope_ok"] = (d0 <= m) and (c > 0)
        return out

    def fn_check_nov(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["ptys_n"], 2, 20)
        s = u.int_in(d["signed"], 0, 20)
        r = u.int_in(d["rel_ok"], 0, 20)
        o = u.int_in(d["obl_k"], 1, 10000000)
        if any(v is None for v in (p, s, r, o)) or s > p:
            return u.inv(tid, "bad_input")
        lack = p - s
        rate = rhe(10000 * s, p)
        res = {"task_id": tid, "status": "valid"}
        res["miss_sig"] = lack
        res["sig_bps"] = rate
        res["nov_ok"] = (s == p) and (r > 0)
        return res

    def fn_check_ocg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tot_usd"], 100, 10000000)
        d0 = u.int_in(d["dis_usd"], 0, 10000000)
        l = u.int_in(d["lines_n"], 1, 50000)
        b = u.int_in(d["blk_n"], 0, 50000)
        if any(v is None for v in (t, d0, l, b)) or d0 > t or b > l:
            return u.inv(tid, "bad_input")
        pay = t - d0
        rate = rhe(10000 * d0, t)
        out = {"task_id": tid, "status": "valid"}
        out["net_usd"] = pay
        out["dis_bps"] = rate
        out["ocg_ok"] = (d0 == 0) and (b == 0)
        return out

    def fn_check_sbf(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["subs_n"], 1, 500)
        c = u.int_in(d["cons_n"], 0, 500)
        f = u.int_in(d["flw_ok"], 0, 500)
        l = u.int_in(d["liab_n"], 0, 500)
        if any(v is None for v in (s, c, f, l)) or c > s or f > s or l > s:
            return u.inv(tid, "bad_input")
        gap = s - f
        rate = rhe(10000 * f, s)
        res = {"task_id": tid, "status": "valid"}
        res["miss_flw"] = gap
        res["flw_bps"] = rate
        res["flow_ok"] = (c == s) and (f == s) and (l == s)
        return res

    CHECK_FNS = {
        "leg-mhmda-health-auth-check": fn_check_mhm,
        "leg-nonsolicit-scope-extract": fn_check_nsl,
        "leg-novation-assignment-audit": fn_check_nov,
        "leg-ocg-billing-guidelines-qa": fn_check_ocg,
        "leg-subcontracting-flowdown": fn_check_sbf,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Discovery document folder + page counts to gap-free Bates range index": "bates-stamp-index-plan",
  "Numbered contract/bylaw text to broken Section/Exhibit cross-ref audit": "contract-crossref-audit",
  "Contract draft text to undefined & unused Capitalized Term audit JSON": "contract-defined-terms-lint",
  "Triggering filing date + FRCP rule offsets to court-holiday-adjusted .ics": "court-docket-deadlines",
  "Residential lease text to rent & notice schedule": "lease-key-dates",
  "Creative asset prompt/edit provenance log to human-authorship summary": "leg-ai-authorship-human-log",
  "Property deed metes-and-bounds bearings/distances to polygon closure math": "leg-deed-metes-bounds-closure",
  "Full contract text to alphabetical defined-term & section-ref JSON": "leg-defined-term-glossary-sort",
  "Legitimate Interest Assessment text to Purpose, Necessity & Balancing JSON": "leg-lia-three-part-test-audit",
  "Requested liability cap + playbook floors to numeric gap & approval JSON": "leg-liability-cap-deviation",
  "Enterprise software order metrics to standardized license-unit enum JSON": "leg-license-metric-normalize",
  "Delay SLA clause + late delivery days to capped liquidated damages JSON": "leg-liquidated-damages-calc",
  "Subcontractor first-furnish & completion dates to preliminary & lien .ics": "leg-mechanics-lien-notice-ics",
  "Music/stock media sync license text to territory, term & media rights JSON": "leg-media-sync-license-matrix",
  "Most Favored Nation clause text to trigger scope, lookback & audit JSON": "leg-mfn-price-protect-extract",
  "Consumer health app flows + notice text to Washington MHMDA checklist": "leg-mhmda-health-auth-check",
  "Restrictive covenant text to non-solicit duration, scope & carve-out JSON": "leg-nonsolicit-scope-extract",
  "Novation agreement text to assignor, assignee, obligor & release JSON": "leg-novation-assignment-audit",
  "Outside counsel LEDES 1998B lines + OCG rules to disallowed fee audit": "leg-ocg-billing-guidelines-qa",
  "Subcontracting clause text to prior-consent, list & vicarious-liability JSON": "leg-subcontracting-flowdown"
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
