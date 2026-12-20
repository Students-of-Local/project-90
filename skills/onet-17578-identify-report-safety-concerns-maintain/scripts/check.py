#!/usr/bin/env python3
"""Clean-room independent verifier for onet-17578-identify-report-safety-concerns-maintain."""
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
  "onet-17578-identify-report-safety-concerns-maintain": "onet-17578-identify-report-safety-concerns-maintain",
  "onet-18708-maintain-records-evidence-write-review": "onet-18708-maintain-records-evidence-write-review",
  "onet-18710-identify-compare-classify-file-fingerprints": "onet-18710-identify-compare-classify-file-fingerprints",
  "onet-20758-conduct-personal-background-investigations-pre": "onet-20758-conduct-personal-background-investigations-pre",
  "onet-21145-develop-maintain-log-surveillance-observations": "onet-21145-develop-maintain-log-surveillance-observations",
  "onet-2117-maintain-records-prisoners-identification-charges": "onet-2117-maintain-records-prisoners-identification-charges",
  "onet-21199-analyze-intelligence-data-identify-patterns": "onet-21199-analyze-intelligence-data-identify-patterns",
  "onet-22920-schedule-employee-assignments-set-priorities": "onet-22920-schedule-employee-assignments-set-priorities",
  "onet-22923-maintain-required-maps-records": "onet-22923-maintain-required-maps-records",
  "onet-22944-develop-document-security-policies-standards": "onet-22944-develop-document-security-policies-standards",
  "onet-22948-log-distributed-persons-keys-key": "onet-22948-log-distributed-persons-keys-key",
  "onet-22955-schedule-training-drills-emergencies-fires": "onet-22955-schedule-training-drills-emergencies-fires",
  "onet-22959-write-present-department-budgets-upper": "onet-22959-write-present-department-budgets-upper",
  "onet-23024-record-progress-investigation-maintain-informatio": "onet-23024-record-progress-investigation-maintain-informatio",
  "onet-23029-prepare-reports-detail-investigation-findings": "onet-23029-prepare-reports-detail-investigation-findings",
  "onet-23030-examine-records-governmental-agency-files": "onet-23030-examine-records-governmental-agency-files",
  "onet-23033-analyze-completed-police-reports-what": "onet-23033-analyze-completed-police-reports-what",
  "onet-23050-examine-records-locate-links-chains": "onet-23050-examine-records-locate-links-chains",
  "onet-4408-report-violations-suspicious-behaviors-verbally": "onet-4408-report-violations-suspicious-behaviors-verbally",
  "onet-569-maintain-logs-prepare-reports-direct": "onet-569-maintain-logs-prepare-reports-direct"
}
REQ_FIELDS = {
  "onet-17578-identify-report-safety-concerns-maintain": [
    "haz_n",
    "done_n",
    "high_n",
    "zones"
  ],
  "onet-18708-maintain-records-evidence-write-review": [
    "items_n",
    "sealed",
    "coc_ok",
    "vaults"
  ],
  "onet-18710-identify-compare-classify-file-fingerprints": [
    "prints",
    "matched",
    "min_pts",
    "req_pts"
  ],
  "onet-20758-conduct-personal-background-investigations-pre": [
    "refs_req",
    "refs_ok",
    "yrs_chk",
    "min_yrs"
  ],
  "onet-21145-develop-maintain-log-surveillance-observations": [
    "shifts",
    "logged",
    "events",
    "gap_min"
  ],
  "onet-2117-maintain-records-prisoners-identification-charges": [
    "booked",
    "id_ver",
    "fel_cnt",
    "mis_cnt"
  ],
  "onet-21199-analyze-intelligence-data-identify-patterns": [
    "curr_n",
    "base_n",
    "clust_n",
    "thr_bps"
  ],
  "onet-22920-schedule-employee-assignments-set-priorities": [
    "req_hrs",
    "stf_cnt",
    "hrs_stf",
    "prio_n"
  ],
  "onet-22923-maintain-required-maps-records": [
    "maps_n",
    "curr_n",
    "age_d",
    "max_d"
  ],
  "onet-22944-develop-document-security-policies-standards": [
    "pols_n",
    "rev_n",
    "gaps_n",
    "ctrl_n"
  ],
  "onet-22948-log-distributed-persons-keys-key": [
    "issued",
    "ret_n",
    "lost_n",
    "active"
  ],
  "onet-22955-schedule-training-drills-emergencies-fires": [
    "req_drl",
    "done_drl",
    "evac_s",
    "lim_s"
  ],
  "onet-22959-write-present-department-budgets-upper": [
    "alloc_k",
    "spent_k",
    "enc_k",
    "fcast_k"
  ],
  "onet-23024-record-progress-investigation-maintain-informatio": [
    "leads_n",
    "ver_n",
    "sus_cnt",
    "days_op"
  ],
  "onet-23029-prepare-reports-detail-investigation-findings": [
    "fnd_n",
    "evid_n",
    "rev_ok",
    "pages"
  ],
  "onet-23030-examine-records-governmental-agency-files": [
    "recs_n",
    "hits_n",
    "ag_cnt",
    "ver_hits"
  ],
  "onet-23033-analyze-completed-police-reports-what": [
    "rpts_n",
    "comp_n",
    "fup_n",
    "wit_n"
  ],
  "onet-23050-examine-records-locate-links-chains": [
    "nodes_n",
    "links_n",
    "ver_lnk",
    "brk_cnt"
  ],
  "onet-4408-report-violations-suspicious-behaviors-verbally": [
    "obs_n",
    "rpt_n",
    "lag_min",
    "sev_n"
  ],
  "onet-569-maintain-logs-prepare-reports-direct": [
    "logs_n",
    "aud_n",
    "err_cnt",
    "stf_n"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-17578-identify-report-safety-concerns-maintain": [
    "done_n",
    "haz_n",
    "high_n",
    "zones"
  ],
  "onet-18708-maintain-records-evidence-write-review": [
    "coc_ok",
    "items_n",
    "sealed",
    "vaults"
  ],
  "onet-18710-identify-compare-classify-file-fingerprints": [
    "matched",
    "min_pts",
    "prints",
    "req_pts"
  ],
  "onet-20758-conduct-personal-background-investigations-pre": [
    "min_yrs",
    "refs_ok",
    "refs_req",
    "yrs_chk"
  ],
  "onet-21145-develop-maintain-log-surveillance-observations": [
    "events",
    "gap_min",
    "logged",
    "shifts"
  ],
  "onet-2117-maintain-records-prisoners-identification-charges": [
    "booked",
    "fel_cnt",
    "id_ver",
    "mis_cnt"
  ],
  "onet-21199-analyze-intelligence-data-identify-patterns": [
    "base_n",
    "clust_n",
    "curr_n",
    "thr_bps"
  ],
  "onet-22920-schedule-employee-assignments-set-priorities": [
    "hrs_stf",
    "prio_n",
    "req_hrs",
    "stf_cnt"
  ],
  "onet-22923-maintain-required-maps-records": [
    "age_d",
    "curr_n",
    "maps_n",
    "max_d"
  ],
  "onet-22944-develop-document-security-policies-standards": [
    "ctrl_n",
    "gaps_n",
    "pols_n",
    "rev_n"
  ],
  "onet-22948-log-distributed-persons-keys-key": [
    "active",
    "issued",
    "lost_n",
    "ret_n"
  ],
  "onet-22955-schedule-training-drills-emergencies-fires": [
    "done_drl",
    "evac_s",
    "lim_s",
    "req_drl"
  ],
  "onet-22959-write-present-department-budgets-upper": [
    "alloc_k",
    "enc_k",
    "fcast_k",
    "spent_k"
  ],
  "onet-23024-record-progress-investigation-maintain-informatio": [
    "days_op",
    "leads_n",
    "sus_cnt",
    "ver_n"
  ],
  "onet-23029-prepare-reports-detail-investigation-findings": [
    "evid_n",
    "fnd_n",
    "pages",
    "rev_ok"
  ],
  "onet-23030-examine-records-governmental-agency-files": [
    "ag_cnt",
    "hits_n",
    "recs_n",
    "ver_hits"
  ],
  "onet-23033-analyze-completed-police-reports-what": [
    "comp_n",
    "fup_n",
    "rpts_n",
    "wit_n"
  ],
  "onet-23050-examine-records-locate-links-chains": [
    "brk_cnt",
    "links_n",
    "nodes_n",
    "ver_lnk"
  ],
  "onet-4408-report-violations-suspicious-behaviors-verbally": [
    "lag_min",
    "obs_n",
    "rpt_n",
    "sev_n"
  ],
  "onet-569-maintain-logs-prepare-reports-direct": [
    "aud_n",
    "err_cnt",
    "logs_n",
    "stf_n"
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

    def fn_check_shz(tid, d, u):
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
        h = u.int_in(d["haz_n"], 1, 5000)
        d0 = u.int_in(d["done_n"], 0, 5000)
        g = u.int_in(d["high_n"], 0, 1000)
        z = u.int_in(d["zones"], 1, 500)
        if any(v is None for v in (h, d0, g, z)) or d0 > h:
            return u.inv(tid, "bad_input")
        rem = h - d0
        rate = rhe(10000 * d0, h)
        res = {"task_id": tid, "status": "valid"}
        res["open_haz"] = rem
        res["done_bps"] = rate
        res["safe_ok"] = (d0 == h) and (g == 0)
        return res

    def fn_check_evl(tid, d, u):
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
        i = u.int_in(d["items_n"], 1, 50000)
        s = u.int_in(d["sealed"], 0, 50000)
        c = u.int_in(d["coc_ok"], 0, 50000)
        v = u.int_in(d["vaults"], 1, 200)
        if any(v is None for v in (i, s, c, v)) or s > i or c > i:
            return u.inv(tid, "bad_input")
        gap = i - s
        rate = rhe(10000 * c, i)
        out = {"task_id": tid, "status": "valid"}
        out["unsealed"] = gap
        out["coc_bps"] = rate
        out["chain_ok"] = (s == i) and (c == i)
        return out

    def fn_check_fpr(tid, d, u):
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
        p = u.int_in(d["prints"], 1, 50000)
        m = u.int_in(d["matched"], 0, 50000)
        k = u.int_in(d["min_pts"], 1, 50)
        r = u.int_in(d["req_pts"], 6, 30)
        if any(v is None for v in (p, m, k, r)) or m > p:
            return u.inv(tid, "bad_input")
        rem = p - m
        rate = rhe(10000 * m, p)
        res = {"task_id": tid, "status": "valid"}
        res["unmatch"] = rem
        res["match_bps"] = rate
        res["pts_met"] = not (k < r)
        return res

    def fn_check_pbg(tid, d, u):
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
        r = u.int_in(d["refs_req"], 1, 50)
        o = u.int_in(d["refs_ok"], 0, 50)
        y = u.int_in(d["yrs_chk"], 1, 50)
        m = u.int_in(d["min_yrs"], 1, 30)
        if any(v is None for v in (r, o, y, m)) or o > r:
            return u.inv(tid, "bad_input")
        gap = r - o
        rate = rhe(10000 * o, r)
        out = {"task_id": tid, "status": "valid"}
        out["miss_refs"] = gap
        out["ref_bps"] = rate
        out["vet_ok"] = (o == r) and (y >= m)
        return out

    def fn_check_srv(tid, d, u):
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
        s = u.int_in(d["shifts"], 1, 5000)
        l = u.int_in(d["logged"], 0, 5000)
        e = u.int_in(d["events"], 0, 50000)
        g = u.int_in(d["gap_min"], 0, 1440)
        if any(v is None for v in (s, l, e, g)) or l > s:
            return u.inv(tid, "bad_input")
        lack = s - l
        rate = rhe(10000 * l, s)
        res = {"task_id": tid, "status": "valid"}
        res["miss_shf"] = lack
        res["log_bps"] = rate
        res["cov_ok"] = (l == s) and (g == 0)
        return res

    CHECK_FNS = {
        "onet-17578-identify-report-safety-concerns-maintain": fn_check_shz,
        "onet-18708-maintain-records-evidence-write-review": fn_check_evl,
        "onet-18710-identify-compare-classify-file-fingerprints": fn_check_fpr,
        "onet-20758-conduct-personal-background-investigations-pre": fn_check_pbg,
        "onet-21145-develop-maintain-log-surveillance-observations": fn_check_srv,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_pch(tid, d, u):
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
        b = u.int_in(d["booked"], 1, 20000)
        i = u.int_in(d["id_ver"], 0, 20000)
        f = u.int_in(d["fel_cnt"], 0, 20000)
        m = u.int_in(d["mis_cnt"], 0, 20000)
        if any(v is None for v in (b, i, f, m)) or i > b:
            return u.inv(tid, "bad_input")
        sm = m + f
        rate = rhe(10000 * i, b)
        res = {"task_id": tid, "status": "valid"}
        res["total_chg"] = sm
        res["ver_bps"] = rate
        res["all_ver"] = b == i
        return res

    def fn_check_cpt(tid, d, u):
        def rhe(n, q):
            sg = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            if 2 * b > q or (2 * b == q and (a & 1)):
                a += 1
            return sg * a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["curr_n"], 0, 50000)
        b = u.int_in(d["base_n"], 1, 50000)
        k = u.int_in(d["clust_n"], 0, 5000)
        t = u.int_in(d["thr_bps"], 100, 5000)
        if any(v is None for v in (c, b, k, t)):
            return u.inv(tid, "bad_input")
        gap = c - b
        bps = rhe(10000 * gap, b)
        out = {"task_id": tid, "status": "valid"}
        out["delta_n"] = gap
        out["chg_bps"] = bps
        out["spike"] = not (bps < t)
        return out

    def fn_check_esc(tid, d, u):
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
        r = u.int_in(d["req_hrs"], 1, 50000)
        s = u.int_in(d["stf_cnt"], 1, 2000)
        h = u.int_in(d["hrs_stf"], 1, 80)
        p = u.int_in(d["prio_n"], 0, 500)
        if any(v is None for v in (r, s, h, p)):
            return u.inv(tid, "bad_input")
        avl = h * s
        gap = r - avl if r > avl else 0
        rate = rhe(10000 * r, avl)
        res = {"task_id": tid, "status": "valid"}
        res["cap_hrs"] = avl
        res["short_hrs"] = gap
        res["util_bps"] = rate
        res["staffed"] = avl >= r
        return res

    def fn_check_mpr(tid, d, u):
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
        m = u.int_in(d["maps_n"], 1, 5000)
        c = u.int_in(d["curr_n"], 0, 5000)
        a = u.int_in(d["age_d"], 0, 3650)
        x = u.int_in(d["max_d"], 30, 3650)
        if any(v is None for v in (m, c, a, x)) or c > m:
            return u.inv(tid, "bad_input")
        old = m - c
        rate = rhe(10000 * c, m)
        out = {"task_id": tid, "status": "valid"}
        out["stale_n"] = old
        out["curr_bps"] = rate
        out["maps_ok"] = (c == m) and (a <= x)
        return out

    def fn_check_spl(tid, d, u):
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
        p = u.int_in(d["pols_n"], 1, 2000)
        r = u.int_in(d["rev_n"], 0, 2000)
        g = u.int_in(d["gaps_n"], 0, 2000)
        c = u.int_in(d["ctrl_n"], 1, 10000)
        if any(v is None for v in (p, r, g, c)) or r > p:
            return u.inv(tid, "bad_input")
        left = p - r
        rate = rhe(10000 * r, p)
        res = {"task_id": tid, "status": "valid"}
        res["pend_pol"] = left
        res["rev_bps"] = rate
        res["pol_ok"] = (r == p) and (g == 0)
        return res

    CHECK_FNS = {
        "onet-2117-maintain-records-prisoners-identification-charges": fn_check_pch,
        "onet-21199-analyze-intelligence-data-identify-patterns": fn_check_cpt,
        "onet-22920-schedule-employee-assignments-set-priorities": fn_check_esc,
        "onet-22923-maintain-required-maps-records": fn_check_mpr,
        "onet-22944-develop-document-security-policies-standards": fn_check_spl,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_kyl(tid, d, u):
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
        i = u.int_in(d["issued"], 1, 20000)
        r = u.int_in(d["ret_n"], 0, 20000)
        l = u.int_in(d["lost_n"], 0, 5000)
        a = u.int_in(d["active"], 0, 20000)
        if any(v is None for v in (i, r, l, a)) or r + l + a > i:
            return u.inv(tid, "bad_input")
        miss_k = i - (r + l + a)
        rate = rhe(10000 * (a + r), i)
        res = {"task_id": tid, "status": "valid"}
        res["unacct"] = miss_k
        res["acct_bps"] = rate
        res["key_ok"] = (miss_k == 0) and (l == 0)
        return res

    def fn_check_drl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_drl"], 1, 100)
        d0 = u.int_in(d["done_drl"], 0, 100)
        e = u.int_in(d["evac_s"], 10, 3600)
        l = u.int_in(d["lim_s"], 30, 3600)
        if any(v is None for v in (r, d0, e, l)) or d0 > r:
            return u.inv(tid, "bad_input")
        left = r - d0
        diff = l - e
        out = {"task_id": tid, "status": "valid"}
        out["rem_drl"] = left
        out["sec_marg"] = diff
        out["drill_ok"] = (d0 == r) and (e <= l)
        return out

    def fn_check_dbg(tid, d, u):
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
        a = u.int_in(d["alloc_k"], 1, 10000000)
        s = u.int_in(d["spent_k"], 0, 10000000)
        e = u.int_in(d["enc_k"], 0, 10000000)
        f = u.int_in(d["fcast_k"], 0, 10000000)
        if any(v is None for v in (a, s, e, f)):
            return u.inv(tid, "bad_input")
        used = e + s
        left = a - used
        rate = rhe(10000 * (used + f), a)
        res = {"task_id": tid, "status": "valid"}
        res["comm_k"] = used
        res["rem_k"] = left
        res["proj_bps"] = rate
        res["in_bdg"] = not (used + f > a)
        return res

    def fn_check_sfl(tid, d, u):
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
        l = u.int_in(d["leads_n"], 1, 5000)
        v = u.int_in(d["ver_n"], 0, 5000)
        s = u.int_in(d["sus_cnt"], 1, 2000)
        d0 = u.int_in(d["days_op"], 0, 3650)
        if any(v is None for v in (l, v, s, d0)) or v > l:
            return u.inv(tid, "bad_input")
        rem = l - v
        rate = rhe(10000 * v, l)
        out = {"task_id": tid, "status": "valid"}
        out["open_lds"] = rem
        out["ver_bps"] = rate
        out["stale_case"] = (d0 > 90) and (v < l)
        return out

    def fn_check_fnd(tid, d, u):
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
        f = u.int_in(d["fnd_n"], 1, 2000)
        e = u.int_in(d["evid_n"], 0, 2000)
        r = u.int_in(d["rev_ok"], 0, 2000)
        p = u.int_in(d["pages"], 1, 10000)
        if any(v is None for v in (f, e, r, p)) or e > f or r > f:
            return u.inv(tid, "bad_input")
        gap = f - e
        rate = rhe(10000 * e, f)
        res = {"task_id": tid, "status": "valid"}
        res["unbacked"] = gap
        res["evid_bps"] = rate
        res["ready"] = (e == f) and (r == f)
        return res

    CHECK_FNS = {
        "onet-22948-log-distributed-persons-keys-key": fn_check_kyl,
        "onet-22955-schedule-training-drills-emergencies-fires": fn_check_drl,
        "onet-22959-write-present-department-budgets-upper": fn_check_dbg,
        "onet-23024-record-progress-investigation-maintain-informatio": fn_check_sfl,
        "onet-23029-prepare-reports-detail-investigation-findings": fn_check_fnd,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_agf(tid, d, u):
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
        r = u.int_in(d["recs_n"], 1, 50000)
        h = u.int_in(d["hits_n"], 0, 50000)
        a = u.int_in(d["ag_cnt"], 1, 100)
        v = u.int_in(d["ver_hits"], 0, 50000)
        if any(v is None for v in (r, h, a, v)) or h > r or v > h:
            return u.inv(tid, "bad_input")
        gap = h - v
        rate = rhe(10000 * h, r)
        res = {"task_id": tid, "status": "valid"}
        res["unver_hit"] = gap
        res["hit_bps"] = rate
        res["hits_ok"] = (v == h) and (v > 0)
        return res

    def fn_check_pla(tid, d, u):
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
        r = u.int_in(d["rpts_n"], 1, 10000)
        c = u.int_in(d["comp_n"], 0, 10000)
        f = u.int_in(d["fup_n"], 0, 10000)
        w = u.int_in(d["wit_n"], 0, 50000)
        if any(v is None for v in (r, c, f, w)) or c > r:
            return u.inv(tid, "bad_input")
        gap = r - c
        rate = rhe(10000 * c, r)
        out = {"task_id": tid, "status": "valid"}
        out["incomp_n"] = gap
        out["comp_bps"] = rate
        out["needs_fup"] = (c < r) or (f > 0)
        return out

    def fn_check_lch(tid, d, u):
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
        n = u.int_in(d["nodes_n"], 1, 5000)
        l = u.int_in(d["links_n"], 0, 50000)
        v = u.int_in(d["ver_lnk"], 0, 50000)
        b = u.int_in(d["brk_cnt"], 0, 5000)
        if any(v is None for v in (n, l, v, b)) or v > l:
            return u.inv(tid, "bad_input")
        gap = l - v
        rate = 10000 if l == 0 else rhe(10000 * v, l)
        res = {"task_id": tid, "status": "valid"}
        res["unver_lnk"] = gap
        res["ver_bps"] = rate
        res["intact"] = (v == l) and (b == 0)
        return res

    def fn_check_vrt(tid, d, u):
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
        o = u.int_in(d["obs_n"], 1, 5000)
        r = u.int_in(d["rpt_n"], 0, 5000)
        m = u.int_in(d["lag_min"], 0, 1440)
        s = u.int_in(d["sev_n"], 0, 1000)
        if any(v is None for v in (o, r, m, s)) or r > o:
            return u.inv(tid, "bad_input")
        gap = o - r
        rate = rhe(10000 * r, o)
        out = {"task_id": tid, "status": "valid"}
        out["unrpt_n"] = gap
        out["rpt_bps"] = rate
        out["esc_ok"] = (r == o) and (m <= 15)
        return out

    def fn_check_dpl(tid, d, u):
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
        l = u.int_in(d["logs_n"], 1, 10000)
        a = u.int_in(d["aud_n"], 0, 10000)
        e = u.int_in(d["err_cnt"], 0, 5000)
        s = u.int_in(d["stf_n"], 1, 500)
        if any(v is None for v in (l, a, e, s)) or a > l:
            return u.inv(tid, "bad_input")
        gap = l - a
        rate = rhe(10000 * a, l)
        res = {"task_id": tid, "status": "valid"}
        res["unaud_n"] = gap
        res["aud_bps"] = rate
        res["rec_ok"] = (a == l) and (e == 0)
        return res

    CHECK_FNS = {
        "onet-23030-examine-records-governmental-agency-files": fn_check_agf,
        "onet-23033-analyze-completed-police-reports-what": fn_check_pla,
        "onet-23050-examine-records-locate-links-chains": fn_check_lch,
        "onet-4408-report-violations-suspicious-behaviors-verbally": fn_check_vrt,
        "onet-569-maintain-logs-prepare-reports-direct": fn_check_dpl,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Identify and report safety concerns to maintain a safe shopping and working environment": "onet-17578-identify-report-safety-concerns-maintain",
  "Maintain records of evidence and write and review reports": "onet-18708-maintain-records-evidence-write-review",
  "Identify, compare, classify, and file fingerprints": "onet-18710-identify-compare-classify-file-fingerprints",
  "Conduct personal background investigations": "onet-20758-conduct-personal-background-investigations-pre",
  "Develop and maintain log of surveillance observations": "onet-21145-develop-maintain-log-surveillance-observations",
  "Maintain records of prisoners' identification and charges": "onet-2117-maintain-records-prisoners-identification-charges",
  "Analyze intelligence data to identify patterns and trends in criminal activity": "onet-21199-analyze-intelligence-data-identify-patterns",
  "Schedule employee work assignments and set work priorities": "onet-22920-schedule-employee-assignments-set-priorities",
  "Maintain required maps and records": "onet-22923-maintain-required-maps-records",
  "Develop and document security procedures, policies, or standards": "onet-22944-develop-document-security-policies-standards",
  "Log items distributed to persons, such as keys and key cards": "onet-22948-log-distributed-persons-keys-key",
  "Schedule training or drills for emergencies, such as fires, bombs, and other threats": "onet-22955-schedule-training-drills-emergencies-fires",
  "Write and present department budgets to upper management or other stakeholders": "onet-22959-write-present-department-budgets-upper",
  "Record progress of investigation, maintain informational files on suspects": "onet-23024-record-progress-investigation-maintain-informatio",
  "Prepare reports that detail investigation findings": "onet-23029-prepare-reports-detail-investigation-findings",
  "Examine records and governmental agency files to find identifying data about suspects": "onet-23030-examine-records-governmental-agency-files",
  "Analyze completed police reports to determine what additional information and investigative work is needed": "onet-23033-analyze-completed-police-reports-what",
  "Examine records to locate links in chains of evidence or information": "onet-23050-examine-records-locate-links-chains",
  "Report all violations and suspicious behaviors to supervisors, verbally or in writing": "onet-4408-report-violations-suspicious-behaviors-verbally",
  "Maintain logs, prepare reports, and direct the preparation, handling, and maintenance of departmental records": "onet-569-maintain-logs-prepare-reports-direct"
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Emit ONLY the explicit memo bullets verbatim and never invent extra null keys from the title line."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include EVERY explicit memo bullet literally, even unusual or double-underscore keys."]
        return ["FIX: payload disagrees with memo bullets. Keep every bracketed list as a JSON array, keep every quoted value as a single JSON string verbatim without unquoting or splitting, and keep unquoted numbers/booleans exact."]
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
