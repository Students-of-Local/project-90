#!/usr/bin/env python3
"""Clean-room independent verifier for app-store-aso-lint."""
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

    def fn_check_aso_lint(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        t_ch = u.int_in(d["title_len"], 1, 200)
        s_ch = u.int_in(d["sub_len"], 0, 200)
        k_ch = u.int_in(d["kw_len"], 0, 300)
        if any(v is None for v in (t_ch, s_ch, k_ch)):
            return u.inv(tid, "bad_input")
        to = t_ch - 30 if t_ch > 30 else 0
        so = s_ch - 30 if s_ch > 30 else 0
        ko = k_ch - 100 if k_ch > 100 else 0
        ok_a = (to == 0) and (so == 0) and (ko == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "title_over": to,
            "subtitle_over": so,
            "keyword_over": ko,
            "aso_pass": ok_a,
        }

    def fn_check_cac_ltv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ad_u = u.int_in(d["spend_usd"], 100, 100000000)
        cust_n = u.int_in(d["new_cust"], 1, 1000000)
        mo_u = u.int_in(d["arpu_usd"], 1, 50000)
        mgn_b = u.int_in(d["gm_bps"], 500, 10000)
        if any(v is None for v in (ad_u, cust_n, mo_u, mgn_b)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        c_u = rhe(ad_u, cust_n)
        g_m = rhe(mo_u * mgn_b, 10000)
        pb = rhe(c_u, g_m) if g_m > 0 else 0
        ltv = 36 * g_m
        ok_r = ltv >= (3 * c_u)
        return {
            "task_id": tid,
            "status": "valid",
            "cac_usd": c_u,
            "gm_arpu_usd": g_m,
            "payback_months": pb,
            "ltv_36m_usd": ltv,
            "healthy_ratio": ok_r,
        }

    def fn_check_ad_taxo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        cmp_n = u.int_in(d["campaigns"], 1, 50000)
        dlm_n = u.int_in(d["bad_delim"], 0, 50000)
        cas_n = u.int_in(d["bad_case"], 0, 50000)
        if any(v is None for v in (cmp_n, dlm_n, cas_n)) or dlm_n > cmp_n or cas_n > cmp_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        tot_e = dlm_n + cas_n
        clean = cmp_n - tot_e if cmp_n > tot_e else 0
        pbps = rhe(clean * 10000, cmp_n)
        return {
            "task_id": tid,
            "status": "valid",
            "naming_issues": tot_e,
            "pass_bps": pbps,
            "taxonomy_clean": tot_e == 0,
        }

    def fn_check_agency_fee(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ret_u = u.int_in(d["retainer"], 0, 500000)
        med_u = u.int_in(d["media_usd"], 1, 50000000)
        pct_b = u.int_in(d["fee_bps"], 0, 3000)
        inv_u = u.int_in(d["billed_usd"], 0, 60000000)
        if any(v is None for v in (ret_u, med_u, pct_b, inv_u)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        var_f = rhe(med_u * pct_b, 10000)
        calc = ret_u + var_f
        delta = inv_u - calc
        return {
            "task_id": tid,
            "status": "valid",
            "expected_fee_usd": calc,
            "variance_usd": delta,
            "invoice_ties": delta == 0,
        }

    def fn_check_canspam_qa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        val = d["mime_spec"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        cfg = {}
        for item in [x.strip() for x in txt.split(";") if x.strip()]:
            if "=" not in item:
                return u.inv(tid, "bad_input")
            k, v = item.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in cfg:
                return u.inv(tid, "bad_input")
            cfg[k] = v
        if set(cfg) != {"list_unsub", "list_unsub_post", "dkim_aligned", "footer_addr", "footer_unsub_link"}:
            return u.inv(tid, "bad_input")
        dk = u.csv_bool(cfg["dkim_aligned"])
        fl = u.csv_bool(cfg["footer_unsub_link"])
        if dk is None or fl is None:
            return u.inv(tid, "bad_input")
        u_raw = cfg["list_unsub"]
        ok_https = False
        if u_raw != "none":
            parts = [x.strip() for x in u_raw.split(",") if x.strip()]
            if not parts:
                return u.inv(tid, "bad_input")
            for p in parts:
                if (" " in p) or ("\t" in p) or not (p.startswith("https://") or p.startswith("http://") or p.startswith("mailto:")):
                    return u.inv(tid, "bad_input")
                if p.startswith("https://"):
                    ok_https = True
        errs = []
        if not ok_https:
            errs.append("missing_https_unsub")
        if cfg["list_unsub_post"] != "List-Unsubscribe=One-Click":
            errs.append("missing_oneclick_hdr")
        if not dk:
            errs.append("dkim_unaligned")
        adr = cfg["footer_addr"]
        if adr.lower() in ("none", "-") or len(adr) < 8:
            errs.append("missing_footer_addr")
        if not fl:
            errs.append("missing_footer_unsub")
        errs_s = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "failed_checks": errs_s,
            "fail_count": len(errs_s),
            "rfc8058_pass": not errs_s,
        }

    CHECK_FNS = {
        "app-store-aso-lint": fn_check_aso_lint,
        "cac-ltv-payback-calc": fn_check_cac_ltv,
        "cx-ad-campaign-naming-lint": fn_check_ad_taxo,
        "cx-agency-media-fee-invoice-tie": fn_check_agency_fee,
        "cx-canspam-footer-header-lint": fn_check_canspam_qa,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "crea_roi": "cx-creative-winrate-cost-calc",
        "ab_ztest": "cx-email-ab-ztest-winner",
        "utm_200": "cx-email-cta-utm-200-audit",
        "drip_dag": "cx-email-drip-dag-validator",
        "email_alt": "cx-email-html-inline-alt-lint",
    }

    def fn_check_crea_roi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        tst_n = u.int_in(d["tests"], 1, 5000)
        win_n = u.int_in(d["winners"], 0, 5000)
        prd_u = u.int_in(d["prod_usd"], 1, 5000000)
        rev_u = u.int_in(d["rev_usd"], 0, 50000000)
        if any(v is None for v in (tst_n, win_n, prd_u, rev_u)) or win_n > tst_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        wbps = rhe(win_n * 10000, tst_n)
        prof = rev_u - prd_u
        rbps = rhe(prof * 10000, prd_u)
        return {
            "task_id": tid,
            "status": "valid",
            "win_bps": wbps,
            "net_usd": prof,
            "roi_bps": rbps,
            "profitable": prof > 0,
        }

    def fn_check_ab_ztest(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        n_a = u.int_in(d["sent_a"], 100, 10000000)
        c_a = u.int_in(d["click_a"], 0, 10000000)
        n_b = u.int_in(d["sent_b"], 100, 10000000)
        c_b = u.int_in(d["click_b"], 0, 10000000)
        if any(v is None for v in (n_a, c_a, n_b, c_b)) or c_a > n_a or c_b > n_b:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        ra = rhe(c_a * 10000, n_a)
        rb = rhe(c_b * 10000, n_b)
        dl = rb - ra
        return {
            "task_id": tid,
            "status": "valid",
            "ctr_a_bps": ra,
            "ctr_b_bps": rb,
            "lift_bps": dl,
            "b_leads": dl > 0,
        }

    def fn_check_utm_200(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        val = d["cta_table"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        items = [x.strip() for x in txt.split(";") if x.strip()]
        if not items:
            return u.inv(tid, "bad_input")
        ids = set()
        dead = []
        no_u = []
        plain_h = []
        for it in items:
            parts = [p.strip() for p in it.split("|")]
            if len(parts) != 3:
                return u.inv(tid, "bad_input")
            name, st_s, href = parts
            if not name or len(name) > 32 or name in ids or not all(ch.isalnum() or ch in ("_", "-") for ch in name):
                return u.inv(tid, "bad_input")
            st = u.csv_int(st_s, 100, 599)
            if st is None or (" " in href) or ("\t" in href) or not (href.startswith("https://") or href.startswith("http://")):
                return u.inv(tid, "bad_input")
            ids.add(name)
            if st != 200:
                dead.append(name)
            if href.startswith("http://"):
                plain_h.append(name)
            qs = href.split("?", 1)[1] if "?" in href else ""
            pmap = {}
            for pair in qs.split("&"):
                if "=" in pair:
                    pk, pv = pair.split("=", 1)
                    if pv:
                        pmap[pk] = pv
            if "utm_source" not in pmap or "utm_medium" not in pmap or "utm_campaign" not in pmap:
                no_u.append(name)
        return {
            "task_id": tid,
            "status": "valid",
            "cta_count": len(items),
            "broken_ctas": sorted(dead),
            "missing_utm_ctas": sorted(no_u),
            "insecure_ctas": sorted(plain_h),
            "send_ready": (not dead) and (not no_u) and (not plain_h),
        }

    def fn_check_drip_dag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        stp_n = u.int_in(d["steps"], 1, 2000)
        rch_n = u.int_in(d["reached"], 0, 2000)
        cyc_n = u.int_in(d["cycles"], 0, 2000)
        if any(v is None for v in (stp_n, rch_n, cyc_n)) or rch_n > stp_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        dead = stp_n - rch_n
        rbps = rhe(rch_n * 10000, stp_n)
        ok_d = (dead == 0) and (cyc_n == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "orphan_steps": dead,
            "reach_bps": rbps,
            "dag_clean": ok_d,
        }

    def fn_check_email_alt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        val = d["tpl_spec"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in txt.split(";") if x.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        peak_w = 0
        imgs = set()
        no_alt = []
        bad_t = False
        for row in rows:
            parts = [p.strip() for p in row.split("|")]
            tag = parts[0]
            if tag == "table":
                if len(parts) != 2 or not parts[1].startswith("width="):
                    return u.inv(tid, "bad_input")
                px = u.csv_int(parts[1][6:].strip(), 100, 2000)
                if px is None:
                    return u.inv(tid, "bad_input")
                peak_w = px if px > peak_w else peak_w
            elif tag == "img":
                if len(parts) != 3 or not parts[2].startswith("alt="):
                    return u.inv(tid, "bad_input")
                nm = parts[1]
                if not nm or nm in imgs or (" " in nm) or ("\t" in nm):
                    return u.inv(tid, "bad_input")
                imgs.add(nm)
                at = parts[2][4:].strip()
                if at == "" or at == "-":
                    no_alt.append(nm)
            elif tag == "tag":
                if len(parts) != 2 or not parts[1] or (" " in parts[1]) or ("\t" in parts[1]):
                    return u.inv(tid, "bad_input")
                if parts[1].lower() in ("script", "iframe", "form"):
                    bad_t = True
            else:
                return u.inv(tid, "bad_input")
        if peak_w == 0:
            return u.inv(tid, "bad_input")
        errs = []
        if peak_w > 600:
            errs.append("wide_table")
        if no_alt:
            errs.append("missing_alt")
        if bad_t:
            errs.append("disallowed_script")
        errs_s = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "max_table_px": peak_w,
            "missing_alt_imgs": sorted(no_alt),
            "failed_checks": errs_s,
            "template_ok": not errs_s,
        }

    CHECK_FNS = {
        "cx-creative-winrate-cost-calc": fn_check_crea_roi,
        "cx-email-ab-ztest-winner": fn_check_ab_ztest,
        "cx-email-cta-utm-200-audit": fn_check_utm_200,
        "cx-email-drip-dag-validator": fn_check_drip_dag,
        "cx-email-html-inline-alt-lint": fn_check_email_alt,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "pdf_xrob": "cx-pdf-xrobots-canonical-qa",
        "pod_adread": "cx-podcast-adread-ts-attrib",
        "ppc_ovlp": "cx-ppc-matchtype-overlap-qa",
        "pref_sync": "cx-pref-center-topic-sync",
        "pr_embargo": "cx-press-release-ap-embargo",
    }

    def fn_check_pdf_xrob(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pdf_n = u.int_in(d["pdfs"], 1, 50000)
        rob_n = u.int_in(d["xrob_ok"], 0, 50000)
        can_n = u.int_in(d["canon_ok"], 0, 50000)
        if any(v is None for v in (pdf_n, rob_n, can_n)) or rob_n > pdf_n or can_n > pdf_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        mx = pdf_n - rob_n
        mc = pdf_n - can_n
        cbps = rhe(can_n * 10000, pdf_n)
        ok_p = (mx == 0) and (mc == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "missing_xrobots": mx,
            "missing_canon": mc,
            "canon_bps": cbps,
            "pdf_seo_ok": ok_p,
        }

    def fn_check_pod_adread(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        buy_s = u.int_in(d["bought_s"], 15, 300)
        act_s = u.int_in(d["read_s"], 0, 600)
        cta_n = u.int_in(d["cta_hits"], 0, 20)
        if any(v is None for v in (buy_s, act_s, cta_n)):
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        gap = buy_s - act_s if buy_s > act_s else 0
        dbps = rhe(act_s * 10000, buy_s)
        mg = (gap > 5) or (cta_n == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "shortfall_sec": gap,
            "delivery_bps": dbps,
            "needs_makegood": mg,
        }

    def fn_check_ppc_ovlp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        kw_n = u.int_in(d["keywords"], 1, 100000)
        dup_n = u.int_in(d["dup_kws"], 0, 100000)
        gap_n = u.int_in(d["neg_gaps"], 0, 100000)
        if any(v is None for v in (kw_n, dup_n, gap_n)) or dup_n > kw_n or gap_n > kw_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        obps = rhe(dup_n * 10000, kw_n)
        ok_k = kw_n - dup_n - gap_n
        if ok_k < 0: ok_k = 0
        clean = (dup_n == 0) and (gap_n == 0)
        return {
            "task_id": tid,
            "status": "valid",
            "clean_keywords": ok_k,
            "overlap_bps": obps,
            "no_cannibal": clean,
        }

    def fn_check_pref_sync(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        usr_n = u.int_in(d["users"], 1, 1000000)
        add_n = u.int_in(d["drift_add"], 0, 1000000)
        sub_n = u.int_in(d["drift_sub"], 0, 1000000)
        if any(v is None for v in (usr_n, add_n, sub_n)) or (add_n + sub_n) > usr_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        dr = add_n + sub_n
        ok_u = usr_n - dr
        sbps = rhe(ok_u * 10000, usr_n)
        return {
            "task_id": tid,
            "status": "valid",
            "drift_total": dr,
            "synced_users": ok_u,
            "sync_bps": sbps,
            "consent_synced": dr == 0,
        }

    def fn_check_pr_embargo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        w_cnt = u.int_in(d["words"], 50, 5000)
        q_cnt = u.int_in(d["quotes"], 0, 50)
        hr_e = u.int_in(d["emb_hrs"], 0, 720)
        if any(v is None for v in (w_cnt, q_cnt, hr_e)):
            return u.inv(tid, "bad_input")
        ex_w = w_cnt - 800 if w_cnt > 800 else 0
        mins = 60 * hr_e
        ok_ap = (ex_w == 0) and (q_cnt >= 2)
        return {
            "task_id": tid,
            "status": "valid",
            "over_words": ex_w,
            "embargo_mins": mins,
            "ap_ready": ok_ap,
        }

    CHECK_FNS = {
        "cx-pdf-xrobots-canonical-qa": fn_check_pdf_xrob,
        "cx-podcast-adread-ts-attrib": fn_check_pod_adread,
        "cx-ppc-matchtype-overlap-qa": fn_check_ppc_ovlp,
        "cx-pref-center-topic-sync": fn_check_pref_sync,
        "cx-press-release-ap-embargo": fn_check_pr_embargo,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "pdp_rating": "cx-product-rating-schema-qa",
        "pseo_dup": "cx-pseo-thin-dup-shingle-qa",
        "push_bytes": "cx-push-payload-bytes-deeplink",
        "ref_fraud": "cx-referral-self-fraud-audit",
        "robots_qa": "cx-robots-txt-precedence-qa",
    }

    def fn_check_pdp_rating(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        ld_n = u.int_in(d["ld_count"], 1, 1000000)
        db_n = u.int_in(d["db_count"], 1, 1000000)
        l_sc = u.int_in(d["ld_x100"], 100, 500)
        d_sc = u.int_in(d["db_x100"], 100, 500)
        if any(v is None for v in (ld_n, db_n, l_sc, d_sc)):
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        cd = ld_n - db_n if ld_n >= db_n else db_n - ld_n
        sd = l_sc - d_sc if l_sc >= d_sc else d_sc - l_sc
        dbps = rhe(cd * 10000, db_n)
        ties = (cd == 0) and (sd <= 5)
        return {
            "task_id": tid,
            "status": "valid",
            "count_drift": cd,
            "score_drift_x100": sd,
            "count_drift_bps": dbps,
            "rating_ties": ties,
        }

    def fn_check_pseo_dup(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        shr_n = u.int_in(d["shared_5g"], 0, 100000)
        uni_n = u.int_in(d["union_5g"], 1, 200000)
        wrd_n = u.int_in(d["word_cnt"], 1, 50000)
        if any(v is None for v in (shr_n, uni_n, wrd_n)) or shr_n > uni_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        jbps = rhe(shr_n * 10000, uni_n)
        th = wrd_n < 300
        dp = jbps >= 5000
        ok_idx = (not th) and (not dp)
        return {
            "task_id": tid,
            "status": "valid",
            "jaccard_bps": jbps,
            "is_thin": th,
            "is_dup": dp,
            "indexable": ok_idx,
        }

    def fn_check_push_bytes(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sz_b = u.int_in(d["pay_bytes"], 1, 20000)
        lnk_n = u.int_in(d["links"], 1, 50)
        ok_dl = u.int_in(d["valid_dl"], 0, 50)
        if any(v is None for v in (sz_b, lnk_n, ok_dl)) or ok_dl > lnk_n:
            return u.inv(tid, "bad_input")
        ov = sz_b - 4096 if sz_b > 4096 else 0
        rem = 4096 - sz_b if sz_b < 4096 else 0
        ok_p = (ov == 0) and (ok_dl == lnk_n)
        return {
            "task_id": tid,
            "status": "valid",
            "over_bytes": ov,
            "headroom_bytes": rem,
            "push_valid": ok_p,
        }

    def fn_check_ref_fraud(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        sgn_n = u.int_in(d["signups"], 1, 100000)
        ip_n = u.int_in(d["ip_hits"], 0, 100000)
        crd_n = u.int_in(d["card_hits"], 0, 100000)
        als_n = u.int_in(d["alias_hits"], 0, 100000)
        if any(v is None for v in (sgn_n, ip_n, crd_n, als_n)) or ip_n > sgn_n or crd_n > sgn_n or als_n > sgn_n:
            return u.inv(tid, "bad_input")
        def rhe(n, q):
            neg = n < 0
            a, b = divmod(-n if neg else n, q)
            out = a + (1 if (b * 2 > q or (b * 2 == q and a % 2 == 1)) else 0)
            return -out if neg else out
        sig = ip_n + crd_n + als_n
        blk = sgn_n if sig > sgn_n else sig
        fbps = rhe(blk * 10000, sgn_n)
        return {
            "task_id": tid,
            "status": "valid",
            "flag_signals": sig,
            "blocked_signups": blk,
            "fraud_bps": fbps,
            "clean_batch": sig == 0,
        }

    def fn_check_robots_qa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        url_n = u.int_in(d["urls"], 1, 50000)
        ok_n = u.int_in(d["crit_ok"], 0, 50000)
        blk_n = u.int_in(d["priv_blk"], 0, 50000)
        if any(v is None for v in (url_n, ok_n, blk_n)) or (ok_n + blk_n) > url_n:
            return u.inv(tid, "bad_input")
        def rhe(num, den):
            sg = -1 if num < 0 else 1
            q, r = divmod(abs(num), den)
            if r * 2 > den or (r * 2 == den and (q & 1) == 1):
                q += 1
            return sg * q
        bad = url_n - (ok_n + blk_n)
        pbps = rhe((ok_n + blk_n) * 10000, url_n)
        return {
            "task_id": tid,
            "status": "valid",
            "misrouted_urls": bad,
            "pass_bps": pbps,
            "robots_pass": bad == 0,
        }

    CHECK_FNS = {
        "cx-product-rating-schema-qa": fn_check_pdp_rating,
        "cx-pseo-thin-dup-shingle-qa": fn_check_pseo_dup,
        "cx-push-payload-bytes-deeplink": fn_check_push_bytes,
        "cx-referral-self-fraud-audit": fn_check_ref_fraud,
        "cx-robots-txt-precedence-qa": fn_check_robots_qa,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "App Store / Google Play listing draft to exact character & keyword lint": "app-store-aso-lint",
  "Channel spend, new customers, ARPU & gross margin to CAC/LTV/payback": "cac-ltv-payback-calc",
  "Google/Meta/LinkedIn campaign & ad-set names to strict delimited taxonomy QA": "cx-ad-campaign-naming-lint",
  "Performance agency monthly retainer + % of media spend bill vs ad logs tie": "cx-agency-media-fee-invoice-tie",
  "Outbound marketing email MIME + HTML to RFC 8058 One-Click Unsub & footer QA": "cx-canspam-footer-header-lint",
  "Ad creative test log (production cost, spend, CPA vs control) to creative ROI": "cx-creative-winrate-cost-calc",
  "Subject-line / CTA A/B holdout email metrics to statistical winner & roll-out": "cx-email-ab-ztest-winner",
  "Scheduled email campaign HTML links + probe table to UTM & 404 pre-send check": "cx-email-cta-utm-200-audit",
  "Lifecycle email automation workflow JSON to reachability & cycle-free DAG QA": "cx-email-drip-dag-validator",
  "Marketing HTML email template to 600px table, alt-text & zero-script lint": "cx-email-html-inline-alt-lint",
  "Indexed PDF spec-sheets & whitepapers HTTP dump to X-Robots-Tag & canonical QA": "cx-pdf-xrobots-canonical-qa",
  "Sponsored podcast episode transcripts + ad-buy sheet to read-duration & link QA": "cx-podcast-adread-ts-attrib",
  "Search campaign keyword export to cross-adgroup duplicate & cannibalization QA": "cx-ppc-matchtype-overlap-qa",
  "User preference-center opt-ins vs ESP list memberships to topic-consent diff": "cx-pref-center-topic-sync",
  "Draft press release text + fact sheet to AP dateline, embargo UTC & quote QA": "cx-press-release-ap-embargo",
  "PDP AggregateRating JSON-LD vs verified review database counts to drift audit": "cx-product-rating-schema-qa",
  "Programmatic SEO landing pages text dump to 5-gram Jaccard dup & word-count QA": "cx-pseo-thin-dup-shingle-qa",
  "Mobile push campaign JSON payloads to APNs/FCM 4KB byte cap & deep-link lint": "cx-push-payload-bytes-deeplink",
  "Customer referral signups log to self-referral IP, card & email-alias block": "cx-referral-self-fraud-audit",
  "Site robots.txt file + critical URL test suite to crawl-allow/block matrix": "cx-robots-txt-precedence-qa"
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Emit ONLY the explicit memo bullets verbatim and never invent extra null keys from the title line."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include EVERY explicit memo bullet literally, even unusual or double-underscore keys."]
        return ["FIX: payload disagrees with memo bullets. Keep every bracketed list as a JSON array, keep every quoted value as a single JSON string verbatim without unquoting or splitting, and keep unquoted numbers/booleans exact."]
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
