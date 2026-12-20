#!/usr/bin/env python3
"""Deterministic renderer for leg-oem-royalty-schedule."""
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
  "leg-oem-royalty-schedule": "leg-oem-royalty-schedule",
  "leg-officer-director-slate-qa": "leg-officer-director-slate-qa",
  "leg-option-pool-shuffle-calc": "leg-option-pool-shuffle-calc",
  "leg-order-precedence-check": "leg-order-precedence-check",
  "leg-oscola-uk-eu-cite-norm": "leg-oscola-uk-eu-cite-norm",
  "leg-oss-copyleft-warranty": "leg-oss-copyleft-warranty",
  "leg-patent-aia102-cutoff-audit": "leg-patent-aia102-cutoff-audit",
  "leg-patent-antecedent-lint": "leg-patent-antecedent-lint",
  "leg-patent-family-priority-td": "leg-patent-family-priority-td",
  "leg-patent-fto-claim-chart": "leg-patent-fto-claim-chart",
  "leg-redaction-log-completeness": "leg-redaction-log-completeness",
  "leg-redline-numeric-delta": "leg-redline-numeric-delta",
  "leg-redline-theme-consolidate": "leg-redline-theme-consolidate",
  "leg-referral-payout-rules": "leg-referral-payout-rules",
  "leg-reseller-territory-audit": "leg-reseller-territory-audit",
  "leg-saas-order-form-acv": "leg-saas-order-form-acv",
  "leg-saas-overage-rate-check": "leg-saas-overage-rate-check",
  "leg-safe-cap-discount-convert": "leg-safe-cap-discount-convert",
  "leg-scc-2021-module-select": "leg-scc-2021-module-select",
  "leg-search-term-syntax-lint": "leg-search-term-syntax-lint"
}
REQ_FIELDS = {
  "leg-oem-royalty-schedule": [
    "brand",
    "owner",
    "royalty_basis",
    "royalty_bp",
    "report_days",
    "min_commit_cents"
  ],
  "leg-officer-director-slate-qa": [
    "co",
    "ro",
    "cd",
    "rd",
    "st",
    "en"
  ],
  "leg-option-pool-shuffle-calc": [
    "pre_money_cents",
    "investment_cents",
    "existing_shares",
    "target_pool_bp"
  ],
  "leg-order-precedence-check": [
    "docs",
    "edges"
  ],
  "leg-oscola-uk-eu-cite-norm": [
    "case_name",
    "neutral_year",
    "court",
    "neutral_num",
    "report",
    "report_year",
    "volume",
    "page"
  ],
  "leg-oss-copyleft-warranty": [
    "clause_text",
    "sbom_cadence_days",
    "cure_days"
  ],
  "leg-patent-aia102-cutoff-audit": [
    "effective_filing_date"
  ],
  "leg-patent-antecedent-lint": [
    "claims_text"
  ],
  "leg-patent-family-priority-td": [
    "patents",
    "td"
  ],
  "leg-patent-fto-claim-chart": [
    "limitations",
    "evidence"
  ],
  "leg-redaction-log-completeness": [
    "pages",
    "log"
  ],
  "leg-redline-numeric-delta": [
    "pairs"
  ],
  "leg-redline-theme-consolidate": [
    "comments"
  ],
  "leg-referral-payout-rules": [
    "partner",
    "fee_bp",
    "reg_days",
    "trigger",
    "clawback_days",
    "tail_months",
    "start"
  ],
  "leg-reseller-territory-audit": [
    "partner",
    "exclusive",
    "non_exclusive",
    "discount_bp",
    "min_quota_cents",
    "carve_outs"
  ],
  "leg-saas-order-form-acv": [
    "sku",
    "unit_cents",
    "seats",
    "term_months",
    "uplift_bp",
    "cap_bp"
  ],
  "leg-saas-overage-rate-check": [
    "quota",
    "used",
    "tiers"
  ],
  "leg-safe-cap-discount-convert": [
    "pre_money_shares",
    "investment_cents",
    "post_money_cap_cents",
    "discount_bp",
    "series_a_price_cents"
  ],
  "leg-scc-2021-module-select": [
    "flows"
  ],
  "leg-search-term-syntax-lint": [
    "terms"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-oem-royalty-schedule": [
    "brand",
    "min_commit_cents",
    "owner",
    "report_days",
    "royalty_basis",
    "royalty_bp"
  ],
  "leg-officer-director-slate-qa": [
    "cd",
    "co",
    "en",
    "rd",
    "ro",
    "st"
  ],
  "leg-option-pool-shuffle-calc": [
    "existing_shares",
    "investment_cents",
    "pre_money_cents",
    "target_pool_bp"
  ],
  "leg-order-precedence-check": [
    "docs",
    "edges"
  ],
  "leg-oscola-uk-eu-cite-norm": [
    "case_name",
    "court",
    "neutral_num",
    "neutral_year",
    "page",
    "pinpoint",
    "report",
    "report_year",
    "volume"
  ],
  "leg-oss-copyleft-warranty": [
    "clause_text",
    "cure_days",
    "sbom_cadence_days"
  ],
  "leg-patent-aia102-cutoff-audit": [
    "effective_filing_date",
    "prior_art_csv",
    "prior_art_rows"
  ],
  "leg-patent-antecedent-lint": [
    "claims_text"
  ],
  "leg-patent-family-priority-td": [
    "patents",
    "td"
  ],
  "leg-patent-fto-claim-chart": [
    "evidence",
    "limitations"
  ],
  "leg-redaction-log-completeness": [
    "log",
    "log_csv",
    "pages"
  ],
  "leg-redline-numeric-delta": [
    "pairs"
  ],
  "leg-redline-theme-consolidate": [
    "comments"
  ],
  "leg-referral-payout-rules": [
    "clawback_days",
    "fee_bp",
    "partner",
    "reg_days",
    "start",
    "tail_months",
    "trigger"
  ],
  "leg-reseller-territory-audit": [
    "carve_outs",
    "discount_bp",
    "exclusive",
    "min_quota_cents",
    "non_exclusive",
    "partner"
  ],
  "leg-saas-order-form-acv": [
    "acv_quoted_cents",
    "cap_bp",
    "seats",
    "sku",
    "tcv_quoted_cents",
    "term_months",
    "unit_cents",
    "uplift_bp"
  ],
  "leg-saas-overage-rate-check": [
    "billed_cents",
    "quota",
    "tiers",
    "used"
  ],
  "leg-safe-cap-discount-convert": [
    "discount_bp",
    "investment_cents",
    "post_money_cap_cents",
    "pre_money_shares",
    "series_a_price_cents"
  ],
  "leg-scc-2021-module-select": [
    "flows"
  ],
  "leg-search-term-syntax-lint": [
    "terms"
  ]
}.items()}
CSV_MODES = {
  "leg-patent-aia102-cutoff-audit": [
    "prior_art_rows",
    "prior_art_csv"
  ],
  "leg-redaction-log-completeness": [
    "log",
    "log_csv"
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
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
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
            miss.append(jf)
            if cf in req and cf not in miss:
                miss.append(cf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_oem(tid, d, u):
        req = ("brand", "owner", "royalty_basis", "royalty_bp", "report_days", "min_commit_cents")
        allowed = {"brand", "owner", "royalty_basis", "royalty_bp", "report_days", "min_commit_cents"}
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(allowed):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        brand = u.str_id(d.get("brand"), 60)
        owner = u.str_id(d.get("owner"), 60)
        if brand is None or owner is None:
            return u.inv(tid, "bad_name")
        basis = d.get("royalty_basis")
        if type(basis) is not str or basis not in ("unit", "net_revenue"):
            return u.inv(tid, "bad_basis")
        bp = u.int_in(d.get("royalty_bp"), 0, 10000)
        if bp is None:
            return u.inv(tid, "bad_pct")
        days = u.int_in(d.get("report_days"), 1, 365)
        if days is None:
            return u.inv(tid, "bad_days")
        cents = u.int_in(d.get("min_commit_cents"), 0, 10 ** 12)
        if cents is None:
            return u.inv(tid, "bad_cents")
        label = str(bp // 100) + "." + ("%02d" % (bp % 100)) + "%"
        return {"task_id": tid, "status": "valid", "brand": brand,
                "trademark_attribution": brand + " is a trademark of " + owner,
                "royalty_basis": basis, "royalty_pct_bp": bp, "royalty_pct_label": label,
                "quarterly_report_deadline_days": days,
                "minimum_annual_commitment_cents": cents}

    def fn_render_officer(tid, d, u):
        req = ("co", "ro", "cd", "rd", "st", "en")
        allowed = {"co", "ro", "cd", "rd", "st", "en"}
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(allowed):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        st = u.parse_date(d.get("st"))
        en = u.parse_date(d.get("en"))
        if st is None or en is None or en <= st:
            return u.inv(tid, "bad_term")
        days = (en - st).days
        if days > 3660:
            return u.inv(tid, "bad_term")
        maps = []
        for raw in (d.get("co"), d.get("ro")):
            if type(raw) is not list or not (1 <= len(raw) <= 10):
                return u.inv(tid, "bad_slate")
            mp = {}
            for el in raw:
                if type(el) is not dict or set(el.keys()) != {"n", "r"}:
                    return u.inv(tid, "bad_slate")
                nm = u.str_id(el.get("n"), 50)
                rl = u.str_id(el.get("r"), 20)
                if nm is None or rl is None or rl not in ("CEO", "CFO", "Secretary"):
                    return u.inv(tid, "bad_slate")
                if rl in mp or nm in mp.values():
                    return u.inv(tid, "bad_slate")
                mp[rl] = nm
            if len(mp) != 3:
                return u.inv(tid, "bad_slate")
            maps.append(mp)
        dsets = []
        for raw in (d.get("cd"), d.get("rd")):
            if type(raw) is not list or not (1 <= len(raw) <= 20):
                return u.inv(tid, "bad_slate")
            seen = set()
            for x in raw:
                nm = u.str_id(x, 50)
                if nm is None or nm in seen:
                    return u.inv(tid, "bad_slate")
                seen.add(nm)
            dsets.append(seen)
        if maps[0] != maps[1] or dsets[0] != dsets[1]:
            return u.inv(tid, "mismatch")
        return {"task_id": tid, "status": "valid", "ceo": maps[0]["CEO"], "cfo": maps[0]["CFO"],
                "secretary": maps[0]["Secretary"], "directors": sorted(dsets[0]),
                "term_days": days, "officer_roster_match": True, "director_roster_match": True}

    def fn_render_pool(tid, d, u):
        req = ("pre_money_cents", "investment_cents", "existing_shares", "target_pool_bp")
        allowed = {"pre_money_cents", "investment_cents", "existing_shares", "target_pool_bp"}
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(allowed):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        v = u.int_in(d.get("pre_money_cents"), 1, 10 ** 15)
        if v is None:
            return u.inv(tid, "bad_val")
        inv = u.int_in(d.get("investment_cents"), 1, 10 ** 15)
        if inv is None:
            return u.inv(tid, "bad_inv")
        shares = u.int_in(d.get("existing_shares"), 1, 10 ** 12)
        if shares is None:
            return u.inv(tid, "bad_shares")
        bp = u.int_in(d.get("target_pool_bp"), 1, 9999)
        if bp is None:
            return u.inv(tid, "bad_pool")
        total = v + inv
        den = 10000 * v - bp * total
        if den <= 0:
            return u.inv(tid, "pool_high")
        pool = u.div_he(bp * shares * total, den)
        price = u.div_he(v * 100, shares + pool)
        series = u.div_he(inv * (shares + pool), v)
        return {"task_id": tid, "status": "valid", "option_pool_top_up_shares": pool,
                "series_shares": series, "price_per_share_centicents": price,
                "post_money_cents": total, "existing_shares": shares, "target_pool_bp": bp}

    def fn_render_order(tid, d, u):
        req = ("docs", "edges")
        allowed = {"docs", "edges"}
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(allowed):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        raw_docs = d.get("docs")
        if type(raw_docs) is not list or not (1 <= len(raw_docs) <= 12):
            return u.inv(tid, "bad_docs")
        docs = []
        dset = set()
        for x in raw_docs:
            t = u.str_id(x, 60)
            if t is None or t in dset:
                return u.inv(tid, "bad_docs")
            dset.add(t)
            docs.append(t)
        raw_edges = d.get("edges")
        if type(raw_edges) is not list or len(raw_edges) > 40:
            return u.inv(tid, "bad_edges")
        edges = []
        eset = set()
        for el in raw_edges:
            if type(el) is not dict or set(el.keys()) != {"h", "l"}:
                return u.inv(tid, "bad_edges")
            h = u.str_id(el.get("h"), 60)
            l = u.str_id(el.get("l"), 60)
            if h is None or l is None or h == l or h not in dset or l not in dset:
                return u.inv(tid, "bad_edges")
            pair = (h, l)
            if pair not in eset:
                eset.add(pair)
                edges.append(pair)
        for h, l in edges:
            if (l, h) in eset:
                return u.inv(tid, "conflict")
        indeg = {x: 0 for x in docs}
        adj = {x: [] for x in docs}
        for h, l in edges:
            adj[h].append(l)
            indeg[l] += 1
        order = []
        placed = set()
        while len(order) < len(docs):
            pick = None
            for x in docs:
                if x not in placed and indeg[x] == 0:
                    pick = x
                    break
            if pick is None:
                return u.inv(tid, "cycle")
            placed.add(pick)
            order.append(pick)
            for y in adj[pick]:
                indeg[y] -= 1
        return {"task_id": tid, "status": "valid", "precedence": order,
                "document_count": len(docs), "conflict_rule": "higher_precedence_controls",
                "acyclic": True}

    def fn_render_oscola(tid, d, u):
        req = ("case_name", "neutral_year", "court", "neutral_num", "report", "report_year", "volume", "page")
        allowed = set(req) | {"pinpoint"}
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict or not set(d.keys()).issubset(allowed):
            return u.inv(tid, "bad_shape")
        miss = [k for k in req if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        name = u.str_id(d.get("case_name"), 120)
        if name is None:
            return u.inv(tid, "bad_case")
        court = d.get("court")
        if type(court) is not str or court not in ("UKSC", "UKHL", "EWCA Civ", "EWCA Crim", "EWHC"):
            return u.inv(tid, "bad_case")
        ny = u.int_in(d.get("neutral_year"), 1900, 2100)
        nn = u.int_in(d.get("neutral_num"), 1, 99999)
        if ny is None or nn is None:
            return u.inv(tid, "bad_case")
        report = d.get("report")
        if type(report) is not str or report not in ("AC", "WLR", "All ER", "QB", "none"):
            return u.inv(tid, "bad_report")
        ry = u.int_in(d.get("report_year"), 1900, 2100)
        vol = u.int_in(d.get("volume"), 0, 999)
        pg = u.int_in(d.get("page"), 0, 99999)
        if ry is None or vol is None or pg is None:
            return u.inv(tid, "bad_report")
        if report == "none":
            if vol != 0 or pg != 0:
                return u.inv(tid, "bad_report")
        elif pg < 1:
            return u.inv(tid, "bad_report")
        pin = d.get("pinpoint") if "pinpoint" in d else None
        if pin is not None:
            if type(pin) is not str:
                return u.inv(tid, "bad_pin")
            if pin == "":
                pin = None
            else:
                pv = u.str_id(pin, 40)
                if pv is None or pv.endswith("."):
                    return u.inv(tid, "bad_pin")
                pin = pv
        neutral = "[" + str(ny) + "] " + court + " " + str(nn)
        if report == "none":
            law = ""
            style = "none"
        elif vol > 0:
            law = "[" + str(ry) + "] " + str(vol) + " " + report + " " + str(pg)
            style = "square"
        else:
            law = "(" + str(ry) + ") " + report + " " + str(pg)
            style = "round"
        cite = name + " " + neutral
        if law:
            cite = cite + ", " + law
        if pin:
            cite = cite + ", " + pin
        return {"task_id": tid, "status": "valid", "citation": cite,
                "neutral_citation": neutral, "law_report_citation": law,
                "bracket_style": style, "pinpoint": pin if pin else ""}

    RENDER_FNS = {
        "leg-oem-royalty-schedule": fn_render_oem,
        "leg-officer-director-slate-qa": fn_render_officer,
        "leg-option-pool-shuffle-calc": fn_render_pool,
        "leg-order-precedence-check": fn_render_order,
        "leg-oscola-uk-eu-cite-norm": fn_render_oscola,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_oss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        req = ("clause_text", "sbom_cadence_days", "cure_days")
        miss = [k for k in req if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "")]
        if miss:
            return u.need(tid, miss)
        txt = d["clause_text"]
        if not isinstance(txt, str) or len(txt) > 2000:
            return u.inv(tid, "bad_clause_text")
        cad = u.int_in(d["sbom_cadence_days"], 1, 365)
        if cad is None:
            return u.inv(tid, "bad_sbom_cadence_days")
        cure = u.int_in(d["cure_days"], 0, 180)
        if cure is None:
            return u.inv(tid, "bad_cure_days")
        up = txt.upper()
        for ch in ",;()[]/":
            up = up.replace(ch, " ")
        fams = set()
        for tok in up.split():
            if tok.startswith("AGPL"):
                fams.add("AGPL")
            elif tok.startswith("LGPL"):
                fams.add("LGPL")
            elif tok.startswith("GPL"):
                fams.add("GPL")
        banned = sorted(fams)
        sbom = ("SBOM" in up) or ("SOFTWARE BILL OF MATERIALS" in up)
        warranty = ("WARRANT" in up) or ("REPRESENT" in up)
        return {"task_id": tid, "status": "valid", "banned_families": banned, "sbom_obligation": sbom, "sbom_cadence_days": cad, "representation_warranty": warranty, "remediation_sla_days": cure, "decision": "prohibited" if banned else "clear"}

    def fn_render_aia(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        if "effective_filing_date" not in d or d["effective_filing_date"] is None or (isinstance(d["effective_filing_date"], str) and d["effective_filing_date"].strip() == ""):
            return u.need(tid, ["effective_filing_date"])
        eff = u.parse_date(d["effective_filing_date"])
        if eff is None or eff.year <= 1:
            return u.inv(tid, "bad_effective_date")
        has_csv = "prior_art_csv" in d and d["prior_art_csv"] is not None and not (isinstance(d["prior_art_csv"], str) and d["prior_art_csv"].strip() == "")
        has_rows = "prior_art_rows" in d and d["prior_art_rows"] is not None and d["prior_art_rows"] != []
        if not has_csv and not has_rows:
            return u.need(tid, ["prior_art_csv"])
        parsed = []
        if has_csv:
            raw = d["prior_art_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_prior_art_csv")
            table = u.parse_csv(raw, ("ref_id", "date", "origin", "published", "weight"), 50)
            if table is None:
                return u.inv(tid, "bad_prior_art_csv")
            for r in table:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_prior_art_row")
                rid = u.str_id(r[0], 40)
                dt = u.parse_date(r[1])
                org = r[2]
                if org != "inventor" and org != "third_party":
                    return u.inv(tid, "bad_prior_art_row")
                pub = u.csv_bool(r[3])
                wt = u.csv_int(r[4], 0, 1000)
                if rid is None or dt is None or pub is None or wt is None:
                    return u.inv(tid, "bad_prior_art_row")
                parsed.append((rid, dt, org, pub, wt))
        else:
            arr = d["prior_art_rows"]
            if not isinstance(arr, list) or len(arr) > 50:
                return u.inv(tid, "bad_prior_art_rows")
            for r in arr:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_prior_art_row")
                rid = u.str_id(r.get("ref_id"), 40)
                dt = u.parse_date(r.get("date"))
                org = r.get("origin")
                if org != "inventor" and org != "third_party":
                    return u.inv(tid, "bad_prior_art_row")
                pub = r.get("published")
                if not isinstance(pub, bool):
                    return u.inv(tid, "bad_prior_art_row")
                wt = u.int_in(r.get("weight"), 0, 1000)
                if rid is None or dt is None or wt is None:
                    return u.inv(tid, "bad_prior_art_row")
                parsed.append((rid, dt, org, pub, wt))
        try:
            cutoff = eff.replace(year=eff.year - 1)
        except ValueError:
            cutoff = eff.replace(year=eff.year - 1, day=28)
        out = []
        pa = ge = af = pubc = wsum = 0
        for rid, dt, org, pub, wt in parsed:
            wsum += wt
            if pub:
                pubc += 1
            if dt > eff:
                b = "after_filing"
                af += 1
            elif dt < cutoff:
                b = "prior_art_102a"
                pa += 1
            elif org == "inventor":
                b = "grace_excepted"
                ge += 1
            else:
                b = "prior_art_102a"
                pa += 1
            out.append({"ref_id": rid, "bucket": b})
        return {"task_id": tid, "status": "valid", "effective_filing_date": eff.isoformat(), "grace_cutoff_date": cutoff.isoformat(), "rows": out, "prior_art_count": pa, "grace_excepted_count": ge, "after_filing_count": af, "weight_total": wsum, "published_count": pubc, "overall": "prior_art_hit" if pa > 0 else "clear"}

    def fn_render_ante(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        if "claims_text" not in d or d["claims_text"] is None or (isinstance(d["claims_text"], str) and d["claims_text"].strip() == ""):
            return u.need(tid, ["claims_text"])
        txt = d["claims_text"]
        if not isinstance(txt, str) or len(txt) > 4000:
            return u.inv(tid, "bad_claims_text")
        lines = [x.strip() for x in txt.splitlines() if x.strip() != ""]
        if len(lines) == 0 or len(lines) > 100:
            return u.inv(tid, "bad_claims_text")
        claims = {}
        for line in lines:
            if ":" not in line:
                return u.inv(tid, "bad_claim_line")
            left, body = line.split(":", 1)
            left = left.strip()
            if len(left) == 0 or len(left) > 4 or not all("0" <= c <= "9" for c in left):
                return u.inv(tid, "bad_claim_line")
            num = int(left)
            if num < 1:
                return u.inv(tid, "bad_claim_line")
            if num in claims:
                return u.inv(tid, "duplicate_claim")
            if body.strip() == "":
                return u.inv(tid, "bad_claim_line")
            words = body.lower()
            for ch in ",;:.()[]/":
                words = words.replace(ch, " ")
            toks = words.split()
            intro = set()
            defs = []
            i = 0
            while i + 1 < len(toks):
                w = toks[i]
                nxt = toks[i + 1]
                if w == "a" or w == "an":
                    if nxt.isalpha():
                        intro.add(nxt)
                if w == "the" or w == "said":
                    if nxt.isalpha():
                        defs.append(nxt)
                i += 1
            parent = None
            j = 0
            while j + 1 < len(toks):
                if toks[j] == "claim":
                    nxt = toks[j + 1]
                    if len(nxt) > 0 and len(nxt) <= 4 and all("0" <= c <= "9" for c in nxt):
                        parent = int(nxt)
                        break
                j += 1
            if parent is not None:
                if parent < 1 or parent >= num or parent not in claims:
                    return u.inv(tid, "bad_dependency")
            claims[num] = (parent, intro, defs)
        avail = {}
        violations = []
        for num in sorted(claims):
            parent, intro, defs = claims[num]
            if parent is None:
                pool = set(intro)
            else:
                pool = set(avail[parent])
                pool.update(intro)
            avail[num] = pool
            for term in sorted(set(defs)):
                if term not in pool:
                    violations.append({"claim": num, "term": term, "kind": "missing_antecedent"})
        violations.sort(key=lambda x: (x["claim"], x["term"]))
        orphan = sorted(set(x["term"] for x in violations))
        return {"task_id": tid, "status": "valid", "claim_count": len(claims), "violations": violations, "orphan_terms": orphan, "missing_count": len(violations), "result": "pass" if len(violations) == 0 else "fail"}

    def fn_render_family(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        miss = [k for k in ("patents", "td") if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "")]
        if miss:
            return u.need(tid, miss)
        ps = d["patents"]
        ds = d["td"]
        if not isinstance(ps, list) or len(ps) == 0 or len(ps) > 50:
            return u.inv(tid, "bad_patents")
        if not isinstance(ds, list) or len(ds) > 50:
            return u.inv(tid, "bad_disclaimers")
        info = {}
        for item in ps:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_patent_row")
            pid = u.str_id(item.get("id"), 40)
            par = item.get("par")
            if par is None:
                par = ""
            if not isinstance(par, str) or len(par.strip()) > 40:
                return u.inv(tid, "bad_patent_row")
            par = par.strip()
            fd = u.parse_date(item.get("fd"))
            gd = u.parse_date(item.get("gd"))
            ow = u.str_id(item.get("ow"), 60)
            if pid is None or fd is None or gd is None or ow is None:
                return u.inv(tid, "bad_patent_row")
            if fd > gd:
                return u.inv(tid, "bad_date_order")
            if pid in info or par == pid:
                return u.inv(tid, "bad_patent_row")
            info[pid] = (par, fd, gd, ow)
        bad = []
        for pid in sorted(info):
            par, fd, gd, ow = info[pid]
            if par != "":
                if par not in info:
                    return u.inv(tid, "unknown_parent")
                pfd = info[par][1]
                pgd = info[par][2]
                if fd < pfd or fd > pgd:
                    bad.append({"kind": "not_copending", "ref": pid})
        pairs = 0
        for item in ds:
            if not isinstance(item, str):
                return u.inv(tid, "bad_disclaimer")
            if item.count("|") != 1:
                return u.inv(tid, "bad_disclaimer")
            left, right = item.split("|", 1)
            left = left.strip()
            right = right.strip()
            if left == "" or right == "" or len(left) > 40 or len(right) > 40:
                return u.inv(tid, "bad_disclaimer")
            if left not in info or right not in info:
                return u.inv(tid, "unknown_patent")
            pairs += 1
            if info[left][3] != info[right][3]:
                bad.append({"kind": "owner_mismatch", "ref": left + "|" + right})
        bad.sort(key=lambda x: (x["kind"], x["ref"]))
        return {"task_id": tid, "status": "valid", "patent_count": len(info), "td_pairs_checked": pairs, "violations": bad, "copending_ok": not any(x["kind"] == "not_copending" for x in bad), "owner_parity_ok": not any(x["kind"] == "owner_mismatch" for x in bad), "result": "pass" if len(bad) == 0 else "fail"}

    def fn_render_fto(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        miss = [k for k in ("limitations", "evidence") if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "")]
        if miss:
            return u.need(tid, miss)
        lims = d["limitations"]
        evs = d["evidence"]
        if not isinstance(lims, list) or len(lims) == 0 or len(lims) > 50:
            return u.inv(tid, "bad_limitations")
        if not isinstance(evs, list) or len(evs) > 100:
            return u.inv(tid, "bad_evidence_rows")
        lset = set()
        ordered = []
        for x in lims:
            if not isinstance(x, str) or len(x) < 2 or len(x) > 10:
                return u.inv(tid, "bad_limitation_id")
            if not (all("0" <= c <= "9" for c in x[:-1]) and "a" <= x[-1] <= "z"):
                return u.inv(tid, "bad_limitation_id")
            if x in lset:
                return u.inv(tid, "duplicate_limitation")
            lset.add(x)
            ordered.append(x)
        covered = {}
        for item in evs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_evidence_row")
            el = u.str_id(item.get("el"), 10)
            st = item.get("st")
            ev = item.get("ev")
            if el is None or el not in lset:
                return u.inv(tid, "unknown_element")
            if st != "met" and st != "partial" and st != "gap":
                return u.inv(tid, "bad_status")
            if not isinstance(ev, str) or ev.strip() == "" or len(ev) > 200:
                return u.inv(tid, "bad_evidence")
            if el not in covered:
                covered[el] = False
            if st == "met":
                covered[el] = True
        ordered.sort()
        matrix = []
        unaddr = []
        for el in ordered:
            cov = covered.get(el, False)
            matrix.append({"element": el, "covered": cov})
            if not cov:
                unaddr.append(el)
        return {"task_id": tid, "status": "valid", "element_count": len(ordered), "covered_count": len(ordered) - len(unaddr), "unaddressed": unaddr, "matrix": matrix, "result": "complete" if len(unaddr) == 0 else "incomplete"}

    RENDER_FNS = {
        "leg-oss-copyleft-warranty": fn_render_oss,
        "leg-patent-aia102-cutoff-audit": fn_render_aia,
        "leg-patent-antecedent-lint": fn_render_ante,
        "leg-patent-family-priority-td": fn_render_family,
        "leg-patent-fto-claim-chart": fn_render_fto,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_redact(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "log" in d and "log_csv" in d:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()).issubset({"pages", "log", "log_csv"}):
            return u.inv(tid, "bad_shape")
        miss = []
        if "pages" not in d or d["pages"] is None:
            miss.append("pages")
        if "log_csv" in d:
            if d["log_csv"] is None:
                miss.append("log_csv")
        elif "log" not in d or d["log"] is None:
            miss.append("log")
        if miss:
            return u.need(tid, miss)
        pages = d["pages"]
        if type(pages) is not list or not (1 <= len(pages) <= 50):
            return u.inv(tid, "bad_pages")
        page_map = {}
        total = 0
        for p in pages:
            if type(p) is not dict or set(p.keys()) != {"bate", "boxes"}:
                return u.inv(tid, "bad_page")
            b = u.str_id(p["bate"], 20)
            bx = u.int_in(p["boxes"], 1, 100000)
            if b is None or bx is None:
                return u.inv(tid, "bad_page")
            if b in page_map:
                return u.inv(tid, "dup_page")
            page_map[b] = bx
            total += bx
        codes = ("AC", "WP", "PII", "CONF", "STAT")
        entries = []
        if "log_csv" in d:
            rows = u.parse_csv(d["log_csv"], ("bate", "code", "note"), 50)
            if rows is None or not rows:
                return u.inv(tid, "bad_log")
            entries = [(r[0], r[1], r[2]) for r in rows]
        else:
            lg = d["log"]
            if type(lg) is not list or not (1 <= len(lg) <= 50):
                return u.inv(tid, "bad_log")
            for e in lg:
                if type(e) is not dict or set(e.keys()) != {"bate", "code", "note"}:
                    return u.inv(tid, "bad_log")
                if type(e["bate"]) is not str or type(e["code"]) is not str or type(e["note"]) is not str:
                    return u.inv(tid, "bad_log")
                entries.append((e["bate"], e["code"], e["note"]))
        log_map = {}
        used = set()
        for b, code, note in entries:
            bb = u.str_id(b, 20)
            if bb is None:
                return u.inv(tid, "bad_log")
            if type(code) is not str or code not in codes:
                return u.inv(tid, "bad_code")
            if u.str_id(note, 200) is None:
                return u.inv(tid, "bad_note")
            if bb in log_map:
                return u.inv(tid, "dup_log")
            log_map[bb] = code
            used.add(code)
        if set(page_map) - set(log_map):
            return u.inv(tid, "missing_log")
        if set(log_map) - set(page_map):
            return u.inv(tid, "extra_log")
        return {"task_id": tid, "status": "valid", "page_count": len(page_map), "log_count": len(log_map), "total_boxes": total, "codes": sorted(used)}

    def fn_render_delta(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "pairs" not in d or d["pairs"] is None:
            return u.need(tid, ["pairs"])
        ps = d["pairs"]
        if type(ps) is not list or not (1 <= len(ps) <= 50):
            return u.inv(tid, "bad_pairs")
        bounds = {"days": (0, 3650), "pct": (0, 10000), "usd": (0, 1000000000000), "mult": (1, 100000)}
        seen = set()
        rows = []
        for p in ps:
            if type(p) is not dict or set(p.keys()) != {"cid", "kind", "before", "after"}:
                return u.inv(tid, "bad_pair")
            cid = u.str_id(p["cid"], 20)
            if cid is None:
                return u.inv(tid, "bad_pair")
            if cid in seen:
                return u.inv(tid, "dup_cid")
            kind = p["kind"]
            if type(kind) is not str or kind not in bounds:
                return u.inv(tid, "bad_kind")
            lo, hi = bounds[kind]
            b = u.int_in(p["before"], lo, hi)
            a = u.int_in(p["after"], lo, hi)
            if b is None or a is None:
                return u.inv(tid, "bad_num")
            seen.add(cid)
            rows.append({"cid": cid, "kind": kind, "before": b, "after": a, "delta": a - b})
        rows.sort(key=lambda r: r["cid"])
        up = sum(1 for r in rows if r["delta"] > 0)
        down = sum(1 for r in rows if r["delta"] < 0)
        return {"task_id": tid, "status": "valid", "row_count": len(rows), "rows": rows, "up": up, "down": down, "flat": len(rows) - up - down}

    def fn_render_theme(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "comments" not in d or d["comments"] is None:
            return u.need(tid, ["comments"])
        cs = d["comments"]
        if type(cs) is not list or not (1 <= len(cs) <= 60):
            return u.inv(tid, "bad_comments")
        themes = ("liability", "ip", "term", "dpa")
        seen = set()
        buckets = {}
        for c in cs:
            if type(c) is not dict or set(c.keys()) != {"id", "section", "theme"}:
                return u.inv(tid, "bad_comment")
            cid = u.str_id(c["id"], 30)
            sec = u.str_id(c["section"], 30)
            if cid is None or sec is None:
                return u.inv(tid, "bad_comment")
            th = c["theme"]
            if type(th) is not str or th not in themes:
                return u.inv(tid, "bad_theme")
            if cid in seen:
                return u.inv(tid, "dup_id")
            seen.add(cid)
            if th not in buckets:
                buckets[th] = {"ids": [], "sections": set()}
            buckets[th]["ids"].append(cid)
            buckets[th]["sections"].add(sec)
        groups = []
        for th in themes:
            if th in buckets:
                g = buckets[th]
                groups.append({"theme": th, "count": len(g["ids"]), "ids": sorted(g["ids"]), "sections": sorted(g["sections"])})
        return {"task_id": tid, "status": "valid", "total": len(seen), "theme_count": len(groups), "groups": groups}

    def fn_render_referral(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = ("partner", "fee_bp", "reg_days", "trigger", "clawback_days", "tail_months", "start")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        partner = u.str_id(d["partner"], 60)
        if partner is None:
            return u.inv(tid, "bad_partner")
        bp = u.int_in(d["fee_bp"], 0, 10000)
        if bp is None:
            return u.inv(tid, "bad_bp")
        rd = u.int_in(d["reg_days"], 1, 365)
        if rd is None:
            return u.inv(tid, "bad_reg")
        trig = d["trigger"]
        if type(trig) is not str or trig not in ("invoice", "cash"):
            return u.inv(tid, "bad_trigger")
        cb = u.int_in(d["clawback_days"], 0, 730)
        if cb is None:
            return u.inv(tid, "bad_claw")
        tm = u.int_in(d["tail_months"], 0, 120)
        if tm is None:
            return u.inv(tid, "bad_tail")
        dt = u.parse_date(d["start"])
        if dt is None:
            return u.inv(tid, "bad_start")
        whole, frac = divmod(bp, 100)
        pct = str(whole) + "." + ("%02d" % frac)
        reg_iso = type(dt).fromordinal(dt.toordinal() + rd).isoformat()
        y = dt.year + (dt.month - 1 + tm) // 12
        m = (dt.month - 1 + tm) % 12 + 1
        leap = (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0))
        mdays = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
        day = dt.day
        if day > mdays[m - 1]:
            day = mdays[m - 1]
        tail_iso = "%04d-%02d-%02d" % (y, m, day)
        return {"task_id": tid, "status": "valid", "partner": partner, "fee_bp": bp, "fee_pct": pct, "reg_days": rd, "reg_expires": reg_iso, "trigger": trig, "clawback_days": cb, "tail_months": tm, "tail_ends": tail_iso}

    def fn_render_territory(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = ("partner", "exclusive", "non_exclusive", "discount_bp", "min_quota_cents", "carve_outs")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        partner = u.str_id(d["partner"], 60)
        if partner is None:
            return u.inv(tid, "bad_partner")
        ex = d["exclusive"]
        nx = d["non_exclusive"]
        if type(ex) is not list or len(ex) > 30 or type(nx) is not list or len(nx) > 30:
            return u.inv(tid, "bad_terr")
        exl = []
        nxl = []
        seen = set()
        for t in ex:
            s = u.str_id(t, 30)
            if s is None:
                return u.inv(tid, "bad_terr")
            if s in seen:
                return u.inv(tid, "dup_terr")
            seen.add(s)
            exl.append(s)
        for t in nx:
            s = u.str_id(t, 30)
            if s is None:
                return u.inv(tid, "bad_terr")
            if s in seen:
                return u.inv(tid, "dup_terr")
            seen.add(s)
            nxl.append(s)
        if not seen:
            return u.inv(tid, "bad_terr")
        db = u.int_in(d["discount_bp"], 0, 10000)
        if db is None:
            return u.inv(tid, "bad_disc")
        q = u.int_in(d["min_quota_cents"], 0, 1000000000000)
        if q is None:
            return u.inv(tid, "bad_quota")
        co = d["carve_outs"]
        if type(co) is not list or len(co) > 30:
            return u.inv(tid, "bad_carve")
        col = []
        cs = set()
        for t in co:
            s = u.str_id(t, 40)
            if s is None:
                return u.inv(tid, "bad_carve")
            if s in cs:
                return u.inv(tid, "dup_carve")
            cs.add(s)
            col.append(s)
        whole, frac = divmod(db, 100)
        pct = str(whole) + "." + ("%02d" % frac)
        return {"task_id": tid, "status": "valid", "partner": partner, "exclusive": sorted(exl), "non_exclusive": sorted(nxl), "territory_count": len(seen), "discount_bp": db, "discount_pct": pct, "min_quota_cents": q, "monthly_min_cents": u.div_he(q, 12), "carve_outs": sorted(col), "carve_out_count": len(col)}

    RENDER_FNS = {
        "leg-redaction-log-completeness": fn_render_redact,
        "leg-redline-numeric-delta": fn_render_delta,
        "leg-redline-theme-consolidate": fn_render_theme,
        "leg-referral-payout-rules": fn_render_referral,
        "leg-reseller-territory-audit": fn_render_territory,
    }
    return RENDER_FNS


def _init_b3():
    def fn_order_form(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("sku", "unit_cents", "seats", "term_months", "uplift_bp", "cap_bp")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        sku = u.str_id(d.get("sku"), 80)
        unit = u.int_in(d.get("unit_cents"), 0, 10 ** 9)
        seats = u.int_in(d.get("seats"), 1, 10 ** 6)
        term = u.int_in(d.get("term_months"), 1, 120)
        uplift = u.int_in(d.get("uplift_bp"), 0, 10000)
        cap = u.int_in(d.get("cap_bp"), 0, 10000)
        if sku is None or unit is None or seats is None or term is None or uplift is None or cap is None:
            return u.inv(tid, "bad_input")
        if term not in (12, 24, 36):
            return u.inv(tid, "bad_input")
        eff = uplift if uplift < cap else cap
        base = unit * seats * 12
        years = term // 12
        tcv = 0
        cur = base
        for i in range(years):
            tcv += cur
            if i + 1 < years:
                cur = u.div_he(cur * (10000 + eff), 10000)
        aq = d.get("acv_quoted_cents")
        tq = d.get("tcv_quoted_cents")
        if aq is not None:
            aqi = u.int_in(aq, 0, 10 ** 15)
            if aqi is None or aqi != base:
                return u.inv(tid, "bad_input")
        if tq is not None:
            tqi = u.int_in(tq, 0, 10 ** 15)
            if tqi is None or tqi != tcv:
                return u.inv(tid, "bad_input")
        return {
            "task_id": tid, "status": "valid", "sku": sku, "seats": seats,
            "term_months": term, "years": years, "uplift_cap_bp": cap,
            "effective_uplift_bp": eff, "acv_cents": base, "tcv_cents": tcv,
        }

    def fn_overage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("quota", "used", "tiers")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        quota = u.int_in(d.get("quota"), 0, 10 ** 12)
        used = u.int_in(d.get("used"), 0, 10 ** 12)
        tiers = d.get("tiers")
        if quota is None or used is None or not isinstance(tiers, list) or not tiers or len(tiers) > 20:
            return u.inv(tid, "bad_input")
        prev = 0
        norm = []
        for t in tiers:
            if not isinstance(t, dict):
                return u.inv(tid, "bad_input")
            up = u.int_in(t.get("up_to"), 1, 10 ** 12)
            rate = u.int_in(t.get("rate_cents"), 0, 10 ** 9)
            if up is None or rate is None or up <= prev:
                return u.inv(tid, "bad_input")
            norm.append((up, rate))
            prev = up
        excess = used - quota if used > quota else 0
        fee = 0
        remaining = excess
        lower = 0
        applied = 0
        for up, rate in norm:
            if remaining <= 0:
                break
            span = up - lower
            take = remaining if remaining < span else span
            fee += take * rate
            remaining -= take
            lower = up
            if take > 0:
                applied += 1
        if remaining > 0:
            return u.inv(tid, "bad_input")
        if d.get("billed_cents") is not None:
            b = u.int_in(d.get("billed_cents"), 0, 10 ** 15)
            if b is None or b != fee:
                return u.inv(tid, "bad_input")
        return {
            "task_id": tid, "status": "valid", "committed_quota": quota,
            "used_units": used, "excess_units": excess, "tiers_applied": applied,
            "overage_cents": fee,
        }

    def fn_safe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("pre_money_shares", "investment_cents", "post_money_cap_cents", "discount_bp", "series_a_price_cents")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        pre = u.int_in(d.get("pre_money_shares"), 1, 10 ** 12)
        inv = u.int_in(d.get("investment_cents"), 1, 10 ** 15)
        cap = u.int_in(d.get("post_money_cap_cents"), 1, 10 ** 15)
        disc = u.int_in(d.get("discount_bp"), 0, 9999)
        price = u.int_in(d.get("series_a_price_cents"), 1, 10 ** 12)
        if pre is None or inv is None or cap is None or disc is None or price is None:
            return u.inv(tid, "bad_input")
        cap_p = u.div_he(cap, pre)
        disc_p = u.div_he(price * (10000 - disc), 10000)
        eff = cap_p if cap_p < disc_p else disc_p
        if eff <= 0:
            return u.inv(tid, "bad_input")
        shares = u.div_he(inv, eff)
        own_bp = u.div_he(inv * 10000, cap)
        return {
            "task_id": tid, "status": "valid", "pre_money_shares": pre,
            "cap_price_cents": cap_p, "discount_price_cents": disc_p,
            "effective_price_cents": eff, "post_money_ownership_bp": own_bp,
            "converted_shares": shares, "cap_applied": cap_p <= disc_p,
        }

    def fn_scc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("flows") is None:
            return u.need(tid, ["flows"])
        flows = d.get("flows")
        if not isinstance(flows, list) or not flows or len(flows) > 10:
            return u.inv(tid, "bad_input")
        mmap = {
            ("controller", "controller"): "C2C",
            ("controller", "processor"): "C2P",
            ("processor", "processor"): "P2P",
            ("processor", "controller"): "P2C",
        }
        out = []
        for f in flows:
            if not isinstance(f, dict):
                return u.inv(tid, "bad_input")
            exp = u.str_id(f.get("exporter"), 40)
            imp = u.str_id(f.get("importer"), 40)
            if exp is None or imp is None or (exp, imp) not in mmap:
                return u.inv(tid, "bad_input")
            a1 = f.get("annex_i")
            a2 = f.get("annex_ii")
            a3 = f.get("annex_iii")
            dock = f.get("docking")
            if type(a1) is not bool or type(a2) is not bool or type(a3) is not bool or type(dock) is not bool:
                return u.inv(tid, "bad_input")
            if not (a1 and a2 and a3 and dock):
                return u.inv(tid, "bad_input")
            opt = u.int_in(f.get("option"), 1, 2)
            notice = u.int_in(f.get("notice_days"), 0, 365)
            if opt is None or notice is None:
                return u.inv(tid, "bad_input")
            if opt == 2 and notice < 15:
                return u.inv(tid, "bad_input")
            out.append({"module": mmap[(exp, imp)], "option": opt, "notice_days": notice, "annex_ok": True})
        return {"task_id": tid, "status": "valid", "count": len(out), "results": out}

    def fn_search(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("terms") is None:
            return u.need(tid, ["terms"])
        terms = d.get("terms")
        if not isinstance(terms, list) or not terms or len(terms) > 20:
            return u.inv(tid, "bad_input")
        def syntax_ok(s):
            depth = 0
            inq = False
            buf = []
            toks = []
            for ch in s:
                if ch == '"':
                    if inq:
                        inq = False
                    else:
                        if buf:
                            toks.append("".join(buf))
                            buf = []
                        inq = True
                    continue
                if inq:
                    continue
                if ch == "(":
                    if buf:
                        toks.append("".join(buf))
                        buf = []
                    depth += 1
                elif ch == ")":
                    if buf:
                        toks.append("".join(buf))
                        buf = []
                    depth -= 1
                    if depth < 0:
                        return False
                elif ch.isspace():
                    if buf:
                        toks.append("".join(buf))
                        buf = []
                else:
                    buf.append(ch)
            if buf:
                toks.append("".join(buf))
            if inq or depth != 0:
                return False
            for tok in toks:
                low = tok.lower()
                if low.startswith("w/") or low.startswith("pre/"):
                    rest = low[2:] if low.startswith("w/") else low[4:]
                    if not u.digits(rest):
                        return False
                    n = int(rest)
                    if n < 1 or n > 999:
                        return False
            return True
        total_h = 0
        total_f = 0
        for t in terms:
            if not isinstance(t, dict):
                return u.inv(tid, "bad_input")
            q = t.get("q")
            hits = u.int_in(t.get("hits"), 0, 10 ** 12)
            fam = u.int_in(t.get("family"), 0, 10 ** 12)
            if not isinstance(q, str) or not q.strip() or len(q) > 400 or hits is None or fam is None:
                return u.inv(tid, "bad_input")
            if fam < hits or not syntax_ok(q):
                return u.inv(tid, "bad_input")
            total_h += hits
            total_f += fam
        return {
            "task_id": tid, "status": "valid", "term_count": len(terms),
            "total_hits": total_h, "total_family_hits": total_f,
            "family_delta": total_f - total_h, "syntax_ok": True,
            "balanced": True, "quotes_closed": True, "proximity_ok": True,
        }

    RENDER_FNS = {
        "leg-saas-order-form-acv": fn_order_form,
        "leg-saas-overage-rate-check": fn_overage,
        "leg-safe-cap-discount-convert": fn_safe,
        "leg-scc-2021-module-select": fn_scc,
        "leg-search-term-syntax-lint": fn_search,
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
