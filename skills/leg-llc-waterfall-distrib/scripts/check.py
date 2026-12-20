#!/usr/bin/env python3
"""Clean-room independent verifier for leg-llc-waterfall-distrib."""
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
  "leg-llc-waterfall-distrib": "leg-llc-waterfall-distrib",
  "leg-loi-binding-clause-split": "leg-loi-binding-clause-split",
  "leg-ma-closing-funds-flow": "leg-ma-closing-funds-flow",
  "leg-ma-disclosure-sched-xref": "leg-ma-disclosure-sched-xref",
  "leg-ma-earnout-kpi-tieout": "leg-ma-earnout-kpi-tieout",
  "leg-minor-eraser-button-sla": "leg-minor-eraser-button-sla",
  "leg-minute-book-gap-audit": "leg-minute-book-gap-audit",
  "leg-mobile-sms-media-audit": "leg-mobile-sms-media-audit",
  "leg-most-favored-termination": "leg-most-favored-termination",
  "leg-msa-header-party-extract": "leg-msa-header-party-extract",
  "leg-mutual-termination-release": "leg-mutual-termination-release",
  "leg-native-slipsheet-parity": "leg-native-slipsheet-parity",
  "leg-nda-five-exceptions-audit": "leg-nda-five-exceptions-audit",
  "leg-nda-mutual-classifier": "leg-nda-mutual-classifier",
  "leg-negotiation-concession-log": "leg-negotiation-concession-log",
  "leg-prosecution-estoppel-log": "leg-prosecution-estoppel-log",
  "leg-psa-rate-card-extract": "leg-psa-rate-card-extract",
  "leg-pst-mbox-ingest-reconcile": "leg-pst-mbox-ingest-reconcile",
  "leg-public-domain-neutral-cite": "leg-public-domain-neutral-cite",
  "leg-publicity-logo-rights": "leg-publicity-logo-rights"
}
REQ_FIELDS = {
  "leg-llc-waterfall-distrib": [
    "cap",
    "rate_bps",
    "days",
    "cash",
    "catch_bps",
    "carry_bps"
  ],
  "leg-loi-binding-clause-split": [
    "doc",
    "sections"
  ],
  "leg-ma-closing-funds-flow": [
    "price",
    "wc",
    "debt",
    "cash",
    "exp",
    "escrow",
    "payouts"
  ],
  "leg-ma-disclosure-sched-xref": [
    "reps",
    "schedules",
    "vdr_ids"
  ],
  "leg-ma-earnout-kpi-tieout": [
    "low",
    "high",
    "max",
    "hold",
    "revenues"
  ],
  "leg-minor-eraser-button-sla": [
    "tickets_csv"
  ],
  "leg-minute-book-gap-audit": [
    "events",
    "consents"
  ],
  "leg-mobile-sms-media-audit": [
    "messages_csv",
    "available_hashes"
  ],
  "leg-most-favored-termination": [
    "contract_method",
    "draft_method",
    "contract_recipient",
    "draft_recipient",
    "deadline",
    "notice_date"
  ],
  "leg-msa-header-party-extract": [
    "preamble",
    "footer"
  ],
  "leg-mutual-termination-release": [
    "effective_date",
    "settlement_cents",
    "release_scope",
    "survives_nda",
    "survives_indemnity"
  ],
  "leg-native-slipsheet-parity": [
    "native_names",
    "native_bates",
    "native_hashes",
    "slip_bates"
  ],
  "leg-nda-five-exceptions-audit": [
    "nda_text",
    "quote",
    "public_domain",
    "prior_possession",
    "third_party_receipt",
    "independent_dev",
    "legal_order"
  ],
  "leg-nda-mutual-classifier": [
    "nda_type",
    "purpose_scope",
    "survival_years",
    "residuals",
    "return_trigger"
  ],
  "leg-negotiation-concession-log": [
    "rounds"
  ],
  "leg-prosecution-estoppel-log": [
    "claim_number",
    "amendment_markup"
  ],
  "leg-psa-rate-card-extract": [
    "role_title",
    "rate_basis",
    "rate_cents",
    "ot_multiplier_bp",
    "travel_cap_type",
    "travel_cap_value"
  ],
  "leg-pst-mbox-ingest-reconcile": [
    "container_total_items",
    "extracted_count",
    "encrypted_exception",
    "corrupted_skipped",
    "unaccounted_custodian_messages"
  ],
  "leg-public-domain-neutral-cite": [
    "state",
    "year",
    "court",
    "case_number",
    "paragraph",
    "reporter_cite"
  ],
  "leg-publicity-logo-rights": [
    "clause_text",
    "logo_opt_mode",
    "approval_required",
    "guidelines_followed",
    "revocation_notice_days"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "leg-llc-waterfall-distrib": [
    "cap",
    "carry_bps",
    "cash",
    "catch_bps",
    "days",
    "rate_bps"
  ],
  "leg-loi-binding-clause-split": [
    "doc",
    "sections"
  ],
  "leg-ma-closing-funds-flow": [
    "cash",
    "debt",
    "escrow",
    "exp",
    "payouts",
    "payouts_csv",
    "price",
    "wc"
  ],
  "leg-ma-disclosure-sched-xref": [
    "reps",
    "schedules",
    "vdr_ids"
  ],
  "leg-ma-earnout-kpi-tieout": [
    "high",
    "hold",
    "low",
    "max",
    "revenues",
    "revenues_csv"
  ],
  "leg-minor-eraser-button-sla": [
    "tickets",
    "tickets_csv"
  ],
  "leg-minute-book-gap-audit": [
    "consents",
    "events"
  ],
  "leg-mobile-sms-media-audit": [
    "available_hashes",
    "messages",
    "messages_csv"
  ],
  "leg-most-favored-termination": [
    "contract_method",
    "contract_recipient",
    "deadline",
    "draft_method",
    "draft_recipient",
    "notice_date"
  ],
  "leg-msa-header-party-extract": [
    "footer",
    "preamble"
  ],
  "leg-mutual-termination-release": [
    "effective_date",
    "release_scope",
    "settlement_cents",
    "survives_indemnity",
    "survives_nda"
  ],
  "leg-native-slipsheet-parity": [
    "native_bates",
    "native_hashes",
    "native_names",
    "slip_bates"
  ],
  "leg-nda-five-exceptions-audit": [
    "independent_dev",
    "legal_order",
    "nda_text",
    "prior_possession",
    "public_domain",
    "quote",
    "third_party_receipt"
  ],
  "leg-nda-mutual-classifier": [
    "nda_type",
    "purpose_scope",
    "residuals",
    "return_trigger",
    "survival_years"
  ],
  "leg-negotiation-concession-log": [
    "rounds",
    "rounds_csv"
  ],
  "leg-prosecution-estoppel-log": [
    "amendment_markup",
    "claim_number"
  ],
  "leg-psa-rate-card-extract": [
    "ot_multiplier_bp",
    "rate_basis",
    "rate_cents",
    "role_title",
    "travel_cap_type",
    "travel_cap_value"
  ],
  "leg-pst-mbox-ingest-reconcile": [
    "container_total_items",
    "corrupted_skipped",
    "encrypted_exception",
    "extracted_count",
    "unaccounted_custodian_messages"
  ],
  "leg-public-domain-neutral-cite": [
    "case_number",
    "court",
    "paragraph",
    "reporter_cite",
    "state",
    "year"
  ],
  "leg-publicity-logo-rights": [
    "approval_required",
    "clause_text",
    "guidelines_followed",
    "logo_opt_mode",
    "revocation_notice_days"
  ]
}.items()}
CSV_MODES = {
  "leg-ma-closing-funds-flow": [
    "payouts",
    "payouts_csv"
  ],
  "leg-ma-earnout-kpi-tieout": [
    "revenues",
    "revenues_csv"
  ],
  "leg-minor-eraser-button-sla": [
    "tickets",
    "tickets_csv"
  ],
  "leg-mobile-sms-media-audit": [
    "messages",
    "messages_csv"
  ],
  "leg-negotiation-concession-log": [
    "rounds",
    "rounds_csv"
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
    def fn_check_llc(tid, d, u):
        cap = u.int_in(d.get("cap"), 0, 10**15)
        rate = u.int_in(d.get("rate_bps"), 0, 10000)
        days = u.int_in(d.get("days"), 0, 36500)
        cash = u.int_in(d.get("cash"), 0, 10**15)
        cb = u.int_in(d.get("catch_bps"), 0, 10000)
        carry = u.int_in(d.get("carry_bps"), 0, 9999)
        if cap is None or rate is None or days is None or cash is None or cb is None or carry is None:
            return u.inv(tid, "bad_num")
        t1 = min(cash, cap)
        left = cash - t1
        pref_owed = u.div_he(cap * rate * days, 3650000)
        t2 = min(left, pref_owed)
        left -= t2
        full = u.div_he(t2 * carry, 10000 - carry)
        owed3 = u.div_he(full * cb, 10000)
        t3 = min(left, owed3)
        left -= t3
        g4 = u.div_he(left * carry, 10000)
        l4 = left - g4
        ltot = t1 + t2 + l4
        gtot = t3 + g4
        return {
            "task_id": tid,
            "status": "valid",
            "return_of_capital_cents": t1,
            "preferred_return_cents": t2,
            "gp_catchup_cents": t3,
            "lp_residual_cents": l4,
            "gp_residual_cents": g4,
            "lp_total_cents": ltot,
            "gp_total_cents": gtot,
            "total_distributed_cents": ltot + gtot,
        }

    def fn_check_loi(tid, d, u):
        doc = u.str_id(d.get("doc"), 40)
        secs = d.get("sections")
        if doc is None:
            return u.inv(tid, "bad_id")
        if type(secs) is not list or not secs or len(secs) > 20:
            return u.inv(tid, "bad_secs")
        bind = ("exclusivity", "no_shop", "confidentiality", "breakup_fee", "governing_law")
        nonb = ("price", "valuation", "timeline", "diligence", "financing", "closing", "structure")
        groups = ([], [])
        seen = set()
        for item in secs:
            if type(item) is not dict or len(item) != 3:
                return u.inv(tid, "bad_sec")
            sec = u.str_id(item.get("sec"), 16)
            topic = u.str_id(item.get("topic"), 40)
            text = u.str_id(item.get("text"), 240)
            if sec is None or topic is None or text is None:
                return u.inv(tid, "bad_sec")
            if sec in seen:
                return u.inv(tid, "dup_sec")
            seen.add(sec)
            row = {"sec": sec, "topic": topic, "text": text}
            if topic in bind:
                groups[0].append(row)
            elif topic in nonb:
                groups[1].append(row)
            else:
                return u.inv(tid, "bad_topic")
        return {
            "task_id": tid,
            "status": "valid",
            "doc": doc,
            "binding_count": len(groups[0]),
            "non_binding_count": len(groups[1]),
            "binding": groups[0],
            "non_binding": groups[1],
        }

    def fn_check_funds(tid, d, u):
        price = u.int_in(d.get("price"), 0, 10**15)
        wc = u.int_in(d.get("wc"), -10**15, 10**15)
        debt = u.int_in(d.get("debt"), 0, 10**15)
        cash = u.int_in(d.get("cash"), 0, 10**15)
        exp = u.int_in(d.get("exp"), 0, 10**15)
        escrow = u.int_in(d.get("escrow"), 0, 10**15)
        if price is None or wc is None or debt is None or cash is None or exp is None or escrow is None:
            return u.inv(tid, "bad_num")
        pays = []
        if "payouts_csv" in d:
            rows = u.parse_csv(d.get("payouts_csv"), ("payee", "amt", "wired"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            if not rows:
                return u.inv(tid, "bad_pay")
            for r in rows:
                payee = u.str_id(r[0], 80)
                amt = u.csv_int(r[1], 0, 10**15)
                wired = u.csv_bool(r[2])
                if payee is None or amt is None or wired is None:
                    return u.inv(tid, "bad_pay")
                pays.append((amt, wired))
        else:
            js = d.get("payouts")
            if type(js) is not list or not js or len(js) > 50:
                return u.inv(tid, "bad_pay")
            for item in js:
                if type(item) is not dict or len(item) != 3:
                    return u.inv(tid, "bad_pay")
                payee = u.str_id(item.get("payee"), 80)
                amt = u.int_in(item.get("amt"), 0, 10**15)
                wired = item.get("wired")
                if payee is None or amt is None or type(wired) is not bool:
                    return u.inv(tid, "bad_pay")
                pays.append((amt, wired))
        wires = 0
        for amt, wired in pays:
            if wired:
                wires += amt
        adj = price + wc - debt + cash
        net = adj - exp - escrow
        var = net - wires
        return {
            "task_id": tid,
            "status": "valid",
            "adjusted_price_cents": adj,
            "net_available_cents": net,
            "wires_total_cents": wires,
            "variance_cents": var,
            "tied": var == 0,
            "payout_count": len(pays),
        }

    def fn_check_sched(tid, d, u):
        r_raw, s_raw, v_raw = d.get("reps"), d.get("schedules"), d.get("vdr_ids")
        if type(r_raw) is not list or not (1 <= len(r_raw) <= 50):
            return u.inv(tid, "bad_ref")
        if type(v_raw) is not list or not (1 <= len(v_raw) <= 100):
            return u.inv(tid, "bad_ref")
        if type(s_raw) is not list or not (1 <= len(s_raw) <= 100):
            return u.inv(tid, "bad_ref")
        rep_list: list[str] = []
        vdr_list: list[str] = []
        for x in r_raw:
            sv = u.str_id(x, 16)
            if sv is None:
                return u.inv(tid, "bad_ref")
            if sv in rep_list:
                return u.inv(tid, "dup_ref")
            rep_list.append(sv)
        for x in v_raw:
            sv = u.str_id(x, 16)
            if sv is None:
                return u.inv(tid, "bad_ref")
            if sv in vdr_list:
                return u.inv(tid, "dup_ref")
            vdr_list.append(sv)
        links = []
        for rec in s_raw:
            if type(rec) is not dict or len(rec) != 2:
                return u.inv(tid, "bad_ref")
            rv, vv = u.str_id(rec.get("rep"), 16), u.str_id(rec.get("vdr"), 16)
            if rv is None or vv is None:
                return u.inv(tid, "bad_ref")
            links.append((rv, vv))
        tbd_n = (
            sum(1 for x in rep_list if x == "TBD")
            + sum(1 for x in vdr_list if x == "TBD")
            + sum((1 if rv == "TBD" else 0) + (1 if vv == "TBD" else 0) for rv, vv in links)
        )
        r_set, v_set = set(rep_list), set(vdr_list)
        cov = {rv for rv, vv in links if rv in r_set and vv in v_set and rv != "TBD" and vv != "TBD"}
        miss_r = sorted(r_set - cov)
        unk_r = sorted({rv for rv, _ in links} - r_set)
        unk_v = sorted({vv for _, vv in links} - v_set)
        is_clean = not miss_r and not unk_r and not unk_v and tbd_n == 0 and len(cov) == len(r_set)
        return {
            "task_id": tid, "status": "valid", "rep_count": len(rep_list),
            "schedule_count": len(links), "covered_count": len(cov),
            "missing_reps": miss_r, "unknown_reps": unk_r, "unknown_vdrs": unk_v,
            "tbd_count": tbd_n, "clean": is_clean,
        }

    def fn_check_earnout(tid, d, u):
        lo_v = u.int_in(d.get("low"), 0, 10**15)
        hi_v = u.int_in(d.get("high"), 1, 10**15)
        cap_v = u.int_in(d.get("max"), 1, 10**15)
        hb_v = u.int_in(d.get("hold"), 0, 10**15)
        if any(v is None for v in (lo_v, hi_v, cap_v, hb_v)):
            return u.inv(tid, "bad_num")
        if lo_v >= hi_v:
            return u.inv(tid, "bad_band")
        qual_revs = []
        if "revenues_csv" in d:
            tbl = u.parse_csv(d.get("revenues_csv"), ("p", "rev", "ok"), 50)
            if tbl is None:
                return u.inv(tid, "bad_csv")
            if not tbl:
                return u.inv(tid, "bad_rev")
            for row in tbl:
                p_id, rv, flag = u.str_id(row[0], 16), u.csv_int(row[1], 0, 10**15), u.csv_bool(row[2])
                if p_id is None or rv is None or flag is None:
                    return u.inv(tid, "bad_rev")
                if flag:
                    qual_revs.append(rv)
        else:
            src = d.get("revenues")
            if type(src) is not list or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_rev")
            for rec in src:
                if type(rec) is not dict or len(rec) != 3:
                    return u.inv(tid, "bad_rev")
                p_id, rv, flag = u.str_id(rec.get("p"), 16), u.int_in(rec.get("rev"), 0, 10**15), rec.get("ok")
                if p_id is None or rv is None or type(flag) is not bool:
                    return u.inv(tid, "bad_rev")
                if flag:
                    qual_revs.append(rv)
        rev_sum = sum(qual_revs)
        gross_c = 0 if rev_sum <= lo_v else (cap_v if rev_sum >= hi_v else u.div_he((rev_sum - lo_v) * cap_v, hi_v - lo_v))
        held_c = min(hb_v, gross_c)
        return {
            "task_id": tid, "status": "valid", "total_revenue_cents": rev_sum,
            "qualified_periods": len(qual_revs), "gross_earnout_cents": gross_c,
            "holdback_applied_cents": held_c, "net_payout_cents": gross_c - held_c,
        }

    CHECK_FNS = {
        "leg-llc-waterfall-distrib": fn_check_llc,
        "leg-loi-binding-clause-split": fn_check_loi,
        "leg-ma-closing-funds-flow": fn_check_funds,
        "leg-ma-disclosure-sched-xref": fn_check_sched,
        "leg-ma-earnout-kpi-tieout": fn_check_earnout,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_minor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        csv_text = d.get("tickets_csv")
        json_rows = d.get("tickets")
        if csv_text is None and json_rows is None:
            return u.need(tid, ["tickets_csv"])
        hdr = ("ticket_id", "minor_registered", "removed", "notice_logged", "age_verified")
        out_rows = []
        if csv_text is not None:
            if type(csv_text) is not str:
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(csv_text, hdr)
            if parsed is None or not isinstance(parsed, list):
                return u.inv(tid, "bad_csv")
            if not parsed:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_csv")
                rid = u.str_id(r[0], 80)
                mr = u.csv_bool(r[1])
                rm = u.csv_bool(r[2])
                nl = u.csv_bool(r[3])
                av = u.csv_bool(r[4])
                if rid is None or mr is None or rm is None or nl is None or av is None:
                    return u.inv(tid, "bad_ticket")
                out_rows.append({"ticket_id": rid, "minor_registered": mr, "removed": rm, "notice_logged": nl, "age_verified": av, "compliant": bool(mr and rm and nl and av)})
        else:
            if type(json_rows) is not list or not json_rows or len(json_rows) > 50:
                return u.inv(tid, "bad_tickets")
            for it in json_rows:
                if type(it) is not dict:
                    return u.inv(tid, "bad_ticket")
                rid = u.str_id(it.get("ticket_id"), 80)
                mr = it.get("minor_registered")
                rm = it.get("removed")
                nl = it.get("notice_logged")
                av = it.get("age_verified")
                if rid is None or type(mr) is not bool or type(rm) is not bool or type(nl) is not bool or type(av) is not bool:
                    return u.inv(tid, "bad_ticket")
                out_rows.append({"ticket_id": rid, "minor_registered": mr, "removed": rm, "notice_logged": nl, "age_verified": av, "compliant": bool(mr and rm and nl and av)})
        cnt = sum(1 for x in out_rows if x["compliant"])
        return {"task_id": tid, "status": "valid", "tickets": out_rows, "compliant_count": cnt, "all_compliant": cnt == len(out_rows)}

    def fn_check_minute(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if d.get("events") is None:
            missing.append("events")
        if d.get("consents") is None:
            missing.append("consents")
        if missing:
            return u.need(tid, missing)
        ev_in = d.get("events")
        cs_in = d.get("consents")
        if type(ev_in) is not list or type(cs_in) is not list:
            return u.inv(tid, "bad_payload")
        evs = []
        for x in ev_in:
            if type(x) is not dict:
                return u.inv(tid, "bad_event")
            i = u.str_id(x.get("i"), 80)
            k = x.get("k")
            c = u.str_id(x.get("c"), 80)
            if i is None or k not in ("grant", "officer", "lease") or c is None:
                return u.inv(tid, "bad_event")
            evs.append({"i": i, "k": k, "c": c})
        cns = []
        for x in cs_in:
            if type(x) is not dict:
                return u.inv(tid, "bad_consent")
            i = u.str_id(x.get("i"), 80)
            s = x.get("s")
            if i is None or type(s) is not bool:
                return u.inv(tid, "bad_consent")
            cns.append({"i": i, "s": s})
        eids = [e["c"] for e in evs]
        cids = [c["i"] for c in cns]
        bij = (len(eids) == len(cids) and len(set(eids)) == len(eids) and len(set(cids)) == len(cids) and sorted(eids) == sorted(cids))
        signed = all(c["s"] for c in cns)
        return {"task_id": tid, "status": "valid", "events": evs, "consents": cns, "bijection_ok": bij, "all_signed": signed, "complete": bool(bij and signed)}

    def fn_check_sms(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        c_in, j_in, avail = d.get("messages_csv"), d.get("messages"), d.get("available_hashes")
        lacking = []
        if c_in is None and j_in is None:
            lacking.append("messages_csv")
        if avail is None:
            lacking.append("available_hashes")
        if lacking:
            return u.need(tid, lacking)
        if type(avail) is not list:
            return u.inv(tid, "bad_hashes")
        known_hashes = set()
        for hv in avail:
            sv = u.str_id(hv, 80)
            if sv is None:
                return u.inv(tid, "bad_hashes")
            known_hashes.add(sv)
        def to_e164(raw_p):
            if type(raw_p) is not str:
                return None
            trimmed = raw_p.strip()
            if not trimmed or any(ch not in "0123456789+-(). " for ch in trimmed):
                return None
            only_d = "".join(ch for ch in trimmed if "0" <= ch <= "9")
            if len(only_d) == 10:
                only_d = "1" + only_d
            return ("+" + only_d) if 11 <= len(only_d) <= 15 else None
        records = []
        if c_in is not None:
            if type(c_in) is not str:
                return u.inv(tid, "bad_csv")
            tbl = u.parse_csv(c_in, ("msg_id", "sender", "handle", "group_id", "attachment_hash"))
            if not isinstance(tbl, list) or not tbl:
                return u.inv(tid, "bad_csv")
            for row in tbl:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_csv")
                mid, snd, hnd, grp, att = u.csv_int(row[0], 0, 999999), to_e164(row[1]), to_e164(row[2]), u.str_id(row[3], 80), row[4]
                if type(att) is not str or (att != "" and u.str_id(att, 80) is None):
                    return u.inv(tid, "bad_message")
                if any(v is None for v in (mid, snd, hnd, grp)):
                    return u.inv(tid, "bad_message")
                records.append({"msg_id": mid, "sender_e164": snd, "handle_e164": hnd, "group_id": grp, "attachment_hash": att})
        else:
            if type(j_in) is not list or not j_in or len(j_in) > 50:
                return u.inv(tid, "bad_messages")
            for rec in j_in:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_message")
                mid, snd, hnd, grp, att = u.int_in(rec.get("msg_id"), 0, 999999), to_e164(rec.get("sender")), to_e164(rec.get("handle")), u.str_id(rec.get("group_id"), 80), rec.get("attachment_hash")
                if type(att) is not str or (att != "" and u.str_id(att, 80) is None):
                    return u.inv(tid, "bad_message")
                if any(v is None for v in (mid, snd, hnd, grp)):
                    return u.inv(tid, "bad_message")
                records.append({"msg_id": mid, "sender_e164": snd, "handle_e164": hnd, "group_id": grp, "attachment_hash": att})
        hashes_valid = all(r["attachment_hash"] == "" or r["attachment_hash"] in known_hashes for r in records)
        grouped: dict[str, list[int]] = {}
        for r in records:
            grouped.setdefault(r["group_id"], []).append(r["msg_id"])
        cont_ok = all(
            all(seq[i] == seq[i - 1] + 1 for i in range(1, len(seq)))
            for seq in (sorted(v) for v in grouped.values())
        )
        return {"task_id": tid, "status": "valid", "messages": records, "hashes_ok": hashes_valid, "membership_continuous": cont_ok, "ok": bool(hashes_valid and cont_ok)}

    def fn_check_term(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("contract_method", "draft_method", "contract_recipient", "draft_recipient", "deadline", "notice_date")
        lacking = [k for k in fields if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        c_m, d_m = d["contract_method"], d["draft_method"]
        if c_m not in ("email", "certified_mail") or d_m not in ("email", "certified_mail"):
            return u.inv(tid, "bad_method")
        c_r, d_r = u.str_id(d["contract_recipient"], 120), u.str_id(d["draft_recipient"], 120)
        if c_r is None or d_r is None:
            return u.inv(tid, "bad_recipient")
        dl_dt, nt_dt = u.parse_date(d["deadline"]), u.parse_date(d["notice_date"])
        if dl_dt is None or nt_dt is None:
            return u.inv(tid, "bad_date")
        m_eq, r_eq, on_time = (c_m == d_m), (c_r == d_r), (nt_dt <= dl_dt)
        return {
            "task_id": tid, "status": "valid", "contract_recipient": c_r, "draft_recipient": d_r,
            "method_match": m_eq, "recipient_match": r_eq, "timely": on_time, "compliant": bool(m_eq and r_eq and on_time),
        }

    def fn_check_msa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        pre_s, foot_s = d.get("preamble"), d.get("footer")
        lacking = [k for k in ("preamble", "footer") if d.get(k) is None]
        if lacking:
            return u.need(tid, lacking)
        if type(pre_s) is not str or type(foot_s) is not str:
            return u.inv(tid, "bad_text")
        def parse_pairs(blob):
            res: dict[str, str] = {}
            for seg in blob.split(";"):
                if ":" not in seg:
                    return None
                k, v = seg.split(":", 1)
                kn, vn = k.strip().upper(), v.strip()
                if not kn or not vn or kn in res:
                    return None
                res[kn] = vn
            return res
        p_map, f_map = parse_pairs(pre_s), parse_pairs(foot_s)
        if p_map is None or f_map is None:
            return u.inv(tid, "bad_text")
        if not {"ENTITY", "TYPE", "JURISDICTION", "NOTICE", "EFFECTIVE"}.issubset(p_map.keys()) or "EXECUTED" not in f_map:
            return u.inv(tid, "bad_text")
        ent_v, typ_v, jur_v, adr_v = u.str_id(p_map["ENTITY"], 120), u.str_id(p_map["TYPE"], 80), u.str_id(p_map["JURISDICTION"], 80), u.str_id(p_map["NOTICE"], 160)
        if any(v is None for v in (ent_v, typ_v, jur_v, adr_v)) or ent_v not in pre_s:
            return u.inv(tid, "bad_text")
        eff_dt, exe_dt = u.parse_date(p_map["EFFECTIVE"]), u.parse_date(f_map["EXECUTED"])
        if eff_dt is None or exe_dt is None:
            return u.inv(tid, "bad_date")
        return {
            "task_id": tid, "status": "valid", "entity": ent_v, "entity_type": typ_v,
            "jurisdiction": jur_v, "notice_address": adr_v,
            "effective_date": eff_dt.isoformat(), "execution_date": exe_dt.isoformat(),
            "section_refs": {
                "entity": "preamble", "entity_type": "preamble", "jurisdiction": "preamble",
                "notice_address": "preamble", "effective_date": "preamble", "execution_date": "footer",
            },
        }

    CHECK_FNS = {
        "leg-minor-eraser-button-sla": fn_check_minor,
        "leg-minute-book-gap-audit": fn_check_minute,
        "leg-mobile-sms-media-audit": fn_check_sms,
        "leg-most-favored-termination": fn_check_term,
        "leg-msa-header-party-extract": fn_check_msa,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_termination(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ["effective_date", "settlement_cents", "release_scope", "survives_nda", "survives_indemnity"]
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        day = u.parse_date(d.get("effective_date"))
        if day is None:
            return u.inv(tid, "bad_date")
        amount = u.int_in(d.get("settlement_cents"), 0, 10**12)
        if amount is None:
            return u.inv(tid, "bad_cents")
        rs = u.str_id(d.get("release_scope"), 40)
        if rs not in ("mutual_general", "one_way", "limited"):
            return u.inv(tid, "bad_scope")
        a = d.get("survives_nda")
        b = d.get("survives_indemnity")
        if type(a) is not bool or type(b) is not bool:
            return u.inv(tid, "bad_bool")
        return {
            "task_id": tid, "status": "valid", "effective_date": day.isoformat(),
            "settlement_cents": amount, "release_scope": rs,
            "survives_nda": a, "survives_indemnity": b,
        }

    def fn_check_slipsheet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ["native_names", "native_bates", "native_hashes", "slip_bates"]
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ns = d.get("native_names")
        bs = d.get("native_bates")
        hs = d.get("native_hashes")
        ss = d.get("slip_bates")
        if not isinstance(ns, list) or not isinstance(bs, list) or not isinstance(hs, list) or not isinstance(ss, list):
            return u.inv(tid, "bad_list")
        if len(ns) == 0:
            return u.inv(tid, "bad_list")
        if len(ns) != len(bs) or len(ns) != len(hs):
            return u.inv(tid, "length_mismatch")
        for name in ns:
            if not isinstance(name, str) or not name.lower().endswith((".xlsx", ".csv", ".mp4")):
                return u.inv(tid, "bad_ext")
        cb = []
        for b in bs:
            s = u.str_id(b, 80)
            if s is None:
                return u.inv(tid, "bad_type")
            cb.append(s)
        cs = []
        for s0 in ss:
            s = u.str_id(s0, 80)
            if s is None:
                return u.inv(tid, "bad_type")
            cs.append(s)
        hexchars = "0123456789abcdefABCDEF"
        for h in hs:
            if not isinstance(h, str) or len(h) != 64 or any(c not in hexchars for c in h):
                return u.inv(tid, "bad_hash")
        if len(ss) != len(bs):
            return u.inv(tid, "bijection_fail")
        if len(set(cb)) != len(cb) or len(set(cs)) != len(cs):
            return u.inv(tid, "bijection_fail")
        if set(cb) != set(cs):
            return u.inv(tid, "bijection_fail")
        return {
            "task_id": tid, "status": "valid", "matched": len(cb),
            "orphaned": 0, "bijection": True, "hash_valid": True,
        }

    def fn_check_nda_exceptions(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ["nda_text", "quote", "public_domain", "prior_possession", "third_party_receipt", "independent_dev", "legal_order"]
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        text = d.get("nda_text")
        quote = d.get("quote")
        if not isinstance(text, str) or not text or not isinstance(quote, str) or not quote:
            return u.inv(tid, "bad_text")
        if quote not in text:
            return u.inv(tid, "ungrounded")
        seq = []
        for k in ("public_domain", "prior_possession", "third_party_receipt", "independent_dev", "legal_order"):
            v = d.get(k)
            if type(v) is not bool:
                return u.inv(tid, "bad_bool")
            seq.append(v)
        n = sum(1 for x in seq if x)
        return {
            "task_id": tid, "status": "valid", "grounded": True,
            "present_count": n, "all_present": n == 5,
            "public_domain": seq[0], "prior_possession": seq[1],
            "third_party_receipt": seq[2], "independent_dev": seq[3],
            "legal_order": seq[4],
        }

    def fn_check_nda_classifier(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ["nda_type", "purpose_scope", "survival_years", "residuals", "return_trigger"]
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        nt = u.str_id(d.get("nda_type"), 20)
        if nt not in ("mutual", "unilateral"):
            return u.inv(tid, "bad_nda_type")
        ps = u.str_id(d.get("purpose_scope"), 30)
        if ps not in ("evaluation", "employment", "m_and_a"):
            return u.inv(tid, "bad_purpose")
        yrs = u.int_in(d.get("survival_years"), 0, 20)
        if yrs is None:
            return u.inv(tid, "bad_years")
        res = d.get("residuals")
        if type(res) is not bool:
            return u.inv(tid, "bad_residuals")
        rt = u.str_id(d.get("return_trigger"), 30)
        if rt not in ("termination", "written_request", "both"):
            return u.inv(tid, "bad_trigger")
        mut = nt == "mutual"
        return {
            "task_id": tid, "status": "valid", "nda_type": nt,
            "is_mutual": mut, "purpose_scope": ps,
            "survival_years": yrs, "residuals": res,
            "return_trigger": rt,
        }

    def fn_check_concession(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        jf = "rounds"
        cf = "rounds_csv"
        header = ("round", "clause", "stance", "give_cents", "get_cents", "approved")
        rows = []
        if jf in d and d[jf] is not None:
            raw = d.get(jf)
            if not isinstance(raw, list):
                return u.inv(tid, "bad_rounds")
            if len(raw) == 0 or len(raw) > 50:
                return u.inv(tid, "bad_row_count")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                r = u.int_in(item.get("round"), 1, 4)
                clause = u.str_id(item.get("clause"), 40)
                stance = u.str_id(item.get("stance"), 20)
                give = u.int_in(item.get("give_cents"), 0, 10**12)
                get = u.int_in(item.get("get_cents"), 0, 10**12)
                appr = item.get("approved")
                if type(appr) is not bool:
                    return u.inv(tid, "bad_approved")
                if r is None or clause is None or stance not in ("open", "fallback", "agreed") or give is None or get is None:
                    return u.inv(tid, "bad_row")
                rows.append((r, clause, stance, give, get, appr))
        elif cf in d and d[cf] is not None:
            raw = d.get(cf)
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, header, max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            if len(parsed) == 0:
                return u.inv(tid, "bad_row_count")
            for cells in parsed:
                if not isinstance(cells, list) or len(cells) != 6:
                    return u.inv(tid, "bad_row")
                r = u.csv_int(cells[0], 1, 4)
                clause = u.str_id(cells[1], 40)
                stance = u.str_id(cells[2], 20)
                give = u.csv_int(cells[3], 0, 10**12)
                get = u.csv_int(cells[4], 0, 10**12)
                appr = u.csv_bool(cells[5])
                if r is None or clause is None or stance not in ("open", "fallback", "agreed") or give is None or get is None or appr is None:
                    return u.inv(tid, "bad_row")
                rows.append((r, clause, stance, give, get, appr))
        else:
            return u.need(tid, [jf, cf])
        for i in range(1, len(rows)):
            if rows[i][0] < rows[i - 1][0]:
                return u.inv(tid, "round_order")
        give_total = sum(r[3] for r in rows)
        get_total = sum(r[4] for r in rows)
        approved = sum(1 for r in rows if r[5])
        return {
            "task_id": tid, "status": "valid", "monotonic": True,
            "row_count": len(rows), "give_total_cents": give_total,
            "get_total_cents": get_total, "net_cents": get_total - give_total,
            "final_round": rows[-1][0], "approved_count": approved,
            "all_approved": approved == len(rows),
        }

    CHECK_FNS = {
        "leg-mutual-termination-release": fn_check_termination,
        "leg-native-slipsheet-parity": fn_check_slipsheet,
        "leg-nda-five-exceptions-audit": fn_check_nda_exceptions,
        "leg-nda-mutual-classifier": fn_check_nda_classifier,
        "leg-negotiation-concession-log": fn_check_concession,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_estoppel(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        for key in d:
            if not isinstance(key, str) or key not in ("claim_number", "amendment_markup"):
                return u.inv(tid, "unknown_field")
        if "claim_number" not in d or d["claim_number"] is None or "amendment_markup" not in d or d["amendment_markup"] is None:
            miss = []
            if "claim_number" not in d or d["claim_number"] is None:
                miss.append("claim_number")
            if "amendment_markup" not in d or d["amendment_markup"] is None:
                miss.append("amendment_markup")
            return u.need(tid, miss)
        num = u.int_in(d["claim_number"], 1, 100000)
        if num is None:
            return u.inv(tid, "invalid_claim_number")
        raw = d["amendment_markup"]
        if not isinstance(raw, str) or not raw.strip() or len(raw) > 2000:
            return u.inv(tid, "invalid_markup")
        toks = re.split(r"(</?(?:ins|del)>)", raw)
        state = None
        acc = []
        ins_list = []
        del_list = []
        for tok in toks:
            if tok in ("<ins>", "<del>"):
                if state is not None:
                    return u.inv(tid, "nested_markup")
                state = tok[1:-1]
                acc = []
            elif tok in ("</ins>", "</del>"):
                tag = tok[2:-1]
                if state is None or state != tag:
                    return u.inv(tid, "malformed_markup")
                val = "".join(acc).strip()
                if not val:
                    return u.inv(tid, "empty_markup")
                if "<" in val or ">" in val:
                    return u.inv(tid, "malformed_markup")
                if state == "ins":
                    ins_list.append(val)
                else:
                    del_list.append(val)
                state = None
                acc = []
            else:
                if state is None:
                    if "<" in tok or ">" in tok:
                        return u.inv(tid, "malformed_markup")
                else:
                    acc.append(tok)
        if state is not None:
            return u.inv(tid, "malformed_markup")
        if not ins_list and not del_list:
            return u.inv(tid, "no_markup")
        return {
            "task_id": tid,
            "status": "valid",
            "claim_number": num,
            "added_limitations": ins_list,
            "deleted_terms": del_list,
            "added_count": len(ins_list),
            "deleted_count": len(del_list),
            "narrowing": len(ins_list) > 0,
        }

    def fn_check_psa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        for key in d:
            if not isinstance(key, str) or key not in ("role_title", "rate_basis", "rate_cents", "ot_multiplier_bp", "travel_cap_type", "travel_cap_value"):
                return u.inv(tid, "unknown_field")
        miss = [k for k in ("role_title", "rate_basis", "rate_cents", "ot_multiplier_bp", "travel_cap_type", "travel_cap_value") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        role = u.str_id(d["role_title"])
        if role is None:
            return u.inv(tid, "invalid_role_title")
        rb = d["rate_basis"]
        if not isinstance(rb, str) or not (rb == "hourly" or rb == "daily"):
            return u.inv(tid, "invalid_rate_basis")
        rc = u.int_in(d["rate_cents"], 1, 100000000)
        if rc is None:
            return u.inv(tid, "invalid_rate_cents")
        ob = u.int_in(d["ot_multiplier_bp"], 10000, 30000)
        if ob is None:
            return u.inv(tid, "invalid_overtime_multiplier")
        ct = d["travel_cap_type"]
        if not isinstance(ct, str) or not (ct == "percent" or ct == "dollar"):
            return u.inv(tid, "invalid_travel_cap_type")
        if ct == "percent":
            cv = u.int_in(d["travel_cap_value"], 0, 10000)
        else:
            cv = u.int_in(d["travel_cap_value"], 1, 100000000000)
        if cv is None:
            return u.inv(tid, "invalid_travel_cap_value")
        return {
            "task_id": tid,
            "status": "valid",
            "role_title": role,
            "rate_basis": rb,
            "rate_cents": rc,
            "ot_multiplier_bp": ob,
            "overtime_rate_cents": u.div_he(rc * ob, 10000),
            "travel_cap_type": ct,
            "travel_cap_value": cv,
        }

    def fn_check_pst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        for key in d:
            if not isinstance(key, str) or key not in ("container_total_items", "extracted_count", "encrypted_exception", "corrupted_skipped", "unaccounted_custodian_messages"):
                return u.inv(tid, "unknown_field")
        fields = ("container_total_items", "extracted_count", "encrypted_exception", "corrupted_skipped", "unaccounted_custodian_messages")
        miss = [k for k in fields if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        t = u.int_in(d["container_total_items"], 0, 1000000000)
        if t is None:
            return u.inv(tid, "invalid_container_total_items")
        e = u.int_in(d["extracted_count"], 0, 1000000000)
        if e is None:
            return u.inv(tid, "invalid_extracted_count")
        s = u.int_in(d["encrypted_exception"], 0, 1000000000)
        if s is None:
            return u.inv(tid, "invalid_encrypted_exception")
        c = u.int_in(d["corrupted_skipped"], 0, 1000000000)
        if c is None:
            return u.inv(tid, "invalid_corrupted_skipped")
        a = u.int_in(d["unaccounted_custodian_messages"], 0, 1000000000)
        if a is None:
            return u.inv(tid, "invalid_unaccounted_custodian_messages")
        if a != 0:
            return u.inv(tid, "unaccounted_messages")
        sum_ok = e + s + c
        if sum_ok != t:
            return u.inv(tid, "count_mismatch")
        return {
            "task_id": tid,
            "status": "valid",
            "container_total_items": t,
            "extracted_count": e,
            "encrypted_exception": s,
            "corrupted_skipped": c,
            "accounted_total": sum_ok,
            "unaccounted_custodian_messages": a,
            "reconciled": True,
        }

    def fn_check_cite(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        for key in d:
            if not isinstance(key, str) or key not in ("state", "year", "court", "case_number", "paragraph", "reporter_cite"):
                return u.inv(tid, "unknown_field")
        miss = [k for k in ("state", "year", "court", "case_number", "paragraph", "reporter_cite") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        st = d["state"]
        if not isinstance(st, str) or not (st == "OK" or st == "WI" or st == "LA" or st == "ND" or st == "SD" or st == "MT"):
            return u.inv(tid, "unsupported_state")
        ct = d["court"]
        if not isinstance(ct, str) or not (ct == "supreme" or ct == "appeals" or ct == "criminal"):
            return u.inv(tid, "invalid_court")
        table = {
            ("OK", "supreme"): "OK",
            ("OK", "criminal"): "OK CR",
            ("OK", "appeals"): "OK CIV APP",
            ("WI", "supreme"): "WI",
            ("WI", "appeals"): "WI App",
            ("LA", "supreme"): "LA",
            ("LA", "appeals"): "LA App",
            ("ND", "supreme"): "ND",
            ("ND", "appeals"): "ND App",
            ("SD", "supreme"): "SD",
            ("SD", "appeals"): "SD App",
            ("MT", "supreme"): "MT",
            ("MT", "appeals"): "MT App",
        }
        if (st, ct) not in table:
            return u.inv(tid, "unsupported_state_court")
        cc = table[(st, ct)]
        yr = u.int_in(d["year"], 1800, 2100)
        if yr is None:
            return u.inv(tid, "invalid_year")
        cn = u.int_in(d["case_number"], 1, 9999999)
        if cn is None:
            return u.inv(tid, "invalid_case_number")
        pg = u.int_in(d["paragraph"], 1, 99999)
        if pg is None:
            return u.inv(tid, "invalid_paragraph")
        rc = d["reporter_cite"]
        if not isinstance(rc, str) or not rc.strip() or len(rc) > 120:
            return u.inv(tid, "invalid_reporter_cite")
        return {
            "task_id": tid,
            "status": "valid",
            "state": st,
            "year": yr,
            "court": ct,
            "case_number": cn,
            "paragraph": pg,
            "court_code": cc,
            "neutral_cite": f"{yr} {cc} {cn}, \u00b6 {pg}",
        }

    def fn_check_publicity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        for key in d:
            if not isinstance(key, str) or key not in ("clause_text", "logo_opt_mode", "approval_required", "guidelines_followed", "revocation_notice_days"):
                return u.inv(tid, "unknown_field")
        fields = ("clause_text", "logo_opt_mode", "approval_required", "guidelines_followed", "revocation_notice_days")
        miss = [k for k in fields if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        body = d["clause_text"]
        if not isinstance(body, str) or not body.strip() or len(body) > 500:
            return u.inv(tid, "invalid_clause_text")
        lm = d["logo_opt_mode"]
        if not isinstance(lm, str) or not (lm == "opt_in" or lm == "opt_out"):
            return u.inv(tid, "invalid_logo_opt_mode")
        ar = d["approval_required"]
        if not isinstance(ar, bool):
            return u.inv(tid, "invalid_approval_required")
        gf = d["guidelines_followed"]
        if not isinstance(gf, bool):
            return u.inv(tid, "invalid_guidelines_followed")
        nd = u.int_in(d["revocation_notice_days"], 0, 365)
        if nd is None:
            return u.inv(tid, "invalid_revocation_notice_days")
        return {
            "task_id": tid,
            "status": "valid",
            "logo_opt_mode": lm,
            "written_approval_required": ar,
            "guidelines_compliant": gf,
            "revocation_notice_days": nd,
            "grounding_quote": body,
        }

    CHECK_FNS = {
        "leg-prosecution-estoppel-log": fn_check_estoppel,
        "leg-psa-rate-card-extract": fn_check_psa,
        "leg-pst-mbox-ingest-reconcile": fn_check_pst,
        "leg-public-domain-neutral-cite": fn_check_cite,
        "leg-publicity-logo-rights": fn_check_publicity,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "LLC Operating Agreement waterfall tiers + cash available to K-1 split": "leg-llc-waterfall-distrib",
  "LOI / Term Sheet text to binding vs non-binding clause separation JSON": "leg-loi-binding-clause-split",
  "M&A Funds Flow Memo + cap table payout CSV to zero-cent wire tie-out": "leg-ma-closing-funds-flow",
  "M&A Merger Agreement Reps + Disclosure Schedules + VDR index to audit": "leg-ma-disclosure-sched-xref",
  "M&A earnout agreement formula + post-close GAAP revenue CSV to payout": "leg-ma-earnout-kpi-tieout",
  "Minor content-removal tickets CSV to CA B&P 22581 / AADC compliance JSON": "leg-minor-eraser-button-sla",
  "Corporate minute book index + equity/contract log to missing-consent QA": "leg-minute-book-gap-audit",
  "UFED/iMessage SMS extraction CSV + media folder to handle & hash audit": "leg-mobile-sms-media-audit",
  "Renewal opt-out tracker + termination letter drafts to timely-notice audit": "leg-most-favored-termination",
  "MSA preamble & footer text to legal entity & execution-date JSON": "leg-msa-header-party-extract",
  "Termination & Release agreement text to cutoff, settlement & survival JSON": "leg-mutual-termination-release",
  "Production NATIVES folder + slip-sheet PDF list to Bates-hash bijection": "leg-native-slipsheet-parity",
  "NDA confidentiality definition to 5 standard exception prongs audit JSON": "leg-nda-five-exceptions-audit",
  "NDA text to one-way vs mutual scope, survival & residual-IP JSON": "leg-nda-mutual-classifier",
  "Rounds R1-R4 redline summaries to net give/get concession ledger CSV": "leg-negotiation-concession-log",
  "Office-action amendment markup pairs to claim-scope narrowing ledger": "leg-prosecution-estoppel-log",
  "Professional services agreement text to role rate-card & T&E cap JSON": "leg-psa-rate-card-extract",
  "PST/MBOX export manifest + processing exception log to item-count tie-out": "leg-pst-mbox-ingest-reconcile",
  "State reporter cites + paragraph numbers to medium-neutral format": "leg-public-domain-neutral-cite",
  "Publicity clause text to logo-use opt-in, approval & revocation JSON": "leg-publicity-logo-rights"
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
