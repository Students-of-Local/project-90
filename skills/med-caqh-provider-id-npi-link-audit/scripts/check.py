#!/usr/bin/env python3
"""Clean-room independent verifier for med-caqh-provider-id-npi-link-audit."""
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
    def fn_check_caqh(tid, d, u):
        caqh_id = d.get("caqh_id")
        if type(caqh_id) is not str or len(caqh_id) != 8 or not u.digits(caqh_id):
            return u.inv(tid, "bad_caqh")
        npi_s = d.get("npi")
        if type(npi_s) is not str or len(npi_s) != 10 or not u.digits(npi_s):
            return u.inv(tid, "bad_npi")
        luhn_acc = 0
        for idx, ch in enumerate(reversed("80840" + npi_s)):
            dig = int(ch)
            if idx & 1:
                dig = dig * 2 - 9 if dig * 2 > 9 else dig * 2
            luhn_acc += dig
        if luhn_acc % 10 != 0:
            return u.inv(tid, "bad_npi")
        npi_st = d.get("npi_status")
        if type(npi_st) is not str or npi_st not in frozenset(("active", "inactive")):
            return u.inv(tid, "bad_status")
        if npi_st != "active":
            return u.inv(tid, "npi_off")
        att_dt = u.parse_date(d.get("attest_date"))
        ref_dt = u.parse_date(d.get("as_of"))
        if att_dt is None or ref_dt is None:
            return u.inv(tid, "bad_date")
        age_d = (ref_dt - att_dt).days
        if age_d < 0:
            return u.inv(tid, "future_att")
        if age_d > 120:
            return u.inv(tid, "stale_att")
        dea_raw = d.get("dea")
        dea_val, has_dea = "", False
        if dea_raw is not None:
            if (
                type(dea_raw) is not str
                or len(dea_raw) != 9
                or not all("A" <= ch <= "Z" for ch in dea_raw[:2])
                or not u.digits(dea_raw[2:])
            ):
                return u.inv(tid, "bad_dea")
            ds = [int(ch) for ch in dea_raw[2:]]
            if (ds[0] + ds[2] + ds[4] + 2 * (ds[1] + ds[3] + ds[5])) % 10 != ds[6]:
                return u.inv(tid, "bad_dea")
            dea_val, has_dea = dea_raw, True
        return {
            "task_id": tid, "status": "valid", "caqh_id": caqh_id, "npi": npi_s,
            "attest_age_days": age_d, "attest_fresh": True, "dea": dea_val, "dea_ok": has_dea,
        }

    def fn_check_cc44(tid, d, u):
        if type(d.get("orig_tob")) is not str or d["orig_tob"] != "0111":
            return u.inv(tid, "bad_tob")
        if type(d.get("new_tob")) is not str or d["new_tob"] != "0131":
            return u.inv(tid, "bad_tob")
        if type(d.get("condition_code")) is not str or d["condition_code"] != "44":
            return u.inv(tid, "bad_cc")
        rev_c = d.get("rev_code")
        if type(rev_c) is not str or len(rev_c) != 4 or not rev_c.startswith("01") or not u.digits(rev_c):
            return u.inv(tid, "bad_rev")
        dt_adm = u.parse_date(d.get("admit_date"))
        dt_ord = u.parse_date(d.get("order_date"))
        dt_cnv = u.parse_date(d.get("convert_date"))
        dt_dis = u.parse_date(d.get("discharge_date"))
        if any(x is None for x in (dt_adm, dt_ord, dt_cnv, dt_dis)):
            return u.inv(tid, "bad_date")
        if not (dt_adm <= dt_ord <= dt_cnv <= dt_dis):
            return u.inv(tid, "bad_order")
        return {
            "task_id": tid, "status": "valid", "orig_tob": "0111", "converted_tob": "0131",
            "condition_code": "44", "rev_before": rev_c, "rev_after": "0762",
            "order_date": dt_ord.isoformat(), "conversion_date": dt_cnv.isoformat(),
            "stay_days": (dt_cnv - dt_adm).days, "room_board_adjusted": True,
        }

    def fn_check_ccn(tid, d, u):
        code = d.get("ccn")
        if type(code) is not str or len(code) != 6 or not u.digits(code):
            return u.inv(tid, "bad_ccn")
        st_no = int(code[:2])
        prov_no = int(code[2:])
        if not (1 <= st_no <= 99):
            return u.inv(tid, "bad_state")
        bands = (
            (1, 879, "acute"), (1300, 1399, "cah"), (4000, 4499, "psych"),
            (5000, 6499, "snf"), (7000, 9999, "hha"),
        )
        fac = next((label for lo, hi, label in bands if lo <= prov_no <= hi), None)
        if fac is None:
            return u.inv(tid, "bad_range")
        return {
            "task_id": tid, "status": "valid", "ccn": code,
            "state_code": code[:2], "provider_num": prov_no, "facility_type": fac,
        }

    def fn_check_cdi(tid, d, u):
        ref_dt = u.parse_date(d.get("as_of"))
        if ref_dt is None:
            return u.inv(tid, "bad_date")
        sla_lim = u.int_in(d.get("sla_days"), 1, 10)
        if sla_lim is None:
            return u.inv(tid, "bad_sla")
        cols_hdr = ("q", "s", "a", "d0", "d1", "w0", "w1", "r0", "r1")
        is_csv = "queries" not in d
        if is_csv:
            src_rows = u.parse_csv(d.get("queries_csv"), cols_hdr, max_rows=50)
            if src_rows is None:
                return u.inv(tid, "bad_csv")
        else:
            src_rows = d.get("queries")
            if type(src_rows) is not list or not (1 <= len(src_rows) <= 50):
                return u.inv(tid, "bad_rows")

        def bdays(d_start, d_end):
            o1, o2 = d_start.toordinal(), d_end.toordinal()
            span = o2 - o1
            weeks, rem = divmod(span, 7)
            cnt = weeks * 5
            base_wd = d_start.weekday()
            for step in range(1, rem + 1):
                if (base_wd + step) % 7 < 5:
                    cnt += 1
            return cnt

        seen_q = set()
        breached_q = []
        n_open = n_ans = n_over = sum_dw = sum_dr = 0
        for rec in src_rows:
            if is_csv:
                if type(rec) is not list or len(rec) != 9 or not all(type(x) is str for x in rec):
                    return u.inv(tid, "bad_row")
                qid = u.str_id(rec[0], 40)
                sent_dt = u.parse_date(rec[1])
                ans_raw = rec[2]
                drg0 = u.csv_int(rec[3], 1, 999)
                w0 = u.csv_int(rec[5], 0, 500000)
                r0 = u.csv_int(rec[7], 0, 10**9)
                if ans_raw == "":
                    ans_dt = None
                    if rec[4] or rec[6] or rec[8]:
                        return u.inv(tid, "bad_row")
                    w1 = r1 = 0
                else:
                    ans_dt = u.parse_date(ans_raw)
                    drg1 = u.csv_int(rec[4], 1, 999)
                    w1 = u.csv_int(rec[6], 0, 500000)
                    r1 = u.csv_int(rec[8], 0, 10**9)
                    if ans_dt is None:
                        return u.inv(tid, "bad_date")
                    if drg1 is None or w1 is None or r1 is None:
                        return u.inv(tid, "bad_num")
            else:
                if type(rec) is not dict or set(rec.keys()) != set(cols_hdr):
                    return u.inv(tid, "bad_row")
                qid = u.str_id(rec["q"], 40)
                sent_dt = u.parse_date(rec["s"])
                ans_raw = rec["a"]
                if type(ans_raw) is not str:
                    return u.inv(tid, "bad_row")
                drg0 = u.int_in(rec["d0"], 1, 999)
                w0 = u.int_in(rec["w0"], 0, 500000)
                r0 = u.int_in(rec["r0"], 0, 10**9)
                if ans_raw == "":
                    ans_dt = None
                    if any(type(rec[k]) is not int or rec[k] != 0 for k in ("d1", "w1", "r1")):
                        return u.inv(tid, "bad_row")
                    w1 = r1 = 0
                else:
                    ans_dt = u.parse_date(ans_raw)
                    drg1 = u.int_in(rec["d1"], 1, 999)
                    w1 = u.int_in(rec["w1"], 0, 500000)
                    r1 = u.int_in(rec["r1"], 0, 10**9)
                    if ans_dt is None:
                        return u.inv(tid, "bad_date")
                    if drg1 is None or w1 is None or r1 is None:
                        return u.inv(tid, "bad_num")
            if qid is None:
                return u.inv(tid, "bad_row")
            if sent_dt is None:
                return u.inv(tid, "bad_date")
            if drg0 is None or w0 is None or r0 is None:
                return u.inv(tid, "bad_num")
            if qid in seen_q:
                return u.inv(tid, "dup_qid")
            seen_q.add(qid)
            if sent_dt > ref_dt:
                return u.inv(tid, "bad_date")
            if ans_dt is None:
                n_open += 1
                if bdays(sent_dt, ref_dt) > sla_lim:
                    breached_q.append(qid)
            else:
                if ans_dt < sent_dt or ans_dt > ref_dt:
                    return u.inv(tid, "bad_date")
                n_ans += 1
                if bdays(sent_dt, ans_dt) > sla_lim:
                    n_over += 1
                sum_dw += w1 - w0
                sum_dr += r1 - r0
        return {
            "task_id": tid, "status": "valid", "total": len(seen_q), "open": n_open,
            "answered": n_ans, "breached_open": len(breached_q), "answered_over_sla": n_over,
            "breached_qids": sorted(breached_q), "delta_weight_total": sum_dw,
            "delta_rev_cents_total": sum_dr,
            "avg_weight_delta": u.div_he(sum_dw, n_ans) if n_ans else 0,
            "avg_rev_delta_cents": u.div_he(sum_dr, n_ans) if n_ans else 0,
        }

    def fn_check_cdt(tid, d, u):
        claim_kind = d.get("claim_type")
        if type(claim_kind) is not str or claim_kind not in frozenset(("medical", "dental")):
            return u.inv(tid, "bad_type")
        raw_lines = d.get("lines")
        if type(raw_lines) is not list or not (1 <= len(raw_lines) <= 20):
            return u.inv(tid, "bad_lines")
        need_dx = claim_kind == "medical"
        cov_cnt = 0
        out_cdts = []
        for entry in raw_lines:
            if type(entry) is not dict or set(entry.keys()) != {"cdt", "dx"}:
                return u.inv(tid, "bad_row")
            cdt_c = entry["cdt"]
            if type(cdt_c) is not str or len(cdt_c) != 5 or cdt_c[0] != "D" or not u.digits(cdt_c[1:]):
                return u.inv(tid, "bad_cdt")
            dx_list = entry["dx"]
            if type(dx_list) is not list or len(dx_list) > 12:
                return u.inv(tid, "bad_dx")
            covered = False
            for dx_c in dx_list:
                if (
                    type(dx_c) is not str
                    or not (3 <= len(dx_c) <= 8)
                    or not ("A" <= dx_c[0] <= "Z")
                    or not u.digits(dx_c[1:3])
                ):
                    return u.inv(tid, "bad_dx")
                if len(dx_c) > 3:
                    if dx_c[3] != "." or len(dx_c) == 4 or not all(("0" <= c <= "9") or ("A" <= c <= "Z") for c in dx_c[4:]):
                        return u.inv(tid, "bad_dx")
                head, sub = dx_c[0], dx_c[1:3]
                if (head == "K" and "00" <= sub <= "14") or (head == "S" and sub == "02") or head == "Z":
                    covered = True
            if need_dx and not covered:
                return u.inv(tid, "no_dx_ptr")
            if covered:
                cov_cnt += 1
            out_cdts.append(cdt_c)
        return {
            "task_id": tid, "status": "valid", "claim_type": claim_kind,
            "line_count": len(out_cdts), "dx_required": need_dx,
            "covered_lines": cov_cnt, "cdt_codes": out_cdts,
        }

    CHECK_FNS = {
        "med-caqh-provider-id-npi-link-audit": fn_check_caqh,
        "med-cc44-obs-to-inpatient-split": fn_check_cc44,
        "med-ccn-oscar-6char-facility-parse": fn_check_ccn,
        "med-cdi-query-sla-aging-tracker": fn_check_cdi,
        "med-cdt-to-icd10cm-dental-dx-pair": fn_check_cdt,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_charge_lag(tid, d, u):
        import calendar
        from datetime import date, timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        raw_csv = d.get("entries_csv")
        js = d.get("entries")
        if raw_csv is None and js is None:
            return u.need(tid, ["entries"])
        data = []
        if raw_csv is not None:
            if not isinstance(raw_csv, str):
                return u.inv(tid, "bad_row")
            tbl = u.parse_csv(raw_csv, ("dos", "post_date", "department", "provider", "charge_cents", "adjusted"), max_rows=50)
            if tbl is None:
                return u.inv(tid, "bad_row")
            for row in tbl:
                if not isinstance(row, list) or len(row) != 6:
                    return u.inv(tid, "bad_row")
                a = u.parse_date(row[0]); b = u.parse_date(row[1])
                dp = u.str_id(row[2]); pv = u.str_id(row[3])
                cc = u.csv_int(row[4], 0, 1000000000); ad = u.csv_bool(row[5])
                if a is None or b is None:
                    return u.inv(tid, "bad_date")
                if a.year < 1900 or a.year > 2200 or b.year < 1900 or b.year > 2200:
                    return u.inv(tid, "bad_date")
                if dp is None or pv is None or cc is None or ad is None:
                    return u.inv(tid, "bad_row")
                data.append((a, b, dp, pv, cc, ad))
        else:
            if not isinstance(js, list) or len(js) < 1 or len(js) > 50:
                return u.inv(tid, "bad_row")
            for o in js:
                if not isinstance(o, dict):
                    return u.inv(tid, "bad_row")
                a = u.parse_date(o.get("dos")); b = u.parse_date(o.get("post_date"))
                dp = u.str_id(o.get("department")); pv = u.str_id(o.get("provider"))
                cc = u.int_in(o.get("charge_cents"), 0, 1000000000); ad = o.get("adjusted")
                if a is None or b is None:
                    return u.inv(tid, "bad_date")
                if a.year < 1900 or a.year > 2200 or b.year < 1900 or b.year > 2200:
                    return u.inv(tid, "bad_date")
                if dp is None or pv is None or cc is None or type(ad) is not bool:
                    return u.inv(tid, "bad_row")
                data.append((a, b, dp, pv, cc, ad))
        if len(data) == 0:
            return u.inv(tid, "bad_row")
        calc = []
        for a, b, dp, pv, cc, ad in data:
            lag = (b - a).days
            if lag < 0 or lag > 3660:
                return u.inv(tid, "bad_date")
            ld = date(a.year, a.month, calendar.monthrange(a.year, a.month)[1])
            late = 1 if b > ld else 0
            weeks = lag // 7
            rem = lag % 7
            bd = weeks * 5
            for j in range(1, rem + 1):
                if (a + timedelta(days=weeks * 7 + j)).weekday() < 5:
                    bd += 1
            calc.append((dp, pv, lag, bd, late, 1 if ad else 0, cc))

        def pct(vals):
            ss = sorted(vals)
            k = len(ss)
            md = ss[k // 2] if k % 2 else u.div_he(ss[k // 2 - 1] + ss[k // 2], 2)
            return md, ss[(9 * k + 9) // 10 - 1]

        m1, q1 = pct([t[2] for t in calc])
        m2, q2 = pct([t[3] for t in calc])
        buckets = {}
        for dp, pv, lag, bd, late, ad, cc in calc:
            buckets.setdefault((dp, pv), []).append((lag, bd, late, ad, cc))
        glist = []
        for key in sorted(buckets.keys()):
            arr = buckets[key]
            m, q = pct([x[0] for x in arr]); mb, qb = pct([x[1] for x in arr])
            glist.append({"department": key[0], "provider": key[1], "count": len(arr),
                          "median_lag_days": m, "p90_lag_days": q,
                          "median_business_lag_days": mb, "p90_business_lag_days": qb,
                          "late_count": sum(x[2] for x in arr), "adjusted_count": sum(x[3] for x in arr),
                          "total_charge_cents": sum(x[4] for x in arr)})
        return {"task_id": tid, "status": "valid", "row_count": len(calc),
                "median_lag_days": m1, "p90_lag_days": q1,
                "median_business_lag_days": m2, "p90_business_lag_days": q2,
                "late_count": sum(t[4] for t in calc), "adjusted_count": sum(t[5] for t in calc),
                "total_charge_cents": sum(t[6] for t in calc), "groups": glist}

    def fn_check_eca_clock(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        for k in ("statement_date", "as_of_date"):
            if k not in d or d.get(k) is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        s = u.parse_date(d.get("statement_date")); a = u.parse_date(d.get("as_of_date"))
        if s is None or a is None:
            return u.inv(tid, "bad_date")
        if s.year < 1900 or s.year > 2200 or a.year < 1900 or a.year > 2200:
            return u.inv(tid, "bad_date")
        nr = d.get("notice_sent_date")
        n = None
        if nr is not None:
            n = u.parse_date(nr)
            if n is None or n.year < 1900 or n.year > 2200:
                return u.inv(tid, "bad_date")
        dl = s + timedelta(days=90)
        ec = s + timedelta(days=120)
        fp = s + timedelta(days=240)
        return {"task_id": tid, "status": "valid",
                "statement_date": s.isoformat(), "as_of_date": a.isoformat(),
                "pre_eca_notice_deadline": dl.isoformat(),
                "eca_notification_end": ec.isoformat(),
                "fap_application_end": fp.isoformat(),
                "days_to_notice_deadline": (dl - a).days,
                "days_to_eca_end": (ec - a).days,
                "days_to_fap_end": (fp - a).days,
                "notice_timely": None if n is None else (n <= dl)}

    def fn_check_chart_cop(tid, d, u):
        from datetime import timedelta
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("as_of_date", "records") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        ad = u.parse_date(d.get("as_of_date"))
        if ad is None or ad.year < 1900 or ad.year > 2200:
            return u.inv(tid, "bad_date")
        recs = d.get("records")
        if not isinstance(recs, list) or len(recs) > 200:
            return u.inv(tid, "bad_records")
        limits = {"hp": 1, "op_note": 1, "discharge_summary": 30}
        rows = []
        for rec in recs:
            if not isinstance(rec, dict):
                return u.inv(tid, "bad_records")
            dd = u.parse_date(rec.get("discharge_date"))
            npi = u.str_id(rec.get("attending_npi"))
            doc = rec.get("doc_type")
            if dd is None or dd.year < 1900 or dd.year > 2200:
                return u.inv(tid, "bad_date")
            if npi is None:
                return u.inv(tid, "bad_npi")
            if not isinstance(doc, str) or doc not in limits:
                return u.inv(tid, "bad_doc_type")
            since = (ad - dd).days
            deadline = dd + timedelta(days=limits[doc])
            rows.append((npi, dd.isoformat(), doc, deadline.isoformat(), since, since > limits[doc]))
        rows.sort(key=lambda z: (z[0], z[1], z[2]))
        items = []
        counts = {}
        overdue_total = 0
        for npi, dd, doc, dline, since, late in rows:
            items.append({"attending_npi": npi, "doc_type": doc, "discharge_date": dd,
                          "deadline_date": dline, "days_since_discharge": since, "overdue": late})
            if npi not in counts:
                counts[npi] = [0, 0]
            counts[npi][0] += 1
            if late:
                counts[npi][1] += 1
                overdue_total += 1
        by_npi = [{"attending_npi": k, "total": counts[k][0], "overdue_count": counts[k][1]} for k in sorted(counts)]
        return {"task_id": tid, "status": "valid", "as_of_date": ad.isoformat(),
                "item_count": len(items), "overdue_count": overdue_total,
                "items": items, "by_npi": by_npi}

    def fn_check_copay_tie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("appointments", "receipts") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        appts = d.get("appointments"); rcpts = d.get("receipts")
        if not isinstance(appts, list) or len(appts) > 200:
            return u.inv(tid, "bad_appointments")
        if not isinstance(rcpts, list) or len(rcpts) > 200:
            return u.inv(tid, "bad_receipts")
        expected = {}
        ids = set()
        for a in appts:
            if not isinstance(a, dict):
                return u.inv(tid, "bad_appointments")
            aid = u.str_id(a.get("appt_id")); arr = a.get("arrived")
            copay = u.int_in(a.get("copay_cents"), 0, 1000000000)
            if aid is None or type(arr) is not bool:
                return u.inv(tid, "bad_appointments")
            if copay is None:
                return u.inv(tid, "bad_cents")
            if aid in ids:
                return u.inv(tid, "bad_appointments")
            ids.add(aid)
            if arr and copay > 0:
                expected[aid] = copay
        got = {}
        orphans = []
        for r in rcpts:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_receipts")
            aid = u.str_id(r.get("appt_id"))
            amt = u.int_in(r.get("amount_cents"), 0, 1000000000)
            if aid is None:
                return u.inv(tid, "bad_receipts")
            if amt is None:
                return u.inv(tid, "bad_cents")
            if aid in expected:
                got[aid] = got.get(aid, 0) + amt
            else:
                orphans.append(aid)
        total_exp = sum(expected.values())
        total_got = sum(got.values())
        details = []
        for aid in sorted(expected):
            g = got.get(aid, 0)
            details.append({"appt_id": aid, "expected_cents": expected[aid],
                            "collected_cents": g, "variance_cents": g - expected[aid]})
        return {"task_id": tid, "status": "valid", "eligible_count": len(expected),
                "eligible_total_cents": total_exp, "collected_cents": total_got,
                "uncollected_cents": total_exp - total_got,
                "variance_cents": total_got - total_exp,
                "collected_pct": u.div_he(total_got * 100, total_exp) if total_exp > 0 else 0,
                "appointments": details, "orphan_receipt_ids": sorted(orphans)}

    def fn_check_merchant_tie(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = [k for k in ("receipts", "settlements") if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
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
            if ac is None or not isinstance(l4, str) or len(l4) != 4:
                return u.inv(tid, "bad_key")
            for ch in l4:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "bad_key")
            if amt is None:
                return u.inv(tid, "bad_cents")
            k = (ac, l4)
            if k in rmap:
                return u.inv(tid, "bad_key")
            rmap[k] = amt
        smap = {}
        for s in settle:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_settlements")
            ac = u.str_id(s.get("auth_code")); l4 = s.get("last4")
            gross = u.int_in(s.get("gross_cents"), 0, 1000000000000)
            inter = u.int_in(s.get("interchange_cents"), 0, 1000000000000)
            bank = u.int_in(s.get("bank_credit_cents"), 0, 1000000000000)
            if ac is None or not isinstance(l4, str) or len(l4) != 4:
                return u.inv(tid, "bad_key")
            for ch in l4:
                if ch < "0" or ch > "9":
                    return u.inv(tid, "bad_key")
            if gross is None or inter is None or bank is None:
                return u.inv(tid, "bad_cents")
            k = (ac, l4)
            if k in smap:
                return u.inv(tid, "bad_key")
            smap[k] = (gross, inter, bank)
        common = sorted(set(rmap) & set(smap))
        matched = []
        for k in common:
            rc = rmap[k]; gross, inter, bank = smap[k]
            net = gross - inter
            matched.append({"auth_code": k[0], "last4": k[1], "receipt_cents": rc,
                            "gross_cents": gross, "interchange_cents": inter,
                            "expected_net_cents": net, "bank_credit_cents": bank,
                            "net_variance_cents": bank - net,
                            "amount_variance_cents": rc - gross})
        unr = [{"auth_code": k[0], "last4": k[1], "amount_cents": rmap[k]} for k in sorted(set(rmap) - set(smap))]
        uns = [{"auth_code": k[0], "last4": k[1], "gross_cents": smap[k][0]} for k in sorted(set(smap) - set(rmap))]
        tr = sum(x["receipt_cents"] for x in matched)
        tg = sum(x["gross_cents"] for x in matched)
        ti = sum(x["interchange_cents"] for x in matched)
        te = sum(x["expected_net_cents"] for x in matched)
        tb = sum(x["bank_credit_cents"] for x in matched)
        return {"task_id": tid, "status": "valid", "matched_count": len(matched),
                "matched": matched, "unmatched_receipts": unr, "unmatched_settlements": uns,
                "total_receipt_cents": tr, "total_gross_cents": tg,
                "total_interchange_cents": ti, "total_expected_net_cents": te,
                "total_bank_credit_cents": tb, "net_variance_cents": tb - te,
                "receipt_vs_gross_variance_cents": tr - tg}

    CHECK_FNS = {
        "med-charge-lag-days-cutoff-audit": fn_check_charge_lag,
        "med-charity-eca-120-240-clock": fn_check_eca_clock,
        "med-chart-deficiency-30d-cop-tracker": fn_check_chart_cop,
        "med-clinic-copay-pos-collection-tie": fn_check_copay_tie,
        "med-clinic-credit-card-merchant-tie": fn_check_merchant_tie,
    }
    return CHECK_FNS


def _init_b2():
    def check_deposit(tid, d, u):
        a = u.int_in(d.get("deposit_cents"), 0, 1000000000)
        b = u.int_in(d.get("responsibility_cents"), 0, 1000000000)
        if a is None or b is None:
            return u.inv(tid, "bad_amt")
        diff = a - b
        if diff > 0:
            ans = {"task_id": tid, "status": "valid", "outcome": "refund",
                   "amount_cents": diff, "deposit_cents": a, "responsibility_cents": b}
        elif diff < 0:
            ans = {"task_id": tid, "status": "valid", "outcome": "bill",
                   "amount_cents": -diff, "deposit_cents": a, "responsibility_cents": b}
        else:
            ans = {"task_id": tid, "status": "valid", "outcome": "settled",
                   "amount_cents": 0, "deposit_cents": a, "responsibility_cents": b}
        return ans

    def check_turnover(tid, d, u):
        t = []
        for k in ("arrive", "intake_start", "intake_end", "provider_start", "provider_end", "out"):
            x = u.int_in(d.get(k), 0, 1440000)
            if x is None:
                return u.inv(tid, "bad_time")
            t.append(x)
        if any(t[j] > t[j + 1] for j in range(5)):
            return u.inv(tid, "bad_order")
        phases = {
            "waiting": t[1] - t[0], "intake": t[2] - t[1],
            "provider_wait": t[3] - t[2], "consult": t[4] - t[3],
            "checkout": t[5] - t[4],
        }
        return {"task_id": tid, "status": "valid", "phases": phases, "total_minutes": t[5] - t[0]}

    def check_slots(tid, d, u):
        sess = u.int_in(d.get("session_minutes"), 1, 1440)
        if sess is None:
            return u.inv(tid, "bad_sess")
        raw = d.get("slot_minutes")
        if type(raw) is not list or len(raw) < 1 or len(raw) > 64:
            return u.inv(tid, "bad_slots")
        vals = [u.int_in(x, 5, 480) for x in raw]
        for v in vals:
            if v is None:
                return u.inv(tid, "bad_slot")
        used = sum(vals)
        if used > sess:
            return u.inv(tid, "over_cap")
        return {"task_id": tid, "status": "valid", "slot_count": len(vals),
                "used_minutes": used, "remaining_minutes": sess - used}

    def check_triage(tid, d, u):
        pr = d.get("priority")
        if not isinstance(pr, str) or pr not in ("urgent", "routine"):
            return u.inv(tid, "bad_prio")
        start_day = u.parse_date(d.get("created_day"))
        end_day = u.parse_date(d.get("closed_day"))
        if start_day is None or end_day is None:
            return u.inv(tid, "bad_date")
        sh = u.int_in(d.get("created_hour"), 0, 23)
        eh = u.int_in(d.get("closed_hour"), 0, 23)
        if sh is None or eh is None:
            return u.inv(tid, "bad_hour")
        so, eo = start_day.toordinal(), end_day.toordinal()
        if (so, sh) > (eo, eh):
            return u.inv(tid, "bad_range")
        if eo - so > 366:
            return u.inv(tid, "too_long")
        acc = 0
        cur = so
        while cur <= eo:
            weekend = (cur - 1) % 7 >= 5
            if not weekend:
                lo = sh * 60 if cur == so else 0
                hi = eh * 60 if cur == eo else 1440
                x = max(lo, 540)
                y = min(hi, 1020)
                if y > x:
                    acc += y - x
            cur += 1
        tgt = 60 if pr == "urgent" else 1440
        return {"task_id": tid, "status": "valid", "priority": pr,
                "business_minutes": acc, "sla_target_minutes": tgt, "sla_met": acc <= tgt}

    def check_writeoff(tid, d, u):
        reason = d.get("reason_code")
        if not isinstance(reason, str) or reason not in ("contract", "charity", "bad_debt", "coding", "dupe"):
            return u.inv(tid, "bad_reason")
        amt = u.int_in(d.get("amount_cents"), 0, 1000000000)
        if amt is None:
            return u.inv(tid, "bad_amt")
        role = d.get("role")
        if not isinstance(role, str) or role not in ("staff", "manager", "director"):
            return u.inv(tid, "bad_role")
        if reason == "contract" or amt <= 5000:
            req = "staff"
            rank = 0
        elif amt <= 50000:
            req = "manager"
            rank = 1
        else:
            req = "director"
            rank = 2
        allowed = role == "director" or (role == "manager" and rank <= 1) or rank == 0
        return {"task_id": tid, "status": "valid", "reason_code": reason,
                "amount_cents": amt, "role": role, "required_role": req,
                "approved": allowed}

    CHECK_FNS = {
        "med-clinic-room-deposit-reconcile": check_deposit,
        "med-clinic-room-turnover-throughput": check_turnover,
        "med-clinic-template-slot-capacity": check_slots,
        "med-clinic-triage-inbox-sla-metrics": check_triage,
        "med-clinic-writeoff-approval-matrix": check_writeoff,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_mod22(tid, d, u):
        claim_type = d.get("claim_type")
        if not isinstance(claim_type, str) or claim_type not in ("professional", "facility"):
            return u.inv(tid, "bad_ct")
        pwk_flag = d.get("pwk")
        if pwk_flag is not True and pwk_flag is not False:
            return u.inv(tid, "bad_pwk")
        pct_val = u.int_in(d.get("pct"), 0, 500)
        if pct_val is None:
            return u.inv(tid, "bad_pct")
        mins_val = u.int_in(d.get("mins"), 0, 600)
        if mins_val is None:
            return u.inv(tid, "bad_mins")
        note_val = u.str_id(d.get("note"), 120)
        if note_val is None:
            return u.inv(tid, "bad_note")
        if pwk_flag is False:
            return u.inv(tid, "no_pwk")
        if pct_val < 5 and mins_val < 15:
            return u.inv(tid, "low_inc")
        return {
            "task_id": tid,
            "status": "valid",
            "claim_type": claim_type,
            "pwk": True,
            "pct": pct_val,
            "mins": mins_val,
            "review": pct_val >= 50 or mins_val >= 60,
        }

    def fn_check_mod24(tid, d, u):
        modifier = u.str_id(d.get("mod"), 8)
        if modifier != "24":
            return u.inv(tid, "bad_mod")
        em_dx = u.str_id(d.get("edx"), 16)
        if em_dx is None:
            return u.inv(tid, "bad_dx")
        surg_dx = u.str_id(d.get("sdx"), 16)
        if surg_dx is None:
            return u.inv(tid, "bad_dx")
        day = u.int_in(d.get("day"), 0, 365)
        if day is None:
            return u.inv(tid, "bad_day")
        window = u.int_in(d.get("win"), 0, 365)
        if window is None or (window != 10 and window != 90):
            return u.inv(tid, "bad_win")
        if day > window:
            return u.inv(tid, "out_win")
        if em_dx == surg_dx:
            return u.inv(tid, "same_dx")
        if em_dx[:3] == "Z48":
            return u.inv(tid, "z48_dx")
        return {
            "task_id": tid,
            "status": "valid",
            "modifier": "24",
            "win": window,
            "day": day,
            "unrelated": True,
        }

    def fn_check_mod32(tid, d, u):
        modifier = u.str_id(d.get("mod"), 8)
        if modifier != "32":
            return u.inv(tid, "bad_mod")
        program = u.str_id(d.get("ctype"), 16)
        if program is None:
            return u.inv(tid, "bad_ct")
        if program not in ("wc_ime", "dis_exam", "ins_2nd"):
            return u.inv(tid, "prev_use" if program == "preventive" else "bad_ct")
        documented = d.get("doc")
        if documented is not True and documented is not False:
            return u.inv(tid, "bad_doc")
        code = u.str_id(d.get("cpt"), 16)
        if code is None:
            return u.inv(tid, "bad_cpt")
        if documented is False:
            return u.inv(tid, "no_doc")
        if code[:3] == "994":
            return u.inv(tid, "prev_use")
        return {
            "task_id": tid,
            "status": "valid",
            "modifier": "32",
            "documented": True,
            "second_opinion": program == "ins_2nd",
        }

    def fn_check_mod52(tid, d, u):
        modifier = u.str_id(d.get("mod"), 4)
        if modifier is None or modifier not in ("52", "53", "73", "74"):
            return u.inv(tid, "bad_mod")
        claim_type = u.str_id(d.get("ct"), 8)
        if claim_type is None or claim_type not in ("prof", "asc", "opps", "837i"):
            return u.inv(tid, "bad_ct")
        code = u.str_id(d.get("cpt"), 16)
        if code is None:
            return u.inv(tid, "bad_cpt")
        allowed_ct = {
            "52": ("prof", "asc", "opps", "837i"),
            "53": ("prof",),
            "73": ("837i", "opps", "asc"),
            "74": ("837i", "opps", "asc"),
        }
        if claim_type not in allowed_ct[modifier]:
            return u.inv(tid, "bad_matrix")
        if modifier == "52" and code[:3] == "992":
            return u.inv(tid, "em_no52")
        return {
            "task_id": tid,
            "status": "valid",
            "modifier": modifier,
            "claim_type": claim_type,
            "payable": True,
        }

    def fn_check_mod90(tid, d, u):
        modifier = u.str_id(d.get("mod"), 4)
        if modifier != "90":
            return u.inv(tid, "bad_mod")
        billing_clia = u.str_id(d.get("bill"), 16)
        if billing_clia is None:
            return u.inv(tid, "bad_bill")
        reference_clia = u.str_id(d.get("ref"), 16)
        if reference_clia is None:
            return u.inv(tid, "bad_ref")
        if billing_clia == reference_clia:
            return u.inv(tid, "same_clia")
        return {
            "task_id": tid,
            "status": "valid",
            "modifier": "90",
            "distinct": True,
            "purchased_lab": True,
        }

    CHECK_FNS = {
        "med-cpt-modifier-22-increased-proc": fn_check_mod22,
        "med-cpt-modifier-24-unrelated-em-audit": fn_check_mod24,
        "med-cpt-modifier-32-mandated-check": fn_check_mod32,
        "med-cpt-modifier-52-53-reduced-check": fn_check_mod52,
        "med-cpt-modifier-90-reference-lab": fn_check_mod90,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "CAQH ProView 8-digit provider ID vs NPPES NPI & DEA cross-file reconciliation": "med-caqh-provider-id-npi-link-audit",
  "Condition Code 44 inpatient-to-outpatient status conversion billing split": "med-cc44-obs-to-inpatient-split",
  "CMS Certification Number (CCN/OSCAR 6-char) state & facility-type parser": "med-ccn-oscar-6char-facility-parse",
  "Clinical documentation improvement (CDI) query log to SLA & impact CSV": "med-cdi-query-sla-aging-tracker",
  "Dental-medical crossover claim CDT D-codes to required ICD-10-CM check": "med-cdt-to-icd10cm-dental-dx-pair",
  "Encounter DOS vs charge-entry post date CSV to provider lag-days & cutoff": "med-charge-lag-days-cutoff-audit",
  "First post-discharge patient statement dates to 120d/240d 501(r) timeline": "med-charity-eca-120-240-clock",
  "HIM inpatient chart deficiency log vs 30-day CMS CoP completion deadline": "med-chart-deficiency-30d-cop-tracker",
  "Front-desk copay check-in receipts vs EHR arrival log collection-rate audit": "med-clinic-copay-pos-collection-tie",
  "Daily EHR patient payment log vs merchant processor settlement & fee tie": "med-clinic-credit-card-merchant-tie",
  "Pre-service surgical/procedure patient deposits vs post-adjudication refund": "med-clinic-room-deposit-reconcile",
  "Outpatient exam-room RTLS timestamps (arrive -> intake -> provider -> out)": "med-clinic-room-turnover-throughput",
  "Provider clinic schedule templates vs FTE hours & double-book collision": "med-clinic-template-slot-capacity",
  "Patient portal/phone message queue timestamps to business-hour SLA rollup": "med-clinic-triage-inbox-sla-metrics",
  "Billing adjustment & bad-debt write-off batch vs tiered approval authority": "med-clinic-writeoff-approval-matrix",
  "Unusual procedural services modifier 22 attachment & surgical-time delta": "med-cpt-modifier-22-increased-proc",
  "Post-op E/M modifier 24 claims ICD-10 diagnosis vs surgical code conflict": "med-cpt-modifier-24-unrelated-em-audit",
  "Mandated-service modifier 32 claims payer/court-order documentation check": "med-cpt-modifier-32-mandated-check",
  "Reduced-service mod 52 vs discontinued mod 53 vs modifier 73/74 check": "med-cpt-modifier-52-53-reduced-check",
  "Outside reference-lab modifier 90 vs billing-entity CLIA ID mismatch check": "med-cpt-modifier-90-reference-lab"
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
    if len(st) <= 30 and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.split("\n")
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
    body = lines[2:] if len(lines) >= 2 else []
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
        return ["FIX: bad JSON."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: bad JSON."]
    if type(out) is not dict:
        return ["FIX: bad JSON."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if wf_bad not in VERIFIERS:
                return [f"FIX: unknown workflow '{wf_bad}'. Copy the exact workflow slug character-for-character from the Subject-to-workflow table."]
            return ["FIX: renderer rejected extraction JSON. Output only keys workflow and fields with exact field names and JSON types."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return [f"FIX: wrong workflow '{tid}'; match the Subject line to the exact workflow slug in the table."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        if isinstance(raw_pay, dict):
            n_int = sum(1 for v in raw_pay.values() if type(v) is int)
            n_str = sum(1 for v in raw_pay.values() if type(v) is str)
            cnt_hint = f" The memo has EXACTLY {len(raw_pay)} bullet key(s) ({n_int} unquoted integer(s), {n_str} string(s)); output ONLY those keys, never quote unquoted integers, never drop quotes from quoted strings."
        else:
            cnt_hint = ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or renamed key in fields (or wrong container type).{cnt_hint} Keep quoted strings as single JSON strings (never arrays/objects)."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: fields omitted required memo key(s).{cnt_hint} Copy EVERY bullet from the memo verbatim into fields."]
        return [f"FIX: extracted fields disagree with the request memo.{cnt_hint} Keep exact key names, quoted strings as strings, unquoted integers as bare JSON numbers, and arrays verbatim."]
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
