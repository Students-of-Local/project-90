#!/usr/bin/env python3
"""Clean-room independent verifier for leg-payment-terms-deviation."""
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
  "leg-payment-terms-deviation": "leg-payment-terms-deviation",
  "leg-priv-log-waiver-linter": "leg-priv-log-waiver-linter",
  "leg-privacy-by-design-rfc-gate": "leg-privacy-by-design-rfc-gate",
  "leg-privacy-policy-sdk-gap": "leg-privacy-policy-sdk-gap",
  "leg-probate-estate-accounting": "leg-probate-estate-accounting",
  "leg-residual-feedback-risk": "leg-residual-feedback-risk",
  "leg-rofr-cosale-notice-calc": "leg-rofr-cosale-notice-calc",
  "leg-rpt-audit-committee-log": "leg-rpt-audit-committee-log",
  "leg-rsu-tax-netting-tieout": "leg-rsu-tax-netting-tieout",
  "leg-rule26-expert-disclosure": "leg-rule26-expert-disclosure",
  "leg-section-numbering-sequence": "leg-section-numbering-sequence",
  "leg-settlement-agreement-terms": "leg-settlement-agreement-terms",
  "leg-side-letter-override-map": "leg-side-letter-override-map",
  "leg-signal-weight-order-lint": "leg-signal-weight-order-lint",
  "leg-signatory-authority-check": "leg-signatory-authority-check",
  "leg-url-terms-unilateral-flag": "leg-url-terms-unilateral-flag",
  "leg-uwc-board-all-sigs-audit": "leg-uwc-board-all-sigs-audit",
  "leg-vendor-risk-tier-calc": "leg-vendor-risk-tier-calc",
  "leg-verdict-form-skip-graph": "leg-verdict-form-skip-graph",
  "leg-voting-dragalong-threshold": "leg-voting-dragalong-threshold"
}
REQ_FIELDS = {
  "leg-payment-terms-deviation": [
    "net_days",
    "dispute_window_days",
    "late_fee_monthly_bps",
    "statutory_cap_bps",
    "policy_floor_days"
  ],
  "leg-priv-log-waiver-linter": [
    "counsel_domains"
  ],
  "leg-privacy-by-design-rfc-gate": [
    "rfc_md",
    "retention_ttl_days"
  ],
  "leg-privacy-policy-sdk-gap": [
    "policy_text",
    "sdk_categories"
  ],
  "leg-probate-estate-accounting": [
    "beginning_inventory_cents",
    "ending_balance_cents"
  ],
  "leg-residual-feedback-risk": [
    "text"
  ],
  "leg-rofr-cosale-notice-calc": [
    "date",
    "p_days",
    "s_days",
    "sale",
    "holders"
  ],
  "leg-rpt-audit-committee-log": [
    "txns",
    "floor"
  ],
  "leg-rsu-tax-netting-tieout": [
    "vests",
    "fed_bp",
    "state_bp",
    "fica_bp"
  ],
  "leg-rule26-expert-disclosure": [
    "date",
    "opinions",
    "facts",
    "exhibits",
    "pubs",
    "trials",
    "rate"
  ],
  "leg-section-numbering-sequence": [
    "sections"
  ],
  "leg-settlement-agreement-terms": [
    "installments",
    "gross_cents",
    "dismissal_days",
    "carveouts"
  ],
  "leg-side-letter-override-map": [
    "parent_sections",
    "side_letters"
  ],
  "leg-signal-weight-order-lint": [
    "citations"
  ],
  "leg-signatory-authority-check": [
    "tcv_cents",
    "signer_title",
    "term_years"
  ],
  "leg-url-terms-unilateral-flag": [
    "clause",
    "notice_days",
    "min_notice_days"
  ],
  "leg-uwc-board-all-sigs-audit": [
    "dirs",
    "sigs",
    "eff",
    "res",
    "req"
  ],
  "leg-vendor-risk-tier-calc": [
    "pii",
    "prod",
    "spend",
    "fourth",
    "crit"
  ],
  "leg-verdict-form-skip-graph": [
    "qs",
    "rules",
    "start"
  ],
  "leg-voting-dragalong-threshold": [
    "pref_yes",
    "pref_total",
    "pref_pct",
    "common_yes",
    "common_total",
    "common_pct",
    "board_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-payment-terms-deviation": [
    "dispute_window_days",
    "late_fee_monthly_bps",
    "net_days",
    "policy_floor_days",
    "statutory_cap_bps"
  ],
  "leg-priv-log-waiver-linter": [
    "counsel_domains",
    "priv_log_csv",
    "rows"
  ],
  "leg-privacy-by-design-rfc-gate": [
    "retention_ttl_days",
    "rfc_md"
  ],
  "leg-privacy-policy-sdk-gap": [
    "policy_text",
    "sdk_categories"
  ],
  "leg-probate-estate-accounting": [
    "beginning_inventory_cents",
    "ending_balance_cents",
    "entries",
    "ledger_csv"
  ],
  "leg-residual-feedback-risk": [
    "text"
  ],
  "leg-rofr-cosale-notice-calc": [
    "date",
    "holders",
    "p_days",
    "s_days",
    "sale"
  ],
  "leg-rpt-audit-committee-log": [
    "floor",
    "pay_csv",
    "txns"
  ],
  "leg-rsu-tax-netting-tieout": [
    "fed_bp",
    "fica_bp",
    "state_bp",
    "vest_csv",
    "vests"
  ],
  "leg-rule26-expert-disclosure": [
    "date",
    "exhibits",
    "facts",
    "opinions",
    "pubs",
    "rate",
    "trials"
  ],
  "leg-section-numbering-sequence": [
    "sections"
  ],
  "leg-settlement-agreement-terms": [
    "carveouts",
    "dismissal_days",
    "gross_cents",
    "installments"
  ],
  "leg-side-letter-override-map": [
    "parent_sections",
    "side_letters"
  ],
  "leg-signal-weight-order-lint": [
    "citations"
  ],
  "leg-signatory-authority-check": [
    "doa_csv",
    "doa_matrix",
    "signer_title",
    "tcv_cents",
    "term_years"
  ],
  "leg-url-terms-unilateral-flag": [
    "clause",
    "min_notice_days",
    "notice_days"
  ],
  "leg-uwc-board-all-sigs-audit": [
    "dirs",
    "eff",
    "req",
    "res",
    "sigs"
  ],
  "leg-vendor-risk-tier-calc": [
    "crit",
    "fourth",
    "pii",
    "prod",
    "spend"
  ],
  "leg-verdict-form-skip-graph": [
    "qs",
    "rules",
    "start"
  ],
  "leg-voting-dragalong-threshold": [
    "board_ok",
    "common_pct",
    "common_total",
    "common_yes",
    "pref_pct",
    "pref_total",
    "pref_yes"
  ]
}.items()}
CSV_MODES = {
  "leg-priv-log-waiver-linter": [
    "rows",
    "priv_log_csv"
  ],
  "leg-probate-estate-accounting": [
    "entries",
    "ledger_csv"
  ],
  "leg-rpt-audit-committee-log": [
    "txns",
    "pay_csv"
  ],
  "leg-rsu-tax-netting-tieout": [
    "vests",
    "vest_csv"
  ],
  "leg-signatory-authority-check": [
    "doa_matrix",
    "doa_csv"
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
        if csv_pair is not None:
            jf, cf = csv_pair
            miss = [k for k in req if k not in (jf, cf)]
            miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
        return _H.need(tid, list(req))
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
    def fn_check_payment_terms(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = []
        for k in ("net_days", "dispute_window_days", "late_fee_monthly_bps", "statutory_cap_bps", "policy_floor_days"):
            if k not in d: need.append(k)
        if need: return u.need(tid, need)
        n = u.int_in(d.get("net_days"), 1, 365)
        w = u.int_in(d.get("dispute_window_days"), 0, 180)
        bps = u.int_in(d.get("late_fee_monthly_bps"), 0, 10000)
        lim = u.int_in(d.get("statutory_cap_bps"), 0, 10000)
        fl = u.int_in(d.get("policy_floor_days"), 0, 365)
        if any(x is None for x in (n, w, bps, lim, fl)): return u.inv(tid, "bad_input")
        under_cap = bps <= lim
        return {"task_id": tid, "status": "valid", "net_days": n, "dispute_window_days": w, "late_fee_monthly_bps": bps, "statutory_cap_bps": lim, "policy_floor_breach": n < fl, "within_cap": under_cap, "deviation": "below_policy_floor" if n < fl else "none", "fee_flag": "above_statutory_cap" if not under_cap else "ok"}

    def fn_check_priv_log(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        need = []
        if "counsel_domains" not in d: need.append("counsel_domains")
        if "rows" not in d and "priv_log_csv" not in d: need.extend(["rows", "priv_log_csv"])
        if need: return u.need(tid, need)
        cd = d.get("counsel_domains")
        if not isinstance(cd, list) or len(cd) == 0 or len(cd) > 20: return u.inv(tid, "bad_input")
        roster = set()
        for x in cd:
            if not isinstance(x, str): return u.inv(tid, "bad_input")
            s = x.strip().lower()
            if s == "" or len(s) > 80 or " " in s: return u.inv(tid, "bad_input")
            roster.add(s)
        header = ("author", "recipient", "privilege_type", "pages", "withheld", "description")
        if "priv_log_csv" in d:
            raw = d.get("priv_log_csv")
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(table, list) or len(table) == 0: return u.inv(tid, "bad_csv")
            for r in table:
                if not isinstance(r, list) or len(r) != 6: return u.inv(tid, "bad_csv")
        else:
            src = d.get("rows")
            if not isinstance(src, list) or len(src) > 50: return u.inv(tid, "bad_input")
            table = []
            for it in src:
                if not isinstance(it, dict): return u.inv(tid, "bad_input")
                a, b, p, ds = it.get("author"), it.get("recipient"), it.get("privilege_type"), it.get("description")
                pg, wh = it.get("pages"), it.get("withheld")
                if not all(isinstance(z, str) for z in (a, b, p, ds)): return u.inv(tid, "bad_input")
                if not isinstance(pg, int) or isinstance(pg, bool) or not isinstance(wh, bool): return u.inv(tid, "bad_input")
                table.append([a, b, p, str(pg), "true" if wh else "false", ds])
        dm = ee = di = cnt = 0
        enum_ok = {"attorney_client", "work_product", "attorney_work_product"}
        boiler = {"privileged", "privileged and confidential", "privileged & confidential", "attorney client communication", "attorney-client communication"}
        for r in table:
            cnt += 1
            a, b, p, pgc, whc, ds = r
            pg = u.csv_int(str(pgc), 1, 5000)
            wh = u.csv_bool(str(whc))
            if pg is None or wh is None: return u.inv(tid, "bad_input")
            if not all(isinstance(z, str) for z in (a, b, p, ds)): return u.inv(tid, "bad_input")
            if p.strip().lower() not in enum_ok: ee += 1
            aa, bb = a.strip().lower(), b.strip().lower()
            ad = aa.split("@", 1)[1] if "@" in aa else ""
            bd = bb.split("@", 1)[1] if "@" in bb else ""
            if ad not in roster or bd not in roster: dm += 1
            low = ds.strip().lower()
            if len(low) < 12 or low in boiler: di += 1
        return {"task_id": tid, "status": "valid", "row_count": cnt, "domain_mismatches": dm, "enum_errors": ee, "description_issues": di, "pass": dm == 0 and ee == 0 and di == 0}

    def fn_check_privacy_rfc(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        missing = []
        for k in ("rfc_md", "retention_ttl_days"):
            if k not in d: missing.append(k)
        if missing: return u.need(tid, missing)
        text = d.get("rfc_md")
        ttl = u.int_in(d.get("retention_ttl_days"), 1, 3650)
        if not isinstance(text, str) or len(text) == 0 or len(text) > 20000 or ttl is None: return u.inv(tid, "bad_input")
        low = text.lower()
        a = ("data field" in low) or ("data-field" in low) or ("data_fields" in low)
        b = ("lawful basis" in low) or ("lawful_basis" in low)
        c = "minimiz" in low
        e = "encrypt" in low
        r = ("retention" in low) and ttl > 0
        h = ("dsar" in low) or ("data subject" in low and "delet" in low)
        return {"task_id": tid, "status": "valid", "data_fields": a, "lawful_basis": b, "minimization": c, "encryption": e, "retention_ttl": r, "dsar_hook": h, "gate_passed": a and b and c and e and r and h}

    def fn_check_sdk_gap(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        missing = []
        for k in ("policy_text", "sdk_categories"):
            if k not in d: missing.append(k)
        if missing: return u.need(tid, missing)
        text = d.get("policy_text")
        cats = d.get("sdk_categories")
        if not isinstance(text, str) or len(text) == 0 or len(text) > 20000: return u.inv(tid, "bad_input")
        if not isinstance(cats, list) or len(cats) == 0 or len(cats) > 20: return u.inv(tid, "bad_input")
        allowed = {"location", "idfa", "contacts", "crash"}
        norm = []
        for x in cats:
            if not isinstance(x, str): return u.inv(tid, "bad_input")
            y = x.strip().lower()
            if y not in allowed: return u.inv(tid, "bad_input")
            norm.append(y)
        uniq = set(norm)
        low = text.lower()
        hit = 0
        for c in uniq:
            if c in low: hit += 1
        gapn = len(uniq) - hit
        purpose = ("share" in low) or ("disclos" in low) or ("third party" in low) or ("third-part" in low)
        return {"task_id": tid, "status": "valid", "sdk_count": len(uniq), "disclosed_count": hit, "gap_count": gapn, "gap_detected": gapn > 0, "purpose_disclosed": purpose, "compliant": gapn == 0 and purpose}

    def fn_check_estate_acct(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        missing = []
        if "beginning_inventory_cents" not in d: missing.append("beginning_inventory_cents")
        if "ending_balance_cents" not in d: missing.append("ending_balance_cents")
        if "entries" not in d and "ledger_csv" not in d: missing.extend(["entries", "ledger_csv"])
        if missing: return u.need(tid, missing)
        begin = u.int_in(d.get("beginning_inventory_cents"), 0, 1000000000000)
        end = u.int_in(d.get("ending_balance_cents"), 0, 1000000000000)
        if begin is None or end is None: return u.inv(tid, "bad_input")
        header = ("kind", "amount_cents", "posted")
        if "ledger_csv" in d:
            raw = d.get("ledger_csv")
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            table = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(table, list): return u.inv(tid, "bad_csv")
            for r in table:
                if not isinstance(r, list) or len(r) != 3: return u.inv(tid, "bad_csv")
        else:
            src = d.get("entries")
            if not isinstance(src, list) or len(src) > 50: return u.inv(tid, "bad_input")
            table = []
            for it in src:
                if not isinstance(it, dict): return u.inv(tid, "bad_input")
                kind, amt, posted = it.get("kind"), it.get("amount_cents"), it.get("posted")
                if not isinstance(kind, str): return u.inv(tid, "bad_input")
                if not isinstance(amt, int) or isinstance(amt, bool): return u.inv(tid, "bad_input")
                if not isinstance(posted, bool): return u.inv(tid, "bad_input")
                table.append([kind, str(amt), "true" if posted else "false"])
        cnt = inc = gain = disb = dist = loss = 0
        kinds = {"income", "gain", "disbursement", "distribution", "loss"}
        for r in table:
            kc, ac, pc = r
            if not isinstance(kc, str): return u.inv(tid, "bad_input")
            kind = kc.strip().lower()
            if kind not in kinds: return u.inv(tid, "bad_input")
            amt = u.csv_int(str(ac), 0, 1000000000000)
            posted = u.csv_bool(str(pc))
            if amt is None or posted is None or not posted: return u.inv(tid, "bad_input")
            cnt += 1
            if kind == "income": inc += amt
            elif kind == "gain": gain += amt
            elif kind == "disbursement": disb += amt
            elif kind == "distribution": dist += amt
            else: loss += amt
        expected = begin + inc + gain - disb - dist - loss
        diff = end - expected
        return {"task_id": tid, "status": "valid", "entry_count": cnt, "beginning_inventory_cents": begin, "income_cents": inc, "gains_cents": gain, "disbursements_cents": disb, "distributions_cents": dist, "losses_cents": loss, "expected_ending_cents": expected, "ending_balance_cents": end, "difference_cents": diff, "balanced": diff == 0}

    CHECK_FNS = {
        "leg-payment-terms-deviation": fn_check_payment_terms,
        "leg-priv-log-waiver-linter": fn_check_priv_log,
        "leg-privacy-by-design-rfc-gate": fn_check_privacy_rfc,
        "leg-privacy-policy-sdk-gap": fn_check_sdk_gap,
        "leg-probate-estate-accounting": fn_check_estate_acct,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_resid(tid, d, u):
        text = d.get("text")
        if type(text) is not str or len(text) == 0 or len(text) > 20000:
            return u.inv(tid, "bad_text")
        low, found, quotes = text.lower(), [], []
        hit = False
        for ph in ("unaided memory", "unaided-memory", "residuals"):
            pos = low.find(ph)
            if pos >= 0:
                hit = True
                quotes.append((pos, text[pos:pos + len(ph)]))
                break
        if hit:
            found.append("unaided_memory_residual")
        pos = low.find("trade secret")
        if pos >= 0:
            quotes.append((pos, text[pos:pos + 12]))
            excluded = ("exclude" in low or "carve-out" in low or "carve out" in low
                        or "does not apply" in low or "carveout" in low)
            if not excluded:
                found.append("trade_secret_exclusion_gap")
        pos = low.find("feedback")
        if pos >= 0:
            broad = ("irrevocable" in low or "perpetual" in low or "assign" in low
                     or "royalty-free" in low or "royalty free" in low)
            if broad:
                found.append("broad_feedback_ip_assignment")
                quotes.append((pos, text[pos:pos + 8]))
            pos2 = low.find("irrevocable")
            if pos2 >= 0:
                quotes.append((pos2, text[pos2:pos2 + 11]))
        found = sorted(set(found))
        ordered = sorted(quotes, key=lambda z: (z[0], z[1]))
        out_quotes = []
        for _, q in ordered:
            if q not in out_quotes:
                out_quotes.append(q)
        count = len(found)
        level = "high" if count >= 3 else ("medium" if count >= 1 else "low")
        return {"task_id": tid, "status": "valid", "risk_flags": found, "quotes": out_quotes, "risk_level": level}

    def fn_check_rofr(tid, d, u):
        from datetime import date
        start = u.parse_date(d.get("date"))
        if start is None:
            return u.inv(tid, "bad_date")
        primary_days = u.int_in(d.get("p_days"), 1, 365)
        secondary_days = u.int_in(d.get("s_days"), 1, 365)
        if primary_days is None or secondary_days is None:
            return u.inv(tid, "bad_period")
        sale = u.int_in(d.get("sale"), 1, 10 ** 12)
        if sale is None:
            return u.inv(tid, "bad_shares")
        rows = d.get("holders")
        if type(rows) is not list or len(rows) < 1 or len(rows) > 50:
            return u.inv(tid, "bad_holders")
        parsed, ids, total = [], set(), 0
        for row in rows:
            if type(row) is not dict or tuple(sorted(row.keys())) != ("id", "shares"):
                return u.inv(tid, "bad_holders")
            hid, shares = u.str_id(row.get("id"), 40), u.int_in(row.get("shares"), 1, 10 ** 15)
            if hid is None or shares is None or hid in ids:
                return u.inv(tid, "bad_holders")
            ids.add(hid)
            parsed.append((hid, shares))
            total = total + shares
        if sale > total:
            return u.inv(tid, "bad_shares")
        p_end = date.fromordinal(start.toordinal() + primary_days)
        sec_start = date.fromordinal(p_end.toordinal() + 1)
        sec_end = date.fromordinal(sec_start.toordinal() + secondary_days - 1)
        allot = [{"holder": hid, "shares": u.div_he(sale * shares, total)} for hid, shares in sorted(parsed, key=lambda z: z[0])]
        end_next = date.fromordinal(sec_end.toordinal() + 1).strftime("%Y%m%d")
        ics = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nSUMMARY:Secondary ROFR Window\r\n"
               "DTSTART;VALUE=DATE:" + sec_start.strftime("%Y%m%d") + "\r\nDTEND;VALUE=DATE:" + end_next
               + "\r\nEND:VEVENT\r\nEND:VCALENDAR")
        return {"task_id": tid, "status": "valid", "primary_start": start.isoformat(), "primary_end": p_end.isoformat(),
                "secondary_start": sec_start.isoformat(), "secondary_end": sec_end.isoformat(), "allotments": allot, "ics": ics}

    def fn_check_rpt(tid, d, u):
        floor = u.int_in(d.get("floor"), 0, 10 ** 9)
        if floor is None:
            return u.inv(tid, "bad_floor")
        roles, raw_csv, recs = ("director", "officer", "holder5", "vendor"), d.get("pay_csv"), []
        if raw_csv is not None:
            rows = u.parse_csv(raw_csv, ("id", "amt", "role", "approved"))
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                rid, amt = u.str_id(row[0], 40), u.csv_int(row[1], 0, 10 ** 12)
                if rid is None or amt is None or row[2] not in roles:
                    return u.inv(tid, "bad_row")
                appr = u.csv_bool(row[3])
                if appr is None:
                    return u.inv(tid, "bad_row")
                recs.append((rid, amt, row[2], appr))
        else:
            txns = d.get("txns")
            if type(txns) is not list or len(txns) > 50:
                return u.inv(tid, "bad_txns")
            for t in txns:
                if type(t) is not dict or tuple(sorted(t.keys())) != ("amt", "approved", "id", "role"):
                    return u.inv(tid, "bad_txns")
                rid, amt, role, appr = u.str_id(t.get("id"), 40), u.int_in(t.get("amt"), 0, 10 ** 12), t.get("role"), t.get("approved")
                if rid is None or amt is None or type(role) is not str or role not in roles or type(appr) is not bool:
                    return u.inv(tid, "bad_txns")
                recs.append((rid, amt, role, appr))
        threshold = 120000 if floor < 120000 else floor
        seen, flagged = set(), []
        for rid, amt, role, appr in recs:
            if rid in seen:
                return u.inv(tid, "bad_row")
            seen.add(rid)
            if role in ("director", "officer", "holder5") and amt > threshold and appr is False:
                flagged.append(rid)
        flagged.sort()
        return {"task_id": tid, "status": "valid", "threshold": threshold, "flagged": flagged, "count": len(flagged)}

    def fn_check_rsu(tid, d, u):
        fed, state, fica = u.int_in(d.get("fed_bp"), 0, 10000), u.int_in(d.get("state_bp"), 0, 10000), u.int_in(d.get("fica_bp"), 0, 10000)
        if fed is None or state is None or fica is None or fed + state + fica > 10000:
            return u.inv(tid, "bad_rate")
        raw_csv, recs = d.get("vest_csv"), []
        if raw_csv is not None:
            rows = u.parse_csv(raw_csv, ("id", "date", "units", "fmv", "delivered"))
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                vid, vdt, units = u.str_id(row[0], 40), u.parse_date(row[1]), u.csv_int(row[2], 1, 10 ** 9)
                fmv, deliv = u.csv_int(row[3], 1, 10 ** 12), u.csv_int(row[4], 0, 10 ** 9)
                if vid is None or vdt is None or units is None or fmv is None or deliv is None:
                    return u.inv(tid, "bad_vest")
                recs.append((vid, vdt, units, fmv, deliv))
        else:
            vests = d.get("vests")
            if type(vests) is not list or len(vests) > 50:
                return u.inv(tid, "bad_vest")
            for v in vests:
                if type(v) is not dict or tuple(sorted(v.keys())) != ("date", "delivered", "fmv", "id", "units"):
                    return u.inv(tid, "bad_vest")
                vid, vdt, units = u.str_id(v.get("id"), 40), u.parse_date(v.get("date")), u.int_in(v.get("units"), 1, 10 ** 9)
                fmv, deliv = u.int_in(v.get("fmv"), 1, 10 ** 12), u.int_in(v.get("delivered"), 0, 10 ** 9)
                if vid is None or vdt is None or units is None or fmv is None or deliv is None:
                    return u.inv(tid, "bad_vest")
                recs.append((vid, vdt, units, fmv, deliv))
        seen, events, total_gross, total_tax, total_with, total_net, reconciled = set(), [], 0, 0, 0, 0, True
        for vid, vdt, units, fmv, deliv in recs:
            if vid in seen:
                return u.inv(tid, "bad_vest")
            seen.add(vid)
            gross = units * fmv
            a, b, c = u.div_he(gross * fed, 10000), u.div_he(gross * state, 10000), u.div_he(gross * fica, 10000)
            tax = a + b + c
            with_sh = u.div_he(tax, fmv)
            net = units - with_sh
            ok = (deliv == net)
            reconciled = reconciled and ok
            events.append({"id": vid, "date": vdt.isoformat(), "gross_cents": gross, "fed_cents": a, "state_cents": b,
                           "fica_cents": c, "tax_cents": tax, "withheld_shares": with_sh, "net_delivered": net, "reconciled": ok})
            total_gross, total_tax, total_with, total_net = total_gross + gross, total_tax + tax, total_with + with_sh, total_net + net
        return {"task_id": tid, "status": "valid", "events": events,
                "totals": {"gross_cents": total_gross, "tax_cents": total_tax, "withheld_shares": total_with, "net_delivered": total_net},
                "reconciled": reconciled}

    def fn_check_rule26(tid, d, u):
        dt = u.parse_date(d.get("date"))
        if dt is None:
            return u.inv(tid, "bad_date")
        lists = {}
        for name in ("opinions", "facts", "exhibits"):
            raw = d.get(name)
            if type(raw) is not list or len(raw) > 50:
                return u.inv(tid, "bad_list")
            vals = []
            for item in raw:
                s = u.str_id(item, 200)
                if s is None:
                    return u.inv(tid, "bad_list")
                vals.append(s)
            lists[name] = vals
        years = {}
        for name in ("pubs", "trials"):
            raw = d.get(name)
            if type(raw) is not list or len(raw) > 50:
                return u.inv(tid, "bad_list")
            vals = []
            for item in raw:
                y = u.int_in(item, 1900, 2100)
                if y is None:
                    return u.inv(tid, "bad_list")
                vals.append(y)
            years[name] = vals
        rate = u.int_in(d.get("rate"), 1, 10 ** 9)
        if rate is None:
            return u.inv(tid, "bad_rate")
        y0 = dt.year
        pf, pt, tf, tt = y0 - 10, y0, y0 - 4, y0
        prongs = {"opinions": len(lists["opinions"]) >= 1, "facts": len(lists["facts"]) >= 1, "exhibits": len(lists["exhibits"]) >= 1,
                  "cv_10yr": len(years["pubs"]) >= 1 and all(pf <= y <= pt for y in years["pubs"]),
                  "trials_4yr": all(tf <= y <= tt for y in years["trials"]), "rate": True}
        missing = sorted(k for k, ok in prongs.items() if ok is False)
        return {"task_id": tid, "status": "valid", "prongs": prongs, "complete": len(missing) == 0, "missing_prongs": missing,
                "year_windows": {"pub_from": pf, "pub_to": pt, "trial_from": tf, "trial_to": tt}}

    CHECK_FNS = {"leg-residual-feedback-risk": fn_check_resid, "leg-rofr-cosale-notice-calc": fn_check_rofr,
                 "leg-rpt-audit-committee-log": fn_check_rpt, "leg-rsu-tax-netting-tieout": fn_check_rsu,
                 "leg-rule26-expert-disclosure": fn_check_rule26}
    return CHECK_FNS


def _init_b2():
    def fn_check_section(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        sections = d.get("sections")
        if sections is None:
            return u.need(tid, ["sections"])
        if not isinstance(sections, list) or len(sections) == 0:
            return u.inv(tid, "bad_sections")
        seen = set()
        last_num = {}
        last_let = {}
        skipped = 0
        ooo = 0
        dup = 0
        for raw in sections:
            if not isinstance(raw, str) or raw == "":
                return u.inv(tid, "bad_section_label")
            text = raw
            let = None
            if text.endswith(")"):
                pos = text.rfind("(")
                if pos <= 0 or len(text) - pos != 3:
                    return u.inv(tid, "bad_section_label")
                ch = text[pos + 1]
                if ch < "a" or ch > "z":
                    return u.inv(tid, "bad_section_label")
                let = ch
                text = text[:pos]
            nums = []
            for seg in text.split("."):
                if seg == "" or len(seg) > 9:
                    return u.inv(tid, "bad_section_label")
                for c in seg:
                    if c < "0" or c > "9":
                        return u.inv(tid, "bad_section_label")
                nums.append(int(seg))
            path = tuple(nums)
            key = (path, let)
            if key in seen:
                dup += 1
                continue
            seen.add(key)
            if let is None:
                parent = path[:-1]
                cur = path[-1]
                if parent in last_num:
                    prev = last_num[parent]
                    if cur < prev:
                        ooo += 1
                    elif cur > prev + 1:
                        skipped += cur - prev - 1
                elif cur > 1:
                    skipped += cur - 1
                last_num[parent] = cur
            else:
                code = ord(let) - 96
                if path in last_let:
                    prev = last_let[path]
                    if code < prev:
                        ooo += 1
                    elif code > prev + 1:
                        skipped += code - prev - 1
                elif code > 1:
                    skipped += code - 1
                last_let[path] = code
        return {"task_id": tid, "status": "valid", "count": len(sections),
                "skipped": skipped, "out_of_order": ooo, "duplicates": dup}

    def fn_check_settlement(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for f in ("installments", "gross_cents", "dismissal_days", "carveouts"):
            if d.get(f) is None:
                missing.append(f)
        if missing:
            return u.need(tid, sorted(missing))
        rows = d.get("installments")
        if not isinstance(rows, list) or len(rows) == 0:
            return u.inv(tid, "bad_installments")
        acc = 0
        for r in rows:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_installments")
            if u.parse_date(r.get("date")) is None:
                return u.inv(tid, "bad_installment_date")
            c = u.int_in(r.get("cents"), 1, 1000000000000000)
            if c is None:
                return u.inv(tid, "bad_installment_cents")
            acc += c
        g = u.int_in(d.get("gross_cents"), 0, 1000000000000000)
        if g is None:
            return u.inv(tid, "bad_gross_cents")
        days = u.int_in(d.get("dismissal_days"), 1, 365)
        if days is None:
            return u.inv(tid, "bad_dismissal_days")
        carves = d.get("carveouts")
        if not isinstance(carves, list) or len(carves) == 0:
            return u.inv(tid, "bad_carveouts")
        for c in carves:
            if u.str_id(c, 80) is None:
                return u.inv(tid, "bad_carveouts")
        if acc != g:
            return u.inv(tid, "sum_mismatch")
        return {"task_id": tid, "status": "valid", "installment_count": len(rows),
                "total_cents": acc, "gross_cents": g, "dismissal_days": days,
                "carveout_count": len(carves)}

    def fn_check_side(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for f in ("parent_sections", "side_letters"):
            if d.get(f) is None:
                missing.append(f)
        if missing:
            return u.need(tid, sorted(missing))
        parents = d.get("parent_sections")
        if not isinstance(parents, list) or len(parents) == 0:
            return u.inv(tid, "bad_parent_sections")
        pset = set()
        for p in parents:
            val = u.str_id(p, 80)
            if val is None:
                return u.inv(tid, "bad_parent_sections")
            pset.add(val)
        sides = d.get("side_letters")
        if not isinstance(sides, list) or len(sides) == 0:
            return u.inv(tid, "bad_side_letters")
        exp_count = 0
        nontrans = 0
        for s in sides:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_side_letter")
            sec = u.str_id(s.get("section"), 80)
            if sec is None:
                return u.inv(tid, "bad_side_letter")
            if sec not in pset:
                return u.inv(tid, "unknown_section")
            exp = s.get("expires")
            if not isinstance(exp, str):
                return u.inv(tid, "bad_expiry")
            if len(exp) > 0:
                if u.parse_date(exp) is None:
                    return u.inv(tid, "bad_expiry")
                exp_count += 1
            tr = s.get("transferable")
            if type(tr) is not bool:
                return u.inv(tid, "bad_transferable")
            if tr is False:
                nontrans += 1
        return {"task_id": tid, "status": "valid", "mapped_count": len(sides),
                "expiring_count": exp_count, "non_transferable_count": nontrans}

    def fn_check_signal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        cits = d.get("citations")
        if cits is None:
            return u.need(tid, ["citations"])
        if not isinstance(cits, list) or len(cits) == 0:
            return u.inv(tid, "bad_citations")
        smap = {"See": 1, "See also": 2, "Cf.": 3, "But see": 4}
        cmap = {"SCOTUS": 4, "Circuit": 3, "District": 2, "State": 1}
        ps = None
        pc = None
        for c in cits:
            if not isinstance(c, dict):
                return u.inv(tid, "bad_citation")
            sig = c.get("signal")
            if not isinstance(sig, str) or sig not in smap:
                return u.inv(tid, "unknown_signal")
            crt = c.get("court")
            if not isinstance(crt, str) or crt not in cmap:
                return u.inv(tid, "unknown_court")
            sr = smap[sig]
            cr = cmap[crt]
            if ps is not None and sr < ps:
                return u.inv(tid, "signal_order")
            if pc is not None and cr > pc:
                return u.inv(tid, "court_order")
            ps = sr
            pc = cr
        return {"task_id": tid, "status": "valid", "count": len(cits),
                "signal_ok": True, "court_ok": True}

    def fn_check_signatory(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for f in ("tcv_cents", "signer_title", "term_years"):
            if d.get(f) is None:
                missing.append(f)
        csv_v = d.get("doa_csv")
        mat_v = d.get("doa_matrix")
        if csv_v is None and mat_v is None:
            missing.append("doa_csv")
            missing.append("doa_matrix")
        if missing:
            return u.need(tid, sorted(missing))
        tcv = u.int_in(d.get("tcv_cents"), 0, 1000000000000000)
        if tcv is None:
            return u.inv(tid, "bad_tcv")
        term = u.int_in(d.get("term_years"), 1, 100)
        if term is None:
            return u.inv(tid, "bad_term_years")
        signer = u.str_id(d.get("signer_title"), 80)
        if signer is None:
            return u.inv(tid, "bad_signer_title")
        header = ("title", "limit_cents", "max_years", "multi_year_ok")
        rows = []
        if csv_v is not None:
            if not isinstance(csv_v, str):
                return u.inv(tid, "bad_doa_csv")
            parsed = u.parse_csv(csv_v, header, max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_doa_csv")
            body = parsed
            if body and isinstance(body[0], (list, tuple)) and [str(x) for x in body[0]] == list(header):
                body = body[1:]
            if not body:
                return u.inv(tid, "empty_doa")
            for row in body:
                if not isinstance(row, (list, tuple)) or len(row) != 4:
                    return u.inv(tid, "bad_doa_row")
                t = u.str_id(row[0], 80)
                lim = u.csv_int(row[1], 0, 1000000000000000)
                my = u.csv_int(row[2], 0, 100)
                multi = u.csv_bool(row[3])
                if t is None or lim is None or my is None or multi is None:
                    return u.inv(tid, "bad_doa_row")
                rows.append((t, lim, my, multi))
        else:
            if not isinstance(mat_v, list):
                return u.inv(tid, "bad_doa_matrix")
            if not mat_v:
                return u.inv(tid, "empty_doa")
            for it in mat_v:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_doa_row")
                t = u.str_id(it.get("title"), 80)
                lim = u.int_in(it.get("limit_cents"), 0, 1000000000000000)
                my = u.int_in(it.get("max_years"), 0, 100)
                multi = it.get("multi_year_ok")
                if type(multi) is not bool:
                    multi = None
                if t is None or lim is None or my is None or multi is None:
                    return u.inv(tid, "bad_doa_row")
                rows.append((t, lim, my, multi))
        found = None
        for r in rows:
            if r[0] == signer:
                found = r
                break
        if found is None:
            return u.inv(tid, "signer_title_not_found")
        lim = found[1]
        my = found[2]
        multi = found[3]
        tcv_ok = tcv <= lim
        term_ok = term <= my and (term <= 1 or multi is True)
        return {"task_id": tid, "status": "valid", "authorized": tcv_ok and term_ok,
                "signer_found": True, "tcv_ok": tcv_ok, "term_ok": term_ok,
                "limit_cents": lim, "max_years": my}

    CHECK_FNS = {
        "leg-section-numbering-sequence": fn_check_section,
        "leg-settlement-agreement-terms": fn_check_settlement,
        "leg-side-letter-override-map": fn_check_side,
        "leg-signal-weight-order-lint": fn_check_signal,
        "leg-signatory-authority-check": fn_check_signatory,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_url(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("clause", "notice_days", "min_notice_days") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        t = d.get("clause")
        if not isinstance(t, str) or not t.strip() or len(t) > 4000:
            return u.inv(tid, "bad_text")
        a = d.get("notice_days")
        b = d.get("min_notice_days")
        if type(a) is not int or type(b) is not int:
            return u.inv(tid, "bad_notice")
        n = u.int_in(a, 0, 3650)
        m = u.int_in(b, 0, 3650)
        if n is None or m is None:
            return u.inv(tid, "bad_notice")
        urls = [z.rstrip(".,;:!?)]}") for z in re.findall(r"https?://[^\s\"'<>]+", t)]
        cats = set()
        for w in urls:
            l = w.lower()
            if "aup" in l or "acceptable-use" in l or "acceptable_use" in l:
                cats.add("aup")
            if "privacy" in l:
                cats.add("privacy")
            if "sla" in l or "service-level" in l or "service_level" in l:
                cats.add("sla")
            if "dpa" in l or "data-processing" in l or "data_processing" in l:
                cats.add("dpa")
        low = t.lower()
        uni = any(k in low for k in ("may modify", "may change", "may update", "at any time", "sole discretion", "unilateral", "without notice"))
        ok = n >= m
        risk = "high" if uni and not ok else ("medium" if uni or not ok else "low")
        return {"task_id": tid, "status": "valid", "policies": sorted(cats), "url_count": len(urls),
                "unilateral_modification": uni, "notice_ok": ok, "risk": risk}

    def fn_check_uwc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("dirs", "sigs", "eff", "res", "req") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        dr = d.get("dirs")
        if not isinstance(dr, list) or len(dr) == 0:
            return u.inv(tid, "bad_dirs")
        directors = []
        for v in dr:
            if not isinstance(v, str):
                return u.inv(tid, "bad_dirs")
            w = u.str_id(v, 80)
            if w is None:
                return u.inv(tid, "bad_dirs")
            directors.append(w)
        if len(directors) != len(set(directors)):
            return u.inv(tid, "bad_dirs")
        sr = d.get("sigs")
        if not isinstance(sr, list) or len(sr) == 0:
            return u.inv(tid, "bad_sigs")
        signers, sigdates = [], []
        for it in sr:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_sigs")
            a, b = it.get("n"), it.get("d")
            if not isinstance(a, str) or not isinstance(b, str):
                return u.inv(tid, "bad_sigs")
            wa, db = u.str_id(a, 80), u.parse_date(b)
            if wa is None or db is None:
                return u.inv(tid, "bad_sigs")
            signers.append(wa)
            sigdates.append(db)
        ev = d.get("eff")
        if not isinstance(ev, str):
            return u.inv(tid, "bad_eff")
        eff = u.parse_date(ev)
        if eff is None:
            return u.inv(tid, "bad_eff")
        rr, qr = d.get("res"), d.get("req")
        if not isinstance(rr, list) or len(rr) == 0 or not isinstance(qr, list) or len(qr) == 0:
            return u.inv(tid, "bad_res")
        resolutions, required = [], []
        for v in rr:
            if not isinstance(v, str):
                return u.inv(tid, "bad_res")
            w = u.str_id(v, 80)
            if w is None:
                return u.inv(tid, "bad_res")
            resolutions.append(w)
        for v in qr:
            if not isinstance(v, str):
                return u.inv(tid, "bad_res")
            w = u.str_id(v, 80)
            if w is None:
                return u.inv(tid, "bad_res")
            required.append(w)
        signed_ok = len(signers) == len(directors) and set(signers) == set(directors)
        date_ok = eff == max(sigdates)
        ids_ok = len(resolutions) == len(set(resolutions)) and set(required) <= set(resolutions)
        return {"task_id": tid, "status": "valid", "all_signed": signed_ok, "effective_date_ok": date_ok,
                "resolutions_ok": ids_ok, "director_count": len(directors), "signature_count": len(signers),
                "audit": "pass" if signed_ok and date_ok and ids_ok else "fail"}

    def fn_check_vendor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("pii", "prod", "spend", "fourth", "crit") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        pv = d.get("pii")
        if type(pv) is not int:
            return u.inv(tid, "bad_pii")
        pii = u.int_in(pv, 0, 1000000000)
        if pii is None:
            return u.inv(tid, "bad_pii")
        prod = d.get("prod")
        if type(prod) is not bool:
            return u.inv(tid, "bad_bool")
        sv = d.get("spend")
        if type(sv) is not int:
            return u.inv(tid, "bad_spend")
        spend = u.int_in(sv, 0, 1000000000000)
        if spend is None:
            return u.inv(tid, "bad_spend")
        fourth = d.get("fourth")
        if type(fourth) is not bool:
            return u.inv(tid, "bad_bool")
        crit = d.get("crit")
        if not isinstance(crit, str) or crit not in ("low", "medium", "high"):
            return u.inv(tid, "bad_crit")
        parts = [
            4 if pii >= 1000000 else (2 if pii >= 10000 else (1 if pii > 0 else 0)),
            3 if prod else 0,
            3 if spend >= 500000 else (2 if spend >= 100000 else (1 if spend >= 25000 else 0)),
            2 if fourth else 0,
            2 if crit == "high" else (1 if crit == "medium" else 0),
        ]
        score = sum(parts)
        if score >= 10:
            tier, review = 1, 90
        elif score >= 6:
            tier, review = 2, 180
        elif score >= 3:
            tier, review = 3, 365
        else:
            tier, review = 4, 730
        return {"task_id": tid, "status": "valid", "score": score, "tier": tier, "review_days": review}

    def fn_check_verdict(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("qs", "rules", "start") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        qr = d.get("qs")
        if not isinstance(qr, list) or len(qr) == 0 or len(qr) > 50:
            return u.inv(tid, "bad_qs")
        qs = []
        for v in qr:
            if not isinstance(v, str):
                return u.inv(tid, "bad_qs")
            w = u.str_id(v, 80)
            if w is None:
                return u.inv(tid, "bad_qs")
            qs.append(w)
        if len(qs) != len(set(qs)):
            return u.inv(tid, "bad_qs")
        qset = set(qs)
        sv = d.get("start")
        if not isinstance(sv, str):
            return u.inv(tid, "bad_start")
        start = u.str_id(sv, 80)
        if start is None or start not in qset:
            return u.inv(tid, "bad_start")
        rr = d.get("rules")
        if not isinstance(rr, list) or len(rr) > 100:
            return u.inv(tid, "bad_rules")
        adj = {q: [] for q in qs}
        used = set()
        for it in rr:
            if not isinstance(it, dict) or not all(k in it for k in ("from", "yes", "no")):
                return u.inv(tid, "bad_rules")
            fv = it.get("from")
            if not isinstance(fv, str):
                return u.inv(tid, "bad_rules")
            sf = u.str_id(fv, 80)
            if sf is None or sf not in qset or sf in used:
                return u.inv(tid, "bad_rules")
            used.add(sf)
            for k in ("yes", "no"):
                tv = it.get(k)
                if tv is None:
                    continue
                if not isinstance(tv, str):
                    return u.inv(tid, "bad_rules")
                st = u.str_id(tv, 80)
                if st is None or st not in qset:
                    return u.inv(tid, "bad_rules")
                adj[sf].append(st)
        reached = {start}
        todo = [start]
        while todo:
            cur = todo.pop()
            for nxt in adj.get(cur, []):
                if nxt not in reached:
                    reached.add(nxt)
                    todo.append(nxt)
        rc = len(reached)
        uc = len(qs) - rc
        de = sum(1 for q in qs if len(adj.get(q, [])) == 0)
        color = {q: 0 for q in qs}
        cycle = False
        for root in qs:
            if color[root] != 0:
                continue
            stack = [(root, 0)]
            color[root] = 1
            while stack and not cycle:
                node, idx = stack[-1]
                edges = adj.get(node, [])
                if idx < len(edges):
                    stack[-1] = (node, idx + 1)
                    nxt = edges[idx]
                    if color[nxt] == 0:
                        color[nxt] = 1
                        stack.append((nxt, 0))
                    elif color[nxt] == 1:
                        cycle = True
                else:
                    color[node] = 2
                    stack.pop()
            if cycle:
                break
        acyclic = not cycle
        return {"task_id": tid, "status": "valid", "acyclic": acyclic, "has_cycle": cycle,
                "dead_end_count": de, "unreachable_count": uc, "all_reachable": uc == 0, "reachable_count": rc}

    def fn_check_vote(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("pref_yes", "pref_total", "pref_pct", "common_yes", "common_total", "common_pct", "board_ok") if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in ("pref_yes", "pref_total", "pref_pct", "common_yes", "common_total", "common_pct"):
            v = d.get(k)
            if type(v) is not int:
                return u.inv(tid, "bad_int")
            iv = u.int_in(v, 0, 100 if k.endswith("_pct") else 1000000000)
            if iv is None:
                return u.inv(tid, "bad_int")
            vals[k] = iv
        board = d.get("board_ok")
        if type(board) is not bool:
            return u.inv(tid, "bad_bool")
        if vals["pref_total"] <= 0 or vals["common_total"] <= 0:
            return u.inv(tid, "bad_totals")
        if vals["pref_yes"] > vals["pref_total"] or vals["common_yes"] > vals["common_total"]:
            return u.inv(tid, "bad_totals")
        p = vals["pref_yes"] * 100 >= vals["pref_total"] * vals["pref_pct"]
        c = vals["common_yes"] * 100 >= vals["common_total"] * vals["common_pct"]
        return {"task_id": tid, "status": "valid", "preferred_ok": p, "common_ok": c,
                "board_ok": board, "drag_along_ok": p and c and board}

    CHECK_FNS = {
        "leg-url-terms-unilateral-flag": fn_check_url,
        "leg-uwc-board-all-sigs-audit": fn_check_uwc,
        "leg-vendor-risk-tier-calc": fn_check_vendor,
        "leg-verdict-form-skip-graph": fn_check_verdict,
        "leg-voting-dragalong-threshold": fn_check_vote,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Contract billing text + treasury policy to Net-days & late-fee audit JSON": "leg-payment-terms-deviation",
  "Draft privilege log CSV to attorney/domain & non-waiving description lint": "leg-priv-log-waiver-linter",
  "Engineering product RFC Markdown to Privacy-by-Design gate checklist JSON": "leg-privacy-by-design-rfc-gate",
  "Published Privacy Policy text + app SDK inventory to category-gap JSON": "leg-privacy-policy-sdk-gap",
  "Estate asset inventory, receipts & disbursements CSV to fiduciary tie-out": "leg-probate-estate-accounting",
  "Mutual NDA/eval text to unaided-memory residuals & feedback IP risk JSON": "leg-residual-feedback-risk",
  "Secondary share transfer notice + IRA/ROFR text to investor window .ics": "leg-rofr-cosale-notice-calc",
  "Related-party vendor/exec payment CSV vs Audit Committee minutes to gap": "leg-rpt-audit-committee-log",
  "RSU/PSU vest event CSV + tax withholding rates to share-netting ledger": "leg-rsu-tax-netting-tieout",
  "Expert witness report packet to FRCP 26(a)(2)(B) 6-prong audit JSON": "leg-rule26-expert-disclosure",
  "Numbered contract outline text to skipped/duplicate section lint JSON": "leg-section-numbering-sequence",
  "Litigation settlement draft to payment schedule, dismissal & confidentiality": "leg-settlement-agreement-terms",
  "Parent agreement + side letters to section-level concession map JSON": "leg-side-letter-override-map",
  "String citation footnotes to Bluebook R1.2 signal & R1.4 court order": "leg-signal-weight-order-lint",
  "Contract TCV + signer title + DoA matrix CSV to authority pass/fail JSON": "leg-signatory-authority-check",
  "SaaS agreement hyperlink clauses to mutable URL & notice-period risk JSON": "leg-url-terms-unilateral-flag",
  "Unanimous Written Consent PDF text + active director list to sig audit": "leg-uwc-board-all-sigs-audit",
  "Contract data-scope & criticality flags to Tier 1-4 vendor risk score": "leg-vendor-risk-tier-calc",
  "Special verdict form questions & routing rules to DAG reachability audit": "leg-verdict-form-skip-graph",
  "Voting Agreement investor/founder holdings + M&A vote to drag-along QA": "leg-voting-dragalong-threshold"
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
            one_hint = " The memo has ONE bullet: fields must contain ONLY that one key and must NOT add keys parsed from colons/prose inside its value." if isinstance(raw_pay, dict) and len(raw_pay) == 1 else ""
            keys_hint = " Memo bullet keys: " + ", ".join(sorted(raw_pay.keys())) + "." if isinstance(raw_pay, dict) and raw_pay else ""
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint}{one_hint}{keys_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict) and raw_pay:
            hints.append("Use ONLY the memo bullet keys verbatim: " + ", ".join(sorted(raw_pay.keys())) + ".")
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            has_date_str = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if len(_sv) == 10 and _sv[4] == "-" and _sv[7] == "-" and _digits(_sv[:4]) and _digits(_sv[5:7]) and _digits(_sv[8:10]):
                        has_date_str = True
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
            if has_date_str:
                hints.append("Keep unquoted date values (YYYY-MM-DD) as ONE JSON string under the SAME bullet key; do NOT parse the year as an integer or add a separate date key.")
            _int_keys = sorted(_k for _k, _v in raw_pay.items() if type(_v) is int)
            if _int_keys:
                hints.append("Output unquoted integer bullet values as bare JSON numbers (no quotes): " + ", ".join(_int_keys) + ".")
            _bool_keys = sorted(_k for _k, _v in raw_pay.items() if type(_v) is bool)
            if _bool_keys:
                hints.append("Output unquoted true/false bullets as JSON booleans (no quotes): " + ", ".join(_bool_keys) + ".")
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
