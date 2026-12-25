#!/usr/bin/env python3
"""Deterministic renderer for leg-payment-terms-deviation."""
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
    def fn_render_payment_terms(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        keys = ("net_days", "dispute_window_days", "late_fee_monthly_bps", "statutory_cap_bps", "policy_floor_days")
        miss = [k for k in keys if k not in d]
        if miss: return u.need(tid, miss)
        net = u.int_in(d.get("net_days"), 1, 365)
        disp = u.int_in(d.get("dispute_window_days"), 0, 180)
        fee = u.int_in(d.get("late_fee_monthly_bps"), 0, 10000)
        cap = u.int_in(d.get("statutory_cap_bps"), 0, 10000)
        floor = u.int_in(d.get("policy_floor_days"), 0, 365)
        if None in (net, disp, fee, cap, floor): return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "net_days": net, "dispute_window_days": disp, "late_fee_monthly_bps": fee, "statutory_cap_bps": cap, "policy_floor_breach": net < floor, "within_cap": fee <= cap, "deviation": "below_policy_floor" if net < floor else "none", "fee_flag": "above_statutory_cap" if fee > cap else "ok"}

    def fn_render_priv_log(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = []
        if "counsel_domains" not in d: miss.append("counsel_domains")
        if "rows" not in d and "priv_log_csv" not in d: miss.extend(["rows", "priv_log_csv"])
        if miss: return u.need(tid, miss)
        cd = d.get("counsel_domains")
        if not isinstance(cd, list) or not cd or len(cd) > 20: return u.inv(tid, "bad_input")
        doms = set()
        for x in cd:
            if not isinstance(x, str): return u.inv(tid, "bad_input")
            s = x.strip().lower()
            if not s or len(s) > 80 or " " in s: return u.inv(tid, "bad_input")
            doms.add(s)
        header = ("author", "recipient", "privilege_type", "pages", "withheld", "description")
        if "priv_log_csv" in d:
            raw = d.get("priv_log_csv")
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(rows, list) or not rows: return u.inv(tid, "bad_csv")
            for r in rows:
                if not isinstance(r, list) or len(r) != 6: return u.inv(tid, "bad_csv")
        else:
            src = d.get("rows")
            if not isinstance(src, list) or len(src) > 50: return u.inv(tid, "bad_input")
            rows = []
            for it in src:
                if not isinstance(it, dict): return u.inv(tid, "bad_input")
                a, b, p, ds = it.get("author"), it.get("recipient"), it.get("privilege_type"), it.get("description")
                pg, wh = it.get("pages"), it.get("withheld")
                if not all(isinstance(z, str) for z in (a, b, p, ds)): return u.inv(tid, "bad_input")
                if not isinstance(pg, int) or isinstance(pg, bool) or not isinstance(wh, bool): return u.inv(tid, "bad_input")
                rows.append([a, b, p, str(pg), "true" if wh else "false", ds])
        dm = ee = di = cnt = 0
        ok_enum = {"attorney_client", "work_product", "attorney_work_product"}
        boiler = {"privileged", "privileged and confidential", "privileged & confidential", "attorney client communication", "attorney-client communication"}
        for r in rows:
            cnt += 1
            a, b, p, pgc, whc, ds = r
            pg = u.csv_int(str(pgc), 1, 5000)
            wh = u.csv_bool(str(whc))
            if pg is None or wh is None: return u.inv(tid, "bad_input")
            if not all(isinstance(z, str) for z in (a, b, p, ds)): return u.inv(tid, "bad_input")
            if p.strip().lower() not in ok_enum: ee += 1
            aa, bb = a.strip().lower(), b.strip().lower()
            ad = aa.split("@", 1)[1] if "@" in aa else ""
            bd = bb.split("@", 1)[1] if "@" in bb else ""
            if ad not in doms or bd not in doms: dm += 1
            low = ds.strip().lower()
            if len(low) < 12 or low in boiler: di += 1
        return {"task_id": tid, "status": "valid", "row_count": cnt, "domain_mismatches": dm, "enum_errors": ee, "description_issues": di, "pass": dm == 0 and ee == 0 and di == 0}

    def fn_render_privacy_rfc(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [k for k in ("rfc_md", "retention_ttl_days") if k not in d]
        if miss: return u.need(tid, miss)
        md = d.get("rfc_md")
        ttl = u.int_in(d.get("retention_ttl_days"), 1, 3650)
        if not isinstance(md, str) or not md or len(md) > 20000 or ttl is None: return u.inv(tid, "bad_input")
        s = md.lower()
        df = ("data field" in s) or ("data-field" in s) or ("data_fields" in s)
        lb = ("lawful basis" in s) or ("lawful_basis" in s)
        mn = "minimiz" in s
        en = "encrypt" in s
        rt = ("retention" in s) and ttl > 0
        ds = ("dsar" in s) or ("data subject" in s and "delet" in s)
        return {"task_id": tid, "status": "valid", "data_fields": df, "lawful_basis": lb, "minimization": mn, "encryption": en, "retention_ttl": rt, "dsar_hook": ds, "gate_passed": df and lb and mn and en and rt and ds}

    def fn_render_sdk_gap(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = [k for k in ("policy_text", "sdk_categories") if k not in d]
        if miss: return u.need(tid, miss)
        text = d.get("policy_text")
        cats = d.get("sdk_categories")
        if not isinstance(text, str) or not text or len(text) > 20000: return u.inv(tid, "bad_input")
        if not isinstance(cats, list) or not cats or len(cats) > 20: return u.inv(tid, "bad_input")
        allowed = {"location", "idfa", "contacts", "crash"}
        for c in cats:
            if not isinstance(c, str) or c.strip().lower() not in allowed: return u.inv(tid, "bad_input")
        uniq = set(c.strip().lower() for c in cats)
        low = text.lower()
        disclosed = sum(1 for c in uniq if c in low)
        gaps = len(uniq) - disclosed
        purpose = ("share" in low) or ("disclos" in low) or ("third party" in low) or ("third-part" in low)
        return {"task_id": tid, "status": "valid", "sdk_count": len(uniq), "disclosed_count": disclosed, "gap_count": gaps, "gap_detected": gaps > 0, "purpose_disclosed": purpose, "compliant": gaps == 0 and purpose}

    def fn_render_estate_acct(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = []
        for k in ("beginning_inventory_cents", "ending_balance_cents"):
            if k not in d: miss.append(k)
        if "entries" not in d and "ledger_csv" not in d: miss.extend(["entries", "ledger_csv"])
        if miss: return u.need(tid, miss)
        begin = u.int_in(d.get("beginning_inventory_cents"), 0, 1000000000000)
        end = u.int_in(d.get("ending_balance_cents"), 0, 1000000000000)
        if begin is None or end is None: return u.inv(tid, "bad_input")
        header = ("kind", "amount_cents", "posted")
        if "ledger_csv" in d:
            raw = d.get("ledger_csv")
            if not isinstance(raw, str): return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(rows, list): return u.inv(tid, "bad_csv")
            for r in rows:
                if not isinstance(r, list) or len(r) != 3: return u.inv(tid, "bad_csv")
        else:
            src = d.get("entries")
            if not isinstance(src, list) or len(src) > 50: return u.inv(tid, "bad_input")
            rows = []
            for it in src:
                if not isinstance(it, dict): return u.inv(tid, "bad_input")
                kind, amt, posted = it.get("kind"), it.get("amount_cents"), it.get("posted")
                if not isinstance(kind, str): return u.inv(tid, "bad_input")
                if not isinstance(amt, int) or isinstance(amt, bool): return u.inv(tid, "bad_input")
                if not isinstance(posted, bool): return u.inv(tid, "bad_input")
                rows.append([kind, str(amt), "true" if posted else "false"])
        cnt = income = gains = disb = dist = losses = 0
        kinds = {"income", "gain", "disbursement", "distribution", "loss"}
        for r in rows:
            kindc, amtc, postc = r
            if not isinstance(kindc, str): return u.inv(tid, "bad_input")
            kind = kindc.strip().lower()
            if kind not in kinds: return u.inv(tid, "bad_input")
            amt = u.csv_int(str(amtc), 0, 1000000000000)
            posted = u.csv_bool(str(postc))
            if amt is None or posted is None or not posted: return u.inv(tid, "bad_input")
            cnt += 1
            if kind == "income": income += amt
            elif kind == "gain": gains += amt
            elif kind == "disbursement": disb += amt
            elif kind == "distribution": dist += amt
            else: losses += amt
        expected = begin + income + gains - disb - dist - losses
        diff = end - expected
        return {"task_id": tid, "status": "valid", "entry_count": cnt, "beginning_inventory_cents": begin, "income_cents": income, "gains_cents": gains, "disbursements_cents": disb, "distributions_cents": dist, "losses_cents": losses, "expected_ending_cents": expected, "ending_balance_cents": end, "difference_cents": diff, "balanced": diff == 0}

    RENDER_FNS = {
        "leg-payment-terms-deviation": fn_render_payment_terms,
        "leg-priv-log-waiver-linter": fn_render_priv_log,
        "leg-privacy-by-design-rfc-gate": fn_render_privacy_rfc,
        "leg-privacy-policy-sdk-gap": fn_render_sdk_gap,
        "leg-probate-estate-accounting": fn_render_estate_acct,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_resid(tid, d, u):
        text = d.get("text")
        if type(text) is not str or not text or len(text) > 20000:
            return u.inv(tid, "bad_text")
        low, flags, pairs = text.lower(), [], []
        for ph in ("unaided memory", "unaided-memory", "residuals"):
            i = low.find(ph)
            if i >= 0:
                flags.append("unaided_memory_residual")
                pairs.append((i, text[i:i + len(ph)]))
                break
        i = low.find("trade secret")
        if i >= 0:
            pairs.append((i, text[i:i + 12]))
            carve = any(k in low for k in ("exclude", "carve-out", "carve out", "does not apply", "carveout"))
            if not carve:
                flags.append("trade_secret_exclusion_gap")
        i = low.find("feedback")
        if i >= 0:
            if any(k in low for k in ("irrevocable", "perpetual", "assign", "royalty-free", "royalty free")):
                flags.append("broad_feedback_ip_assignment")
                pairs.append((i, text[i:i + 8]))
            j = low.find("irrevocable")
            if j >= 0:
                pairs.append((j, text[j:j + 11]))
        flags = sorted(set(flags))
        pairs.sort(key=lambda p: (p[0], p[1]))
        quotes = []
        for _, q in pairs:
            if q not in quotes:
                quotes.append(q)
        n = len(flags)
        level = "high" if n >= 3 else ("medium" if n >= 1 else "low")
        return {"task_id": tid, "status": "valid", "risk_flags": flags, "quotes": quotes, "risk_level": level}

    def fn_render_rofr(tid, d, u):
        from datetime import date
        dt = u.parse_date(d.get("date"))
        if dt is None:
            return u.inv(tid, "bad_date")
        p_days = u.int_in(d.get("p_days"), 1, 365)
        if p_days is None:
            return u.inv(tid, "bad_period")
        s_days = u.int_in(d.get("s_days"), 1, 365)
        if s_days is None:
            return u.inv(tid, "bad_period")
        sale = u.int_in(d.get("sale"), 1, 10 ** 12)
        if sale is None:
            return u.inv(tid, "bad_shares")
        holders = d.get("holders")
        if type(holders) is not list or not (1 <= len(holders) <= 50):
            return u.inv(tid, "bad_holders")
        items, seen, total = [], set(), 0
        for h in holders:
            if type(h) is not dict or set(h.keys()) != {"id", "shares"}:
                return u.inv(tid, "bad_holders")
            hid, sh = u.str_id(h.get("id"), 40), u.int_in(h.get("shares"), 1, 10 ** 15)
            if hid is None or sh is None or hid in seen:
                return u.inv(tid, "bad_holders")
            seen.add(hid)
            items.append((hid, sh))
            total += sh
        if sale > total:
            return u.inv(tid, "bad_shares")
        p_end = date.fromordinal(dt.toordinal() + p_days)
        s_start = date.fromordinal(p_end.toordinal() + 1)
        s_end = date.fromordinal(s_start.toordinal() + s_days - 1)
        allots = [{"holder": hid, "shares": u.div_he(sale * sh, total)} for hid, sh in sorted(items, key=lambda x: x[0])]
        dtend = date.fromordinal(s_end.toordinal() + 1).strftime("%Y%m%d")
        ics = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nSUMMARY:Secondary ROFR Window\r\n"
               "DTSTART;VALUE=DATE:" + s_start.strftime("%Y%m%d") + "\r\nDTEND;VALUE=DATE:" + dtend
               + "\r\nEND:VEVENT\r\nEND:VCALENDAR")
        return {"task_id": tid, "status": "valid", "primary_start": dt.isoformat(), "primary_end": p_end.isoformat(),
                "secondary_start": s_start.isoformat(), "secondary_end": s_end.isoformat(), "allotments": allots, "ics": ics}

    def fn_render_rpt(tid, d, u):
        floor = u.int_in(d.get("floor"), 0, 10 ** 9)
        if floor is None:
            return u.inv(tid, "bad_floor")
        roles, raw_csv, recs = ("director", "officer", "holder5", "vendor"), d.get("pay_csv"), []
        if raw_csv is not None:
            rows = u.parse_csv(raw_csv, ("id", "amt", "role", "approved"))
            if rows is None:
                return u.inv(tid, "bad_csv")
            for row in rows:
                rid, amt, role, appr = u.str_id(row[0], 40), u.csv_int(row[1], 0, 10 ** 12), row[2], u.csv_bool(row[3])
                if rid is None or amt is None or role not in roles or appr is None:
                    return u.inv(tid, "bad_row")
                recs.append((rid, amt, role, appr))
        else:
            txns = d.get("txns")
            if type(txns) is not list or len(txns) > 50:
                return u.inv(tid, "bad_txns")
            for t in txns:
                if type(t) is not dict or set(t.keys()) != {"id", "amt", "role", "approved"}:
                    return u.inv(tid, "bad_txns")
                rid, amt, role, appr = u.str_id(t.get("id"), 40), u.int_in(t.get("amt"), 0, 10 ** 12), t.get("role"), t.get("approved")
                if rid is None or amt is None or type(role) is not str or role not in roles or type(appr) is not bool:
                    return u.inv(tid, "bad_txns")
                recs.append((rid, amt, role, appr))
        seen, flagged, threshold = set(), [], 120000 if floor < 120000 else floor
        for rid, amt, role, appr in recs:
            if rid in seen:
                return u.inv(tid, "bad_row")
            seen.add(rid)
            if amt > threshold and role in ("director", "officer", "holder5") and not appr:
                flagged.append(rid)
        flagged.sort()
        return {"task_id": tid, "status": "valid", "threshold": threshold, "flagged": flagged, "count": len(flagged)}

    def fn_render_rsu(tid, d, u):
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
                if type(v) is not dict or set(v.keys()) != {"id", "date", "units", "fmv", "delivered"}:
                    return u.inv(tid, "bad_vest")
                vid, vdt, units = u.str_id(v.get("id"), 40), u.parse_date(v.get("date")), u.int_in(v.get("units"), 1, 10 ** 9)
                fmv, deliv = u.int_in(v.get("fmv"), 1, 10 ** 12), u.int_in(v.get("delivered"), 0, 10 ** 9)
                if vid is None or vdt is None or units is None or fmv is None or deliv is None:
                    return u.inv(tid, "bad_vest")
                recs.append((vid, vdt, units, fmv, deliv))
        seen, events, tg, tt, tw, tn, all_rec = set(), [], 0, 0, 0, 0, True
        for vid, vdt, units, fmv, deliv in recs:
            if vid in seen:
                return u.inv(tid, "bad_vest")
            seen.add(vid)
            gross = units * fmv
            a, b, c = u.div_he(gross * fed, 10000), u.div_he(gross * state, 10000), u.div_he(gross * fica, 10000)
            tax = a + b + c
            withheld = u.div_he(tax, fmv)
            net_sh, rec = units - withheld, None
            rec = (net_sh == deliv)
            all_rec = all_rec and rec
            events.append({"id": vid, "date": vdt.isoformat(), "gross_cents": gross, "fed_cents": a, "state_cents": b,
                           "fica_cents": c, "tax_cents": tax, "withheld_shares": withheld, "net_delivered": net_sh, "reconciled": rec})
            tg, tt, tw, tn = tg + gross, tt + tax, tw + withheld, tn + net_sh
        return {"task_id": tid, "status": "valid", "events": events,
                "totals": {"gross_cents": tg, "tax_cents": tt, "withheld_shares": tw, "net_delivered": tn}, "reconciled": all_rec}

    def fn_render_rule26(tid, d, u):
        dt = u.parse_date(d.get("date"))
        if dt is None:
            return u.inv(tid, "bad_date")
        lists = {}
        for name in ("opinions", "facts", "exhibits"):
            raw = d.get(name)
            if type(raw) is not list or len(raw) > 50:
                return u.inv(tid, "bad_list")
            vals = []
            for x in raw:
                s = u.str_id(x, 200)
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
            for x in raw:
                y = u.int_in(x, 1900, 2100)
                if y is None:
                    return u.inv(tid, "bad_list")
                vals.append(y)
            years[name] = vals
        rate = u.int_in(d.get("rate"), 1, 10 ** 9)
        if rate is None:
            return u.inv(tid, "bad_rate")
        yr = dt.year
        pub_from, pub_to, trial_from, trial_to = yr - 10, yr, yr - 4, yr
        prongs = {"opinions": len(lists["opinions"]) > 0, "facts": len(lists["facts"]) > 0, "exhibits": len(lists["exhibits"]) > 0,
                  "cv_10yr": len(years["pubs"]) > 0 and all(pub_from <= y <= pub_to for y in years["pubs"]),
                  "trials_4yr": all(trial_from <= y <= trial_to for y in years["trials"]), "rate": True}
        missing = sorted(k for k, ok in prongs.items() if not ok)
        return {"task_id": tid, "status": "valid", "prongs": prongs, "complete": len(missing) == 0, "missing_prongs": missing,
                "year_windows": {"pub_from": pub_from, "pub_to": pub_to, "trial_from": trial_from, "trial_to": trial_to}}

    RENDER_FNS = {"leg-residual-feedback-risk": fn_render_resid, "leg-rofr-cosale-notice-calc": fn_render_rofr,
                  "leg-rpt-audit-committee-log": fn_render_rpt, "leg-rsu-tax-netting-tieout": fn_render_rsu,
                  "leg-rule26-expert-disclosure": fn_render_rule26}
    return RENDER_FNS


def _init_b2():
    def fn_render_section(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        v = d.get("sections")
        if v is None:
            return u.need(tid, ["sections"])
        if not isinstance(v, list) or len(v) == 0:
            return u.inv(tid, "bad_sections")
        import re
        pat = re.compile(r"([0-9]+(?:\.[0-9]+)*)(?:\(([a-z])\))?")
        seen = set()
        last_num = {}
        last_let = {}
        skipped = 0
        ooo = 0
        dup = 0
        for item in v:
            if not isinstance(item, str):
                return u.inv(tid, "bad_section_label")
            m = pat.fullmatch(item)
            if m is None:
                return u.inv(tid, "bad_section_label")
            nums = []
            for s in m.group(1).split("."):
                if len(s) > 9:
                    return u.inv(tid, "bad_section_label")
                nums.append(int(s))
            path = tuple(nums)
            let = m.group(2)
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
                code = ord(let) - ord("a") + 1
                if path in last_let:
                    prev = last_let[path]
                    if code < prev:
                        ooo += 1
                    elif code > prev + 1:
                        skipped += code - prev - 1
                elif code > 1:
                    skipped += code - 1
                last_let[path] = code
        return {"task_id": tid, "status": "valid", "count": len(v),
                "skipped": skipped, "out_of_order": ooo, "duplicates": dup}

    def fn_render_settlement(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in ("installments", "gross_cents", "dismissal_days", "carveouts") if d.get(f) is None]
        if missing:
            return u.need(tid, sorted(missing))
        inst = d.get("installments")
        if not isinstance(inst, list) or len(inst) == 0:
            return u.inv(tid, "bad_installments")
        total = 0
        for row in inst:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_installments")
            if u.parse_date(row.get("date")) is None:
                return u.inv(tid, "bad_installment_date")
            cents = u.int_in(row.get("cents"), 1, 1000000000000000)
            if cents is None:
                return u.inv(tid, "bad_installment_cents")
            total += cents
        gross = u.int_in(d.get("gross_cents"), 0, 1000000000000000)
        if gross is None:
            return u.inv(tid, "bad_gross_cents")
        days = u.int_in(d.get("dismissal_days"), 1, 365)
        if days is None:
            return u.inv(tid, "bad_dismissal_days")
        carve = d.get("carveouts")
        if not isinstance(carve, list) or len(carve) == 0:
            return u.inv(tid, "bad_carveouts")
        for c in carve:
            if u.str_id(c, 80) is None:
                return u.inv(tid, "bad_carveouts")
        if total != gross:
            return u.inv(tid, "sum_mismatch")
        return {"task_id": tid, "status": "valid", "installment_count": len(inst),
                "total_cents": total, "gross_cents": gross, "dismissal_days": days,
                "carveout_count": len(carve)}

    def fn_render_side(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in ("parent_sections", "side_letters") if d.get(f) is None]
        if missing:
            return u.need(tid, sorted(missing))
        parents = d.get("parent_sections")
        if not isinstance(parents, list) or len(parents) == 0:
            return u.inv(tid, "bad_parent_sections")
        pset = set()
        for p in parents:
            pid = u.str_id(p, 80)
            if pid is None:
                return u.inv(tid, "bad_parent_sections")
            pset.add(pid)
        sides = d.get("side_letters")
        if not isinstance(sides, list) or len(sides) == 0:
            return u.inv(tid, "bad_side_letters")
        exp_count = 0
        nontrans = 0
        for item in sides:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_side_letter")
            sec = u.str_id(item.get("section"), 80)
            if sec is None:
                return u.inv(tid, "bad_side_letter")
            if sec not in pset:
                return u.inv(tid, "unknown_section")
            exp = item.get("expires")
            if not isinstance(exp, str):
                return u.inv(tid, "bad_expiry")
            if exp != "":
                if u.parse_date(exp) is None:
                    return u.inv(tid, "bad_expiry")
                exp_count += 1
            tr = item.get("transferable")
            if type(tr) is not bool:
                return u.inv(tid, "bad_transferable")
            if tr is False:
                nontrans += 1
        return {"task_id": tid, "status": "valid", "mapped_count": len(sides),
                "expiring_count": exp_count, "non_transferable_count": nontrans}

    def fn_render_signal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        cits = d.get("citations")
        if cits is None:
            return u.need(tid, ["citations"])
        if not isinstance(cits, list) or len(cits) == 0:
            return u.inv(tid, "bad_citations")
        srank = {"See": 1, "See also": 2, "Cf.": 3, "But see": 4}
        crank = {"SCOTUS": 4, "Circuit": 3, "District": 2, "State": 1}
        prev_s = None
        prev_c = None
        for item in cits:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_citation")
            sig = item.get("signal")
            if not isinstance(sig, str) or sig not in srank:
                return u.inv(tid, "unknown_signal")
            crt = item.get("court")
            if not isinstance(crt, str) or crt not in crank:
                return u.inv(tid, "unknown_court")
            sr = srank[sig]
            cr = crank[crt]
            if prev_s is not None and sr < prev_s:
                return u.inv(tid, "signal_order")
            if prev_c is not None and cr > prev_c:
                return u.inv(tid, "court_order")
            prev_s = sr
            prev_c = cr
        return {"task_id": tid, "status": "valid", "count": len(cits),
                "signal_ok": True, "court_ok": True}

    def fn_render_signatory(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [f for f in ("tcv_cents", "signer_title", "term_years") if d.get(f) is None]
        has_csv = d.get("doa_csv") is not None
        has_mat = d.get("doa_matrix") is not None
        if not has_csv and not has_mat:
            missing.extend(["doa_csv", "doa_matrix"])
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
        rows = []
        header = ("title", "limit_cents", "max_years", "multi_year_ok")
        if has_csv:
            raw = d.get("doa_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_doa_csv")
            parsed = u.parse_csv(raw, header, max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_doa_csv")
            data = parsed
            if len(data) > 0 and isinstance(data[0], (list, tuple)) and [str(x) for x in data[0]] == list(header):
                data = data[1:]
            if len(data) == 0:
                return u.inv(tid, "empty_doa")
            for r in data:
                if not isinstance(r, (list, tuple)) or len(r) != 4:
                    return u.inv(tid, "bad_doa_row")
                t = u.str_id(r[0], 80)
                lim = u.csv_int(r[1], 0, 1000000000000000)
                my = u.csv_int(r[2], 0, 100)
                multi = u.csv_bool(r[3])
                if t is None or lim is None or my is None or multi is None:
                    return u.inv(tid, "bad_doa_row")
                rows.append((t, lim, my, multi))
        else:
            mat = d.get("doa_matrix")
            if not isinstance(mat, list):
                return u.inv(tid, "bad_doa_matrix")
            if len(mat) == 0:
                return u.inv(tid, "empty_doa")
            for it in mat:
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

    RENDER_FNS = {
        "leg-section-numbering-sequence": fn_render_section,
        "leg-settlement-agreement-terms": fn_render_settlement,
        "leg-side-letter-override-map": fn_render_side,
        "leg-signal-weight-order-lint": fn_render_signal,
        "leg-signatory-authority-check": fn_render_signatory,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_url(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("clause", "notice_days", "min_notice_days")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        t = d.get("clause")
        if not isinstance(t, str) or not t.strip() or len(t) > 4000:
            return u.inv(tid, "bad_text")
        if type(d.get("notice_days")) is not int or type(d.get("min_notice_days")) is not int:
            return u.inv(tid, "bad_notice")
        n = u.int_in(d["notice_days"], 0, 3650)
        m = u.int_in(d["min_notice_days"], 0, 3650)
        if n is None or m is None:
            return u.inv(tid, "bad_notice")
        urls = [z.rstrip(".,;:!?)]}") for z in re.findall(r"https?://[^\s\"'<>]+", t)]
        found = set()
        for w in urls:
            l = w.lower()
            if "aup" in l or "acceptable-use" in l or "acceptable_use" in l:
                found.add("aup")
            if "privacy" in l:
                found.add("privacy")
            if "sla" in l or "service-level" in l or "service_level" in l:
                found.add("sla")
            if "dpa" in l or "data-processing" in l or "data_processing" in l:
                found.add("dpa")
        low = t.lower()
        keys = ("may modify", "may change", "may update", "at any time", "sole discretion", "unilateral", "without notice")
        uni = any(k in low for k in keys)
        ok = n >= m
        risk = "high" if uni and not ok else ("medium" if uni or not ok else "low")
        return {"task_id": tid, "status": "valid", "policies": sorted(found), "url_count": len(urls),
                "unilateral_modification": uni, "notice_ok": ok, "risk": risk}

    def fn_render_uwc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("dirs", "sigs", "eff", "res", "req")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        dr = d.get("dirs")
        if not isinstance(dr, list) or not dr:
            return u.inv(tid, "bad_dirs")
        dirs = []
        for x in dr:
            if not isinstance(x, str):
                return u.inv(tid, "bad_dirs")
            y = u.str_id(x, 80)
            if y is None:
                return u.inv(tid, "bad_dirs")
            dirs.append(y)
        if len(set(dirs)) != len(dirs):
            return u.inv(tid, "bad_dirs")
        sr = d.get("sigs")
        if not isinstance(sr, list) or not sr:
            return u.inv(tid, "bad_sigs")
        names, dates = [], []
        for it in sr:
            if not isinstance(it, dict):
                return u.inv(tid, "bad_sigs")
            a, b = it.get("n"), it.get("d")
            if not isinstance(a, str) or not isinstance(b, str):
                return u.inv(tid, "bad_sigs")
            na, da = u.str_id(a, 80), u.parse_date(b)
            if na is None or da is None:
                return u.inv(tid, "bad_sigs")
            names.append(na)
            dates.append(da)
        ev = d.get("eff")
        if not isinstance(ev, str):
            return u.inv(tid, "bad_eff")
        eff = u.parse_date(ev)
        if eff is None:
            return u.inv(tid, "bad_eff")
        rr, qr = d.get("res"), d.get("req")
        if not isinstance(rr, list) or not rr or not isinstance(qr, list) or not qr:
            return u.inv(tid, "bad_res")
        res, rq = [], []
        for x in rr:
            if not isinstance(x, str):
                return u.inv(tid, "bad_res")
            y = u.str_id(x, 80)
            if y is None:
                return u.inv(tid, "bad_res")
            res.append(y)
        for x in qr:
            if not isinstance(x, str):
                return u.inv(tid, "bad_res")
            y = u.str_id(x, 80)
            if y is None:
                return u.inv(tid, "bad_res")
            rq.append(y)
        signed = set(names) == set(dirs) and len(names) == len(dirs)
        eff_ok = eff == max(dates)
        res_ok = len(res) == len(set(res)) and set(rq).issubset(set(res))
        audit = "pass" if signed and eff_ok and res_ok else "fail"
        return {"task_id": tid, "status": "valid", "all_signed": signed, "effective_date_ok": eff_ok,
                "resolutions_ok": res_ok, "director_count": len(dirs), "signature_count": len(names), "audit": audit}

    def fn_render_vendor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("pii", "prod", "spend", "fourth", "crit")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        if type(d.get("pii")) is not int:
            return u.inv(tid, "bad_pii")
        pii = u.int_in(d["pii"], 0, 1000000000)
        if pii is None:
            return u.inv(tid, "bad_pii")
        prod = d.get("prod")
        if type(prod) is not bool:
            return u.inv(tid, "bad_bool")
        if type(d.get("spend")) is not int:
            return u.inv(tid, "bad_spend")
        spend = u.int_in(d["spend"], 0, 1000000000000)
        if spend is None:
            return u.inv(tid, "bad_spend")
        fourth = d.get("fourth")
        if type(fourth) is not bool:
            return u.inv(tid, "bad_bool")
        crit = d.get("crit")
        if not isinstance(crit, str) or crit not in ("low", "medium", "high"):
            return u.inv(tid, "bad_crit")
        pts = 0
        pts += 4 if pii >= 1000000 else (2 if pii >= 10000 else (1 if pii > 0 else 0))
        pts += 3 if prod else 0
        pts += 3 if spend >= 500000 else (2 if spend >= 100000 else (1 if spend >= 25000 else 0))
        pts += 2 if fourth else 0
        pts += 2 if crit == "high" else (1 if crit == "medium" else 0)
        if pts >= 10:
            tier, review = 1, 90
        elif pts >= 6:
            tier, review = 2, 180
        elif pts >= 3:
            tier, review = 3, 365
        else:
            tier, review = 4, 730
        return {"task_id": tid, "status": "valid", "score": pts, "tier": tier, "review_days": review}

    def fn_render_verdict(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("qs", "rules", "start")
        miss = [k for k in req if d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        qr = d.get("qs")
        if not isinstance(qr, list) or not qr or len(qr) > 50:
            return u.inv(tid, "bad_qs")
        qs = []
        for x in qr:
            if not isinstance(x, str):
                return u.inv(tid, "bad_qs")
            y = u.str_id(x, 80)
            if y is None:
                return u.inv(tid, "bad_qs")
            qs.append(y)
        if len(set(qs)) != len(qs):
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
        seen = {start}
        stack = [start]
        while stack:
            cur = stack.pop()
            for nxt in adj.get(cur, []):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        rc = len(seen)
        uc = len(qs) - rc
        de = sum(1 for q in qs if len(adj.get(q, [])) == 0)
        indeg = {q: 0 for q in qs}
        for q in qs:
            for nxt in adj.get(q, []):
                indeg[nxt] += 1
        queue = [q for q in qs if indeg[q] == 0]
        done = 0
        while queue:
            cur = queue.pop()
            done += 1
            for nxt in adj[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    queue.append(nxt)
        acyclic = done == len(qs)
        return {"task_id": tid, "status": "valid", "acyclic": acyclic, "has_cycle": not acyclic,
                "dead_end_count": de, "unreachable_count": uc, "all_reachable": uc == 0, "reachable_count": rc}

    def fn_render_vote(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("pref_yes", "pref_total", "pref_pct", "common_yes", "common_total", "common_pct", "board_ok")
        miss = [k for k in req if d.get(k) is None]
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
        po = vals["pref_yes"] * 100 >= vals["pref_total"] * vals["pref_pct"]
        co = vals["common_yes"] * 100 >= vals["common_total"] * vals["common_pct"]
        return {"task_id": tid, "status": "valid", "preferred_ok": po, "common_ok": co,
                "board_ok": board, "drag_along_ok": po and co and board}

    RENDER_FNS = {
        "leg-url-terms-unilateral-flag": fn_render_url,
        "leg-uwc-board-all-sigs-audit": fn_render_uwc,
        "leg-vendor-risk-tier-calc": fn_render_vendor,
        "leg-verdict-form-skip-graph": fn_render_verdict,
        "leg-voting-dragalong-threshold": fn_render_vote,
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
