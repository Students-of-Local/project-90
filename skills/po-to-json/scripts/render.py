#!/usr/bin/env python3
"""Deterministic renderer for po-to-json."""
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

    def fn_render_po_verify(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["po_raw"], 210)
        if raw is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"po_id", "currency", "disc_bps", "ship_c", "lines"}:
            return u.inv(tid, "bad_input")
        pid, cur = kv["po_id"], kv["currency"]
        if not (3 <= len(pid) <= 20) or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in pid):
            return u.inv(tid, "bad_input")
        if cur not in ("USD", "EUR", "GBP", "CAD"):
            return u.inv(tid, "bad_input")
        def _num(s, lo, hi):
            if not u.digits(s) or (len(s) > 1 and s[0] == "0"):
                return None
            val = int(s)
            return val if lo <= val <= hi else None
        db = _num(kv["disc_bps"], 0, 5000)
        sc = _num(kv["ship_c"], 0, 5000000)
        if db is None or sc is None:
            return u.inv(tid, "bad_input")
        litems = [x.strip() for x in kv["lines"].split(",")]
        if not (1 <= len(litems) <= 8):
            return u.inv(tid, "bad_input")
        seen_s = set()
        tot_u = 0
        gross = 0
        for it in litems:
            if "@" not in it:
                return u.inv(tid, "bad_input")
            sku, rhs = it.split("@", 1)
            sku, rhs = sku.strip(), rhs.strip()
            if not (2 <= len(sku) <= 20) or sku in seen_s or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in sku):
                return u.inv(tid, "bad_input")
            if "x" not in rhs:
                return u.inv(tid, "bad_input")
            qs, cs = rhs.split("x", 1)
            qty = _num(qs.strip(), 1, 10000)
            uc = _num(cs.strip(), 1, 10000000)
            if qty is None or uc is None:
                return u.inv(tid, "bad_input")
            seen_s.add(sku)
            tot_u += qty
            gross += qty * uc
        disc = u.div_he(gross * db, 10000)
        net = gross - disc + sc
        return {
            "task_id": tid,
            "status": "valid",
            "po_id": pid,
            "currency": cur,
            "line_count": len(litems),
            "total_units": tot_u,
            "gross_cents": gross,
            "discount_cents": disc,
            "po_total_cents": net,
            "po_ok": net > 0,
        }

    def fn_render_tier_matrix(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["tiers"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.strip().split(";") if x.strip()]
        if not (1 <= len(rows) <= 10):
            return u.inv(tid, "bad_input")
        parsed = []
        seen_names = set()
        all_feats = set()
        for r in rows:
            ps = [p.strip() for p in r.split("|")]
            if len(ps) != 5 or not ps[0] or ps[0] in seen_names:
                return u.inv(tid, "bad_input")
            if not (u.digits(ps[1]) and u.digits(ps[2]) and u.digits(ps[3])):
                return u.inv(tid, "bad_input")
            mc, yd, st = int(ps[1]), int(ps[2]), int(ps[3])
            if not (100 <= mc <= 1000000 and 0 <= yd <= 5000 and 1 <= st <= 10000):
                return u.inv(tid, "bad_input")
            feats = [f.strip() for f in ps[4].split(",") if f.strip()]
            if not feats:
                return u.inv(tid, "bad_input")
            seen_names.add(ps[0])
            all_feats.update(feats)
            yr_full = mc * 12 * st
            yr_net = u.div_he(yr_full * (10000 - yd), 10000)
            parsed.append((ps[0], mc, yr_net, st, feats))
        mono = all(parsed[i][1] < parsed[i + 1][1] for i in range(len(parsed) - 1))
        md = ["| Tier | MoCents | YrNetCents | Seats | Features |", "|---|---:|---:|---:|---|"]
        for nm, mc, yn, st, fs in parsed:
            md.append(f"| {nm} | {mc} | {yn} | {st} | {', '.join(fs)} |")
        res = {
            "task_id": tid,
            "status": "valid",
            "tiers_n": len(parsed),
            "unique_features_n": len(all_feats),
            "max_annual_net_cents": max(x[2] for x in parsed),
            "monotonic_price": mono,
            "markdown_table": "\n".join(md),
        }
        return res

    def fn_render_sku_norm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["skus_raw"], 210)
        if raw is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.split(";")]
        if not (1 <= len(rows) <= 10):
            return u.inv(tid, "bad_input")
        def _gtin_ok(g):
            if not u.digits(g):
                return False
            if len(g) == 13:
                s = sum(int(g[i]) * (1 if i % 2 == 0 else 3) for i in range(12))
                return (10 - (s % 10)) % 10 == int(g[12])
            if len(g) == 12:
                s = sum(int(g[i]) * (3 if i % 2 == 0 else 1) for i in range(11))
                return (10 - (s % 10)) % 10 == int(g[11])
            return False
        seen = set()
        bad_g = []
        miss_i = []
        ready = 0
        for row in rows:
            cols = [c.strip() for c in row.split("|")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            sku, gtin, pcs, img = cols[0].upper(), cols[1], cols[2], cols[3]
            if not (2 <= len(sku) <= 20) or sku in seen or any(not (("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in sku):
                return u.inv(tid, "bad_input")
            if gtin != "-" and (not (1 <= len(gtin) <= 14) or not u.digits(gtin)):
                return u.inv(tid, "bad_input")
            if not u.digits(pcs) or (len(pcs) > 1 and pcs[0] == "0") or not (1 <= int(pcs) <= 10000000):
                return u.inv(tid, "bad_input")
            if img != "-":
                if not (1 <= len(img) <= 40) or img[0] in "/-" or img[-1] == "/" or "//" in img or ".." in img:
                    return u.inv(tid, "bad_input")
                if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._/-") for c in img):
                    return u.inv(tid, "bad_input")
                if any(seg in ("", ".", "..") for seg in img.split("/")):
                    return u.inv(tid, "bad_input")
                if not (img.endswith(".png") or img.endswith(".jpg") or img.endswith(".webp")):
                    return u.inv(tid, "bad_input")
            seen.add(sku)
            g_ok = _gtin_ok(gtin)
            i_ok = img != "-"
            if not g_ok:
                bad_g.append(sku)
            if not i_ok:
                miss_i.append(sku)
            if g_ok and i_ok:
                ready += 1
        bad_g.sort()
        miss_i.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "sku_count": len(rows),
            "bad_gtin_skus": bad_g,
            "missing_img_skus": miss_i,
            "ready_count": ready,
            "ready_bps": u.div_he(ready * 10000, len(rows)),
            "catalog_ready": ready == len(rows),
        }

    def fn_render_gantt_cpm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        da = u.int_in(d["dur_a"], 1, 365)
        db = u.int_in(d["dur_b"], 1, 365)
        dc = u.int_in(d["dur_c"], 1, 365)
        td = u.int_in(d["target_d"], 1, 1000)
        if None in (da, db, dc, td):
            return u.inv(tid, "bad_input")
        crit_d = max(da, db) + dc
        slack_d = td - crit_d
        branch_float = abs(da - db)
        return {
            "task_id": tid,
            "status": "valid",
            "critical_days": crit_d,
            "schedule_slack": slack_d,
            "branch_float": branch_float,
            "on_schedule": slack_d >= 0,
        }

    def fn_render_quote_diff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        qr = u.str_id(d["quote_raw"], 160)
        ir = u.str_id(d["inv_raw"], 160)
        tb = u.int_in(d["tol_bps"], 0, 1000)
        if qr is None or ir is None or tb is None or any(ord(c) > 126 for c in qr) or any(ord(c) > 126 for c in ir):
            return u.inv(tid, "bad_input")
        def _parse(s):
            out = {}
            rows = [x.strip() for x in s.split(";")]
            if not (1 <= len(rows) <= 8):
                return None
            for row in rows:
                if "=" not in row:
                    return None
                k, v = row.split("=", 1)
                k, v = k.strip(), v.strip()
                if not (2 <= len(k) <= 20) or k in out or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in k):
                    return None
                if not u.digits(v) or (len(v) > 1 and v[0] == "0"):
                    return None
                amt = int(v)
                if not (1 <= amt <= 100000000):
                    return None
                out[k] = amt
            return out
        qm = _parse(qr)
        im = _parse(ir)
        if qm is None or im is None:
            return u.inv(tid, "bad_input")
        qt = sum(qm.values())
        it = sum(im.values())
        var_c = it - qt
        var_b = u.div_he(var_c * 10000, qt)
        over = sorted(k for k, v in im.items() if v > qm.get(k, 0))
        miss_s = sorted(k for k in qm if k not in im)
        return {
            "task_id": tid,
            "status": "valid",
            "quote_total_c": qt,
            "inv_total_c": it,
            "variance_cents": var_c,
            "variance_bps": var_b,
            "over_skus": over,
            "missing_skus": miss_s,
            "within_tol": (abs(var_b) <= tb) and (len(miss_s) == 0),
        }

    RENDER_FNS = {
        "po-to-json": fn_render_po_verify,
        "pricing-tier-matrix": fn_render_tier_matrix,
        "product-catalog-normalize": fn_render_sku_norm,
        "project-gantt-deps": fn_render_gantt_cpm,
        "quote-to-invoice-diff": fn_render_quote_diff,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "rfp_check": "rfp-checklist-extract",
        "sla_breach": "sla-breach-check",
        "time_rollup": "timesheet-rollup",
        "vendor_sc": "vendor-scorecard-calc",
        "xml_xpath": "sec-xmlstarlet-xpath-argv",
    }

    def fn_render_rfp_check(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["rfp_raw"], 210)
        if raw is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.split(";")]
        if not (1 <= len(rows) <= 12):
            return u.inv(tid, "bad_input")
        seen = set()
        m_tot = 0
        o_tot = 0
        m_gaps = []
        o_gaps = []
        for row in rows:
            cols = [p.strip() for p in row.split("|")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            rid, lvl, met = cols
            if not (2 <= len(rid) <= 16) or rid in seen or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in rid):
                return u.inv(tid, "bad_input")
            if lvl not in ("SHALL", "MUST", "SHOULD", "MAY") or met not in ("yes", "no"):
                return u.inv(tid, "bad_input")
            seen.add(rid)
            if lvl in ("SHALL", "MUST"):
                m_tot += 1
                if met == "no":
                    m_gaps.append(rid)
            else:
                o_tot += 1
                if met == "no":
                    o_gaps.append(rid)
        if m_tot < 1:
            return u.inv(tid, "bad_input")
        m_gaps.sort()
        o_gaps.sort()
        mbps = u.div_he((m_tot - len(m_gaps)) * 10000, m_tot)
        return {
            "task_id": tid,
            "status": "valid",
            "mand_total": m_tot,
            "mand_gaps": m_gaps,
            "opt_total": o_tot,
            "opt_gaps": o_gaps,
            "mand_bps": mbps,
            "bid_eligible": len(m_gaps) == 0,
        }

    def fn_render_sla_breach(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tk = u.int_in(d["tickets"], 1, 500000)
        br = u.int_in(d["breached"], 0, 500000)
        tb = u.int_in(d["target_bps"], 5000, 10000)
        if None in (tk, br, tb) or br > tk:
            return u.inv(tid, "bad_input")
        met_n = tk - br
        comp_bps = u.div_he(met_n * 10000, tk)
        sla_ok = comp_bps >= tb
        return {
            "task_id": tid,
            "status": "valid",
            "met_tickets": met_n,
            "compliance_bps": comp_bps,
            "sla_met": sla_ok,
        }

    def fn_render_time_rollup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["log_raw"], 210)
        hc = u.int_in(d["hr_cents"], 1000, 100000)
        if raw is None or hc is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        days = {"Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"}
        def _hhmm(t):
            if len(t) != 5 or t[2] != ":" or not u.digits(t[:2]) or not u.digits(t[3:]):
                return None
            h, m = int(t[:2]), int(t[3:])
            if not (0 <= h <= 23 and 0 <= m <= 59):
                return None
            return h * 60 + m
        rows = [x.strip() for x in raw.split(";")]
        if not (1 <= len(rows) <= 12):
            return u.inv(tid, "bad_input")
        bm = 0
        nm = 0
        for row in rows:
            cols = [p.strip() for p in row.split("|")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            dy, span, kind = cols
            if dy not in days or kind not in ("bill", "nonb") or "-" not in span:
                return u.inv(tid, "bad_input")
            st_s, en_s = span.split("-", 1)
            st = _hhmm(st_s.strip())
            en = _hhmm(en_s.strip())
            if st is None or en is None or en <= st:
                return u.inv(tid, "bad_input")
            dur = en - st
            if kind == "bill":
                bm += dur
            else:
                nm += dur
        tot = bm + nm
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(rows),
            "bill_mins": bm,
            "nonb_mins": nm,
            "total_mins": tot,
            "util_bps": u.div_he(bm * 10000, tot),
            "billable_cents": u.div_he(bm * hc, 60),
        }

    def fn_render_vendor_sc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["vendors_raw"], 210)
        if raw is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.split(";")]
        if not (1 <= len(rows) <= 8):
            return u.inv(tid, "bad_input")
        seen = set()
        scored = []
        for row in rows:
            cols = [p.strip() for p in row.split("|")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            nm, ps, qs, ds = cols
            if not (2 <= len(nm) <= 20) or nm in seen or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in nm):
                return u.inv(tid, "bad_input")
            vals = []
            for s in (ps, qs, ds):
                if not u.digits(s) or (len(s) > 1 and s[0] == "0") or int(s) > 100:
                    return u.inv(tid, "bad_input")
                vals.append(int(s))
            seen.add(nm)
            ws = u.div_he(vals[0] * 40 + vals[1] * 35 + vals[2] * 25, 100)
            scored.append((nm, ws, vals[1]))
        scored.sort(key=lambda x: (-x[1], -x[2], x[0]))
        pref = sorted(nm for nm, ws, q in scored if ws >= 85 and q >= 80)
        return {
            "task_id": tid,
            "status": "valid",
            "vendor_count": len(scored),
            "ranked_names": [x[0] for x in scored],
            "top_vendor": scored[0][0],
            "top_score": scored[0][1],
            "preferred_vendors": pref,
            "has_preferred": len(pref) > 0,
        }

    def fn_render_xml_xpath(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["xml_doc"]
        tgt = u.str_id(d["target_tag"], 32)
        af = d["attr_filter"]
        if tgt is None or type(raw) is not str or type(af) is not str:
            return u.inv(tid, "bad_input")
        if not all(c.isalnum() or c in ("_", "-") for c in tgt):
            return u.inv(tid, "bad_input")
        for s in (raw, af):
            if not s.isascii() or "\n" in s or "\r" in s or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return u.inv(tid, "bad_input")
        fk, fv = "", ""
        if af.strip():
            if "=" not in af:
                return u.inv(tid, "bad_input")
            fk, fv = af.split("=", 1)
            fk, fv = fk.strip(), fv.strip()
            if not fk or not fv or not all(c.isalnum() or c == "_" for c in fk) or "'" in fv or '"' in fv:
                return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (s.startswith("<") and s.endswith(">")):
            return u.inv(tid, "bad_xml")
        stack = []
        matches = []
        i, n = 0, len(s)
        while i < n:
            if s[i] == "<":
                gt = s.find(">", i)
                if gt == -1:
                    return u.inv(tid, "bad_xml")
                inside = s[i + 1:gt].strip()
                if not inside:
                    return u.inv(tid, "bad_xml")
                if inside.startswith("/"):
                    cname = inside[1:].strip()
                    if not stack or stack[-1][0] != cname:
                        return u.inv(tid, "bad_xml")
                    tname, attrs, txt_buf = stack.pop()
                    if tname == tgt and (not fk or attrs.get(fk) == fv):
                        matches.append("".join(txt_buf).strip())
                else:
                    self_close = inside.endswith("/")
                    if self_close:
                        inside = inside[:-1].strip()
                    sp = inside.find(" ")
                    tname = inside if sp == -1 else inside[:sp]
                    attr_s = "" if sp == -1 else inside[sp + 1:].strip()
                    if not tname or not all(c.isalnum() or c in ("_", "-") for c in tname):
                        return u.inv(tid, "bad_xml")
                    attrs = {}
                    ap = 0
                    while ap < len(attr_s):
                        while ap < len(attr_s) and attr_s[ap] == " ":
                            ap += 1
                        if ap >= len(attr_s):
                            break
                        eq = attr_s.find("=", ap)
                        if eq == -1 or eq + 1 >= len(attr_s) or attr_s[eq + 1] not in ("'", '"'):
                            return u.inv(tid, "bad_xml")
                        q = attr_s[eq + 1]
                        ed = attr_s.find(q, eq + 2)
                        if ed == -1:
                            return u.inv(tid, "bad_xml")
                        attrs[attr_s[ap:eq].strip()] = attr_s[eq + 2:ed]
                        ap = ed + 1
                    if self_close:
                        if tname == tgt and (not fk or attrs.get(fk) == fv):
                            matches.append("")
                    else:
                        stack.append((tname, attrs, []))
                i = gt + 1
            else:
                nx = s.find("<", i)
                if nx == -1:
                    return u.inv(tid, "bad_xml")
                if stack:
                    stack[-1][2].append(s[i:nx])
                i = nx
        if stack:
            return u.inv(tid, "bad_xml")
        xpath = f"//{tgt}[@{fk}='{fv}']" if fk else f"//{tgt}"
        argv = ["xmlstarlet", "sel", "-t", "-v", xpath, "-n", "input.xml"]
        res = {
            "task_id": tid,
            "status": "valid",
            "xpath": xpath,
            "argv": argv,
            "matched_n": len(matches),
            "matched_values": matches,
            "query_ok": len(matches) >= 1,
        }
        return res

    RENDER_FNS = {
        "rfp-checklist-extract": fn_render_rfp_check,
        "sla-breach-check": fn_render_sla_breach,
        "timesheet-rollup": fn_render_time_rollup,
        "vendor-scorecard-calc": fn_render_vendor_sc,
        "sec-xmlstarlet-xpath-argv": fn_render_xml_xpath,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "ytdlp_arch": "sec-yt-dlp-safe-archive",
        "zellij_kdl": "sec-zellij-kdl-keybind-lint",
        "zsh_fpath": "sec-zsh-completion-fpath",
        "sed_synth": "sed-edit-script-synth",
        "sc_patch": "shellcheck-fix-patch",
    }

    def fn_render_ytdlp_arch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        af = u.str_id(d["archive_file"], 64)
        mh = u.int_in(d["max_height"], 360, 2160)
        rk = u.int_in(d["rate_kbps"], 100, 50000)
        es = d["embed_subs"]
        if af is None or mh not in (360, 480, 720, 1080, 2160) or rk is None or type(es) is not bool:
            return u.inv(tid, "bad_input")
        if af.startswith("/") or ".." in af or not all(c.isalnum() or c in ("_", "-", ".") for c in af):
            return u.inv(tid, "bad_input")
        opts = [
            "--download-archive " + af,
            f"--format bestvideo[height<={mh}]+bestaudio/best",
            f"--limit-rate {rk}K",
            "--no-overwrites",
            "--restrict-filenames",
        ]
        if es:
            opts.append("--embed-subs")
        res = {
            "task_id": tid,
            "status": "valid",
            "opt_count": len(opts),
            "max_height": mh,
            "safe_conf": True,
            "conf_text": "\n".join(opts),
        }
        return res

    def fn_render_zellij_kdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["kdl_raw"], 210)
        if raw is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        stmts = [x.strip() for x in raw.split(";") if x.strip()]
        if not (1 <= len(stmts) <= 20):
            return u.inv(tid, "bad_input")
        modes = {"normal", "pane", "tab", "locked", "shared"}
        open_br = 0
        close_br = 0
        depth = 0
        min_d = 0
        stack = []
        bind_cnt = 0
        seen = {}
        for st in stmts:
            if st == "}":
                close_br += 1
                depth -= 1
                if depth < min_d:
                    min_d = depth
                if stack:
                    stack.pop()
            elif st.endswith("{"):
                nm = st[:-1].strip()
                if nm not in modes:
                    return u.inv(tid, "bad_input")
                open_br += 1
                depth += 1
                stack.append(nm)
            elif st.startswith("bind "):
                toks = st.split()
                if len(toks) != 3:
                    return u.inv(tid, "bad_input")
                key, act = toks[1], toks[2]
                if not (1 <= len(key) <= 20) or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_+-") for c in key):
                    return u.inv(tid, "bad_input")
                if not (2 <= len(act) <= 24) or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in act):
                    return u.inv(tid, "bad_input")
                cur_m = stack[-1] if stack else "root"
                bk = cur_m + ":" + key
                seen[bk] = seen.get(bk, 0) + 1
                bind_cnt += 1
            else:
                return u.inv(tid, "bad_input")
        if bind_cnt < 1:
            return u.inv(tid, "bad_input")
        bal = (open_br == close_br) and (min_d >= 0)
        dups = sorted(k for k, v in seen.items() if v >= 2)
        return {
            "task_id": tid,
            "status": "valid",
            "open_br": open_br,
            "close_br": close_br,
            "brace_balanced": bal,
            "bind_count": bind_cnt,
            "dup_binds": dups,
            "kdl_clean": bal and (len(dups) == 0),
        }

    def fn_render_zsh_fpath(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        dr = u.int_in(d["dirs"], 1, 500)
        ex = u.int_in(d["exist_n"], 0, 500)
        ww = u.int_in(d["world_wr"], 0, 500)
        if None in (dr, ex, ww) or ex > dr or ww > ex:
            return u.inv(tid, "bad_input")
        stale = dr - ex
        safe_d = ex - ww
        safe_bps = u.div_he(safe_d * 10000, dr)
        return {
            "task_id": tid,
            "status": "valid",
            "stale_dirs": stale,
            "safe_dirs": safe_d,
            "safe_bps": safe_bps,
            "compinit_clean": stale == 0 and ww == 0,
        }

    def fn_render_sed_synth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["pairs_raw"], 210)
        dl = d["delim"]
        if raw is None or type(dl) is not str or dl not in ("/", "|", "#") or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.split(";")]
        if not (1 <= len(rows) <= 8):
            return u.inv(tid, "bad_input")
        pairs = []
        first_diff = None
        for row in rows:
            if "~" not in row:
                return u.inv(tid, "bad_input")
            bef, aft = row.split("~", 1)
            bef, aft = bef.strip(), aft.strip()
            if not (1 <= len(bef) <= 40) or not (1 <= len(aft) <= 40):
                return u.inv(tid, "bad_input")
            if any(ch in bef or ch in aft for ch in ("\\", "&", "~", dl)):
                return u.inv(tid, "bad_input")
            pairs.append((bef, aft))
            if first_diff is None and bef != aft:
                first_diff = (bef, aft)
        if first_diff is None:
            return u.inv(tid, "bad_input")
        b0, a0 = first_diff
        p = 0
        while p < len(b0) and p < len(a0) and b0[p] == a0[p]:
            p += 1
        s = 0
        while s < len(b0) - p and s < len(a0) - p and b0[len(b0) - 1 - s] == a0[len(a0) - 1 - s]:
            s += 1
        old = b0[p:len(b0) - s]
        new = a0[p:len(a0) - s]
        matched = 0
        if old:
            for bef, aft in pairs:
                if bef.replace(old, new, 1) == aft:
                    matched += 1
        ver = bool(old) and (matched == len(pairs))
        cmd = ("s" + dl + old + dl + new + dl) if ver else ""
        argv = ["sed", "-e", cmd] if ver else []
        return {
            "task_id": tid,
            "status": "valid",
            "pair_count": len(pairs),
            "matched_count": matched,
            "sed_cmd": cmd,
            "sed_argv": argv,
            "sed_verified": ver,
        }

    def fn_render_sc_patch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["sh_src"]
        scs = d["sc_codes"]
        if type(raw) is not str or type(scs) is not str:
            return u.inv(tid, "bad_input")
        for s in (raw, scs):
            if not s.isascii() or "\n" in s or "\r" in s or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return u.inv(tid, "bad_input")
        cmds = [x.strip() for x in raw.strip().split(";") if x.strip()]
        codes = {x.strip() for x in scs.strip().split("|") if x.strip()}
        if not (1 <= len(cmds) <= 20) or not codes or not codes.issubset({"SC2086", "SC2164", "SC2006"}):
            return u.inv(tid, "bad_input")
        fixed = 0
        patched = []
        for cmd in cmds:
            cur = cmd
            if "SC2006" in codes and "`" in cur:
                if cur.count("`") % 2 != 0:
                    return u.inv(tid, "bad_input")
                while "`" in cur:
                    a = cur.find("`")
                    b = cur.find("`", a + 1)
                    cur = cur[:a] + "$(" + cur[a + 1:b] + ")" + cur[b + 1:]
                    fixed += 1
            if "SC2086" in codes:
                toks = cur.split(" ")
                ntoks = []
                for t in toks:
                    if t.startswith("$") and len(t) > 1 and not t.startswith("$(") and (t[1].isalpha() or t[1] in ("_", "{")):
                        ntoks.append('"' + t + '"')
                        fixed += 1
                    else:
                        ntoks.append(t)
                cur = " ".join(ntoks)
            if "SC2164" in codes and cur.startswith("cd ") and "||" not in cur:
                cur = cur + " || exit 1"
                fixed += 1
            patched.append(cur)
        res = {
            "task_id": tid,
            "status": "valid",
            "cmd_count": len(cmds),
            "fixed_n": fixed,
            "patched_src": "; ".join(patched),
            "shellcheck_clean": fixed >= 1,
        }
        return res

    RENDER_FNS = {
        "sec-yt-dlp-safe-archive": fn_render_ytdlp_arch,
        "sec-zellij-kdl-keybind-lint": fn_render_zellij_kdl,
        "sec-zsh-completion-fpath": fn_render_zsh_fpath,
        "sed-edit-script-synth": fn_render_sed_synth,
        "shellcheck-fix-patch": fn_render_sc_patch,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "ssh_tun": "ssh-tunnel-argv-gen",
        "starship_cf": "starship-toml-gen",
        "tar_safety": "tar-extract-safety-plan",
        "bpf_filter": "tcpdump-bpf-filter",
        "tmux_lay": "tmux-layout-conf",
    }

    def fn_render_ssh_tun(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["tun_spec"], 210)
        if raw is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if not {"mode", "bind_port", "host", "user"}.issubset(kv) or not set(kv).issubset({"mode", "bind_port", "host", "user", "dst_host", "dst_port", "jump"}):
            return u.inv(tid, "bad_input")
        def _host_ok(h, allow_local=False):
            if allow_local and h == "localhost":
                return True
            if not (3 <= len(h) <= 64) or h[0] == "-":
                return False
            parts = h.split(".")
            if len(parts) == 4 and all(u.digits(x) and not (len(x) > 1 and x[0] == "0") and int(x) <= 255 for x in parts):
                return True
            if len(parts) < 2:
                return False
            for lb in parts:
                if not (1 <= len(lb) <= 63) or lb[0] == "-" or lb[-1] == "-":
                    return False
                if any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-") for c in lb):
                    return False
            return True
        def _port(s):
            if not u.digits(s) or (len(s) > 1 and s[0] == "0"):
                return None
            val = int(s)
            return val if 1 <= val <= 65535 else None
        md, usr, hst = kv["mode"], kv["user"], kv["host"]
        bp = _port(kv["bind_port"])
        if md not in ("L", "R", "D") or bp is None or not _host_ok(hst):
            return u.inv(tid, "bad_input")
        if not (1 <= len(usr) <= 24) or not ("a" <= usr[0] <= "z") or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-") for c in usr):
            return u.inv(tid, "bad_input")
        jmp = kv.get("jump")
        if jmp is not None and not _host_ok(jmp):
            return u.inv(tid, "bad_input")
        argv = ["ssh", "-N", "-T", "-o", "ExitOnForwardFailure=yes"]
        if jmp is not None:
            argv.extend(["-J", jmp])
        if md in ("L", "R"):
            if "dst_host" not in kv or "dst_port" not in kv:
                return u.inv(tid, "bad_input")
            dh = kv["dst_host"]
            dp = _port(kv["dst_port"])
            if not _host_ok(dh, True) or dp is None:
                return u.inv(tid, "bad_input")
            argv.extend(["-" + md, "127.0.0.1:" + str(bp) + ":" + dh + ":" + str(dp)])
        else:
            if "dst_host" in kv or "dst_port" in kv:
                return u.inv(tid, "bad_input")
            argv.extend(["-D", "127.0.0.1:" + str(bp)])
        argv.extend(["--", usr + "@" + hst])
        priv = bp < 1024
        return {
            "task_id": tid,
            "status": "valid",
            "mode": md,
            "bind_privileged": priv,
            "hop_count": 2 if jmp is not None else 1,
            "ssh_argv": argv,
            "nonroot_safe": not priv,
        }

    def fn_render_starship_cf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw_m = d["modules"]
        col = d["accent_color"]
        tm = u.int_in(d["timeout_ms"], 50, 5000)
        valid_cols = {"cyan", "green", "blue", "yellow", "purple", "red"}
        valid_mods = {"directory", "git_branch", "git_status", "python", "rust", "nodejs", "cmd_duration", "character"}
        slow_set = {"git_status", "nodejs", "rust"}
        if type(raw_m) is not str or type(col) is not str or col not in valid_cols or tm is None:
            return u.inv(tid, "bad_input")
        if not raw_m.isascii() or "\n" in raw_m or "\r" in raw_m or any(ord(c) < 32 or ord(c) == 127 for c in raw_m):
            return u.inv(tid, "bad_input")
        mods = [x.strip() for x in raw_m.split("|") if x.strip()]
        if not mods or len(set(mods)) != len(mods) or any(m not in valid_mods for m in mods):
            return u.inv(tid, "bad_input")
        slow_n = sum(1 for m in mods if m in slow_set)
        fmt = "".join(f"${m}" for m in mods)
        lines = [f"command_timeout = {tm}", f'format = "{fmt}"']
        for m in mods:
            lines.append(f"[{m}]")
            lines.append(f'style = "bold {col}"')
        res = {
            "task_id": tid,
            "status": "valid",
            "module_count": len(mods),
            "slow_mods": slow_n,
            "prompt_snappy": slow_n == 0 and tm <= 500,
            "toml_text": "\n".join(lines),
        }
        return res

    def fn_render_tar_safety(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        af = u.str_id(d["arch_file"], 48)
        mr = u.str_id(d["members_raw"], 210)
        dd = u.str_id(d["dest_dir"], 48)
        if None in (af, mr, dd) or any(ord(c) > 126 for c in af + mr + dd):
            return u.inv(tid, "bad_input")
        def _safe_p(p):
            if not (1 <= len(p) <= 48) or p[0] in "/-" or p[-1] == "/" or "//" in p or ".." in p:
                return False
            if any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._/-") for c in p):
                return False
            return all(seg not in ("", ".", "..") for seg in p.split("/"))
        if not _safe_p(af) or not _safe_p(dd):
            return u.inv(tid, "bad_input")
        if not any(af.endswith(ext) for ext in (".tar", ".tar.gz", ".tgz", ".tar.xz", ".tar.zst")):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in mr.split(";")]
        if not (1 <= len(rows) <= 12):
            return u.inv(tid, "bad_input")
        dot_n = abs_n = sym_n = 0
        for row in rows:
            if ":" not in row:
                return u.inv(tid, "bad_input")
            tp, pth = row.split(":", 1)
            tp, pth = tp.strip(), pth.strip()
            if tp not in ("f", "d", "l") or not (1 <= len(pth) <= 60) or any(c.isspace() for c in pth):
                return u.inv(tid, "bad_input")
            if ".." in pth.split("/"):
                dot_n += 1
            if pth.startswith("/"):
                abs_n += 1
            if tp == "l":
                sym_n += 1
        safe = (dot_n == 0) and (abs_n == 0) and (sym_n == 0)
        argv = ["tar", "-x", "--no-same-owner", "--no-same-permissions", "-C", dd, "-f", af] if safe else []
        return {
            "task_id": tid,
            "status": "valid",
            "member_count": len(rows),
            "dotdot_count": dot_n,
            "abs_count": abs_n,
            "symlink_count": sym_n,
            "tar_argv": argv,
            "safe_to_extract": safe,
        }

    def fn_render_bpf_filter(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ps = u.int_in(d["pkts_sec"], 1, 10000000)
        sl = u.int_in(d["snaplen"], 64, 65535)
        ds = u.int_in(d["dur_sec"], 1, 86400)
        if None in (ps, sl, ds):
            return u.inv(tid, "bad_input")
        tot_pkts = ps * ds
        est_mb = u.div_he(tot_pkts * sl, 1048576)
        full_pkt = sl >= 1514
        return {
            "task_id": tid,
            "status": "valid",
            "total_packets": tot_pkts,
            "est_capture_mb": est_mb,
            "full_frame": full_pkt,
        }

    def fn_render_tmux_lay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["lay_spec"], 210)
        if raw is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"session", "cols", "rows", "panes"}:
            return u.inv(tid, "bad_input")
        sess = kv["session"]
        if not (1 <= len(sess) <= 24) or not sess[0].isalnum() or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in sess):
            return u.inv(tid, "bad_input")
        def _num(s, lo, hi):
            if not u.digits(s) or (len(s) > 1 and s[0] == "0"):
                return None
            v = int(s)
            return v if lo <= v <= hi else None
        cols = _num(kv["cols"], 40, 1000)
        rows = _num(kv["rows"], 12, 400)
        if cols is None or rows is None:
            return u.inv(tid, "bad_input")
        p_items = [x.strip() for x in kv["panes"].split("|")]
        if not (1 <= len(p_items) <= 6):
            return u.inv(tid, "bad_input")
        seen = set()
        panes = []
        for i, it in enumerate(p_items):
            if "~" not in it:
                return u.inv(tid, "bad_input")
            nm, sp = it.split("~", 1)
            nm, sp = nm.strip(), sp.strip()
            if not (1 <= len(nm) <= 16) or nm in seen or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in nm):
                return u.inv(tid, "bad_input")
            if i == 0 and sp != "root":
                return u.inv(tid, "bad_input")
            if i > 0 and sp not in ("h", "v"):
                return u.inv(tid, "bad_input")
            seen.add(nm)
            panes.append((nm, sp))
        hp = 1 + sum(1 for _, sp in panes[1:] if sp == "h")
        vp = 1 + sum(1 for _, sp in panes[1:] if sp == "v")
        pw = (cols - (hp - 1)) // hp
        ph = (rows - (vp - 1)) // vp
        cmds = ["new-session -d -s " + sess + " -n " + panes[0][0]]
        for _, sp in panes[1:]:
            cmds.append(("split-window -h -t " if sp == "h" else "split-window -v -t ") + sess)
        cmds.append("select-layout -t " + sess + " tiled")
        return {
            "task_id": tid,
            "status": "valid",
            "pane_count": len(panes),
            "pane_cols": pw,
            "pane_rows": ph,
            "tmux_cmds": cmds,
            "readable": (pw >= 40) and (ph >= 10),
        }

    RENDER_FNS = {
        "ssh-tunnel-argv-gen": fn_render_ssh_tun,
        "starship-toml-gen": fn_render_starship_cf,
        "tar-extract-safety-plan": fn_render_tar_safety,
        "tcpdump-bpf-filter": fn_render_bpf_filter,
        "tmux-layout-conf": fn_render_tmux_lay,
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
