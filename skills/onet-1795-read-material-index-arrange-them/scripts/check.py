#!/usr/bin/env python3
"""Clean-room independent verifier for onet-1795-read-material-index-arrange-them."""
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

    def fn_check_mid(tid, d, u):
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
        i = u.int_in(d["items"], 1, 50000)
        x = u.int_in(d["indexed"], 0, 50000)
        dp = u.int_in(d["dups"], 0, 50000)
        b = u.int_in(d["bins"], 1, 5000)
        if any(v is None for v in (i, x, dp, b)) or x > i:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["idx_bps"] = rhe(x * 10000, i)
        res["per_bin"] = rhe(x, b)
        res["idx_ready"] = (x == i) and (dp == 0)
        return res

    def fn_check_sdr(tid, d, u):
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
        s = u.int_in(d["sheets"], 1, 5000)
        c = u.int_in(d["cleared"], 0, 5000)
        r = u.int_in(d["rfis"], 0, 5000)
        h = u.int_in(d["hold_cnt"], 0, 5000)
        if any(v is None for v in (s, c, r, h)) or c > s:
            return u.inv(tid, "bad_input")
        left = s - c
        out = {"task_id": tid, "status": "valid"}
        out["clear_bps"] = rhe(c * 10000, s)
        out["rem_sheets"] = left
        out["fab_ok"] = (left == 0) and (h == 0)
        return out

    def fn_check_cad(tid, d, u):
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
        l = u.int_in(d["layers"], 1, 1000)
        b = u.int_in(d["blocks"], 1, 100000)
        c = u.int_in(d["clash"], 0, 50000)
        s = u.int_in(d["scale_n"], 1, 10000)
        if any(v is None for v in (l, b, c, s)):
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["blk_per_lyr"] = rhe(b, l)
        res["clash_cnt"] = c
        res["model_ok"] = c == 0
        return res

    def fn_check_ttr(tid, d, u):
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
        s = u.int_in(d["sources"], 1, 50000)
        b = u.int_in(d["briefs"], 1, 5000)
        p = u.int_in(d["pilots"], 1, 5000)
        a = u.int_in(d["adopt_n"], 0, 5000)
        if any(v is None for v in (s, b, p, a)) or a > p:
            return u.inv(tid, "bad_input")
        rate = rhe(a * 10000, p)
        out = {"task_id": tid, "status": "valid"}
        out["adopt_bps"] = rate
        out["src_per_brf"] = rhe(s, b)
        out["strong"] = rate >= 5000
        return out

    def fn_check_hdp(tid, d, u):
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
        t = u.int_in(d["topics"], 1, 50000)
        p = u.int_in(d["updated"], 0, 50000)
        b = u.int_in(d["broken_l"], 0, 50000)
        s = u.int_in(d["avg_s"], 10, 3600)
        if any(v is None for v in (t, p, b, s)) or p > t:
            return u.inv(tid, "bad_input")
        rem = t - p
        res = {"task_id": tid, "status": "valid"}
        res["upd_bps"] = rhe(p * 10000, t)
        res["stale_cnt"] = rem
        res["help_ok"] = (rem == 0) and (b == 0)
        return res

    CHECK_FNS = {
        "onet-1795-read-material-index-arrange-them": fn_check_mid,
        "onet-18520-review-detail-shop-drawings-construction": fn_check_sdr,
        "onet-18521-use-computer-aided-drafting-cad": fn_check_cad,
        "onet-20242-research-current-trends-new-technology": fn_check_ttr,
        "onet-20243-develop-maintain-online-help-documentation": fn_check_hdp,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_opb(tid, d, u):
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
        a = u.int_in(d["articles"], 1, 5000)
        e = u.int_in(d["edited"], 0, 5000)
        t = u.int_in(d["typos"], 0, 50000)
        p = u.int_in(d["pages"], 1, 5000)
        if any(v is None for v in (a, e, t, p)) or e > a:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["edit_bps"] = rhe(e * 10000, a)
        res["pg_x100"] = rhe(p * 100, a)
        res["pub_ready"] = (e == a) and (t == 0)
        return res

    def fn_check_exh(tid, d, u):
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
        e = u.int_in(d["exhibits"], 1, 50000)
        l = u.int_in(d["logged"], 0, 50000)
        s = u.int_in(d["sealed"], 0, 50000)
        m = u.int_in(d["missing"], 0, 50000)
        if any(v is None for v in (e, l, s, m)) or l + m != e or s > l:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["log_bps"] = rhe(l * 10000, e)
        out["unsealed"] = l - s
        out["custody_ok"] = (m == 0) and (s == l)
        return out

    def fn_check_spc(tid, d, u):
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
        s = u.int_in(d["scenes"], 1, 5000)
        r = u.int_in(d["run_sec"], 10, 50000)
        sl = u.int_in(d["slot_sec"], 10, 50000)
        c = u.int_in(d["cuts"], 0, 50000)
        if any(v is None for v in (s, r, sl, c)):
            return u.inv(tid, "bad_input")
        rem = sl - r
        res = {"task_id": tid, "status": "valid"}
        res["avg_sec"] = rhe(r, s)
        res["diff_sec"] = rem
        res["fits_slot"] = r <= sl
        return res

    def fn_check_bpr(tid, d, u):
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
        r = u.int_in(d["reqs"], 1, 5000)
        m = u.int_in(d["met_r"], 0, 5000)
        b = u.int_in(d["bid_usd"], 100, 10**8)
        c = u.int_in(d["cap_usd"], 100, 10**8)
        if any(v is None for v in (r, m, b, c)) or m > r:
            return u.inv(tid, "bad_input")
        diff = c - b
        out = {"task_id": tid, "status": "valid"}
        out["req_bps"] = rhe(m * 10000, r)
        out["margin_usd"] = diff
        out["sub_ready"] = (m == r) and (b <= c)
        return out

    def fn_check_hrm(tid, d, u):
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
        br = u.int_in(d["bars"], 1, 5000)
        bt = u.int_in(d["beats"], 2, 12)
        bp = u.int_in(d["bpm"], 30, 300)
        vc = u.int_in(d["voices"], 1, 64)
        if any(v is None for v in (br, bt, bp, vc)):
            return u.inv(tid, "bad_input")
        tot = bt * br
        res = {"task_id": tid, "status": "valid"}
        res["total_beats"] = tot
        res["dur_sec"] = rhe(tot * 60, bp)
        res["dense"] = vc >= 4
        return res

    CHECK_FNS = {
        "onet-20557-prepare-edit-organizational-publications-employee": fn_check_opb,
        "onet-21184-log-store-exhibits-court-proceedings": fn_check_exh,
        "onet-22526-establish-pace-programs-sequences-scenes": fn_check_spc,
        "onet-22539-write-submit-proposals-bid-contracts": fn_check_bpr,
        "onet-22549-voices-instruments-harmonic-structures-rhythms": fn_check_hrm,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_msc(tid, d, u):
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
        s = u.int_in(d["staves"], 1, 120)
        m = u.int_in(d["meas"], 1, 5000)
        p = u.int_in(d["parts_ok"], 0, 120)
        e = u.int_in(d["errs"], 0, 5000)
        if any(v is None for v in (s, m, p, e)) or p > s:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["part_bps"] = rhe(p * 10000, s)
        res["total_bars"] = m * s
        res["score_ok"] = (p == s) and (e == 0)
        return res

    def fn_check_mfr(tid, d, u):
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
        t = u.int_in(d["themes"], 1, 64)
        s = u.int_in(d["sects"], 1, 64)
        b = u.int_in(d["bars"], 4, 5000)
        tg = u.int_in(d["target_b"], 4, 5000)
        if any(v is None for v in (t, s, b, tg)):
            return u.inv(tid, "bad_input")
        df = tg - b
        ad = df if df >= 0 else -df
        out = {"task_id": tid, "status": "valid"}
        out["bars_sect"] = rhe(b, s)
        out["gap_bars"] = df
        out["len_ok"] = ad <= 8
        return out

    def fn_check_nwx(tid, d, u):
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
        w = u.int_in(d["wires"], 1, 50000)
        v = u.int_in(d["vetted"], 0, 50000)
        f = u.int_in(d["flagged"], 0, 50000)
        s = u.int_in(d["slots"], 1, 5000)
        if any(x is None for x in (w, v, f, s)) or v + f > w:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["vet_bps"] = rhe(v * 10000, w)
        res["spare_st"] = v - s
        res["fill_ok"] = (v >= s) and (f == 0)
        return res

    def fn_check_srp(tid, d, u):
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
        s = u.int_in(d["studies"], 1, 5000)
        c = u.int_in(d["cited"], 0, 5000)
        r = u.int_in(d["reviews"], 0, 500)
        e = u.int_in(d["errors"], 0, 5000)
        if any(v is None for v in (s, c, r, e)) or c > s:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["cite_bps"] = rhe(c * 10000, s)
        out["uncited"] = s - c
        out["rigor_ok"] = (r >= 2) and (e == 0)
        return out

    def fn_check_rck(tid, d, u):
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
        f = u.int_in(d["facts"], 1, 50000)
        m = u.int_in(d["matched"], 0, 50000)
        s = u.int_in(d["stale_r"], 0, 50000)
        b = u.int_in(d["books"], 1, 5000)
        if any(v is None for v in (f, m, s, b)) or m > f:
            return u.inv(tid, "bad_input")
        rem = f - m
        res = {"task_id": tid, "status": "valid"}
        res["match_bps"] = rhe(m * 10000, f)
        res["unmatched"] = rem
        res["ref_ok"] = (rem == 0) and (s == 0)
        return res

    CHECK_FNS = {
        "onet-22554-write-musical-scores-orchestras-bands": fn_check_msc,
        "onet-22568-create-original-musical-forms-write": fn_check_mfr,
        "onet-22625-examine-news-local-national-international": fn_check_nwx,
        "onet-22639-report-specialized-fields-medicine-green": fn_check_srp,
        "onet-22642-check-reference-books-news-files": fn_check_rck,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_blg(tid, d, u):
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
        w = u.int_in(d["words"], 50, 50000)
        m = u.int_in(d["min_w"], 50, 20000)
        l = u.int_in(d["links"], 0, 5000)
        b = u.int_in(d["broken"], 0, 5000)
        if any(v is None for v in (w, m, l, b)) or b > l:
            return u.inv(tid, "bad_input")
        diff = w - m
        res = {"task_id": tid, "status": "valid"}
        res["read_min"] = rhe(w, 200)
        res["word_margin"] = diff
        res["post_ok"] = (w >= m) and (b == 0)
        return res

    def fn_check_abu(tid, d, u):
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
        dr = u.int_in(d["drafts"], 1, 5000)
        ap = u.int_in(d["approved"], 0, 5000)
        aw = u.int_in(d["avg_w"], 50, 20000)
        cw = u.int_in(d["cap_w"], 50, 20000)
        if any(v is None for v in (dr, ap, aw, cw)) or ap > dr:
            return u.inv(tid, "bad_input")
        ok_l = aw <= cw
        out = {"task_id": tid, "status": "valid"}
        out["app_bps"] = rhe(ap * 10000, dr)
        out["under_cap"] = ok_l
        out["copy_ready"] = (ap == dr) and ok_l
        return out

    def fn_check_asv(tid, d, u):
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
        r = u.int_in(d["resp"], 1, 500000)
        v = u.int_in(d["valid_r"], 1, 500000)
        p = u.int_in(d["pos_r"], 0, 500000)
        m = u.int_in(d["min_n"], 1, 500000)
        if any(x is None for x in (r, v, p, m)) or v > r or p > v:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["valid_bps"] = rhe(v * 10000, r)
        res["pos_bps"] = rhe(p * 10000, v)
        res["sig_ok"] = v >= m
        return res

    def fn_check_hsc(tid, d, u):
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
        c = u.int_in(d["clauses"], 1, 50000)
        k = u.int_in(d["checked"], 0, 50000)
        v = u.int_in(d["viols"], 0, 50000)
        p = u.int_in(d["pages"], 1, 5000)
        if any(x is None for x in (c, k, v, p)) or k > c:
            return u.inv(tid, "bad_input")
        rem = c - k
        out = {"task_id": tid, "status": "valid"}
        out["check_bps"] = rhe(k * 10000, c)
        out["open_clauses"] = rem
        out["compliant"] = (rem == 0) and (v == 0)
        return out

    def fn_check_wog(tid, d, u):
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
        n = u.int_in(d["notes"], 1, 50000)
        g = u.int_in(d["grouped"], 0, 50000)
        s = u.int_in(d["sects"], 1, 500)
        w = u.int_in(d["words"], 100, 500000)
        if any(v is None for v in (n, g, s, w)) or g > n:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["group_bps"] = rhe(g * 10000, n)
        res["words_sect"] = rhe(w, s)
        res["outline_ok"] = g == n
        return res

    CHECK_FNS = {
        "onet-22650-write-online-blog-entries-address": fn_check_blg,
        "onet-22657-write-articles-bulletins-sales-letters": fn_check_abu,
        "onet-22660-review-advertising-trends-consumer-surveys": fn_check_asv,
        "onet-23995-research-health-safety-code-requirements": fn_check_hsc,
        "onet-3966-organize-material-complete-writing-assignment": fn_check_wog,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Read material to determine index items and arrange them alphabetically or topically": "onet-1795-read-material-index-arrange-them",
  "Review and detail shop drawings for construction plans": "onet-18520-review-detail-shop-drawings-construction",
  "Use computer-aided drafting (CAD) and related software to produce construction documents": "onet-18521-use-computer-aided-drafting-cad",
  "Research current trends and new technology": "onet-20242-research-current-trends-new-technology",
  "Develop or maintain online help documentation": "onet-20243-develop-maintain-online-help-documentation",
  "Prepare or edit organizational publications": "onet-20557-prepare-edit-organizational-publications-employee",
  "Log and store exhibits from court proceedings": "onet-21184-log-store-exhibits-court-proceedings",
  "Establish pace of programs and sequences of scenes according to time requirements and cast and set accessibility": "onet-22526-establish-pace-programs-sequences-scenes",
  "Write and submit proposals to bid on contracts for projects": "onet-22539-write-submit-proposals-bid-contracts",
  "Determine voices, instruments, harmonic structures, rhythms, tempos": "onet-22549-voices-instruments-harmonic-structures-rhythms",
  "Write musical scores for orchestras, bands, choral groups, or individual instrumentalists or vocalists": "onet-22554-write-musical-scores-orchestras-bands",
  "Create original musical forms, or write within circumscribed musical forms such as sonatas, symphonies, or operas": "onet-22568-create-original-musical-forms-write",
  "Examine news items of local, national, and international significance to determine topics to address": "onet-22625-examine-news-local-national-international",
  "Report on specialized fields such as medicine, green technology, environmental issues, science, politics, sports": "onet-22639-report-specialized-fields-medicine-green",
  "Check reference materials, such as books, news files, or public records, to obtain relevant facts": "onet-22642-check-reference-books-news-files",
  "Write online blog entries that address news developments or offer additional information, opinions": "onet-22650-write-online-blog-entries-address",
  "Write articles, bulletins, sales letters, speeches, and other related informative": "onet-22657-write-articles-bulletins-sales-letters",
  "Review advertising trends, consumer surveys": "onet-22660-review-advertising-trends-consumer-surveys",
  "Research health and safety code requirements to inform design": "onet-23995-research-health-safety-code-requirements",
  "Organize material and complete writing assignment according to set standards regarding order, clarity": "onet-3966-organize-material-complete-writing-assignment"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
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
