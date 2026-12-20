#!/usr/bin/env python3
"""Deterministic renderer for onet-1795-read-material-index-arrange-them."""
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
  "onet-1795-read-material-index-arrange-them": "onet-1795-read-material-index-arrange-them",
  "onet-18520-review-detail-shop-drawings-construction": "onet-18520-review-detail-shop-drawings-construction",
  "onet-18521-use-computer-aided-drafting-cad": "onet-18521-use-computer-aided-drafting-cad",
  "onet-20242-research-current-trends-new-technology": "onet-20242-research-current-trends-new-technology",
  "onet-20243-develop-maintain-online-help-documentation": "onet-20243-develop-maintain-online-help-documentation",
  "onet-20557-prepare-edit-organizational-publications-employee": "onet-20557-prepare-edit-organizational-publications-employee",
  "onet-21184-log-store-exhibits-court-proceedings": "onet-21184-log-store-exhibits-court-proceedings",
  "onet-22526-establish-pace-programs-sequences-scenes": "onet-22526-establish-pace-programs-sequences-scenes",
  "onet-22539-write-submit-proposals-bid-contracts": "onet-22539-write-submit-proposals-bid-contracts",
  "onet-22549-voices-instruments-harmonic-structures-rhythms": "onet-22549-voices-instruments-harmonic-structures-rhythms",
  "onet-22554-write-musical-scores-orchestras-bands": "onet-22554-write-musical-scores-orchestras-bands",
  "onet-22568-create-original-musical-forms-write": "onet-22568-create-original-musical-forms-write",
  "onet-22625-examine-news-local-national-international": "onet-22625-examine-news-local-national-international",
  "onet-22639-report-specialized-fields-medicine-green": "onet-22639-report-specialized-fields-medicine-green",
  "onet-22642-check-reference-books-news-files": "onet-22642-check-reference-books-news-files",
  "onet-22650-write-online-blog-entries-address": "onet-22650-write-online-blog-entries-address",
  "onet-22657-write-articles-bulletins-sales-letters": "onet-22657-write-articles-bulletins-sales-letters",
  "onet-22660-review-advertising-trends-consumer-surveys": "onet-22660-review-advertising-trends-consumer-surveys",
  "onet-23995-research-health-safety-code-requirements": "onet-23995-research-health-safety-code-requirements",
  "onet-3966-organize-material-complete-writing-assignment": "onet-3966-organize-material-complete-writing-assignment"
}
REQ_FIELDS = {
  "onet-1795-read-material-index-arrange-them": [
    "items",
    "indexed",
    "dups",
    "bins"
  ],
  "onet-18520-review-detail-shop-drawings-construction": [
    "sheets",
    "cleared",
    "rfis",
    "hold_cnt"
  ],
  "onet-18521-use-computer-aided-drafting-cad": [
    "layers",
    "blocks",
    "clash",
    "scale_n"
  ],
  "onet-20242-research-current-trends-new-technology": [
    "sources",
    "briefs",
    "pilots",
    "adopt_n"
  ],
  "onet-20243-develop-maintain-online-help-documentation": [
    "topics",
    "updated",
    "broken_l",
    "avg_s"
  ],
  "onet-20557-prepare-edit-organizational-publications-employee": [
    "articles",
    "edited",
    "typos",
    "pages"
  ],
  "onet-21184-log-store-exhibits-court-proceedings": [
    "exhibits",
    "logged",
    "sealed",
    "missing"
  ],
  "onet-22526-establish-pace-programs-sequences-scenes": [
    "scenes",
    "run_sec",
    "slot_sec",
    "cuts"
  ],
  "onet-22539-write-submit-proposals-bid-contracts": [
    "reqs",
    "met_r",
    "bid_usd",
    "cap_usd"
  ],
  "onet-22549-voices-instruments-harmonic-structures-rhythms": [
    "bars",
    "beats",
    "bpm",
    "voices"
  ],
  "onet-22554-write-musical-scores-orchestras-bands": [
    "staves",
    "meas",
    "parts_ok",
    "errs"
  ],
  "onet-22568-create-original-musical-forms-write": [
    "themes",
    "sects",
    "bars",
    "target_b"
  ],
  "onet-22625-examine-news-local-national-international": [
    "wires",
    "vetted",
    "flagged",
    "slots"
  ],
  "onet-22639-report-specialized-fields-medicine-green": [
    "studies",
    "cited",
    "reviews",
    "errors"
  ],
  "onet-22642-check-reference-books-news-files": [
    "facts",
    "matched",
    "stale_r",
    "books"
  ],
  "onet-22650-write-online-blog-entries-address": [
    "words",
    "min_w",
    "links",
    "broken"
  ],
  "onet-22657-write-articles-bulletins-sales-letters": [
    "drafts",
    "approved",
    "avg_w",
    "cap_w"
  ],
  "onet-22660-review-advertising-trends-consumer-surveys": [
    "resp",
    "valid_r",
    "pos_r",
    "min_n"
  ],
  "onet-23995-research-health-safety-code-requirements": [
    "clauses",
    "checked",
    "viols",
    "pages"
  ],
  "onet-3966-organize-material-complete-writing-assignment": [
    "notes",
    "grouped",
    "sects",
    "words"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-1795-read-material-index-arrange-them": [
    "bins",
    "dups",
    "indexed",
    "items"
  ],
  "onet-18520-review-detail-shop-drawings-construction": [
    "cleared",
    "hold_cnt",
    "rfis",
    "sheets"
  ],
  "onet-18521-use-computer-aided-drafting-cad": [
    "blocks",
    "clash",
    "layers",
    "scale_n"
  ],
  "onet-20242-research-current-trends-new-technology": [
    "adopt_n",
    "briefs",
    "pilots",
    "sources"
  ],
  "onet-20243-develop-maintain-online-help-documentation": [
    "avg_s",
    "broken_l",
    "topics",
    "updated"
  ],
  "onet-20557-prepare-edit-organizational-publications-employee": [
    "articles",
    "edited",
    "pages",
    "typos"
  ],
  "onet-21184-log-store-exhibits-court-proceedings": [
    "exhibits",
    "logged",
    "missing",
    "sealed"
  ],
  "onet-22526-establish-pace-programs-sequences-scenes": [
    "cuts",
    "run_sec",
    "scenes",
    "slot_sec"
  ],
  "onet-22539-write-submit-proposals-bid-contracts": [
    "bid_usd",
    "cap_usd",
    "met_r",
    "reqs"
  ],
  "onet-22549-voices-instruments-harmonic-structures-rhythms": [
    "bars",
    "beats",
    "bpm",
    "voices"
  ],
  "onet-22554-write-musical-scores-orchestras-bands": [
    "errs",
    "meas",
    "parts_ok",
    "staves"
  ],
  "onet-22568-create-original-musical-forms-write": [
    "bars",
    "sects",
    "target_b",
    "themes"
  ],
  "onet-22625-examine-news-local-national-international": [
    "flagged",
    "slots",
    "vetted",
    "wires"
  ],
  "onet-22639-report-specialized-fields-medicine-green": [
    "cited",
    "errors",
    "reviews",
    "studies"
  ],
  "onet-22642-check-reference-books-news-files": [
    "books",
    "facts",
    "matched",
    "stale_r"
  ],
  "onet-22650-write-online-blog-entries-address": [
    "broken",
    "links",
    "min_w",
    "words"
  ],
  "onet-22657-write-articles-bulletins-sales-letters": [
    "approved",
    "avg_w",
    "cap_w",
    "drafts"
  ],
  "onet-22660-review-advertising-trends-consumer-surveys": [
    "min_n",
    "pos_r",
    "resp",
    "valid_r"
  ],
  "onet-23995-research-health-safety-code-requirements": [
    "checked",
    "clauses",
    "pages",
    "viols"
  ],
  "onet-3966-organize-material-complete-writing-assignment": [
    "grouped",
    "notes",
    "sects",
    "words"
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

    def fn_render_mid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items"], 1, 50000)
        ix = u.int_in(d["indexed"], 0, 50000)
        dp = u.int_in(d["dups"], 0, 50000)
        bn = u.int_in(d["bins"], 1, 5000)
        if None in (it, ix, dp, bn) or ix > it:
            return u.inv(tid, "bad_input")
        ibps = u.div_he(ix * 10000, it)
        pb = u.div_he(ix, bn)
        return {
            "task_id": tid,
            "status": "valid",
            "idx_bps": ibps,
            "per_bin": pb,
            "idx_ready": ix == it and dp == 0,
        }

    def fn_render_sdr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sh = u.int_in(d["sheets"], 1, 5000)
        cl = u.int_in(d["cleared"], 0, 5000)
        rf = u.int_in(d["rfis"], 0, 5000)
        hc = u.int_in(d["hold_cnt"], 0, 5000)
        if None in (sh, cl, rf, hc) or cl > sh:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cl * 10000, sh)
        rm = sh - cl
        return {
            "task_id": tid,
            "status": "valid",
            "clear_bps": cbps,
            "rem_sheets": rm,
            "fab_ok": rm == 0 and hc == 0,
        }

    def fn_render_cad(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ly = u.int_in(d["layers"], 1, 1000)
        bl = u.int_in(d["blocks"], 1, 100000)
        cl = u.int_in(d["clash"], 0, 50000)
        sc = u.int_in(d["scale_n"], 1, 10000)
        if None in (ly, bl, cl, sc):
            return u.inv(tid, "bad_input")
        bp = u.div_he(bl, ly)
        return {
            "task_id": tid,
            "status": "valid",
            "blk_per_lyr": bp,
            "clash_cnt": cl,
            "model_ok": cl == 0,
        }

    def fn_render_ttr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sr = u.int_in(d["sources"], 1, 50000)
        br = u.int_in(d["briefs"], 1, 5000)
        pl = u.int_in(d["pilots"], 1, 5000)
        ad = u.int_in(d["adopt_n"], 0, 5000)
        if None in (sr, br, pl, ad) or ad > pl:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ad * 10000, pl)
        sp = u.div_he(sr, br)
        return {
            "task_id": tid,
            "status": "valid",
            "adopt_bps": abps,
            "src_per_brf": sp,
            "strong": abps >= 5000,
        }

    def fn_render_hdp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tp = u.int_in(d["topics"], 1, 50000)
        up = u.int_in(d["updated"], 0, 50000)
        bl = u.int_in(d["broken_l"], 0, 50000)
        av = u.int_in(d["avg_s"], 10, 3600)
        if None in (tp, up, bl, av) or up > tp:
            return u.inv(tid, "bad_input")
        ubps = u.div_he(up * 10000, tp)
        st = tp - up
        return {
            "task_id": tid,
            "status": "valid",
            "upd_bps": ubps,
            "stale_cnt": st,
            "help_ok": st == 0 and bl == 0,
        }

    RENDER_FNS = {
        "onet-1795-read-material-index-arrange-them": fn_render_mid,
        "onet-18520-review-detail-shop-drawings-construction": fn_render_sdr,
        "onet-18521-use-computer-aided-drafting-cad": fn_render_cad,
        "onet-20242-research-current-trends-new-technology": fn_render_ttr,
        "onet-20243-develop-maintain-online-help-documentation": fn_render_hdp,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_opb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ar = u.int_in(d["articles"], 1, 5000)
        ed = u.int_in(d["edited"], 0, 5000)
        ty = u.int_in(d["typos"], 0, 50000)
        pg = u.int_in(d["pages"], 1, 5000)
        if None in (ar, ed, ty, pg) or ed > ar:
            return u.inv(tid, "bad_input")
        ebps = u.div_he(ed * 10000, ar)
        pp = u.div_he(pg * 100, ar)
        return {
            "task_id": tid,
            "status": "valid",
            "edit_bps": ebps,
            "pg_x100": pp,
            "pub_ready": ed == ar and ty == 0,
        }

    def fn_render_exh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ex = u.int_in(d["exhibits"], 1, 50000)
        lg = u.int_in(d["logged"], 0, 50000)
        sl = u.int_in(d["sealed"], 0, 50000)
        ms = u.int_in(d["missing"], 0, 50000)
        if None in (ex, lg, sl, ms) or lg + ms != ex or sl > lg:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lg * 10000, ex)
        return {
            "task_id": tid,
            "status": "valid",
            "log_bps": lbps,
            "unsealed": lg - sl,
            "custody_ok": ms == 0 and sl == lg,
        }

    def fn_render_spc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["scenes"], 1, 5000)
        rs = u.int_in(d["run_sec"], 10, 50000)
        ss = u.int_in(d["slot_sec"], 10, 50000)
        ct = u.int_in(d["cuts"], 0, 50000)
        if None in (sc, rs, ss, ct):
            return u.inv(tid, "bad_input")
        av = u.div_he(rs, sc)
        df = ss - rs
        return {
            "task_id": tid,
            "status": "valid",
            "avg_sec": av,
            "diff_sec": df,
            "fits_slot": df >= 0,
        }

    def fn_render_bpr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs"], 1, 5000)
        mr = u.int_in(d["met_r"], 0, 5000)
        bu = u.int_in(d["bid_usd"], 100, 10**8)
        cu = u.int_in(d["cap_usd"], 100, 10**8)
        if None in (rq, mr, bu, cu) or mr > rq:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(mr * 10000, rq)
        mg = cu - bu
        return {
            "task_id": tid,
            "status": "valid",
            "req_bps": rbps,
            "margin_usd": mg,
            "sub_ready": mr == rq and mg >= 0,
        }

    def fn_render_hrm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        br = u.int_in(d["bars"], 1, 5000)
        bt = u.int_in(d["beats"], 2, 12)
        bp = u.int_in(d["bpm"], 30, 300)
        vc = u.int_in(d["voices"], 1, 64)
        if None in (br, bt, bp, vc):
            return u.inv(tid, "bad_input")
        tb = br * bt
        ds = u.div_he(tb * 60, bp)
        return {
            "task_id": tid,
            "status": "valid",
            "total_beats": tb,
            "dur_sec": ds,
            "dense": vc >= 4,
        }

    RENDER_FNS = {
        "onet-20557-prepare-edit-organizational-publications-employee": fn_render_opb,
        "onet-21184-log-store-exhibits-court-proceedings": fn_render_exh,
        "onet-22526-establish-pace-programs-sequences-scenes": fn_render_spc,
        "onet-22539-write-submit-proposals-bid-contracts": fn_render_bpr,
        "onet-22549-voices-instruments-harmonic-structures-rhythms": fn_render_hrm,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_msc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["staves"], 1, 120)
        ms = u.int_in(d["meas"], 1, 5000)
        po = u.int_in(d["parts_ok"], 0, 120)
        er = u.int_in(d["errs"], 0, 5000)
        if None in (st, ms, po, er) or po > st:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(po * 10000, st)
        tb = st * ms
        return {
            "task_id": tid,
            "status": "valid",
            "part_bps": pbps,
            "total_bars": tb,
            "score_ok": po == st and er == 0,
        }

    def fn_render_mfr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        th = u.int_in(d["themes"], 1, 64)
        sc = u.int_in(d["sects"], 1, 64)
        br = u.int_in(d["bars"], 4, 5000)
        tb = u.int_in(d["target_b"], 4, 5000)
        if None in (th, sc, br, tb):
            return u.inv(tid, "bad_input")
        bs = u.div_he(br, sc)
        gb = tb - br
        return {
            "task_id": tid,
            "status": "valid",
            "bars_sect": bs,
            "gap_bars": gb,
            "len_ok": abs(gb) <= 8,
        }

    def fn_render_nwx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wr = u.int_in(d["wires"], 1, 50000)
        vt = u.int_in(d["vetted"], 0, 50000)
        fl = u.int_in(d["flagged"], 0, 50000)
        sl = u.int_in(d["slots"], 1, 5000)
        if None in (wr, vt, fl, sl) or vt + fl > wr:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vt * 10000, wr)
        return {
            "task_id": tid,
            "status": "valid",
            "vet_bps": vbps,
            "spare_st": vt - sl,
            "fill_ok": vt >= sl and fl == 0,
        }

    def fn_render_srp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["studies"], 1, 5000)
        ct = u.int_in(d["cited"], 0, 5000)
        rv = u.int_in(d["reviews"], 0, 500)
        er = u.int_in(d["errors"], 0, 5000)
        if None in (st, ct, rv, er) or ct > st:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ct * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "cite_bps": cbps,
            "uncited": st - ct,
            "rigor_ok": rv >= 2 and er == 0,
        }

    def fn_render_rck(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["facts"], 1, 50000)
        mt = u.int_in(d["matched"], 0, 50000)
        sr = u.int_in(d["stale_r"], 0, 50000)
        bk = u.int_in(d["books"], 1, 5000)
        if None in (fc, mt, sr, bk) or mt > fc:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mt * 10000, fc)
        un = fc - mt
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "unmatched": un,
            "ref_ok": un == 0 and sr == 0,
        }

    RENDER_FNS = {
        "onet-22554-write-musical-scores-orchestras-bands": fn_render_msc,
        "onet-22568-create-original-musical-forms-write": fn_render_mfr,
        "onet-22625-examine-news-local-national-international": fn_render_nwx,
        "onet-22639-report-specialized-fields-medicine-green": fn_render_srp,
        "onet-22642-check-reference-books-news-files": fn_render_rck,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_blg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wd = u.int_in(d["words"], 50, 50000)
        mw = u.int_in(d["min_w"], 50, 20000)
        lk = u.int_in(d["links"], 0, 5000)
        br = u.int_in(d["broken"], 0, 5000)
        if None in (wd, mw, lk, br) or br > lk:
            return u.inv(tid, "bad_input")
        rm = u.div_he(wd, 200)
        wm = wd - mw
        return {
            "task_id": tid,
            "status": "valid",
            "read_min": rm,
            "word_margin": wm,
            "post_ok": wm >= 0 and br == 0,
        }

    def fn_render_abu(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["drafts"], 1, 5000)
        ap = u.int_in(d["approved"], 0, 5000)
        aw = u.int_in(d["avg_w"], 50, 20000)
        cw = u.int_in(d["cap_w"], 50, 20000)
        if None in (dr, ap, aw, cw) or ap > dr:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ap * 10000, dr)
        uc = aw <= cw
        return {
            "task_id": tid,
            "status": "valid",
            "app_bps": abps,
            "under_cap": uc,
            "copy_ready": ap == dr and uc,
        }

    def fn_render_asv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rs = u.int_in(d["resp"], 1, 500000)
        vr = u.int_in(d["valid_r"], 1, 500000)
        pr = u.int_in(d["pos_r"], 0, 500000)
        mn = u.int_in(d["min_n"], 1, 500000)
        if None in (rs, vr, pr, mn) or vr > rs or pr > vr:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vr * 10000, rs)
        pbps = u.div_he(pr * 10000, vr)
        return {
            "task_id": tid,
            "status": "valid",
            "valid_bps": vbps,
            "pos_bps": pbps,
            "sig_ok": vr >= mn,
        }

    def fn_render_hsc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clauses"], 1, 50000)
        ck = u.int_in(d["checked"], 0, 50000)
        vl = u.int_in(d["viols"], 0, 50000)
        pg = u.int_in(d["pages"], 1, 5000)
        if None in (cl, ck, vl, pg) or ck > cl:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ck * 10000, cl)
        op = cl - ck
        return {
            "task_id": tid,
            "status": "valid",
            "check_bps": cbps,
            "open_clauses": op,
            "compliant": op == 0 and vl == 0,
        }

    def fn_render_wog(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nt = u.int_in(d["notes"], 1, 50000)
        gp = u.int_in(d["grouped"], 0, 50000)
        sc = u.int_in(d["sects"], 1, 500)
        wd = u.int_in(d["words"], 100, 500000)
        if None in (nt, gp, sc, wd) or gp > nt:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(gp * 10000, nt)
        ws = u.div_he(wd, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "group_bps": gbps,
            "words_sect": ws,
            "outline_ok": gp == nt,
        }

    RENDER_FNS = {
        "onet-22650-write-online-blog-entries-address": fn_render_blg,
        "onet-22657-write-articles-bulletins-sales-letters": fn_render_abu,
        "onet-22660-review-advertising-trends-consumer-surveys": fn_render_asv,
        "onet-23995-research-health-safety-code-requirements": fn_render_hsc,
        "onet-3966-organize-material-complete-writing-assignment": fn_render_wog,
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
