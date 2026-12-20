#!/usr/bin/env python3
"""Deterministic renderer for leg-llc-waterfall-distrib."""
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
    def fn_render_llc(tid, d, u):
        cap = u.int_in(d.get("cap"), 0, 10**15)
        rate = u.int_in(d.get("rate_bps"), 0, 10000)
        days = u.int_in(d.get("days"), 0, 36500)
        cash = u.int_in(d.get("cash"), 0, 10**15)
        cb = u.int_in(d.get("catch_bps"), 0, 10000)
        carry = u.int_in(d.get("carry_bps"), 0, 9999)
        if cap is None or rate is None or days is None or cash is None or cb is None or carry is None:
            return u.inv(tid, "bad_num")
        roc = cap if cash >= cap else cash
        rem = cash - roc
        pref_due = u.div_he(cap * rate * days, 3650000)
        pref_paid = pref_due if rem >= pref_due else rem
        rem -= pref_paid
        full_catch = u.div_he(pref_paid * carry, 10000 - carry)
        catch_due = u.div_he(full_catch * cb, 10000)
        catch_paid = catch_due if rem >= catch_due else rem
        rem -= catch_paid
        gp_res = u.div_he(rem * carry, 10000)
        lp_res = rem - gp_res
        lp_total = roc + pref_paid + lp_res
        gp_total = catch_paid + gp_res
        return {
            "task_id": tid,
            "status": "valid",
            "return_of_capital_cents": roc,
            "preferred_return_cents": pref_paid,
            "gp_catchup_cents": catch_paid,
            "lp_residual_cents": lp_res,
            "gp_residual_cents": gp_res,
            "lp_total_cents": lp_total,
            "gp_total_cents": gp_total,
            "total_distributed_cents": lp_total + gp_total,
        }

    def fn_render_loi(tid, d, u):
        doc = u.str_id(d.get("doc"), 40)
        secs = d.get("sections")
        if doc is None:
            return u.inv(tid, "bad_id")
        if type(secs) is not list or not secs or len(secs) > 20:
            return u.inv(tid, "bad_secs")
        bind = ("exclusivity", "no_shop", "confidentiality", "breakup_fee", "governing_law")
        nonb = ("price", "valuation", "timeline", "diligence", "financing", "closing", "structure")
        b_out = []
        n_out = []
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
                b_out.append(row)
            elif topic in nonb:
                n_out.append(row)
            else:
                return u.inv(tid, "bad_topic")
        return {
            "task_id": tid,
            "status": "valid",
            "doc": doc,
            "binding_count": len(b_out),
            "non_binding_count": len(n_out),
            "binding": b_out,
            "non_binding": n_out,
        }

    def fn_render_funds(tid, d, u):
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
        adjusted = price + wc - debt + cash
        net = adjusted - exp - escrow
        var = net - wires
        return {
            "task_id": tid,
            "status": "valid",
            "adjusted_price_cents": adjusted,
            "net_available_cents": net,
            "wires_total_cents": wires,
            "variance_cents": var,
            "tied": var == 0,
            "payout_count": len(pays),
        }

    def fn_render_sched(tid, d, u):
        reps_raw = d.get("reps")
        sched_raw = d.get("schedules")
        vdr_raw = d.get("vdr_ids")
        if type(reps_raw) is not list or not reps_raw or len(reps_raw) > 50:
            return u.inv(tid, "bad_ref")
        if type(vdr_raw) is not list or not vdr_raw or len(vdr_raw) > 100:
            return u.inv(tid, "bad_ref")
        if type(sched_raw) is not list or not sched_raw or len(sched_raw) > 100:
            return u.inv(tid, "bad_ref")
        tbd = 0
        reps = []
        seen = set()
        for x in reps_raw:
            s = u.str_id(x, 16)
            if s is None:
                return u.inv(tid, "bad_ref")
            if s in seen:
                return u.inv(tid, "dup_ref")
            seen.add(s)
            reps.append(s)
            if s == "TBD":
                tbd += 1
        vdrs = []
        vseen = set()
        for x in vdr_raw:
            s = u.str_id(x, 16)
            if s is None:
                return u.inv(tid, "bad_ref")
            if s in vseen:
                return u.inv(tid, "dup_ref")
            vseen.add(s)
            vdrs.append(s)
            if s == "TBD":
                tbd += 1
        pairs = []
        for item in sched_raw:
            if type(item) is not dict or len(item) != 2:
                return u.inv(tid, "bad_ref")
            r = u.str_id(item.get("rep"), 16)
            v = u.str_id(item.get("vdr"), 16)
            if r is None or v is None:
                return u.inv(tid, "bad_ref")
            pairs.append((r, v))
            if r == "TBD":
                tbd += 1
            if v == "TBD":
                tbd += 1
        rep_set = set(reps)
        vdr_set = set(vdrs)
        covered = set()
        used_reps = set()
        used_vdrs = set()
        for r, v in pairs:
            used_reps.add(r)
            used_vdrs.add(v)
            if r in rep_set and v in vdr_set and r != "TBD" and v != "TBD":
                covered.add(r)
        missing = sorted(rep_set - covered)
        unknown_r = sorted(used_reps - rep_set)
        unknown_v = sorted(used_vdrs - vdr_set)
        clean = not missing and not unknown_r and not unknown_v and tbd == 0 and len(covered) == len(rep_set)
        return {
            "task_id": tid,
            "status": "valid",
            "rep_count": len(reps),
            "schedule_count": len(pairs),
            "covered_count": len(covered),
            "missing_reps": missing,
            "unknown_reps": unknown_r,
            "unknown_vdrs": unknown_v,
            "tbd_count": tbd,
            "clean": clean,
        }

    def fn_render_earnout(tid, d, u):
        low = u.int_in(d.get("low"), 0, 10**15)
        high = u.int_in(d.get("high"), 1, 10**15)
        maxp = u.int_in(d.get("max"), 1, 10**15)
        hold = u.int_in(d.get("hold"), 0, 10**15)
        if low is None or high is None or maxp is None or hold is None:
            return u.inv(tid, "bad_num")
        if low >= high:
            return u.inv(tid, "bad_band")
        total = 0
        qcount = 0
        if "revenues_csv" in d:
            rows = u.parse_csv(d.get("revenues_csv"), ("p", "rev", "ok"), 50)
            if rows is None:
                return u.inv(tid, "bad_csv")
            if not rows:
                return u.inv(tid, "bad_rev")
            for r in rows:
                p = u.str_id(r[0], 16)
                rev = u.csv_int(r[1], 0, 10**15)
                ok = u.csv_bool(r[2])
                if p is None or rev is None or ok is None:
                    return u.inv(tid, "bad_rev")
                if ok:
                    total += rev
                    qcount += 1
        else:
            js = d.get("revenues")
            if type(js) is not list or not js or len(js) > 50:
                return u.inv(tid, "bad_rev")
            for item in js:
                if type(item) is not dict or len(item) != 3:
                    return u.inv(tid, "bad_rev")
                p = u.str_id(item.get("p"), 16)
                rev = u.int_in(item.get("rev"), 0, 10**15)
                ok = item.get("ok")
                if p is None or rev is None or type(ok) is not bool:
                    return u.inv(tid, "bad_rev")
                if ok:
                    total += rev
                    qcount += 1
        if total <= low:
            gross = 0
        elif total >= high:
            gross = maxp
        else:
            gross = u.div_he((total - low) * maxp, high - low)
        used = hold if hold <= gross else gross
        net = gross - used
        return {
            "task_id": tid,
            "status": "valid",
            "total_revenue_cents": total,
            "qualified_periods": qcount,
            "gross_earnout_cents": gross,
            "holdback_applied_cents": used,
            "net_payout_cents": net,
        }

    RENDER_FNS = {
        "leg-llc-waterfall-distrib": fn_render_llc,
        "leg-loi-binding-clause-split": fn_render_loi,
        "leg-ma-closing-funds-flow": fn_render_funds,
        "leg-ma-disclosure-sched-xref": fn_render_sched,
        "leg-ma-earnout-kpi-tieout": fn_render_earnout,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_minor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        raw = d.get("tickets_csv")
        jt = d.get("tickets")
        if raw is None and jt is None:
            return u.need(tid, ["tickets_csv"])
        hdr = ("ticket_id", "minor_registered", "removed", "notice_logged", "age_verified")
        rows = []
        if raw is not None:
            if type(raw) is not str:
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, hdr)
            if parsed is None or not isinstance(parsed, list):
                return u.inv(tid, "bad_csv")
            if not parsed:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_csv")
                a = u.str_id(r[0], 80)
                b = u.csv_bool(r[1])
                c = u.csv_bool(r[2])
                e = u.csv_bool(r[3])
                f = u.csv_bool(r[4])
                if a is None or b is None or c is None or e is None or f is None:
                    return u.inv(tid, "bad_ticket")
                rows.append({"ticket_id": a, "minor_registered": b, "removed": c, "notice_logged": e, "age_verified": f, "compliant": bool(b and c and e and f)})
        else:
            if type(jt) is not list or not jt or len(jt) > 50:
                return u.inv(tid, "bad_tickets")
            for it in jt:
                if type(it) is not dict:
                    return u.inv(tid, "bad_ticket")
                a = u.str_id(it.get("ticket_id"), 80)
                b = it.get("minor_registered")
                c = it.get("removed")
                e = it.get("notice_logged")
                f = it.get("age_verified")
                if a is None or type(b) is not bool or type(c) is not bool or type(e) is not bool or type(f) is not bool:
                    return u.inv(tid, "bad_ticket")
                rows.append({"ticket_id": a, "minor_registered": b, "removed": c, "notice_logged": e, "age_verified": f, "compliant": bool(b and c and e and f)})
        cnt = sum(1 for x in rows if x["compliant"])
        return {"task_id": tid, "status": "valid", "tickets": rows, "compliant_count": cnt, "all_compliant": cnt == len(rows)}

    def fn_render_minute(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("events", "consents") if d.get(k) is None]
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

    def fn_render_sms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        raw = d.get("messages_csv")
        jm = d.get("messages")
        av = d.get("available_hashes")
        missing = []
        if raw is None and jm is None:
            missing.append("messages_csv")
        if av is None:
            missing.append("available_hashes")
        if missing:
            return u.need(tid, missing)
        if type(av) is not list:
            return u.inv(tid, "bad_hashes")
        hs = []
        for h in av:
            v = u.str_id(h, 80)
            if v is None:
                return u.inv(tid, "bad_hashes")
            hs.append(v)
        hset = set(hs)
        def norm(x):
            if type(x) is not str:
                return None
            s = x.strip()
            if not s:
                return None
            digs = []
            for ch in s:
                if ch in "0123456789":
                    digs.append(ch)
                elif ch in "+-(). ":
                    pass
                else:
                    return None
            dg = "".join(digs)
            if len(dg) == 10:
                dg = "1" + dg
            if len(dg) < 11 or len(dg) > 15:
                return None
            return "+" + dg
        hdr = ("msg_id", "sender", "handle", "group_id", "attachment_hash")
        msgs = []
        if raw is not None:
            if type(raw) is not str:
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, hdr)
            if parsed is None or not isinstance(parsed, list):
                return u.inv(tid, "bad_csv")
            if not parsed:
                return u.inv(tid, "bad_csv")
            for r in parsed:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_csv")
                mid = u.csv_int(r[0], 0, 999999)
                snd = norm(r[1])
                hnd = norm(r[2])
                grp = u.str_id(r[3], 80)
                ah = r[4]
                if type(ah) is not str:
                    return u.inv(tid, "bad_message")
                if ah != "":
                    ah = u.str_id(ah, 80)
                    if ah is None:
                        return u.inv(tid, "bad_message")
                if mid is None or snd is None or hnd is None or grp is None:
                    return u.inv(tid, "bad_message")
                msgs.append({"msg_id": mid, "sender_e164": snd, "handle_e164": hnd, "group_id": grp, "attachment_hash": ah})
        else:
            if type(jm) is not list or not jm or len(jm) > 50:
                return u.inv(tid, "bad_messages")
            for it in jm:
                if type(it) is not dict:
                    return u.inv(tid, "bad_message")
                mid = u.int_in(it.get("msg_id"), 0, 999999)
                snd = norm(it.get("sender"))
                hnd = norm(it.get("handle"))
                grp = u.str_id(it.get("group_id"), 80)
                ah = it.get("attachment_hash")
                if type(ah) is not str:
                    return u.inv(tid, "bad_message")
                if ah != "":
                    ah = u.str_id(ah, 80)
                    if ah is None:
                        return u.inv(tid, "bad_message")
                if mid is None or snd is None or hnd is None or grp is None:
                    return u.inv(tid, "bad_message")
                msgs.append({"msg_id": mid, "sender_e164": snd, "handle_e164": hnd, "group_id": grp, "attachment_hash": ah})
        okh = True
        for m in msgs:
            if m["attachment_hash"] != "" and m["attachment_hash"] not in hset:
                okh = False
        by = {}
        for m in msgs:
            by.setdefault(m["group_id"], []).append(m["msg_id"])
        cont = True
        for g in by:
            ids = sorted(by[g])
            for i in range(1, len(ids)):
                if ids[i] != ids[i - 1] + 1:
                    cont = False
        return {"task_id": tid, "status": "valid", "messages": msgs, "hashes_ok": okh, "membership_continuous": cont, "ok": bool(okh and cont)}

    def fn_render_term(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("contract_method", "draft_method", "contract_recipient", "draft_recipient", "deadline", "notice_date")
        missing = [k for k in req if d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        cm = d.get("contract_method")
        dm = d.get("draft_method")
        cr = d.get("contract_recipient")
        dr = d.get("draft_recipient")
        dl = d.get("deadline")
        nd = d.get("notice_date")
        if cm not in ("email", "certified_mail") or dm not in ("email", "certified_mail"):
            return u.inv(tid, "bad_method")
        if type(cr) is not str or type(dr) is not str or cr.strip() == "" or dr.strip() == "":
            return u.inv(tid, "bad_recipient")
        cr2 = u.str_id(cr, 120)
        dr2 = u.str_id(dr, 120)
        if cr2 is None or dr2 is None:
            return u.inv(tid, "bad_recipient")
        dd = u.parse_date(dl)
        ndd = u.parse_date(nd)
        if dd is None or ndd is None:
            return u.inv(tid, "bad_date")
        mm = cm == dm
        rm = cr2 == dr2
        timely = ndd <= dd
        return {"task_id": tid, "status": "valid", "contract_recipient": cr2, "draft_recipient": dr2, "method_match": mm, "recipient_match": rm, "timely": timely, "compliant": bool(mm and rm and timely)}

    def fn_render_msa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        pre = d.get("preamble")
        foot = d.get("footer")
        missing = []
        if pre is None:
            missing.append("preamble")
        if foot is None:
            missing.append("footer")
        if missing:
            return u.need(tid, missing)
        if type(pre) is not str or type(foot) is not str:
            return u.inv(tid, "bad_text")
        def kv(text):
            out = {}
            for part in text.split(";"):
                if ":" not in part:
                    return None
                k, v = part.split(":", 1)
                k = k.strip().upper()
                v = v.strip()
                if k == "" or v == "" or k in out:
                    return None
                out[k] = v
            return out
        a = kv(pre)
        b = kv(foot)
        if a is None or b is None:
            return u.inv(tid, "bad_text")
        needk = ("ENTITY", "TYPE", "JURISDICTION", "NOTICE", "EFFECTIVE")
        if any(k not in a for k in needk) or "EXECUTED" not in b:
            return u.inv(tid, "bad_text")
        ent = u.str_id(a["ENTITY"], 120)
        typ = u.str_id(a["TYPE"], 80)
        jur = u.str_id(a["JURISDICTION"], 80)
        addr = u.str_id(a["NOTICE"], 160)
        if ent is None or typ is None or jur is None or addr is None:
            return u.inv(tid, "bad_text")
        if ent not in pre:
            return u.inv(tid, "bad_text")
        eff = u.parse_date(a["EFFECTIVE"])
        exe = u.parse_date(b["EXECUTED"])
        if eff is None or exe is None:
            return u.inv(tid, "bad_date")
        refs = {"entity": "preamble", "entity_type": "preamble", "jurisdiction": "preamble", "notice_address": "preamble", "effective_date": "preamble", "execution_date": "footer"}
        return {"task_id": tid, "status": "valid", "entity": ent, "entity_type": typ, "jurisdiction": jur, "notice_address": addr, "effective_date": eff.isoformat(), "execution_date": exe.isoformat(), "section_refs": refs}

    RENDER_FNS = {
        "leg-minor-eraser-button-sla": fn_render_minor,
        "leg-minute-book-gap-audit": fn_render_minute,
        "leg-mobile-sms-media-audit": fn_render_sms,
        "leg-most-favored-termination": fn_render_term,
        "leg-msa-header-party-extract": fn_render_msa,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_termination(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("effective_date", "settlement_cents", "release_scope", "survives_nda", "survives_indemnity")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        dt = u.parse_date(d.get("effective_date"))
        if dt is None:
            return u.inv(tid, "bad_date")
        cents = u.int_in(d.get("settlement_cents"), 0, 10**12)
        if cents is None:
            return u.inv(tid, "bad_cents")
        scope = u.str_id(d.get("release_scope"), 40)
        if scope not in ("mutual_general", "one_way", "limited"):
            return u.inv(tid, "bad_scope")
        sn = d.get("survives_nda")
        si = d.get("survives_indemnity")
        if type(sn) is not bool or type(si) is not bool:
            return u.inv(tid, "bad_bool")
        return {
            "task_id": tid, "status": "valid", "effective_date": dt.isoformat(),
            "settlement_cents": cents, "release_scope": scope,
            "survives_nda": sn, "survives_indemnity": si,
        }

    def fn_render_slipsheet(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("native_names", "native_bates", "native_hashes", "slip_bates")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        names = d.get("native_names")
        bates = d.get("native_bates")
        hashes = d.get("native_hashes")
        slip = d.get("slip_bates")
        if not isinstance(names, list) or not isinstance(bates, list) or not isinstance(hashes, list) or not isinstance(slip, list):
            return u.inv(tid, "bad_list")
        if len(names) == 0:
            return u.inv(tid, "bad_list")
        if len(names) != len(bates) or len(names) != len(hashes):
            return u.inv(tid, "length_mismatch")
        for x in names:
            if not isinstance(x, str) or not x.lower().endswith((".xlsx", ".csv", ".mp4")):
                return u.inv(tid, "bad_ext")
        clean_bates = []
        for x in bates:
            s = u.str_id(x, 80)
            if s is None:
                return u.inv(tid, "bad_type")
            clean_bates.append(s)
        clean_slip = []
        for x in slip:
            s = u.str_id(x, 80)
            if s is None:
                return u.inv(tid, "bad_type")
            clean_slip.append(s)
        hexchars = "0123456789abcdefABCDEF"
        for h in hashes:
            if not isinstance(h, str) or len(h) != 64 or any(c not in hexchars for c in h):
                return u.inv(tid, "bad_hash")
        if len(slip) != len(bates):
            return u.inv(tid, "bijection_fail")
        if len(set(clean_bates)) != len(clean_bates) or len(set(clean_slip)) != len(clean_slip):
            return u.inv(tid, "bijection_fail")
        if set(clean_bates) != set(clean_slip):
            return u.inv(tid, "bijection_fail")
        return {
            "task_id": tid, "status": "valid", "matched": len(clean_bates),
            "orphaned": 0, "bijection": True, "hash_valid": True,
        }

    def fn_render_nda_exceptions(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("nda_text", "quote", "public_domain", "prior_possession", "third_party_receipt", "independent_dev", "legal_order")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        text = d.get("nda_text")
        quote = d.get("quote")
        if not isinstance(text, str) or not text or not isinstance(quote, str) or not quote:
            return u.inv(tid, "bad_text")
        if quote not in text:
            return u.inv(tid, "ungrounded")
        flags = []
        for k in ("public_domain", "prior_possession", "third_party_receipt", "independent_dev", "legal_order"):
            v = d.get(k)
            if type(v) is not bool:
                return u.inv(tid, "bad_bool")
            flags.append(v)
        count = sum(1 for x in flags if x)
        return {
            "task_id": tid, "status": "valid", "grounded": True,
            "present_count": count, "all_present": count == 5,
            "public_domain": flags[0], "prior_possession": flags[1],
            "third_party_receipt": flags[2], "independent_dev": flags[3],
            "legal_order": flags[4],
        }

    def fn_render_nda_classifier(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("nda_type", "purpose_scope", "survival_years", "residuals", "return_trigger")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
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
        is_mutual = nt == "mutual"
        return {
            "task_id": tid, "status": "valid", "nda_type": nt,
            "is_mutual": is_mutual, "purpose_scope": ps,
            "survival_years": yrs, "residuals": res,
            "return_trigger": rt,
        }

    def fn_render_concession(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        rows = []
        jf = "rounds"
        cf = "rounds_csv"
        header = ("round", "clause", "stance", "give_cents", "get_cents", "approved")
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

    RENDER_FNS = {
        "leg-mutual-termination-release": fn_render_termination,
        "leg-native-slipsheet-parity": fn_render_slipsheet,
        "leg-nda-five-exceptions-audit": fn_render_nda_exceptions,
        "leg-nda-mutual-classifier": fn_render_nda_classifier,
        "leg-negotiation-concession-log": fn_render_concession,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_estoppel(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        allowed = ("claim_number", "amendment_markup")
        for key in d:
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("claim_number", "amendment_markup")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        claim = u.int_in(d["claim_number"], 1, 100000)
        if claim is None:
            return u.inv(tid, "invalid_claim_number")
        markup = d["amendment_markup"]
        if not isinstance(markup, str) or not markup.strip() or len(markup) > 2000:
            return u.inv(tid, "invalid_markup")
        parts = re.split(r"(</?(?:ins|del)>)", markup)
        active = None
        buf = []
        added = []
        deleted = []
        for part in parts:
            if part == "<ins>" or part == "<del>":
                if active is not None:
                    return u.inv(tid, "nested_markup")
                active = "ins" if part == "<ins>" else "del"
                buf = []
            elif part == "</ins>" or part == "</del>":
                closing = "ins" if part == "</ins>" else "del"
                if active is None or active != closing:
                    return u.inv(tid, "malformed_markup")
                text = "".join(buf).strip()
                if not text:
                    return u.inv(tid, "empty_markup")
                if "<" in text or ">" in text:
                    return u.inv(tid, "malformed_markup")
                if active == "ins":
                    added.append(text)
                else:
                    deleted.append(text)
                active = None
                buf = []
            else:
                if active is None:
                    if "<" in part or ">" in part:
                        return u.inv(tid, "malformed_markup")
                else:
                    buf.append(part)
        if active is not None:
            return u.inv(tid, "malformed_markup")
        if not added and not deleted:
            return u.inv(tid, "no_markup")
        return {
            "task_id": tid,
            "status": "valid",
            "claim_number": claim,
            "added_limitations": added,
            "deleted_terms": deleted,
            "added_count": len(added),
            "deleted_count": len(deleted),
            "narrowing": len(added) > 0,
        }

    def fn_render_psa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        allowed = ("role_title", "rate_basis", "rate_cents", "ot_multiplier_bp", "travel_cap_type", "travel_cap_value")
        for key in d:
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "unknown_field")
        req = ("role_title", "rate_basis", "rate_cents", "ot_multiplier_bp", "travel_cap_type", "travel_cap_value")
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        title = u.str_id(d["role_title"])
        if title is None:
            return u.inv(tid, "invalid_role_title")
        basis = d["rate_basis"]
        if not isinstance(basis, str) or basis not in ("hourly", "daily"):
            return u.inv(tid, "invalid_rate_basis")
        rate = u.int_in(d["rate_cents"], 1, 100000000)
        if rate is None:
            return u.inv(tid, "invalid_rate_cents")
        ot_bp = u.int_in(d["ot_multiplier_bp"], 10000, 30000)
        if ot_bp is None:
            return u.inv(tid, "invalid_overtime_multiplier")
        cap_type = d["travel_cap_type"]
        if not isinstance(cap_type, str) or cap_type not in ("percent", "dollar"):
            return u.inv(tid, "invalid_travel_cap_type")
        if cap_type == "percent":
            cap_val = u.int_in(d["travel_cap_value"], 0, 10000)
        else:
            cap_val = u.int_in(d["travel_cap_value"], 1, 100000000000)
        if cap_val is None:
            return u.inv(tid, "invalid_travel_cap_value")
        ot_rate = u.div_he(rate * ot_bp, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "role_title": title,
            "rate_basis": basis,
            "rate_cents": rate,
            "ot_multiplier_bp": ot_bp,
            "overtime_rate_cents": ot_rate,
            "travel_cap_type": cap_type,
            "travel_cap_value": cap_val,
        }

    def fn_render_pst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        allowed = ("container_total_items", "extracted_count", "encrypted_exception", "corrupted_skipped", "unaccounted_custodian_messages")
        for key in d:
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "unknown_field")
        req = allowed
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        total = u.int_in(d["container_total_items"], 0, 1000000000)
        if total is None:
            return u.inv(tid, "invalid_container_total_items")
        ext = u.int_in(d["extracted_count"], 0, 1000000000)
        if ext is None:
            return u.inv(tid, "invalid_extracted_count")
        enc = u.int_in(d["encrypted_exception"], 0, 1000000000)
        if enc is None:
            return u.inv(tid, "invalid_encrypted_exception")
        cor = u.int_in(d["corrupted_skipped"], 0, 1000000000)
        if cor is None:
            return u.inv(tid, "invalid_corrupted_skipped")
        unacc = u.int_in(d["unaccounted_custodian_messages"], 0, 1000000000)
        if unacc is None:
            return u.inv(tid, "invalid_unaccounted_custodian_messages")
        if unacc != 0:
            return u.inv(tid, "unaccounted_messages")
        accounted = ext + enc + cor
        if accounted != total:
            return u.inv(tid, "count_mismatch")
        return {
            "task_id": tid,
            "status": "valid",
            "container_total_items": total,
            "extracted_count": ext,
            "encrypted_exception": enc,
            "corrupted_skipped": cor,
            "accounted_total": accounted,
            "unaccounted_custodian_messages": unacc,
            "reconciled": True,
        }

    def fn_render_cite(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        allowed = ("state", "year", "court", "case_number", "paragraph", "reporter_cite")
        for key in d:
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "unknown_field")
        req = allowed
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        state = d["state"]
        if not isinstance(state, str) or state not in ("OK", "WI", "LA", "ND", "SD", "MT"):
            return u.inv(tid, "unsupported_state")
        court = d["court"]
        if not isinstance(court, str) or court not in ("supreme", "appeals", "criminal"):
            return u.inv(tid, "invalid_court")
        codes = {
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
        code = codes.get((state, court))
        if code is None:
            return u.inv(tid, "unsupported_state_court")
        year = u.int_in(d["year"], 1800, 2100)
        if year is None:
            return u.inv(tid, "invalid_year")
        num = u.int_in(d["case_number"], 1, 9999999)
        if num is None:
            return u.inv(tid, "invalid_case_number")
        para = u.int_in(d["paragraph"], 1, 99999)
        if para is None:
            return u.inv(tid, "invalid_paragraph")
        rc = d["reporter_cite"]
        if not isinstance(rc, str) or not rc.strip() or len(rc) > 120:
            return u.inv(tid, "invalid_reporter_cite")
        cite = f"{year} {code} {num}, \u00b6 {para}"
        return {
            "task_id": tid,
            "status": "valid",
            "state": state,
            "year": year,
            "court": court,
            "case_number": num,
            "paragraph": para,
            "court_code": code,
            "neutral_cite": cite,
        }

    def fn_render_publicity(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "payload_not_object")
        allowed = ("clause_text", "logo_opt_mode", "approval_required", "guidelines_followed", "revocation_notice_days")
        for key in d:
            if not isinstance(key, str) or key not in allowed:
                return u.inv(tid, "unknown_field")
        req = allowed
        missing = [k for k in req if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        text = d["clause_text"]
        if not isinstance(text, str) or not text.strip() or len(text) > 500:
            return u.inv(tid, "invalid_clause_text")
        mode = d["logo_opt_mode"]
        if not isinstance(mode, str) or mode not in ("opt_in", "opt_out"):
            return u.inv(tid, "invalid_logo_opt_mode")
        approval = d["approval_required"]
        if not isinstance(approval, bool):
            return u.inv(tid, "invalid_approval_required")
        guidelines = d["guidelines_followed"]
        if not isinstance(guidelines, bool):
            return u.inv(tid, "invalid_guidelines_followed")
        days = u.int_in(d["revocation_notice_days"], 0, 365)
        if days is None:
            return u.inv(tid, "invalid_revocation_notice_days")
        return {
            "task_id": tid,
            "status": "valid",
            "logo_opt_mode": mode,
            "written_approval_required": approval,
            "guidelines_compliant": guidelines,
            "revocation_notice_days": days,
            "grounding_quote": text,
        }

    RENDER_FNS = {
        "leg-prosecution-estoppel-log": fn_render_estoppel,
        "leg-psa-rate-card-extract": fn_render_psa,
        "leg-pst-mbox-ingest-reconcile": fn_render_pst,
        "leg-public-domain-neutral-cite": fn_render_cite,
        "leg-publicity-logo-rights": fn_render_publicity,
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
