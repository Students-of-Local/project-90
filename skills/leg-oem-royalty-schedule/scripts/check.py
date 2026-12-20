#!/usr/bin/env python3
"""Clean-room independent verifier for leg-oem-royalty-schedule."""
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
    def fn_check_oem(tid, d, u):
        req = ("brand", "owner", "royalty_basis", "royalty_bp", "report_days", "min_commit_cents")
        allowed = {"brand", "owner", "royalty_basis", "royalty_bp", "report_days", "min_commit_cents"}
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()).issubset(allowed):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if k not in d or d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        b = u.str_id(d.get("brand"), 60)
        o = u.str_id(d.get("owner"), 60)
        if b is None or o is None:
            return u.inv(tid, "bad_name")
        basis = d.get("royalty_basis")
        if not (type(basis) is str and basis in ("unit", "net_revenue")):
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
        pct = "%d.%02d%%" % (bp // 100, bp % 100)
        return {"task_id": tid, "status": "valid", "brand": b,
                "trademark_attribution": b + " is a trademark of " + o,
                "royalty_basis": basis, "royalty_pct_bp": bp, "royalty_pct_label": pct,
                "quarterly_report_deadline_days": days,
                "minimum_annual_commitment_cents": cents}

    def fn_check_officer(tid, d, u):
        req = ("co", "ro", "cd", "rd", "st", "en")
        allowed = {"co", "ro", "cd", "rd", "st", "en"}
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()).issubset(allowed):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if k not in d or d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        start = u.parse_date(d.get("st"))
        end = u.parse_date(d.get("en"))
        if start is None or end is None or not (end > start):
            return u.inv(tid, "bad_term")
        span = (end - start).days
        if span > 3660:
            return u.inv(tid, "bad_term")
        rosters = []
        for raw in (d.get("co"), d.get("ro")):
            if type(raw) is not list or len(raw) < 1 or len(raw) > 10:
                return u.inv(tid, "bad_slate")
            table = {}
            for item in raw:
                if type(item) is not dict or set(item.keys()) != {"n", "r"}:
                    return u.inv(tid, "bad_slate")
                person = u.str_id(item.get("n"), 50)
                role = u.str_id(item.get("r"), 20)
                if person is None or role is None:
                    return u.inv(tid, "bad_slate")
                if role != "CEO" and role != "CFO" and role != "Secretary":
                    return u.inv(tid, "bad_slate")
                if role in table or person in table.values():
                    return u.inv(tid, "bad_slate")
                table[role] = person
            if len(table) != 3:
                return u.inv(tid, "bad_slate")
            rosters.append(table)
        board = []
        for raw in (d.get("cd"), d.get("rd")):
            if type(raw) is not list or len(raw) < 1 or len(raw) > 20:
                return u.inv(tid, "bad_slate")
            members = set()
            for item in raw:
                person = u.str_id(item, 50)
                if person is None or person in members:
                    return u.inv(tid, "bad_slate")
                members.add(person)
            board.append(members)
        if rosters[0] != rosters[1] or board[0] != board[1]:
            return u.inv(tid, "mismatch")
        return {"task_id": tid, "status": "valid", "ceo": rosters[0]["CEO"],
                "cfo": rosters[0]["CFO"], "secretary": rosters[0]["Secretary"],
                "directors": sorted(board[0]), "term_days": span,
                "officer_roster_match": True, "director_roster_match": True}

    def fn_check_pool(tid, d, u):
        req = ("pre_money_cents", "investment_cents", "existing_shares", "target_pool_bp")
        allowed = {"pre_money_cents", "investment_cents", "existing_shares", "target_pool_bp"}
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()).issubset(allowed):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if k not in d or d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        pre = u.int_in(d.get("pre_money_cents"), 1, 10 ** 15)
        if pre is None:
            return u.inv(tid, "bad_val")
        amt = u.int_in(d.get("investment_cents"), 1, 10 ** 15)
        if amt is None:
            return u.inv(tid, "bad_inv")
        old = u.int_in(d.get("existing_shares"), 1, 10 ** 12)
        if old is None:
            return u.inv(tid, "bad_shares")
        pct = u.int_in(d.get("target_pool_bp"), 1, 9999)
        if pct is None:
            return u.inv(tid, "bad_pool")
        post = pre + amt
        divisor = 10000 * pre - pct * post
        if divisor <= 0:
            return u.inv(tid, "pool_high")
        top_up = u.div_he(pct * old * post, divisor)
        px = u.div_he(pre * 100, old + top_up)
        new_shares = u.div_he(amt * (old + top_up), pre)
        return {"task_id": tid, "status": "valid", "option_pool_top_up_shares": top_up,
                "series_shares": new_shares, "price_per_share_centicents": px,
                "post_money_cents": post, "existing_shares": old, "target_pool_bp": pct}

    def fn_check_order(tid, d, u):
        req = ("docs", "edges")
        allowed = {"docs", "edges"}
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()).issubset(allowed):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if k not in d or d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        raw_docs = d.get("docs")
        if type(raw_docs) is not list or len(raw_docs) < 1 or len(raw_docs) > 12:
            return u.inv(tid, "bad_docs")
        titles = []
        seen_titles = set()
        for x in raw_docs:
            t = u.str_id(x, 60)
            if t is None or t in seen_titles:
                return u.inv(tid, "bad_docs")
            seen_titles.add(t)
            titles.append(t)
        raw_edges = d.get("edges")
        if type(raw_edges) is not list or len(raw_edges) > 40:
            return u.inv(tid, "bad_edges")
        pairs = []
        pair_set = set()
        for el in raw_edges:
            if type(el) is not dict or set(el.keys()) != {"h", "l"}:
                return u.inv(tid, "bad_edges")
            hi = u.str_id(el.get("h"), 60)
            lo = u.str_id(el.get("l"), 60)
            if hi is None or lo is None or hi == lo:
                return u.inv(tid, "bad_edges")
            if hi not in seen_titles or lo not in seen_titles:
                return u.inv(tid, "bad_edges")
            if (hi, lo) not in pair_set:
                pair_set.add((hi, lo))
                pairs.append((hi, lo))
        for hi, lo in pairs:
            if (lo, hi) in pair_set:
                return u.inv(tid, "conflict")
        incoming = {t: 0 for t in titles}
        children = {t: [] for t in titles}
        for hi, lo in pairs:
            children[hi].append(lo)
            incoming[lo] += 1
        result = []
        done = set()
        while len(result) < len(titles):
            nxt = None
            for t in titles:
                if t not in done and incoming[t] == 0:
                    nxt = t
                    break
            if nxt is None:
                return u.inv(tid, "cycle")
            done.add(nxt)
            result.append(nxt)
            for child in children[nxt]:
                incoming[child] -= 1
        return {"task_id": tid, "status": "valid", "precedence": result,
                "document_count": len(titles), "conflict_rule": "higher_precedence_controls",
                "acyclic": True}

    def fn_check_oscola(tid, d, u):
        req = ("case_name", "neutral_year", "court", "neutral_num", "report", "report_year", "volume", "page")
        allowed = set(req) | {"pinpoint"}
        if d is None:
            return u.need(tid, list(req))
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if not set(d.keys()).issubset(allowed):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if k not in d or d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        nm = u.str_id(d.get("case_name"), 120)
        if nm is None:
            return u.inv(tid, "bad_case")
        ct = d.get("court")
        if type(ct) is not str:
            return u.inv(tid, "bad_case")
        if ct not in ("UKSC", "UKHL", "EWCA Civ", "EWCA Crim", "EWHC"):
            return u.inv(tid, "bad_case")
        year = u.int_in(d.get("neutral_year"), 1900, 2100)
        num = u.int_in(d.get("neutral_num"), 1, 99999)
        if year is None or num is None:
            return u.inv(tid, "bad_case")
        rep = d.get("report")
        if type(rep) is not str or rep not in ("AC", "WLR", "All ER", "QB", "none"):
            return u.inv(tid, "bad_report")
        ryear = u.int_in(d.get("report_year"), 1900, 2100)
        volume = u.int_in(d.get("volume"), 0, 999)
        page = u.int_in(d.get("page"), 0, 99999)
        if ryear is None or volume is None or page is None:
            return u.inv(tid, "bad_report")
        if rep == "none":
            if volume != 0 or page != 0:
                return u.inv(tid, "bad_report")
        else:
            if page < 1:
                return u.inv(tid, "bad_report")
        pinpoint = d.get("pinpoint") if "pinpoint" in d else None
        if pinpoint is not None:
            if type(pinpoint) is not str:
                return u.inv(tid, "bad_pin")
            if pinpoint == "":
                pinpoint = None
            else:
                checked = u.str_id(pinpoint, 40)
                if checked is None or checked.endswith("."):
                    return u.inv(tid, "bad_pin")
                pinpoint = checked
        neutral = "[" + str(year) + "] " + ct + " " + str(num)
        if rep == "none":
            report_cite = ""
            style = "none"
        elif volume > 0:
            report_cite = "[" + str(ryear) + "] " + str(volume) + " " + rep + " " + str(page)
            style = "square"
        else:
            report_cite = "(" + str(ryear) + ") " + rep + " " + str(page)
            style = "round"
        out = nm + " " + neutral
        if report_cite:
            out = out + ", " + report_cite
        if pinpoint:
            out = out + ", " + pinpoint
        return {"task_id": tid, "status": "valid", "citation": out,
                "neutral_citation": neutral, "law_report_citation": report_cite,
                "bracket_style": style, "pinpoint": pinpoint if pinpoint else ""}

    CHECK_FNS = {
        "leg-oem-royalty-schedule": fn_check_oem,
        "leg-officer-director-slate-qa": fn_check_officer,
        "leg-option-pool-shuffle-calc": fn_check_pool,
        "leg-order-precedence-check": fn_check_order,
        "leg-oscola-uk-eu-cite-norm": fn_check_oscola,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_oss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        needed = ("clause_text", "sbom_cadence_days", "cure_days")
        absent = []
        for k in needed:
            if k not in d:
                absent.append(k)
            elif d[k] is None:
                absent.append(k)
            elif isinstance(d[k], str) and d[k].strip() == "":
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        c = d["clause_text"]
        if not isinstance(c, str) or len(c) > 2000:
            return u.inv(tid, "bad_clause_text")
        cadence = u.int_in(d["sbom_cadence_days"], 1, 365)
        if cadence is None:
            return u.inv(tid, "bad_sbom_cadence_days")
        cure = u.int_in(d["cure_days"], 0, 180)
        if cure is None:
            return u.inv(tid, "bad_cure_days")
        t = c.upper()
        for p in (",", ";", "(", ")", "[", "]", "/"):
            t = t.replace(p, " ")
        found = set()
        for w in t.split():
            if w.startswith("AGPL"):
                found.add("AGPL")
            elif w.startswith("LGPL"):
                found.add("LGPL")
            elif w.startswith("GPL"):
                found.add("GPL")
        fam = sorted(found)
        has_sbom = "SBOM" in t or "SOFTWARE BILL OF MATERIALS" in t
        has_warranty = "WARRANT" in t or "REPRESENT" in t
        return {"task_id": tid, "status": "valid", "banned_families": fam, "sbom_obligation": has_sbom, "sbom_cadence_days": cadence, "representation_warranty": has_warranty, "remediation_sla_days": cure, "decision": "prohibited" if fam else "clear"}

    def fn_check_aia(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        if "effective_filing_date" not in d or d["effective_filing_date"] is None or (isinstance(d["effective_filing_date"], str) and d["effective_filing_date"].strip() == ""):
            return u.need(tid, ["effective_filing_date"])
        e = u.parse_date(d["effective_filing_date"])
        if e is None or e.year <= 1:
            return u.inv(tid, "bad_effective_date")
        csv_ok = "prior_art_csv" in d and d["prior_art_csv"] is not None and not (isinstance(d["prior_art_csv"], str) and d["prior_art_csv"].strip() == "")
        rows_ok = "prior_art_rows" in d and d["prior_art_rows"] is not None and d["prior_art_rows"] != []
        if not csv_ok and not rows_ok:
            return u.need(tid, ["prior_art_csv"])
        data = []
        if csv_ok:
            text = d["prior_art_csv"]
            if not isinstance(text, str):
                return u.inv(tid, "bad_prior_art_csv")
            grid = u.parse_csv(text, ("ref_id", "date", "origin", "published", "weight"), 50)
            if grid is None:
                return u.inv(tid, "bad_prior_art_csv")
            for row in grid:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_prior_art_row")
                ident = u.str_id(row[0], 40)
                pub_date = u.parse_date(row[1])
                origin = row[2]
                if origin != "inventor" and origin != "third_party":
                    return u.inv(tid, "bad_prior_art_row")
                published = u.csv_bool(row[3])
                weight = u.csv_int(row[4], 0, 1000)
                if ident is None or pub_date is None or published is None or weight is None:
                    return u.inv(tid, "bad_prior_art_row")
                data.append((ident, pub_date, origin, published, weight))
        else:
            items = d["prior_art_rows"]
            if not isinstance(items, list) or len(items) > 50:
                return u.inv(tid, "bad_prior_art_rows")
            for row in items:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_prior_art_row")
                ident = u.str_id(row.get("ref_id"), 40)
                pub_date = u.parse_date(row.get("date"))
                origin = row.get("origin")
                if origin != "inventor" and origin != "third_party":
                    return u.inv(tid, "bad_prior_art_row")
                published = row.get("published")
                if not isinstance(published, bool):
                    return u.inv(tid, "bad_prior_art_row")
                weight = u.int_in(row.get("weight"), 0, 1000)
                if ident is None or pub_date is None or weight is None:
                    return u.inv(tid, "bad_prior_art_row")
                data.append((ident, pub_date, origin, published, weight))
        try:
            grace = e.replace(year=e.year - 1)
        except ValueError:
            grace = e.replace(year=e.year - 1, day=28)
        result_rows = []
        prior = excepted = after = published_n = total = 0
        for ident, pub_date, origin, published, weight in data:
            total += weight
            if published:
                published_n += 1
            if pub_date > e:
                bucket = "after_filing"
                after += 1
            elif pub_date < grace:
                bucket = "prior_art_102a"
                prior += 1
            elif origin == "inventor":
                bucket = "grace_excepted"
                excepted += 1
            else:
                bucket = "prior_art_102a"
                prior += 1
            result_rows.append({"ref_id": ident, "bucket": bucket})
        return {"task_id": tid, "status": "valid", "effective_filing_date": e.isoformat(), "grace_cutoff_date": grace.isoformat(), "rows": result_rows, "prior_art_count": prior, "grace_excepted_count": excepted, "after_filing_count": after, "weight_total": total, "published_count": published_n, "overall": "prior_art_hit" if prior > 0 else "clear"}

    def fn_check_ante(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        if "claims_text" not in d or d["claims_text"] is None or (isinstance(d["claims_text"], str) and d["claims_text"].strip() == ""):
            return u.need(tid, ["claims_text"])
        text = d["claims_text"]
        if not isinstance(text, str) or len(text) > 4000:
            return u.inv(tid, "bad_claims_text")
        raw_lines = [s.strip() for s in text.splitlines() if s.strip() != ""]
        if len(raw_lines) == 0 or len(raw_lines) > 100:
            return u.inv(tid, "bad_claims_text")
        parsed = {}
        for raw in raw_lines:
            if ":" not in raw:
                return u.inv(tid, "bad_claim_line")
            head, tail = raw.split(":", 1)
            head = head.strip()
            if len(head) == 0 or len(head) > 4 or not all("0" <= c <= "9" for c in head):
                return u.inv(tid, "bad_claim_line")
            number = int(head)
            if number < 1:
                return u.inv(tid, "bad_claim_line")
            if number in parsed:
                return u.inv(tid, "duplicate_claim")
            if tail.strip() == "":
                return u.inv(tid, "bad_claim_line")
            clean = tail.lower()
            for p in (",", ";", ":", ".", "(", ")", "[", "]", "/"):
                clean = clean.replace(p, " ")
            words = clean.split()
            introduced = set()
            definite = []
            k = 0
            while k + 1 < len(words):
                first = words[k]
                second = words[k + 1]
                if first == "a" or first == "an":
                    if second.isalpha():
                        introduced.add(second)
                if first == "the" or first == "said":
                    if second.isalpha():
                        definite.append(second)
                k += 1
            parent = None
            k = 0
            while k + 1 < len(words):
                if words[k] == "claim":
                    cand = words[k + 1]
                    if len(cand) > 0 and len(cand) <= 4 and all("0" <= c <= "9" for c in cand):
                        parent = int(cand)
                        break
                k += 1
            if parent is not None:
                if parent < 1 or parent >= number or parent not in parsed:
                    return u.inv(tid, "bad_dependency")
            parsed[number] = (parent, introduced, definite)
        available = {}
        issues = []
        for number in sorted(parsed):
            parent, introduced, definite = parsed[number]
            if parent is None:
                known = set(introduced)
            else:
                known = set(available[parent])
                known.update(introduced)
            available[number] = known
            for word in sorted(set(definite)):
                if word not in known:
                    issues.append({"claim": number, "term": word, "kind": "missing_antecedent"})
        issues.sort(key=lambda x: (x["claim"], x["term"]))
        orphans = sorted(set(x["term"] for x in issues))
        return {"task_id": tid, "status": "valid", "claim_count": len(parsed), "violations": issues, "orphan_terms": orphans, "missing_count": len(issues), "result": "pass" if len(issues) == 0 else "fail"}

    def fn_check_family(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        missing = [k for k in ("patents", "td") if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "")]
        if missing:
            return u.need(tid, missing)
        patents = d["patents"]
        disclaimers = d["td"]
        if not isinstance(patents, list) or len(patents) == 0 or len(patents) > 50:
            return u.inv(tid, "bad_patents")
        if not isinstance(disclaimers, list) or len(disclaimers) > 50:
            return u.inv(tid, "bad_disclaimers")
        table = {}
        for item in patents:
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
            if pid in table or par == pid:
                return u.inv(tid, "bad_patent_row")
            table[pid] = (par, fd, gd, ow)
        findings = []
        for pid in sorted(table):
            par, fd, gd, ow = table[pid]
            if par != "":
                if par not in table:
                    return u.inv(tid, "unknown_parent")
                if fd < table[par][1] or fd > table[par][2]:
                    findings.append({"kind": "not_copending", "ref": pid})
        checked = 0
        for item in disclaimers:
            if not isinstance(item, str):
                return u.inv(tid, "bad_disclaimer")
            if item.count("|") != 1:
                return u.inv(tid, "bad_disclaimer")
            a, b = item.split("|", 1)
            a = a.strip()
            b = b.strip()
            if a == "" or b == "" or len(a) > 40 or len(b) > 40:
                return u.inv(tid, "bad_disclaimer")
            if a not in table or b not in table:
                return u.inv(tid, "unknown_patent")
            checked += 1
            if table[a][3] != table[b][3]:
                findings.append({"kind": "owner_mismatch", "ref": a + "|" + b})
        findings.sort(key=lambda x: (x["kind"], x["ref"]))
        return {"task_id": tid, "status": "valid", "patent_count": len(table), "td_pairs_checked": checked, "violations": findings, "copending_ok": not any(x["kind"] == "not_copending" for x in findings), "owner_parity_ok": not any(x["kind"] == "owner_mismatch" for x in findings), "result": "pass" if len(findings) == 0 else "fail"}

    def fn_check_fto(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "not_object")
        missing = [k for k in ("limitations", "evidence") if k not in d or d[k] is None or (isinstance(d[k], str) and d[k].strip() == "")]
        if missing:
            return u.need(tid, missing)
        limits = d["limitations"]
        rows = d["evidence"]
        if not isinstance(limits, list) or len(limits) == 0 or len(limits) > 50:
            return u.inv(tid, "bad_limitations")
        if not isinstance(rows, list) or len(rows) > 100:
            return u.inv(tid, "bad_evidence_rows")
        known_ids = set()
        ids = []
        for lim in limits:
            if not isinstance(lim, str) or len(lim) < 2 or len(lim) > 10:
                return u.inv(tid, "bad_limitation_id")
            if not (all("0" <= c <= "9" for c in lim[:-1]) and "a" <= lim[-1] <= "z"):
                return u.inv(tid, "bad_limitation_id")
            if lim in known_ids:
                return u.inv(tid, "duplicate_limitation")
            known_ids.add(lim)
            ids.append(lim)
        state = {}
        for row in rows:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_evidence_row")
            el = u.str_id(row.get("el"), 10)
            st = row.get("st")
            ev = row.get("ev")
            if el is None or el not in known_ids:
                return u.inv(tid, "unknown_element")
            if st != "met" and st != "partial" and st != "gap":
                return u.inv(tid, "bad_status")
            if not isinstance(ev, str) or ev.strip() == "" or len(ev) > 200:
                return u.inv(tid, "bad_evidence")
            if el not in state:
                state[el] = False
            if st == "met":
                state[el] = True
        ids.sort()
        matrix = []
        missing_ids = []
        for el in ids:
            covered = state.get(el, False)
            matrix.append({"element": el, "covered": covered})
            if not covered:
                missing_ids.append(el)
        return {"task_id": tid, "status": "valid", "element_count": len(ids), "covered_count": len(ids) - len(missing_ids), "unaddressed": missing_ids, "matrix": matrix, "result": "complete" if len(missing_ids) == 0 else "incomplete"}

    CHECK_FNS = {
        "leg-oss-copyleft-warranty": fn_check_oss,
        "leg-patent-aia102-cutoff-audit": fn_check_aia,
        "leg-patent-antecedent-lint": fn_check_ante,
        "leg-patent-family-priority-td": fn_check_family,
        "leg-patent-fto-claim-chart": fn_check_fto,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_redact(tid, d, u):
        if type(d) is not dict or not set(d.keys()).issubset({"pages", "log", "log_csv"}) or ("log" in d and "log_csv" in d):
            return u.inv(tid, "bad_shape")
        lacking = []
        if d.get("pages") is None:
            lacking.append("pages")
        if "log_csv" in d:
            if d["log_csv"] is None:
                lacking.append("log_csv")
        elif d.get("log") is None:
            lacking.append("log")
        if lacking:
            return u.need(tid, lacking)
        raw_pg = d["pages"]
        if type(raw_pg) is not list or not (1 <= len(raw_pg) <= 50):
            return u.inv(tid, "bad_pages")
        pg_boxes = {}
        for item in raw_pg:
            if type(item) is not dict or set(item.keys()) != {"bate", "boxes"}:
                return u.inv(tid, "bad_page")
            bid = u.str_id(item["bate"], 20)
            bcnt = u.int_in(item["boxes"], 1, 100000)
            if bid is None or bcnt is None:
                return u.inv(tid, "bad_page")
            if bid in pg_boxes:
                return u.inv(tid, "dup_page")
            pg_boxes[bid] = bcnt
        valid_codes = frozenset(("AC", "WP", "PII", "CONF", "STAT"))
        triples = []
        if "log_csv" in d:
            parsed = u.parse_csv(d["log_csv"], ("bate", "code", "note"), 50)
            if not parsed:
                return u.inv(tid, "bad_log")
            triples = [(r[0], r[1], r[2]) for r in parsed]
        else:
            raw_lg = d["log"]
            if type(raw_lg) is not list or not (1 <= len(raw_lg) <= 50):
                return u.inv(tid, "bad_log")
            for obj in raw_lg:
                if type(obj) is not dict or set(obj.keys()) != {"bate", "code", "note"}:
                    return u.inv(tid, "bad_log")
                if not all(type(obj[k]) is str for k in ("bate", "code", "note")):
                    return u.inv(tid, "bad_log")
                triples.append((obj["bate"], obj["code"], obj["note"]))
        logged = {}
        for rb, rcode, rnote in triples:
            bid = u.str_id(rb, 20)
            if bid is None:
                return u.inv(tid, "bad_log")
            if type(rcode) is not str or rcode not in valid_codes:
                return u.inv(tid, "bad_code")
            if u.str_id(rnote, 200) is None:
                return u.inv(tid, "bad_note")
            if bid in logged:
                return u.inv(tid, "dup_log")
            logged[bid] = rcode
        if not set(pg_boxes).issubset(logged):
            return u.inv(tid, "missing_log")
        if not set(logged).issubset(pg_boxes):
            return u.inv(tid, "extra_log")
        return {
            "task_id": tid, "status": "valid", "page_count": len(pg_boxes),
            "log_count": len(logged), "total_boxes": sum(pg_boxes.values()),
            "codes": sorted(set(logged.values())),
        }

    def fn_check_delta(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "pairs" not in d or d["pairs"] is None:
            return u.need(tid, ["pairs"])
        raw_p = d["pairs"]
        if type(raw_p) is not list or not (1 <= len(raw_p) <= 50):
            return u.inv(tid, "bad_pairs")
        limits = {"days": (0, 3650), "pct": (0, 10000), "usd": (0, 10**12), "mult": (1, 100000)}
        by_cid = {}
        for obj in raw_p:
            if type(obj) is not dict or set(obj.keys()) != {"cid", "kind", "before", "after"}:
                return u.inv(tid, "bad_pair")
            cid = u.str_id(obj["cid"], 20)
            if cid is None:
                return u.inv(tid, "bad_pair")
            if cid in by_cid:
                return u.inv(tid, "dup_cid")
            kname = obj["kind"]
            if type(kname) is not str or kname not in limits:
                return u.inv(tid, "bad_kind")
            lo, hi = limits[kname]
            bef = u.int_in(obj["before"], lo, hi)
            aft = u.int_in(obj["after"], lo, hi)
            if bef is None or aft is None:
                return u.inv(tid, "bad_num")
            by_cid[cid] = {"cid": cid, "kind": kname, "before": bef, "after": aft, "delta": aft - bef}
        ordered = [by_cid[k] for k in sorted(by_cid)]
        n_up = sum(1 for r in ordered if r["delta"] > 0)
        n_down = sum(1 for r in ordered if r["delta"] < 0)
        return {
            "task_id": tid, "status": "valid", "row_count": len(ordered),
            "rows": ordered, "up": n_up, "down": n_down, "flat": len(ordered) - n_up - n_down,
        }

    def fn_check_theme(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if "comments" not in d or d["comments"] is None:
            return u.need(tid, ["comments"])
        raw_c = d["comments"]
        if type(raw_c) is not list or not (1 <= len(raw_c) <= 60):
            return u.inv(tid, "bad_comments")
        theme_order = ("liability", "ip", "term", "dpa")
        valid_themes = frozenset(theme_order)
        seen_ids = set()
        by_theme = {th: ([], set()) for th in theme_order}
        for obj in raw_c:
            if type(obj) is not dict or set(obj.keys()) != {"id", "section", "theme"}:
                return u.inv(tid, "bad_comment")
            cid = u.str_id(obj["id"], 30)
            sec = u.str_id(obj["section"], 30)
            if cid is None or sec is None:
                return u.inv(tid, "bad_comment")
            th = obj["theme"]
            if type(th) is not str or th not in valid_themes:
                return u.inv(tid, "bad_theme")
            if cid in seen_ids:
                return u.inv(tid, "dup_id")
            seen_ids.add(cid)
            by_theme[th][0].append(cid)
            by_theme[th][1].add(sec)
        groups = [
            {"theme": th, "count": len(by_theme[th][0]), "ids": sorted(by_theme[th][0]), "sections": sorted(by_theme[th][1])}
            for th in theme_order if by_theme[th][0]
        ]
        return {"task_id": tid, "status": "valid", "total": len(seen_ids), "theme_count": len(groups), "groups": groups}

    def fn_check_referral(tid, d, u):
        import calendar as _cal
        import datetime as _dt
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        fields = ("partner", "fee_bp", "reg_days", "trigger", "clawback_days", "tail_months", "start")
        lacking = [k for k in fields if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        pname = u.str_id(d["partner"], 60)
        if pname is None:
            return u.inv(tid, "bad_partner")
        bp_v = u.int_in(d["fee_bp"], 0, 10000)
        if bp_v is None:
            return u.inv(tid, "bad_bp")
        reg_d = u.int_in(d["reg_days"], 1, 365)
        if reg_d is None:
            return u.inv(tid, "bad_reg")
        trig_v = d["trigger"]
        if type(trig_v) is not str or trig_v not in frozenset(("invoice", "cash")):
            return u.inv(tid, "bad_trigger")
        claw_d = u.int_in(d["clawback_days"], 0, 730)
        if claw_d is None:
            return u.inv(tid, "bad_claw")
        tail_m = u.int_in(d["tail_months"], 0, 120)
        if tail_m is None:
            return u.inv(tid, "bad_tail")
        start_dt = u.parse_date(d["start"])
        if start_dt is None:
            return u.inv(tid, "bad_start")
        reg_exp = (start_dt + _dt.timedelta(days=reg_d)).isoformat()
        tot_m = start_dt.year * 12 + (start_dt.month - 1) + tail_m
        ty, tm0 = divmod(tot_m, 12)
        tm = tm0 + 1
        tday = min(start_dt.day, _cal.monthrange(ty, tm)[1])
        tail_dt = _dt.date(ty, tm, tday).isoformat()
        return {
            "task_id": tid, "status": "valid", "partner": pname, "fee_bp": bp_v,
            "fee_pct": f"{bp_v // 100}.{bp_v % 100:02d}", "reg_days": reg_d,
            "reg_expires": reg_exp, "trigger": trig_v, "clawback_days": claw_d,
            "tail_months": tail_m, "tail_ends": tail_dt,
        }

    def fn_check_territory(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        fields = ("partner", "exclusive", "non_exclusive", "discount_bp", "min_quota_cents", "carve_outs")
        lacking = [k for k in fields if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        pname = u.str_id(d["partner"], 60)
        if pname is None:
            return u.inv(tid, "bad_partner")
        raw_ex, raw_nx = d["exclusive"], d["non_exclusive"]
        if type(raw_ex) is not list or len(raw_ex) > 30 or type(raw_nx) is not list or len(raw_nx) > 30:
            return u.inv(tid, "bad_terr")
        seen_t = set()
        ex_out, nx_out = [], []
        for src, dst in ((raw_ex, ex_out), (raw_nx, nx_out)):
            for entry in src:
                val = u.str_id(entry, 30)
                if val is None:
                    return u.inv(tid, "bad_terr")
                if val in seen_t:
                    return u.inv(tid, "dup_terr")
                seen_t.add(val)
                dst.append(val)
        if not seen_t:
            return u.inv(tid, "bad_terr")
        disc_bp = u.int_in(d["discount_bp"], 0, 10000)
        if disc_bp is None:
            return u.inv(tid, "bad_disc")
        quota_c = u.int_in(d["min_quota_cents"], 0, 10**12)
        if quota_c is None:
            return u.inv(tid, "bad_quota")
        raw_co = d["carve_outs"]
        if type(raw_co) is not list or len(raw_co) > 30:
            return u.inv(tid, "bad_carve")
        co_set = set()
        for entry in raw_co:
            val = u.str_id(entry, 40)
            if val is None:
                return u.inv(tid, "bad_carve")
            if val in co_set:
                return u.inv(tid, "dup_carve")
            co_set.add(val)
        return {
            "task_id": tid, "status": "valid", "partner": pname,
            "exclusive": sorted(ex_out), "non_exclusive": sorted(nx_out),
            "territory_count": len(seen_t), "discount_bp": disc_bp,
            "discount_pct": f"{disc_bp // 100}.{disc_bp % 100:02d}",
            "min_quota_cents": quota_c, "monthly_min_cents": u.div_he(quota_c, 12),
            "carve_outs": sorted(co_set), "carve_out_count": len(co_set),
        }

    CHECK_FNS = {
        "leg-redaction-log-completeness": fn_check_redact,
        "leg-redline-numeric-delta": fn_check_delta,
        "leg-redline-theme-consolidate": fn_check_theme,
        "leg-referral-payout-rules": fn_check_referral,
        "leg-reseller-territory-audit": fn_check_territory,
    }
    return CHECK_FNS


def _init_b3():
    def chk_order_form(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("sku", "unit_cents", "seats", "term_months", "uplift_bp", "cap_bp")
        miss = []
        for k in keys:
            if d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        sku_v = u.str_id(d.get("sku"), 80)
        unit_v = u.int_in(d.get("unit_cents"), 0, 10 ** 9)
        seats_v = u.int_in(d.get("seats"), 1, 10 ** 6)
        term_v = u.int_in(d.get("term_months"), 1, 120)
        up_v = u.int_in(d.get("uplift_bp"), 0, 10000)
        cap_v = u.int_in(d.get("cap_bp"), 0, 10000)
        if None in (sku_v, unit_v, seats_v, term_v, up_v, cap_v):
            return u.inv(tid, "bad_input")
        if term_v != 12 and term_v != 24 and term_v != 36:
            return u.inv(tid, "bad_input")
        eff_v = up_v if up_v <= cap_v else cap_v
        acv_v = unit_v * seats_v * 12
        yrs = term_v // 12
        tcv_v = 0
        yr_amt = acv_v
        for j in range(yrs):
            tcv_v += yr_amt
            if j + 1 < yrs:
                yr_amt = u.div_he(yr_amt * (10000 + eff_v), 10000)
        if d.get("acv_quoted_cents") is not None:
            q = u.int_in(d.get("acv_quoted_cents"), 0, 10 ** 15)
            if q is None or q != acv_v:
                return u.inv(tid, "bad_input")
        if d.get("tcv_quoted_cents") is not None:
            q2 = u.int_in(d.get("tcv_quoted_cents"), 0, 10 ** 15)
            if q2 is None or q2 != tcv_v:
                return u.inv(tid, "bad_input")
        return {
            "task_id": tid, "status": "valid", "sku": sku_v, "seats": seats_v,
            "term_months": term_v, "years": yrs, "uplift_cap_bp": cap_v,
            "effective_uplift_bp": eff_v, "acv_cents": acv_v, "tcv_cents": tcv_v,
        }

    def chk_overage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("quota", "used", "tiers"):
            if d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        q_v = u.int_in(d.get("quota"), 0, 10 ** 12)
        u_v = u.int_in(d.get("used"), 0, 10 ** 12)
        tv = d.get("tiers")
        if q_v is None or u_v is None or not isinstance(tv, list) or len(tv) < 1 or len(tv) > 20:
            return u.inv(tid, "bad_input")
        last = 0
        parsed = []
        for item in tv:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            upto = u.int_in(item.get("up_to"), 1, 10 ** 12)
            rate = u.int_in(item.get("rate_cents"), 0, 10 ** 9)
            if upto is None or rate is None or upto <= last:
                return u.inv(tid, "bad_input")
            parsed.append((upto, rate))
            last = upto
        extra = u_v - q_v if u_v > q_v else 0
        rem = extra
        lo = 0
        total = 0
        n_applied = 0
        for upto, rate in parsed:
            if rem == 0:
                break
            cap_span = upto - lo
            units = rem if rem < cap_span else cap_span
            total += units * rate
            rem -= units
            lo = upto
            if units > 0:
                n_applied += 1
        if rem > 0:
            return u.inv(tid, "bad_input")
        if d.get("billed_cents") is not None:
            bill = u.int_in(d.get("billed_cents"), 0, 10 ** 15)
            if bill is None or bill != total:
                return u.inv(tid, "bad_input")
        return {
            "task_id": tid, "status": "valid", "committed_quota": q_v,
            "used_units": u_v, "excess_units": extra, "tiers_applied": n_applied,
            "overage_cents": total,
        }

    def chk_safe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("pre_money_shares", "investment_cents", "post_money_cap_cents", "discount_bp", "series_a_price_cents")
        miss = [k for k in fields if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pre_v = u.int_in(d.get("pre_money_shares"), 1, 10 ** 12)
        inv_v = u.int_in(d.get("investment_cents"), 1, 10 ** 15)
        cap_v = u.int_in(d.get("post_money_cap_cents"), 1, 10 ** 15)
        disc_v = u.int_in(d.get("discount_bp"), 0, 9999)
        price_v = u.int_in(d.get("series_a_price_cents"), 1, 10 ** 12)
        if pre_v is None or inv_v is None or cap_v is None or disc_v is None or price_v is None:
            return u.inv(tid, "bad_input")
        c_price = u.div_he(cap_v, pre_v)
        d_price = u.div_he(price_v * (10000 - disc_v), 10000)
        eff_v = c_price if c_price <= d_price else d_price
        if eff_v <= 0:
            return u.inv(tid, "bad_input")
        share_v = u.div_he(inv_v, eff_v)
        own_v = u.div_he(inv_v * 10000, cap_v)
        return {
            "task_id": tid, "status": "valid", "pre_money_shares": pre_v,
            "cap_price_cents": c_price, "discount_price_cents": d_price,
            "effective_price_cents": eff_v, "post_money_ownership_bp": own_v,
            "converted_shares": share_v, "cap_applied": c_price <= d_price,
        }

    def chk_scc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("flows") is None:
            return u.need(tid, ["flows"])
        fl = d.get("flows")
        if not isinstance(fl, list) or len(fl) < 1 or len(fl) > 10:
            return u.inv(tid, "bad_input")
        mods = {
            ("controller", "controller"): "C2C",
            ("controller", "processor"): "C2P",
            ("processor", "processor"): "P2P",
            ("processor", "controller"): "P2C",
        }
        res = []
        for f in fl:
            if not isinstance(f, dict):
                return u.inv(tid, "bad_input")
            r1 = u.str_id(f.get("exporter"), 40)
            r2 = u.str_id(f.get("importer"), 40)
            if r1 is None or r2 is None or (r1, r2) not in mods:
                return u.inv(tid, "bad_input")
            flags = (f.get("annex_i"), f.get("annex_ii"), f.get("annex_iii"), f.get("docking"))
            for b in flags:
                if type(b) is not bool:
                    return u.inv(tid, "bad_input")
            if not all(flags):
                return u.inv(tid, "bad_input")
            op = u.int_in(f.get("option"), 1, 2)
            nd = u.int_in(f.get("notice_days"), 0, 365)
            if op is None or nd is None:
                return u.inv(tid, "bad_input")
            if op == 2 and nd < 15:
                return u.inv(tid, "bad_input")
            res.append({"module": mods[(r1, r2)], "option": op, "notice_days": nd, "annex_ok": True})
        return {"task_id": tid, "status": "valid", "count": len(res), "results": res}

    def chk_search(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if d.get("terms") is None:
            return u.need(tid, ["terms"])
        terms = d.get("terms")
        if not isinstance(terms, list) or len(terms) < 1 or len(terms) > 20:
            return u.inv(tid, "bad_input")
        def valid_q(s):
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
        th = 0
        tf = 0
        for item in terms:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            qv = item.get("q")
            hv = u.int_in(item.get("hits"), 0, 10 ** 12)
            fv = u.int_in(item.get("family"), 0, 10 ** 12)
            if not isinstance(qv, str) or not qv.strip() or len(qv) > 400 or hv is None or fv is None:
                return u.inv(tid, "bad_input")
            if fv < hv or not valid_q(qv):
                return u.inv(tid, "bad_input")
            th += hv
            tf += fv
        return {
            "task_id": tid, "status": "valid", "term_count": len(terms),
            "total_hits": th, "total_family_hits": tf,
            "family_delta": tf - th, "syntax_ok": True,
            "balanced": True, "quotes_closed": True, "proximity_ok": True,
        }

    CHECK_FNS = {
        "leg-saas-order-form-acv": chk_order_form,
        "leg-saas-overage-rate-check": chk_overage,
        "leg-safe-cap-discount-convert": chk_safe,
        "leg-scc-2021-module-select": chk_scc,
        "leg-search-term-syntax-lint": chk_search,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "OEM white-label license text to branding, royalty % & min-commit JSON": "leg-oem-royalty-schedule",
  "Board consents, Bylaws & state annual reports to officer slate parity": "leg-officer-director-slate-qa",
  "Pre-money valuation + investment + target pool % to exact pool top-up": "leg-option-pool-shuffle-calc",
  "Multi-doc contract stack to precedence hierarchy & conflict-rule JSON": "leg-order-precedence-check",
  "UK/EU cases & statutes metadata to OSCOLA 4th Ed. citation list": "leg-oscola-uk-eu-cite-norm",
  "OSS clause text to banned copyleft licenses, SBOM cadence & cure JSON": "leg-oss-copyleft-warranty",
  "Patent effective filing date + prior-art CSV to AIA 102(a)/(b) screen": "leg-patent-aia102-cutoff-audit",
  "Patent claim set text to antecedent-basis & orphan-term audit JSON": "leg-patent-antecedent-lint",
  "Patent family tree + terminal disclaimers to common-ownership audit": "leg-patent-family-priority-td",
  "FTO target product specs + claim limitations to element-coverage matrix": "leg-patent-fto-claim-chart",
  "Redacted document manifest + redaction log CSV to reason-code parity": "leg-redaction-log-completeness",
  "Matched redline clause pairs to exact numeric/day/dollar delta table": "leg-redline-numeric-delta",
  "Section-level redline comments JSON to deduplicated negotiation tracker": "leg-redline-theme-consolidate",
  "Channel referral agreement text to commission %, attribution & tail JSON": "leg-referral-payout-rules",
  "Distributor & reseller agreement text to territory, discount & quota JSON": "leg-reseller-territory-audit",
  "SaaS Order Form PDF text to SKU, seat, escalation & TCV cent JSON": "leg-saas-order-form-acv",
  "Contracted overage pricing tier + API call logs to excess-usage fee JSON": "leg-saas-overage-rate-check",
  "Post-money & pre-money SAFE ledger + Series A inputs to share conversion": "leg-safe-cap-discount-convert",
  "Data-transfer role & flow matrix to EU 2021 SCC Module 1-4 & Annex audit": "leg-scc-2021-module-select",
  "eDiscovery search-term hit report (STR) strings to boolean syntax audit": "leg-search-term-syntax-lint"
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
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
