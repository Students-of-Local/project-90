#!/usr/bin/env python3
"""Clean-room independent verifier for po-to-json."""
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
  "po-to-json": "po-to-json",
  "pricing-tier-matrix": "pricing-tier-matrix",
  "product-catalog-normalize": "product-catalog-normalize",
  "project-gantt-deps": "project-gantt-deps",
  "quote-to-invoice-diff": "quote-to-invoice-diff",
  "rfp-checklist-extract": "rfp-checklist-extract",
  "sec-xmlstarlet-xpath-argv": "sec-xmlstarlet-xpath-argv",
  "sec-yt-dlp-safe-archive": "sec-yt-dlp-safe-archive",
  "sec-zellij-kdl-keybind-lint": "sec-zellij-kdl-keybind-lint",
  "sec-zsh-completion-fpath": "sec-zsh-completion-fpath",
  "sed-edit-script-synth": "sed-edit-script-synth",
  "shellcheck-fix-patch": "shellcheck-fix-patch",
  "sla-breach-check": "sla-breach-check",
  "ssh-tunnel-argv-gen": "ssh-tunnel-argv-gen",
  "starship-toml-gen": "starship-toml-gen",
  "tar-extract-safety-plan": "tar-extract-safety-plan",
  "tcpdump-bpf-filter": "tcpdump-bpf-filter",
  "timesheet-rollup": "timesheet-rollup",
  "tmux-layout-conf": "tmux-layout-conf",
  "vendor-scorecard-calc": "vendor-scorecard-calc"
}
REQ_FIELDS = {
  "po-to-json": [
    "po_raw"
  ],
  "pricing-tier-matrix": [
    "tiers"
  ],
  "product-catalog-normalize": [
    "skus_raw"
  ],
  "project-gantt-deps": [
    "dur_a",
    "dur_b",
    "dur_c",
    "target_d"
  ],
  "quote-to-invoice-diff": [
    "quote_raw",
    "inv_raw",
    "tol_bps"
  ],
  "rfp-checklist-extract": [
    "rfp_raw"
  ],
  "sec-xmlstarlet-xpath-argv": [
    "xml_doc",
    "target_tag",
    "attr_filter"
  ],
  "sec-yt-dlp-safe-archive": [
    "archive_file",
    "max_height",
    "rate_kbps",
    "embed_subs"
  ],
  "sec-zellij-kdl-keybind-lint": [
    "kdl_raw"
  ],
  "sec-zsh-completion-fpath": [
    "dirs",
    "exist_n",
    "world_wr"
  ],
  "sed-edit-script-synth": [
    "pairs_raw",
    "delim"
  ],
  "shellcheck-fix-patch": [
    "sh_src",
    "sc_codes"
  ],
  "sla-breach-check": [
    "tickets",
    "breached",
    "target_bps"
  ],
  "ssh-tunnel-argv-gen": [
    "tun_spec"
  ],
  "starship-toml-gen": [
    "modules",
    "accent_color",
    "timeout_ms"
  ],
  "tar-extract-safety-plan": [
    "arch_file",
    "members_raw",
    "dest_dir"
  ],
  "tcpdump-bpf-filter": [
    "pkts_sec",
    "snaplen",
    "dur_sec"
  ],
  "timesheet-rollup": [
    "log_raw",
    "hr_cents"
  ],
  "tmux-layout-conf": [
    "lay_spec"
  ],
  "vendor-scorecard-calc": [
    "vendors_raw"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "po-to-json": [
    "po_raw"
  ],
  "pricing-tier-matrix": [
    "tiers"
  ],
  "product-catalog-normalize": [
    "skus_raw"
  ],
  "project-gantt-deps": [
    "dur_a",
    "dur_b",
    "dur_c",
    "target_d"
  ],
  "quote-to-invoice-diff": [
    "inv_raw",
    "quote_raw",
    "tol_bps"
  ],
  "rfp-checklist-extract": [
    "rfp_raw"
  ],
  "sec-xmlstarlet-xpath-argv": [
    "attr_filter",
    "target_tag",
    "xml_doc"
  ],
  "sec-yt-dlp-safe-archive": [
    "archive_file",
    "embed_subs",
    "max_height",
    "rate_kbps"
  ],
  "sec-zellij-kdl-keybind-lint": [
    "kdl_raw"
  ],
  "sec-zsh-completion-fpath": [
    "dirs",
    "exist_n",
    "world_wr"
  ],
  "sed-edit-script-synth": [
    "delim",
    "pairs_raw"
  ],
  "shellcheck-fix-patch": [
    "sc_codes",
    "sh_src"
  ],
  "sla-breach-check": [
    "breached",
    "target_bps",
    "tickets"
  ],
  "ssh-tunnel-argv-gen": [
    "tun_spec"
  ],
  "starship-toml-gen": [
    "accent_color",
    "modules",
    "timeout_ms"
  ],
  "tar-extract-safety-plan": [
    "arch_file",
    "dest_dir",
    "members_raw"
  ],
  "tcpdump-bpf-filter": [
    "dur_sec",
    "pkts_sec",
    "snaplen"
  ],
  "timesheet-rollup": [
    "hr_cents",
    "log_raw"
  ],
  "tmux-layout-conf": [
    "lay_spec"
  ],
  "vendor-scorecard-calc": [
    "vendors_raw"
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
        "po_verify": "po-to-json",
        "tier_matrix": "pricing-tier-matrix",
        "sku_norm": "product-catalog-normalize",
        "gantt_cpm": "project-gantt-deps",
        "quote_diff": "quote-to-invoice-diff",
    }

    def fn_check_po_verify(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["po_raw"], 210)
        if txt is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"po_id", "currency", "disc_bps", "ship_c", "lines"}:
            return u.inv(tid, "bad_input")
        id_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        po_id, ccy = mp["po_id"], mp["currency"]
        if len(po_id) < 3 or len(po_id) > 20 or not set(po_id).issubset(id_ch) or ccy not in {"USD", "EUR", "GBP", "CAD"}:
            return u.inv(tid, "bad_input")
        def _pi(tok, a, b):
            if not u.digits(tok) or (len(tok) > 1 and tok[0] == "0"):
                return None
            x = int(tok)
            return x if a <= x <= b else None
        dbps = _pi(mp["disc_bps"], 0, 5000)
        ship = _pi(mp["ship_c"], 0, 5000000)
        if dbps is None or ship is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in mp["lines"].split(",")]
        if len(rows) < 1 or len(rows) > 8:
            return u.inv(tid, "bad_input")
        skus = set()
        units = 0
        sub = 0
        for r in rows:
            at = r.find("@")
            if at <= 0:
                return u.inv(tid, "bad_input")
            sk = r[:at].strip()
            rest = r[at + 1:].strip()
            xp = rest.find("x")
            if xp <= 0 or len(sk) < 2 or len(sk) > 20 or sk in skus or not set(sk).issubset(id_ch):
                return u.inv(tid, "bad_input")
            q_n = _pi(rest[:xp].strip(), 1, 10000)
            p_c = _pi(rest[xp + 1:].strip(), 1, 10000000)
            if q_n is None or p_c is None:
                return u.inv(tid, "bad_input")
            skus.add(sk)
            units += q_n
            sub += q_n * p_c
        off = rhe(sub * dbps, 10000)
        tot = sub - off + ship
        return {
            "task_id": tid,
            "status": "valid",
            "po_id": po_id,
            "currency": ccy,
            "line_count": len(rows),
            "total_units": units,
            "gross_cents": sub,
            "discount_cents": off,
            "po_total_cents": tot,
            "po_ok": tot >= 1,
        }

    def fn_check_tier_matrix(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["tiers"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.strip().split(";") if x.strip()]
        if len(items) < 1 or len(items) > 10:
            return u.inv(tid, "bad_input")
        names = set()
        fset = set()
        recs = []
        for it in items:
            cols = [c.strip() for c in it.split("|")]
            if len(cols) != 5 or not cols[0] or cols[0] in names:
                return u.inv(tid, "bad_input")
            if not (u.digits(cols[1]) and u.digits(cols[2]) and u.digits(cols[3])):
                return u.inv(tid, "bad_input")
            m_c, d_b, s_n = int(cols[1]), int(cols[2]), int(cols[3])
            if m_c < 100 or m_c > 1000000 or d_b > 5000 or s_n < 1 or s_n > 10000:
                return u.inv(tid, "bad_input")
            flist = [f.strip() for f in cols[4].split(",") if f.strip()]
            if not flist:
                return u.inv(tid, "bad_input")
            names.add(cols[0])
            for f in flist:
                fset.add(f)
            yn = rhe(12 * m_c * s_n * (10000 - d_b), 10000)
            recs.append((cols[0], m_c, yn, s_n, flist))
        asc = True
        for i in range(1, len(recs)):
            if recs[i][1] <= recs[i - 1][1]:
                asc = False
        lines = ["| Tier | MoCents | YrNetCents | Seats | Features |", "|---|---:|---:|---:|---|"]
        for nm, mc, yn, st, fl in recs:
            lines.append("| " + nm + " | " + str(mc) + " | " + str(yn) + " | " + str(st) + " | " + ", ".join(fl) + " |")
        out = {
            "task_id": tid,
            "status": "valid",
            "tiers_n": len(recs),
            "unique_features_n": len(fset),
            "max_annual_net_cents": max(r[2] for r in recs),
            "monotonic_price": asc,
            "markdown_table": "\n".join(lines),
        }
        return out

    def fn_check_sku_norm(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["skus_raw"], 210)
        if txt is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        items = [r.strip() for r in txt.split(";")]
        if len(items) < 1 or len(items) > 10:
            return u.inv(tid, "bad_input")
        sk_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")
        pt_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/-")
        seen = set()
        bg, mi = [], []
        ok_n = 0
        for it in items:
            fs = [x.strip() for x in it.split("|")]
            if len(fs) != 4:
                return u.inv(tid, "bad_input")
            sk = fs[0].upper()
            gt, pr, im = fs[1], fs[2], fs[3]
            if len(sk) < 2 or len(sk) > 20 or sk in seen or not set(sk).issubset(sk_ch):
                return u.inv(tid, "bad_input")
            if gt != "-" and (len(gt) < 1 or len(gt) > 14 or not u.digits(gt)):
                return u.inv(tid, "bad_input")
            if not u.digits(pr) or (len(pr) > 1 and pr[0] == "0"):
                return u.inv(tid, "bad_input")
            pv = int(pr)
            if pv < 1 or pv > 10000000:
                return u.inv(tid, "bad_input")
            if im != "-":
                if len(im) < 1 or len(im) > 40 or im[0] in "/-" or im[-1] == "/" or "//" in im or ".." in im or not set(im).issubset(pt_ch):
                    return u.inv(tid, "bad_input")
                if any(seg in ("", ".", "..") for seg in im.split("/")):
                    return u.inv(tid, "bad_input")
                if not (im.endswith(".png") or im.endswith(".jpg") or im.endswith(".webp")):
                    return u.inv(tid, "bad_input")
            seen.add(sk)
            g_valid = False
            if len(gt) == 13 and u.digits(gt):
                tot = 0
                for idx in range(12):
                    tot += int(gt[idx]) * (1 if (idx & 1) == 0 else 3)
                g_valid = ((10 - (tot % 10)) % 10) == int(gt[12])
            elif len(gt) == 12 and u.digits(gt):
                tot = 0
                for idx in range(11):
                    tot += int(gt[idx]) * (3 if (idx & 1) == 0 else 1)
                g_valid = ((10 - (tot % 10)) % 10) == int(gt[11])
            if not g_valid:
                bg.append(sk)
            if im == "-":
                mi.append(sk)
            if g_valid and im != "-":
                ok_n += 1
        bg.sort()
        mi.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "sku_count": len(items),
            "bad_gtin_skus": bg,
            "missing_img_skus": mi,
            "ready_count": ok_n,
            "ready_bps": rhe(ok_n * 10000, len(items)),
            "catalog_ready": ok_n == len(items),
        }

    def fn_check_gantt_cpm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        a_d = u.int_in(d["dur_a"], 1, 365)
        b_d = u.int_in(d["dur_b"], 1, 365)
        c_d = u.int_in(d["dur_c"], 1, 365)
        due_d = u.int_in(d["target_d"], 1, 1000)
        if any(v is None for v in (a_d, b_d, c_d, due_d)):
            return u.inv(tid, "bad_input")
        hi = a_d if a_d >= b_d else b_d
        cpm = hi + c_d
        slk = due_d - cpm
        flt = (a_d - b_d) if a_d >= b_d else (b_d - a_d)
        return {
            "task_id": tid,
            "status": "valid",
            "critical_days": cpm,
            "schedule_slack": slk,
            "branch_float": flt,
            "on_schedule": slk >= 0,
        }

    def fn_check_quote_diff(tid, d, u):
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        q_s = u.str_id(d["quote_raw"], 160)
        i_s = u.str_id(d["inv_raw"], 160)
        tol = u.int_in(d["tol_bps"], 0, 1000)
        if q_s is None or i_s is None or tol is None or any(ord(c) > 126 for c in q_s) or any(ord(c) > 126 for c in i_s):
            return u.inv(tid, "bad_input")
        ok_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        def _rd(txt):
            mp = {}
            parts = [x.strip() for x in txt.split(";")]
            if len(parts) < 1 or len(parts) > 8:
                return None
            for p in parts:
                eq = p.find("=")
                if eq <= 0:
                    return None
                k, v = p[:eq].strip(), p[eq + 1:].strip()
                if len(k) < 2 or len(k) > 20 or k in mp or not set(k).issubset(ok_ch) or not u.digits(v) or (len(v) > 1 and v[0] == "0"):
                    return None
                n = int(v)
                if n < 1 or n > 100000000:
                    return None
                mp[k] = n
            return mp
        qd = _rd(q_s)
        id_ = _rd(i_s)
        if qd is None or id_ is None:
            return u.inv(tid, "bad_input")
        qtot = sum(qd.values())
        itot = sum(id_.values())
        diff = itot - qtot
        vbps = rhe(diff * 10000, qtot)
        ovr = sorted(k for k in id_ if id_[k] > qd.get(k, 0))
        ms = sorted(k for k in qd if k not in id_)
        return {
            "task_id": tid,
            "status": "valid",
            "quote_total_c": qtot,
            "inv_total_c": itot,
            "variance_cents": diff,
            "variance_bps": vbps,
            "over_skus": ovr,
            "missing_skus": ms,
            "within_tol": (abs(vbps) <= tol) and (not ms),
        }

    CHECK_FNS = {
        "po-to-json": fn_check_po_verify,
        "pricing-tier-matrix": fn_check_tier_matrix,
        "product-catalog-normalize": fn_check_sku_norm,
        "project-gantt-deps": fn_check_gantt_cpm,
        "quote-to-invoice-diff": fn_check_quote_diff,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "rfp_check": "rfp-checklist-extract",
        "sla_breach": "sla-breach-check",
        "time_rollup": "timesheet-rollup",
        "vendor_sc": "vendor-scorecard-calc",
        "xml_xpath": "sec-xmlstarlet-xpath-argv",
    }

    def fn_check_rfp_check(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["rfp_raw"], 210)
        if txt is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        items = [r.strip() for r in txt.split(";")]
        if len(items) < 1 or len(items) > 12:
            return u.inv(tid, "bad_input")
        ok_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        ids = set()
        mt = ot = 0
        mg, og = [], []
        for it in items:
            fs = [x.strip() for x in it.split("|")]
            if len(fs) != 3:
                return u.inv(tid, "bad_input")
            k, lv, st = fs
            if len(k) < 2 or len(k) > 16 or k in ids or not set(k).issubset(ok_ch):
                return u.inv(tid, "bad_input")
            if lv not in {"SHALL", "MUST", "SHOULD", "MAY"} or st not in {"yes", "no"}:
                return u.inv(tid, "bad_input")
            ids.add(k)
            if lv == "SHALL" or lv == "MUST":
                mt += 1
                if st == "no":
                    mg.append(k)
            else:
                ot += 1
                if st == "no":
                    og.append(k)
        if mt == 0:
            return u.inv(tid, "bad_input")
        mg.sort()
        og.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "mand_total": mt,
            "mand_gaps": mg,
            "opt_total": ot,
            "opt_gaps": og,
            "mand_bps": rhe((mt - len(mg)) * 10000, mt),
            "bid_eligible": not mg,
        }

    def fn_check_sla_breach(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tkt_n = u.int_in(d["tickets"], 1, 500000)
        brc_n = u.int_in(d["breached"], 0, 500000)
        tar_b = u.int_in(d["target_bps"], 5000, 10000)
        if any(v is None for v in (tkt_n, brc_n, tar_b)) or brc_n > tkt_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        ok_t = tkt_n - brc_n
        cbps = rhe(ok_t * 10000, tkt_n)
        pass_s = cbps >= tar_b
        return {
            "task_id": tid,
            "status": "valid",
            "met_tickets": ok_t,
            "compliance_bps": cbps,
            "sla_met": pass_s,
        }

    def fn_check_time_rollup(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["log_raw"], 210)
        rate = u.int_in(d["hr_cents"], 1000, 100000)
        if txt is None or rate is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        wds = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
        def _tm(s):
            if len(s) != 5 or s[2] != ":" or not u.digits(s[:2]) or not u.digits(s[3:]):
                return None
            hh, mm = int(s[:2]), int(s[3:])
            return hh * 60 + mm if hh < 24 and mm < 60 else None
        items = [r.strip() for r in txt.split(";")]
        if len(items) < 1 or len(items) > 12:
            return u.inv(tid, "bad_input")
        b_m = n_m = 0
        for it in items:
            fs = [x.strip() for x in it.split("|")]
            if len(fs) != 3 or fs[0] not in wds or fs[2] not in ("bill", "nonb"):
                return u.inv(tid, "bad_input")
            dash = fs[1].find("-")
            if dash <= 0:
                return u.inv(tid, "bad_input")
            t1 = _tm(fs[1][:dash].strip())
            t2 = _tm(fs[1][dash + 1:].strip())
            if t1 is None or t2 is None or t2 <= t1:
                return u.inv(tid, "bad_input")
            if fs[2] == "bill":
                b_m += t2 - t1
            else:
                n_m += t2 - t1
        all_m = b_m + n_m
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(items),
            "bill_mins": b_m,
            "nonb_mins": n_m,
            "total_mins": all_m,
            "util_bps": rhe(b_m * 10000, all_m),
            "billable_cents": rhe(b_m * rate, 60),
        }

    def fn_check_vendor_sc(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["vendors_raw"], 210)
        if txt is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        items = [r.strip() for r in txt.split(";")]
        if len(items) < 1 or len(items) > 8:
            return u.inv(tid, "bad_input")
        ok_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        names = set()
        recs = []
        for it in items:
            fs = [x.strip() for x in it.split("|")]
            if len(fs) != 4:
                return u.inv(tid, "bad_input")
            v, a, b, c = fs
            if len(v) < 2 or len(v) > 20 or v in names or not set(v).issubset(ok_ch):
                return u.inv(tid, "bad_input")
            for s in (a, b, c):
                if not u.digits(s) or (len(s) > 1 and s[0] == "0") or int(s) > 100:
                    return u.inv(tid, "bad_input")
            pa, qa, da = int(a), int(b), int(c)
            names.add(v)
            sc = rhe(40 * pa + 35 * qa + 25 * da, 100)
            recs.append((v, sc, qa))
        recs.sort(key=lambda r: (-r[1], -r[2], r[0]))
        pr = sorted(r[0] for r in recs if r[1] >= 85 and r[2] >= 80)
        return {
            "task_id": tid,
            "status": "valid",
            "vendor_count": len(recs),
            "ranked_names": [r[0] for r in recs],
            "top_vendor": recs[0][0],
            "top_score": recs[0][1],
            "preferred_vendors": pr,
            "has_preferred": bool(pr),
        }

    def fn_check_xml_xpath(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        doc = d["xml_doc"]
        tag = u.str_id(d["target_tag"], 32)
        flt = d["attr_filter"]
        if tag is None or type(doc) is not str or type(flt) is not str:
            return u.inv(tid, "bad_input")
        if any(not (c.isalnum() or c in "_-") for c in tag):
            return u.inv(tid, "bad_input")
        for s in (doc, flt):
            for ch in s:
                if ord(ch) < 32 or ord(ch) >= 127:
                    return u.inv(tid, "bad_input")
        ak, av = "", ""
        if flt.strip():
            eq = flt.find("=")
            if eq == -1:
                return u.inv(tid, "bad_input")
            ak, av = flt[:eq].strip(), flt[eq + 1:].strip()
            if not ak or not av or any(not (c.isalnum() or c == "_") for c in ak) or "'" in av or '"' in av:
                return u.inv(tid, "bad_input")
        w = doc.strip()
        if not w.startswith("<") or not w.endswith(">"):
            return u.inv(tid, "bad_xml")
        stk = []
        found = []
        pos = 0
        ln = len(w)
        while pos < ln:
            if w[pos] != "<":
                nxt = w.find("<", pos)
                if nxt == -1:
                    return u.inv(tid, "bad_xml")
                if stk:
                    stk[-1][2] += w[pos:nxt]
                pos = nxt
                continue
            end = w.find(">", pos)
            if end == -1:
                return u.inv(tid, "bad_xml")
            body = w[pos + 1:end].strip()
            if not body:
                return u.inv(tid, "bad_xml")
            if body[0] == "/":
                cl = body[1:].strip()
                if not stk or stk[-1][0] != cl:
                    return u.inv(tid, "bad_xml")
                nm, amap, text = stk.pop()
                if nm == tag and (not ak or amap.get(ak) == av):
                    found.append(text.strip())
            else:
                sc = body.endswith("/")
                if sc:
                    body = body[:-1].strip()
                parts = body.split(" ", 1)
                nm = parts[0]
                rest = parts[1].strip() if len(parts) > 1 else ""
                if not nm or any(not (c.isalnum() or c in "_-") for c in nm):
                    return u.inv(tid, "bad_xml")
                amap = {}
                k = 0
                while k < len(rest):
                    while k < len(rest) and rest[k] == " ":
                        k += 1
                    if k >= len(rest):
                        break
                    ep = rest.find("=", k)
                    if ep == -1 or ep + 1 >= len(rest) or rest[ep + 1] not in ("'", '"'):
                        return u.inv(tid, "bad_xml")
                    q = rest[ep + 1]
                    qe = rest.find(q, ep + 2)
                    if qe == -1:
                        return u.inv(tid, "bad_xml")
                    amap[rest[k:ep].strip()] = rest[ep + 2:qe]
                    k = qe + 1
                if sc:
                    if nm == tag and (not ak or amap.get(ak) == av):
                        found.append("")
                else:
                    stk.append([nm, amap, ""])
            pos = end + 1
        if stk:
            return u.inv(tid, "bad_xml")
        xp = ("//" + tag + "[@" + ak + "='" + av + "']") if ak else ("//" + tag)
        cmd = ["xmlstarlet", "sel", "-t", "-v", xp, "-n", "input.xml"]
        out = {
            "task_id": tid,
            "status": "valid",
            "xpath": xp,
            "argv": cmd,
            "matched_n": len(found),
            "matched_values": found,
            "query_ok": len(found) > 0,
        }
        return out

    CHECK_FNS = {
        "rfp-checklist-extract": fn_check_rfp_check,
        "sla-breach-check": fn_check_sla_breach,
        "timesheet-rollup": fn_check_time_rollup,
        "vendor-scorecard-calc": fn_check_vendor_sc,
        "sec-xmlstarlet-xpath-argv": fn_check_xml_xpath,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "ytdlp_arch": "sec-yt-dlp-safe-archive",
        "zellij_kdl": "sec-zellij-kdl-keybind-lint",
        "zsh_fpath": "sec-zsh-completion-fpath",
        "sed_synth": "sed-edit-script-synth",
        "sc_patch": "shellcheck-fix-patch",
    }

    def fn_check_ytdlp_arch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        fn = u.str_id(d["archive_file"], 64)
        ht = u.int_in(d["max_height"], 360, 2160)
        rt = u.int_in(d["rate_kbps"], 100, 50000)
        sb = d["embed_subs"]
        if fn is None or ht not in {360, 480, 720, 1080, 2160} or rt is None or type(sb) is not bool:
            return u.inv(tid, "bad_input")
        if fn[0] == "/" or ".." in fn or any(not (c.isalnum() or c in "_-.") for c in fn):
            return u.inv(tid, "bad_input")
        lines = [
            "--download-archive " + fn,
            "--format bestvideo[height<=" + str(ht) + "]+bestaudio/best",
            "--limit-rate " + str(rt) + "K",
            "--no-overwrites",
            "--restrict-filenames",
        ]
        if sb:
            lines.append("--embed-subs")
        out = {
            "task_id": tid,
            "status": "valid",
            "opt_count": len(lines),
            "max_height": ht,
            "safe_conf": True,
            "conf_text": "\n".join(lines),
        }
        return out

    def fn_check_zellij_kdl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["kdl_raw"], 210)
        if txt is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        lines = [p.strip() for p in txt.split(";") if p.strip()]
        if len(lines) < 1 or len(lines) > 20:
            return u.inv(tid, "bad_input")
        mset = ("normal", "pane", "tab", "locked", "shared")
        k_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_+-")
        a_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        op = cl = dpt = 0
        underflow = False
        stk = []
        bc = 0
        once = set()
        dup_s = set()
        for ln in lines:
            if ln == "}":
                cl += 1
                dpt -= 1
                if dpt < 0:
                    underflow = True
                if stk:
                    stk.pop()
            elif ln[-1] == "{":
                hdr = ln[:-1].strip()
                if hdr not in mset:
                    return u.inv(tid, "bad_input")
                op += 1
                dpt += 1
                stk.append(hdr)
            elif ln[:5] == "bind ":
                ws = ln.split()
                if len(ws) != 3:
                    return u.inv(tid, "bad_input")
                ky, ac = ws[1], ws[2]
                if len(ky) < 1 or len(ky) > 20 or not set(ky).issubset(k_ch):
                    return u.inv(tid, "bad_input")
                if len(ac) < 2 or len(ac) > 24 or not set(ac).issubset(a_ch):
                    return u.inv(tid, "bad_input")
                scope = stk[-1] if stk else "root"
                sig = f"{scope}:{ky}"
                if sig in once:
                    dup_s.add(sig)
                else:
                    once.add(sig)
                bc += 1
            else:
                return u.inv(tid, "bad_input")
        if bc == 0:
            return u.inv(tid, "bad_input")
        ok_br = (op == cl) and (not underflow)
        dl = sorted(dup_s)
        return {
            "task_id": tid,
            "status": "valid",
            "open_br": op,
            "close_br": cl,
            "brace_balanced": ok_br,
            "bind_count": bc,
            "dup_binds": dl,
            "kdl_clean": ok_br and len(dl) == 0,
        }

    def fn_check_zsh_fpath(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        dir_n = u.int_in(d["dirs"], 1, 500)
        ext_n = u.int_in(d["exist_n"], 0, 500)
        wr_n = u.int_in(d["world_wr"], 0, 500)
        if any(v is None for v in (dir_n, ext_n, wr_n)) or ext_n > dir_n or wr_n > ext_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        dead = dir_n - ext_n
        ok_d = ext_n - wr_n
        sbps = rhe(ok_d * 10000, dir_n)
        clean = (dead == 0) and (wr_n == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_dirs": dead,
            "safe_dirs": ok_d,
            "safe_bps": sbps,
            "compinit_clean": clean,
        }

    def fn_check_sed_synth(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["pairs_raw"], 210)
        sep = d["delim"]
        if txt is None or type(sep) is not str or sep not in {"/", "|", "#"} or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        items = [r.strip() for r in txt.split(";")]
        if len(items) < 1 or len(items) > 8:
            return u.inv(tid, "bad_input")
        ps = []
        pivot = None
        for it in items:
            tl = it.find("~")
            if tl <= 0:
                return u.inv(tid, "bad_input")
            x, y = it[:tl].strip(), it[tl + 1:].strip()
            if len(x) < 1 or len(x) > 40 or len(y) < 1 or len(y) > 40:
                return u.inv(tid, "bad_input")
            for badc in ("\\", "&", "~", sep):
                if badc in x or badc in y:
                    return u.inv(tid, "bad_input")
            ps.append((x, y))
            if pivot is None and x != y:
                pivot = (x, y)
        if pivot is None:
            return u.inv(tid, "bad_input")
        x0, y0 = pivot
        l = 0
        ml = min(len(x0), len(y0))
        while l < ml and x0[l] == y0[l]:
            l += 1
        r = 0
        while r < len(x0) - l and r < len(y0) - l and x0[-1 - r] == y0[-1 - r]:
            r += 1
        src_s = x0[l:len(x0) - r]
        dst_s = y0[l:len(y0) - r]
        hits = sum(1 for x, y in ps if src_s and x.replace(src_s, dst_s, 1) == y)
        ok = bool(src_s) and hits == len(ps)
        expr = f"s{sep}{src_s}{sep}{dst_s}{sep}" if ok else ""
        return {
            "task_id": tid,
            "status": "valid",
            "pair_count": len(ps),
            "matched_count": hits,
            "sed_cmd": expr,
            "sed_argv": (["sed", "-e", expr] if ok else []),
            "sed_verified": ok,
        }

    def fn_check_sc_patch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        src = d["sh_src"]
        cds = d["sc_codes"]
        if type(src) is not str or type(cds) is not str:
            return u.inv(tid, "bad_input")
        for s in (src, cds):
            for ch in s:
                if ord(ch) < 32 or ord(ch) >= 127:
                    return u.inv(tid, "bad_input")
        stmts = [x.strip() for x in src.strip().split(";") if x.strip()]
        cset = {x.strip() for x in cds.strip().split("|") if x.strip()}
        if len(stmts) < 1 or len(stmts) > 20 or not cset or not cset.issubset({"SC2086", "SC2164", "SC2006"}):
            return u.inv(tid, "bad_input")
        cnt = 0
        out_cmds = []
        for st in stmts:
            line = st
            if "SC2006" in cset and "`" in line:
                if (line.count("`") & 1) == 1:
                    return u.inv(tid, "bad_input")
                parts = line.split("`")
                rebuilt = [parts[0]]
                for k in range(1, len(parts), 2):
                    rebuilt.append("$(" + parts[k] + ")")
                    cnt += 1
                    if k + 1 < len(parts):
                        rebuilt.append(parts[k + 1])
                line = "".join(rebuilt)
            if "SC2086" in cset:
                ws = line.split(" ")
                for i, w in enumerate(ws):
                    if len(w) > 1 and w[0] == "$" and w[1] != "(" and (w[1].isalpha() or w[1] in ("_", "{")):
                        ws[i] = '"' + w + '"'
                        cnt += 1
                line = " ".join(ws)
            if "SC2164" in cset and line[:3] == "cd " and line.find("||") == -1:
                line += " || exit 1"
                cnt += 1
            out_cmds.append(line)
        out = {
            "task_id": tid,
            "status": "valid",
            "cmd_count": len(stmts),
            "fixed_n": cnt,
            "patched_src": "; ".join(out_cmds),
            "shellcheck_clean": cnt > 0,
        }
        return out

    CHECK_FNS = {
        "sec-yt-dlp-safe-archive": fn_check_ytdlp_arch,
        "sec-zellij-kdl-keybind-lint": fn_check_zellij_kdl,
        "sec-zsh-completion-fpath": fn_check_zsh_fpath,
        "sed-edit-script-synth": fn_check_sed_synth,
        "shellcheck-fix-patch": fn_check_sc_patch,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "ssh_tun": "ssh-tunnel-argv-gen",
        "starship_cf": "starship-toml-gen",
        "tar_safety": "tar-extract-safety-plan",
        "bpf_filter": "tcpdump-bpf-filter",
        "tmux_lay": "tmux-layout-conf",
    }

    def fn_check_ssh_tun(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["tun_spec"], 210)
        if txt is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if not {"mode", "bind_port", "host", "user"}.issubset(mp) or (set(mp) - {"mode", "bind_port", "host", "user", "dst_host", "dst_port", "jump"}):
            return u.inv(tid, "bad_input")
        h_ch = set("abcdefghijklmnopqrstuvwxyz0123456789-")
        u_ch = h_ch | {"_"}
        def _chk_h(h, loc=False):
            if loc and h == "localhost":
                return True
            if len(h) < 3 or len(h) > 64 or h[0] == "-":
                return False
            ps = h.split(".")
            if len(ps) == 4 and all(u.digits(x) and not (len(x) > 1 and x[0] == "0") and int(x) < 256 for x in ps):
                return True
            if len(ps) < 2:
                return False
            return all(1 <= len(x) <= 63 and x[0] != "-" and x[-1] != "-" and set(x).issubset(h_ch) for x in ps)
        def _pt(s):
            if not u.digits(s) or (len(s) > 1 and s[0] == "0"):
                return None
            n = int(s)
            return n if 1 <= n <= 65535 else None
        m, us, hs = mp["mode"], mp["user"], mp["host"]
        bp = _pt(mp["bind_port"])
        if m not in {"L", "R", "D"} or bp is None or not _chk_h(hs):
            return u.inv(tid, "bad_input")
        if len(us) < 1 or len(us) > 24 or us[0] < "a" or us[0] > "z" or not set(us).issubset(u_ch):
            return u.inv(tid, "bad_input")
        j = mp.get("jump")
        if j is not None and not _chk_h(j):
            return u.inv(tid, "bad_input")
        cmd = ["ssh", "-N", "-T", "-o", "ExitOnForwardFailure=yes"] + (["-J", j] if j else [])
        if m == "D":
            if "dst_host" in mp or "dst_port" in mp:
                return u.inv(tid, "bad_input")
            cmd += ["-D", f"127.0.0.1:{bp}"]
        else:
            if "dst_host" not in mp or "dst_port" not in mp:
                return u.inv(tid, "bad_input")
            dh, dp = mp["dst_host"], _pt(mp["dst_port"])
            if not _chk_h(dh, True) or dp is None:
                return u.inv(tid, "bad_input")
            cmd += [f"-{m}", f"127.0.0.1:{bp}:{dh}:{dp}"]
        cmd += ["--", f"{us}@{hs}"]
        return {
            "task_id": tid,
            "status": "valid",
            "mode": m,
            "bind_privileged": bp <= 1023,
            "hop_count": 2 if j else 1,
            "ssh_argv": cmd,
            "nonroot_safe": bp >= 1024,
        }

    def fn_check_starship_cf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ms = d["modules"]
        cl = d["accent_color"]
        to = u.int_in(d["timeout_ms"], 50, 5000)
        cols = ("cyan", "green", "blue", "yellow", "purple", "red")
        allowed = ("directory", "git_branch", "git_status", "python", "rust", "nodejs", "cmd_duration", "character")
        if type(ms) is not str or type(cl) is not str or cl not in cols or to is None:
            return u.inv(tid, "bad_input")
        for ch in ms:
            if ord(ch) < 32 or ord(ch) >= 127:
                return u.inv(tid, "bad_input")
        mlist = [x.strip() for x in ms.split("|") if x.strip()]
        if not mlist or len(set(mlist)) != len(mlist) or any(x not in allowed for x in mlist):
            return u.inv(tid, "bad_input")
        sn = sum(1 for x in mlist if x in ("git_status", "nodejs", "rust"))
        out_lns = ["command_timeout = " + str(to), 'format = "' + "".join("$" + x for x in mlist) + '"']
        for x in mlist:
            out_lns.append("[" + x + "]")
            out_lns.append('style = "bold ' + cl + '"')
        out = {
            "task_id": tid,
            "status": "valid",
            "module_count": len(mlist),
            "slow_mods": sn,
            "prompt_snappy": (sn == 0) and (to <= 500),
            "toml_text": "\n".join(out_lns),
        }
        return out

    def fn_check_tar_safety(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        af = u.str_id(d["arch_file"], 48)
        mr = u.str_id(d["members_raw"], 210)
        dd = u.str_id(d["dest_dir"], 48)
        if af is None or mr is None or dd is None or any(ord(c) > 126 for c in af + mr + dd):
            return u.inv(tid, "bad_input")
        p_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._/-")
        def _sp(p):
            if len(p) < 1 or len(p) > 48 or p[0] in "/-" or p[-1] == "/" or "//" in p or ".." in p or not set(p).issubset(p_ch):
                return False
            return not any(s in ("", ".", "..") for s in p.split("/"))
        if not _sp(af) or not _sp(dd) or not any(af.endswith(e) for e in (".tar", ".tar.gz", ".tgz", ".tar.xz", ".tar.zst")):
            return u.inv(tid, "bad_input")
        items = [r.strip() for r in mr.split(";")]
        if len(items) < 1 or len(items) > 12:
            return u.inv(tid, "bad_input")
        dc = ac = sc = 0
        for it in items:
            col = it.find(":")
            if col <= 0:
                return u.inv(tid, "bad_input")
            k, p = it[:col].strip(), it[col + 1:].strip()
            if k not in {"f", "d", "l"} or len(p) < 1 or len(p) > 60 or any(c.isspace() for c in p):
                return u.inv(tid, "bad_input")
            if ".." in p.split("/"):
                dc += 1
            if p[0] == "/":
                ac += 1
            if k == "l":
                sc += 1
        ok = (dc + ac + sc) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "member_count": len(items),
            "dotdot_count": dc,
            "abs_count": ac,
            "symlink_count": sc,
            "tar_argv": (["tar", "-x", "--no-same-owner", "--no-same-permissions", "-C", dd, "-f", af] if ok else []),
            "safe_to_extract": ok,
        }

    def fn_check_bpf_filter(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pps_n = u.int_in(d["pkts_sec"], 1, 10000000)
        snp_b = u.int_in(d["snaplen"], 64, 65535)
        sec_n = u.int_in(d["dur_sec"], 1, 86400)
        if any(v is None for v in (pps_n, snp_b, sec_n)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        all_p = pps_n * sec_n
        mb = rhe(all_p * snp_b, 1048576)
        full = snp_b >= 1514
        return {
            "task_id": tid,
            "status": "valid",
            "total_packets": all_p,
            "est_capture_mb": mb,
            "full_frame": full,
        }

    def fn_check_tmux_lay(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["lay_spec"], 210)
        if txt is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"session", "cols", "rows", "panes"}:
            return u.inv(tid, "bad_input")
        ok_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        sn = mp["session"]
        if len(sn) < 1 or len(sn) > 24 or not sn[0].isalnum() or not set(sn).issubset(ok_ch):
            return u.inv(tid, "bad_input")
        def _pi(tok, a, b):
            if not u.digits(tok) or (len(tok) > 1 and tok[0] == "0"):
                return None
            n = int(tok)
            return n if a <= n <= b else None
        c_n = _pi(mp["cols"], 40, 1000)
        r_n = _pi(mp["rows"], 12, 400)
        if c_n is None or r_n is None:
            return u.inv(tid, "bad_input")
        ps = [x.strip() for x in mp["panes"].split("|")]
        if len(ps) < 1 or len(ps) > 6:
            return u.inv(tid, "bad_input")
        names = set()
        recs = []
        for idx, p in enumerate(ps):
            tl = p.find("~")
            if tl <= 0:
                return u.inv(tid, "bad_input")
            nm, sp = p[:tl].strip(), p[tl + 1:].strip()
            if len(nm) < 1 or len(nm) > 16 or nm in names or not set(nm).issubset(ok_ch):
                return u.inv(tid, "bad_input")
            if idx == 0:
                if sp != "root":
                    return u.inv(tid, "bad_input")
            elif sp not in ("h", "v"):
                return u.inv(tid, "bad_input")
            names.add(nm)
            recs.append((nm, sp))
        hc = 1 + sum(1 for _, s in recs[1:] if s == "h")
        vc = 1 + sum(1 for _, s in recs[1:] if s == "v")
        w = (c_n + 1 - hc) // hc
        h = (r_n + 1 - vc) // vc
        out_c = [f"new-session -d -s {sn} -n {recs[0][0]}"]
        for _, s in recs[1:]:
            out_c.append(f"split-window -{s} -t {sn}")
        out_c.append(f"select-layout -t {sn} tiled")
        return {
            "task_id": tid,
            "status": "valid",
            "pane_count": len(recs),
            "pane_cols": w,
            "pane_rows": h,
            "tmux_cmds": out_c,
            "readable": w >= 40 and h >= 10,
        }

    CHECK_FNS = {
        "ssh-tunnel-argv-gen": fn_check_ssh_tun,
        "starship-toml-gen": fn_check_starship_cf,
        "tar-extract-safety-plan": fn_check_tar_safety,
        "tcpdump-bpf-filter": fn_check_bpf_filter,
        "tmux-layout-conf": fn_check_tmux_lay,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Purchase order text to verified JSON": "po-to-json",
  "Plan feature notes to consistent pricing matrix JSON & Markdown": "pricing-tier-matrix",
  "Messy supplier SKU sheet to clean e-commerce JSON": "product-catalog-normalize",
  "Task durations & dependencies to critical-path start/finish dates": "project-gantt-deps",
  "Signed quote vs final invoice to line-by-line variance report": "quote-to-invoice-diff",
  "RFP section text to compliance checklist JSON": "rfp-checklist-extract",
  "XML document + query spec to verified xmlstarlet XPath command": "sec-xmlstarlet-xpath-argv",
  "Media playlist backup spec to safe yt-dlp.conf options file": "sec-yt-dlp-safe-archive",
  "Zellij config.kdl to balanced braces & keybind collision audit": "sec-zellij-kdl-keybind-lint",
  "Zsh completion directory list to clean fpath & compinit block": "sec-zsh-completion-fpath",
  "Before/after text examples to verified POSIX sed script": "sed-edit-script-synth",
  "POSIX/bash script + SC warning codes to minimal quoted patch": "shellcheck-fix-patch",
  "Ticket timestamps to SLA compliance report": "sla-breach-check",
  "Local/remote/SOCKS port-forward spec to safe ssh -L/-R/-D args": "ssh-tunnel-argv-gen",
  "Prompt modules & color spec to valid ~/.config/starship.toml": "starship-toml-gen",
  "Archive format + extract/create spec to safe tar argv": "tar-extract-safety-plan",
  "Packet-capture intent to syntactically valid BPF filter string": "tcpdump-bpf-filter",
  "Daily work log to billable client hours JSON": "timesheet-rollup",
  "Workspace pane/window spec to valid tmux/zellij layout config": "tmux-layout-conf",
  "Weighted vendor evaluation scores to ranked scorecard JSON": "vendor-scorecard-calc"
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
