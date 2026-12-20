#!/usr/bin/env python3
"""Deterministic renderer for bates-stamp-index-plan."""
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
  "bates-stamp-index-plan": "bates-stamp-index-plan",
  "contract-crossref-audit": "contract-crossref-audit",
  "contract-defined-terms-lint": "contract-defined-terms-lint",
  "court-docket-deadlines": "court-docket-deadlines",
  "lease-key-dates": "lease-key-dates",
  "leg-ai-authorship-human-log": "leg-ai-authorship-human-log",
  "leg-deed-metes-bounds-closure": "leg-deed-metes-bounds-closure",
  "leg-defined-term-glossary-sort": "leg-defined-term-glossary-sort",
  "leg-lia-three-part-test-audit": "leg-lia-three-part-test-audit",
  "leg-liability-cap-deviation": "leg-liability-cap-deviation",
  "leg-license-metric-normalize": "leg-license-metric-normalize",
  "leg-liquidated-damages-calc": "leg-liquidated-damages-calc",
  "leg-mechanics-lien-notice-ics": "leg-mechanics-lien-notice-ics",
  "leg-media-sync-license-matrix": "leg-media-sync-license-matrix",
  "leg-mfn-price-protect-extract": "leg-mfn-price-protect-extract",
  "leg-mhmda-health-auth-check": "leg-mhmda-health-auth-check",
  "leg-nonsolicit-scope-extract": "leg-nonsolicit-scope-extract",
  "leg-novation-assignment-audit": "leg-novation-assignment-audit",
  "leg-ocg-billing-guidelines-qa": "leg-ocg-billing-guidelines-qa",
  "leg-subcontracting-flowdown": "leg-subcontracting-flowdown"
}
REQ_FIELDS = {
  "bates-stamp-index-plan": [
    "start_no",
    "docs_n",
    "pages_n",
    "gaps_n"
  ],
  "contract-crossref-audit": [
    "refs_n",
    "res_ok",
    "exh_n",
    "exh_ok"
  ],
  "contract-defined-terms-lint": [
    "terms_n",
    "undef_n",
    "unused",
    "dups_n"
  ],
  "court-docket-deadlines": [
    "trigger_date",
    "rules_spec",
    "holidays"
  ],
  "lease-key-dates": [
    "rent_usd",
    "term_mo",
    "dep_usd",
    "not_d"
  ],
  "leg-ai-authorship-human-log": [
    "tot_ed",
    "hum_ed",
    "prompts",
    "min_bps"
  ],
  "leg-deed-metes-bounds-closure": [
    "perim_ft",
    "err_x",
    "err_y",
    "tol_in"
  ],
  "leg-defined-term-glossary-sort": [
    "terms_n",
    "sorted_n",
    "sec_ref",
    "miss_sec"
  ],
  "leg-lia-three-part-test-audit": [
    "purp_pt",
    "necs_pt",
    "bal_pt",
    "min_tot"
  ],
  "leg-liability-cap-deviation": [
    "req_k",
    "flr_k",
    "acv_k",
    "esc_k"
  ],
  "leg-license-metric-normalize": [
    "seats",
    "cores",
    "ratio_x",
    "cap_u"
  ],
  "leg-liquidated-damages-calc": [
    "late_d",
    "grace_d",
    "day_usd",
    "cap_usd"
  ],
  "leg-mechanics-lien-notice-ics": [
    "project_spec",
    "holidays"
  ],
  "leg-media-sync-license-matrix": [
    "terr_n",
    "term_yr",
    "tracks",
    "fee_tr"
  ],
  "leg-mfn-price-protect-extract": [
    "cust_p",
    "peer_p",
    "units",
    "look_d"
  ],
  "leg-mhmda-health-auth-check": [
    "flows_n",
    "auth_ok",
    "not_ok",
    "geof_n"
  ],
  "leg-nonsolicit-scope-extract": [
    "dur_mo",
    "max_mo",
    "carve_n",
    "geo_mi"
  ],
  "leg-novation-assignment-audit": [
    "ptys_n",
    "signed",
    "rel_ok",
    "obl_k"
  ],
  "leg-ocg-billing-guidelines-qa": [
    "tot_usd",
    "dis_usd",
    "lines_n",
    "blk_n"
  ],
  "leg-subcontracting-flowdown": [
    "subs_n",
    "cons_n",
    "flw_ok",
    "liab_n"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "bates-stamp-index-plan": [
    "docs_n",
    "gaps_n",
    "pages_n",
    "start_no"
  ],
  "contract-crossref-audit": [
    "exh_n",
    "exh_ok",
    "refs_n",
    "res_ok"
  ],
  "contract-defined-terms-lint": [
    "dups_n",
    "terms_n",
    "undef_n",
    "unused"
  ],
  "court-docket-deadlines": [
    "holidays",
    "rules_spec",
    "trigger_date"
  ],
  "lease-key-dates": [
    "dep_usd",
    "not_d",
    "rent_usd",
    "term_mo"
  ],
  "leg-ai-authorship-human-log": [
    "hum_ed",
    "min_bps",
    "prompts",
    "tot_ed"
  ],
  "leg-deed-metes-bounds-closure": [
    "err_x",
    "err_y",
    "perim_ft",
    "tol_in"
  ],
  "leg-defined-term-glossary-sort": [
    "miss_sec",
    "sec_ref",
    "sorted_n",
    "terms_n"
  ],
  "leg-lia-three-part-test-audit": [
    "bal_pt",
    "min_tot",
    "necs_pt",
    "purp_pt"
  ],
  "leg-liability-cap-deviation": [
    "acv_k",
    "esc_k",
    "flr_k",
    "req_k"
  ],
  "leg-license-metric-normalize": [
    "cap_u",
    "cores",
    "ratio_x",
    "seats"
  ],
  "leg-liquidated-damages-calc": [
    "cap_usd",
    "day_usd",
    "grace_d",
    "late_d"
  ],
  "leg-mechanics-lien-notice-ics": [
    "holidays",
    "project_spec"
  ],
  "leg-media-sync-license-matrix": [
    "fee_tr",
    "term_yr",
    "terr_n",
    "tracks"
  ],
  "leg-mfn-price-protect-extract": [
    "cust_p",
    "look_d",
    "peer_p",
    "units"
  ],
  "leg-mhmda-health-auth-check": [
    "auth_ok",
    "flows_n",
    "geof_n",
    "not_ok"
  ],
  "leg-nonsolicit-scope-extract": [
    "carve_n",
    "dur_mo",
    "geo_mi",
    "max_mo"
  ],
  "leg-novation-assignment-audit": [
    "obl_k",
    "ptys_n",
    "rel_ok",
    "signed"
  ],
  "leg-ocg-billing-guidelines-qa": [
    "blk_n",
    "dis_usd",
    "lines_n",
    "tot_usd"
  ],
  "leg-subcontracting-flowdown": [
    "cons_n",
    "flw_ok",
    "liab_n",
    "subs_n"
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
        "bat_idx": "bates-stamp-index-plan",
        "ctr_xrf": "contract-crossref-audit",
        "def_trm": "contract-defined-terms-lint",
        "frcp_dl": "court-docket-deadlines",
        "lse_dat": "lease-key-dates",
    }

    def fn_render_btx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["start_no"], 1, 1000000)
        dn = u.int_in(d["docs_n"], 1, 10000)
        pg = u.int_in(d["pages_n"], 1, 1000000)
        gn = u.int_in(d["gaps_n"], 0, 5000)
        if None in (sn, dn, pg, gn):
            return u.inv(tid, "bad_input")
        end = sn + pg - 1
        avg = u.div_he(pg, dn)
        return {
            "task_id": tid,
            "status": "valid",
            "end_no": end,
            "avg_pg": avg,
            "gap_free": gn == 0,
        }

    def fn_render_xrf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["refs_n"], 1, 10000)
        ro = u.int_in(d["res_ok"], 0, 10000)
        ex = u.int_in(d["exh_n"], 0, 500)
        eo = u.int_in(d["exh_ok"], 0, 500)
        if None in (rn, ro, ex, eo) or ro > rn or eo > ex:
            return u.inv(tid, "bad_input")
        brk = (rn - ro) + (ex - eo)
        rb = u.div_he(ro * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "broken_n": brk,
            "ref_bps": rb,
            "xref_ok": brk == 0,
        }

    def fn_render_dtr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["terms_n"], 1, 5000)
        ud = u.int_in(d["undef_n"], 0, 5000)
        un = u.int_in(d["unused"], 0, 5000)
        dp = u.int_in(d["dups_n"], 0, 500)
        if None in (tn, ud, un, dp) or un > tn:
            return u.inv(tid, "bad_input")
        iss = ud + un + dp
        ub = u.div_he((tn - un) * 10000, tn)
        return {
            "task_id": tid,
            "status": "valid",
            "issues_n": iss,
            "used_bps": ub,
            "lint_ok": iss == 0,
        }

    def fn_render_dkt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        base = u.parse_date(d["trigger_date"])
        if base is None:
            return u.inv(tid, "bad_input")
        rs = d["rules_spec"]
        hs = d["holidays"]
        for v in (rs, hs):
            if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
                return u.inv(tid, "bad_input")
            st = v.strip()
            if not st or len(st) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in st):
                return u.inv(tid, "bad_input")
        hol_set = set()
        if hs.strip() != "none":
            for tok in hs.strip().split("|"):
                hd = u.parse_date(tok.strip())
                if hd is None:
                    return u.inv(tid, "bad_input")
                hol_set.add(hd.toordinal())
        rows = []
        seen = set()
        adj = 0
        for seg in rs.strip().split(";"):
            rec = seg.strip()
            if not rec:
                return u.inv(tid, "bad_input")
            cols = rec.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            rc, os_, ms_ = cols[0].strip(), cols[1].strip(), cols[2].strip()
            if not rc or len(rc) > 32 or rc in seen or any(not (c.isalnum() or c in "_.-") for c in rc):
                return u.inv(tid, "bad_input")
            if not u.digits(os_) or not u.digits(ms_):
                return u.inv(tid, "bad_input")
            off, mail = int(os_), int(ms_)
            if not (1 <= off <= 365 and 0 <= mail <= 15):
                return u.inv(tid, "bad_input")
            seen.add(rc)
            o_ord = base.toordinal() + off + mail
            cur = o_ord
            while type(base).fromordinal(cur).weekday() >= 5 or cur in hol_set:
                cur += 1
            if cur != o_ord:
                adj += 1
            due_iso = type(base).fromordinal(cur).isoformat()
            rows.append((cur, rc, due_iso))
        if not (1 <= len(rows) <= 20):
            return u.inv(tid, "bad_input")
        rows.sort()
        ev = [f"VEVENT/{rc}/{iso.replace('-', '')}" for _, rc, iso in rows]
        return {
            "task_id": tid,
            "status": "valid",
            "event_count": len(rows),
            "adjusted_cnt": adj,
            "next_due": rows[0][2],
            "ics_pack": "BEGIN:VCALENDAR;VERSION:2.0;" + ";".join(ev) + ";END:VCALENDAR",
        }

    def fn_render_lsd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ru = u.int_in(d["rent_usd"], 100, 100000)
        tm = u.int_in(d["term_mo"], 1, 120)
        du = u.int_in(d["dep_usd"], 0, 200000)
        nd = u.int_in(d["not_d"], 10, 180)
        if None in (ru, tm, du, nd):
            return u.inv(tid, "bad_input")
        tot = ru * tm
        cap = ru * 2
        return {
            "task_id": tid,
            "status": "valid",
            "term_usd": tot,
            "dep_cap": cap,
            "dep_ok": du <= cap,
        }

    RENDER_FNS = {
        "bates-stamp-index-plan": fn_render_btx,
        "contract-crossref-audit": fn_render_xrf,
        "contract-defined-terms-lint": fn_render_dtr,
        "court-docket-deadlines": fn_render_dkt,
        "lease-key-dates": fn_render_lsd,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "ai_auth": "leg-ai-authorship-human-log",
        "met_cls": "leg-deed-metes-bounds-closure",
        "gls_srt": "leg-defined-term-glossary-sort",
        "lia_tst": "leg-lia-three-part-test-audit",
        "cap_dev": "leg-liability-cap-deviation",
    }

    def fn_render_aia(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        te = u.int_in(d["tot_ed"], 1, 10000)
        he = u.int_in(d["hum_ed"], 0, 10000)
        pr = u.int_in(d["prompts"], 0, 5000)
        mb = u.int_in(d["min_bps"], 1000, 9000)
        if None in (te, he, pr, mb) or he > te:
            return u.inv(tid, "bad_input")
        hb = u.div_he(he * 10000, te)
        ai = te - he
        return {
            "task_id": tid,
            "status": "valid",
            "hum_bps": hb,
            "ai_ed": ai,
            "hum_dom": hb >= mb,
        }

    def fn_render_mtb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pf = u.int_in(d["perim_ft"], 10, 1000000)
        ex = u.int_in(d["err_x"], 0, 10000)
        ey = u.int_in(d["err_y"], 0, 10000)
        ti = u.int_in(d["tol_in"], 1, 5000)
        if None in (pf, ex, ey, ti):
            return u.inv(tid, "bad_input")
        mis = ex + ey
        rat = u.div_he(pf * 12, mis) if mis > 0 else 999999
        return {
            "task_id": tid,
            "status": "valid",
            "mis_in": mis,
            "cls_rat": rat,
            "closed": mis <= ti,
        }

    def fn_render_gls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["terms_n"], 1, 5000)
        sn = u.int_in(d["sorted_n"], 0, 5000)
        sr = u.int_in(d["sec_ref"], 0, 5000)
        ms = u.int_in(d["miss_sec"], 0, 5000)
        if None in (tn, sn, sr, ms) or sn > tn or sr > tn:
            return u.inv(tid, "bad_input")
        out_n = tn - sn
        rb = u.div_he(sr * 10000, tn)
        return {
            "task_id": tid,
            "status": "valid",
            "unsorted": out_n,
            "ref_bps": rb,
            "gloss_ok": out_n == 0 and ms == 0,
        }

    def fn_render_lia(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pp = u.int_in(d["purp_pt"], 0, 100)
        np = u.int_in(d["necs_pt"], 0, 100)
        bp = u.int_in(d["bal_pt"], 0, 100)
        mt = u.int_in(d["min_tot"], 50, 300)
        if None in (pp, np, bp, mt):
            return u.inv(tid, "bad_input")
        tot = pp + np + bp
        avg = u.div_he(tot, 3)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_pts": tot,
            "avg_pts": avg,
            "lia_pass": tot >= mt and pp >= 50 and np >= 50 and bp >= 50,
        }

    def fn_render_cpd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rk = u.int_in(d["req_k"], 1, 10000000)
        fk = u.int_in(d["flr_k"], 1, 10000000)
        ak = u.int_in(d["acv_k"], 1, 10000000)
        ek = u.int_in(d["esc_k"], 1, 10000000)
        if None in (rk, fk, ak, ek):
            return u.inv(tid, "bad_input")
        gap = max(0, fk - rk)
        mb = u.div_he(rk * 10000, ak)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_k": gap,
            "acv_bps": mb,
            "needs_esc": gap > 0 and gap >= ek,
        }

    RENDER_FNS = {
        "leg-ai-authorship-human-log": fn_render_aia,
        "leg-deed-metes-bounds-closure": fn_render_mtb,
        "leg-defined-term-glossary-sort": fn_render_gls,
        "leg-lia-three-part-test-audit": fn_render_lia,
        "leg-liability-cap-deviation": fn_render_cpd,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "lic_met": "leg-license-metric-normalize",
        "liq_dmg": "leg-liquidated-damages-calc",
        "mch_lin": "leg-mechanics-lien-notice-ics",
        "med_syn": "leg-media-sync-license-matrix",
        "mfn_prc": "leg-mfn-price-protect-extract",
    }

    def fn_render_lmc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["seats"], 1, 100000)
        cr = u.int_in(d["cores"], 1, 100000)
        rx = u.int_in(d["ratio_x"], 1, 64)
        cu = u.int_in(d["cap_u"], 1, 1000000)
        if None in (st, cr, rx, cu):
            return u.inv(tid, "bad_input")
        eq_u = seats_u = st + cr * rx
        ov = max(0, eq_u - cu)
        return {
            "task_id": tid,
            "status": "valid",
            "norm_u": eq_u,
            "over_u": ov,
            "in_cap": ov == 0,
        }

    def fn_render_ldm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["late_d"], 0, 1000)
        gd = u.int_in(d["grace_d"], 0, 180)
        du = u.int_in(d["day_usd"], 10, 500000)
        cu = u.int_in(d["cap_usd"], 100, 10000000)
        if None in (ld, gd, du, cu):
            return u.inv(tid, "bad_input")
        ch_d = max(0, ld - gd)
        raw = ch_d * du
        dmg = min(raw, cu)
        return {
            "task_id": tid,
            "status": "valid",
            "chg_days": ch_d,
            "dmg_usd": dmg,
            "capped": raw > cu,
        }

    def fn_render_mln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ps = d["project_spec"]
        hs = d["holidays"]
        for v in (ps, hs):
            if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
                return u.inv(tid, "bad_input")
            st = v.strip()
            if not st or len(st) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in st):
                return u.inv(tid, "bad_input")
        hol_set = set()
        if hs.strip() != "none":
            for tok in hs.strip().split("|"):
                hd = u.parse_date(tok.strip())
                if hd is None:
                    return u.inv(tid, "bad_input")
                hol_set.add(hd.toordinal())
        kv = {}
        for seg in ps.strip().split(";"):
            ent = seg.strip()
            if not ent or "=" not in ent:
                return u.inv(tid, "bad_input")
            k, v = ent.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"project", "first_furnish", "completion", "prelim_days", "lien_days"}:
            return u.inv(tid, "bad_input")
        proj = kv["project"]
        if len(proj) > 40 or any(not (c.isalnum() or c in "-_") for c in proj):
            return u.inv(tid, "bad_input")
        ff = u.parse_date(kv["first_furnish"])
        comp = u.parse_date(kv["completion"])
        if ff is None or comp is None or comp.toordinal() < ff.toordinal():
            return u.inv(tid, "bad_input")
        if not u.digits(kv["prelim_days"]) or not u.digits(kv["lien_days"]):
            return u.inv(tid, "bad_input")
        pd, ld = int(kv["prelim_days"]), int(kv["lien_days"])
        if not (10 <= pd <= 120 and 30 <= ld <= 365):
            return u.inv(tid, "bad_input")
        adj = 0
        p_raw = ff.toordinal() + pd
        p_fin = p_raw
        while type(ff).fromordinal(p_fin).weekday() >= 5 or p_fin in hol_set:
            p_fin += 1
        if p_fin != p_raw:
            adj += 1
        l_raw = comp.toordinal() + ld
        l_fin = l_raw
        while type(comp).fromordinal(l_fin).weekday() >= 5 or l_fin in hol_set:
            l_fin += 1
        if l_fin != l_raw:
            adj += 1
        p_iso = type(ff).fromordinal(p_fin).isoformat()
        l_iso = type(comp).fromordinal(l_fin).isoformat()
        return {
            "task_id": tid,
            "status": "valid",
            "prelim_due": p_iso,
            "lien_due": l_iso,
            "adjusted_cnt": adj,
            "ics_pack": f"BEGIN:VCALENDAR;VERSION:2.0;VEVENT/{proj}-PRELIM/{p_iso.replace('-', '')};VEVENT/{proj}-LIEN/{l_iso.replace('-', '')};END:VCALENDAR",
        }

    def fn_render_msy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["terr_n"], 1, 250)
        ty = u.int_in(d["term_yr"], 1, 50)
        tr = u.int_in(d["tracks"], 1, 500)
        ft = u.int_in(d["fee_tr"], 50, 100000)
        if None in (tn, ty, tr, ft):
            return u.inv(tid, "bad_input")
        tot = tr * ft
        per_yr = u.div_he(tot, ty)
        return {
            "task_id": tid,
            "status": "valid",
            "total_usd": tot,
            "yr_usd": per_yr,
            "worldwide": tn >= 190,
        }

    def fn_render_mfn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cp = u.int_in(d["cust_p"], 10, 1000000)
        pp = u.int_in(d["peer_p"], 10, 1000000)
        un = u.int_in(d["units"], 1, 100000)
        ld = u.int_in(d["look_d"], 30, 730)
        if None in (cp, pp, un, ld):
            return u.inv(tid, "bad_input")
        gap = max(0, cp - pp)
        reb = gap * un
        return {
            "task_id": tid,
            "status": "valid",
            "unit_gap": gap,
            "reb_usd": reb,
            "mfn_trig": gap > 0,
        }

    RENDER_FNS = {
        "leg-license-metric-normalize": fn_render_lmc,
        "leg-liquidated-damages-calc": fn_render_ldm,
        "leg-mechanics-lien-notice-ics": fn_render_mln,
        "leg-media-sync-license-matrix": fn_render_msy,
        "leg-mfn-price-protect-extract": fn_render_mfn,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "mhm_chk": "leg-mhmda-health-auth-check",
        "non_sol": "leg-nonsolicit-scope-extract",
        "nov_asg": "leg-novation-assignment-audit",
        "ocg_bil": "leg-ocg-billing-guidelines-qa",
        "sub_flw": "leg-subcontracting-flowdown",
    }

    def fn_render_mhm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["flows_n"], 1, 500)
        ao = u.int_in(d["auth_ok"], 0, 500)
        no = u.int_in(d["not_ok"], 0, 500)
        gf = u.int_in(d["geof_n"], 0, 500)
        if None in (fn, ao, no, gf) or ao > fn or no > fn:
            return u.inv(tid, "bad_input")
        ms = fn - ao
        ab = u.div_he(ao * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_auth": ms,
            "auth_bps": ab,
            "mhmda_ok": ms == 0 and no == fn and gf == 0,
        }

    def fn_render_nsl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dm = u.int_in(d["dur_mo"], 1, 120)
        mm = u.int_in(d["max_mo"], 6, 60)
        cn = u.int_in(d["carve_n"], 0, 50)
        gm = u.int_in(d["geo_mi"], 1, 5000)
        if None in (dm, mm, cn, gm):
            return u.inv(tid, "bad_input")
        ov = max(0, dm - mm)
        return {
            "task_id": tid,
            "status": "valid",
            "over_mo": ov,
            "has_crv": cn >= 1,
            "scope_ok": ov == 0 and cn >= 1,
        }

    def fn_render_nov(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pn = u.int_in(d["ptys_n"], 2, 20)
        sg = u.int_in(d["signed"], 0, 20)
        ro = u.int_in(d["rel_ok"], 0, 20)
        ok = u.int_in(d["obl_k"], 1, 10000000)
        if None in (pn, sg, ro, ok) or sg > pn:
            return u.inv(tid, "bad_input")
        ms = pn - sg
        sb = u.div_he(sg * 10000, pn)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_sig": ms,
            "sig_bps": sb,
            "nov_ok": ms == 0 and ro >= 1,
        }

    def fn_render_ocg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tu = u.int_in(d["tot_usd"], 100, 10000000)
        du = u.int_in(d["dis_usd"], 0, 10000000)
        ln = u.int_in(d["lines_n"], 1, 50000)
        bn = u.int_in(d["blk_n"], 0, 50000)
        if None in (tu, du, ln, bn) or du > tu or bn > ln:
            return u.inv(tid, "bad_input")
        net = tu - du
        db = u.div_he(du * 10000, tu)
        return {
            "task_id": tid,
            "status": "valid",
            "net_usd": net,
            "dis_bps": db,
            "ocg_ok": du == 0 and bn == 0,
        }

    def fn_render_sbf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["subs_n"], 1, 500)
        cn = u.int_in(d["cons_n"], 0, 500)
        fo = u.int_in(d["flw_ok"], 0, 500)
        ln = u.int_in(d["liab_n"], 0, 500)
        if None in (sn, cn, fo, ln) or cn > sn or fo > sn or ln > sn:
            return u.inv(tid, "bad_input")
        ms = sn - fo
        fb = u.div_he(fo * 10000, sn)
        return {
            "task_id": tid,
            "status": "valid",
            "miss_flw": ms,
            "flw_bps": fb,
            "flow_ok": cn == sn and fo == sn and ln == sn,
        }

    RENDER_FNS = {
        "leg-mhmda-health-auth-check": fn_render_mhm,
        "leg-nonsolicit-scope-extract": fn_render_nsl,
        "leg-novation-assignment-audit": fn_render_nov,
        "leg-ocg-billing-guidelines-qa": fn_render_ocg,
        "leg-subcontracting-flowdown": fn_render_sbf,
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
