#!/usr/bin/env python3
"""Deterministic renderer for med-caqh-provider-id-npi-link-audit."""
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
  "med-caqh-provider-id-npi-link-audit": "med-caqh-provider-id-npi-link-audit",
  "med-cc44-obs-to-inpatient-split": "med-cc44-obs-to-inpatient-split",
  "med-ccn-oscar-6char-facility-parse": "med-ccn-oscar-6char-facility-parse",
  "med-cdi-query-sla-aging-tracker": "med-cdi-query-sla-aging-tracker",
  "med-cdt-to-icd10cm-dental-dx-pair": "med-cdt-to-icd10cm-dental-dx-pair",
  "med-charge-lag-days-cutoff-audit": "med-charge-lag-days-cutoff-audit",
  "med-charity-eca-120-240-clock": "med-charity-eca-120-240-clock",
  "med-chart-deficiency-30d-cop-tracker": "med-chart-deficiency-30d-cop-tracker",
  "med-clinic-copay-pos-collection-tie": "med-clinic-copay-pos-collection-tie",
  "med-clinic-credit-card-merchant-tie": "med-clinic-credit-card-merchant-tie",
  "med-clinic-room-deposit-reconcile": "med-clinic-room-deposit-reconcile",
  "med-clinic-room-turnover-throughput": "med-clinic-room-turnover-throughput",
  "med-clinic-template-slot-capacity": "med-clinic-template-slot-capacity",
  "med-clinic-triage-inbox-sla-metrics": "med-clinic-triage-inbox-sla-metrics",
  "med-clinic-writeoff-approval-matrix": "med-clinic-writeoff-approval-matrix",
  "med-cpt-modifier-22-increased-proc": "med-cpt-modifier-22-increased-proc",
  "med-cpt-modifier-24-unrelated-em-audit": "med-cpt-modifier-24-unrelated-em-audit",
  "med-cpt-modifier-32-mandated-check": "med-cpt-modifier-32-mandated-check",
  "med-cpt-modifier-52-53-reduced-check": "med-cpt-modifier-52-53-reduced-check",
  "med-cpt-modifier-90-reference-lab": "med-cpt-modifier-90-reference-lab"
}
REQ_FIELDS = {
  "med-caqh-provider-id-npi-link-audit": [
    "caqh_id",
    "npi",
    "npi_status",
    "attest_date",
    "as_of"
  ],
  "med-cc44-obs-to-inpatient-split": [
    "orig_tob",
    "new_tob",
    "condition_code",
    "rev_code",
    "admit_date",
    "order_date",
    "convert_date",
    "discharge_date"
  ],
  "med-ccn-oscar-6char-facility-parse": [
    "ccn"
  ],
  "med-cdi-query-sla-aging-tracker": [
    "queries",
    "as_of",
    "sla_days"
  ],
  "med-cdt-to-icd10cm-dental-dx-pair": [
    "claim_type",
    "lines"
  ],
  "med-charge-lag-days-cutoff-audit": [
    "entries"
  ],
  "med-charity-eca-120-240-clock": [
    "statement_date",
    "as_of_date"
  ],
  "med-chart-deficiency-30d-cop-tracker": [
    "as_of_date",
    "records"
  ],
  "med-clinic-copay-pos-collection-tie": [
    "appointments",
    "receipts"
  ],
  "med-clinic-credit-card-merchant-tie": [
    "receipts",
    "settlements"
  ],
  "med-clinic-room-deposit-reconcile": [
    "deposit_cents",
    "responsibility_cents"
  ],
  "med-clinic-room-turnover-throughput": [
    "arrive",
    "intake_start",
    "intake_end",
    "provider_start",
    "provider_end",
    "out"
  ],
  "med-clinic-template-slot-capacity": [
    "session_minutes",
    "slot_minutes"
  ],
  "med-clinic-triage-inbox-sla-metrics": [
    "priority",
    "created_day",
    "created_hour",
    "closed_day",
    "closed_hour"
  ],
  "med-clinic-writeoff-approval-matrix": [
    "reason_code",
    "amount_cents",
    "role"
  ],
  "med-cpt-modifier-22-increased-proc": [
    "claim_type",
    "pwk",
    "pct",
    "mins",
    "note"
  ],
  "med-cpt-modifier-24-unrelated-em-audit": [
    "mod",
    "edx",
    "sdx",
    "day",
    "win"
  ],
  "med-cpt-modifier-32-mandated-check": [
    "mod",
    "ctype",
    "doc",
    "cpt"
  ],
  "med-cpt-modifier-52-53-reduced-check": [
    "mod",
    "ct",
    "cpt"
  ],
  "med-cpt-modifier-90-reference-lab": [
    "mod",
    "bill",
    "ref"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "med-caqh-provider-id-npi-link-audit": [
    "as_of",
    "attest_date",
    "caqh_id",
    "dea",
    "npi",
    "npi_status"
  ],
  "med-cc44-obs-to-inpatient-split": [
    "admit_date",
    "condition_code",
    "convert_date",
    "discharge_date",
    "new_tob",
    "order_date",
    "orig_tob",
    "rev_code"
  ],
  "med-ccn-oscar-6char-facility-parse": [
    "ccn"
  ],
  "med-cdi-query-sla-aging-tracker": [
    "as_of",
    "queries",
    "queries_csv",
    "sla_days"
  ],
  "med-cdt-to-icd10cm-dental-dx-pair": [
    "claim_type",
    "lines"
  ],
  "med-charge-lag-days-cutoff-audit": [
    "entries",
    "entries_csv"
  ],
  "med-charity-eca-120-240-clock": [
    "as_of_date",
    "notice_sent_date",
    "statement_date"
  ],
  "med-chart-deficiency-30d-cop-tracker": [
    "as_of_date",
    "records"
  ],
  "med-clinic-copay-pos-collection-tie": [
    "appointments",
    "receipts"
  ],
  "med-clinic-credit-card-merchant-tie": [
    "receipts",
    "settlements"
  ],
  "med-clinic-room-deposit-reconcile": [
    "deposit_cents",
    "responsibility_cents"
  ],
  "med-clinic-room-turnover-throughput": [
    "arrive",
    "intake_end",
    "intake_start",
    "out",
    "provider_end",
    "provider_start"
  ],
  "med-clinic-template-slot-capacity": [
    "session_minutes",
    "slot_minutes"
  ],
  "med-clinic-triage-inbox-sla-metrics": [
    "closed_day",
    "closed_hour",
    "created_day",
    "created_hour",
    "priority"
  ],
  "med-clinic-writeoff-approval-matrix": [
    "amount_cents",
    "reason_code",
    "role"
  ],
  "med-cpt-modifier-22-increased-proc": [
    "claim_type",
    "mins",
    "note",
    "pct",
    "pwk"
  ],
  "med-cpt-modifier-24-unrelated-em-audit": [
    "day",
    "edx",
    "mod",
    "sdx",
    "win"
  ],
  "med-cpt-modifier-32-mandated-check": [
    "cpt",
    "ctype",
    "doc",
    "mod"
  ],
  "med-cpt-modifier-52-53-reduced-check": [
    "cpt",
    "ct",
    "mod"
  ],
  "med-cpt-modifier-90-reference-lab": [
    "bill",
    "mod",
    "ref"
  ]
}.items()}
CSV_MODES = {
  "med-cdi-query-sla-aging-tracker": [
    "queries",
    "queries_csv"
  ],
  "med-charge-lag-days-cutoff-audit": [
    "entries",
    "entries_csv"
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
    def fn_render_caqh(tid, d, u):
        caqh = d.get("caqh_id")
        if type(caqh) is not str or len(caqh) != 8 or any(c < "0" or c > "9" for c in caqh):
            return u.inv(tid, "bad_caqh")
        npi = d.get("npi")
        if type(npi) is not str or len(npi) != 10 or any(c < "0" or c > "9" for c in npi):
            return u.inv(tid, "bad_npi")
        s = 0
        for i, ch in enumerate(reversed("80840" + npi)):
            v = ord(ch) - 48
            if i % 2 == 1:
                v *= 2
                if v > 9:
                    v -= 9
            s += v
        if s % 10 != 0:
            return u.inv(tid, "bad_npi")
        st = d.get("npi_status")
        if type(st) is not str or st not in ("active", "inactive"):
            return u.inv(tid, "bad_status")
        if st != "active":
            return u.inv(tid, "npi_off")
        att = u.parse_date(d.get("attest_date"))
        as_of = u.parse_date(d.get("as_of"))
        if att is None or as_of is None:
            return u.inv(tid, "bad_date")
        if att > as_of:
            return u.inv(tid, "future_att")
        age = (as_of - att).days
        if age > 120:
            return u.inv(tid, "stale_att")
        dea = d.get("dea")
        dea_out = ""
        dea_ok = False
        if dea is not None:
            if type(dea) is not str or len(dea) != 9:
                return u.inv(tid, "bad_dea")
            if not all("A" <= c <= "Z" for c in dea[:2]) or not all("0" <= c <= "9" for c in dea[2:]):
                return u.inv(tid, "bad_dea")
            dg = dea[2:]
            chk = (int(dg[0]) + int(dg[2]) + int(dg[4]) + 2 * (int(dg[1]) + int(dg[3]) + int(dg[5]))) % 10
            if chk != int(dg[6]):
                return u.inv(tid, "bad_dea")
            dea_out = dea
            dea_ok = True
        return {"task_id": tid, "status": "valid", "caqh_id": caqh, "npi": npi,
                "attest_age_days": age, "attest_fresh": True, "dea": dea_out, "dea_ok": dea_ok}

    def fn_render_cc44(tid, d, u):
        if d.get("orig_tob") != "0111" or type(d.get("orig_tob")) is not str:
            return u.inv(tid, "bad_tob")
        if d.get("new_tob") != "0131" or type(d.get("new_tob")) is not str:
            return u.inv(tid, "bad_tob")
        if d.get("condition_code") != "44" or type(d.get("condition_code")) is not str:
            return u.inv(tid, "bad_cc")
        rev = d.get("rev_code")
        if type(rev) is not str or len(rev) != 4 or rev[:2] != "01" or any(c < "0" or c > "9" for c in rev):
            return u.inv(tid, "bad_rev")
        ad = u.parse_date(d.get("admit_date"))
        od = u.parse_date(d.get("order_date"))
        cd = u.parse_date(d.get("convert_date"))
        dd = u.parse_date(d.get("discharge_date"))
        if ad is None or od is None or cd is None or dd is None:
            return u.inv(tid, "bad_date")
        if not (ad <= od <= cd <= dd):
            return u.inv(tid, "bad_order")
        return {"task_id": tid, "status": "valid", "orig_tob": "0111", "converted_tob": "0131",
                "condition_code": "44", "rev_before": rev, "rev_after": "0762",
                "order_date": od.isoformat(), "conversion_date": cd.isoformat(),
                "stay_days": (cd - ad).days, "room_board_adjusted": True}

    def fn_render_ccn(tid, d, u):
        ccn = d.get("ccn")
        if type(ccn) is not str or len(ccn) != 6 or any(c < "0" or c > "9" for c in ccn):
            return u.inv(tid, "bad_ccn")
        st = int(ccn[:2])
        num = int(ccn[2:])
        if st < 1 or st > 99:
            return u.inv(tid, "bad_state")
        if 1 <= num <= 879:
            ft = "acute"
        elif 1300 <= num <= 1399:
            ft = "cah"
        elif 4000 <= num <= 4499:
            ft = "psych"
        elif 5000 <= num <= 6499:
            ft = "snf"
        elif 7000 <= num <= 9999:
            ft = "hha"
        else:
            return u.inv(tid, "bad_range")
        return {"task_id": tid, "status": "valid", "ccn": ccn, "state_code": ccn[:2],
                "provider_num": num, "facility_type": ft}

    def fn_render_cdi(tid, d, u):
        as_of = u.parse_date(d.get("as_of"))
        if as_of is None:
            return u.inv(tid, "bad_date")
        sla = u.int_in(d.get("sla_days"), 1, 10)
        if sla is None:
            return u.inv(tid, "bad_sla")
        hdr = ("q", "s", "a", "d0", "d1", "w0", "w1", "r0", "r1")
        csv_mode = "queries" not in d
        if csv_mode:
            rows = u.parse_csv(d.get("queries_csv"), hdr, max_rows=50)
            if rows is None:
                return u.inv(tid, "bad_csv")
        else:
            rows = d.get("queries")
            if type(rows) is not list or not (1 <= len(rows) <= 50):
                return u.inv(tid, "bad_rows")
        seen = set()
        breached = []
        n = open_c = ans_c = ans_over = tw = tr = 0
        for r in rows:
            if csv_mode:
                if type(r) is not list or len(r) != 9 or any(type(c) is not str for c in r):
                    return u.inv(tid, "bad_row")
                qid = u.str_id(r[0], 40)
                sent = u.parse_date(r[1])
                ans_s = r[2]
                drg0 = u.csv_int(r[3], 1, 999)
                w0 = u.csv_int(r[5], 0, 500000)
                r0 = u.csv_int(r[7], 0, 1000000000)
                if ans_s == "":
                    ans = None
                    if r[4] != "" or r[6] != "" or r[8] != "":
                        return u.inv(tid, "bad_row")
                    drg1 = w1 = r1 = 0
                else:
                    ans = u.parse_date(ans_s)
                    drg1 = u.csv_int(r[4], 1, 999)
                    w1 = u.csv_int(r[6], 0, 500000)
                    r1 = u.csv_int(r[8], 0, 1000000000)
                    if ans is None or drg1 is None or w1 is None or r1 is None:
                        return u.inv(tid, "bad_date" if ans is None else "bad_num")
            else:
                if type(r) is not dict or set(r.keys()) != {"q", "s", "a", "d0", "d1", "w0", "w1", "r0", "r1"}:
                    return u.inv(tid, "bad_row")
                qid = u.str_id(r.get("q"), 40)
                sent = u.parse_date(r.get("s"))
                ans_s = r.get("a")
                if type(ans_s) is not str:
                    return u.inv(tid, "bad_row")
                drg0 = u.int_in(r.get("d0"), 1, 999)
                w0 = u.int_in(r.get("w0"), 0, 500000)
                r0 = u.int_in(r.get("r0"), 0, 1000000000)
                if ans_s == "":
                    ans = None
                    if (type(r.get("d1")) is not int or r.get("d1") != 0 or type(r.get("w1")) is not int
                            or r.get("w1") != 0 or type(r.get("r1")) is not int or r.get("r1") != 0):
                        return u.inv(tid, "bad_row")
                    drg1 = w1 = r1 = 0
                else:
                    ans = u.parse_date(ans_s)
                    drg1 = u.int_in(r.get("d1"), 1, 999)
                    w1 = u.int_in(r.get("w1"), 0, 500000)
                    r1 = u.int_in(r.get("r1"), 0, 1000000000)
                    if ans is None or drg1 is None or w1 is None or r1 is None:
                        return u.inv(tid, "bad_date" if ans is None else "bad_num")
            if qid is None:
                return u.inv(tid, "bad_row")
            if sent is None:
                return u.inv(tid, "bad_date")
            if drg0 is None or w0 is None or r0 is None:
                return u.inv(tid, "bad_num")
            if qid in seen:
                return u.inv(tid, "dup_qid")
            seen.add(qid)
            if sent > as_of:
                return u.inv(tid, "bad_date")
            if ans is None:
                open_c += 1
                days = 0
                cur = sent
                while cur < as_of:
                    cur = type(cur).fromordinal(cur.toordinal() + 1)
                    if cur.weekday() < 5:
                        days += 1
                if days > sla:
                    breached.append(qid)
            else:
                if ans < sent or ans > as_of:
                    return u.inv(tid, "bad_date")
                ans_c += 1
                days = 0
                cur = sent
                while cur < ans:
                    cur = type(cur).fromordinal(cur.toordinal() + 1)
                    if cur.weekday() < 5:
                        days += 1
                if days > sla:
                    ans_over += 1
                tw += w1 - w0
                tr += r1 - r0
            n += 1
        return {"task_id": tid, "status": "valid", "total": n, "open": open_c,
                "answered": ans_c, "breached_open": len(breached), "answered_over_sla": ans_over,
                "breached_qids": sorted(breached), "delta_weight_total": tw,
                "delta_rev_cents_total": tr,
                "avg_weight_delta": u.div_he(tw, ans_c) if ans_c else 0,
                "avg_rev_delta_cents": u.div_he(tr, ans_c) if ans_c else 0}

    def fn_render_cdt(tid, d, u):
        ctype = d.get("claim_type")
        if type(ctype) is not str or ctype not in ("medical", "dental"):
            return u.inv(tid, "bad_type")
        lines = d.get("lines")
        if type(lines) is not list or not (1 <= len(lines) <= 20):
            return u.inv(tid, "bad_lines")
        required = ctype == "medical"
        n = covered = 0
        cdts = []
        for line in lines:
            if type(line) is not dict or set(line.keys()) != {"cdt", "dx"}:
                return u.inv(tid, "bad_row")
            cdt = line.get("cdt")
            if type(cdt) is not str or len(cdt) != 5 or cdt[0] != "D" or any(c < "0" or c > "9" for c in cdt[1:]):
                return u.inv(tid, "bad_cdt")
            dx = line.get("dx")
            if type(dx) is not list or len(dx) > 12:
                return u.inv(tid, "bad_dx")
            has_ptr = False
            for code in dx:
                if type(code) is not str or not (3 <= len(code) <= 8):
                    return u.inv(tid, "bad_dx")
                c0 = code[0]
                if not ("A" <= c0 <= "Z") or not ("0" <= code[1] <= "9" and "0" <= code[2] <= "9"):
                    return u.inv(tid, "bad_dx")
                if len(code) > 3:
                    if code[3] != "." or len(code) > 8:
                        return u.inv(tid, "bad_dx")
                    for c in code[4:]:
                        if not (("0" <= c <= "9") or ("A" <= c <= "Z")):
                            return u.inv(tid, "bad_dx")
                    if len(code) == 4:
                        return u.inv(tid, "bad_dx")
                two = code[1:3]
                if c0 == "K":
                    if "00" <= two <= "14":
                        has_ptr = True
                elif c0 == "S":
                    if two == "02":
                        has_ptr = True
                elif c0 == "Z":
                    if "00" <= two <= "99":
                        has_ptr = True
            if required and not has_ptr:
                return u.inv(tid, "no_dx_ptr")
            if has_ptr:
                covered += 1
            cdts.append(cdt)
            n += 1
        return {"task_id": tid, "status": "valid", "claim_type": ctype, "line_count": n,
                "dx_required": required, "covered_lines": covered, "cdt_codes": cdts}

    RENDER_FNS = {
        "med-caqh-provider-id-npi-link-audit": fn_render_caqh,
        "med-cc44-obs-to-inpatient-split": fn_render_cc44,
        "med-ccn-oscar-6char-facility-parse": fn_render_ccn,
        "med-cdi-query-sla-aging-tracker": fn_render_cdi,
        "med-cdt-to-icd10cm-dental-dx-pair": fn_render_cdt,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_charge_lag(tid, d, u):
        import calendar
        from datetime import date, timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        csv_raw = d.get("entries_csv")
        ent = d.get("entries")
        if csv_raw is None and ent is None:
            return u.need(tid, ["entries"])
        rows = []
        if csv_raw is not None:
            if not isinstance(csv_raw, str):
                return u.inv(tid, "bad_row")
            parsed = u.parse_csv(csv_raw, ("dos", "post_date", "department", "provider", "charge_cents", "adjusted"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_row")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 6:
                    return u.inv(tid, "bad_row")
                dos = u.parse_date(r[0])
                pd = u.parse_date(r[1])
                dep = u.str_id(r[2])
                prov = u.str_id(r[3])
                cents = u.csv_int(r[4], 0, 1000000000)
                adj = u.csv_bool(r[5])
                if dos is None or pd is None:
                    return u.inv(tid, "bad_date")
                if not (1900 <= dos.year <= 2200 and 1900 <= pd.year <= 2200):
                    return u.inv(tid, "bad_date")
                if dep is None or prov is None or cents is None or adj is None:
                    return u.inv(tid, "bad_row")
                rows.append((dos, pd, dep, prov, cents, adj))
        else:
            if not isinstance(ent, list) or len(ent) == 0 or len(ent) > 50:
                return u.inv(tid, "bad_row")
            for it in ent:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                dos = u.parse_date(it.get("dos"))
                pd = u.parse_date(it.get("post_date"))
                dep = u.str_id(it.get("department"))
                prov = u.str_id(it.get("provider"))
                cents = u.int_in(it.get("charge_cents"), 0, 1000000000)
                adj = it.get("adjusted")
                if dos is None or pd is None:
                    return u.inv(tid, "bad_date")
                if not (1900 <= dos.year <= 2200 and 1900 <= pd.year <= 2200):
                    return u.inv(tid, "bad_date")
                if dep is None or prov is None or cents is None or type(adj) is not bool:
                    return u.inv(tid, "bad_row")
                rows.append((dos, pd, dep, prov, cents, adj))
        if not rows:
            return u.inv(tid, "bad_row")
        recs = []
        for dos, pd, dep, prov, cents, adj in rows:
            lag = (pd - dos).days
            if lag < 0 or lag > 3660:
                return u.inv(tid, "bad_date")
            last = date(dos.year, dos.month, calendar.monthrange(dos.year, dos.month)[1])
            late = 1 if pd > last else 0
            b = 0
            for i in range(1, lag + 1):
                if (dos + timedelta(days=i)).weekday() < 5:
                    b += 1
            recs.append((dep, prov, lag, b, late, 1 if adj else 0, cents))

        def stats(vals):
            s = sorted(vals)
            n = len(s)
            med = s[n // 2] if n % 2 == 1 else u.div_he(s[n // 2 - 1] + s[n // 2], 2)
            return med, s[(9 * n + 9) // 10 - 1]

        med, p90 = stats([x[2] for x in recs])
        bmed, bp90 = stats([x[3] for x in recs])
        grp = {}
        for dep, prov, lag, b, late, adj, cents in recs:
            grp.setdefault((dep, prov), []).append((lag, b, late, adj, cents))
        groups = []
        for (dep, prov), arr in sorted(grp.items()):
            gm, gp = stats([x[0] for x in arr])
            gb, gbp = stats([x[1] for x in arr])
            groups.append({"department": dep, "provider": prov, "count": len(arr),
                           "median_lag_days": gm, "p90_lag_days": gp,
                           "median_business_lag_days": gb, "p90_business_lag_days": gbp,
                           "late_count": sum(x[2] for x in arr), "adjusted_count": sum(x[3] for x in arr),
                           "total_charge_cents": sum(x[4] for x in arr)})
        return {"task_id": tid, "status": "valid", "row_count": len(recs),
                "median_lag_days": med, "p90_lag_days": p90,
                "median_business_lag_days": bmed, "p90_business_lag_days": bp90,
                "late_count": sum(x[4] for x in recs), "adjusted_count": sum(x[5] for x in recs),
                "total_charge_cents": sum(x[6] for x in recs), "groups": groups}

    def fn_render_eca_clock(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("statement_date", "as_of_date") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        sd = u.parse_date(d.get("statement_date"))
        ad = u.parse_date(d.get("as_of_date"))
        if sd is None or ad is None:
            return u.inv(tid, "bad_date")
        if not (1900 <= sd.year <= 2200 and 1900 <= ad.year <= 2200):
            return u.inv(tid, "bad_date")
        nraw = d.get("notice_sent_date")
        nd = None
        if nraw is not None:
            nd = u.parse_date(nraw)
            if nd is None or not (1900 <= nd.year <= 2200):
                return u.inv(tid, "bad_date")
        notice_deadline = sd + timedelta(days=90)
        eca_end = sd + timedelta(days=120)
        fap_end = sd + timedelta(days=240)
        return {"task_id": tid, "status": "valid",
                "statement_date": sd.isoformat(), "as_of_date": ad.isoformat(),
                "pre_eca_notice_deadline": notice_deadline.isoformat(),
                "eca_notification_end": eca_end.isoformat(),
                "fap_application_end": fap_end.isoformat(),
                "days_to_notice_deadline": (notice_deadline - ad).days,
                "days_to_eca_end": (eca_end - ad).days,
                "days_to_fap_end": (fap_end - ad).days,
                "notice_timely": None if nd is None else (nd <= notice_deadline)}

    def fn_render_chart_cop(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("as_of_date", "records") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        ad = u.parse_date(d.get("as_of_date"))
        if ad is None or not (1900 <= ad.year <= 2200):
            return u.inv(tid, "bad_date")
        recs = d.get("records")
        if not isinstance(recs, list) or len(recs) > 200:
            return u.inv(tid, "bad_records")
        dl = {"hp": 1, "op_note": 1, "discharge_summary": 30}
        out = []
        for rec in recs:
            if not isinstance(rec, dict):
                return u.inv(tid, "bad_records")
            dd = u.parse_date(rec.get("discharge_date"))
            npi = u.str_id(rec.get("attending_npi"))
            doc = rec.get("doc_type")
            if dd is None or not (1900 <= dd.year <= 2200):
                return u.inv(tid, "bad_date")
            if npi is None:
                return u.inv(tid, "bad_npi")
            if not isinstance(doc, str) or doc not in dl:
                return u.inv(tid, "bad_doc_type")
            days = (ad - dd).days
            dline = dd + timedelta(days=dl[doc])
            out.append((npi, dd.isoformat(), doc, dline.isoformat(), days, days > dl[doc]))
        out.sort(key=lambda x: (x[0], x[1], x[2]))
        items = [{"attending_npi": x[0], "doc_type": x[2], "discharge_date": x[1],
                  "deadline_date": x[3], "days_since_discharge": x[4], "overdue": x[5]} for x in out]
        agg = {}
        for x in out:
            a = agg.setdefault(x[0], [0, 0])
            a[0] += 1
            if x[5]:
                a[1] += 1
        by_npi = [{"attending_npi": k, "total": agg[k][0], "overdue_count": agg[k][1]} for k in sorted(agg)]
        return {"task_id": tid, "status": "valid", "as_of_date": ad.isoformat(),
                "item_count": len(items), "overdue_count": sum(1 for x in out if x[5]),
                "items": items, "by_npi": by_npi}

    def fn_render_copay_tie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("appointments", "receipts") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        appts = d.get("appointments"); rcpts = d.get("receipts")
        if not isinstance(appts, list) or len(appts) > 200:
            return u.inv(tid, "bad_appointments")
        if not isinstance(rcpts, list) or len(rcpts) > 200:
            return u.inv(tid, "bad_receipts")
        eligible = {}
        seen = set()
        for a in appts:
            if not isinstance(a, dict):
                return u.inv(tid, "bad_appointments")
            aid = u.str_id(a.get("appt_id"))
            arr = a.get("arrived")
            copay = u.int_in(a.get("copay_cents"), 0, 1000000000)
            if aid is None or type(arr) is not bool:
                return u.inv(tid, "bad_appointments")
            if copay is None:
                return u.inv(tid, "bad_cents")
            if aid in seen:
                return u.inv(tid, "bad_appointments")
            seen.add(aid)
            if arr and copay > 0:
                eligible[aid] = copay
        collected = {}
        orphan = []
        for r in rcpts:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_receipts")
            aid = u.str_id(r.get("appt_id"))
            amt = u.int_in(r.get("amount_cents"), 0, 1000000000)
            if aid is None:
                return u.inv(tid, "bad_receipts")
            if amt is None:
                return u.inv(tid, "bad_cents")
            if aid in eligible:
                collected[aid] = collected.get(aid, 0) + amt
            else:
                orphan.append(aid)
        et = sum(eligible.values())
        ct = sum(collected.values())
        pct = u.div_he(ct * 100, et) if et > 0 else 0
        details = [{"appt_id": k, "expected_cents": eligible[k],
                    "collected_cents": collected.get(k, 0),
                    "variance_cents": collected.get(k, 0) - eligible[k]} for k in sorted(eligible)]
        return {"task_id": tid, "status": "valid", "eligible_count": len(eligible),
                "eligible_total_cents": et, "collected_cents": ct,
                "uncollected_cents": et - ct, "variance_cents": ct - et,
                "collected_pct": pct, "appointments": details,
                "orphan_receipt_ids": sorted(orphan)}

    def fn_render_merchant_tie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("receipts", "settlements") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        receipts = d.get("receipts"); settle = d.get("settlements")
        if not isinstance(receipts, list) or len(receipts) > 200:
            return u.inv(tid, "bad_receipts")
        if not isinstance(settle, list) or len(settle) > 200:
            return u.inv(tid, "bad_settlements")
        rmap = {}
        for r in receipts:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_receipts")
            ac = u.str_id(r.get("auth_code")); l4 = r.get("last4")
            amt = u.int_in(r.get("amount_cents"), 0, 1000000000)
            if ac is None or not (isinstance(l4, str) and len(l4) == 4 and all("0" <= c <= "9" for c in l4)):
                return u.inv(tid, "bad_key")
            if amt is None:
                return u.inv(tid, "bad_cents")
            key = (ac, l4)
            if key in rmap:
                return u.inv(tid, "bad_key")
            rmap[key] = amt
        smap = {}
        for s in settle:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_settlements")
            ac = u.str_id(s.get("auth_code")); l4 = s.get("last4")
            gross = u.int_in(s.get("gross_cents"), 0, 1000000000000)
            inter = u.int_in(s.get("interchange_cents"), 0, 1000000000000)
            bank = u.int_in(s.get("bank_credit_cents"), 0, 1000000000000)
            if ac is None or not (isinstance(l4, str) and len(l4) == 4 and all("0" <= c <= "9" for c in l4)):
                return u.inv(tid, "bad_key")
            if gross is None or inter is None or bank is None:
                return u.inv(tid, "bad_cents")
            key = (ac, l4)
            if key in smap:
                return u.inv(tid, "bad_key")
            smap[key] = (gross, inter, bank)
        matched = []
        for key in sorted(set(rmap) & set(smap)):
            rc = rmap[key]; gross, inter, bank = smap[key]
            exp_net = gross - inter
            matched.append({"auth_code": key[0], "last4": key[1], "receipt_cents": rc,
                            "gross_cents": gross, "interchange_cents": inter,
                            "expected_net_cents": exp_net, "bank_credit_cents": bank,
                            "net_variance_cents": bank - exp_net,
                            "amount_variance_cents": rc - gross})
        unr = [{"auth_code": k[0], "last4": k[1], "amount_cents": rmap[k]} for k in sorted(set(rmap) - set(smap))]
        uns = [{"auth_code": k[0], "last4": k[1], "gross_cents": smap[k][0]} for k in sorted(set(smap) - set(rmap))]
        tr = sum(m["receipt_cents"] for m in matched)
        tg = sum(m["gross_cents"] for m in matched)
        ti = sum(m["interchange_cents"] for m in matched)
        te = sum(m["expected_net_cents"] for m in matched)
        tb = sum(m["bank_credit_cents"] for m in matched)
        return {"task_id": tid, "status": "valid", "matched_count": len(matched),
                "matched": matched, "unmatched_receipts": unr, "unmatched_settlements": uns,
                "total_receipt_cents": tr, "total_gross_cents": tg,
                "total_interchange_cents": ti, "total_expected_net_cents": te,
                "total_bank_credit_cents": tb, "net_variance_cents": tb - te,
                "receipt_vs_gross_variance_cents": tr - tg}

    RENDER_FNS = {
        "med-charge-lag-days-cutoff-audit": fn_render_charge_lag,
        "med-charity-eca-120-240-clock": fn_render_eca_clock,
        "med-chart-deficiency-30d-cop-tracker": fn_render_chart_cop,
        "med-clinic-copay-pos-collection-tie": fn_render_copay_tie,
        "med-clinic-credit-card-merchant-tie": fn_render_merchant_tie,
    }
    return RENDER_FNS


def _init_b2():
    def render_deposit(tid, d, u):
        dep = u.int_in(d.get("deposit_cents"), 0, 1000000000)
        resp = u.int_in(d.get("responsibility_cents"), 0, 1000000000)
        if dep is None or resp is None:
            return u.inv(tid, "bad_amt")
        if dep > resp:
            outcome, amount = "refund", dep - resp
        elif dep < resp:
            outcome, amount = "bill", resp - dep
        else:
            outcome, amount = "settled", 0
        return {
            "task_id": tid, "status": "valid", "outcome": outcome,
            "amount_cents": amount, "deposit_cents": dep, "responsibility_cents": resp,
        }

    def render_turnover(tid, d, u):
        keys = ("arrive", "intake_start", "intake_end", "provider_start", "provider_end", "out")
        vals = []
        for k in keys:
            v = u.int_in(d.get(k), 0, 1440000)
            if v is None:
                return u.inv(tid, "bad_time")
            vals.append(v)
        for i in range(1, 6):
            if vals[i] < vals[i - 1]:
                return u.inv(tid, "bad_order")
        return {
            "task_id": tid, "status": "valid",
            "phases": {
                "waiting": vals[1] - vals[0],
                "intake": vals[2] - vals[1],
                "provider_wait": vals[3] - vals[2],
                "consult": vals[4] - vals[3],
                "checkout": vals[5] - vals[4],
            },
            "total_minutes": vals[5] - vals[0],
        }

    def render_slots(tid, d, u):
        sess = u.int_in(d.get("session_minutes"), 1, 1440)
        if sess is None:
            return u.inv(tid, "bad_sess")
        raw = d.get("slot_minutes")
        if type(raw) is not list or not (1 <= len(raw) <= 64):
            return u.inv(tid, "bad_slots")
        total = 0
        for item in raw:
            v = u.int_in(item, 5, 480)
            if v is None:
                return u.inv(tid, "bad_slot")
            total += v
        if total > sess:
            return u.inv(tid, "over_cap")
        return {
            "task_id": tid, "status": "valid", "slot_count": len(raw),
            "used_minutes": total, "remaining_minutes": sess - total,
        }

    def render_triage(tid, d, u):
        pr = d.get("priority")
        if type(pr) is not str or pr not in ("urgent", "routine"):
            return u.inv(tid, "bad_prio")
        d1 = u.parse_date(d.get("created_day"))
        d2 = u.parse_date(d.get("closed_day"))
        if d1 is None or d2 is None:
            return u.inv(tid, "bad_date")
        h1 = u.int_in(d.get("created_hour"), 0, 23)
        h2 = u.int_in(d.get("closed_hour"), 0, 23)
        if h1 is None or h2 is None:
            return u.inv(tid, "bad_hour")
        o1, o2 = d1.toordinal(), d2.toordinal()
        if o2 < o1 or (o2 == o1 and h2 < h1):
            return u.inv(tid, "bad_range")
        if o2 - o1 > 366:
            return u.inv(tid, "too_long")
        s_min, e_min = h1 * 60, h2 * 60
        total = 0
        for off in range(o2 - o1 + 1):
            day = o1 + off
            if (day - 1) % 7 >= 5:
                continue
            a = 540
            b = 1020
            if off == 0 and s_min > a:
                a = s_min
            if day == o2 and e_min < b:
                b = e_min
            if b > a:
                total += b - a
        target = 60 if pr == "urgent" else 1440
        return {
            "task_id": tid, "status": "valid", "priority": pr,
            "business_minutes": total, "sla_target_minutes": target,
            "sla_met": total <= target,
        }

    def render_writeoff(tid, d, u):
        reason = d.get("reason_code")
        if type(reason) is not str or reason not in ("contract", "charity", "bad_debt", "coding", "dupe"):
            return u.inv(tid, "bad_reason")
        amt = u.int_in(d.get("amount_cents"), 0, 1000000000)
        if amt is None:
            return u.inv(tid, "bad_amt")
        role = d.get("role")
        if type(role) is not str or role not in ("staff", "manager", "director"):
            return u.inv(tid, "bad_role")
        if reason == "contract":
            need_rank = 0
        elif amt <= 5000:
            need_rank = 0
        elif amt <= 50000:
            need_rank = 1
        else:
            need_rank = 2
        have_rank = {"staff": 0, "manager": 1, "director": 2}[role]
        return {
            "task_id": tid, "status": "valid", "reason_code": reason,
            "amount_cents": amt, "role": role,
            "required_role": ("staff", "manager", "director")[need_rank],
            "approved": have_rank >= need_rank,
        }

    RENDER_FNS = {
        "med-clinic-room-deposit-reconcile": render_deposit,
        "med-clinic-room-turnover-throughput": render_turnover,
        "med-clinic-template-slot-capacity": render_slots,
        "med-clinic-triage-inbox-sla-metrics": render_triage,
        "med-clinic-writeoff-approval-matrix": render_writeoff,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_mod22(tid, d, u):
        ct = d.get("claim_type")
        if type(ct) is not str or ct not in ("professional", "facility"):
            return u.inv(tid, "bad_ct")
        pwk = d.get("pwk")
        if type(pwk) is not bool:
            return u.inv(tid, "bad_pwk")
        pct = u.int_in(d.get("pct"), 0, 500)
        if pct is None:
            return u.inv(tid, "bad_pct")
        mins = u.int_in(d.get("mins"), 0, 600)
        if mins is None:
            return u.inv(tid, "bad_mins")
        note = u.str_id(d.get("note"), 120)
        if note is None:
            return u.inv(tid, "bad_note")
        if not pwk:
            return u.inv(tid, "no_pwk")
        if pct < 5 and mins < 15:
            return u.inv(tid, "low_inc")
        review = pct >= 50 or mins >= 60
        return {
            "task_id": tid,
            "status": "valid",
            "claim_type": ct,
            "pwk": True,
            "pct": pct,
            "mins": mins,
            "review": review,
        }

    def fn_render_mod24(tid, d, u):
        mod = u.str_id(d.get("mod"), 8)
        if mod is None or mod != "24":
            return u.inv(tid, "bad_mod")
        edx = u.str_id(d.get("edx"), 16)
        if edx is None:
            return u.inv(tid, "bad_dx")
        sdx = u.str_id(d.get("sdx"), 16)
        if sdx is None:
            return u.inv(tid, "bad_dx")
        day = u.int_in(d.get("day"), 0, 365)
        if day is None:
            return u.inv(tid, "bad_day")
        win = u.int_in(d.get("win"), 0, 365)
        if win is None or win not in (10, 90):
            return u.inv(tid, "bad_win")
        if day > win:
            return u.inv(tid, "out_win")
        if edx == sdx:
            return u.inv(tid, "same_dx")
        if edx.startswith("Z48"):
            return u.inv(tid, "z48_dx")
        return {
            "task_id": tid,
            "status": "valid",
            "modifier": "24",
            "win": win,
            "day": day,
            "unrelated": True,
        }

    def fn_render_mod32(tid, d, u):
        mod = u.str_id(d.get("mod"), 8)
        if mod is None or mod != "32":
            return u.inv(tid, "bad_mod")
        ctype = u.str_id(d.get("ctype"), 16)
        if ctype is None:
            return u.inv(tid, "bad_ct")
        if ctype not in ("wc_ime", "dis_exam", "ins_2nd"):
            return u.inv(tid, "prev_use" if ctype == "preventive" else "bad_ct")
        doc = d.get("doc")
        if type(doc) is not bool:
            return u.inv(tid, "bad_doc")
        cpt = u.str_id(d.get("cpt"), 16)
        if cpt is None:
            return u.inv(tid, "bad_cpt")
        if not doc:
            return u.inv(tid, "no_doc")
        if cpt.startswith("994"):
            return u.inv(tid, "prev_use")
        return {
            "task_id": tid,
            "status": "valid",
            "modifier": "32",
            "documented": True,
            "second_opinion": ctype == "ins_2nd",
        }

    def fn_render_mod52(tid, d, u):
        mod = u.str_id(d.get("mod"), 4)
        if mod is None or mod not in ("52", "53", "73", "74"):
            return u.inv(tid, "bad_mod")
        ct = u.str_id(d.get("ct"), 8)
        if ct is None or ct not in ("prof", "asc", "opps", "837i"):
            return u.inv(tid, "bad_ct")
        cpt = u.str_id(d.get("cpt"), 16)
        if cpt is None:
            return u.inv(tid, "bad_cpt")
        if mod == "52":
            if ct not in ("prof", "asc", "opps", "837i"):
                return u.inv(tid, "bad_matrix")
            if cpt.startswith("992"):
                return u.inv(tid, "em_no52")
        elif mod == "53":
            if ct != "prof":
                return u.inv(tid, "bad_matrix")
        else:
            if ct not in ("837i", "opps", "asc"):
                return u.inv(tid, "bad_matrix")
        return {
            "task_id": tid,
            "status": "valid",
            "modifier": mod,
            "claim_type": ct,
            "payable": True,
        }

    def fn_render_mod90(tid, d, u):
        mod = u.str_id(d.get("mod"), 4)
        if mod is None or mod != "90":
            return u.inv(tid, "bad_mod")
        bill = u.str_id(d.get("bill"), 16)
        if bill is None:
            return u.inv(tid, "bad_bill")
        ref = u.str_id(d.get("ref"), 16)
        if ref is None:
            return u.inv(tid, "bad_ref")
        if bill == ref:
            return u.inv(tid, "same_clia")
        return {
            "task_id": tid,
            "status": "valid",
            "modifier": "90",
            "distinct": True,
            "purchased_lab": True,
        }

    RENDER_FNS = {
        "med-cpt-modifier-22-increased-proc": fn_render_mod22,
        "med-cpt-modifier-24-unrelated-em-audit": fn_render_mod24,
        "med-cpt-modifier-32-mandated-check": fn_render_mod32,
        "med-cpt-modifier-52-53-reduced-check": fn_render_mod52,
        "med-cpt-modifier-90-reference-lab": fn_render_mod90,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict:
        raise ValueError("input must be a JSON object")
    if len(inp) == 1:
        rk = next(iter(inp))
        if rk in KEY_TO_TASK:
            if KEY_TO_TASK[rk] != handler:
                raise ValueError("handler does not match input route key")
            payload = inp[rk]
        else:
            payload = inp
    else:
        payload = inp
    pre = _check_envelope(handler, payload)
    res = pre if pre is not None else HANDLERS[handler](handler, payload, _H)
    return json.dumps(res, separators=(",", ":"), sort_keys=True)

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
