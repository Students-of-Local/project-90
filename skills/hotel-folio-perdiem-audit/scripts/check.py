#!/usr/bin/env python3
"""Clean-room independent verifier for hotel-folio-perdiem-audit."""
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
  "hotel-folio-perdiem-audit": "hotel-folio-perdiem-audit",
  "ops-web-sec-13f-holdings-tieout": "ops-web-sec-13f-holdings-tieout",
  "ops-web-security-txt-rfc9116-qa": "ops-web-security-txt-rfc9116-qa",
  "ops-web-whois-rdap-expiry-ics": "ops-web-whois-rdap-expiry-ics",
  "ops-web-wikipedia-infobox-json": "ops-web-wikipedia-infobox-json",
  "paper-abstract-card": "paper-abstract-card",
  "schengen-90-180-calc": "schengen-90-180-calc",
  "shuttle-bus-dispatch-plan": "shuttle-bus-dispatch-plan",
  "sw-ui-third-party-script-sri-audit": "sw-ui-third-party-script-sri-audit",
  "sw-ui-tooltip-hover-focus-a11y": "sw-ui-tooltip-hover-focus-a11y",
  "sw-ui-viewport-zoom-blocker": "sw-ui-viewport-zoom-blocker",
  "sw-ui-vue-svelte-reactivity-lint": "sw-ui-vue-svelte-reactivity-lint",
  "sw-ui-wcag-target-size-check": "sw-ui-wcag-target-size-check",
  "sw-ui-web-manifest-extended-qa": "sw-ui-web-manifest-extended-qa",
  "sw-ui-web-storage-safety-audit": "sw-ui-web-storage-safety-audit",
  "sw-ui-webcomponent-slot-part-lint": "sw-ui-webcomponent-slot-part-lint",
  "sw-ui-ws-reconnect-backoff-lint": "sw-ui-ws-reconnect-backoff-lint",
  "tailwind-v3-to-v4-migrate": "tailwind-v3-to-v4-migrate",
  "venue-banquet-beo-audit": "venue-banquet-beo-audit",
  "web-font-preload-plan": "web-font-preload-plan"
}
REQ_FIELDS = {
  "hotel-folio-perdiem-audit": [
    "nights_n",
    "rate_usd",
    "cap_usd"
  ],
  "ops-web-sec-13f-holdings-tieout": [
    "reported_kusd",
    "holdings"
  ],
  "ops-web-security-txt-rfc9116-qa": [
    "days_left",
    "contacts",
    "pgp_cnt"
  ],
  "ops-web-whois-rdap-expiry-ics": [
    "today",
    "records"
  ],
  "ops-web-wikipedia-infobox-json": [
    "wikitext"
  ],
  "paper-abstract-card": [
    "words_n",
    "claims_n",
    "meth_n"
  ],
  "schengen-90-180-calc": [
    "days_used",
    "trip_days",
    "prior_exp"
  ],
  "shuttle-bus-dispatch-plan": [
    "pax_n",
    "bus_seats",
    "wait_min"
  ],
  "sw-ui-third-party-script-sri-audit": [
    "tags"
  ],
  "sw-ui-tooltip-hover-focus-a11y": [
    "markup",
    "css_rules"
  ],
  "sw-ui-viewport-zoom-blocker": [
    "meta_tags"
  ],
  "sw-ui-vue-svelte-reactivity-lint": [
    "components"
  ],
  "sw-ui-wcag-target-size-check": [
    "controls"
  ],
  "sw-ui-web-manifest-extended-qa": [
    "manifest"
  ],
  "sw-ui-web-storage-safety-audit": [
    "js_src",
    "est_kb"
  ],
  "sw-ui-webcomponent-slot-part-lint": [
    "wc_spec"
  ],
  "sw-ui-ws-reconnect-backoff-lint": [
    "client_code"
  ],
  "tailwind-v3-to-v4-migrate": [
    "v3_classes",
    "theme_colors"
  ],
  "venue-banquet-beo-audit": [
    "fb_usd",
    "svc_bps",
    "min_usd"
  ],
  "web-font-preload-plan": [
    "font_faces"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hotel-folio-perdiem-audit": [
    "cap_usd",
    "nights_n",
    "rate_usd"
  ],
  "ops-web-sec-13f-holdings-tieout": [
    "holdings",
    "reported_kusd"
  ],
  "ops-web-security-txt-rfc9116-qa": [
    "contacts",
    "days_left",
    "pgp_cnt"
  ],
  "ops-web-whois-rdap-expiry-ics": [
    "records",
    "today"
  ],
  "ops-web-wikipedia-infobox-json": [
    "wikitext"
  ],
  "paper-abstract-card": [
    "claims_n",
    "meth_n",
    "words_n"
  ],
  "schengen-90-180-calc": [
    "days_used",
    "prior_exp",
    "trip_days"
  ],
  "shuttle-bus-dispatch-plan": [
    "bus_seats",
    "pax_n",
    "wait_min"
  ],
  "sw-ui-third-party-script-sri-audit": [
    "tags"
  ],
  "sw-ui-tooltip-hover-focus-a11y": [
    "css_rules",
    "markup"
  ],
  "sw-ui-viewport-zoom-blocker": [
    "meta_tags"
  ],
  "sw-ui-vue-svelte-reactivity-lint": [
    "components"
  ],
  "sw-ui-wcag-target-size-check": [
    "controls"
  ],
  "sw-ui-web-manifest-extended-qa": [
    "manifest"
  ],
  "sw-ui-web-storage-safety-audit": [
    "est_kb",
    "js_src"
  ],
  "sw-ui-webcomponent-slot-part-lint": [
    "wc_spec"
  ],
  "sw-ui-ws-reconnect-backoff-lint": [
    "client_code"
  ],
  "tailwind-v3-to-v4-migrate": [
    "theme_colors",
    "v3_classes"
  ],
  "venue-banquet-beo-audit": [
    "fb_usd",
    "min_usd",
    "svc_bps"
  ],
  "web-font-preload-plan": [
    "font_faces"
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
        "htl_pd": "hotel-folio-perdiem-audit",
        "sch_90": "schengen-90-180-calc",
        "sht_ds": "shuttle-bus-dispatch-plan",
        "beo_ad": "venue-banquet-beo-audit",
        "sri_ad": "sw-ui-third-party-script-sri-audit",
    }

    def fn_check_hp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["nights_n"], 1, 90)
        r = u.int_in(d["rate_usd"], 20, 5000)
        c = u.int_in(d["cap_usd"], 20, 2000)
        if any(x is None for x in (n, r, c)):
            return u.inv(tid, "bad_input")
        tot = n * r
        allow = n * min(r, c)
        return {
            "task_id": tid,
            "status": "valid",
            "reimb_usd": allow,
            "pers_usd": tot - allow,
            "within_cap": not (r > c),
        }

    def fn_check_sg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["days_used"], 0, 180)
        t = u.int_in(d["trip_days"], 1, 180)
        p = u.int_in(d["prior_exp"], 0, 180)
        if any(x is None for x in (a, t, p)) or p > a:
            return u.inv(tid, "bad_input")
        stay = (a + t) - p
        return {
            "task_id": tid,
            "status": "valid",
            "net_days": stay,
            "rem_days": 90 - stay,
            "compliant": not (stay > 90),
        }

    def fn_check_sd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pax_n"], 1, 5000)
        s = u.int_in(d["bus_seats"], 4, 120)
        w = u.int_in(d["wait_min"], 0, 180)
        if any(x is None for x in (p, s, w)):
            return u.inv(tid, "bad_input")
        q, r = divmod(p, s)
        need = q + (1 if r else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "buses_need": need,
            "low_wait": not (w > 15),
        }

    def fn_check_ba(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fb_usd"], 100, 5000000)
        s = u.int_in(d["svc_bps"], 0, 5000)
        m = u.int_in(d["min_usd"], 0, 5000000)
        if any(x is None for x in (f, s, m)):
            return u.inv(tid, "bad_input")
        fee = rhe(f * s, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "svc_usd": fee,
            "sub_usd": f + fee,
            "meets_min": not (f < m),
        }

    def fn_check_sr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["tags"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        urls = set()
        bad_scheme = []
        bad_sri = []
        bad_cors = []
        total = 0
        for item in txt.split("|"):
            parts = item.strip().split(";")
            if len(parts) != 4:
                return u.inv(tid, "bad_input")
            tag_t = parts[0].strip()
            href = parts[1].strip()
            sri = parts[2].strip()
            co = parts[3].strip()
            if tag_t not in ("script", "link") or co not in ("none", "anonymous", "use-credentials"):
                return u.inv(tid, "bad_input")
            if len(href) < 12 or " " in href or not (href.startswith("https://") or href.startswith("http://")):
                return u.inv(tid, "bad_input")
            if not sri or href in urls:
                return u.inv(tid, "bad_input")
            urls.add(href)
            total += 1
            if href[:7] == "http://":
                bad_scheme.append(href)
            ok_hash = False
            if "-" in sri:
                alg, digest = sri.split("-", 1)
                if alg in ("sha256", "sha384", "sha512") and len(digest) >= 16:
                    if all(c.isalnum() or c in "+/=-_" for c in digest):
                        ok_hash = True
            if not ok_hash:
                bad_sri.append(href)
            if co == "none":
                bad_cors.append(href)
        if total < 1:
            return u.inv(tid, "bad_input")
        bad_scheme.sort()
        bad_sri.sort()
        bad_cors.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "tag_count": total,
            "insecure_urls": bad_scheme,
            "missing_sri": bad_sri,
            "missing_cors": bad_cors,
            "cdn_safe": len(bad_scheme) == 0 and len(bad_sri) == 0 and len(bad_cors) == 0,
        }

    CHECK_FNS = {
        "hotel-folio-perdiem-audit": fn_check_hp,
        "schengen-90-180-calc": fn_check_sg,
        "shuttle-bus-dispatch-plan": fn_check_sd,
        "venue-banquet-beo-audit": fn_check_ba,
        "sw-ui-third-party-script-sri-audit": fn_check_sr,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "tip_a1": "sw-ui-tooltip-hover-focus-a11y",
        "vp_zm": "sw-ui-viewport-zoom-blocker",
        "vue_rx": "sw-ui-vue-svelte-reactivity-lint",
        "tgt_sz": "sw-ui-wcag-target-size-check",
        "pwa_mn": "sw-ui-web-manifest-extended-qa",
    }

    def fn_check_ta(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m_s = u.str_id(d["markup"], 220)
        c_s = u.str_id(d["css_rules"], 180)
        if m_s is None or c_s is None:
            return u.inv(tid, "bad_input")

        def get_a(s, k):
            p = s.find(k + "='")
            if p < 0:
                return None
            q = s.find("'", p + len(k) + 2)
            return None if q < 0 else s[p + len(k) + 2:q]

        trgs = {}
        tips = set()
        for part in m_s.split("|"):
            t = part.strip()
            if len(t) < 3 or t[0] != "<" or t[-1] != ">":
                return u.inv(tid, "bad_input")
            if get_a(t, "role") == "tooltip":
                nm = get_a(t, "id")
                if not nm:
                    return u.inv(tid, "bad_input")
                tips.add(nm)
            else:
                nm = get_a(t, "id")
                if not nm:
                    return u.inv(tid, "bad_input")
                trgs[nm] = (get_a(t, "aria-describedby") or "", get_a(t, "data-esc") == "1")
        if not trgs:
            return u.inv(tid, "bad_input")
        ml = sorted(k for k in trgs if trgs[k][0] not in tips)
        me = sorted(k for k in trgs if not trgs[k][1])
        foc = (":hover" in c_s) and (":focus" in c_s)
        return {
            "task_id": tid,
            "status": "valid",
            "trigger_count": len(trgs),
            "missing_link_ids": ml,
            "missing_esc_ids": me,
            "has_focus_css": foc,
            "all_a11y": len(ml) == 0 and len(me) == 0 and foc,
        }

    def fn_check_vz(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["meta_tags"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        pgs = set()
        bad = []
        for item in txt.split("|"):
            t = item.strip()
            at = t.find("@")
            if at <= 0:
                return u.inv(tid, "bad_input")
            pg = t[:at].strip()
            tg = t[at + 1:].strip()
            if not pg or pg in pgs or tg[:6] != "<meta " or "viewport" not in tg:
                return u.inv(tid, "bad_input")
            c0 = tg.find("content='")
            if c0 < 0:
                return u.inv(tid, "bad_input")
            c1 = tg.find("'", c0 + 9)
            if c1 < 0:
                return u.inv(tid, "bad_input")
            pgs.add(pg)
            body = tg[c0 + 9:c1].strip().lower()
            blk = False
            for part in body.split(","):
                ps = part.strip()
                eq = ps.find("=")
                if eq <= 0:
                    continue
                k, v = ps[:eq].strip(), ps[eq + 1:].strip()
                if k == "user-scalable" and v in ("no", "0", "false"):
                    blk = True
                if k == "maximum-scale":
                    dot = v.find(".")
                    head = v[:dot] if dot >= 0 else v
                    if u.digits(head) and int(head) < 2:
                        blk = True
            if blk:
                bad.append(pg)
        if not pgs:
            return u.inv(tid, "bad_input")
        bad.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "page_count": len(pgs),
            "blocked_pages": bad,
            "clean_pages": len(pgs) - len(bad),
            "zoom_ok": not bad,
        }

    def fn_check_vr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["components"], 220)
        if src is None:
            return u.inv(tid, "bad_input")
        names = set()
        d_bad = []
        m_bad = []
        p_bad = []
        n_comp = 0
        for rec in src.split("|"):
            fields = rec.strip().split(";")
            if len(fields) != 3:
                return u.inv(tid, "bad_input")
            cname, fw, body = fields[0].strip(), fields[1].strip(), fields[2].strip()
            if not cname or cname in names or fw not in ("vue", "svelte") or not body:
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-") for c in cname):
                return u.inv(tid, "bad_input")
            names.add(cname)
            n_comp += 1
            if fw == "vue" and ("const {" in body) and ("defineProps(" in body):
                d_bad.append(cname)
            mut_hit = False
            cur = 0
            while cur < len(body):
                hit = body.find("props.", cur)
                if hit < 0:
                    break
                tail = body[hit + 6:]
                eq_i = tail.find("=")
                if eq_i > 0:
                    prop_id = tail[:eq_i].strip()
                    c_prev = tail[eq_i - 1]
                    c_next = tail[eq_i + 1] if eq_i + 1 < len(tail) else ""
                    if prop_id and all(c.isalnum() or c in "_." for c in prop_id) and c_next != "=" and c_prev not in "!<>=":
                        mut_hit = True
                        break
                cur = hit + 6
            if mut_hit:
                m_bad.append(cname)
            if fw == "svelte" and ".push(" in body and "=" not in body:
                p_bad.append(cname)
        if n_comp == 0:
            return u.inv(tid, "bad_input")
        d_bad.sort()
        m_bad.sort()
        p_bad.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "component_count": n_comp,
            "destructured_props": d_bad,
            "mutated_props": m_bad,
            "untracked_push": p_bad,
            "rx_clean": not (d_bad or m_bad or p_bad),
        }

    def fn_check_ts(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["controls"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        ids = set()
        aa_bad = []
        aaa_bad = []
        n = 0
        for row in txt.split("|"):
            parts = row.strip().split(";")
            if len(parts) != 4:
                return u.inv(tid, "bad_input")
            eid = parts[0].strip()
            w = u.csv_int(parts[1].strip(), 1, 2000)
            h = u.csv_int(parts[2].strip(), 1, 2000)
            ex = parts[3].strip()
            if not eid or eid in ids or w is None or h is None or ex not in ("0", "1"):
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-") for c in eid):
                return u.inv(tid, "bad_input")
            ids.add(eid)
            n += 1
            if ex == "0":
                if min(w, h) < 24:
                    aa_bad.append(eid)
                if min(w, h) < 44:
                    aaa_bad.append(eid)
        if n == 0:
            return u.inv(tid, "bad_input")
        aa_bad.sort()
        aaa_bad.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "control_count": n,
            "fail_aa": aa_bad,
            "fail_aaa": aaa_bad,
            "aa_bps": rhe((n - len(aa_bad)) * 10000, n),
            "wcag_aa": not aa_bad,
        }

    def fn_check_pm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        doc = d["manifest"]
        if type(doc) is not dict or not (1 <= len(doc) <= 20):
            return u.inv(tid, "bad_input")
        if any(u.str_id(k, 48) is None for k in doc):
            return u.inv(tid, "bad_input")

        def chk_str(v, lim=120):
            if type(v) is not str or len(v) > lim:
                return None
            for ch in v:
                if ord(ch) < 32 or ord(ch) == 127:
                    return None
            return v

        def wh_pair(s, lo, hi):
            if type(s) is not str:
                return None
            ps = s.lower().split("x")
            if len(ps) != 2:
                return None
            a = u.csv_int(ps[0], lo, hi)
            b = u.csv_int(ps[1], lo, hi)
            return None if (a is None or b is None) else (a, b)

        errs = set()
        if "name" not in doc:
            errs.add("missing_name")
        else:
            v = chk_str(doc["name"], 80)
            if v is None:
                return u.inv(tid, "bad_input")
            if not v.strip():
                errs.add("missing_name")

        if "short_name" not in doc:
            errs.add("missing_short_name")
        else:
            v = chk_str(doc["short_name"], 40)
            if v is None:
                return u.inv(tid, "bad_input")
            if not v.strip():
                errs.add("missing_short_name")
            elif len(v.strip()) > 12:
                errs.add("long_short_name")

        if "start_url" not in doc:
            errs.add("invalid_start_url")
        else:
            v = chk_str(doc["start_url"], 160)
            if v is None:
                return u.inv(tid, "bad_input")
            vs = v.strip()
            if not (vs.startswith("/") or vs.startswith("https://")):
                errs.add("invalid_start_url")

        disp_set = ("standalone", "fullscreen", "minimal-ui", "browser")
        if "display" not in doc:
            errs.add("invalid_display")
        else:
            v = chk_str(doc["display"], 32)
            if v is None:
                return u.inv(tid, "bad_input")
            if v not in disp_set:
                errs.add("invalid_display")
            elif v == "browser":
                errs.add("display_not_installable")

        ic_list = doc.get("icons", [])
        if type(ic_list) is not list or len(ic_list) > 12:
            return u.inv(tid, "bad_input")
        got_192 = False
        got_512 = False
        for item in ic_list:
            if type(item) is not dict:
                return u.inv(tid, "bad_input")
            s_v = chk_str(item.get("src"), 160)
            t_v = chk_str(item.get("type"), 64)
            sz = wh_pair(item.get("sizes"), 16, 2048)
            if not s_v or not t_v or sz is None:
                return u.inv(tid, "bad_input")
            if sz == (192, 192):
                got_192 = True
            if sz == (512, 512):
                got_512 = True
            if "purpose" in item:
                pv = chk_str(item["purpose"], 40)
                if pv is None:
                    return u.inv(tid, "bad_input")
                ws = set(pv.lower().split())
                if "any" in ws and "maskable" in ws:
                    errs.add("combined_maskable_purpose")
        if not got_192:
            errs.add("missing_192_icon")
        if not got_512:
            errs.add("missing_512_icon")

        sh_list = doc.get("screenshots", [])
        if type(sh_list) is not list or len(sh_list) > 12:
            return u.inv(tid, "bad_input")
        factors = set()
        for item in sh_list:
            if type(item) is not dict:
                return u.inv(tid, "bad_input")
            s_v = chk_str(item.get("src"), 160)
            t_v = chk_str(item.get("type"), 64)
            ff_v = chk_str(item.get("form_factor"), 16)
            sz = wh_pair(item.get("sizes"), 100, 4096)
            if not s_v or not t_v or sz is None or ff_v not in ("wide", "narrow"):
                return u.inv(tid, "bad_input")
            factors.add(ff_v)
        if not sh_list:
            errs.add("missing_screenshots")
        else:
            if "wide" not in factors:
                errs.add("missing_wide_screenshot")
            if "narrow" not in factors:
                errs.add("missing_narrow_screenshot")

        sc_list = doc.get("shortcuts", [])
        if type(sc_list) is not list or len(sc_list) > 10:
            return u.inv(tid, "bad_input")
        seen_sc = set()
        for item in sc_list:
            if type(item) is not dict:
                return u.inv(tid, "bad_input")
            n_v = chk_str(item.get("name"), 64)
            u_v = chk_str(item.get("url"), 160)
            if not n_v or not n_v.strip() or not u_v or not u_v.strip():
                return u.inv(tid, "bad_input")
            kl = n_v.strip().lower()
            if kl in seen_sc:
                errs.add("duplicate_shortcut")
            seen_sc.add(kl)
            if not u_v.strip().startswith("/"):
                errs.add("invalid_shortcut_url")

        sorted_errs = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "icon_count": len(ic_list),
            "screenshot_count": len(sh_list),
            "shortcut_count": len(sc_list),
            "has_192_icon": got_192,
            "has_512_icon": got_512,
            "findings": sorted_errs,
            "install_ok": not sorted_errs,
        }

    CHECK_FNS = {
        "sw-ui-tooltip-hover-focus-a11y": fn_check_ta,
        "sw-ui-viewport-zoom-blocker": fn_check_vz,
        "sw-ui-vue-svelte-reactivity-lint": fn_check_vr,
        "sw-ui-wcag-target-size-check": fn_check_ts,
        "sw-ui-web-manifest-extended-qa": fn_check_pm,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "wst_sf": "sw-ui-web-storage-safety-audit",
        "wcm_sl": "sw-ui-webcomponent-slot-part-lint",
        "ws_bck": "sw-ui-ws-reconnect-backoff-lint",
        "tw_mig": "tailwind-v3-to-v4-migrate",
        "fnt_pl": "web-font-preload-plan",
    }

    def fn_check_ws(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["js_src"], 220)
        k_b = u.int_in(d["est_kb"], 0, 50000)
        if txt is None or k_b is None:
            return u.inv(tid, "bad_input")
        bad_toks = ("token", "jwt", "secret", "password", "api_key", "session_id")
        n = 0
        hits = []
        for part in txt.split("|"):
            t = part.strip()
            if not t:
                continue
            if t[:22] != "localStorage.setItem('" and t[:24] != "sessionStorage.setItem('":
                return u.inv(tid, "bad_input")
            a = t.find("('") + 2
            b = t.find("'", a)
            if b <= a:
                return u.inv(tid, "bad_input")
            nm = t[a:b].strip()
            if not nm:
                return u.inv(tid, "bad_input")
            n += 1
            low = nm.lower()
            if any(w in low for w in bad_toks) and nm not in hits:
                hits.append(nm)
        if n == 0:
            return u.inv(tid, "bad_input")
        hits.sort()
        fit = k_b <= 5120
        return {
            "task_id": tid,
            "status": "valid",
            "call_count": n,
            "sensitive_keys": hits,
            "quota_ok": fit,
            "storage_safe": len(hits) == 0 and fit,
        }

    def fn_check_wc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["wc_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        tg = ""
        sl_seen = set()
        sl_dup = set()
        p_def = set()
        p_ref = set()
        for item in txt.split("|"):
            t = item.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = t[:eq].strip(), t[eq + 1:].strip()
            if not v:
                return u.inv(tid, "bad_input")
            if k == "define":
                tg = v
            elif k == "slot":
                if v in sl_seen:
                    sl_dup.add(v)
                sl_seen.add(v)
            elif k == "part":
                p_def.add(v)
            elif k == "css_part":
                p_ref.add(v)
            else:
                return u.inv(tid, "bad_input")
        if not tg:
            return u.inv(tid, "bad_input")
        ok_t = ("-" in tg) and tg.islower() and tg[0].isalpha() and tg[-1] != "-"
        ds = sorted(sl_dup)
        up = sorted(p_ref - p_def)
        return {
            "task_id": tid,
            "status": "valid",
            "tag_name": tg,
            "valid_tag": ok_t,
            "dup_slots": ds,
            "unknown_parts": up,
            "wc_clean": ok_t and len(ds) == 0 and len(up) == 0,
        }

    def fn_check_wb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = d["client_code"]
        if type(src) is not str or not (1 <= len(src) <= 600):
            return u.inv(tid, "bad_input")
        for ch in src:
            oc = ord(ch)
            if oc >= 127 or (oc < 32 and ch not in ("\n", "\r")):
                return u.inv(tid, "bad_input")
        txt = src.replace("\r\n", "\n")
        if "\r" in txt:
            return u.inv(tid, "bad_input")
        pieces = []
        for line in txt.split("\n"):
            for part in line.split(";"):
                ps = part.strip()
                if ps:
                    pieces.append(ps)
        if not (1 <= len(pieces) <= 20):
            return u.inv(tid, "bad_input")

        kind = None
        endpoint = None
        cfg = {}
        bounds = {
            "baseMs": (10, 60000),
            "maxMs": (10, 600000),
            "factor": (1, 10),
            "jitterPct": (0, 100),
            "maxRetries": (0, 100),
        }

        for st in pieces:
            s = st
            for kw in ("const ", "let ", "var "):
                if s.startswith(kw):
                    s = s[len(kw):].strip()
                    break
            eq = s.find("=")
            if eq == -1:
                k_name, v_expr = "", s
            else:
                k_name, v_expr = s[:eq].strip(), s[eq + 1:].strip()
            if v_expr.startswith("new WebSocket(") or v_expr.startswith("new EventSource("):
                if kind is not None or not v_expr.endswith(")"):
                    return u.inv(tid, "bad_input")
                is_ws = v_expr.startswith("new WebSocket(")
                kind = "websocket" if is_ws else "eventsource"
                arg = v_expr[len("new WebSocket(") if is_ws else len("new EventSource("):-1].strip()
                if len(arg) < 4 or arg[0] not in ('"', "'") or arg[-1] != arg[0]:
                    return u.inv(tid, "bad_input")
                endpoint = arg[1:-1]
                if not endpoint or any(c.isspace() for c in endpoint):
                    return u.inv(tid, "bad_input")
                if is_ws and not (endpoint.startswith("ws://") or endpoint.startswith("wss://")):
                    return u.inv(tid, "bad_input")
                if (not is_ws) and not (endpoint.startswith("http://") or endpoint.startswith("https://")):
                    return u.inv(tid, "bad_input")
                continue
            if k_name in cfg:
                return u.inv(tid, "bad_input")
            if k_name == "stopCodes":
                if not (v_expr.startswith("[") and v_expr.endswith("]")):
                    return u.inv(tid, "bad_input")
                body = v_expr[1:-1].strip()
                clist = []
                if body:
                    for item in body.split(","):
                        iv = u.csv_int(item.strip(), 1000, 4999)
                        if iv is None:
                            return u.inv(tid, "bad_input")
                        clist.append(iv)
                cfg[k_name] = clist
            elif k_name in bounds:
                lo, hi = bounds[k_name]
                iv = u.csv_int(v_expr, lo, hi)
                if iv is None:
                    return u.inv(tid, "bad_input")
                cfg[k_name] = iv
            else:
                return u.inv(tid, "bad_input")

        if kind is None or any(req_k not in cfg for req_k in ("baseMs", "maxMs", "jitterPct")):
            return u.inv(tid, "bad_input")
        b_ms = cfg["baseMs"]
        m_ms = cfg["maxMs"]
        j_pct = cfg["jitterPct"]
        f_mul = cfg.get("factor", 2)
        m_ret = cfg.get("maxRetries", 0)
        stops = cfg.get("stopCodes", [])

        errs = set()
        if endpoint.startswith("ws://") or endpoint.startswith("http://"):
            errs.add("insecure_transport")
        if m_ms < b_ms:
            errs.add("max_below_base")
        elif m_ms < 4 * b_ms:
            errs.add("low_cap_ratio")
        if j_pct < 10:
            errs.add("low_jitter")
        if f_mul < 2:
            errs.add("no_exponential_backoff")
        if m_ret == 0:
            errs.add("unbounded_retries")
        if kind == "websocket" and 1000 not in stops:
            errs.add("missing_normal_close_guard")

        steps = []
        cur = b_ms
        for _ in range(4):
            steps.append(m_ms if cur > m_ms else cur)
            cur *= f_mul
        q, r = divmod(m_ms, b_ms)
        rat = q + 1 if (2 * r > b_ms or (2 * r == b_ms and (q & 1))) else q
        sorted_errs = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "transport": kind,
            "cap_ratio": rat,
            "schedule_ms": steps,
            "findings": sorted_errs,
            "backoff_ok": not sorted_errs,
        }

    def fn_check_tm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c_s = u.str_id(d["v3_classes"], 220)
        t_s = u.str_id(d["theme_colors"], 160)
        if c_s is None or t_s is None:
            return u.inv(tid, "bad_input")
        lut = (
            ("shadow", "shadow-sm"),
            ("shadow-sm", "shadow-xs"),
            ("rounded", "rounded-sm"),
            ("rounded-sm", "rounded-xs"),
            ("outline-none", "outline-hidden"),
            ("flex-shrink-0", "shrink-0"),
            ("flex-grow", "grow"),
            ("bg-opacity-50", "bg-black/50"),
        )
        lmap = dict(lut)
        toks = [w for w in c_s.split(" ") if w]
        if not toks:
            return u.inv(tid, "bad_input")
        rws = sorted(w + "->" + lmap[w] for w in toks if w in lmap)
        tvs = []
        if t_s != "none":
            for item in t_s.split(","):
                it = item.strip()
                eq = it.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = it[:eq].strip(), it[eq + 1:].strip()
                if not k or len(v) != 7 or v[0] != "#":
                    return u.inv(tid, "bad_input")
                tvs.append("--color-" + k + "=" + v.lower())
        tvs.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "class_count": len(toks),
            "rewrite_count": len(rws),
            "rewrites": rws,
            "theme_vars": tvs,
            "v4_ready": not rws,
        }

    def fn_check_fp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["font_faces"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        n = 0
        nw = []
        tags = []
        for item in txt.split("|"):
            cols = [x.strip() for x in item.strip().split(";")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            fm, w, ur, cr = cols[0], cols[1], cols[2], cols[3]
            if (not fm or not u.digits(w) or ur[:1] != "/"
                    or ur.startswith("//") or cr not in ("0", "1")
                    or any(ch in "'\"<>&\\" or ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7f for ch in ur)):
                return u.inv(tid, "bad_input")
            n += 1
            if ur.lower()[-6:] != ".woff2":
                nw.append(ur)
            elif cr == "1":
                tags.append("<link rel='preload' as='font' type='font/woff2' href='" + ur + "' crossorigin>")
        if n == 0:
            return u.inv(tid, "bad_input")
        nw.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "face_count": n,
            "preload_count": len(tags),
            "non_woff2": nw,
            "preload_tags": tags,
            "preload_ok": len(tags) < 4 and not nw,
        }

    CHECK_FNS = {
        "sw-ui-web-storage-safety-audit": fn_check_ws,
        "sw-ui-webcomponent-slot-part-lint": fn_check_wc,
        "sw-ui-ws-reconnect-backoff-lint": fn_check_wb,
        "tailwind-v3-to-v4-migrate": fn_check_tm,
        "web-font-preload-plan": fn_check_fp,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "sec_13": "ops-web-sec-13f-holdings-tieout",
        "rfc_91": "ops-web-security-txt-rfc9116-qa",
        "rdp_ex": "ops-web-whois-rdap-expiry-ics",
        "wik_ib": "ops-web-wikipedia-infobox-json",
        "abs_cd": "paper-abstract-card",
    }

    def fn_check_s3(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r_k = u.int_in(d["reported_kusd"], 1, 500000000)
        txt = u.str_id(d["holdings"], 220)
        if r_k is None or txt is None:
            return u.inv(tid, "bad_input")
        alpha = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ*@#"
        bads = []
        sh_sum = 0
        vk_sum = 0
        cnt = 0
        for item in txt.split("|"):
            cols = [x.strip() for x in item.strip().split(",")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            code = cols[0].upper()
            if not code or not (u.digits(cols[1]) and u.digits(cols[2])):
                return u.inv(tid, "bad_input")
            cnt += 1
            sh_sum += int(cols[1])
            vk_sum += int(cols[2])
            ok = False
            if len(code) == 9 and "0" <= code[8] <= "9":
                acc = 0
                good_c = True
                for idx in range(8):
                    pos = alpha.find(code[idx])
                    if pos < 0:
                        good_c = False
                        break
                    w = pos * 2 if (idx % 2 == 1) else pos
                    acc += w // 10 + w % 10
                if good_c and ((10 - acc % 10) % 10 == int(code[8])):
                    ok = True
            if not ok:
                bads.append(code)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        bads.sort()
        delta = vk_sum - r_k
        return {
            "task_id": tid,
            "status": "valid",
            "row_count": cnt,
            "total_shares": sh_sum,
            "sum_kusd": vk_sum,
            "value_diff_kusd": delta,
            "bad_cusips": bads,
            "tie_ok": len(bads) == 0 and delta == 0,
        }

    def fn_check_r9(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["days_left"], 0, 2000)
        c = u.int_in(d["contacts"], 0, 50)
        p = u.int_in(d["pgp_cnt"], 0, 50)
        if any(x is None for x in (l, c, p)):
            return u.inv(tid, "bad_input")
        e_ok = (l > 0) and (l < 366)
        ok = False
        if e_ok and c > 0 and p > 0:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "exp_ok": e_ok,
            "rfc_pass": ok,
        }

    def fn_check_rx(tid, d, u):
        from datetime import timedelta
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        now_d = u.parse_date(d["today"])
        txt = u.str_id(d["records"], 220)
        if now_d is None or txt is None:
            return u.inv(tid, "bad_input")
        nd = []
        ul = []
        ex = []
        ev = []
        n = 0
        for item in txt.split("|"):
            p = [x.strip() for x in item.strip().split(";")]
            if len(p) != 4:
                return u.inv(tid, "bad_input")
            dm, dt_s, sec, status = p[0], p[1], p[2], p[3]
            dt = u.parse_date(dt_s)
            if not dm or "." not in dm or dt is None or sec not in ("signed", "unsigned") or not status:
                return u.inv(tid, "bad_input")
            n += 1
            if sec == "unsigned":
                nd.append(dm)
            if "clientTransferProhibited" not in status:
                ul.append(dm)
            if (dt - now_d).days <= 30:
                ex.append(dm)
            t30 = (dt - timedelta(days=30)).strftime("%Y%m%d")
            ev.append("VEVENT/" + dm + "/" + t30)
        if n == 0:
            return u.inv(tid, "bad_input")
        nd.sort()
        ul.sort()
        ex.sort()
        ev.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "domain_count": n,
            "no_dnssec": nd,
            "unlocked_domains": ul,
            "expiring_30d": ex,
            "ics_reminders": ev,
            "all_hardened": len(nd) + len(ul) + len(ex) == 0,
        }

    def fn_check_wi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        wiki = d["wikitext"]
        if type(wiki) is not str or not (1 <= len(wiki) <= 1600):
            return u.inv(tid, "bad_input")
        for ch in wiki:
            oc = ord(ch)
            if oc == 127 or (oc < 32 and ch not in ("\n", "\r")):
                return u.inv(tid, "bad_input")
        txt = wiki.replace("\r\n", "\n")
        if "\r" in txt:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.strip().split("\n") if x.strip()]
        if len(rows) < 3 or not rows[0].startswith("{{Infobox ") or rows[-1] != "}}":
            return u.inv(tid, "bad_input")
        t_name = rows[0][len("{{Infobox "):].strip().lower()
        if not (1 <= len(t_name) <= 40) or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "_- ") for c in t_name):
            return u.inv(tid, "bad_input")
        mid_rows = rows[1:-1]
        if len(mid_rows) > 20:
            return u.inv(tid, "bad_input")

        def ok_url(tok):
            if not (tok.startswith("https://") or tok.startswith("http://")) or any(c.isspace() for c in tok):
                return False
            after = tok.split("://", 1)[1]
            dom = after.split("/", 1)[0]
            return bool(dom) and "." in dom

        def strip_wikilinks(val):
            buf = []
            idx = 0
            n = len(val)
            while idx < n:
                if val[idx:idx + 2] == "[[":
                    close = val.find("]]", idx + 2)
                    if close == -1:
                        return None
                    seg = val[idx + 2:close]
                    bar = seg.find("|")
                    buf.append(seg[bar + 1:].strip() if bar != -1 else seg.strip())
                    idx = close + 2
                else:
                    buf.append(val[idx])
                    idx += 1
            return "".join(buf)

        def parse_typed(val):
            if val == "true":
                return True
            if val == "false":
                return False
            no_c = val.replace(",", "")
            neg = no_c.startswith("-")
            digs = no_c[1:] if neg else no_c
            if digs and u.digits(digs) and len(digs) <= 12:
                num = -int(digs) if neg else int(digs)
                if -10**12 <= num <= 10**12:
                    return num
            return val

        out_map = {}
        cite_urls = set()
        errs = set()
        cited_n = 0
        for row in mid_rows:
            if not row.startswith("|") or "=" not in row:
                return u.inv(tid, "bad_input")
            eq = row.find("=", 1)
            k_s = row[1:eq].strip().lower()
            v_s = row[eq + 1:].strip()
            if not (1 <= len(k_s) <= 40) or k_s in out_map or not v_s:
                return u.inv(tid, "bad_input")
            if any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "_") for c in k_s):
                return u.inv(tid, "bad_input")
            kept = []
            pos = 0
            got_cite = False
            while pos < len(v_s):
                st = v_s.find("<ref>", pos)
                if st == -1:
                    if "</ref>" in v_s[pos:]:
                        return u.inv(tid, "bad_input")
                    kept.append(v_s[pos:])
                    break
                kept.append(v_s[pos:st])
                en = v_s.find("</ref>", st + 5)
                if en == -1:
                    return u.inv(tid, "bad_input")
                ref_in = v_s[st + 5:en].strip()
                if "<ref>" in ref_in:
                    return u.inv(tid, "bad_input")
                has_u = False
                for w in ref_in.split():
                    tw = w.strip("[]().,;")
                    if ok_url(tw):
                        has_u = True
                        got_cite = True
                        cite_urls.add(tw)
                        if tw.startswith("http://"):
                            errs.add("insecure_citation_url")
                if not has_u:
                    errs.add("uncited_ref_text")
                pos = en + 6
            if got_cite:
                cited_n += 1
            plain = strip_wikilinks("".join(kept).strip())
            if plain is None or not plain.strip():
                return u.inv(tid, "bad_input")
            typed_v = parse_typed(plain.strip())
            out_map[k_s] = typed_v
            if k_s in ("website", "url") and type(typed_v) is str and typed_v.startswith("http://"):
                errs.add("insecure_website_url")
        if cited_n == 0:
            errs.add("no_citations")
        sorted_errs = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "template": t_name,
            "field_count": len(out_map),
            "cited_count": cited_n,
            "fields": out_map,
            "citations": sorted(cite_urls),
            "findings": sorted_errs,
            "parity_ok": not sorted_errs and cited_n >= 1,
        }

    def fn_check_ac(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["words_n"], 20, 2000)
        c = u.int_in(d["claims_n"], 0, 50)
        m = u.int_in(d["meth_n"], 0, 50)
        if any(x is None for x in (w, c, m)):
            return u.inv(tid, "bad_input")
        ok = False
        if c > 0 and m > 0:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "concise": not (w > 300),
            "card_ok": ok,
        }

    CHECK_FNS = {
        "ops-web-sec-13f-holdings-tieout": fn_check_s3,
        "ops-web-security-txt-rfc9116-qa": fn_check_r9,
        "ops-web-whois-rdap-expiry-ics": fn_check_rx,
        "ops-web-wikipedia-infobox-json": fn_check_wi,
        "paper-abstract-card": fn_check_ac,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Hotel folio text + GSA per-diem caps to reimbursable vs personal split": "hotel-folio-perdiem-audit",
  "SEC Form 13F-HR XML infotable to CUSIP check, shares & $1000 value tie": "ops-web-sec-13f-holdings-tieout",
  "Domain security.txt file to RFC 9116 Expires, Contact & PGP lint": "ops-web-security-txt-rfc9116-qa",
  "Domain RDAP/WHOIS JSON records to DNSSEC, lock & T-30d expiry .ics": "ops-web-whois-rdap-expiry-ics",
  "MediaWiki Infobox wikitext dump to typed JSON with citation URL parity": "ops-web-wikipedia-infobox-json",
  "arXiv abstract to structured claim/method card": "paper-abstract-card",
  "Passport entry/exit date log to exact Schengen 90/180-day stay counter": "schengen-90-180-calc",
  "Flight arrival times + shuttle seat capacity to minimal-wait dispatch table": "shuttle-bus-dispatch-plan",
  "External <script>/<link> CDN tags to missing integrity & crossorigin audit": "sw-ui-third-party-script-sri-audit",
  "Tooltip trigger markup + CSS to keyboard focus & Esc-dismiss audit": "sw-ui-tooltip-hover-focus-a11y",
  "HTML <meta name=viewport> tags to pinch-zoom accessibility audit": "sw-ui-viewport-zoom-blocker",
  "Vue 3 <script setup> / Svelte components to prop-destructured reactivity bug": "sw-ui-vue-svelte-reactivity-lint",
  "Interactive control bounding-box JSON to WCAG 2.5.8 24px/44px audit": "sw-ui-wcag-target-size-check",
  "PWA manifest.webmanifest shortcuts & screenshots to W3C spec audit": "sw-ui-web-manifest-extended-qa",
  "Browser localStorage/sessionStorage AST calls to token & quota lint": "sw-ui-web-storage-safety-audit",
  "Web Component class AST + shadow template to tag, slot & ::part audit": "sw-ui-webcomponent-slot-part-lint",
  "Browser WebSocket/EventSource client code to reconnect jitter & close audit": "sw-ui-ws-reconnect-backoff-lint",
  "Tailwind v3 config & classes to v4 CSS @theme & utility diff": "tailwind-v3-to-v4-migrate",
  "Hotel Banquet Event Order (BEO) text to service-charge, tax & F&B min tie": "venue-banquet-beo-audit",
  "CSS @font-face declarations to minimal critical WOFF2 preload tags": "web-font-preload-plan"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
