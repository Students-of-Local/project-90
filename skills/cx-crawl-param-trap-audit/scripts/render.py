#!/usr/bin/env python3
"""Deterministic renderer for cx-crawl-param-trap-audit."""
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
  "cx-crawl-param-trap-audit": "cx-crawl-param-trap-audit",
  "cx-cro-funnel-step-drop-calc": "cx-cro-funnel-step-drop-calc",
  "cx-crossdomain-linker-audit": "cx-crossdomain-linker-audit",
  "cx-ecom-facet-canonical-qa": "cx-ecom-facet-canonical-qa",
  "cx-ecom-lcp-preload-font-qa": "cx-ecom-lcp-preload-font-qa",
  "cx-email-liquid-fallback-lint": "cx-email-liquid-fallback-lint",
  "cx-email-stream-dkim-split": "cx-email-stream-dkim-split",
  "cx-email-sunset-180d-filter": "cx-email-sunset-180d-filter",
  "cx-hreflang-xml-vs-html-diff": "cx-hreflang-xml-vs-html-diff",
  "cx-html-heading-hierarchy-qa": "cx-html-heading-hierarchy-qa",
  "cx-html-lang-landmark-seo-qa": "cx-html-lang-landmark-seo-qa",
  "cx-img-seo-weight-alt-audit": "cx-img-seo-weight-alt-audit",
  "cx-inapp-modal-collision-lint": "cx-inapp-modal-collision-lint",
  "cx-influencer-code-payout-tie": "cx-influencer-code-payout-tie",
  "cx-influencer-ftc-deliverable": "cx-influencer-ftc-deliverable",
  "cx-smtp-bounce-code-classify": "cx-smtp-bounce-code-classify",
  "cx-social-asset-spec-srt-qa": "cx-social-asset-spec-srt-qa",
  "cx-social-og-preview-cache-qa": "cx-social-og-preview-cache-qa",
  "cx-social-shortlink-utm-audit": "cx-social-shortlink-utm-audit",
  "cx-sponsor-makegood-impr-calc": "cx-sponsor-makegood-impr-calc"
}
REQ_FIELDS = {
  "cx-crawl-param-trap-audit": [
    "total_hits",
    "combo_hits"
  ],
  "cx-cro-funnel-step-drop-calc": [
    "steps"
  ],
  "cx-crossdomain-linker-audit": [
    "cross_domain_hops",
    "linker_preserved",
    "self_referrals"
  ],
  "cx-ecom-facet-canonical-qa": [
    "facets"
  ],
  "cx-ecom-lcp-preload-font-qa": [
    "html"
  ],
  "cx-email-liquid-fallback-lint": [
    "template"
  ],
  "cx-email-stream-dkim-split": [
    "streams"
  ],
  "cx-email-sunset-180d-filter": [
    "as_of",
    "profiles"
  ],
  "cx-hreflang-xml-vs-html-diff": [
    "xml",
    "html"
  ],
  "cx-html-heading-hierarchy-qa": [
    "pages"
  ],
  "cx-html-lang-landmark-seo-qa": [
    "lang",
    "locale",
    "main_count",
    "skip_link"
  ],
  "cx-img-seo-weight-alt-audit": [
    "images_csv"
  ],
  "cx-inapp-modal-collision-lint": [
    "items"
  ],
  "cx-influencer-code-payout-tie": [
    "orders",
    "flat_fee_cents",
    "rev_share_bps"
  ],
  "cx-influencer-ftc-deliverable": [
    "campaign_start",
    "campaign_end",
    "posts"
  ],
  "cx-smtp-bounce-code-classify": [
    "smtp_code",
    "enhanced_code",
    "email"
  ],
  "cx-social-asset-spec-srt-qa": [
    "srt",
    "duration_ms",
    "width",
    "height",
    "network"
  ],
  "cx-social-og-preview-cache-qa": [
    "canonical",
    "og_url",
    "og_image_status",
    "og_image_bytes",
    "og_title"
  ],
  "cx-social-shortlink-utm-audit": [
    "manifest_csv"
  ],
  "cx-sponsor-makegood-impr-calc": [
    "contracted_impr",
    "delivered_impr",
    "unit_impr",
    "cpm_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "cx-crawl-param-trap-audit": [
    "combo_hits",
    "total_hits"
  ],
  "cx-cro-funnel-step-drop-calc": [
    "steps",
    "steps_csv"
  ],
  "cx-crossdomain-linker-audit": [
    "cross_domain_hops",
    "linker_preserved",
    "self_referrals"
  ],
  "cx-ecom-facet-canonical-qa": [
    "facets",
    "facets_csv"
  ],
  "cx-ecom-lcp-preload-font-qa": [
    "html"
  ],
  "cx-email-liquid-fallback-lint": [
    "allowed_keys",
    "template"
  ],
  "cx-email-stream-dkim-split": [
    "streams"
  ],
  "cx-email-sunset-180d-filter": [
    "as_of",
    "profiles"
  ],
  "cx-hreflang-xml-vs-html-diff": [
    "html",
    "xml"
  ],
  "cx-html-heading-hierarchy-qa": [
    "pages"
  ],
  "cx-html-lang-landmark-seo-qa": [
    "lang",
    "locale",
    "main_count",
    "skip_link"
  ],
  "cx-img-seo-weight-alt-audit": [
    "images",
    "images_csv",
    "page"
  ],
  "cx-inapp-modal-collision-lint": [
    "items"
  ],
  "cx-influencer-code-payout-tie": [
    "campaign_id",
    "flat_fee_cents",
    "orders",
    "rev_share_bps"
  ],
  "cx-influencer-ftc-deliverable": [
    "campaign_end",
    "campaign_start",
    "posts"
  ],
  "cx-smtp-bounce-code-classify": [
    "email",
    "enhanced_code",
    "smtp_code"
  ],
  "cx-social-asset-spec-srt-qa": [
    "duration_ms",
    "height",
    "network",
    "srt",
    "width"
  ],
  "cx-social-og-preview-cache-qa": [
    "canonical",
    "og_image_bytes",
    "og_image_status",
    "og_title",
    "og_url"
  ],
  "cx-social-shortlink-utm-audit": [
    "manifest_csv",
    "rows"
  ],
  "cx-sponsor-makegood-impr-calc": [
    "contracted_impr",
    "cpm_cents",
    "delivered_impr",
    "unit_impr"
  ]
}.items()}
CSV_MODES = {
  "cx-cro-funnel-step-drop-calc": [
    "steps",
    "steps_csv"
  ],
  "cx-ecom-facet-canonical-qa": [
    "facets",
    "facets_csv"
  ],
  "cx-img-seo-weight-alt-audit": [
    "images",
    "images_csv"
  ],
  "cx-social-shortlink-utm-audit": [
    "rows",
    "manifest_csv"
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
    def fn_render_crawl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("total_hits", "combo_hits")
        missing = sorted([k for k in req if k not in d or d.get(k) is None])
        if missing:
            return u.need(tid, missing)
        total = u.int_in(d.get("total_hits"), 1, 1000000000)
        if total is None:
            return u.inv(tid, "bad_field")
        combo = u.int_in(d.get("combo_hits"), 0, 1000000000)
        if combo is None:
            return u.inv(tid, "bad_field")
        if combo > total:
            return u.inv(tid, "bad_range")
        return {
            "task_id": tid,
            "status": "valid",
            "combo_pct": u.div_he(combo * 100, total),
            "trap": combo * 10 > total,
        }

    def fn_render_funnel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        parsed = []
        if d.get("steps_csv") is not None:
            raw = d.get("steps_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            rows = u.parse_csv(raw, ("s", "n"), max_rows=50)
            if rows is None or len(rows) < 2:
                return u.inv(tid, "bad_field")
            for r in rows:
                if not isinstance(r, list) or len(r) != 2:
                    return u.inv(tid, "bad_field")
                sid = u.str_id(r[0], 80)
                users = u.csv_int(r[1], 0, 1000000000)
                if sid is None or users is None:
                    return u.inv(tid, "bad_field")
                parsed.append((sid, users))
        elif d.get("steps") is not None:
            rows = d.get("steps")
            if not isinstance(rows, list) or len(rows) < 2 or len(rows) > 50:
                return u.inv(tid, "bad_field")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_field")
                sid = u.str_id(r.get("s"), 80)
                users = u.int_in(r.get("n"), 0, 1000000000)
                if sid is None or users is None:
                    return u.inv(tid, "bad_field")
                parsed.append((sid, users))
        else:
            return u.need(tid, ["steps", "steps_csv"])
        for i in range(1, len(parsed)):
            if parsed[i][1] > parsed[i - 1][1]:
                return u.inv(tid, "not_monotonic")
        max_drop = -1
        drop_step = parsed[1][0]
        for i in range(1, len(parsed)):
            drop = parsed[i - 1][1] - parsed[i][1]
            if drop > max_drop:
                max_drop = drop
                drop_step = parsed[i][0]
        first = parsed[0][1]
        last = parsed[-1][1]
        pct = 0 if first == 0 else u.div_he((first - last) * 100, first)
        return {
            "task_id": tid,
            "status": "valid",
            "drop_step": drop_step,
            "max_drop": max_drop,
            "total_drop_pct": pct,
        }

    def fn_render_linker(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cross_domain_hops", "linker_preserved", "self_referrals")
        missing = sorted([k for k in req if k not in d or d.get(k) is None])
        if missing:
            return u.need(tid, missing)
        hops = u.int_in(d.get("cross_domain_hops"), 1, 1000000)
        preserved = u.int_in(d.get("linker_preserved"), 0, 1000000)
        refs = u.int_in(d.get("self_referrals"), 0, 1000000)
        if hops is None or preserved is None or refs is None:
            return u.inv(tid, "bad_field")
        if preserved > hops:
            return u.inv(tid, "bad_range")
        linker_ok = preserved == hops
        self_ok = refs == 0
        return {
            "task_id": tid,
            "status": "valid",
            "linker_pct": u.div_he(preserved * 100, hops),
            "linker_ok": linker_ok,
            "self_ref_ok": self_ok,
            "pass": linker_ok and self_ok,
        }

    def fn_render_facet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        parsed = []
        if d.get("facets_csv") is not None:
            raw = d.get("facets_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            rows = u.parse_csv(raw, ("u", "p", "i", "r"), max_rows=50)
            if rows is None or len(rows) < 1:
                return u.inv(tid, "bad_field")
            for r in rows:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_field")
                url = u.str_id(r[0], 200)
                params = u.csv_int(r[1], 0, 20)
                idx = u.csv_bool(r[2])
                root = u.csv_bool(r[3])
                if url is None or params is None or idx is None or root is None:
                    return u.inv(tid, "bad_field")
                parsed.append((params, idx, root))
        elif d.get("facets") is not None:
            rows = d.get("facets")
            if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 50:
                return u.inv(tid, "bad_field")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_field")
                url = u.str_id(r.get("u"), 200)
                params = u.int_in(r.get("p"), 0, 20)
                idx = r.get("i")
                root = r.get("r")
                if url is None or params is None or not isinstance(idx, bool) or not isinstance(root, bool):
                    return u.inv(tid, "bad_field")
                parsed.append((params, idx, root))
        else:
            return u.need(tid, ["facets", "facets_csv"])
        good = 0
        for params, idx, root in parsed:
            if params <= 1:
                ok = idx and not root
            else:
                ok = (not idx) and root
            if ok:
                good += 1
        return {"task_id": tid, "status": "valid", "total": len(parsed), "compliant": good, "pass": good == len(parsed)}

    def fn_render_lcp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("html") is None:
            return u.need(tid, ["html"])
        html = d.get("html")
        if not isinstance(html, str) or len(html) == 0 or len(html) > 10000:
            return u.inv(tid, "bad_field")
        import re

        def get_attr(tag, name):
            m = re.search(r"\b" + name + r'''\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))''', tag, re.I)
            if not m:
                return ""
            for g in m.groups():
                if g is not None:
                    return g.strip().lower()
            return ""

        found = False
        for tag in re.findall(r"<link\b[^>]*>", html, re.I | re.S):
            rel = get_attr(tag, "rel").split()
            if "preload" in rel and get_attr(tag, "as") == "image" and get_attr(tag, "fetchpriority") == "high" and get_attr(tag, "loading") != "lazy":
                found = True
                break
        has_lazy = re.search(r"\bloading\s*=\s*[\"']?lazy[\"']?", html, re.I) is not None
        hero_ok = found and not has_lazy
        vals = re.findall(r"font-display\s*:\s*([A-Za-z-]+)", html, re.I)
        font_ok = len(vals) > 0 and all(v.lower() == "swap" for v in vals)
        return {"task_id": tid, "status": "valid", "hero_preload_ok": hero_ok, "font_swap_ok": font_ok, "pass": hero_ok and font_ok}

    RENDER_FNS = {
        "cx-crawl-param-trap-audit": fn_render_crawl,
        "cx-cro-funnel-step-drop-calc": fn_render_funnel,
        "cx-crossdomain-linker-audit": fn_render_linker,
        "cx-ecom-facet-canonical-qa": fn_render_facet,
        "cx-ecom-lcp-preload-font-qa": fn_render_lcp,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_liquid(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "template" not in d or d.get("template") is None:
            return u.need(tid, ["template"])
        tpl = d.get("template")
        if not isinstance(tpl, str):
            return u.inv(tid, "bad_input")
        allowed = d.get("allowed_keys")
        if allowed is not None:
            if not isinstance(allowed, list):
                return u.inv(tid, "bad_input")
            for k in allowed:
                if not isinstance(k, str) or not k:
                    return u.inv(tid, "bad_input")
        opens = 0
        depth = 0
        bad_balance = False
        for tag in re.findall(r"\{%\s*(.*?)\s*%\}", tpl):
            bits = tag.split()
            word = bits[0] if bits else ""
            if word == "if":
                opens += 1
                depth += 1
            elif word == "endif":
                depth -= 1
                if depth < 0:
                    bad_balance = True
        if depth != 0:
            bad_balance = True
        allowed_set = set(allowed) if allowed is not None else None
        bad_keys = []
        missing_defaults = []
        for body in re.findall(r"\{\{\s*(.*?)\s*\}\}", tpl):
            parts = body.split("|")
            var = parts[0].strip()
            has_default = False
            for part in parts[1:]:
                ps = part.strip()
                if ps == "default" or ps.startswith("default:") or ps.startswith("default "):
                    has_default = True
            if not has_default:
                missing_defaults.append(var)
            if allowed_set is not None and var not in allowed_set:
                bad_keys.append(var)
        return {
            "task_id": tid,
            "status": "valid",
            "balanced": not bad_balance,
            "if_blocks": opens,
            "bad_keys": sorted(set(bad_keys)),
            "missing_defaults": sorted(set(missing_defaults)),
        }

    def fn_render_stream(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "streams" not in d or d.get("streams") is None:
            return u.need(tid, ["streams"])
        streams = d.get("streams")
        if not isinstance(streams, list):
            return u.inv(tid, "bad_input")
        txn_dom, txn_dk, txn_pool = set(), set(), set()
        mkt_dom, mkt_dk, mkt_pool = set(), set(), set()
        for item in streams:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            for key in ("kind", "domain", "dkim", "pool"):
                if key not in item or not isinstance(item.get(key), str) or not item.get(key):
                    return u.inv(tid, "bad_input")
            kind = item.get("kind")
            if kind in ("password_reset", "receipt"):
                txn_dom.add(item.get("domain"))
                txn_dk.add(item.get("dkim"))
                txn_pool.add(item.get("pool"))
            elif kind in ("promotional", "newsletter"):
                mkt_dom.add(item.get("domain"))
                mkt_dk.add(item.get("dkim"))
                mkt_pool.add(item.get("pool"))
            else:
                return u.inv(tid, "bad_input")
        sub = txn_dom.isdisjoint(mkt_dom)
        dk = txn_dk.isdisjoint(mkt_dk)
        pools = txn_pool.isdisjoint(mkt_pool)
        return {
            "task_id": tid,
            "status": "valid",
            "subdomains_disjoint": sub,
            "dkim_disjoint": dk,
            "pools_disjoint": pools,
            "isolated": bool(sub and dk and pools),
        }

    def fn_render_sunset(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("as_of", "profiles") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        dt = u.parse_date(d.get("as_of"))
        if dt is None:
            return u.inv(tid, "bad_input")
        profiles = d.get("profiles")
        if not isinstance(profiles, list):
            return u.inv(tid, "bad_input")
        cutoff = (dt - datetime.timedelta(days=180)).isoformat()
        suppressed = []
        for p in profiles:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_input")
            for key in ("id", "sends", "opens", "clicks", "site", "orders"):
                if key not in p:
                    return u.inv(tid, "bad_input")
            pid = p.get("id")
            if not isinstance(pid, str) or not pid:
                return u.inv(tid, "bad_input")
            sends = u.int_in(p.get("sends"), 0, 1000000)
            opens = u.int_in(p.get("opens"), 0, 1000000)
            clicks = u.int_in(p.get("clicks"), 0, 1000000)
            site = u.int_in(p.get("site"), 0, 1000000)
            orders = u.int_in(p.get("orders"), 0, 1000000)
            if any(x is None for x in (sends, opens, clicks, site, orders)):
                return u.inv(tid, "bad_input")
            if opens > sends:
                return u.inv(tid, "bad_input")
            if clicks == 0 and site == 0 and orders == 0 and (sends - opens) >= 10:
                suppressed.append(pid)
        suppressed.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "window_start": cutoff,
            "suppressed": suppressed,
            "suppressed_count": len(suppressed),
        }

    def fn_render_hreflang(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = [k for k in ("xml", "html") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        def collect(rows):
            if not isinstance(rows, list):
                return None
            out = {}
            for row in rows:
                if not isinstance(row, dict):
                    return None
                url = row.get("url")
                lang = row.get("lang")
                if not isinstance(url, str) or not url.strip() or not isinstance(lang, str) or not lang.strip():
                    return None
                out.setdefault(url.strip(), set()).add(lang.strip().lower())
            return out
        xml = collect(d.get("xml"))
        if xml is None:
            return u.inv(tid, "bad_input")
        html = collect(d.get("html"))
        if html is None:
            return u.inv(tid, "bad_input")
        mismatch = []
        xml_only = []
        html_only = []
        for url in sorted(set(xml) | set(html)):
            xs = xml.get(url, set())
            hs = html.get(url, set())
            if xs != hs:
                mismatch.append(url)
            for lang in xs - hs:
                xml_only.append(url + "|" + lang)
            for lang in hs - xs:
                html_only.append(url + "|" + lang)
        xml_only.sort()
        html_only.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "match": len(mismatch) == 0,
            "mismatch_urls": mismatch,
            "xml_only": xml_only,
            "html_only": html_only,
        }

    def fn_render_headings(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "pages" not in d or d.get("pages") is None:
            return u.need(tid, ["pages"])
        pages = d.get("pages")
        if not isinstance(pages, list):
            return u.inv(tid, "bad_input")
        checked = 0
        violations = []
        for page in pages:
            if not isinstance(page, dict):
                return u.inv(tid, "bad_input")
            for key in ("url", "indexable", "headings"):
                if key not in page:
                    return u.inv(tid, "bad_input")
            url = page.get("url")
            idx = page.get("indexable")
            heads = page.get("headings")
            if not isinstance(url, str) or not url or not isinstance(idx, bool) or not isinstance(heads, list):
                return u.inv(tid, "bad_input")
            parsed = []
            for h in heads:
                if not isinstance(h, dict):
                    return u.inv(tid, "bad_input")
                lvl = h.get("level")
                txt = h.get("text")
                if isinstance(lvl, bool) or not isinstance(lvl, int) or lvl < 1 or lvl > 6 or not isinstance(txt, str):
                    return u.inv(tid, "bad_input")
                parsed.append((lvl, txt))
            if not idx:
                continue
            checked += 1
            issues = []
            h1s = [txt for lvl, txt in parsed if lvl == 1]
            if len(h1s) == 0:
                issues.append("missing_h1")
            elif len(h1s) > 1:
                issues.append("multiple_h1")
            elif h1s[0].strip() == "":
                issues.append("empty_h1")
            prev = 0
            skip = False
            for lvl, _ in parsed:
                if lvl > prev + 1:
                    skip = True
                prev = lvl
            if skip:
                issues.append("level_skip")
            if issues:
                violations.append({"url": url, "issues": sorted(issues)})
        violations.sort(key=lambda x: x["url"])
        return {
            "task_id": tid,
            "status": "valid",
            "pages_checked": checked,
            "ok": len(violations) == 0,
            "violation_count": len(violations),
            "violations": violations,
        }

    RENDER_FNS = {
        "cx-email-liquid-fallback-lint": fn_render_liquid,
        "cx-email-stream-dkim-split": fn_render_stream,
        "cx-email-sunset-180d-filter": fn_render_sunset,
        "cx-hreflang-xml-vs-html-diff": fn_render_hreflang,
        "cx-html-heading-hierarchy-qa": fn_render_headings,
    }
    return RENDER_FNS


def _init_b2():
    def render_html_lang(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("lang", "locale", "main_count", "skip_link")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        lang = d.get("lang")
        locale = d.get("locale")
        if not isinstance(lang, str) or not isinstance(locale, str):
            return u.inv(tid, "bad_lang")
        if lang != lang.strip() or locale != locale.strip() or not lang or not locale:
            return u.inv(tid, "bad_lang")
        def ok_tag(s):
            parts = s.split("-")
            if not (2 <= len(parts[0]) <= 3 and parts[0].isalpha()):
                return False
            if not all(parts[0].isalpha() or parts[0].isdigit() for _ in [0]):
                return False
            for p in parts[1:]:
                if not (2 <= len(p) <= 8 and p.isalnum()):
                    return False
            return True
        if not ok_tag(lang) or not ok_tag(locale):
            return u.inv(tid, "bad_lang")
        if lang.lower() != locale.lower():
            return u.inv(tid, "bad_lang")
        mc = u.int_in(d.get("main_count"), 0, 100)
        if mc is None:
            return u.inv(tid, "bad_main")
        sk = d.get("skip_link")
        if type(sk) is not bool:
            return u.inv(tid, "bad_skip")
        return {
            "task_id": tid,
            "status": "valid",
            "lang": lang.lower(),
            "main_ok": mc == 1,
            "skip_ok": sk,
            "ok": mc == 1 and sk,
        }

    def render_img_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("name", "alt", "bytes", "width", "height", "loading", "above_fold")
        rows = None
        if "images_csv" in d and d.get("images_csv") is not None:
            raw = d.get("images_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(parsed, list):
                return u.inv(tid, "bad_csv")
            rows = []
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 7:
                    return u.inv(tid, "bad_csv")
                alt = r[1]
                if not isinstance(alt, str):
                    return u.inv(tid, "bad_csv")
                b = u.csv_int(r[2], 0, 10**12)
                w = u.csv_int(r[3], 0, 1000000)
                h = u.csv_int(r[4], 0, 1000000)
                if b is None or w is None or h is None:
                    return u.inv(tid, "bad_csv")
                ld = r[5]
                if ld not in ("lazy", "eager"):
                    return u.inv(tid, "bad_csv")
                af = u.csv_bool(r[6])
                if af is None:
                    return u.inv(tid, "bad_csv")
                rows.append((alt, b, w, h, ld, af))
        elif "images" in d and d.get("images") is not None:
            imgs = d.get("images")
            if not isinstance(imgs, list):
                return u.inv(tid, "bad_images")
            rows = []
            for it in imgs:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_images")
                alt = it.get("alt")
                if not isinstance(alt, str):
                    return u.inv(tid, "bad_images")
                b = u.int_in(it.get("bytes"), 0, 10**12)
                w = u.int_in(it.get("width"), 0, 1000000)
                h = u.int_in(it.get("height"), 0, 1000000)
                if b is None or w is None or h is None:
                    return u.inv(tid, "bad_images")
                ld = it.get("loading")
                if ld not in ("lazy", "eager"):
                    return u.inv(tid, "bad_images")
                af = it.get("above_fold")
                if type(af) is not bool:
                    return u.inv(tid, "bad_images")
                rows.append((alt, b, w, h, ld, af))
        else:
            return u.need(tid, ["images_csv"])
        oversized = 0
        missing_dims = 0
        missing_alt = 0
        lcp_lazy = 0
        for alt, b, w, h, ld, af in rows:
            if b > 204800:
                oversized += 1
            if w <= 0 or h <= 0:
                missing_dims += 1
            if len(alt.strip()) < 5:
                missing_alt += 1
            if af and ld == "lazy":
                lcp_lazy += 1
        return {
            "task_id": tid,
            "status": "valid",
            "image_count": len(rows),
            "oversized": oversized,
            "missing_dims": missing_dims,
            "missing_alt": missing_alt,
            "lcp_lazy": lcp_lazy,
            "ok": oversized == 0 and missing_dims == 0 and missing_alt == 0 and lcp_lazy == 0,
        }

    def render_modal_collision(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "items" not in d:
            return u.need(tid, ["items"])
        items = d.get("items")
        if not isinstance(items, list):
            return u.inv(tid, "bad_items")
        norm = []
        for it in items:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_items")
            route = it.get("route")
            kind = it.get("kind")
            active = it.get("active")
            excl = it.get("exclusion")
            cap = u.int_in(it.get("freq_cap"), 0, 10000)
            if not isinstance(route, str) or not isinstance(excl, str):
                return u.inv(tid, "bad_items")
            if kind not in ("tooltip", "nps", "banner"):
                return u.inv(tid, "bad_items")
            if type(active) is not bool or cap is None:
                return u.inv(tid, "bad_items")
            segs = [s for s in route.strip("/").split("/") if s]
            norm.append((segs, active, excl, cap))
        def overlaps(a, b):
            n = min(len(a), len(b))
            return a[:n] == b[:n]
        collisions = 0
        for i in range(len(norm)):
            for j in range(i + 1, len(norm)):
                ai, aj = norm[i], norm[j]
                if not (ai[1] and aj[1]):
                    continue
                if not overlaps(ai[0], aj[0]):
                    continue
                same_excl = bool(ai[2]) and ai[2] == aj[2]
                if same_excl:
                    continue
                if ai[3] > 0 and aj[3] > 0:
                    continue
                collisions += 1
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(norm),
            "collisions": collisions,
            "ok": collisions == 0,
        }

    def render_payout_roas(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("orders", "flat_fee_cents", "rev_share_bps")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        orders = d.get("orders")
        if not isinstance(orders, list):
            return u.inv(tid, "bad_orders")
        net_orders = 0
        net_rev = 0
        for o in orders:
            if not isinstance(o, dict):
                return u.inv(tid, "bad_orders")
            st = o.get("status")
            if st not in ("completed", "cancelled", "refunded"):
                return u.inv(tid, "bad_orders")
            amt = u.int_in(o.get("amount_cents"), 0, 10**12)
            if amt is None:
                return u.inv(tid, "bad_orders")
            if st == "completed":
                net_orders += 1
                net_rev += amt
        flat = u.int_in(d.get("flat_fee_cents"), 0, 10**12)
        bps = u.int_in(d.get("rev_share_bps"), 0, 10000)
        if flat is None or bps is None:
            return u.inv(tid, "bad_terms")
        rev_share = u.div_he(net_rev * bps, 10000)
        payout = flat + rev_share
        cpa = u.div_he(payout, net_orders) if net_orders > 0 else 0
        roas_bps = u.div_he(net_rev * 10000, payout) if payout > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "net_orders": net_orders,
            "net_revenue_cents": net_rev,
            "rev_share_cents": rev_share,
            "payout_cents": payout,
            "cpa_cents": cpa,
            "roas_bps": roas_bps,
        }

    def render_ftc_deliverable(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("campaign_start", "campaign_end", "posts")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        start = u.parse_date(d.get("campaign_start"))
        end = u.parse_date(d.get("campaign_end"))
        if start is None or end is None or start > end:
            return u.inv(tid, "bad_window")
        posts = d.get("posts")
        if not isinstance(posts, list):
            return u.inv(tid, "bad_posts")
        def has_tag(cap):
            c = cap.lower()
            for tag in ("#ad", "#sponsored"):
                idx = 0
                while True:
                    i = c.find(tag, idx)
                    if i < 0:
                        break
                    j = i + len(tag)
                    if j >= len(c) or not (c[j].isalnum() or c[j] == "_"):
                        return True
                    idx = j
            return False
        def good_link(link):
            if not (link.startswith("http://") or link.startswith("https://")):
                return False
            if " " in link or "?" not in link:
                return False
            q = link.split("?", 1)[1]
            for k in ("utm_source=", "utm_medium=", "utm_campaign="):
                if k not in q:
                    return False
            return True
        live = 0
        disclosed = 0
        tracked = 0
        for p in posts:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_posts")
            st = p.get("status")
            pd = u.parse_date(p.get("posted_date"))
            cap = p.get("caption")
            link = p.get("link")
            if st not in ("live", "scheduled", "deleted"):
                return u.inv(tid, "bad_posts")
            if pd is None or not isinstance(cap, str) or not isinstance(link, str):
                return u.inv(tid, "bad_posts")
            if st == "live" and start <= pd <= end:
                live += 1
            if has_tag(cap):
                disclosed += 1
            if good_link(link):
                tracked += 1
        n = len(posts)
        return {
            "task_id": tid,
            "status": "valid",
            "post_count": n,
            "live_in_window": live,
            "disclosed": disclosed,
            "tracked": tracked,
            "ok": live == n and disclosed == n and tracked == n,
        }

    RENDER_FNS = {
        "cx-html-lang-landmark-seo-qa": render_html_lang,
        "cx-img-seo-weight-alt-audit": render_img_audit,
        "cx-inapp-modal-collision-lint": render_modal_collision,
        "cx-influencer-code-payout-tie": render_payout_roas,
        "cx-influencer-ftc-deliverable": render_ftc_deliverable,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_bounce(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("smtp_code", "enhanced_code", "email")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        sc, enh, email = d["smtp_code"], d["enhanced_code"], d["email"]
        if not isinstance(sc, str) or len(sc) != 3 or not sc.isdigit() or int(sc) < 400 or int(sc) > 599:
            return u.inv(tid, "bad_smtp_code")
        if not isinstance(enh, str):
            return u.inv(tid, "bad_enhanced_code")
        parts = enh.split(".")
        if len(parts) != 3 or any(not p.isdigit() or len(p) > 3 for p in parts):
            return u.inv(tid, "bad_enhanced_code")
        if parts[0] not in ("2", "4", "5") or parts[0] != sc[0]:
            return u.inv(tid, "bad_enhanced_code")
        if not isinstance(email, str) or len(email) > 254 or any(c.isspace() for c in email):
            return u.inv(tid, "bad_email")
        ep = email.split("@")
        if len(ep) != 2 or not ep[0] or not ep[1]:
            return u.inv(tid, "bad_email")
        code = int(sc)
        if sc[0] == "4":
            action = "retryable_soft"
        elif enh.startswith("5.7."):
            action = "dmarc_block"
        else:
            action = "hard_suppress"
        return {"task_id": tid, "status": "valid", "action": action, "email": email, "smtp_code": code, "enhanced_code": enh}

    def fn_render_srt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("srt", "duration_ms", "width", "height", "network")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        srt = d["srt"]
        dur = u.int_in(d["duration_ms"], 1, 86400000)
        w = u.int_in(d["width"], 1, 20000)
        h = u.int_in(d["height"], 1, 20000)
        net = d["network"]
        if not isinstance(srt, str):
            return u.inv(tid, "bad_srt")
        if dur is None or w is None or h is None:
            return u.inv(tid, "bad_field")
        if not isinstance(net, str) or net not in ("instagram", "youtube", "tiktok"):
            return u.inv(tid, "bad_network")
        dims = {"instagram": ((1080, 1080), (1080, 1350), (1080, 1920)), "youtube": ((1280, 720),), "tiktok": ((1080, 1920),)}
        if (w, h) not in dims[net]:
            return u.inv(tid, "bad_dims")

        def to_ms(t):
            if not isinstance(t, str) or len(t) != 12:
                return None
            if t[2] != ":" or t[5] != ":" or t[8] != ",":
                return None
            if not (t[0:2].isdigit() and t[3:5].isdigit() and t[6:8].isdigit() and t[9:12].isdigit()):
                return None
            hh, mm, ss, ms = int(t[0:2]), int(t[3:5]), int(t[6:8]), int(t[9:12])
            if mm > 59 or ss > 59:
                return None
            return ((hh * 60 + mm) * 60 + ss) * 1000 + ms

        norm = srt.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
        blocks = [b for b in norm.split("\n\n") if b.strip()]
        if not blocks:
            return u.inv(tid, "bad_srt")
        prev_end = 0
        count = 0
        for idx, blk in enumerate(blocks, 1):
            lines = blk.split("\n")
            if len(lines) < 2:
                return u.inv(tid, "bad_srt")
            seq = lines[0].strip()
            if not seq.isdigit() or int(seq) != idx:
                return u.inv(tid, "bad_srt_seq")
            tparts = lines[1].strip().split(" --> ")
            if len(tparts) != 2:
                return u.inv(tid, "bad_srt_ts")
            st, en = to_ms(tparts[0]), to_ms(tparts[1])
            if st is None or en is None:
                return u.inv(tid, "bad_srt_ts")
            if st >= en or en > dur or st < prev_end:
                return u.inv(tid, "bad_srt_timing")
            prev_end = en
            count += 1
        return {"task_id": tid, "status": "valid", "cue_count": count, "last_end_ms": prev_end, "network": net, "width": w, "height": h}

    def fn_render_og(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("canonical", "og_url", "og_image_status", "og_image_bytes", "og_title")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        canonical, og_url, title = d["canonical"], d["og_url"], d["og_title"]
        if not isinstance(canonical, str) or not canonical or len(canonical) > 2048:
            return u.inv(tid, "bad_canonical")
        if not isinstance(og_url, str) or not og_url or len(og_url) > 2048:
            return u.inv(tid, "bad_og_url")
        status = u.int_in(d["og_image_status"], 100, 599)
        size = u.int_in(d["og_image_bytes"], 1, 10000000)
        if status is None or size is None:
            return u.inv(tid, "bad_field")
        if not isinstance(title, str) or not title or len(title) > 65:
            return u.inv(tid, "bad_og_title")
        if og_url != canonical:
            return u.inv(tid, "og_url_mismatch")
        if status != 200:
            return u.inv(tid, "og_image_not_200")
        if size >= 5 * 1024 * 1024:
            return u.inv(tid, "og_image_too_large")
        return {"task_id": tid, "status": "valid", "canonical": canonical, "title_len": len(title), "image_bytes": size}

    def fn_render_short(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "rows" in d and d["rows"] is not None:
            rows = d["rows"]
            if not isinstance(rows, list):
                return u.inv(tid, "bad_manifest")
        elif "manifest_csv" in d and d["manifest_csv"] is not None:
            raw = d["manifest_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_manifest")
            hdr = ("slug", "target", "channel", "utm_source", "utm_medium", "utm_campaign", "http_code", "active")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_manifest")
        else:
            return u.need(tid, ["manifest_csv"])
        if not isinstance(rows, list) or len(rows) == 0:
            return u.inv(tid, "bad_manifest")
        keys = ("slug", "target", "channel", "utm_source", "utm_medium", "utm_campaign", "http_code", "active")
        seen = set()
        n = 0
        for row in rows:
            if isinstance(row, dict):
                cells = []
                for k in keys:
                    if k not in row:
                        return u.inv(tid, "bad_row")
                    v = row[k]
                    if isinstance(v, bool):
                        cells.append("true" if v else "false")
                    elif isinstance(v, int):
                        cells.append(str(v))
                    elif isinstance(v, str):
                        cells.append(v)
                    else:
                        return u.inv(tid, "bad_row")
            elif isinstance(row, list):
                if len(row) != 8 or any(not isinstance(c, str) for c in row):
                    return u.inv(tid, "bad_row")
                cells = row
            else:
                return u.inv(tid, "bad_row")
            slug, target, chan, usrc, umed, ucamp, hc, act = cells
            if not isinstance(slug, str) or not slug or len(slug) > 40 or any(not (c.isalnum() or c in "-_") for c in slug):
                return u.inv(tid, "bad_slug")
            if slug in seen:
                return u.inv(tid, "duplicate_slug")
            seen.add(slug)
            if not isinstance(target, str) or not (target.startswith("http://") or target.startswith("https://")) or len(target) > 200:
                return u.inv(tid, "bad_target")
            if chan not in ("paid", "social", "email"):
                return u.inv(tid, "bad_channel")
            exp = {"paid": "cpc", "social": "social", "email": "email"}[chan]
            if umed != exp:
                return u.inv(tid, "bad_utm_medium")
            if not isinstance(usrc, str) or not usrc or len(usrc) > 80:
                return u.inv(tid, "bad_utm_source")
            if not isinstance(ucamp, str) or not ucamp or len(ucamp) > 80:
                return u.inv(tid, "bad_utm_campaign")
            code = u.csv_int(hc, 100, 599)
            if code is None or code not in (301, 302):
                return u.inv(tid, "bad_http_code")
            active = u.csv_bool(act)
            if active is not True:
                return u.inv(tid, "bad_active")
            n += 1
        return {"task_id": tid, "status": "valid", "row_count": n}

    def fn_render_makegood(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("contracted_impr", "delivered_impr", "unit_impr", "cpm_cents")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        contracted = u.int_in(d["contracted_impr"], 1, 1000000000000)
        delivered = u.int_in(d["delivered_impr"], 0, 1000000000000)
        unit = u.int_in(d["unit_impr"], 1, 1000000000)
        cpm = u.int_in(d["cpm_cents"], 1, 1000000000)
        if contracted is None or delivered is None or unit is None or cpm is None:
            return u.inv(tid, "bad_field")
        shortfall = contracted - delivered
        if shortfall < 0:
            shortfall = 0
        bps = u.div_he(delivered * 10000, contracted)
        units = (shortfall + unit - 1) // unit if shortfall > 0 else 0
        credit = u.div_he(shortfall * cpm, 1000) if shortfall > 0 else 0
        return {"task_id": tid, "status": "valid", "delivery_bps": bps, "shortfall_impr": shortfall, "makegood_units": units, "credit_cents": credit}

    RENDER_FNS = {
        "cx-smtp-bounce-code-classify": fn_render_bounce,
        "cx-social-asset-spec-srt-qa": fn_render_srt,
        "cx-social-og-preview-cache-qa": fn_render_og,
        "cx-social-shortlink-utm-audit": fn_render_short,
        "cx-sponsor-makegood-impr-calc": fn_render_makegood,
    }

    HDR = "slug,target,channel,utm_source,utm_medium,utm_campaign,http_code,active"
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
