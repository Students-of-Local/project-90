#!/usr/bin/env python3
"""Deterministic renderer for onet-17578-identify-report-safety-concerns-maintain."""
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

    def fn_render_shz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hn = u.int_in(d["haz_n"], 1, 5000)
        dn = u.int_in(d["done_n"], 0, 5000)
        hi = u.int_in(d["high_n"], 0, 1000)
        zn = u.int_in(d["zones"], 1, 500)
        if None in (hn, dn, hi, zn) or dn > hn:
            return u.inv(tid, "bad_input")
        op = hn - dn
        db = u.div_he(dn * 10000, hn)
        return {
            "task_id": tid,
            "status": "valid",
            "open_haz": op,
            "done_bps": db,
            "safe_ok": op == 0 and hi == 0,
        }

    def fn_render_evl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items_n"], 1, 50000)
        sl = u.int_in(d["sealed"], 0, 50000)
        co = u.int_in(d["coc_ok"], 0, 50000)
        vl = u.int_in(d["vaults"], 1, 200)
        if None in (it, sl, co, vl) or sl > it or co > it:
            return u.inv(tid, "bad_input")
        un = it - sl
        cb = u.div_he(co * 10000, it)
        return {
            "task_id": tid,
            "status": "valid",
            "unsealed": un,
            "coc_bps": cb,
            "chain_ok": un == 0 and co == it,
        }

    def fn_render_fpr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prints"], 1, 50000)
        mt = u.int_in(d["matched"], 0, 50000)
        mp = u.int_in(d["min_pts"], 1, 50)
        rp = u.int_in(d["req_pts"], 6, 30)
        if None in (pr, mt, mp, rp) or mt > pr:
            return u.inv(tid, "bad_input")
        un = pr - mt
        mb = u.div_he(mt * 10000, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "unmatch": un,
            "match_bps": mb,
            "pts_met": mp >= rp,
        }

    def fn_render_pbg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rr = u.int_in(d["refs_req"], 1, 50)
        ro = u.int_in(d["refs_ok"], 0, 50)
        yc = u.int_in(d["yrs_chk"], 1, 50)
        my = u.int_in(d["min_yrs"], 1, 30)
        if None in (rr, ro, yc, my) or ro > rr:
            return u.inv(tid, "bad_input")
        ms = rr - ro
        rb = u.div_he(ro * 10000, rr)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_refs": ms,
            "ref_bps": rb,
            "vet_ok": ms == 0 and yc >= my,
        }

    def fn_render_srv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["shifts"], 1, 5000)
        lg = u.int_in(d["logged"], 0, 5000)
        ev = u.int_in(d["events"], 0, 50000)
        gm = u.int_in(d["gap_min"], 0, 1440)
        if None in (sh, lg, ev, gm) or lg > sh:
            return u.inv(tid, "bad_input")
        ms = sh - lg
        lb = u.div_he(lg * 10000, sh)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_shf": ms,
            "log_bps": lb,
            "cov_ok": ms == 0 and gm == 0,
        }

    RENDER_FNS = {
        "onet-17578-identify-report-safety-concerns-maintain": fn_render_shz,
        "onet-18708-maintain-records-evidence-write-review": fn_render_evl,
        "onet-18710-identify-compare-classify-file-fingerprints": fn_render_fpr,
        "onet-20758-conduct-personal-background-investigations-pre": fn_render_pbg,
        "onet-21145-develop-maintain-log-surveillance-observations": fn_render_srv,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_pch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bk = u.int_in(d["booked"], 1, 20000)
        iv = u.int_in(d["id_ver"], 0, 20000)
        fc = u.int_in(d["fel_cnt"], 0, 20000)
        mc = u.int_in(d["mis_cnt"], 0, 20000)
        if None in (bk, iv, fc, mc) or iv > bk:
            return u.inv(tid, "bad_input")
        tot = fc + mc
        vb = u.div_he(iv * 10000, bk)
        return {
            "task_id": tid,
            "status": "valid",
            "total_chg": tot,
            "ver_bps": vb,
            "all_ver": iv == bk,
        }

    def fn_render_cpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cr = u.int_in(d["curr_n"], 0, 50000)
        bs = u.int_in(d["base_n"], 1, 50000)
        cl = u.int_in(d["clust_n"], 0, 5000)
        tb = u.int_in(d["thr_bps"], 100, 5000)
        if None in (cr, bs, cl, tb):
            return u.inv(tid, "bad_input")
        df = cr - bs
        db = u.div_he(df * 10000, bs)
        return {
            "task_id": tid,
            "status": "valid",
            "delta_n": df,
            "chg_bps": db,
            "spike": db >= tb,
        }

    def fn_render_esc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rh = u.int_in(d["req_hrs"], 1, 50000)
        sc = u.int_in(d["stf_cnt"], 1, 2000)
        hs = u.int_in(d["hrs_stf"], 1, 80)
        pn = u.int_in(d["prio_n"], 0, 500)
        if None in (rh, sc, hs, pn):
            return u.inv(tid, "bad_input")
        cap = sc * hs
        sh = max(0, rh - cap)
        ub = u.div_he(rh * 10000, cap)
        return {
            "task_id": tid,
            "status": "valid",
            "cap_hrs": cap,
            "short_hrs": sh,
            "util_bps": ub,
            "staffed": sh == 0,
        }

    def fn_render_mpr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mn = u.int_in(d["maps_n"], 1, 5000)
        cn = u.int_in(d["curr_n"], 0, 5000)
        ad = u.int_in(d["age_d"], 0, 3650)
        md = u.int_in(d["max_d"], 30, 3650)
        if None in (mn, cn, ad, md) or cn > mn:
            return u.inv(tid, "bad_input")
        st = mn - cn
        cb = u.div_he(cn * 10000, mn)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_n": st,
            "curr_bps": cb,
            "maps_ok": st == 0 and ad <= md,
        }

    def fn_render_spl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pn = u.int_in(d["pols_n"], 1, 2000)
        rn = u.int_in(d["rev_n"], 0, 2000)
        gn = u.int_in(d["gaps_n"], 0, 2000)
        cn = u.int_in(d["ctrl_n"], 1, 10000)
        if None in (pn, rn, gn, cn) or rn > pn:
            return u.inv(tid, "bad_input")
        pd = pn - rn
        rb = u.div_he(rn * 10000, pn)
        return {
            "task_id": tid,
            "status": "valid",
            "pend_pol": pd,
            "rev_bps": rb,
            "pol_ok": pd == 0 and gn == 0,
        }

    RENDER_FNS = {
        "onet-2117-maintain-records-prisoners-identification-charges": fn_render_pch,
        "onet-21199-analyze-intelligence-data-identify-patterns": fn_render_cpt,
        "onet-22920-schedule-employee-assignments-set-priorities": fn_render_esc,
        "onet-22923-maintain-required-maps-records": fn_render_mpr,
        "onet-22944-develop-document-security-policies-standards": fn_render_spl,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_kyl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        is0 = u.int_in(d["issued"], 1, 20000)
        rt = u.int_in(d["ret_n"], 0, 20000)
        ls = u.int_in(d["lost_n"], 0, 5000)
        ac = u.int_in(d["active"], 0, 20000)
        if None in (is0, rt, ls, ac) or rt + ls + ac > is0:
            return u.inv(tid, "bad_input")
        un = is0 - rt - ls - ac
        ab = u.div_he((rt + ac) * 10000, is0)
        return {
            "task_id": tid,
            "status": "valid",
            "unacct": un,
            "acct_bps": ab,
            "key_ok": un == 0 and ls == 0,
        }

    def fn_render_drl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rd = u.int_in(d["req_drl"], 1, 100)
        dd = u.int_in(d["done_drl"], 0, 100)
        es = u.int_in(d["evac_s"], 10, 3600)
        ls = u.int_in(d["lim_s"], 30, 3600)
        if None in (rd, dd, es, ls) or dd > rd:
            return u.inv(tid, "bad_input")
        rm = rd - dd
        mg = ls - es
        return {
            "task_id": tid,
            "status": "valid",
            "rem_drl": rm,
            "sec_marg": mg,
            "drill_ok": rm == 0 and mg >= 0,
        }

    def fn_render_dbg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        al = u.int_in(d["alloc_k"], 1, 10000000)
        sp = u.int_in(d["spent_k"], 0, 10000000)
        ek = u.int_in(d["enc_k"], 0, 10000000)
        fk = u.int_in(d["fcast_k"], 0, 10000000)
        if None in (al, sp, ek, fk):
            return u.inv(tid, "bad_input")
        cm = sp + ek
        rem = al - cm
        vb = u.div_he((cm + fk) * 10000, al)
        return {
            "task_id": tid,
            "status": "valid",
            "comm_k": cm,
            "rem_k": rem,
            "proj_bps": vb,
            "in_bdg": cm + fk <= al,
        }

    def fn_render_sfl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["leads_n"], 1, 5000)
        vn = u.int_in(d["ver_n"], 0, 5000)
        sc = u.int_in(d["sus_cnt"], 1, 2000)
        do = u.int_in(d["days_op"], 0, 3650)
        if None in (ln, vn, sc, do) or vn > ln:
            return u.inv(tid, "bad_input")
        op = ln - vn
        vb = u.div_he(vn * 10000, ln)
        return {
            "task_id": tid,
            "status": "valid",
            "open_lds": op,
            "ver_bps": vb,
            "stale_case": do > 90 and op > 0,
        }

    def fn_render_fnd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["fnd_n"], 1, 2000)
        en = u.int_in(d["evid_n"], 0, 2000)
        ro = u.int_in(d["rev_ok"], 0, 2000)
        pg = u.int_in(d["pages"], 1, 10000)
        if None in (fn, en, ro, pg) or en > fn or ro > fn:
            return u.inv(tid, "bad_input")
        un = fn - en
        eb = u.div_he(en * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "unbacked": un,
            "evid_bps": eb,
            "ready": un == 0 and ro == fn,
        }

    RENDER_FNS = {
        "onet-22948-log-distributed-persons-keys-key": fn_render_kyl,
        "onet-22955-schedule-training-drills-emergencies-fires": fn_render_drl,
        "onet-22959-write-present-department-budgets-upper": fn_render_dbg,
        "onet-23024-record-progress-investigation-maintain-informatio": fn_render_sfl,
        "onet-23029-prepare-reports-detail-investigation-findings": fn_render_fnd,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_agf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["recs_n"], 1, 50000)
        hn = u.int_in(d["hits_n"], 0, 50000)
        ac = u.int_in(d["ag_cnt"], 1, 100)
        vh = u.int_in(d["ver_hits"], 0, 50000)
        if None in (rn, hn, ac, vh) or hn > rn or vh > hn:
            return u.inv(tid, "bad_input")
        un = hn - vh
        hb = u.div_he(hn * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "unver_hit": un,
            "hit_bps": hb,
            "hits_ok": un == 0 and vh >= 1,
        }

    def fn_render_pla(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["rpts_n"], 1, 10000)
        cn = u.int_in(d["comp_n"], 0, 10000)
        fn = u.int_in(d["fup_n"], 0, 10000)
        wn = u.int_in(d["wit_n"], 0, 50000)
        if None in (rn, cn, fn, wn) or cn > rn:
            return u.inv(tid, "bad_input")
        inc = rn - cn
        cb = u.div_he(cn * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "incomp_n": inc,
            "comp_bps": cb,
            "needs_fup": inc > 0 or fn > 0,
        }

    def fn_render_lch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nn = u.int_in(d["nodes_n"], 1, 5000)
        ln = u.int_in(d["links_n"], 0, 50000)
        vl = u.int_in(d["ver_lnk"], 0, 50000)
        bc = u.int_in(d["brk_cnt"], 0, 5000)
        if None in (nn, ln, vl, bc) or vl > ln:
            return u.inv(tid, "bad_input")
        un = ln - vl
        vb = 10000 if ln == 0 else u.div_he(vl * 10000, ln)
        return {
            "task_id": tid,
            "status": "valid",
            "unver_lnk": un,
            "ver_bps": vb,
            "intact": un == 0 and bc == 0,
        }

    def fn_render_vrt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        on = u.int_in(d["obs_n"], 1, 5000)
        rn = u.int_in(d["rpt_n"], 0, 5000)
        lm = u.int_in(d["lag_min"], 0, 1440)
        sn = u.int_in(d["sev_n"], 0, 1000)
        if None in (on, rn, lm, sn) or rn > on:
            return u.inv(tid, "bad_input")
        ms = on - rn
        rb = u.div_he(rn * 10000, on)
        return {
            "task_id": tid,
            "status": "valid",
            "unrpt_n": ms,
            "rpt_bps": rb,
            "esc_ok": ms == 0 and lm <= 15,
        }

    def fn_render_dpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["logs_n"], 1, 10000)
        an = u.int_in(d["aud_n"], 0, 10000)
        ec = u.int_in(d["err_cnt"], 0, 5000)
        sn = u.int_in(d["stf_n"], 1, 500)
        if None in (ln, an, ec, sn) or an > ln:
            return u.inv(tid, "bad_input")
        un = ln - an
        ab = u.div_he(an * 10000, ln)
        return {
            "task_id": tid,
            "status": "valid",
            "unaud_n": un,
            "aud_bps": ab,
            "rec_ok": un == 0 and ec == 0,
        }

    RENDER_FNS = {
        "onet-23030-examine-records-governmental-agency-files": fn_render_agf,
        "onet-23033-analyze-completed-police-reports-what": fn_render_pla,
        "onet-23050-examine-records-locate-links-chains": fn_render_lch,
        "onet-4408-report-violations-suspicious-behaviors-verbally": fn_render_vrt,
        "onet-569-maintain-logs-prepare-reports-direct": fn_render_dpl,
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
