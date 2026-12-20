#!/usr/bin/env python3
"""Deterministic renderer for app-store-aso-lint."""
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
  "app-store-aso-lint": "app-store-aso-lint",
  "cac-ltv-payback-calc": "cac-ltv-payback-calc",
  "cx-ad-campaign-naming-lint": "cx-ad-campaign-naming-lint",
  "cx-agency-media-fee-invoice-tie": "cx-agency-media-fee-invoice-tie",
  "cx-canspam-footer-header-lint": "cx-canspam-footer-header-lint",
  "cx-creative-winrate-cost-calc": "cx-creative-winrate-cost-calc",
  "cx-email-ab-ztest-winner": "cx-email-ab-ztest-winner",
  "cx-email-cta-utm-200-audit": "cx-email-cta-utm-200-audit",
  "cx-email-drip-dag-validator": "cx-email-drip-dag-validator",
  "cx-email-html-inline-alt-lint": "cx-email-html-inline-alt-lint",
  "cx-pdf-xrobots-canonical-qa": "cx-pdf-xrobots-canonical-qa",
  "cx-podcast-adread-ts-attrib": "cx-podcast-adread-ts-attrib",
  "cx-ppc-matchtype-overlap-qa": "cx-ppc-matchtype-overlap-qa",
  "cx-pref-center-topic-sync": "cx-pref-center-topic-sync",
  "cx-press-release-ap-embargo": "cx-press-release-ap-embargo",
  "cx-product-rating-schema-qa": "cx-product-rating-schema-qa",
  "cx-pseo-thin-dup-shingle-qa": "cx-pseo-thin-dup-shingle-qa",
  "cx-push-payload-bytes-deeplink": "cx-push-payload-bytes-deeplink",
  "cx-referral-self-fraud-audit": "cx-referral-self-fraud-audit",
  "cx-robots-txt-precedence-qa": "cx-robots-txt-precedence-qa"
}
REQ_FIELDS = {
  "app-store-aso-lint": [
    "title_len",
    "sub_len",
    "kw_len"
  ],
  "cac-ltv-payback-calc": [
    "spend_usd",
    "new_cust",
    "arpu_usd",
    "gm_bps"
  ],
  "cx-ad-campaign-naming-lint": [
    "campaigns",
    "bad_delim",
    "bad_case"
  ],
  "cx-agency-media-fee-invoice-tie": [
    "retainer",
    "media_usd",
    "fee_bps",
    "billed_usd"
  ],
  "cx-canspam-footer-header-lint": [
    "mime_spec"
  ],
  "cx-creative-winrate-cost-calc": [
    "tests",
    "winners",
    "prod_usd",
    "rev_usd"
  ],
  "cx-email-ab-ztest-winner": [
    "sent_a",
    "click_a",
    "sent_b",
    "click_b"
  ],
  "cx-email-cta-utm-200-audit": [
    "cta_table"
  ],
  "cx-email-drip-dag-validator": [
    "steps",
    "reached",
    "cycles"
  ],
  "cx-email-html-inline-alt-lint": [
    "tpl_spec"
  ],
  "cx-pdf-xrobots-canonical-qa": [
    "pdfs",
    "xrob_ok",
    "canon_ok"
  ],
  "cx-podcast-adread-ts-attrib": [
    "bought_s",
    "read_s",
    "cta_hits"
  ],
  "cx-ppc-matchtype-overlap-qa": [
    "keywords",
    "dup_kws",
    "neg_gaps"
  ],
  "cx-pref-center-topic-sync": [
    "users",
    "drift_add",
    "drift_sub"
  ],
  "cx-press-release-ap-embargo": [
    "words",
    "quotes",
    "emb_hrs"
  ],
  "cx-product-rating-schema-qa": [
    "ld_count",
    "db_count",
    "ld_x100",
    "db_x100"
  ],
  "cx-pseo-thin-dup-shingle-qa": [
    "shared_5g",
    "union_5g",
    "word_cnt"
  ],
  "cx-push-payload-bytes-deeplink": [
    "pay_bytes",
    "links",
    "valid_dl"
  ],
  "cx-referral-self-fraud-audit": [
    "signups",
    "ip_hits",
    "card_hits",
    "alias_hits"
  ],
  "cx-robots-txt-precedence-qa": [
    "urls",
    "crit_ok",
    "priv_blk"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "app-store-aso-lint": [
    "kw_len",
    "sub_len",
    "title_len"
  ],
  "cac-ltv-payback-calc": [
    "arpu_usd",
    "gm_bps",
    "new_cust",
    "spend_usd"
  ],
  "cx-ad-campaign-naming-lint": [
    "bad_case",
    "bad_delim",
    "campaigns"
  ],
  "cx-agency-media-fee-invoice-tie": [
    "billed_usd",
    "fee_bps",
    "media_usd",
    "retainer"
  ],
  "cx-canspam-footer-header-lint": [
    "mime_spec"
  ],
  "cx-creative-winrate-cost-calc": [
    "prod_usd",
    "rev_usd",
    "tests",
    "winners"
  ],
  "cx-email-ab-ztest-winner": [
    "click_a",
    "click_b",
    "sent_a",
    "sent_b"
  ],
  "cx-email-cta-utm-200-audit": [
    "cta_table"
  ],
  "cx-email-drip-dag-validator": [
    "cycles",
    "reached",
    "steps"
  ],
  "cx-email-html-inline-alt-lint": [
    "tpl_spec"
  ],
  "cx-pdf-xrobots-canonical-qa": [
    "canon_ok",
    "pdfs",
    "xrob_ok"
  ],
  "cx-podcast-adread-ts-attrib": [
    "bought_s",
    "cta_hits",
    "read_s"
  ],
  "cx-ppc-matchtype-overlap-qa": [
    "dup_kws",
    "keywords",
    "neg_gaps"
  ],
  "cx-pref-center-topic-sync": [
    "drift_add",
    "drift_sub",
    "users"
  ],
  "cx-press-release-ap-embargo": [
    "emb_hrs",
    "quotes",
    "words"
  ],
  "cx-product-rating-schema-qa": [
    "db_count",
    "db_x100",
    "ld_count",
    "ld_x100"
  ],
  "cx-pseo-thin-dup-shingle-qa": [
    "shared_5g",
    "union_5g",
    "word_cnt"
  ],
  "cx-push-payload-bytes-deeplink": [
    "links",
    "pay_bytes",
    "valid_dl"
  ],
  "cx-referral-self-fraud-audit": [
    "alias_hits",
    "card_hits",
    "ip_hits",
    "signups"
  ],
  "cx-robots-txt-precedence-qa": [
    "crit_ok",
    "priv_blk",
    "urls"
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
        "aso_lint": "app-store-aso-lint",
        "cac_ltv": "cac-ltv-payback-calc",
        "ad_taxo": "cx-ad-campaign-naming-lint",
        "agency_fee": "cx-agency-media-fee-invoice-tie",
        "canspam_qa": "cx-canspam-footer-header-lint",
    }

    def fn_render_aso_lint(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        tl = u.int_in(d["title_len"], 1, 200)
        sl = u.int_in(d["sub_len"], 0, 200)
        kl = u.int_in(d["kw_len"], 0, 300)
        if None in (tl, sl, kl):
            return u.inv(tid, "bad_input")
        t_over = max(0, tl - 30)
        s_over = max(0, sl - 30)
        k_over = max(0, kl - 100)
        tot_over = t_over + s_over + k_over
        return {
            "task_id": tid,
            "status": "valid",
            "title_over": t_over,
            "subtitle_over": s_over,
            "keyword_over": k_over,
            "aso_pass": tot_over == 0,
        }

    def fn_render_cac_ltv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sp = u.int_in(d["spend_usd"], 100, 100000000)
        cu = u.int_in(d["new_cust"], 1, 1000000)
        ar = u.int_in(d["arpu_usd"], 1, 50000)
        gm = u.int_in(d["gm_bps"], 500, 10000)
        if None in (sp, cu, ar, gm):
            return u.inv(tid, "bad_input")
        cac = u.div_he(sp, cu)
        gm_mo = u.div_he(ar * gm, 10000)
        payback_mo = u.div_he(cac, gm_mo) if gm_mo > 0 else 0
        ltv_36 = gm_mo * 36
        return {
            "task_id": tid,
            "status": "valid",
            "cac_usd": cac,
            "gm_arpu_usd": gm_mo,
            "payback_months": payback_mo,
            "ltv_36m_usd": ltv_36,
            "healthy_ratio": ltv_36 >= cac * 3,
        }

    def fn_render_ad_taxo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        cp = u.int_in(d["campaigns"], 1, 50000)
        bd = u.int_in(d["bad_delim"], 0, 50000)
        bc = u.int_in(d["bad_case"], 0, 50000)
        if None in (cp, bd, bc) or bd > cp or bc > cp:
            return u.inv(tid, "bad_input")
        issues = bd + bc
        ok_n = max(0, cp - issues)
        pass_bps = u.div_he(ok_n * 10000, cp)
        return {
            "task_id": tid,
            "status": "valid",
            "naming_issues": issues,
            "pass_bps": pass_bps,
            "taxonomy_clean": issues == 0,
        }

    def fn_render_agency_fee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        rt = u.int_in(d["retainer"], 0, 500000)
        md = u.int_in(d["media_usd"], 1, 50000000)
        fb = u.int_in(d["fee_bps"], 0, 3000)
        bl = u.int_in(d["billed_usd"], 0, 60000000)
        if None in (rt, md, fb, bl):
            return u.inv(tid, "bad_input")
        pct_fee = u.div_he(md * fb, 10000)
        due = rt + pct_fee
        diff = bl - due
        return {
            "task_id": tid,
            "status": "valid",
            "expected_fee_usd": due,
            "variance_usd": diff,
            "invoice_ties": diff == 0,
        }

    def fn_render_canspam_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["mime_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in [p.strip() for p in s.split(";") if p.strip()]:
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            k, v = seg.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"list_unsub", "list_unsub_post", "dkim_aligned", "footer_addr", "footer_unsub_link"}:
            return u.inv(tid, "bad_input")
        dkim = u.csv_bool(kv["dkim_aligned"])
        ful = u.csv_bool(kv["footer_unsub_link"])
        if dkim is None or ful is None:
            return u.inv(tid, "bad_input")
        lu = kv["list_unsub"]
        has_https = False
        if lu != "none":
            uris = [x.strip() for x in lu.split(",") if x.strip()]
            if not uris:
                return u.inv(tid, "bad_input")
            for uri in uris:
                if any(c.isspace() for c in uri) or not (uri.startswith("https://") or uri.startswith("http://") or uri.startswith("mailto:")):
                    return u.inv(tid, "bad_input")
                if uri.startswith("https://"):
                    has_https = True
        lup = kv["list_unsub_post"]
        fa = kv["footer_addr"]
        fails = []
        if not has_https:
            fails.append("missing_https_unsub")
        if lup != "List-Unsubscribe=One-Click":
            fails.append("missing_oneclick_hdr")
        if not dkim:
            fails.append("dkim_unaligned")
        if fa.lower() in ("none", "-") or len(fa) < 8:
            fails.append("missing_footer_addr")
        if not ful:
            fails.append("missing_footer_unsub")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "failed_checks": fails,
            "fail_count": len(fails),
            "rfc8058_pass": len(fails) == 0,
        }

    RENDER_FNS = {
        "app-store-aso-lint": fn_render_aso_lint,
        "cac-ltv-payback-calc": fn_render_cac_ltv,
        "cx-ad-campaign-naming-lint": fn_render_ad_taxo,
        "cx-agency-media-fee-invoice-tie": fn_render_agency_fee,
        "cx-canspam-footer-header-lint": fn_render_canspam_qa,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "crea_roi": "cx-creative-winrate-cost-calc",
        "ab_ztest": "cx-email-ab-ztest-winner",
        "utm_200": "cx-email-cta-utm-200-audit",
        "drip_dag": "cx-email-drip-dag-validator",
        "email_alt": "cx-email-html-inline-alt-lint",
    }

    def fn_render_crea_roi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ts = u.int_in(d["tests"], 1, 5000)
        wn = u.int_in(d["winners"], 0, 5000)
        pr = u.int_in(d["prod_usd"], 1, 5000000)
        rv = u.int_in(d["rev_usd"], 0, 50000000)
        if None in (ts, wn, pr, rv) or wn > ts:
            return u.inv(tid, "bad_input")
        win_bps = u.div_he(wn * 10000, ts)
        net_usd = rv - pr
        roi_bps = u.div_he(net_usd * 10000, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "win_bps": win_bps,
            "net_usd": net_usd,
            "roi_bps": roi_bps,
            "profitable": net_usd > 0,
        }

    def fn_render_ab_ztest(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sa = u.int_in(d["sent_a"], 100, 10000000)
        ca = u.int_in(d["click_a"], 0, 10000000)
        sb = u.int_in(d["sent_b"], 100, 10000000)
        cb = u.int_in(d["click_b"], 0, 10000000)
        if None in (sa, ca, sb, cb) or ca > sa or cb > sb:
            return u.inv(tid, "bad_input")
        ctr_a = u.div_he(ca * 10000, sa)
        ctr_b = u.div_he(cb * 10000, sb)
        lift = ctr_b - ctr_a
        return {
            "task_id": tid,
            "status": "valid",
            "ctr_a_bps": ctr_a,
            "ctr_b_bps": ctr_b,
            "lift_bps": lift,
            "b_leads": ctr_b > ctr_a,
        }

    def fn_render_utm_200(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["cta_table"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in s.split(";") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        seen = set()
        broken = []
        miss_utm = []
        insecure = []
        for row in rows:
            cols = [c.strip() for c in row.split("|")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            cid, code_s, url = cols
            if not cid or len(cid) > 32 or cid in seen or not all(ch.isalnum() or ch in "_-" for ch in cid):
                return u.inv(tid, "bad_input")
            code = u.csv_int(code_s, 100, 599)
            if code is None or any(c.isspace() for c in url) or not (url.startswith("https://") or url.startswith("http://")):
                return u.inv(tid, "bad_input")
            seen.add(cid)
            if code != 200:
                broken.append(cid)
            if url.startswith("http://"):
                insecure.append(cid)
            q = url.split("?", 1)[1] if "?" in url else ""
            qkeys = {kv.split("=", 1)[0] for kv in q.split("&") if "=" in kv and kv.split("=", 1)[1]}
            if not {"utm_source", "utm_medium", "utm_campaign"}.issubset(qkeys):
                miss_utm.append(cid)
        broken.sort()
        miss_utm.sort()
        insecure.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "cta_count": len(rows),
            "broken_ctas": broken,
            "missing_utm_ctas": miss_utm,
            "insecure_ctas": insecure,
            "send_ready": len(broken) == 0 and len(miss_utm) == 0 and len(insecure) == 0,
        }

    def fn_render_drip_dag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        st = u.int_in(d["steps"], 1, 2000)
        rc = u.int_in(d["reached"], 0, 2000)
        cy = u.int_in(d["cycles"], 0, 2000)
        if None in (st, rc, cy) or rc > st:
            return u.inv(tid, "bad_input")
        orphans = st - rc
        reach_bps = u.div_he(rc * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "orphan_steps": orphans,
            "reach_bps": reach_bps,
            "dag_clean": orphans == 0 and cy == 0,
        }

    def fn_render_email_alt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = d["tpl_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        elems = [e.strip() for e in s.split(";") if e.strip()]
        if not elems:
            return u.inv(tid, "bad_input")
        max_w = 0
        seen_img = set()
        miss_alt = []
        has_bad_tag = False
        for el in elems:
            cols = [c.strip() for c in el.split("|")]
            if cols[0] == "table":
                if len(cols) != 2 or not cols[1].startswith("width="):
                    return u.inv(tid, "bad_input")
                w = u.csv_int(cols[1][6:].strip(), 100, 2000)
                if w is None:
                    return u.inv(tid, "bad_input")
                if w > max_w:
                    max_w = w
            elif cols[0] == "img":
                if len(cols) != 3 or not cols[2].startswith("alt="):
                    return u.inv(tid, "bad_input")
                iid = cols[1]
                if not iid or iid in seen_img or any(c.isspace() for c in iid):
                    return u.inv(tid, "bad_input")
                seen_img.add(iid)
                alt_v = cols[2][4:].strip()
                if not alt_v or alt_v == "-":
                    miss_alt.append(iid)
            elif cols[0] == "tag":
                if len(cols) != 2 or not cols[1] or any(c.isspace() for c in cols[1]):
                    return u.inv(tid, "bad_input")
                if cols[1].lower() in ("script", "iframe", "form"):
                    has_bad_tag = True
            else:
                return u.inv(tid, "bad_input")
        if max_w == 0:
            return u.inv(tid, "bad_input")
        fails = []
        if max_w > 600:
            fails.append("wide_table")
        if miss_alt:
            fails.append("missing_alt")
        if has_bad_tag:
            fails.append("disallowed_script")
        miss_alt.sort()
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "max_table_px": max_w,
            "missing_alt_imgs": miss_alt,
            "failed_checks": fails,
            "template_ok": len(fails) == 0,
        }

    RENDER_FNS = {
        "cx-creative-winrate-cost-calc": fn_render_crea_roi,
        "cx-email-ab-ztest-winner": fn_render_ab_ztest,
        "cx-email-cta-utm-200-audit": fn_render_utm_200,
        "cx-email-drip-dag-validator": fn_render_drip_dag,
        "cx-email-html-inline-alt-lint": fn_render_email_alt,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "pdf_xrob": "cx-pdf-xrobots-canonical-qa",
        "pod_adread": "cx-podcast-adread-ts-attrib",
        "ppc_ovlp": "cx-ppc-matchtype-overlap-qa",
        "pref_sync": "cx-pref-center-topic-sync",
        "pr_embargo": "cx-press-release-ap-embargo",
    }

    def fn_render_pdf_xrob(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pd = u.int_in(d["pdfs"], 1, 50000)
        xr = u.int_in(d["xrob_ok"], 0, 50000)
        cn = u.int_in(d["canon_ok"], 0, 50000)
        if None in (pd, xr, cn) or xr > pd or cn > pd:
            return u.inv(tid, "bad_input")
        miss_xr = pd - xr
        miss_cn = pd - cn
        canon_bps = u.div_he(cn * 10000, pd)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_xrobots": miss_xr,
            "missing_canon": miss_cn,
            "canon_bps": canon_bps,
            "pdf_seo_ok": miss_xr == 0 and miss_cn == 0,
        }

    def fn_render_pod_adread(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        bs = u.int_in(d["bought_s"], 15, 300)
        rs = u.int_in(d["read_s"], 0, 600)
        ct = u.int_in(d["cta_hits"], 0, 20)
        if None in (bs, rs, ct):
            return u.inv(tid, "bad_input")
        short_s = max(0, bs - rs)
        deliv_bps = u.div_he(rs * 10000, bs)
        makegood = short_s > 5 or ct == 0
        return {
            "task_id": tid,
            "status": "valid",
            "shortfall_sec": short_s,
            "delivery_bps": deliv_bps,
            "needs_makegood": makegood,
        }

    def fn_render_ppc_ovlp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        kw = u.int_in(d["keywords"], 1, 100000)
        dk = u.int_in(d["dup_kws"], 0, 100000)
        ng = u.int_in(d["neg_gaps"], 0, 100000)
        if None in (kw, dk, ng) or dk > kw or ng > kw:
            return u.inv(tid, "bad_input")
        overlap_bps = u.div_he(dk * 10000, kw)
        clean_kw = max(0, kw - dk - ng)
        return {
            "task_id": tid,
            "status": "valid",
            "clean_keywords": clean_kw,
            "overlap_bps": overlap_bps,
            "no_cannibal": dk == 0 and ng == 0,
        }

    def fn_render_pref_sync(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        us = u.int_in(d["users"], 1, 1000000)
        da = u.int_in(d["drift_add"], 0, 1000000)
        ds = u.int_in(d["drift_sub"], 0, 1000000)
        if None in (us, da, ds) or da + ds > us:
            return u.inv(tid, "bad_input")
        tot_drift = da + ds
        synced = us - tot_drift
        sync_bps = u.div_he(synced * 10000, us)
        return {
            "task_id": tid,
            "status": "valid",
            "drift_total": tot_drift,
            "synced_users": synced,
            "sync_bps": sync_bps,
            "consent_synced": tot_drift == 0,
        }

    def fn_render_pr_embargo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        wd = u.int_in(d["words"], 50, 5000)
        qt = u.int_in(d["quotes"], 0, 50)
        eh = u.int_in(d["emb_hrs"], 0, 720)
        if None in (wd, qt, eh):
            return u.inv(tid, "bad_input")
        over_w = max(0, wd - 800)
        emb_mins = eh * 60
        ap_ready = over_w == 0 and qt >= 2
        return {
            "task_id": tid,
            "status": "valid",
            "over_words": over_w,
            "embargo_mins": emb_mins,
            "ap_ready": ap_ready,
        }

    RENDER_FNS = {
        "cx-pdf-xrobots-canonical-qa": fn_render_pdf_xrob,
        "cx-podcast-adread-ts-attrib": fn_render_pod_adread,
        "cx-ppc-matchtype-overlap-qa": fn_render_ppc_ovlp,
        "cx-pref-center-topic-sync": fn_render_pref_sync,
        "cx-press-release-ap-embargo": fn_render_pr_embargo,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "pdp_rating": "cx-product-rating-schema-qa",
        "pseo_dup": "cx-pseo-thin-dup-shingle-qa",
        "push_bytes": "cx-push-payload-bytes-deeplink",
        "ref_fraud": "cx-referral-self-fraud-audit",
        "robots_qa": "cx-robots-txt-precedence-qa",
    }

    def fn_render_pdp_rating(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        lc = u.int_in(d["ld_count"], 1, 1000000)
        dc = u.int_in(d["db_count"], 1, 1000000)
        lx = u.int_in(d["ld_x100"], 100, 500)
        dx = u.int_in(d["db_x100"], 100, 500)
        if None in (lc, dc, lx, dx):
            return u.inv(tid, "bad_input")
        cnt_diff = abs(lc - dc)
        sc_diff = abs(lx - dx)
        drift_bps = u.div_he(cnt_diff * 10000, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "count_drift": cnt_diff,
            "score_drift_x100": sc_diff,
            "count_drift_bps": drift_bps,
            "rating_ties": cnt_diff == 0 and sc_diff <= 5,
        }

    def fn_render_pseo_dup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sh = u.int_in(d["shared_5g"], 0, 100000)
        un = u.int_in(d["union_5g"], 1, 200000)
        wc = u.int_in(d["word_cnt"], 1, 50000)
        if None in (sh, un, wc) or sh > un:
            return u.inv(tid, "bad_input")
        jacc_bps = u.div_he(sh * 10000, un)
        thin = wc < 300
        dup = jacc_bps >= 5000
        return {
            "task_id": tid,
            "status": "valid",
            "jaccard_bps": jacc_bps,
            "is_thin": thin,
            "is_dup": dup,
            "indexable": not thin and not dup,
        }

    def fn_render_push_bytes(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pb = u.int_in(d["pay_bytes"], 1, 20000)
        lk = u.int_in(d["links"], 1, 50)
        vd = u.int_in(d["valid_dl"], 0, 50)
        if None in (pb, lk, vd) or vd > lk:
            return u.inv(tid, "bad_input")
        over_b = max(0, pb - 4096)
        headroom = max(0, 4096 - pb)
        ok_push = over_b == 0 and vd == lk
        return {
            "task_id": tid,
            "status": "valid",
            "over_bytes": over_b,
            "headroom_bytes": headroom,
            "push_valid": ok_push,
        }

    def fn_render_ref_fraud(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        sg = u.int_in(d["signups"], 1, 100000)
        ip = u.int_in(d["ip_hits"], 0, 100000)
        cd = u.int_in(d["card_hits"], 0, 100000)
        al = u.int_in(d["alias_hits"], 0, 100000)
        if None in (sg, ip, cd, al) or ip > sg or cd > sg or al > sg:
            return u.inv(tid, "bad_input")
        flags = ip + cd + al
        blocked = min(sg, flags)
        fraud_bps = u.div_he(blocked * 10000, sg)
        return {
            "task_id": tid,
            "status": "valid",
            "flag_signals": flags,
            "blocked_signups": blocked,
            "fraud_bps": fraud_bps,
            "clean_batch": flags == 0,
        }

    def fn_render_robots_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        ur = u.int_in(d["urls"], 1, 50000)
        co = u.int_in(d["crit_ok"], 0, 50000)
        pb = u.int_in(d["priv_blk"], 0, 50000)
        if None in (ur, co, pb) or co + pb > ur:
            return u.inv(tid, "bad_input")
        mis_cnt = ur - co - pb
        pass_bps = u.div_he((co + pb) * 10000, ur)
        return {
            "task_id": tid,
            "status": "valid",
            "misrouted_urls": mis_cnt,
            "pass_bps": pass_bps,
            "robots_pass": mis_cnt == 0,
        }

    RENDER_FNS = {
        "cx-product-rating-schema-qa": fn_render_pdp_rating,
        "cx-pseo-thin-dup-shingle-qa": fn_render_pseo_dup,
        "cx-push-payload-bytes-deeplink": fn_render_push_bytes,
        "cx-referral-self-fraud-audit": fn_render_ref_fraud,
        "cx-robots-txt-precedence-qa": fn_render_robots_qa,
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
