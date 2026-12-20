#!/usr/bin/env python3
"""Clean-room independent verifier for archive-listing-index."""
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
  "archive-listing-index": "archive-listing-index",
  "bookmark-dedupe-sort": "bookmark-dedupe-sort",
  "browser-tabs-group": "browser-tabs-group",
  "chat-archive-topic-index": "chat-archive-topic-index",
  "cloud-drive-stale-audit": "cloud-drive-stale-audit",
  "disk-bloat-triage": "disk-bloat-triage",
  "downloads-inbox-sweep": "downloads-inbox-sweep",
  "duplicate-file-resolve": "duplicate-file-resolve",
  "ebook-calibre-organize": "ebook-calibre-organize",
  "file-organize-plan": "file-organize-plan",
  "github-stars-taxonomy": "github-stars-taxonomy",
  "opml-podcast-sort": "opml-podcast-sort",
  "password-meta-audit": "password-meta-audit",
  "plex-media-rename": "plex-media-rename",
  "std-anki-apkg-deck-tag-normalize": "std-anki-apkg-deck-tag-normalize",
  "std-api-webhook-delivery-dedupe": "std-api-webhook-delivery-dedupe",
  "std-archive-checksum-tree-diff": "std-archive-checksum-tree-diff",
  "std-asset-naming-regex-enforce": "std-asset-naming-regex-enforce",
  "std-bagit-rfc8493-manifest-lint": "std-bagit-rfc8493-manifest-lint",
  "std-bookmark-html-netscape-clean": "std-bookmark-html-netscape-clean"
}
REQ_FIELDS = {
  "archive-listing-index": [
    "entries"
  ],
  "bookmark-dedupe-sort": [
    "bookmarks"
  ],
  "browser-tabs-group": [
    "tabs_n",
    "dup_n",
    "grps_n",
    "max_tab"
  ],
  "chat-archive-topic-index": [
    "msgs_n",
    "urls_n",
    "top_n",
    "min_msg"
  ],
  "cloud-drive-stale-audit": [
    "files_n",
    "stl_n",
    "mb_tot",
    "mb_stl"
  ],
  "disk-bloat-triage": [
    "tot_mb",
    "cch_mb",
    "usr_mb",
    "targ_mb"
  ],
  "downloads-inbox-sweep": [
    "files_n",
    "typ_n",
    "unk_n",
    "max_unk"
  ],
  "duplicate-file-resolve": [
    "clst_n",
    "files_n",
    "dup_mb",
    "tot_mb"
  ],
  "ebook-calibre-organize": [
    "books_n",
    "auth_ok",
    "ser_ok",
    "min_bps"
  ],
  "file-organize-plan": [
    "moves_n",
    "coll_n",
    "dirs_n",
    "max_mv"
  ],
  "github-stars-taxonomy": [
    "repos_n",
    "cat_n",
    "arch_n",
    "min_bps"
  ],
  "opml-podcast-sort": [
    "feeds"
  ],
  "password-meta-audit": [
    "ents_n",
    "stale_n",
    "dup_dom",
    "max_bad"
  ],
  "plex-media-rename": [
    "files"
  ],
  "std-anki-apkg-deck-tag-normalize": [
    "notes"
  ],
  "std-api-webhook-delivery-dedupe": [
    "evts_n",
    "uniq_n",
    "ooo_n",
    "max_ooo"
  ],
  "std-archive-checksum-tree-diff": [
    "old_n",
    "same_n",
    "ren_n",
    "chg_n"
  ],
  "std-asset-naming-regex-enforce": [
    "assets",
    "allowed_exts"
  ],
  "std-bagit-rfc8493-manifest-lint": [
    "ox_cnt",
    "act_cnt",
    "ox_kb",
    "act_kb"
  ],
  "std-bookmark-html-netscape-clean": [
    "html"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "archive-listing-index": [
    "entries"
  ],
  "bookmark-dedupe-sort": [
    "bookmarks"
  ],
  "browser-tabs-group": [
    "dup_n",
    "grps_n",
    "max_tab",
    "tabs_n"
  ],
  "chat-archive-topic-index": [
    "min_msg",
    "msgs_n",
    "top_n",
    "urls_n"
  ],
  "cloud-drive-stale-audit": [
    "files_n",
    "mb_stl",
    "mb_tot",
    "stl_n"
  ],
  "disk-bloat-triage": [
    "cch_mb",
    "targ_mb",
    "tot_mb",
    "usr_mb"
  ],
  "downloads-inbox-sweep": [
    "files_n",
    "max_unk",
    "typ_n",
    "unk_n"
  ],
  "duplicate-file-resolve": [
    "clst_n",
    "dup_mb",
    "files_n",
    "tot_mb"
  ],
  "ebook-calibre-organize": [
    "auth_ok",
    "books_n",
    "min_bps",
    "ser_ok"
  ],
  "file-organize-plan": [
    "coll_n",
    "dirs_n",
    "max_mv",
    "moves_n"
  ],
  "github-stars-taxonomy": [
    "arch_n",
    "cat_n",
    "min_bps",
    "repos_n"
  ],
  "opml-podcast-sort": [
    "feeds"
  ],
  "password-meta-audit": [
    "dup_dom",
    "ents_n",
    "max_bad",
    "stale_n"
  ],
  "plex-media-rename": [
    "files"
  ],
  "std-anki-apkg-deck-tag-normalize": [
    "notes"
  ],
  "std-api-webhook-delivery-dedupe": [
    "evts_n",
    "max_ooo",
    "ooo_n",
    "uniq_n"
  ],
  "std-archive-checksum-tree-diff": [
    "chg_n",
    "old_n",
    "ren_n",
    "same_n"
  ],
  "std-asset-naming-regex-enforce": [
    "allowed_exts",
    "assets"
  ],
  "std-bagit-rfc8493-manifest-lint": [
    "act_cnt",
    "act_kb",
    "ox_cnt",
    "ox_kb"
  ],
  "std-bookmark-html-netscape-clean": [
    "html"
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
        "arc_idx": "archive-listing-index",
        "bmk_dup": "bookmark-dedupe-sort",
        "tab_grp": "browser-tabs-group",
        "cht_idx": "chat-archive-topic-index",
        "cld_stl": "cloud-drive-stale-audit",
    }

    def fn_check_arc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["entries"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 30:
            return u.inv(tid, "bad_input")
        c_ext = {"py", "js", "ts", "go", "rs", "c", "h", "sh"}
        d_ext = {"md", "txt", "pdf", "rst", "html"}
        m_ext = {"png", "jpg", "jpeg", "webp", "svg", "mp4", "mp3"}
        counts = {"code": 0, "docs": 0, "media": 0, "other": 0}
        bad_p = set()
        sum_c = sum_r = 0
        for item in arr:
            st = u.str_id(item, 120)
            if st is None:
                return u.inv(tid, "bad_ent")
            ps = [x.strip() for x in st.split("|")]
            if len(ps) != 3 or not ps[0] or not u.digits(ps[1]) or not u.digits(ps[2]):
                return u.inv(tid, "bad_ent")
            c_v, r_v = int(ps[1]), int(ps[2])
            if c_v == 0 or r_v == 0:
                return u.inv(tid, "bad_ent")
            sum_c += c_v
            sum_r += r_v
            p_norm = ps[0].replace("\\", "/")
            if p_norm.startswith("/") or (len(p_norm) >= 2 and p_norm[0].isalpha() and p_norm[1] == ":") or ".." in p_norm.split("/"):
                bad_p.add(ps[0])
            base = p_norm.rsplit("/", 1)[-1]
            ex = base.rsplit(".", 1)[1].lower() if "." in base else ""
            key = "code" if ex in c_ext else ("docs" if ex in d_ext else ("media" if ex in m_ext else "other"))
            counts[key] += 1
        ratio = u.div_he(100 * sum_r, sum_c)
        up = sorted(bad_p)
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(arr),
            "by_cat": counts,
            "unsafe_paths": up,
            "exp_x100": ratio,
            "safe_ext": len(up) == 0 and ratio <= 2000,
        }

    def fn_check_bmk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["bookmarks"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 25:
            return u.inv(tid, "bad_input")
        urls = set()
        rows = []
        dc = 0
        for item in arr:
            st = u.str_id(item, 140)
            if st is None:
                return u.inv(tid, "bad_bmk")
            ps = [x.strip() for x in st.split("|")]
            if len(ps) != 3 or not ps[0] or not ps[1] or not ps[2].lower().startswith(("http://", "https://")):
                return u.inv(tid, "bad_bmk")
            nu = ps[2].lower().rstrip("/")
            if nu in urls:
                dc += 1
            else:
                urls.add(nu)
                rows.append({"folder": ps[0], "title": ps[1], "url": nu})
        rows.sort(key=lambda r: (r["folder"].lower(), r["title"].lower(), r["url"]))
        flds = sorted({r["folder"] for r in rows})
        return {
            "task_id": tid,
            "status": "valid",
            "input_count": len(arr),
            "unique_count": len(rows),
            "dup_removed": dc,
            "folders": flds,
            "tree": rows,
        }

    def fn_check_tab(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tabs_n"], 1, 5000)
        p = u.int_in(d["dup_n"], 0, 5000)
        g = u.int_in(d["grps_n"], 1, 500)
        m = u.int_in(d["max_tab"], 1, 5000)
        if any(v is None for v in (t, p, g, m)) or p >= t:
            return u.inv(tid, "bad_input")
        rem = t - p
        rt = rhe(rem * 10, g)
        res = {"task_id": tid, "status": "valid"}
        res["uniq_tabs"] = rem
        res["per_grp_x10"] = rt
        res["under_cap"] = m >= rem
        return res

    def fn_check_cht(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["msgs_n"], 1, 10**7)
        r = u.int_in(d["urls_n"], 0, 10**6)
        t = u.int_in(d["top_n"], 1, 5000)
        m = u.int_in(d["min_msg"], 1, 10000)
        if any(v is None for v in (n, r, t, m)):
            return u.inv(tid, "bad_input")
        avg = rhe(n, t)
        pct = rhe(r * 10000, n)
        out = {"task_id": tid, "status": "valid"}
        out["msg_per_top"] = avg
        out["url_bps"] = pct
        out["dense_ok"] = m <= avg
        return out

    def fn_check_cld(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["files_n"], 1, 10**6)
        s = u.int_in(d["stl_n"], 0, 10**6)
        t = u.int_in(d["mb_tot"], 1, 10**8)
        m = u.int_in(d["mb_stl"], 0, 10**8)
        if any(v is None for v in (f, s, t, m)) or s > f or m > t:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, t)
        res = {"task_id": tid, "status": "valid"}
        res["recl_bps"] = rate
        res["act_files"] = f - s
        res["purge_rec"] = 2000 <= rate
        return res

    CHECK_FNS = {
        "archive-listing-index": fn_check_arc,
        "bookmark-dedupe-sort": fn_check_bmk,
        "browser-tabs-group": fn_check_tab,
        "chat-archive-topic-index": fn_check_cht,
        "cloud-drive-stale-audit": fn_check_cld,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "dsk_blt": "disk-bloat-triage",
        "dl_swp": "downloads-inbox-sweep",
        "dup_rsv": "duplicate-file-resolve",
        "ebk_org": "ebook-calibre-organize",
        "fil_pln": "file-organize-plan",
    }

    def fn_check_blt(tid, d, u):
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
        t = u.int_in(d["tot_mb"], 10, 10**8)
        c = u.int_in(d["cch_mb"], 0, 10**8)
        x = u.int_in(d["usr_mb"], 0, 10**8)
        g = u.int_in(d["targ_mb"], 10, 10**8)
        if any(v is None for v in (t, c, x, g)) or c + x > t:
            return u.inv(tid, "bad_input")
        rem = t - c
        rate = rhe(c * 10000, t)
        res = {"task_id": tid, "status": "valid"}
        res["after_mb"] = rem
        res["cache_bps"] = rate
        res["goal_met"] = g >= rem
        return res

    def fn_check_dls(tid, d, u):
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
        f = u.int_in(d["files_n"], 1, 100000)
        t = u.int_in(d["typ_n"], 0, 100000)
        k = u.int_in(d["unk_n"], 0, 100000)
        m = u.int_in(d["max_unk"], 0, 50000)
        if any(v is None for v in (f, t, k, m)) or t + k != f:
            return u.inv(tid, "bad_input")
        pct = rhe(t * 10000, f)
        ex = k - m if k > m else 0
        out = {"task_id": tid, "status": "valid"}
        out["typed_bps"] = pct
        out["over_unk"] = ex
        out["sweep_ok"] = m >= k
        return out

    def fn_check_dup(tid, d, u):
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
        c = u.int_in(d["clst_n"], 1, 100000)
        f = u.int_in(d["files_n"], 2, 500000)
        x = u.int_in(d["dup_mb"], 0, 10**8)
        t = u.int_in(d["tot_mb"], 1, 10**8)
        if any(v is None for v in (c, f, x, t)) or c > f or x > t:
            return u.inv(tid, "bad_input")
        del_n = f - c
        rate = rhe(x * 10000, t)
        res = {"task_id": tid, "status": "valid"}
        res["rem_files"] = del_n
        res["save_bps"] = rate
        res["worth_it"] = (del_n != 0) and (rate >= 500)
        return res

    def fn_check_ebk(tid, d, u):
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
        b = u.int_in(d["books_n"], 1, 100000)
        a = u.int_in(d["auth_ok"], 0, 100000)
        s = u.int_in(d["ser_ok"], 0, 100000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (b, a, s, m)) or a > b or s > b:
            return u.inv(tid, "bad_input")
        ra = rhe(a * 10000, b)
        rs = rhe(s * 10000, b)
        out = {"task_id": tid, "status": "valid"}
        out["auth_bps"] = ra
        out["ser_bps"] = rs
        out["lib_ready"] = m <= ra
        return out

    def fn_check_fpl(tid, d, u):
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
        m = u.int_in(d["moves_n"], 1, 500000)
        c = u.int_in(d["coll_n"], 0, 500000)
        r = u.int_in(d["dirs_n"], 1, 50000)
        x = u.int_in(d["max_mv"], 1, 500000)
        if any(v is None for v in (m, c, r, x)) or c > m:
            return u.inv(tid, "bad_input")
        ok = m - c
        rt = rhe(m * 10, r)
        res = {"task_id": tid, "status": "valid"}
        res["safe_mv"] = ok
        res["mv_dir_x10"] = rt
        res["rev_safe"] = (c == 0) and (x >= m)
        return res

    CHECK_FNS = {
        "disk-bloat-triage": fn_check_blt,
        "downloads-inbox-sweep": fn_check_dls,
        "duplicate-file-resolve": fn_check_dup,
        "ebook-calibre-organize": fn_check_ebk,
        "file-organize-plan": fn_check_fpl,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "gh_tax": "github-stars-taxonomy",
        "opm_srt": "opml-podcast-sort",
        "pwd_aud": "password-meta-audit",
        "plx_rnm": "plex-media-rename",
        "apg_tag": "std-anki-apkg-deck-tag-normalize",
    }

    def fn_check_ght(tid, d, u):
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
        r = u.int_in(d["repos_n"], 1, 50000)
        c = u.int_in(d["cat_n"], 0, 50000)
        a = u.int_in(d["arch_n"], 0, 50000)
        m = u.int_in(d["min_bps"], 100, 10000)
        if any(v is None for v in (r, c, a, m)) or c > r or a > r:
            return u.inv(tid, "bad_input")
        rate = rhe(c * 10000, r)
        res = {"task_id": tid, "status": "valid"}
        res["cat_bps"] = rate
        res["act_repos"] = r - a
        res["tax_ok"] = m <= rate
        return res

    def fn_check_opm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["feeds"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 20:
            return u.inv(tid, "bad_input")
        used = set()
        groups = {}
        dc = 0
        for item in arr:
            st = u.str_id(item, 140)
            if st is None:
                return u.inv(tid, "bad_feed")
            ps = [x.strip() for x in st.split("|")]
            if len(ps) != 3 or not ps[0] or not ps[1] or not ps[2].lower().startswith(("http://", "https://")):
                return u.inv(tid, "bad_feed")
            u_norm = ps[2].lower().rstrip("/")
            if u_norm in used:
                dc += 1
            else:
                used.add(u_norm)
                groups.setdefault(ps[0], []).append((ps[1], u_norm))
        def _esc(val):
            return val.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&apos;").replace('"', "&quot;")
        t_ord = sorted(groups)
        body = []
        for tp in t_ord:
            kids = "".join(f"<outline text='{_esc(a)}' xmlUrl='{_esc(b)}'/>" for a, b in sorted(groups[tp]))
            body.append(f"<outline text='{_esc(tp)}'>{kids}</outline>")
        xml = "<opml version='2.0'><body>" + "".join(body) + "</body></opml>"
        return {
            "task_id": tid,
            "status": "valid",
            "unique_count": len(used),
            "dup_removed": dc,
            "topics": t_ord,
            "opml_xml": xml,
        }

    def fn_check_pwd(tid, d, u):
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
        e = u.int_in(d["ents_n"], 1, 50000)
        s = u.int_in(d["stale_n"], 0, 50000)
        p = u.int_in(d["dup_dom"], 0, 50000)
        m = u.int_in(d["max_bad"], 0, 5000)
        if any(v is None for v in (e, s, p, m)) or s > e or p > e:
            return u.inv(tid, "bad_input")
        tot = p + s
        rate = rhe(s * 10000, e)
        res = {"task_id": tid, "status": "valid"}
        res["risk_cnt"] = tot
        res["stale_bps"] = rate
        res["vault_ok"] = m >= tot
        return res

    def fn_check_plx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["files"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 20:
            return u.inv(tid, "bad_input")
        out_r, bad_f = [], []
        seen_d = []
        for item in arr:
            st = u.str_id(item, 100)
            if st is None or "." not in st:
                return u.inv(tid, "bad_file")
            base, ex = st.rsplit(".", 1)
            ex = ex.lower()
            ws = [w for w in base.replace("_", ".").replace(" ", ".").split(".") if w]
            found = None
            for i, w in enumerate(ws):
                wl = w.lower()
                if len(wl) == 6 and wl[0] == "s" and wl[3] == "e" and u.digits(wl[1:3]) and u.digits(wl[4:6]) and i > 0:
                    nm = " ".join(x.capitalize() for x in ws[:i])
                    found = f"{nm} - S{wl[1:3]}E{wl[4:6]}.{ex}"
                    break
            if found is None:
                for i, w in enumerate(ws):
                    if len(w) == 4 and u.digits(w) and 1900 <= int(w) <= 2099 and i > 0:
                        nm = " ".join(x.capitalize() for x in ws[:i])
                        found = f"{nm} ({w}).{ex}"
                        break
            if found is not None:
                out_r.append(f"{st}->{found}")
                seen_d.append(found)
            else:
                bad_f.append(st)
        has_coll = len(seen_d) != len(set(seen_d))
        bad_f.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "matched_count": len(out_r),
            "renames": out_r,
            "unmatched": bad_f,
            "rename_ok": len(bad_f) == 0 and not has_coll,
        }

    def fn_check_apg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["notes"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 20:
            return u.inv(tid, "bad_input")

        def clean_html(s):
            buf = []
            skip = False
            for c in s:
                if c == "<":
                    skip = True
                elif c == ">":
                    skip = False
                elif not skip:
                    buf.append(c)
            return " ".join("".join(buf).split())

        fset = set()
        out_n = []
        dc = 0
        for item in arr:
            st = u.str_id(item, 140)
            if st is None:
                return u.inv(tid, "bad_note")
            ps = st.split("|")
            if len(ps) != 3:
                return u.inv(tid, "bad_note")
            a, b = clean_html(ps[0]), clean_html(ps[1])
            ts = " ".join(sorted(set(w.lower() for w in ps[2].split() if w)))
            if not a or not b:
                return u.inv(tid, "bad_note")
            if a.lower() in fset:
                dc += 1
            else:
                fset.add(a.lower())
                out_n.append(f"{a}|{b}|{ts}")
        return {
            "task_id": tid,
            "status": "valid",
            "input_count": len(arr),
            "kept_count": len(out_n),
            "dup_removed": dc,
            "cleaned_notes": out_n,
            "deck_clean": dc == 0,
        }

    CHECK_FNS = {
        "github-stars-taxonomy": fn_check_ght,
        "opml-podcast-sort": fn_check_opm,
        "password-meta-audit": fn_check_pwd,
        "plex-media-rename": fn_check_plx,
        "std-anki-apkg-deck-tag-normalize": fn_check_apg,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "whk_dup": "std-api-webhook-delivery-dedupe",
        "chk_dif": "std-archive-checksum-tree-diff",
        "ast_rgx": "std-asset-naming-regex-enforce",
        "bag_lnt": "std-bagit-rfc8493-manifest-lint",
        "net_bmk": "std-bookmark-html-netscape-clean",
    }

    def fn_check_whk(tid, d, u):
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
        e = u.int_in(d["evts_n"], 1, 500000)
        q = u.int_in(d["uniq_n"], 1, 500000)
        o = u.int_in(d["ooo_n"], 0, 500000)
        m = u.int_in(d["max_ooo"], 0, 50000)
        if any(v is None for v in (e, q, o, m)) or q > e or o > q:
            return u.inv(tid, "bad_input")
        dp = e - q
        rate = rhe(dp * 10000, e)
        res = {"task_id": tid, "status": "valid"}
        res["dup_n"] = dp
        res["dup_bps"] = rate
        res["seq_ok"] = m >= o
        return res

    def fn_check_ckd(tid, d, u):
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
        o = u.int_in(d["old_n"], 1, 500000)
        s = u.int_in(d["same_n"], 0, 500000)
        r = u.int_in(d["ren_n"], 0, 500000)
        c = u.int_in(d["chg_n"], 0, 500000)
        if any(v is None for v in (o, s, r, c)) or s + r + c > o:
            return u.inv(tid, "bad_input")
        rem = o - (s + r + c)
        pct = rhe((r + s) * 10000, o)
        out = {"task_id": tid, "status": "valid"}
        out["del_n"] = rem
        out["intact_bps"] = pct
        out["no_data_loss"] = (rem == 0) and (c == 0)
        return out

    def fn_check_asr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        al, el = d["assets"], d["allowed_exts"]
        if type(al) is not list or len(al) == 0 or len(al) > 25 or type(el) is not list or len(el) == 0 or len(el) > 20:
            return u.inv(tid, "bad_input")
        if not all(u.str_id(x, 80) is not None for x in al) or not all(u.str_id(x, 12) is not None for x in el):
            return u.inv(tid, "bad_input")
        ok_e = {x.lower() for x in el}
        ok_c = 0
        bad = []
        for name in al:
            if "." not in name:
                bad.append(f"{name}:no_ext")
            else:
                st, ex = name.rsplit(".", 1)
                if ex.lower() not in ok_e:
                    bad.append(f"{name}:bad_ext")
                elif "_v" not in st or st.rfind("_v") == 0:
                    bad.append(f"{name}:no_ver")
                else:
                    k = st.rfind("_v")
                    head, tail = st[:k], st[k + 2:]
                    if len(tail) < 2 or not u.digits(tail):
                        bad.append(f"{name}:bad_ver")
                    elif head.startswith("_") or head.endswith("_") or "__" in head or any(not (("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_") for ch in head):
                        bad.append(f"{name}:bad_case")
                    else:
                        ok_c += 1
        bad.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "total_assets": len(al),
            "valid_count": ok_c,
            "violations": bad,
            "lint_pass": not bad,
        }

    def fn_check_bag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["ox_cnt"], 1, 500000)
        b = u.int_in(d["act_cnt"], 0, 500000)
        c = u.int_in(d["ox_kb"], 1, 10**9)
        e = u.int_in(d["act_kb"], 0, 10**9)
        if any(v is None for v in (a, b, c, e)):
            return u.inv(tid, "bad_input")
        df1 = b - a
        df2 = e - c
        out = {"task_id": tid, "status": "valid"}
        out["cnt_diff"] = df1
        out["kb_diff"] = df2
        out["oxum_ok"] = (a == b) and (c == e)
        return out

    def fn_check_nbk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["html"], 240)
        if src is None or not src.isascii() or "<DL>" not in src.upper():
            return u.inv(tid, "bad_html")
        su = src.upper()
        flds = set()
        urls = set()
        kp = dp = bu = 0
        i, ln = 0, len(src)
        while i < ln:
            a = src.find("<", i)
            if a < 0:
                break
            b = src.find(">", a)
            if b < 0:
                return u.inv(tid, "bad_html")
            raw = src[a + 1:b].strip()
            t = raw.upper()
            if t.startswith("H3"):
                eh = su.find("</H3>", b + 1)
                if eh < 0:
                    return u.inv(tid, "bad_html")
                nm = src[b + 1:eh].strip()
                if nm:
                    flds.add(nm)
                i = eh + 5
                continue
            if t.startswith("A ") and "HREF=" in t:
                hp = t.find("HREF=") + 5
                if hp >= len(raw) or raw[hp] not in "'\"":
                    return u.inv(tid, "bad_html")
                qc = raw[hp]
                qe = raw.find(qc, hp + 1)
                if qe < 0:
                    return u.inv(tid, "bad_html")
                ul = raw[hp + 1:qe].strip().lower()
                if not ul.startswith(("http://", "https://")):
                    bu += 1
                else:
                    nu = ul.rstrip("/")
                    if nu in urls:
                        dp += 1
                    else:
                        urls.add(nu)
                        kp += 1
            i = b + 1
        if kp + dp + bu == 0:
            return u.inv(tid, "bad_html")
        return {
            "task_id": tid,
            "status": "valid",
            "kept_count": kp,
            "dup_count": dp,
            "bad_url_count": bu,
            "folders": sorted(flds),
            "clean_exp": (dp + bu) == 0,
        }

    CHECK_FNS = {
        "std-api-webhook-delivery-dedupe": fn_check_whk,
        "std-archive-checksum-tree-diff": fn_check_ckd,
        "std-asset-naming-regex-enforce": fn_check_asr,
        "std-bagit-rfc8493-manifest-lint": fn_check_bag,
        "std-bookmark-html-netscape-clean": fn_check_nbk,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "ZIP/TAR listing dump to categorized manifest & safe extract check": "archive-listing-index",
  "Browser bookmarks HTML/JSON to clean deduplicated tree": "bookmark-dedupe-sort",
  "Open browser tab dump to deduplicated topic session groups": "browser-tabs-group",
  "Exported Slack/Discord JSONL archive to topic & resource index": "chat-archive-topic-index",
  "Drive/Dropbox file inventory to orphan, giant & stale-file report": "cloud-drive-stale-audit",
  "du/ncdu directory size tree to safe cache vs user-data triage": "disk-bloat-triage",
  "Downloads folder sweep into safe typed buckets": "downloads-inbox-sweep",
  "Duplicate file hash clusters to canonical keeper plan": "duplicate-file-resolve",
  "Unorganized EPUB/PDF library to Author/Series/Title folder plan": "ebook-calibre-organize",
  "Local directory tree to reversible file-move plan": "file-organize-plan",
  "GitHub starred repos JSON to categorized awesome-list tree": "github-stars-taxonomy",
  "OPML feed export to deduplicated topic-grouped OPML XML": "opml-podcast-sort",
  "Redacted vault metadata (zero secrets) to stale & duplicate domain audit": "password-meta-audit",
  "Raw movie/TV filenames to Plex/Jellyfin SxxExx rename manifest": "plex-media-rename",
  "Exported Anki TSV note dump cleaned for tags, HTML & dup fronts": "std-anki-apkg-deck-tag-normalize",
  "Webhook delivery log JSONL deduped by idempotency_key & sequence": "std-api-webhook-delivery-dedupe",
  "Before/after SHA-256 file snapshots diffed with rename detection": "std-archive-checksum-tree-diff",
  "Project media/CAD asset tree audited against naming & version regex": "std-asset-naming-regex-enforce",
  "RFC 8493 BagIt archival package validator (bagit.txt, oxum & hashes)": "std-bagit-rfc8493-manifest-lint",
  "Netscape Bookmark HTML export to URL-deduped folder hierarchy JSON": "std-bookmark-html-netscape-clean"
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
