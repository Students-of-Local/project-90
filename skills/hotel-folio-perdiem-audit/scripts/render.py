#!/usr/bin/env python3
"""Deterministic renderer for hotel-folio-perdiem-audit."""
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

    def fn_render_hp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ng = u.int_in(d["nights_n"], 1, 90)
        rt = u.int_in(d["rate_usd"], 20, 5000)
        cp = u.int_in(d["cap_usd"], 20, 2000)
        if None in (ng, rt, cp):
            return u.inv(tid, "bad_input")
        rm = ng * (rt if rt <= cp else cp)
        ps = ng * (rt - cp if rt > cp else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "reimb_usd": rm,
            "pers_usd": ps,
            "within_cap": rt <= cp,
        }

    def fn_render_sg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        du = u.int_in(d["days_used"], 0, 180)
        td = u.int_in(d["trip_days"], 1, 180)
        pe = u.int_in(d["prior_exp"], 0, 180)
        if None in (du, td, pe) or pe > du:
            return u.inv(tid, "bad_input")
        nt = du - pe + td
        return {
            "task_id": tid,
            "status": "valid",
            "net_days": nt,
            "rem_days": 90 - nt,
            "compliant": nt <= 90,
        }

    def fn_render_sd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        px = u.int_in(d["pax_n"], 1, 5000)
        bs = u.int_in(d["bus_seats"], 4, 120)
        wm = u.int_in(d["wait_min"], 0, 180)
        if None in (px, bs, wm):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "buses_need": (px + bs - 1) // bs,
            "low_wait": wm <= 15,
        }

    def fn_render_ba(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fb = u.int_in(d["fb_usd"], 100, 5000000)
        sb = u.int_in(d["svc_bps"], 0, 5000)
        mn = u.int_in(d["min_usd"], 0, 5000000)
        if None in (fb, sb, mn):
            return u.inv(tid, "bad_input")
        sv = u.div_he(fb * sb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "svc_usd": sv,
            "sub_usd": fb + sv,
            "meets_min": fb >= mn,
        }

    def fn_render_sr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["tags"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        insecure = []
        no_sri = []
        no_cors = []
        seen = set()
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            kind, url, integ, cors = cols
            if kind not in ("script", "link"):
                return u.inv(tid, "bad_input")
            if not (url.startswith("https://") or url.startswith("http://")) or " " in url or len(url) < 12:
                return u.inv(tid, "bad_input")
            if not integ or not cors or url in seen:
                return u.inv(tid, "bad_input")
            if cors not in ("none", "anonymous", "use-credentials"):
                return u.inv(tid, "bad_input")
            seen.add(url)
            cnt += 1
            if url.startswith("http://"):
                insecure.append(url)
            sri_good = False
            for pref in ("sha256-", "sha384-", "sha512-"):
                if integ.startswith(pref):
                    dig = integ[len(pref):]
                    if len(dig) >= 16 and all(ch.isalnum() or ch in "+/=-_" for ch in dig):
                        sri_good = True
                    break
            if not sri_good:
                no_sri.append(url)
            if cors == "none":
                no_cors.append(url)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        insecure.sort()
        no_sri.sort()
        no_cors.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "tag_count": cnt,
            "insecure_urls": insecure,
            "missing_sri": no_sri,
            "missing_cors": no_cors,
            "cdn_safe": (not insecure) and (not no_sri) and (not no_cors),
        }

    RENDER_FNS = {
        "hotel-folio-perdiem-audit": fn_render_hp,
        "schengen-90-180-calc": fn_render_sg,
        "shuttle-bus-dispatch-plan": fn_render_sd,
        "venue-banquet-beo-audit": fn_render_ba,
        "sw-ui-third-party-script-sri-audit": fn_render_sr,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "tip_a1": "sw-ui-tooltip-hover-focus-a11y",
        "vp_zm": "sw-ui-viewport-zoom-blocker",
        "vue_rx": "sw-ui-vue-svelte-reactivity-lint",
        "tgt_sz": "sw-ui-wcag-target-size-check",
        "pwa_mn": "sw-ui-web-manifest-extended-qa",
    }

    def fn_render_ta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mk = u.str_id(d["markup"], 220)
        cs = u.str_id(d["css_rules"], 180)
        if mk is None or cs is None:
            return u.inv(tid, "bad_input")

        def attr(tag, name):
            tok = name + "='"
            i = tag.find(tok)
            if i == -1:
                return None
            j = tag.find("'", i + len(tok))
            return tag[i + len(tok):j] if j != -1 else None

        triggers = {}
        tooltips = set()
        for seg in mk.split("|"):
            s = seg.strip()
            if not s.startswith("<") or not s.endswith(">"):
                return u.inv(tid, "bad_input")
            if attr(s, "role") == "tooltip":
                tid_a = attr(s, "id")
                if not tid_a:
                    return u.inv(tid, "bad_input")
                tooltips.add(tid_a)
            else:
                bid = attr(s, "id")
                if not bid:
                    return u.inv(tid, "bad_input")
                triggers[bid] = (attr(s, "aria-describedby") or "", attr(s, "data-esc") == "1")
        if not triggers:
            return u.inv(tid, "bad_input")
        miss_link = sorted(b for b, (ref, _) in triggers.items() if ref not in tooltips)
        miss_esc = sorted(b for b, (_, esc) in triggers.items() if not esc)
        has_hover = ":hover" in cs
        has_focus = ":focus" in cs
        return {
            "task_id": tid,
            "status": "valid",
            "trigger_count": len(triggers),
            "missing_link_ids": miss_link,
            "missing_esc_ids": miss_esc,
            "has_focus_css": has_hover and has_focus,
            "all_a11y": (not miss_link) and (not miss_esc) and has_hover and has_focus,
        }

    def fn_render_vz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["meta_tags"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        pages = set()
        blocked = []
        for seg in raw.split("|"):
            s = seg.strip()
            if not s or "@" not in s:
                return u.inv(tid, "bad_input")
            pg, tag = s.split("@", 1)
            pg, tag = pg.strip(), tag.strip()
            if not pg or pg in pages or not tag.startswith("<meta ") or "viewport" not in tag:
                return u.inv(tid, "bad_input")
            i = tag.find("content='")
            if i == -1:
                return u.inv(tid, "bad_input")
            j = tag.find("'", i + 9)
            if j == -1:
                return u.inv(tid, "bad_input")
            content = tag[i + 9:j].strip().lower()
            pages.add(pg)
            is_blk = False
            for kv in content.split(","):
                p = kv.strip()
                if "=" not in p:
                    continue
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if k == "user-scalable" and v in ("no", "0", "false"):
                    is_blk = True
                elif k == "maximum-scale":
                    lead = v.split(".", 1)[0]
                    if u.digits(lead) and int(lead) < 2:
                        is_blk = True
            if is_blk:
                blocked.append(pg)
        if not pages:
            return u.inv(tid, "bad_input")
        blocked.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "page_count": len(pages),
            "blocked_pages": blocked,
            "clean_pages": len(pages) - len(blocked),
            "zoom_ok": len(blocked) == 0,
        }

    def fn_render_vr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["components"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        seen = set()
        destr = []
        mut = []
        untr = []
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            name, fw, code = cols
            if not name or name in seen or fw not in ("vue", "svelte") or not code:
                return u.inv(tid, "bad_input")
            if not all(ch.isalnum() or ch in "_-" for ch in name):
                return u.inv(tid, "bad_input")
            seen.add(name)
            cnt += 1
            if fw == "vue" and "const {" in code and "defineProps(" in code:
                destr.append(name)
            has_mut = False
            idx = 0
            while True:
                pos = code.find("props.", idx)
                if pos == -1:
                    break
                rest = code[pos + 6:]
                eq = rest.find("=")
                if eq > 0:
                    lhs = rest[:eq].strip()
                    nxt = rest[eq + 1:eq + 2]
                    prev = rest[eq - 1:eq]
                    if lhs and all(ch.isalnum() or ch in "_." for ch in lhs) and nxt != "=" and prev not in ("!", "<", ">", "="):
                        has_mut = True
                        break
                idx = pos + 6
            if has_mut:
                mut.append(name)
            if fw == "svelte" and ".push(" in code and "=" not in code:
                untr.append(name)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        destr.sort()
        mut.sort()
        untr.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "component_count": cnt,
            "destructured_props": destr,
            "mutated_props": mut,
            "untracked_push": untr,
            "rx_clean": (not destr) and (not mut) and (not untr),
        }

    def fn_render_ts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["controls"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        seen = set()
        fail_aa = []
        fail_aaa = []
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            cid, ws, hs, inl = cols
            if not cid or cid in seen or not all(ch.isalnum() or ch in "_-" for ch in cid):
                return u.inv(tid, "bad_input")
            if inl not in ("0", "1"):
                return u.inv(tid, "bad_input")
            w = u.csv_int(ws, 1, 2000)
            h = u.csv_int(hs, 1, 2000)
            if w is None or h is None:
                return u.inv(tid, "bad_input")
            seen.add(cid)
            cnt += 1
            if inl == "0":
                if w < 24 or h < 24:
                    fail_aa.append(cid)
                if w < 44 or h < 44:
                    fail_aaa.append(cid)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        fail_aa.sort()
        fail_aaa.sort()
        pass_aa = cnt - len(fail_aa)
        return {
            "task_id": tid,
            "status": "valid",
            "control_count": cnt,
            "fail_aa": fail_aa,
            "fail_aaa": fail_aaa,
            "aa_bps": u.div_he(pass_aa * 10000, cnt),
            "wcag_aa": len(fail_aa) == 0,
        }

    def fn_render_pm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mf = d["manifest"]
        if type(mf) is not dict or not mf or len(mf) > 20:
            return u.inv(tid, "bad_input")
        if any(u.str_id(k, 48) is None for k in mf):
            return u.inv(tid, "bad_input")

        def parse_dims(s, lo, hi):
            if type(s) is not str or "x" not in s.lower():
                return None
            parts = s.lower().split("x")
            if len(parts) != 2:
                return None
            w = u.csv_int(parts[0], lo, hi)
            h = u.csv_int(parts[1], lo, hi)
            return (w, h) if (w is not None and h is not None) else None

        def safe_str(v, cap=120):
            if type(v) is not str or len(v) > cap:
                return None
            if any(ord(c) < 32 or ord(c) == 127 for c in v):
                return None
            return v

        findings = set()
        if "name" in mf:
            nm = safe_str(mf["name"], 80)
            if nm is None:
                return u.inv(tid, "bad_input")
            if not nm.strip():
                findings.add("missing_name")
        else:
            findings.add("missing_name")

        if "short_name" in mf:
            sn = safe_str(mf["short_name"], 40)
            if sn is None:
                return u.inv(tid, "bad_input")
            if not sn.strip():
                findings.add("missing_short_name")
            elif len(sn.strip()) > 12:
                findings.add("long_short_name")
        else:
            findings.add("missing_short_name")

        if "start_url" in mf:
            su = safe_str(mf["start_url"], 160)
            if su is None:
                return u.inv(tid, "bad_input")
            su_s = su.strip()
            if not (su_s.startswith("/") or su_s.startswith("https://")):
                findings.add("invalid_start_url")
        else:
            findings.add("invalid_start_url")

        valid_disp = {"standalone", "fullscreen", "minimal-ui", "browser"}
        if "display" in mf:
            dp = safe_str(mf["display"], 32)
            if dp is None:
                return u.inv(tid, "bad_input")
            if dp not in valid_disp:
                findings.add("invalid_display")
            elif dp == "browser":
                findings.add("display_not_installable")
        else:
            findings.add("invalid_display")

        icons = mf.get("icons", [])
        if type(icons) is not list or len(icons) > 12:
            return u.inv(tid, "bad_input")
        has_192 = False
        has_512 = False
        for ic in icons:
            if type(ic) is not dict:
                return u.inv(tid, "bad_input")
            src = safe_str(ic.get("src"), 160)
            typ = safe_str(ic.get("type"), 64)
            dims = parse_dims(ic.get("sizes"), 16, 2048)
            if not src or not typ or dims is None:
                return u.inv(tid, "bad_input")
            if dims == (192, 192):
                has_192 = True
            if dims == (512, 512):
                has_512 = True
            if "purpose" in ic:
                purp = safe_str(ic["purpose"], 40)
                if purp is None:
                    return u.inv(tid, "bad_input")
                ptoks = set(purp.lower().split())
                if "any" in ptoks and "maskable" in ptoks:
                    findings.add("combined_maskable_purpose")
        if not has_192:
            findings.add("missing_192_icon")
        if not has_512:
            findings.add("missing_512_icon")

        shots = mf.get("screenshots", [])
        if type(shots) is not list or len(shots) > 12:
            return u.inv(tid, "bad_input")
        ff_seen = set()
        for sh in shots:
            if type(sh) is not dict:
                return u.inv(tid, "bad_input")
            src = safe_str(sh.get("src"), 160)
            typ = safe_str(sh.get("type"), 64)
            ff = safe_str(sh.get("form_factor"), 16)
            dims = parse_dims(sh.get("sizes"), 100, 4096)
            if not src or not typ or dims is None or ff not in ("wide", "narrow"):
                return u.inv(tid, "bad_input")
            ff_seen.add(ff)
        if not shots:
            findings.add("missing_screenshots")
        else:
            if "wide" not in ff_seen:
                findings.add("missing_wide_screenshot")
            if "narrow" not in ff_seen:
                findings.add("missing_narrow_screenshot")

        shorts = mf.get("shortcuts", [])
        if type(shorts) is not list or len(shorts) > 10:
            return u.inv(tid, "bad_input")
        sh_names = set()
        for sc in shorts:
            if type(sc) is not dict:
                return u.inv(tid, "bad_input")
            snm = safe_str(sc.get("name"), 64)
            surl = safe_str(sc.get("url"), 160)
            if not snm or not snm.strip() or not surl or not surl.strip():
                return u.inv(tid, "bad_input")
            low_n = snm.strip().lower()
            if low_n in sh_names:
                findings.add("duplicate_shortcut")
            sh_names.add(low_n)
            if not surl.strip().startswith("/"):
                findings.add("invalid_shortcut_url")

        flist = sorted(findings)
        return {
            "task_id": tid,
            "status": "valid",
            "icon_count": len(icons),
            "screenshot_count": len(shots),
            "shortcut_count": len(shorts),
            "has_192_icon": has_192,
            "has_512_icon": has_512,
            "findings": flist,
            "install_ok": len(flist) == 0,
        }

    RENDER_FNS = {
        "sw-ui-tooltip-hover-focus-a11y": fn_render_ta,
        "sw-ui-viewport-zoom-blocker": fn_render_vz,
        "sw-ui-vue-svelte-reactivity-lint": fn_render_vr,
        "sw-ui-wcag-target-size-check": fn_render_ts,
        "sw-ui-web-manifest-extended-qa": fn_render_pm,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "wst_sf": "sw-ui-web-storage-safety-audit",
        "wcm_sl": "sw-ui-webcomponent-slot-part-lint",
        "ws_bck": "sw-ui-ws-reconnect-backoff-lint",
        "tw_mig": "tailwind-v3-to-v4-migrate",
        "fnt_pl": "web-font-preload-plan",
    }

    def fn_render_ws(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["js_src"], 220)
        kb = u.int_in(d["est_kb"], 0, 50000)
        if src is None or kb is None:
            return u.inv(tid, "bad_input")
        sens_words = ("token", "jwt", "secret", "password", "api_key", "session_id")
        calls = 0
        sens = set()
        for seg in src.split("|"):
            s = seg.strip()
            if not s:
                continue
            if not (s.startswith("localStorage.setItem('") or s.startswith("sessionStorage.setItem('")):
                return u.inv(tid, "bad_input")
            i = s.find("('") + 2
            j = s.find("'", i)
            if j <= i:
                return u.inv(tid, "bad_input")
            key = s[i:j].strip()
            if not key:
                return u.inv(tid, "bad_input")
            calls += 1
            kl = key.lower()
            if any(w in kl for w in sens_words):
                sens.add(key)
        if calls == 0:
            return u.inv(tid, "bad_input")
        slist = sorted(sens)
        qk = kb <= 5120
        return {
            "task_id": tid,
            "status": "valid",
            "call_count": calls,
            "sensitive_keys": slist,
            "quota_ok": qk,
            "storage_safe": (not slist) and qk,
        }

    def fn_render_wc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["wc_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        tag = ""
        slots = {}
        parts = set()
        css_parts = set()
        for seg in raw.split("|"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if not v:
                return u.inv(tid, "bad_input")
            if k == "define":
                tag = v
            elif k == "slot":
                slots[v] = slots.get(v, 0) + 1
            elif k == "part":
                parts.add(v)
            elif k == "css_part":
                css_parts.add(v)
            else:
                return u.inv(tid, "bad_input")
        if not tag:
            return u.inv(tid, "bad_input")
        valid_tag = ("-" in tag) and tag == tag.lower() and tag[0].isalpha() and not tag.endswith("-")
        dup_slots = sorted(k for k, c in slots.items() if c > 1)
        unk_parts = sorted(p for p in css_parts if p not in parts)
        return {
            "task_id": tid,
            "status": "valid",
            "tag_name": tag,
            "valid_tag": valid_tag,
            "dup_slots": dup_slots,
            "unknown_parts": unk_parts,
            "wc_clean": valid_tag and (not dup_slots) and (not unk_parts),
        }

    def fn_render_wb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["client_code"]
        if type(raw) is not str or not (1 <= len(raw) <= 600):
            return u.inv(tid, "bad_input")
        if any((ord(c) < 32 and c not in ("\n", "\r")) or ord(c) >= 127 for c in raw):
            return u.inv(tid, "bad_input")
        norm = raw.replace("\r\n", "\n")
        if "\r" in norm:
            return u.inv(tid, "bad_input")
        stmts = []
        for ln in norm.split("\n"):
            for seg in ln.split(";"):
                s = seg.strip()
                if s:
                    stmts.append(s)
        if not (1 <= len(stmts) <= 20):
            return u.inv(tid, "bad_input")

        transport = None
        url = None
        params = {}
        allowed_keys = {"baseMs", "maxMs", "factor", "jitterPct", "maxRetries", "stopCodes"}

        def strip_decl(s):
            for pref in ("const ", "let ", "var "):
                if s.startswith(pref):
                    return s[len(pref):].strip()
            return s

        for st in stmts:
            body = strip_decl(st)
            if "=" not in body:
                rhs = body
                lhs = ""
            else:
                lhs, rhs = body.split("=", 1)
                lhs, rhs = lhs.strip(), rhs.strip()
            if rhs.startswith("new WebSocket(") or rhs.startswith("new EventSource("):
                if transport is not None or not rhs.endswith(")"):
                    return u.inv(tid, "bad_input")
                if rhs.startswith("new WebSocket("):
                    transport = "websocket"
                    inner = rhs[len("new WebSocket("):-1].strip()
                else:
                    transport = "eventsource"
                    inner = rhs[len("new EventSource("):-1].strip()
                if len(inner) < 4 or inner[0] not in ('"', "'") or inner[-1] != inner[0]:
                    return u.inv(tid, "bad_input")
                url = inner[1:-1]
                if not url or any(c.isspace() for c in url):
                    return u.inv(tid, "bad_input")
                if transport == "websocket" and not (url.startswith("ws://") or url.startswith("wss://")):
                    return u.inv(tid, "bad_input")
                if transport == "eventsource" and not (url.startswith("http://") or url.startswith("https://")):
                    return u.inv(tid, "bad_input")
                continue
            if lhs not in allowed_keys or lhs in params:
                return u.inv(tid, "bad_input")
            if lhs == "stopCodes":
                if not (rhs.startswith("[") and rhs.endswith("]")):
                    return u.inv(tid, "bad_input")
                inside = rhs[1:-1].strip()
                codes = []
                if inside:
                    for tok in inside.split(","):
                        cv = u.csv_int(tok.strip(), 1000, 4999)
                        if cv is None:
                            return u.inv(tid, "bad_input")
                        codes.append(cv)
                params[lhs] = codes
            elif lhs == "baseMs":
                v = u.csv_int(rhs, 10, 60000)
                if v is None:
                    return u.inv(tid, "bad_input")
                params[lhs] = v
            elif lhs == "maxMs":
                v = u.csv_int(rhs, 10, 600000)
                if v is None:
                    return u.inv(tid, "bad_input")
                params[lhs] = v
            elif lhs == "factor":
                v = u.csv_int(rhs, 1, 10)
                if v is None:
                    return u.inv(tid, "bad_input")
                params[lhs] = v
            elif lhs == "jitterPct":
                v = u.csv_int(rhs, 0, 100)
                if v is None:
                    return u.inv(tid, "bad_input")
                params[lhs] = v
            elif lhs == "maxRetries":
                v = u.csv_int(rhs, 0, 100)
                if v is None:
                    return u.inv(tid, "bad_input")
                params[lhs] = v

        if transport is None or not all(k in params for k in ("baseMs", "maxMs", "jitterPct")):
            return u.inv(tid, "bad_input")
        bm = params["baseMs"]
        mm = params["maxMs"]
        jp = params["jitterPct"]
        fac = params.get("factor", 2)
        mr = params.get("maxRetries", 0)
        scodes = params.get("stopCodes", [])

        findings = set()
        if url.startswith("ws://") or url.startswith("http://"):
            findings.add("insecure_transport")
        if mm < bm:
            findings.add("max_below_base")
        elif mm < 4 * bm:
            findings.add("low_cap_ratio")
        if jp < 10:
            findings.add("low_jitter")
        if fac < 2:
            findings.add("no_exponential_backoff")
        if mr == 0:
            findings.add("unbounded_retries")
        if transport == "websocket" and 1000 not in scodes:
            findings.add("missing_normal_close_guard")

        sched = [min(mm, bm * (fac ** i)) for i in range(4)]
        flist = sorted(findings)
        return {
            "task_id": tid,
            "status": "valid",
            "transport": transport,
            "cap_ratio": u.div_he(mm, bm),
            "schedule_ms": sched,
            "findings": flist,
            "backoff_ok": len(flist) == 0,
        }

    def fn_render_tm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vc = u.str_id(d["v3_classes"], 220)
        tc = u.str_id(d["theme_colors"], 160)
        if vc is None or tc is None:
            return u.inv(tid, "bad_input")
        v4_map = {
            "shadow": "shadow-sm",
            "shadow-sm": "shadow-xs",
            "rounded": "rounded-sm",
            "rounded-sm": "rounded-xs",
            "outline-none": "outline-hidden",
            "flex-shrink-0": "shrink-0",
            "flex-grow": "grow",
            "bg-opacity-50": "bg-black/50",
        }
        cls = [c for c in vc.split() if c]
        if not cls:
            return u.inv(tid, "bad_input")
        rewrites = []
        for c in cls:
            if c in v4_map:
                rewrites.append(c + "->" + v4_map[c])
        tvars = []
        if tc != "none":
            for seg in tc.split(","):
                s = seg.strip()
                if not s or "=" not in s:
                    return u.inv(tid, "bad_input")
                k, v = s.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v.startswith("#") or len(v) != 7:
                    return u.inv(tid, "bad_input")
                tvars.append("--color-" + k + "=" + v.lower())
        rewrites.sort()
        tvars.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "class_count": len(cls),
            "rewrite_count": len(rewrites),
            "rewrites": rewrites,
            "theme_vars": tvars,
            "v4_ready": len(rewrites) == 0,
        }

    def fn_render_fp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["font_faces"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        faces = 0
        non_w2 = []
        preloads = []
        for seg in raw.split("|"):
            s = seg.strip()
            parts = [p.strip() for p in s.split(";")]
            if len(parts) != 4:
                return u.inv(tid, "bad_input")
            fam, wt, url, crit = parts
            if (not fam or not u.digits(wt) or not url.startswith("/")
                    or url.startswith("//") or crit not in ("0", "1")
                    or any(ch in "'\"<>&\\" or ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7f for ch in url)):
                return u.inv(tid, "bad_input")
            faces += 1
            is_w2 = url.lower().endswith(".woff2")
            if not is_w2:
                non_w2.append(url)
            elif crit == "1":
                preloads.append(f"<link rel='preload' as='font' type='font/woff2' href='{url}' crossorigin>")
        if faces == 0:
            return u.inv(tid, "bad_input")
        non_w2.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "face_count": faces,
            "preload_count": len(preloads),
            "non_woff2": non_w2,
            "preload_tags": preloads,
            "preload_ok": len(preloads) <= 3 and len(non_w2) == 0,
        }

    RENDER_FNS = {
        "sw-ui-web-storage-safety-audit": fn_render_ws,
        "sw-ui-webcomponent-slot-part-lint": fn_render_wc,
        "sw-ui-ws-reconnect-backoff-lint": fn_render_wb,
        "tailwind-v3-to-v4-migrate": fn_render_tm,
        "web-font-preload-plan": fn_render_fp,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "sec_13": "ops-web-sec-13f-holdings-tieout",
        "rfc_91": "ops-web-security-txt-rfc9116-qa",
        "rdp_ex": "ops-web-whois-rdap-expiry-ics",
        "wik_ib": "ops-web-wikipedia-infobox-json",
        "abs_cd": "paper-abstract-card",
    }

    def fn_render_s3(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rep = u.int_in(d["reported_kusd"], 1, 500000000)
        raw = u.str_id(d["holdings"], 220)
        if rep is None or raw is None:
            return u.inv(tid, "bad_input")

        def cusip_ok(c):
            if len(c) != 9 or not ("0" <= c[8] <= "9"):
                return False
            s = 0
            for i in range(8):
                ch = c[i]
                if "0" <= ch <= "9":
                    v = ord(ch) - 48
                elif "A" <= ch <= "Z":
                    v = ord(ch) - 55
                elif ch == "*":
                    v = 36
                elif ch == "@":
                    v = 37
                elif ch == "#":
                    v = 38
                else:
                    return False
                if i & 1:
                    v *= 2
                s += (v // 10) + (v % 10)
            return (10 - (s % 10)) % 10 == int(c[8])

        bad_cusips = []
        tot_shares = 0
        tot_kusd = 0
        rows = 0
        for seg in raw.split("|"):
            parts = [p.strip() for p in seg.strip().split(",")]
            if len(parts) != 3:
                return u.inv(tid, "bad_input")
            csp, sh_s, vk_s = parts[0].upper(), parts[1], parts[2]
            if not csp or not u.digits(sh_s) or not u.digits(vk_s):
                return u.inv(tid, "bad_input")
            rows += 1
            if not cusip_ok(csp):
                bad_cusips.append(csp)
            tot_shares += int(sh_s)
            tot_kusd += int(vk_s)
        if rows == 0:
            return u.inv(tid, "bad_input")
        bad_cusips.sort()
        diff = tot_kusd - rep
        return {
            "task_id": tid,
            "status": "valid",
            "row_count": rows,
            "total_shares": tot_shares,
            "sum_kusd": tot_kusd,
            "value_diff_kusd": diff,
            "bad_cusips": bad_cusips,
            "tie_ok": (not bad_cusips) and diff == 0,
        }

    def fn_render_r9(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dl = u.int_in(d["days_left"], 0, 2000)
        ct = u.int_in(d["contacts"], 0, 50)
        pg = u.int_in(d["pgp_cnt"], 0, 50)
        if None in (dl, ct, pg):
            return u.inv(tid, "bad_input")
        eo = 1 <= dl <= 365
        return {
            "task_id": tid,
            "status": "valid",
            "exp_ok": eo,
            "rfc_pass": eo and ct >= 1 and pg >= 1,
        }

    def fn_render_rx(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        td = u.parse_date(d["today"])
        raw = u.str_id(d["records"], 220)
        if td is None or raw is None:
            return u.inv(tid, "bad_input")
        no_dnssec = []
        unlocked = []
        exp_30d = []
        ics = []
        cnt = 0
        for seg in raw.split("|"):
            cols = [c.strip() for c in seg.strip().split(";")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            dom, exp_s, ds, st = cols
            exp_d = u.parse_date(exp_s)
            if not dom or "." not in dom or exp_d is None or ds not in ("signed", "unsigned") or not st:
                return u.inv(tid, "bad_input")
            cnt += 1
            if ds != "signed":
                no_dnssec.append(dom)
            if "clientTransferProhibited" not in st:
                unlocked.append(dom)
            days = (exp_d - td).days
            if days <= 30:
                exp_30d.append(dom)
            rem_d = (exp_d - timedelta(days=30)).isoformat().replace("-", "")
            ics.append(f"VEVENT/{dom}/{rem_d}")
        if cnt == 0:
            return u.inv(tid, "bad_input")
        no_dnssec.sort()
        unlocked.sort()
        exp_30d.sort()
        ics.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "domain_count": cnt,
            "no_dnssec": no_dnssec,
            "unlocked_domains": unlocked,
            "expiring_30d": exp_30d,
            "ics_reminders": ics,
            "all_hardened": (not no_dnssec) and (not unlocked) and (not exp_30d),
        }

    def fn_render_wi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["wikitext"]
        if type(raw) is not str or not (1 <= len(raw) <= 1600):
            return u.inv(tid, "bad_input")
        if any((ord(c) < 32 and c not in ("\n", "\r")) or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        norm = raw.replace("\r\n", "\n")
        if "\r" in norm:
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in norm.strip().split("\n") if ln.strip()]
        if len(lines) < 3 or not lines[0].startswith("{{Infobox ") or lines[-1] != "}}":
            return u.inv(tid, "bad_input")
        tpl = lines[0][len("{{Infobox "):].strip().lower()
        if not (1 <= len(tpl) <= 40) or not all(("a" <= c <= "z") or ("0" <= c <= "9") or c in "_- " for c in tpl):
            return u.inv(tid, "bad_input")
        body_lines = lines[1:-1]
        if len(body_lines) > 20:
            return u.inv(tid, "bad_input")

        def valid_url(tok):
            if not (tok.startswith("https://") or tok.startswith("http://")):
                return False
            rest = tok.split("://", 1)[1]
            host = rest.split("/", 1)[0]
            return bool(host) and "." in host and not any(c.isspace() for c in tok)

        def unwrap_links(s):
            out = []
            i = 0
            n = len(s)
            while i < n:
                if s[i:i + 2] == "[[":
                    end = s.find("]]", i + 2)
                    if end == -1:
                        return None
                    inner = s[i + 2:end]
                    if "|" in inner:
                        out.append(inner.split("|", 1)[1].strip())
                    else:
                        out.append(inner.strip())
                    i = end + 2
                else:
                    out.append(s[i])
                    i += 1
            return "".join(out)

        def infer_val(s):
            if s == "true":
                return True
            if s == "false":
                return False
            cleaned = s.replace(",", "")
            neg = cleaned.startswith("-")
            body = cleaned[1:] if neg else cleaned
            if body and u.digits(body) and len(body) <= 12:
                iv = -int(body) if neg else int(body)
                if -10**12 <= iv <= 10**12:
                    return iv
            return s

        fields = {}
        citations = set()
        findings = set()
        cited_cnt = 0
        for ln in body_lines:
            if not ln.startswith("|") or "=" not in ln:
                return u.inv(tid, "bad_input")
            k_raw, v_raw = ln[1:].split("=", 1)
            key = k_raw.strip().lower()
            val_s = v_raw.strip()
            if not (1 <= len(key) <= 40) or key in fields or not val_s:
                return u.inv(tid, "bad_input")
            if not all(("a" <= c <= "z") or ("0" <= c <= "9") or c == "_" for c in key):
                return u.inv(tid, "bad_input")
            # Extract <ref>...</ref> blocks
            clean_parts = []
            pos = 0
            field_cited = False
            while pos < len(val_s):
                rs = val_s.find("<ref>", pos)
                if rs == -1:
                    if "</ref>" in val_s[pos:]:
                        return u.inv(tid, "bad_input")
                    clean_parts.append(val_s[pos:])
                    break
                clean_parts.append(val_s[pos:rs])
                re_idx = val_s.find("</ref>", rs + 5)
                if re_idx == -1:
                    return u.inv(tid, "bad_input")
                rbody = val_s[rs + 5:re_idx].strip()
                if "<ref>" in rbody:
                    return u.inv(tid, "bad_input")
                found_url = False
                for tok in rbody.split():
                    t_clean = tok.strip("[]().,;")
                    if valid_url(t_clean):
                        found_url = True
                        field_cited = True
                        citations.add(t_clean)
                        if t_clean.startswith("http://"):
                            findings.add("insecure_citation_url")
                if not found_url:
                    findings.add("uncited_ref_text")
                pos = re_idx + 6
            if field_cited:
                cited_cnt += 1
            unwrapped = unwrap_links("".join(clean_parts).strip())
            if unwrapped is None or not unwrapped.strip():
                return u.inv(tid, "bad_input")
            typed = infer_val(unwrapped.strip())
            fields[key] = typed
            if key in ("website", "url") and type(typed) is str and typed.startswith("http://"):
                findings.add("insecure_website_url")
        if cited_cnt == 0:
            findings.add("no_citations")
        flist = sorted(findings)
        return {
            "task_id": tid,
            "status": "valid",
            "template": tpl,
            "field_count": len(fields),
            "cited_count": cited_cnt,
            "fields": fields,
            "citations": sorted(citations),
            "findings": flist,
            "parity_ok": len(flist) == 0 and cited_cnt >= 1,
        }

    def fn_render_ac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wd = u.int_in(d["words_n"], 20, 2000)
        cl = u.int_in(d["claims_n"], 0, 50)
        mt = u.int_in(d["meth_n"], 0, 50)
        if None in (wd, cl, mt):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "concise": wd <= 300,
            "card_ok": cl >= 1 and mt >= 1,
        }

    RENDER_FNS = {
        "ops-web-sec-13f-holdings-tieout": fn_render_s3,
        "ops-web-security-txt-rfc9116-qa": fn_render_r9,
        "ops-web-whois-rdap-expiry-ics": fn_render_rx,
        "ops-web-wikipedia-infobox-json": fn_render_wi,
        "paper-abstract-card": fn_render_ac,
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
