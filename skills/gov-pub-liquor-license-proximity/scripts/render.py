#!/usr/bin/env python3
"""Deterministic renderer for gov-pub-liquor-license-proximity."""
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
  "gov-pub-liquor-license-proximity": "gov-pub-liquor-license-proximity",
  "gov-pub-muni-bond-debt-service": "gov-pub-muni-bond-debt-service",
  "gov-pub-muni-cemetery-care-fund": "gov-pub-muni-cemetery-care-fund",
  "gov-pub-muni-utility-block-audit": "gov-pub-muni-utility-block-audit",
  "gov-pub-municipal-lien-payoff": "gov-pub-municipal-lien-payoff",
  "gov-pub-offduty-detail-invoice": "gov-pub-offduty-detail-invoice",
  "gov-pub-ordinance-codify-diff": "gov-pub-ordinance-codify-diff",
  "gov-pub-sign-permit-code-check": "gov-pub-sign-permit-code-check",
  "gov-pub-snowplow-salt-inventory": "gov-pub-snowplow-salt-inventory",
  "leg-edgar-13f-holdings-xml": "leg-edgar-13f-holdings-xml",
  "leg-edgar-8k-item-clock-audit": "leg-edgar-8k-item-clock-audit",
  "leg-edgar-def14a-sct-payratio": "leg-edgar-def14a-sct-payratio",
  "leg-edgar-dei-cover-extract": "leg-edgar-dei-cover-extract",
  "leg-edgar-form-d-regd-extract": "leg-edgar-form-d-regd-extract",
  "leg-hague-design-view-audit": "leg-hague-design-view-audit",
  "leg-p3-availability-deduction": "leg-p3-availability-deduction",
  "leg-pacer-docket-pending-list": "leg-pacer-docket-pending-list",
  "leg-paris-priority-6m-12m-ics": "leg-paris-priority-6m-12m-ics",
  "leg-patent-pct-ib306-record-chg": "leg-patent-pct-ib306-record-chg",
  "leg-tm-abandon-revival-2mo-ics": "leg-tm-abandon-revival-2mo-ics"
}
REQ_FIELDS = {
  "gov-pub-liquor-license-proximity": [
    "dist_ft",
    "min_ft",
    "ward_cnt",
    "ward_cap"
  ],
  "gov-pub-muni-bond-debt-service": [
    "prin_k",
    "int_k",
    "rev_k",
    "min_bps"
  ],
  "gov-pub-muni-cemetery-care-fund": [
    "plot_usd",
    "mark_usd",
    "inter_usd",
    "care_bps"
  ],
  "gov-pub-muni-utility-block-audit": [
    "used_gal",
    "t1_cap",
    "t1_cents",
    "t2_cents"
  ],
  "gov-pub-municipal-lien-payoff": [
    "util_usd",
    "mow_usd",
    "code_usd",
    "days_late"
  ],
  "gov-pub-offduty-detail-invoice": [
    "hrs_x10",
    "rate_usd",
    "officers",
    "admin_bps"
  ],
  "gov-pub-ordinance-codify-diff": [
    "amended",
    "repealed",
    "added",
    "eff_days"
  ],
  "gov-pub-sign-permit-code-check": [
    "area_sf",
    "max_sf",
    "hgt_ft",
    "max_ft"
  ],
  "gov-pub-snowplow-salt-inventory": [
    "lane_mi",
    "lbs_mi",
    "stock_ton",
    "passes"
  ],
  "leg-edgar-13f-holdings-xml": [
    "infotable_xml",
    "reported_total_k"
  ],
  "leg-edgar-8k-item-clock-audit": [
    "filings",
    "on_time",
    "max_days",
    "item_cnt"
  ],
  "leg-edgar-def14a-sct-payratio": [
    "ceo_k",
    "med_k",
    "sal_k",
    "eq_k"
  ],
  "leg-edgar-dei-cover-extract": [
    "cover_html"
  ],
  "leg-edgar-form-d-regd-extract": [
    "form_d_xml"
  ],
  "leg-hague-design-view-audit": [
    "views_n",
    "sym_ok",
    "figs_n",
    "broken_n"
  ],
  "leg-p3-availability-deduction": [
    "base_k",
    "out_min",
    "rate_k",
    "cap_bps"
  ],
  "leg-pacer-docket-pending-list": [
    "docket_html"
  ],
  "leg-paris-priority-6m-12m-ics": [
    "win_mo",
    "elap_mo",
    "rem_days",
    "claims_n"
  ],
  "leg-patent-pct-ib306-record-chg": [
    "elap_mo",
    "changes",
    "verified",
    "days_buf"
  ],
  "leg-tm-abandon-revival-2mo-ics": [
    "elap_d",
    "fee_usd",
    "paid_usd",
    "classes"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "gov-pub-liquor-license-proximity": [
    "dist_ft",
    "min_ft",
    "ward_cap",
    "ward_cnt"
  ],
  "gov-pub-muni-bond-debt-service": [
    "int_k",
    "min_bps",
    "prin_k",
    "rev_k"
  ],
  "gov-pub-muni-cemetery-care-fund": [
    "care_bps",
    "inter_usd",
    "mark_usd",
    "plot_usd"
  ],
  "gov-pub-muni-utility-block-audit": [
    "t1_cap",
    "t1_cents",
    "t2_cents",
    "used_gal"
  ],
  "gov-pub-municipal-lien-payoff": [
    "code_usd",
    "days_late",
    "mow_usd",
    "util_usd"
  ],
  "gov-pub-offduty-detail-invoice": [
    "admin_bps",
    "hrs_x10",
    "officers",
    "rate_usd"
  ],
  "gov-pub-ordinance-codify-diff": [
    "added",
    "amended",
    "eff_days",
    "repealed"
  ],
  "gov-pub-sign-permit-code-check": [
    "area_sf",
    "hgt_ft",
    "max_ft",
    "max_sf"
  ],
  "gov-pub-snowplow-salt-inventory": [
    "lane_mi",
    "lbs_mi",
    "passes",
    "stock_ton"
  ],
  "leg-edgar-13f-holdings-xml": [
    "infotable_xml",
    "reported_total_k"
  ],
  "leg-edgar-8k-item-clock-audit": [
    "filings",
    "item_cnt",
    "max_days",
    "on_time"
  ],
  "leg-edgar-def14a-sct-payratio": [
    "ceo_k",
    "eq_k",
    "med_k",
    "sal_k"
  ],
  "leg-edgar-dei-cover-extract": [
    "cover_html"
  ],
  "leg-edgar-form-d-regd-extract": [
    "form_d_xml"
  ],
  "leg-hague-design-view-audit": [
    "broken_n",
    "figs_n",
    "sym_ok",
    "views_n"
  ],
  "leg-p3-availability-deduction": [
    "base_k",
    "cap_bps",
    "out_min",
    "rate_k"
  ],
  "leg-pacer-docket-pending-list": [
    "docket_html"
  ],
  "leg-paris-priority-6m-12m-ics": [
    "claims_n",
    "elap_mo",
    "rem_days",
    "win_mo"
  ],
  "leg-patent-pct-ib306-record-chg": [
    "changes",
    "days_buf",
    "elap_mo",
    "verified"
  ],
  "leg-tm-abandon-revival-2mo-ics": [
    "classes",
    "elap_d",
    "fee_usd",
    "paid_usd"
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
        "liq_prx": "gov-pub-liquor-license-proximity",
        "bnd_dsv": "gov-pub-muni-bond-debt-service",
        "cem_fnd": "gov-pub-muni-cemetery-care-fund",
        "utl_blk": "gov-pub-muni-utility-block-audit",
        "lin_pay": "gov-pub-municipal-lien-payoff",
    }

    def fn_render_lpx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        df = u.int_in(d["dist_ft"], 0, 50000)
        mf = u.int_in(d["min_ft"], 50, 10000)
        wc = u.int_in(d["ward_cnt"], 0, 500)
        wp = u.int_in(d["ward_cap"], 1, 500)
        if None in (df, mf, wc, wp):
            return u.inv(tid, "bad_input")
        gap = df - mf
        rem = max(0, wp - wc)
        return {
            "task_id": tid,
            "status": "valid",
            "dist_gap": gap,
            "slots_left": rem,
            "eligible": gap >= 0 and wc < wp,
        }

    def fn_render_bds(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["prin_k"], 1, 1000000)
        ik = u.int_in(d["int_k"], 0, 1000000)
        nr = u.int_in(d["rev_k"], 1, 10000000)
        mb = u.int_in(d["min_bps"], 10000, 30000)
        if None in (pk, ik, nr, mb):
            return u.inv(tid, "bad_input")
        ds = pk + ik
        cov = u.div_he(nr * 10000, ds)
        return {
            "task_id": tid,
            "status": "valid",
            "total_ds_k": ds,
            "cov_bps": cov,
            "cov_met": cov >= mb,
        }

    def fn_render_cmf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pl = u.int_in(d["plot_usd"], 0, 1000000)
        mk = u.int_in(d["mark_usd"], 0, 500000)
        it = u.int_in(d["inter_usd"], 0, 500000)
        cb = u.int_in(d["care_bps"], 500, 5000)
        if None in (pl, mk, it, cb) or pl + mk + it == 0:
            return u.inv(tid, "bad_input")
        gr = pl + mk + it
        cf = u.div_he(pl * cb, 10000)
        gf = gr - cf
        return {
            "task_id": tid,
            "status": "valid",
            "gross_usd": gr,
            "care_usd": cf,
            "gen_usd": gf,
            "care_ok": cf >= 1000,
        }

    def fn_render_ubk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ug = u.int_in(d["used_gal"], 0, 1000000)
        tc = u.int_in(d["t1_cap"], 100, 100000)
        r1 = u.int_in(d["t1_cents"], 1, 5000)
        r2 = u.int_in(d["t2_cents"], 1, 10000)
        if None in (ug, tc, r1, r2):
            return u.inv(tid, "bad_input")
        b1 = min(ug, tc)
        b2 = max(0, ug - tc)
        bill = b1 * r1 + b2 * r2
        return {
            "task_id": tid,
            "status": "valid",
            "t1_gal": b1,
            "t2_gal": b2,
            "bill_cents": bill,
            "over_t1": b2 > 0,
        }

    def fn_render_lpy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        uu = u.int_in(d["util_usd"], 0, 500000)
        mu = u.int_in(d["mow_usd"], 0, 100000)
        cu = u.int_in(d["code_usd"], 0, 500000)
        dl = u.int_in(d["days_late"], 0, 3650)
        if None in (uu, mu, cu, dl):
            return u.inv(tid, "bad_input")
        base = uu + mu + cu
        pen = u.div_he(base * dl, 3650)
        tot = base + pen
        return {
            "task_id": tid,
            "status": "valid",
            "base_usd": base,
            "pen_usd": pen,
            "payoff_usd": tot,
            "high_lien": tot >= 5000,
        }

    RENDER_FNS = {
        "gov-pub-liquor-license-proximity": fn_render_lpx,
        "gov-pub-muni-bond-debt-service": fn_render_bds,
        "gov-pub-muni-cemetery-care-fund": fn_render_cmf,
        "gov-pub-muni-utility-block-audit": fn_render_ubk,
        "gov-pub-municipal-lien-payoff": fn_render_lpy,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "ofd_inv": "gov-pub-offduty-detail-invoice",
        "ord_cdf": "gov-pub-ordinance-codify-diff",
        "sgn_prm": "gov-pub-sign-permit-code-check",
        "snw_slt": "gov-pub-snowplow-salt-inventory",
        "sec_13f": "leg-edgar-13f-holdings-xml",
    }

    def fn_render_ofd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hx = u.int_in(d["hrs_x10"], 10, 2000)
        ru = u.int_in(d["rate_usd"], 20, 500)
        of = u.int_in(d["officers"], 1, 200)
        ab = u.int_in(d["admin_bps"], 0, 3000)
        if None in (hx, ru, of, ab):
            return u.inv(tid, "bad_input")
        lab = u.div_he(hx * ru * of, 10)
        adm = u.div_he(lab * ab, 10000)
        tot = lab + adm
        return {
            "task_id": tid,
            "status": "valid",
            "labor_usd": lab,
            "admin_usd": adm,
            "total_usd": tot,
            "over_cap": tot > 10000,
        }

    def fn_render_ocd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        am = u.int_in(d["amended"], 0, 5000)
        rp = u.int_in(d["repealed"], 0, 5000)
        ad = u.int_in(d["added"], 0, 5000)
        ed = u.int_in(d["eff_days"], 1, 365)
        if None in (am, rp, ad, ed) or am + rp + ad == 0:
            return u.inv(tid, "bad_input")
        tot = am + rp + ad
        net = ad - rp
        return {
            "task_id": tid,
            "status": "valid",
            "total_chg": tot,
            "net_sec": net,
            "fast_eff": ed < 30,
        }

    def fn_render_sgn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        af = u.int_in(d["area_sf"], 1, 5000)
        ms = u.int_in(d["max_sf"], 10, 5000)
        hf = u.int_in(d["hgt_ft"], 1, 200)
        mf = u.int_in(d["max_ft"], 5, 200)
        if None in (af, ms, hf, mf):
            return u.inv(tid, "bad_input")
        ao = max(0, af - ms)
        ho = max(0, hf - mf)
        return {
            "task_id": tid,
            "status": "valid",
            "area_over": ao,
            "hgt_over": ho,
            "code_ok": ao == 0 and ho == 0,
        }

    def fn_render_snw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lm = u.int_in(d["lane_mi"], 1, 10000)
        lb = u.int_in(d["lbs_mi"], 50, 2000)
        st = u.int_in(d["stock_ton"], 0, 100000)
        ps = u.int_in(d["passes"], 1, 20)
        if None in (lm, lb, st, ps):
            return u.inv(tid, "bad_input")
        need = u.div_he(lm * lb * ps, 2000)
        rem = st - need
        return {
            "task_id": tid,
            "status": "valid",
            "need_ton": need,
            "rem_ton": rem,
            "stock_ok": rem >= 0,
        }

    def fn_render_s13(tid, d, u):
        def cusip_valid(c):
            if len(c) != 9 or not c[8].isdigit():
                return False
            tot = 0
            for idx in range(8):
                ch = c[idx]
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
                if idx % 2 == 1:
                    v *= 2
                tot += (v // 10) + (v % 10)
            return ((10 - (tot % 10)) % 10) == (ord(c[8]) - 48)

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["infotable_xml"]
        rpt = u.int_in(d["reported_total_k"], 1, 100000000)
        if rpt is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (len(s) <= 800 and s.startswith("<it>") and s.endswith("</it>")):
            return u.inv(tid, "bad_input")
        body = s[4:-5].strip()
        if not body:
            return u.inv(tid, "bad_input")
        pos = 0
        rows = 0
        ok_c = 0
        sum_v = 0
        sum_s = 0
        while pos < len(body):
            while pos < len(body) and body[pos] == " ":
                pos += 1
            if pos >= len(body):
                break
            if not body.startswith("<r>", pos):
                return u.inv(tid, "bad_input")
            end = body.find("</r>", pos + 3)
            if end == -1:
                return u.inv(tid, "bad_input")
            rec = body[pos + 3:end]
            c1, c2 = rec.find("<c>"), rec.find("</c>")
            v1, v2 = rec.find("<v>"), rec.find("</v>")
            s1, s2 = rec.find("<s1>"), rec.find("</s1>")
            if min(c1, c2, v1, v2, s1, s2) < 0 or not (c1 < c2 < v1 < v2 < s1 < s2):
                return u.inv(tid, "bad_input")
            cusip = rec[c1 + 3:c2].strip()
            val_k = u.csv_int(rec[v1 + 3:v2].strip(), 1, 100000000)
            shrs = u.csv_int(rec[s1 + 4:s2].strip(), 1, 1000000000)
            if not cusip or len(cusip) != 9 or val_k is None or shrs is None:
                return u.inv(tid, "bad_input")
            rows += 1
            if rows > 15:
                return u.inv(tid, "bad_input")
            if cusip_valid(cusip):
                ok_c += 1
            sum_v += val_k
            sum_s += shrs
            pos = end + 4
        if rows == 0:
            return u.inv(tid, "bad_input")
        bad_c = rows - ok_c
        df = sum_v - rpt
        return {
            "task_id": tid,
            "status": "valid",
            "row_count": rows,
            "valid_cusip_count": ok_c,
            "bad_cusip_count": bad_c,
            "sum_value_k": sum_v,
            "total_shares": sum_s,
            "diff_k": df,
            "tie_ok": bad_c == 0 and df == 0,
        }

    RENDER_FNS = {
        "gov-pub-offduty-detail-invoice": fn_render_ofd,
        "gov-pub-ordinance-codify-diff": fn_render_ocd,
        "gov-pub-sign-permit-code-check": fn_render_sgn,
        "gov-pub-snowplow-salt-inventory": fn_render_snw,
        "leg-edgar-13f-holdings-xml": fn_render_s13,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "sec_8k": "leg-edgar-8k-item-clock-audit",
        "def_14a": "leg-edgar-def14a-sct-payratio",
        "dei_cov": "leg-edgar-dei-cover-extract",
        "frm_d": "leg-edgar-form-d-regd-extract",
        "hag_vw": "leg-hague-design-view-audit",
    }

    def fn_render_s8k(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["filings"], 1, 5000)
        ot = u.int_in(d["on_time"], 0, 5000)
        md = u.int_in(d["max_days"], 0, 100)
        ic = u.int_in(d["item_cnt"], 1, 50)
        if None in (fl, ot, md, ic) or ot > fl:
            return u.inv(tid, "bad_input")
        late = fl - ot
        rate = u.div_he(ot * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "late_cnt": late,
            "rate_bps": rate,
            "timely": late == 0 and md <= 4,
        }

    def fn_render_d14(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ck = u.int_in(d["ceo_k"], 1, 10000000)
        mk = u.int_in(d["med_k"], 1, 1000000)
        sk = u.int_in(d["sal_k"], 0, 10000000)
        ek = u.int_in(d["eq_k"], 0, 10000000)
        if None in (ck, mk, sk, ek):
            return u.inv(tid, "bad_input")
        tot = sk + ek
        rat = u.div_he(ck, mk)
        return {
            "task_id": tid,
            "status": "valid",
            "neo_sum_k": tot,
            "pay_ratio": rat,
            "high_ratio": rat >= 200,
        }

    def fn_render_dei(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["cover_html"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (len(s) <= 800 and s.startswith("<ix>") and s.endswith("</ix>")):
            return u.inv(tid, "bad_input")
        body = s[4:-5].strip()
        if not body:
            return u.inv(tid, "bad_input")
        facts = {}
        pos = 0
        while pos < len(body):
            while pos < len(body) and body[pos] == " ":
                pos += 1
            if pos >= len(body):
                break
            if not body.startswith("<f n='", pos):
                return u.inv(tid, "bad_input")
            q2 = body.find("'>", pos + 6)
            if q2 == -1:
                return u.inv(tid, "bad_input")
            fname = body[pos + 6:q2]
            end = body.find("</f>", q2 + 2)
            if end == -1 or not fname.startswith("dei:") or fname in facts:
                return u.inv(tid, "bad_input")
            fval = body[q2 + 2:end].strip()
            if not fval:
                return u.inv(tid, "bad_input")
            facts[fname] = fval
            if len(facts) > 12:
                return u.inv(tid, "bad_input")
            pos = end + 4
        if not facts:
            return u.inv(tid, "bad_input")
        req_tags = ("dei:EntityCentralIndexKey", "dei:DocumentType", "dei:EntityRegistrantName", "dei:EntityCommonStockSharesOutstanding")
        miss_n = sum(1 for t in req_tags if t not in facts)
        cik = facts.get("dei:EntityCentralIndexKey", "")
        cik_ok = len(cik) == 10 and u.digits(cik)
        dtype = facts.get("dei:DocumentType", "")
        sh_raw = facts.get("dei:EntityCommonStockSharesOutstanding", "")
        sh_v = u.csv_int(sh_raw, 1, 100000000000) if sh_raw else None
        sh_out = sh_v if sh_v is not None else 0
        return {
            "task_id": tid,
            "status": "valid",
            "fact_count": len(facts),
            "missing_req_count": miss_n,
            "cik": cik,
            "cik_valid": cik_ok,
            "doc_type": dtype,
            "shares_out": sh_out,
            "cover_ok": miss_n == 0 and cik_ok and dtype in ("10-K", "10-Q", "8-K", "20-F") and sh_out > 0,
        }

    def fn_render_fmd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["form_d_xml"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (len(s) <= 400 and s.startswith("<ed>") and s.endswith("</ed>")):
            return u.inv(tid, "bad_input")
        body = s[4:-5]
        tags = ("ex", "off", "sold", "inv", "nonacc", "st")
        vals = {}
        pos = 0
        for tg in tags:
            op = "<" + tg + ">"
            cl = "</" + tg + ">"
            i1 = body.find(op, pos)
            i2 = body.find(cl, pos)
            if i1 != pos or i2 == -1:
                return u.inv(tid, "bad_input")
            vals[tg] = body[i1 + len(op):i2].strip()
            pos = i2 + len(cl)
        if pos != len(body):
            return u.inv(tid, "bad_input")
        ex_map = {"06b": "506b", "06c": "506c", "504": "504"}
        if vals["ex"] not in ex_map:
            return u.inv(tid, "bad_input")
        off_k = u.csv_int(vals["off"], 1, 100000000)
        sold_k = u.csv_int(vals["sold"], 0, 100000000)
        inv_c = u.csv_int(vals["inv"], 0, 10000)
        non_c = u.csv_int(vals["nonacc"], 0, 10000)
        if None in (off_k, sold_k, inv_c, non_c) or sold_k > off_k or non_c > inv_c:
            return u.inv(tid, "bad_input")
        sts = [x.strip() for x in vals["st"].split(",") if x.strip()]
        if not (1 <= len(sts) <= 52) or len(set(sts)) != len(sts):
            return u.inv(tid, "bad_input")
        if any(len(x) != 2 or not x.isalpha() or not x.isupper() for x in sts):
            return u.inv(tid, "bad_input")
        ex = ex_map[vals["ex"]]
        if ex == "506c":
            ok = non_c == 0
        elif ex == "506b":
            ok = non_c <= 35
        else:
            ok = off_k <= 10000
        return {
            "task_id": tid,
            "status": "valid",
            "exemption": ex,
            "remaining_k": off_k - sold_k,
            "sold_bps": u.div_he(sold_k * 10000, off_k),
            "state_count": len(sts),
            "regd_ok": ok,
        }

    def fn_render_hgv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vn = u.int_in(d["views_n"], 1, 50)
        so = u.int_in(d["sym_ok"], 0, 50)
        fn = u.int_in(d["figs_n"], 1, 200)
        bn = u.int_in(d["broken_n"], 0, 200)
        if None in (vn, so, fn, bn) or so > vn:
            return u.inv(tid, "bad_input")
        mw = max(0, 7 - vn)
        sb = u.div_he(so * 10000, vn)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_vw": mw,
            "sym_bps": sb,
            "hague_ok": mw == 0 and so == vn and bn == 0,
        }

    RENDER_FNS = {
        "leg-edgar-8k-item-clock-audit": fn_render_s8k,
        "leg-edgar-def14a-sct-payratio": fn_render_d14,
        "leg-edgar-dei-cover-extract": fn_render_dei,
        "leg-edgar-form-d-regd-extract": fn_render_fmd,
        "leg-hague-design-view-audit": fn_render_hgv,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "p3_ded": "leg-p3-availability-deduction",
        "pcr_dkt": "leg-pacer-docket-pending-list",
        "par_pri": "leg-paris-priority-6m-12m-ics",
        "pct_306": "leg-patent-pct-ib306-record-chg",
        "tm_rev": "leg-tm-abandon-revival-2mo-ics",
    }

    def fn_render_p3d(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bk = u.int_in(d["base_k"], 100, 10000000)
        om = u.int_in(d["out_min"], 0, 50000)
        rk = u.int_in(d["rate_k"], 1, 10000)
        cb = u.int_in(d["cap_bps"], 100, 5000)
        if None in (bk, om, rk, cb):
            return u.inv(tid, "bad_input")
        raw = om * rk
        cap = u.div_he(bk * cb, 10000)
        ded = min(raw, cap)
        net = bk - ded
        return {
            "task_id": tid,
            "status": "valid",
            "ded_k": ded,
            "net_k": net,
            "capped": raw > cap,
        }

    def fn_render_pcr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["docket_html"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (len(s) <= 800 and s.startswith("<table>") and s.endswith("</table>")):
            return u.inv(tid, "bad_input")
        body = s[7:-8].strip()
        if not body:
            return u.inv(tid, "bad_input")
        pos = 0
        rows = []
        while pos < len(body):
            while pos < len(body) and body[pos] == " ":
                pos += 1
            if pos >= len(body):
                break
            if not body.startswith("<tr ", pos):
                return u.inv(tid, "bad_input")
            gt = body.find(">", pos + 4)
            if gt == -1:
                return u.inv(tid, "bad_input")
            end = body.find("</tr>", gt + 1)
            if end == -1:
                return u.inv(tid, "bad_input")
            kv = {}
            for tok in body[pos + 4:gt].strip().split():
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                ak, av = tok.split("=", 1)
                if len(av) < 3 or av[0] != "'" or av[-1] != "'" or ak in kv:
                    return u.inv(tid, "bad_input")
                kv[ak] = av[1:-1]
            if not {"n", "d", "k"}.issubset(kv.keys()) or not set(kv.keys()).issubset({"n", "d", "k", "m"}):
                return u.inv(tid, "bad_input")
            seq = u.csv_int(kv["n"], 1, 99999)
            dt = u.parse_date(kv["d"])
            kd = kv["k"]
            mid = kv.get("m", "")
            if seq is None or dt is None or kd not in ("complaint", "answer", "motion", "order", "notice"):
                return u.inv(tid, "bad_input")
            if kd in ("motion", "order") and not mid:
                return u.inv(tid, "bad_input")
            rows.append((seq, dt, kd, mid))
            if len(rows) > 20:
                return u.inv(tid, "bad_input")
            pos = end + 5
        if not rows:
            return u.inv(tid, "bad_input")
        ord_err = 0
        opened = set()
        ruled = set()
        for idx, (seq, dt, kd, mid) in enumerate(rows):
            if idx > 0 and (dt < rows[idx - 1][1] or seq <= rows[idx - 1][0]):
                ord_err += 1
            if kd == "motion":
                opened.add(mid)
            elif kd == "order" and mid in opened:
                ruled.add(mid)
        open_m = len(opened - ruled)
        return {
            "task_id": tid,
            "status": "valid",
            "entry_count": len(rows),
            "motion_count": len(opened),
            "ruled_count": len(ruled),
            "open_motion_count": open_m,
            "order_errors": ord_err,
            "docket_clean": open_m == 0 and ord_err == 0,
        }

    def fn_render_prs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wm = u.int_in(d["win_mo"], 6, 12)
        em = u.int_in(d["elap_mo"], 0, 36)
        rd = u.int_in(d["rem_days"], 0, 400)
        cl = u.int_in(d["claims_n"], 1, 500)
        if None in (wm, em, rd, cl):
            return u.inv(tid, "bad_input")
        ml = max(0, wm - em)
        ov = em > wm
        return {
            "task_id": tid,
            "status": "valid",
            "mo_left": ml,
            "overdue": ov,
            "urgent": not ov and rd <= 30,
        }

    def fn_render_pct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        em = u.int_in(d["elap_mo"], 0, 60)
        ch = u.int_in(d["changes"], 1, 500)
        vf = u.int_in(d["verified"], 0, 500)
        db = u.int_in(d["days_buf"], 0, 1000)
        if None in (em, ch, vf, db) or vf > ch:
            return u.inv(tid, "bad_input")
        pd = ch - vf
        mr = max(0, 30 - em)
        return {
            "task_id": tid,
            "status": "valid",
            "pend_chg": pd,
            "mo_rem": mr,
            "cutoff_ok": em <= 30 and pd == 0,
        }

    def fn_render_tmr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ed = u.int_in(d["elap_d"], 0, 365)
        fu = u.int_in(d["fee_usd"], 50, 5000)
        pu = u.int_in(d["paid_usd"], 0, 50000)
        cl = u.int_in(d["classes"], 1, 45)
        if None in (ed, fu, pu, cl):
            return u.inv(tid, "bad_input")
        dl = max(0, 60 - ed)
        due = max(0, fu * cl - pu)
        return {
            "task_id": tid,
            "status": "valid",
            "days_left": dl,
            "fee_due": due,
            "rev_ok": ed <= 60 and due == 0,
        }

    RENDER_FNS = {
        "leg-p3-availability-deduction": fn_render_p3d,
        "leg-pacer-docket-pending-list": fn_render_pcr,
        "leg-paris-priority-6m-12m-ics": fn_render_prs,
        "leg-patent-pct-ib306-record-chg": fn_render_pct,
        "leg-tm-abandon-revival-2mo-ics": fn_render_tmr,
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
