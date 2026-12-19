#!/usr/bin/env python3
"""Clean-room independent verifier for cx-crawl-param-trap-audit."""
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
    def fn_check_crawl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = sorted([k for k in ("total_hits", "combo_hits") if k not in d or d.get(k) is None])
        if missing:
            return u.need(tid, missing)
        total = u.int_in(d.get("total_hits"), 1, 1000000000)
        combo = u.int_in(d.get("combo_hits"), 0, 1000000000)
        if total is None or combo is None:
            return u.inv(tid, "bad_field")
        if combo > total:
            return u.inv(tid, "bad_range")
        pct = u.div_he(combo * 100, total)
        return {"task_id": tid, "status": "valid", "combo_pct": pct, "trap": combo * 10 > total}

    def fn_check_funnel(tid, d, u):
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
        if any(parsed[i][1] > parsed[i - 1][1] for i in range(1, len(parsed))):
            return u.inv(tid, "not_monotonic")
        best_drop = -1
        best_step = parsed[1][0]
        for i in range(1, len(parsed)):
            drop = parsed[i - 1][1] - parsed[i][1]
            if drop > best_drop:
                best_drop = drop
                best_step = parsed[i][0]
        first = parsed[0][1]
        pct = 0 if first == 0 else u.div_he((first - parsed[-1][1]) * 100, first)
        return {"task_id": tid, "status": "valid", "drop_step": best_step, "max_drop": best_drop, "total_drop_pct": pct}

    def fn_check_linker(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = sorted([k for k in ("cross_domain_hops", "linker_preserved", "self_referrals") if k not in d or d.get(k) is None])
        if missing:
            return u.need(tid, missing)
        hops = u.int_in(d.get("cross_domain_hops"), 1, 1000000)
        preserved = u.int_in(d.get("linker_preserved"), 0, 1000000)
        refs = u.int_in(d.get("self_referrals"), 0, 1000000)
        if hops is None or preserved is None or refs is None:
            return u.inv(tid, "bad_field")
        if preserved > hops:
            return u.inv(tid, "bad_range")
        ok1 = preserved == hops
        ok2 = refs == 0
        return {"task_id": tid, "status": "valid", "linker_pct": u.div_he(preserved * 100, hops), "linker_ok": ok1, "self_ref_ok": ok2, "pass": ok1 and ok2}

    def fn_check_facet(tid, d, u):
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
            ok = (idx and not root) if params <= 1 else ((not idx) and root)
            if ok:
                good += 1
        return {"task_id": tid, "status": "valid", "total": len(parsed), "compliant": good, "pass": good == len(parsed)}

    def fn_check_lcp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if d.get("html") is None:
            return u.need(tid, ["html"])
        html = d.get("html")
        if not isinstance(html, str) or len(html) == 0 or len(html) > 10000:
            return u.inv(tid, "bad_field")
        import re

        def attr(tag, name):
            m = re.search(r"\b" + name + r'''\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))''', tag, re.I)
            if m is None:
                return ""
            for g in m.groups():
                if g is not None:
                    return g.strip().lower()
            return ""

        found = False
        for tag in re.findall(r"<link\b[^>]*>", html, re.I | re.S):
            if "preload" in attr(tag, "rel").split() and attr(tag, "as") == "image" and attr(tag, "fetchpriority") == "high" and attr(tag, "loading") != "lazy":
                found = True
                break
        lazy = re.search(r"\bloading\s*=\s*[\"']?lazy[\"']?", html, re.I) is not None
        hero_ok = found and not lazy
        vals = re.findall(r"font-display\s*:\s*([A-Za-z-]+)", html, re.I)
        font_ok = bool(vals) and all(v.lower() == "swap" for v in vals)
        return {"task_id": tid, "status": "valid", "hero_preload_ok": hero_ok, "font_swap_ok": font_ok, "pass": hero_ok and font_ok}

    CHECK_FNS = {
        "cx-crawl-param-trap-audit": fn_check_crawl,
        "cx-cro-funnel-step-drop-calc": fn_check_funnel,
        "cx-crossdomain-linker-audit": fn_check_linker,
        "cx-ecom-facet-canonical-qa": fn_check_facet,
        "cx-ecom-lcp-preload-font-qa": fn_check_lcp,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_liquid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("template") is None:
            return u.need(tid, ["template"])
        tpl = d.get("template")
        if not isinstance(tpl, str):
            return u.inv(tid, "bad_input")
        allowed = d.get("allowed_keys")
        if allowed is not None:
            if not isinstance(allowed, list) or any(not isinstance(k, str) or not k for k in allowed):
                return u.inv(tid, "bad_input")
        if_tags = []
        merges = []
        i = 0
        while i < len(tpl) - 1:
            if tpl[i] == "{" and tpl[i + 1] == "%":
                end = tpl.find("%}", i + 2)
                if end < 0:
                    break
                if_tags.append(tpl[i + 2:end])
                i = end + 2
            elif tpl[i] == "{" and tpl[i + 1] == "{":
                end = tpl.find("}}", i + 2)
                if end < 0:
                    break
                merges.append(tpl[i + 2:end])
                i = end + 2
            else:
                i += 1
        depth = 0
        opens = 0
        bad_balance = False
        for raw in if_tags:
            first = raw.strip().split()
            word = first[0] if first else ""
            if word == "if":
                opens += 1
                depth += 1
            elif word == "endif":
                depth -= 1
                if depth < 0:
                    bad_balance = True
        if depth != 0:
            bad_balance = True
        bad_keys = []
        missing_defaults = []
        for raw in merges:
            chunks = raw.split("|")
            var = chunks[0].strip()
            has_default = False
            for chunk in chunks[1:]:
                c = chunk.strip()
                if c == "default" or c.startswith("default:") or c.startswith("default "):
                    has_default = True
            if not has_default:
                missing_defaults.append(var)
            if allowed is not None and var not in allowed:
                bad_keys.append(var)
        return {
            "task_id": tid,
            "status": "valid",
            "balanced": not bad_balance,
            "if_blocks": opens,
            "bad_keys": sorted(set(bad_keys)),
            "missing_defaults": sorted(set(missing_defaults)),
        }

    def fn_check_stream(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("streams") is None:
            return u.need(tid, ["streams"])
        streams = d.get("streams")
        if not isinstance(streams, list):
            return u.inv(tid, "bad_input")
        rows = []
        for item in streams:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            vals = []
            for key in ("kind", "domain", "dkim", "pool"):
                v = item.get(key)
                if key not in item or not isinstance(v, str) or len(v) == 0:
                    return u.inv(tid, "bad_input")
                vals.append(v)
            kind, domain, dkim, pool = vals
            if kind in ("password_reset", "receipt"):
                side = "t"
            elif kind in ("promotional", "newsletter"):
                side = "m"
            else:
                return u.inv(tid, "bad_input")
            rows.append((side, domain, dkim, pool))
        tdom = {r[1] for r in rows if r[0] == "t"}
        mdom = {r[1] for r in rows if r[0] == "m"}
        tdk = {r[2] for r in rows if r[0] == "t"}
        mdk = {r[2] for r in rows if r[0] == "m"}
        tpool = {r[3] for r in rows if r[0] == "t"}
        mpool = {r[3] for r in rows if r[0] == "m"}
        sub = len(tdom & mdom) == 0
        dk = len(tdk & mdk) == 0
        pools = len(tpool & mpool) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "subdomains_disjoint": sub,
            "dkim_disjoint": dk,
            "pools_disjoint": pools,
            "isolated": bool(sub and dk and pools),
        }

    def fn_check_sunset(tid, d, u):
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("as_of") is None or d.get("profiles") is None:
            miss = []
            if d.get("as_of") is None:
                miss.append("as_of")
            if d.get("profiles") is None:
                miss.append("profiles")
            return u.need(tid, miss)
        dt = u.parse_date(d.get("as_of"))
        if dt is None:
            return u.inv(tid, "bad_input")
        profiles = d.get("profiles")
        if not isinstance(profiles, list):
            return u.inv(tid, "bad_input")
        cutoff = datetime.date.fromordinal(dt.toordinal() - 180).isoformat()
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
            nums = []
            for key in ("sends", "opens", "clicks", "site", "orders"):
                val = u.int_in(p.get(key), 0, 1000000)
                if val is None:
                    return u.inv(tid, "bad_input")
                nums.append(val)
            sends, opens, clicks, site, orders = nums
            if opens > sends:
                return u.inv(tid, "bad_input")
            if clicks == 0 and site == 0 and orders == 0 and sends - opens >= 10:
                suppressed.append(pid)
        suppressed.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "window_start": cutoff,
            "suppressed": suppressed,
            "suppressed_count": len(suppressed),
        }

    def fn_check_hreflang(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("xml") is None or d.get("html") is None:
            miss = []
            if d.get("xml") is None:
                miss.append("html" if False else "xml")
            if d.get("html") is None:
                miss.append("html")
            return u.need(tid, miss)
        def parse_side(rows):
            if not isinstance(rows, list):
                return None
            pairs = []
            for row in rows:
                if not isinstance(row, dict):
                    return None
                url = row.get("url")
                lang = row.get("lang")
                if not isinstance(url, str) or len(url.strip()) == 0:
                    return None
                if not isinstance(lang, str) or len(lang.strip()) == 0:
                    return None
                pairs.append((url.strip(), lang.strip().lower()))
            mapping = {}
            for url, lang in pairs:
                mapping.setdefault(url, set()).add(lang)
            return mapping
        xml = parse_side(d.get("xml"))
        if xml is None:
            return u.inv(tid, "bad_input")
        html = parse_side(d.get("html"))
        if html is None:
            return u.inv(tid, "bad_input")
        mismatch = []
        xml_only = []
        html_only = []
        all_urls = sorted(set(list(xml.keys()) + list(html.keys())))
        for url in all_urls:
            xs = xml.get(url, set())
            hs = html.get(url, set())
            if xs != hs:
                mismatch.append(url)
            for lang in sorted(xs - hs):
                xml_only.append(url + "|" + lang)
            for lang in sorted(hs - xs):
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

    def fn_check_headings(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("pages") is None:
            return u.need(tid, ["pages"])
        pages = d.get("pages")
        if not isinstance(pages, list):
            return u.inv(tid, "bad_input")
        checked = 0
        out = []
        for page in pages:
            if not isinstance(page, dict):
                return u.inv(tid, "bad_input")
            for key in ("url", "indexable", "headings"):
                if key not in page:
                    return u.inv(tid, "bad_input")
            url = page.get("url")
            idx = page.get("indexable")
            heads = page.get("headings")
            if not isinstance(url, str) or len(url) == 0 or not isinstance(idx, bool) or not isinstance(heads, list):
                return u.inv(tid, "bad_input")
            levels = []
            texts = []
            for h in heads:
                if not isinstance(h, dict):
                    return u.inv(tid, "bad_input")
                lvl = h.get("level")
                txt = h.get("text")
                if isinstance(lvl, bool) or not isinstance(lvl, int) or not (1 <= lvl <= 6) or not isinstance(txt, str):
                    return u.inv(tid, "bad_input")
                levels.append(lvl)
                texts.append(txt)
            if idx is False:
                continue
            checked += 1
            issues = []
            one_texts = [texts[i] for i in range(len(levels)) if levels[i] == 1]
            if len(one_texts) == 0:
                issues.append("missing_h1")
            elif len(one_texts) > 1:
                issues.append("multiple_h1")
            elif len(one_texts[0].strip()) == 0:
                issues.append("empty_h1")
            prev = 0
            for lvl in levels:
                if lvl - prev > 1:
                    issues.append("level_skip")
                    break
                prev = lvl
            if len(issues) > 0:
                out.append({"url": url, "issues": sorted(issues)})
        out.sort(key=lambda x: x["url"])
        return {
            "task_id": tid,
            "status": "valid",
            "pages_checked": checked,
            "ok": len(out) == 0,
            "violation_count": len(out),
            "violations": out,
        }

    CHECK_FNS = {
        "cx-email-liquid-fallback-lint": fn_check_liquid,
        "cx-email-stream-dkim-split": fn_check_stream,
        "cx-email-sunset-180d-filter": fn_check_sunset,
        "cx-hreflang-xml-vs-html-diff": fn_check_hreflang,
        "cx-html-heading-hierarchy-qa": fn_check_headings,
    }
    return CHECK_FNS


def _init_b2():
    def check_html_lang(tid, d, u):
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
        if not lang or not locale or lang.strip() != lang or locale.strip() != locale:
            return u.inv(tid, "bad_lang")
        def valid_tag(s):
            parts = s.split("-")
            first = parts[0]
            if len(first) < 2 or len(first) > 3 or not first.isalpha():
                return False
            for p in parts[1:]:
                if len(p) < 2 or len(p) > 8 or not p.isalnum():
                    return False
            return True
        if not valid_tag(lang) or not valid_tag(locale):
            return u.inv(tid, "bad_lang")
        if lang.lower() != locale.lower():
            return u.inv(tid, "bad_lang")
        mc = u.int_in(d.get("main_count"), 0, 100)
        if mc is None:
            return u.inv(tid, "bad_main")
        sk = d.get("skip_link")
        if not (sk is True or sk is False):
            return u.inv(tid, "bad_skip")
        return {
            "task_id": tid,
            "status": "valid",
            "lang": lang.lower(),
            "main_ok": mc == 1,
            "skip_ok": sk,
            "ok": mc == 1 and sk,
        }

    def check_img_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("name", "alt", "bytes", "width", "height", "loading", "above_fold")
        data = []
        if "images_csv" in d and d.get("images_csv") is not None:
            raw = d.get("images_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, hdr, max_rows=50)
            if not isinstance(rows, list):
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 7:
                    return u.inv(tid, "bad_csv")
                if not isinstance(row[1], str):
                    return u.inv(tid, "bad_csv")
                nb = u.csv_int(row[2], 0, 10**12)
                nw = u.csv_int(row[3], 0, 1000000)
                nh = u.csv_int(row[4], 0, 1000000)
                if nb is None or nw is None or nh is None:
                    return u.inv(tid, "bad_csv")
                if row[5] not in ("lazy", "eager"):
                    return u.inv(tid, "bad_csv")
                ab = u.csv_bool(row[6])
                if ab is None:
                    return u.inv(tid, "bad_csv")
                data.append((row[1], nb, nw, nh, row[5], ab))
        elif "images" in d and d.get("images") is not None:
            imgs = d.get("images")
            if not isinstance(imgs, list):
                return u.inv(tid, "bad_images")
            for it in imgs:
                if not isinstance(it, dict) or not isinstance(it.get("alt"), str):
                    return u.inv(tid, "bad_images")
                nb = u.int_in(it.get("bytes"), 0, 10**12)
                nw = u.int_in(it.get("width"), 0, 1000000)
                nh = u.int_in(it.get("height"), 0, 1000000)
                if nb is None or nw is None or nh is None:
                    return u.inv(tid, "bad_images")
                if it.get("loading") not in ("lazy", "eager"):
                    return u.inv(tid, "bad_images")
                ab = it.get("above_fold")
                if not (ab is True or ab is False):
                    return u.inv(tid, "bad_images")
                data.append((it.get("alt"), nb, nw, nh, it.get("loading"), ab))
        else:
            return u.need(tid, ["images_csv"])
        over = sum(1 for r in data if r[1] > 204800)
        dims = sum(1 for r in data if r[2] <= 0 or r[3] <= 0)
        alt = sum(1 for r in data if len(r[0].strip()) < 5)
        lcp = sum(1 for r in data if r[5] and r[4] == "lazy")
        return {
            "task_id": tid,
            "status": "valid",
            "image_count": len(data),
            "oversized": over,
            "missing_dims": dims,
            "missing_alt": alt,
            "lcp_lazy": lcp,
            "ok": over == 0 and dims == 0 and alt == 0 and lcp == 0,
        }

    def check_modal_collision(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "items" not in d:
            return u.need(tid, ["items"])
        items = d.get("items")
        if not isinstance(items, list):
            return u.inv(tid, "bad_items")
        rows = []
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
            if kind != "tooltip" and kind != "nps" and kind != "banner":
                return u.inv(tid, "bad_items")
            if not (active is True or active is False) or cap is None:
                return u.inv(tid, "bad_items")
            rows.append(([x for x in route.strip("/").split("/") if x], active, excl, cap))
        col = 0
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                a, b = rows[i], rows[j]
                if not a[1] or not b[1]:
                    continue
                k = min(len(a[0]), len(b[0]))
                if a[0][:k] != b[0][:k]:
                    continue
                if a[2] and a[2] == b[2]:
                    continue
                if a[3] > 0 and b[3] > 0:
                    continue
                col += 1
        return {
            "task_id": tid,
            "status": "valid",
            "item_count": len(rows),
            "collisions": col,
            "ok": col == 0,
        }

    def check_payout_roas(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("orders", "flat_fee_cents", "rev_share_bps")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        orders = d.get("orders")
        if not isinstance(orders, list):
            return u.inv(tid, "bad_orders")
        count = 0
        revenue = 0
        for o in orders:
            if not isinstance(o, dict):
                return u.inv(tid, "bad_orders")
            st = o.get("status")
            if st != "completed" and st != "cancelled" and st != "refunded":
                return u.inv(tid, "bad_orders")
            amt = u.int_in(o.get("amount_cents"), 0, 10**12)
            if amt is None:
                return u.inv(tid, "bad_orders")
            if st == "completed":
                count += 1
                revenue += amt
        flat = u.int_in(d.get("flat_fee_cents"), 0, 10**12)
        bps = u.int_in(d.get("rev_share_bps"), 0, 10000)
        if flat is None or bps is None:
            return u.inv(tid, "bad_terms")
        share = u.div_he(revenue * bps, 10000)
        payout = flat + share
        return {
            "task_id": tid,
            "status": "valid",
            "net_orders": count,
            "net_revenue_cents": revenue,
            "rev_share_cents": share,
            "payout_cents": payout,
            "cpa_cents": u.div_he(payout, count) if count > 0 else 0,
            "roas_bps": u.div_he(revenue * 10000, payout) if payout > 0 else 0,
        }

    def check_ftc_deliverable(tid, d, u):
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
        def disclosed(cap):
            low = cap.lower()
            for tag in ("#ad", "#sponsored"):
                pos = low.find(tag)
                while pos >= 0:
                    after = pos + len(tag)
                    if after == len(low) or not (low[after].isalnum() or low[after] == "_"):
                        return True
                    pos = low.find(tag, after)
            return False
        def tracked(link):
            if not link.startswith("http://") and not link.startswith("https://"):
                return False
            if " " in link or "?" not in link:
                return False
            query = link.split("?", 1)[1]
            return "utm_source=" in query and "utm_medium=" in query and "utm_campaign=" in query
        live = 0
        disc = 0
        track = 0
        for p in posts:
            if not isinstance(p, dict):
                return u.inv(tid, "bad_posts")
            st = p.get("status")
            pd = u.parse_date(p.get("posted_date"))
            cap = p.get("caption")
            link = p.get("link")
            if st != "live" and st != "scheduled" and st != "deleted":
                return u.inv(tid, "bad_posts")
            if pd is None or not isinstance(cap, str) or not isinstance(link, str):
                return u.inv(tid, "bad_posts")
            if st == "live" and not (pd < start or pd > end):
                live += 1
            if disclosed(cap):
                disc += 1
            if tracked(link):
                track += 1
        n = len(posts)
        return {
            "task_id": tid,
            "status": "valid",
            "post_count": n,
            "live_in_window": live,
            "disclosed": disc,
            "tracked": track,
            "ok": live == n and disc == n and track == n,
        }

    CHECK_FNS = {
        "cx-html-lang-landmark-seo-qa": check_html_lang,
        "cx-img-seo-weight-alt-audit": check_img_audit,
        "cx-inapp-modal-collision-lint": check_modal_collision,
        "cx-influencer-code-payout-tie": check_payout_roas,
        "cx-influencer-ftc-deliverable": check_ftc_deliverable,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_bounce(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in ("smtp_code", "enhanced_code", "email"):
            if k not in d or d[k] is None:
                missing = [x for x in ("smtp_code", "enhanced_code", "email") if x not in d or d[x] is None]
                return u.need(tid, missing)
        sc = d["smtp_code"]
        enh = d["enhanced_code"]
        email = d["email"]
        if not isinstance(sc, str) or len(sc) != 3 or not sc.isdigit() or not (400 <= int(sc) <= 599):
            return u.inv(tid, "bad_smtp_code")
        if not isinstance(enh, str):
            return u.inv(tid, "bad_enhanced_code")
        segs = enh.split(".")
        if len(segs) != 3:
            return u.inv(tid, "bad_enhanced_code")
        for s in segs:
            if not s.isdigit() or len(s) > 3:
                return u.inv(tid, "bad_enhanced_code")
        if segs[0] not in ("2", "4", "5") or segs[0] != sc[0]:
            return u.inv(tid, "bad_enhanced_code")
        if not isinstance(email, str) or len(email) > 254 or any(ch.isspace() for ch in email):
            return u.inv(tid, "bad_email")
        bits = email.split("@")
        if len(bits) != 2 or len(bits[0]) == 0 or len(bits[1]) == 0:
            return u.inv(tid, "bad_email")
        if sc[0] == "4":
            act = "retryable_soft"
        elif enh.startswith("5.7."):
            act = "dmarc_block"
        else:
            act = "hard_suppress"
        return {"task_id": tid, "status": "valid", "action": act, "email": email, "smtp_code": int(sc), "enhanced_code": enh}

    def fn_check_srt(tid, d, u):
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
        allowed = {"instagram": ((1080, 1080), (1080, 1350), (1080, 1920)), "youtube": ((1280, 720),), "tiktok": ((1080, 1920),)}
        if (w, h) not in allowed[net]:
            return u.inv(tid, "bad_dims")

        def ms_of(t):
            if not isinstance(t, str) or len(t) != 12 or t[2] != ":" or t[5] != ":" or t[8] != ",":
                return None
            if not (t[0:2].isdigit() and t[3:5].isdigit() and t[6:8].isdigit() and t[9:12].isdigit()):
                return None
            hh, mm, ss = int(t[0:2]), int(t[3:5]), int(t[6:8])
            if mm > 59 or ss > 59:
                return None
            return ((hh * 60 + mm) * 60 + ss) * 1000 + int(t[9:12])

        text = srt.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
        chunks = [c for c in text.split("\n\n") if c.strip()]
        if len(chunks) == 0:
            return u.inv(tid, "bad_srt")
        last = 0
        n = 0
        for i in range(len(chunks)):
            ls = chunks[i].split("\n")
            if len(ls) < 2:
                return u.inv(tid, "bad_srt")
            num = ls[0].strip()
            if not num.isdigit() or int(num) != i + 1:
                return u.inv(tid, "bad_srt_seq")
            pair = ls[1].strip().split(" --> ")
            if len(pair) != 2:
                return u.inv(tid, "bad_srt_ts")
            a, b = ms_of(pair[0]), ms_of(pair[1])
            if a is None or b is None:
                return u.inv(tid, "bad_srt_ts")
            if a >= b or b > dur or a < last:
                return u.inv(tid, "bad_srt_timing")
            last = b
            n += 1
        return {"task_id": tid, "status": "valid", "cue_count": n, "last_end_ms": last, "network": net, "width": w, "height": h}

    def fn_check_og(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("canonical", "og_url", "og_image_status", "og_image_bytes", "og_title")
        lacking = [k for k in fields if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        canon_v, og_v, ttl_v = d["canonical"], d["og_url"], d["og_title"]
        if type(canon_v) is not str or not (1 <= len(canon_v) <= 2048):
            return u.inv(tid, "bad_canonical")
        if type(og_v) is not str or not (1 <= len(og_v) <= 2048):
            return u.inv(tid, "bad_og_url")
        http_st = u.int_in(d["og_image_status"], 100, 599)
        img_sz = u.int_in(d["og_image_bytes"], 1, 10000000)
        if http_st is None or img_sz is None:
            return u.inv(tid, "bad_field")
        if type(ttl_v) is not str or not (1 <= len(ttl_v) <= 65):
            return u.inv(tid, "bad_og_title")
        if og_v != canon_v:
            return u.inv(tid, "og_url_mismatch")
        if http_st != 200:
            return u.inv(tid, "og_image_not_200")
        if img_sz >= 5242880:
            return u.inv(tid, "og_image_too_large")
        return {"task_id": tid, "status": "valid", "canonical": canon_v, "title_len": len(ttl_v), "image_bytes": img_sz}

    def fn_check_short(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        cols = ("slug", "target", "channel", "utm_source", "utm_medium", "utm_campaign", "http_code", "active")
        if d.get("rows") is not None:
            src = d["rows"]
            if type(src) is not list:
                return u.inv(tid, "bad_manifest")
        elif d.get("manifest_csv") is not None:
            txt = d["manifest_csv"]
            if type(txt) is not str:
                return u.inv(tid, "bad_manifest")
            src = u.parse_csv(txt, cols, max_rows=50)
            if src is None:
                return u.inv(tid, "bad_manifest")
        else:
            return u.need(tid, ["manifest_csv"])
        if not isinstance(src, list) or not src:
            return u.inv(tid, "bad_manifest")
        chan_med = {"paid": "cpc", "social": "social", "email": "email"}
        slugs_seen: set[str] = set()
        for item in src:
            if type(item) is dict:
                if not all(k in item for k in cols):
                    return u.inv(tid, "bad_row")
                vals = []
                for k in cols:
                    v = item[k]
                    if type(v) is bool:
                        vals.append("true" if v else "false")
                    elif type(v) is int:
                        vals.append(str(v))
                    elif type(v) is str:
                        vals.append(v)
                    else:
                        return u.inv(tid, "bad_row")
            elif type(item) is list:
                if len(item) != 8 or any(type(x) is not str for x in item):
                    return u.inv(tid, "bad_row")
                vals = item
            else:
                return u.inv(tid, "bad_row")
            sl, tgt, chn, us, um, uc, hc_s, act_s = vals
            if not (1 <= len(sl) <= 40) or not all(c.isalnum() or c in "-_" for c in sl):
                return u.inv(tid, "bad_slug")
            if sl in slugs_seen:
                return u.inv(tid, "duplicate_slug")
            slugs_seen.add(sl)
            if not tgt.startswith(("http://", "https://")) or len(tgt) > 200:
                return u.inv(tid, "bad_target")
            if chn not in chan_med:
                return u.inv(tid, "bad_channel")
            if um != chan_med[chn]:
                return u.inv(tid, "bad_utm_medium")
            if not (1 <= len(us) <= 80):
                return u.inv(tid, "bad_utm_source")
            if not (1 <= len(uc) <= 80):
                return u.inv(tid, "bad_utm_campaign")
            if u.csv_int(hc_s, 100, 599) not in (301, 302):
                return u.inv(tid, "bad_http_code")
            if u.csv_bool(act_s) is not True:
                return u.inv(tid, "bad_active")
        return {"task_id": tid, "status": "valid", "row_count": len(slugs_seen)}

    def fn_check_makegood(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("contracted_impr", "delivered_impr", "unit_impr", "cpm_cents")
        lacking = [k for k in fields if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        c_imp = u.int_in(d["contracted_impr"], 1, 10**12)
        d_imp = u.int_in(d["delivered_impr"], 0, 10**12)
        u_imp = u.int_in(d["unit_impr"], 1, 10**9)
        cpm_c = u.int_in(d["cpm_cents"], 1, 10**9)
        if any(v is None for v in (c_imp, d_imp, u_imp, cpm_c)):
            return u.inv(tid, "bad_field")
        gap = max(0, c_imp - d_imp)
        del_bps = u.div_he(d_imp * 10000, c_imp)
        mg_u = (gap + u_imp - 1) // u_imp if gap > 0 else 0
        cred_c = u.div_he(gap * cpm_c, 1000) if gap > 0 else 0
        return {
            "task_id": tid, "status": "valid", "delivery_bps": del_bps,
            "shortfall_impr": gap, "makegood_units": mg_u, "credit_cents": cred_c,
        }

    CHECK_FNS = {
        "cx-smtp-bounce-code-classify": fn_check_bounce,
        "cx-social-asset-spec-srt-qa": fn_check_srt,
        "cx-social-og-preview-cache-qa": fn_check_og,
        "cx-social-shortlink-utm-audit": fn_check_short,
        "cx-sponsor-makegood-impr-calc": fn_check_makegood,
    }

    HDR = "slug,target,channel,utm_source,utm_medium,utm_campaign,http_code,active"
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Server crawl log URL query strings to infinite faceted-filter crawl trap audit": "cx-crawl-param-trap-audit",
  "Multi-step signup/checkout funnel event counts CSV to step drop-off Pareto": "cx-cro-funnel-step-drop-calc",
  "Marketing-to-checkout cross-domain journey log to broken _gl session stitch": "cx-crossdomain-linker-audit",
  "E-commerce filtered category URLs crawl CSV to canonical-to-root & param rule": "cx-ecom-facet-canonical-qa",
  "Storefront PDP/PLP HTML head tags to hero-LCP preload & font-display swap QA": "cx-ecom-lcp-preload-font-qa",
  "Klaviyo/HubSpot/Braze email templates to unclosed Liquid tags & missing default": "cx-email-liquid-fallback-lint",
  "ESP sending domains & DNS config JSON to transactional vs marketing isolation": "cx-email-stream-dkim-split",
  "Subscriber engagement log (opens/clicks/orders) to 180-day sunset suppression": "cx-email-sunset-180d-filter",
  "Hreflang XML sitemap annotations vs HTML head alternate links to conflict diff": "cx-hreflang-xml-vs-html-diff",
  "Crawled HTML page outlines to single-H1 & zero-skipped-level heading audit": "cx-html-heading-hierarchy-qa",
  "HTML document templates to valid BCP-47 html[lang], main landmark & skip-link": "cx-html-lang-landmark-seo-qa",
  "Page image crawl CSV (alt, bytes, width, height, loading) to media bloat QA": "cx-img-seo-weight-alt-audit",
  "In-app growth banners, NPS surveys & modals config JSON to route-collision QA": "cx-inapp-modal-collision-lint",
  "Creator promo-code order log + flat-fee/rev-share terms to campaign ROAS tie": "cx-influencer-code-payout-tie",
  "Creator campaign tracker + post captions JSON to FTC #ad disclosure & live QA": "cx-influencer-ftc-deliverable",
  "ESP SMTP bounce logs (550/421/554) to hard-suppress vs retryable-soft taxonomy": "cx-smtp-bounce-code-classify",
  "Organic social video/image batch + SRT captions to platform spec & timing QA": "cx-social-asset-spec-srt-qa",
  "New blog/landing launch URLs metadata dump to OG image bytes & canonical match": "cx-social-og-preview-cache-qa",
  "Bitly/shortlink campaign manifest CSV to destination URL & UTM tag parity QA": "cx-social-shortlink-utm-audit",
  "Media sponsorship IO guaranteed impressions vs delivered ad logs to make-good": "cx-sponsor-makegood-impr-calc"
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
    if len(st) <= 30 and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.split("\n")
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
    body = lines[2:] if len(lines) >= 2 else []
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
        return ["FIX: bad JSON."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: bad JSON."]
    if type(out) is not dict:
        return ["FIX: bad JSON."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if wf_bad not in VERIFIERS:
                return [f"FIX: unknown workflow '{wf_bad}'. Copy the exact workflow slug character-for-character from the Subject-to-workflow table."]
            return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact field names and JSON types."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return [f"FIX: wrong workflow '{tid}'; match the Subject line to the exact workflow slug in the table."]
    if not _eq(out, exp):
        return ["FIX: extracted fields disagree with the request memo. Check every field name, integer, boolean, list, and string value."]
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
