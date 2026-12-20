#!/usr/bin/env python3
"""Deterministic renderer for archive-listing-index."""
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

    def fn_render_arc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        ents = d["entries"]
        if type(ents) is not list or not ents or len(ents) > 30:
            return u.inv(tid, "bad_input")
        CODE = {"py", "js", "ts", "go", "rs", "c", "h", "sh"}
        DOCS = {"md", "txt", "pdf", "rst", "html"}
        MEDIA = {"png", "jpg", "jpeg", "webp", "svg", "mp4", "mp3"}
        cats = {"code": 0, "docs": 0, "media": 0, "other": 0}
        unsafe = []
        tot_c = tot_r = 0
        for rec in ents:
            s = u.str_id(rec, 120)
            if s is None:
                return u.inv(tid, "bad_ent")
            cols = s.split("|")
            if len(cols) != 3 or not cols[0].strip() or not u.digits(cols[1].strip()) or not u.digits(cols[2].strip()):
                return u.inv(tid, "bad_ent")
            pth = cols[0].strip()
            ck, rk = int(cols[1].strip()), int(cols[2].strip())
            if ck < 1 or rk < 1:
                return u.inv(tid, "bad_ent")
            tot_c += ck
            tot_r += rk
            p_norm = pth.replace("\\", "/")
            segs = p_norm.split("/")
            if p_norm.startswith("/") or (len(p_norm) >= 2 and p_norm[0].isalpha() and p_norm[1] == ":") or ".." in segs:
                unsafe.append(pth)
            base_n = p_norm.rsplit("/", 1)[-1]
            ext = base_n.rsplit(".", 1)[1].lower() if "." in base_n else ""
            if ext in CODE:
                cats["code"] += 1
            elif ext in DOCS:
                cats["docs"] += 1
            elif ext in MEDIA:
                cats["media"] += 1
            else:
                cats["other"] += 1
        rat = u.div_he(tot_r * 100, tot_c)
        unsafe = sorted(set(unsafe))
        return {
            "task_id": tid,
            "status": "valid",
            "file_count": len(ents),
            "by_cat": cats,
            "unsafe_paths": unsafe,
            "exp_x100": rat,
            "safe_ext": not unsafe and rat <= 2000,
        }

    def fn_render_bmk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        bms = d["bookmarks"]
        if type(bms) is not list or not bms or len(bms) > 25:
            return u.inv(tid, "bad_input")
        seen = set()
        kept = []
        dups = 0
        for rec in bms:
            s = u.str_id(rec, 140)
            if s is None:
                return u.inv(tid, "bad_bmk")
            cols = s.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_bmk")
            fld, ttl, url = cols[0].strip(), cols[1].strip(), cols[2].strip()
            if not fld or not ttl or not url.lower().startswith(("http://", "https://")):
                return u.inv(tid, "bad_bmk")
            norm = url.lower().rstrip("/")
            if norm in seen:
                dups += 1
            else:
                seen.add(norm)
                kept.append((fld, ttl, norm))
        kept.sort(key=lambda x: (x[0].lower(), x[1].lower(), x[2]))
        folders = sorted({x[0] for x in kept})
        tree = [{"folder": f, "title": t, "url": ul} for f, t, ul in kept]
        return {
            "task_id": tid,
            "status": "valid",
            "input_count": len(bms),
            "unique_count": len(kept),
            "dup_removed": dups,
            "folders": folders,
            "tree": tree,
        }

    def fn_render_tab(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["tabs_n"], 1, 5000)
        dp = u.int_in(d["dup_n"], 0, 5000)
        gr = u.int_in(d["grps_n"], 1, 500)
        mt = u.int_in(d["max_tab"], 1, 5000)
        if None in (tb, dp, gr, mt) or dp >= tb:
            return u.inv(tid, "bad_input")
        net = tb - dp
        avg = u.div_he(net * 10, gr)
        return {
            "task_id": tid,
            "status": "valid",
            "uniq_tabs": net,
            "per_grp_x10": avg,
            "under_cap": net <= mt,
        }

    def fn_render_cht(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ms = u.int_in(d["msgs_n"], 1, 10**7)
        ur = u.int_in(d["urls_n"], 0, 10**6)
        tp = u.int_in(d["top_n"], 1, 5000)
        mm = u.int_in(d["min_msg"], 1, 10000)
        if None in (ms, ur, tp, mm):
            return u.inv(tid, "bad_input")
        per = u.div_he(ms, tp)
        ubps = u.div_he(ur * 10000, ms)
        return {
            "task_id": tid,
            "status": "valid",
            "msg_per_top": per,
            "url_bps": ubps,
            "dense_ok": per >= mm,
        }

    def fn_render_cld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["files_n"], 1, 10**6)
        st = u.int_in(d["stl_n"], 0, 10**6)
        mt = u.int_in(d["mb_tot"], 1, 10**8)
        ms = u.int_in(d["mb_stl"], 0, 10**8)
        if None in (fl, st, mt, ms) or st > fl or ms > mt:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(ms * 10000, mt)
        return {
            "task_id": tid,
            "status": "valid",
            "recl_bps": sbps,
            "act_files": fl - st,
            "purge_rec": sbps >= 2000,
        }

    RENDER_FNS = {
        "archive-listing-index": fn_render_arc,
        "bookmark-dedupe-sort": fn_render_bmk,
        "browser-tabs-group": fn_render_tab,
        "chat-archive-topic-index": fn_render_cht,
        "cloud-drive-stale-audit": fn_render_cld,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "dsk_blt": "disk-bloat-triage",
        "dl_swp": "downloads-inbox-sweep",
        "dup_rsv": "duplicate-file-resolve",
        "ebk_org": "ebook-calibre-organize",
        "fil_pln": "file-organize-plan",
    }

    def fn_render_blt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tot_mb"], 10, 10**8)
        cc = u.int_in(d["cch_mb"], 0, 10**8)
        us = u.int_in(d["usr_mb"], 0, 10**8)
        tg = u.int_in(d["targ_mb"], 10, 10**8)
        if None in (tt, cc, us, tg) or cc + us > tt:
            return u.inv(tid, "bad_input")
        aft = tt - cc
        cbps = u.div_he(cc * 10000, tt)
        return {
            "task_id": tid,
            "status": "valid",
            "after_mb": aft,
            "cache_bps": cbps,
            "goal_met": aft <= tg,
        }

    def fn_render_dls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["files_n"], 1, 100000)
        tp = u.int_in(d["typ_n"], 0, 100000)
        uk = u.int_in(d["unk_n"], 0, 100000)
        mu = u.int_in(d["max_unk"], 0, 50000)
        if None in (fl, tp, uk, mu) or tp + uk != fl:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(tp * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "typed_bps": tbps,
            "over_unk": max(0, uk - mu),
            "sweep_ok": uk <= mu,
        }

    def fn_render_dup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clst_n"], 1, 100000)
        fl = u.int_in(d["files_n"], 2, 500000)
        dm = u.int_in(d["dup_mb"], 0, 10**8)
        tm = u.int_in(d["tot_mb"], 1, 10**8)
        if None in (cl, fl, dm, tm) or cl > fl or dm > tm:
            return u.inv(tid, "bad_input")
        rm = fl - cl
        sbps = u.div_he(dm * 10000, tm)
        return {
            "task_id": tid,
            "status": "valid",
            "rem_files": rm,
            "save_bps": sbps,
            "worth_it": rm > 0 and sbps >= 500,
        }

    def fn_render_ebk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bk = u.int_in(d["books_n"], 1, 100000)
        au = u.int_in(d["auth_ok"], 0, 100000)
        sr = u.int_in(d["ser_ok"], 0, 100000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (bk, au, sr, mb) or au > bk or sr > bk:
            return u.inv(tid, "bad_input")
        abps = u.div_he(au * 10000, bk)
        sbps = u.div_he(sr * 10000, bk)
        return {
            "task_id": tid,
            "status": "valid",
            "auth_bps": abps,
            "ser_bps": sbps,
            "lib_ready": abps >= mb,
        }

    def fn_render_fpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mv = u.int_in(d["moves_n"], 1, 500000)
        cl = u.int_in(d["coll_n"], 0, 500000)
        dr = u.int_in(d["dirs_n"], 1, 50000)
        mm = u.int_in(d["max_mv"], 1, 500000)
        if None in (mv, cl, dr, mm) or cl > mv:
            return u.inv(tid, "bad_input")
        clean = mv - cl
        per = u.div_he(mv * 10, dr)
        return {
            "task_id": tid,
            "status": "valid",
            "safe_mv": clean,
            "mv_dir_x10": per,
            "rev_safe": cl == 0 and mv <= mm,
        }

    RENDER_FNS = {
        "disk-bloat-triage": fn_render_blt,
        "downloads-inbox-sweep": fn_render_dls,
        "duplicate-file-resolve": fn_render_dup,
        "ebook-calibre-organize": fn_render_ebk,
        "file-organize-plan": fn_render_fpl,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "gh_tax": "github-stars-taxonomy",
        "opm_srt": "opml-podcast-sort",
        "pwd_aud": "password-meta-audit",
        "plx_rnm": "plex-media-rename",
        "apg_tag": "std-anki-apkg-deck-tag-normalize",
    }

    def fn_render_ght(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rp = u.int_in(d["repos_n"], 1, 50000)
        ct = u.int_in(d["cat_n"], 0, 50000)
        ar = u.int_in(d["arch_n"], 0, 50000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (rp, ct, ar, mb) or ct > rp or ar > rp:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ct * 10000, rp)
        return {
            "task_id": tid,
            "status": "valid",
            "cat_bps": cbps,
            "act_repos": rp - ar,
            "tax_ok": cbps >= mb,
        }

    def fn_render_opm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        feeds = d["feeds"]
        if type(feeds) is not list or not feeds or len(feeds) > 20:
            return u.inv(tid, "bad_input")
        seen = set()
        by_top = {}
        dups = 0
        for rec in feeds:
            s = u.str_id(rec, 140)
            if s is None:
                return u.inv(tid, "bad_feed")
            cols = s.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_feed")
            top, ttl, url = cols[0].strip(), cols[1].strip(), cols[2].strip()
            if not top or not ttl or not url.lower().startswith(("http://", "https://")):
                return u.inv(tid, "bad_feed")
            nu = url.lower().rstrip("/")
            if nu in seen:
                dups += 1
            else:
                seen.add(nu)
                by_top.setdefault(top, []).append((ttl, nu))
        def _xesc(v):
            return v.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&apos;").replace('"', "&quot;")
        topics = sorted(by_top.keys())
        chunks = ["<opml version='2.0'><body>"]
        for t in topics:
            inner = "".join(f"<outline text='{_xesc(tt)}' xmlUrl='{_xesc(ul)}'/>" for tt, ul in sorted(by_top[t]))
            chunks.append(f"<outline text='{_xesc(t)}'>{inner}</outline>")
        chunks.append("</body></opml>")
        return {
            "task_id": tid,
            "status": "valid",
            "unique_count": len(seen),
            "dup_removed": dups,
            "topics": topics,
            "opml_xml": "".join(chunks),
        }

    def fn_render_pwd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        en = u.int_in(d["ents_n"], 1, 50000)
        st = u.int_in(d["stale_n"], 0, 50000)
        dp = u.int_in(d["dup_dom"], 0, 50000)
        mb = u.int_in(d["max_bad"], 0, 5000)
        if None in (en, st, dp, mb) or st > en or dp > en:
            return u.inv(tid, "bad_input")
        bad = st + dp
        sbps = u.div_he(st * 10000, en)
        return {
            "task_id": tid,
            "status": "valid",
            "risk_cnt": bad,
            "stale_bps": sbps,
            "vault_ok": bad <= mb,
        }

    def fn_render_plx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        files = d["files"]
        if type(files) is not list or not files or len(files) > 20:
            return u.inv(tid, "bad_input")
        renames = []
        unmat = []
        dsts = {}
        for f in files:
            s = u.str_id(f, 100)
            if s is None or "." not in s:
                return u.inv(tid, "bad_file")
            stem, ext = s.rsplit(".", 1)
            ext = ext.lower()
            toks = [t for t in stem.replace("_", ".").replace(" ", ".").split(".") if t]
            tv_idx = -1
            ep_tag = ""
            for idx, tk in enumerate(toks):
                tl = tk.lower()
                if idx > 0 and len(tl) == 6 and tl[0] == "s" and tl[3] == "e" and u.digits(tl[1:3]) and u.digits(tl[4:6]):
                    tv_idx = idx
                    ep_tag = f"S{tl[1:3]}E{tl[4:6]}"
                    break
            if tv_idx > 0:
                show = " ".join(w.capitalize() for w in toks[:tv_idx])
                dst = f"{show} - {ep_tag}.{ext}"
                renames.append(f"{s}->{dst}")
                dsts[dst] = dsts.get(dst, 0) + 1
                continue
            yr_idx = -1
            for idx, tk in enumerate(toks):
                if idx > 0 and len(tk) == 4 and u.digits(tk) and 1900 <= int(tk) <= 2099:
                    yr_idx = idx
                    break
            if yr_idx > 0:
                movie = " ".join(w.capitalize() for w in toks[:yr_idx])
                dst = f"{movie} ({toks[yr_idx]}).{ext}"
                renames.append(f"{s}->{dst}")
                dsts[dst] = dsts.get(dst, 0) + 1
            else:
                unmat.append(s)
        colls = sum(1 for v in dsts.values() if v > 1)
        unmat.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "matched_count": len(renames),
            "renames": renames,
            "unmatched": unmat,
            "rename_ok": not unmat and colls == 0,
        }

    def fn_render_apg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        notes = d["notes"]
        if type(notes) is not list or not notes or len(notes) > 20:
            return u.inv(tid, "bad_input")

        def strip_tags(txt):
            out = []
            in_t = False
            for ch in txt:
                if ch == "<":
                    in_t = True
                elif ch == ">":
                    in_t = False
                elif not in_t:
                    out.append(ch)
            return " ".join("".join(out).split())

        seen_f = set()
        cleaned = []
        dups = 0
        for rec in notes:
            s = u.str_id(rec, 140)
            if s is None:
                return u.inv(tid, "bad_note")
            cols = s.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_note")
            fr = strip_tags(cols[0])
            bk = strip_tags(cols[1])
            tgs = " ".join(sorted({t.lower() for t in cols[2].split() if t}))
            if not fr or not bk:
                return u.inv(tid, "bad_note")
            fk = fr.lower()
            if fk in seen_f:
                dups += 1
            else:
                seen_f.add(fk)
                cleaned.append(f"{fr}|{bk}|{tgs}")
        return {
            "task_id": tid,
            "status": "valid",
            "input_count": len(notes),
            "kept_count": len(cleaned),
            "dup_removed": dups,
            "cleaned_notes": cleaned,
            "deck_clean": dups == 0,
        }

    RENDER_FNS = {
        "github-stars-taxonomy": fn_render_ght,
        "opml-podcast-sort": fn_render_opm,
        "password-meta-audit": fn_render_pwd,
        "plex-media-rename": fn_render_plx,
        "std-anki-apkg-deck-tag-normalize": fn_render_apg,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "whk_dup": "std-api-webhook-delivery-dedupe",
        "chk_dif": "std-archive-checksum-tree-diff",
        "ast_rgx": "std-asset-naming-regex-enforce",
        "bag_lnt": "std-bagit-rfc8493-manifest-lint",
        "net_bmk": "std-bookmark-html-netscape-clean",
    }

    def fn_render_whk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ev = u.int_in(d["evts_n"], 1, 500000)
        uq = u.int_in(d["uniq_n"], 1, 500000)
        oo = u.int_in(d["ooo_n"], 0, 500000)
        mo = u.int_in(d["max_ooo"], 0, 50000)
        if None in (ev, uq, oo, mo) or uq > ev or oo > uq:
            return u.inv(tid, "bad_input")
        dups = ev - uq
        dbps = u.div_he(dups * 10000, ev)
        return {
            "task_id": tid,
            "status": "valid",
            "dup_n": dups,
            "dup_bps": dbps,
            "seq_ok": oo <= mo,
        }

    def fn_render_ckd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ol = u.int_in(d["old_n"], 1, 500000)
        sm = u.int_in(d["same_n"], 0, 500000)
        rn = u.int_in(d["ren_n"], 0, 500000)
        ch = u.int_in(d["chg_n"], 0, 500000)
        if None in (ol, sm, rn, ch) or sm + rn + ch > ol:
            return u.inv(tid, "bad_input")
        del_n = ol - sm - rn - ch
        ibps = u.div_he((sm + rn) * 10000, ol)
        return {
            "task_id": tid,
            "status": "valid",
            "del_n": del_n,
            "intact_bps": ibps,
            "no_data_loss": del_n == 0 and ch == 0,
        }

    def fn_render_asr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        asts = d["assets"]
        exts = d["allowed_exts"]
        if type(asts) is not list or not asts or len(asts) > 25 or type(exts) is not list or not exts or len(exts) > 20:
            return u.inv(tid, "bad_input")
        if any(u.str_id(x, 80) is None for x in asts) or any(u.str_id(x, 12) is None for x in exts):
            return u.inv(tid, "bad_input")
        ext_set = {e.lower() for e in exts}
        valid_n = 0
        viols = []
        for a in asts:
            if "." not in a:
                viols.append(f"{a}:no_ext")
                continue
            stem, ext = a.rsplit(".", 1)
            if ext.lower() not in ext_set:
                viols.append(f"{a}:bad_ext")
                continue
            idx = stem.rfind("_v")
            if idx <= 0:
                viols.append(f"{a}:no_ver")
                continue
            base, ver = stem[:idx], stem[idx + 2:]
            if len(ver) < 2 or not u.digits(ver):
                viols.append(f"{a}:bad_ver")
                continue
            if not all(("a" <= c <= "z") or ("0" <= c <= "9") or c == "_" for c in base) or base[0] == "_" or base[-1] == "_" or "__" in base:
                viols.append(f"{a}:bad_case")
                continue
            valid_n += 1
        viols.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "total_assets": len(asts),
            "valid_count": valid_n,
            "violations": viols,
            "lint_pass": len(viols) == 0,
        }

    def fn_render_bag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        oc = u.int_in(d["ox_cnt"], 1, 500000)
        ac = u.int_in(d["act_cnt"], 0, 500000)
        ok = u.int_in(d["ox_kb"], 1, 10**9)
        ak = u.int_in(d["act_kb"], 0, 10**9)
        if None in (oc, ac, ok, ak):
            return u.inv(tid, "bad_input")
        dc = ac - oc
        dk = ak - ok
        return {
            "task_id": tid,
            "status": "valid",
            "cnt_diff": dc,
            "kb_diff": dk,
            "oxum_ok": dc == 0 and dk == 0,
        }

    def fn_render_nbk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        html = u.str_id(d["html"], 240)
        if html is None or not html.isascii() or "<DL>" not in html.upper():
            return u.inv(tid, "bad_html")
        folders = set()
        seen = set()
        kept = dups = bad_u = 0
        pos, n = 0, len(html)
        up = html.upper()
        while pos < n:
            lt = html.find("<", pos)
            if lt == -1:
                break
            gt = html.find(">", lt)
            if gt == -1:
                return u.inv(tid, "bad_html")
            raw_tag = html[lt + 1:gt].strip()
            tag_u = raw_tag.upper()
            if tag_u.startswith("H3"):
                end_h = up.find("</H3>", gt + 1)
                if end_h == -1:
                    return u.inv(tid, "bad_html")
                fn = html[gt + 1:end_h].strip()
                if fn:
                    folders.add(fn)
                pos = end_h + 5
                continue
            if tag_u.startswith("A "):
                hi = tag_u.find("HREF=")
                if hi != -1:
                    qp = hi + 5
                    if qp >= len(raw_tag) or raw_tag[qp] not in "'\"":
                        return u.inv(tid, "bad_html")
                    q = raw_tag[qp]
                    qe = raw_tag.find(q, qp + 1)
                    if qe == -1:
                        return u.inv(tid, "bad_html")
                    url = raw_tag[qp + 1:qe].strip().lower()
                    if not url.startswith(("http://", "https://")):
                        bad_u += 1
                    else:
                        nu = url.rstrip("/")
                        if nu in seen:
                            dups += 1
                        else:
                            seen.add(nu)
                            kept += 1
            pos = gt + 1
        if kept + dups + bad_u == 0:
            return u.inv(tid, "bad_html")
        return {
            "task_id": tid,
            "status": "valid",
            "kept_count": kept,
            "dup_count": dups,
            "bad_url_count": bad_u,
            "folders": sorted(folders),
            "clean_exp": dups == 0 and bad_u == 0,
        }

    RENDER_FNS = {
        "std-api-webhook-delivery-dedupe": fn_render_whk,
        "std-archive-checksum-tree-diff": fn_render_ckd,
        "std-asset-naming-regex-enforce": fn_render_asr,
        "std-bagit-rfc8493-manifest-lint": fn_render_bag,
        "std-bookmark-html-netscape-clean": fn_render_nbk,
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
