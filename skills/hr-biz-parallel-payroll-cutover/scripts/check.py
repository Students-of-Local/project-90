#!/usr/bin/env python3
"""Clean-room independent verifier for hr-biz-parallel-payroll-cutover."""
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
  "hr-biz-parallel-payroll-cutover": "hr-biz-parallel-payroll-cutover",
  "hr-biz-payroll-audit-phantom-ee": "hr-biz-payroll-audit-phantom-ee",
  "hr-biz-payroll-bank-nacha-audit": "hr-biz-payroll-bank-nacha-audit",
  "hr-biz-payroll-tax-escrow-recon": "hr-biz-payroll-tax-escrow-recon",
  "hr-biz-peo-vs-inhouse-cost-model": "hr-biz-peo-vs-inhouse-cost-model",
  "hr-pto-cashout-constructive-rec": "hr-pto-cashout-constructive-rec",
  "hr-pto-seattle-gig-app-sick": "hr-pto-seattle-gig-app-sick",
  "hr-safety-audiometric-sts-log": "hr-safety-audiometric-sts-log",
  "hr-safety-forklift-3yr-eval": "hr-safety-forklift-3yr-eval",
  "hr-safety-loto-annual-inspect": "hr-safety-loto-annual-inspect",
  "hr-screen-union-apprentice-tier": "hr-screen-union-apprentice-tier",
  "hr-sep-deferred-comp-409a-6mo": "hr-sep-deferred-comp-409a-6mo",
  "hr-sep-laptop-asset-return-log": "hr-sep-laptop-asset-return-log",
  "hr-sep-offboard-access-revoke": "hr-sep-offboard-access-revoke",
  "hr-sep-rif-budget-payback-model": "hr-sep-rif-budget-payback-model",
  "hr-tax-imputed-auto-alvc-lease": "hr-tax-imputed-auto-alvc-lease",
  "hr-tax-ny-mctmt-zone-tier": "hr-tax-ny-mctmt-zone-tier",
  "hr-tax-payroll-gl-costcenter": "hr-tax-payroll-gl-costcenter",
  "hr-tax-s-corp-2pct-health-w2": "hr-tax-s-corp-2pct-health-w2",
  "hr-tax-sui-wage-base-transfer": "hr-tax-sui-wage-base-transfer"
}
REQ_FIELDS = {
  "hr-biz-parallel-payroll-cutover": [
    "rows"
  ],
  "hr-biz-payroll-audit-phantom-ee": [
    "paid",
    "sso",
    "badge",
    "loa"
  ],
  "hr-biz-payroll-bank-nacha-audit": [
    "e",
    "cc",
    "ch",
    "cd",
    "cr",
    "ad",
    "ac"
  ],
  "hr-biz-payroll-tax-escrow-recon": [
    "debits",
    "filings"
  ],
  "hr-biz-peo-vs-inhouse-cost-model": [
    "n",
    "pp",
    "ps",
    "pw",
    "pb",
    "sp",
    "ss",
    "sw",
    "sb"
  ],
  "hr-pto-cashout-constructive-rec": [
    "emp",
    "elec_date",
    "tax_year",
    "hours",
    "rate_cents"
  ],
  "hr-pto-seattle-gig-app-sick": [
    "driver_id",
    "sea_days",
    "work_days",
    "comp_cents"
  ],
  "hr-safety-audiometric-sts-log": [
    "emp",
    "test_date",
    "notice_date",
    "rows"
  ],
  "hr-safety-forklift-3yr-eval": [
    "emp",
    "site",
    "last_eval",
    "as_of"
  ],
  "hr-safety-loto-annual-inspect": [
    "emp",
    "reviewer",
    "insp_date",
    "as_of"
  ],
  "hr-screen-union-apprentice-tier": [
    "site",
    "worker_ids",
    "apprentice_ids"
  ],
  "hr-sep-deferred-comp-409a-6mo": [
    "employee_id",
    "separation_date",
    "payout_date",
    "top_50",
    "owner_1pct"
  ],
  "hr-sep-laptop-asset-return-log": [
    "employee_id",
    "termination_date",
    "as_of_date",
    "assigned_serials",
    "delivered_serials"
  ],
  "hr-sep-offboard-access-revoke": [
    "site"
  ],
  "hr-sep-rif-budget-payback-model": [
    "department",
    "roster_ids",
    "monthly_savings",
    "severance_cost",
    "cobra_cost"
  ],
  "hr-tax-imputed-auto-alvc-lease": [
    "employee_id",
    "fmv_dollars",
    "personal_miles",
    "total_miles"
  ],
  "hr-tax-ny-mctmt-zone-tier": [
    "quarter",
    "county",
    "payroll_cents"
  ],
  "hr-tax-payroll-gl-costcenter": [],
  "hr-tax-s-corp-2pct-health-w2": [],
  "hr-tax-sui-wage-base-transfer": [
    "from_state",
    "to_state",
    "ytd_wages_cents",
    "new_wages_cents"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "hr-biz-parallel-payroll-cutover": [
    "rows",
    "rows_csv"
  ],
  "hr-biz-payroll-audit-phantom-ee": [
    "badge",
    "loa",
    "paid",
    "sso"
  ],
  "hr-biz-payroll-bank-nacha-audit": [
    "ac",
    "ad",
    "cc",
    "cd",
    "ch",
    "cr",
    "e"
  ],
  "hr-biz-payroll-tax-escrow-recon": [
    "debits",
    "filings"
  ],
  "hr-biz-peo-vs-inhouse-cost-model": [
    "n",
    "pb",
    "pp",
    "ps",
    "pw",
    "sb",
    "sp",
    "ss",
    "sw"
  ],
  "hr-pto-cashout-constructive-rec": [
    "elec_date",
    "emp",
    "hours",
    "rate_cents",
    "tax_year"
  ],
  "hr-pto-seattle-gig-app-sick": [
    "comp_cents",
    "driver_id",
    "sea_days",
    "work_days"
  ],
  "hr-safety-audiometric-sts-log": [
    "emp",
    "notice_date",
    "rows",
    "rows_csv",
    "test_date"
  ],
  "hr-safety-forklift-3yr-eval": [
    "as_of",
    "emp",
    "inc_date",
    "last_eval",
    "reval_date",
    "site"
  ],
  "hr-safety-loto-annual-inspect": [
    "as_of",
    "emp",
    "insp_date",
    "reviewer"
  ],
  "hr-screen-union-apprentice-tier": [
    "apprentice_ids",
    "site",
    "worker_ids"
  ],
  "hr-sep-deferred-comp-409a-6mo": [
    "employee_id",
    "owner_1pct",
    "payout_date",
    "separation_date",
    "top_50"
  ],
  "hr-sep-laptop-asset-return-log": [
    "as_of_date",
    "assigned_serials",
    "delivered_serials",
    "employee_id",
    "termination_date"
  ],
  "hr-sep-offboard-access-revoke": [
    "events",
    "events_csv",
    "site"
  ],
  "hr-sep-rif-budget-payback-model": [
    "cobra_cost",
    "department",
    "monthly_savings",
    "roster_ids",
    "severance_cost"
  ],
  "hr-tax-imputed-auto-alvc-lease": [
    "employee_id",
    "fmv_dollars",
    "personal_miles",
    "total_miles"
  ],
  "hr-tax-ny-mctmt-zone-tier": [
    "county",
    "payroll_cents",
    "quarter"
  ],
  "hr-tax-payroll-gl-costcenter": [
    "payroll_csv",
    "rows"
  ],
  "hr-tax-s-corp-2pct-health-w2": [
    "benefits_csv",
    "rows"
  ],
  "hr-tax-sui-wage-base-transfer": [
    "from_state",
    "new_wages_cents",
    "to_state",
    "ytd_wages_cents"
  ]
}.items()}
CSV_MODES = {
  "hr-biz-parallel-payroll-cutover": [
    "rows",
    "rows_csv"
  ],
  "hr-safety-audiometric-sts-log": [
    "rows",
    "rows_csv"
  ],
  "hr-sep-offboard-access-revoke": [
    "events",
    "events_csv"
  ],
  "hr-tax-payroll-gl-costcenter": [
    "rows",
    "payroll_csv"
  ],
  "hr-tax-s-corp-2pct-health-w2": [
    "rows",
    "benefits_csv"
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
    def fn_check_payroll_cutover(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"rows", "rows_csv"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        has_rows = "rows" in d and d["rows"] is not None
        has_csv = "rows_csv" in d and d["rows_csv"] is not None
        if not has_rows and not has_csv:
            return u.need(tid, ["rows"])
        header = ("id", "side", "gross", "tax", "k401", "health", "net")
        recs = []
        if has_rows:
            if not isinstance(d["rows"], list):
                return u.inv(tid, "bad_field")
            for row in d["rows"]:
                if not isinstance(row, (list, tuple)) or len(row) != 7:
                    return u.inv(tid, "bad_field")
                vals = [None] * 7
                vals[0] = u.str_id(row[0], 80)
                vals[1] = u.str_id(row[1], 8)
                vals[2] = u.int_in(row[2], 0, 1000000000000)
                vals[3] = u.str_id(row[3], 8)
                vals[4] = u.int_in(row[4], 0, 1000000000000)
                vals[5] = u.int_in(row[5], 0, 1000000000000)
                vals[6] = u.int_in(row[6], 0, 1000000000000)
                if any(v is None for v in vals) or vals[1] not in ("legacy", "new"):
                    return u.inv(tid, "bad_field")
                recs.append(tuple(vals))
        else:
            if not isinstance(d["rows_csv"], str):
                return u.inv(tid, "bad_field")
            table = u.parse_csv(d["rows_csv"], header)
            if table is None:
                return u.inv(tid, "bad_field")
            if len(table) > 0 and len(table[0]) == 7 and table[0][0] == "id" and table[0][1] == "side":
                table = table[1:]
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 7:
                    return u.inv(tid, "bad_field")
                vals = [None] * 7
                vals[0] = u.str_id(row[0], 80)
                vals[1] = u.str_id(row[1], 8)
                vals[2] = u.csv_int(row[2], 0, 1000000000000)
                vals[3] = u.str_id(row[3], 8)
                vals[4] = u.csv_int(row[4], 0, 1000000000000)
                vals[5] = u.csv_int(row[5], 0, 1000000000000)
                vals[6] = u.csv_int(row[6], 0, 1000000000000)
                if any(v is None for v in vals) or vals[1] not in ("legacy", "new"):
                    return u.inv(tid, "bad_field")
                recs.append(tuple(vals))
        leg = {}
        new = {}
        for rec in recs:
            bucket = leg if rec[1] == "legacy" else new
            if rec[0] in bucket:
                return u.inv(tid, "bad_field")
            bucket[rec[0]] = (rec[2], rec[3], rec[4], rec[5], rec[6])
        if set(leg) != set(new):
            return u.inv(tid, "bad_field")
        drift_count = 0
        max_drift = 0
        net_delta = 0
        for rid in leg:
            a = leg[rid]
            b = new[rid]
            dmax = 0
            for idx in (0, 2, 3, 4):
                delta = abs(b[idx] - a[idx])
                if delta > dmax:
                    dmax = delta
            net_delta += b[4] - a[4]
            if a[1] != b[1] or dmax != 0:
                drift_count += 1
            if dmax > max_drift:
                max_drift = dmax
        return {"task_id": tid, "status": "valid", "drift_count": drift_count, "max_drift_cents": max_drift, "net_delta_cents": net_delta, "clean": drift_count == 0}

    def fn_check_phantom_ee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"paid", "sso", "badge", "loa"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        missing = []
        for name in ("paid", "sso", "badge", "loa"):
            if name not in d or d[name] is None:
                missing.append(name)
        if len(missing) > 0:
            return u.need(tid, missing)
        sets = {}
        for name in ("paid", "sso", "badge", "loa"):
            raw = d[name]
            if not isinstance(raw, list):
                return u.inv(tid, "bad_field")
            out = set()
            for item in raw:
                sid = u.str_id(item, 80)
                if sid is None:
                    return u.inv(tid, "bad_field")
                out.add(sid)
            sets[name] = out
        ghosts = 0
        for x in sets["paid"]:
            if x not in sets["sso"] and x not in sets["badge"] and x not in sets["loa"]:
                ghosts += 1
        return {"task_id": tid, "status": "valid", "ghost_count": ghosts, "clean": ghosts == 0}

    def fn_check_nacha_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"e", "cc", "ch", "cd", "cr", "ad", "ac"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        missing = []
        for name in ("e", "cc", "ch", "cd", "cr", "ad", "ac"):
            if name not in d or d[name] is None:
                missing.append(name)
        if len(missing) > 0:
            return u.need(tid, missing)
        raw = d["e"]
        if not isinstance(raw, list):
            return u.inv(tid, "bad_field")
        cc = u.int_in(d["cc"], 0, 1000000)
        ch = u.int_in(d["ch"], 0, 9999999999)
        cd = u.int_in(d["cd"], 0, 1000000000000)
        cr = u.int_in(d["cr"], 0, 1000000000000)
        ad = u.int_in(d["ad"], 0, 1000000000000)
        ac = u.int_in(d["ac"], 0, 1000000000000)
        if any(x is None for x in (cc, ch, cd, cr, ad, ac)):
            return u.inv(tid, "bad_field")
        count = 0
        hash_sum = 0
        debit_total = 0
        credit_total = 0
        aba_ok = True
        for item in raw:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_field")
            for k in item:
                if k not in {"aba", "c", "k"}:
                    return u.inv(tid, "bad_field")
            if "aba" not in item or "c" not in item or "k" not in item:
                return u.inv(tid, "bad_field")
            aba = item["aba"]
            cents = u.int_in(item["c"], 0, 1000000000000)
            kind = item["k"]
            if not isinstance(aba, str) or cents is None or not isinstance(kind, str) or kind not in ("D", "C"):
                return u.inv(tid, "bad_field")
            if len(aba) == 9 and all(c in "0123456789" for c in aba):
                total = 0
                weights = (3, 7, 1)
                for i in range(9):
                    total += int(aba[i]) * weights[i % 3]
                if total % 10 != 0:
                    aba_ok = False
                first8 = int(aba[0:8])
            else:
                aba_ok = False
                first8 = 0
            count += 1
            hash_sum = (hash_sum + first8) % 10000000000
            if kind == "D":
                debit_total += cents
            else:
                credit_total += cents
        count_ok = cc == count
        hash_ok = ch == hash_sum
        debit_ok = cd == debit_total and ad == debit_total
        credit_ok = cr == credit_total and ac == credit_total
        reconciled = count_ok and hash_ok and debit_ok and credit_ok and aba_ok
        return {"task_id": tid, "status": "valid", "count_ok": count_ok, "hash_ok": hash_ok, "debit_ok": debit_ok, "credit_ok": credit_ok, "aba_ok": aba_ok, "reconciled": reconciled}

    def fn_check_tax_escrow(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"debits", "filings"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        missing = []
        for name in ("debits", "filings"):
            if name not in d or d[name] is None:
                missing.append(name)
        if len(missing) > 0:
            return u.need(tid, missing)
        totals = {}
        for name in ("debits", "filings"):
            raw = d[name]
            if not isinstance(raw, list):
                return u.inv(tid, "bad_field")
            book = {}
            for item in raw:
                if not isinstance(item, (list, tuple)) or len(item) != 2:
                    return u.inv(tid, "bad_field")
                jur = u.str_id(item[0], 20)
                cents = u.int_in(item[1], 0, 1000000000000)
                if jur is None or cents is None:
                    return u.inv(tid, "bad_field")
                book[jur] = book.get(jur, 0) + cents
            totals[name] = book
        variance = 0
        unremitted = 0
        keys = set(totals["debits"].keys())
        keys |= set(totals["filings"].keys())
        for jur in keys:
            diff = totals["debits"].get(jur, 0) - totals["filings"].get(jur, 0)
            variance += abs(diff)
            if diff > 0:
                unremitted += diff
        return {"task_id": tid, "status": "valid", "variance_cents": variance, "unremitted_cents": unremitted, "tied": variance == 0}

    def fn_check_peo_tco(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"n", "pp", "ps", "pw", "pb", "sp", "ss", "sw", "sb"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        missing = []
        for name in ("n", "pp", "ps", "pw", "pb", "sp", "ss", "sw", "sb"):
            if name not in d or d[name] is None:
                missing.append(name)
        if len(missing) > 0:
            return u.need(tid, missing)
        n = u.int_in(d["n"], 1, 1000000)
        vals = {}
        for name in ("pp", "ps", "pw", "pb", "sp", "ss", "sw", "sb"):
            v = u.int_in(d[name], 0, 1000000000000)
            if v is None:
                return u.inv(tid, "bad_field")
            vals[name] = v
        if n is None:
            return u.inv(tid, "bad_field")
        peo = (vals["pp"] * 12 * n) + vals["ps"] + vals["pw"] + vals["pb"]
        sa = (vals["sp"] * 12 * n) + vals["ss"] + vals["sw"] + vals["sb"]
        delta = sa - peo
        return {"task_id": tid, "status": "valid", "peo_annual_cents": peo, "standalone_annual_cents": sa, "delta_cents": delta, "peo_cheaper": delta > 0, "standalone_cheaper": delta < 0}

    CHECK_FNS = {
        "hr-biz-parallel-payroll-cutover": fn_check_payroll_cutover,
        "hr-biz-payroll-audit-phantom-ee": fn_check_phantom_ee,
        "hr-biz-payroll-bank-nacha-audit": fn_check_nacha_audit,
        "hr-biz-payroll-tax-escrow-recon": fn_check_tax_escrow,
        "hr-biz-peo-vs-inhouse-cost-model": fn_check_peo_tco,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_pto(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        emp = u.str_id(d.get("emp"))
        ed = u.parse_date(d.get("elec_date"))
        ty = u.int_in(d.get("tax_year"), 1900, 2100)
        hrs = u.int_in(d.get("hours"), 1, 10000)
        rate = u.int_in(d.get("rate_cents"), 0, 10000000)
        if emp is None or ed is None or ty is None or hrs is None or rate is None:
            return u.inv(tid, "bad_field")
        if not ed.year < ty:
            return u.inv(tid, "late_elec")
        total = hrs * rate
        return {"task_id": tid, "status": "valid", "emp": emp,
                "tax_year": ty, "irrevocable": True, "cashout_cents": total}

    def fn_check_psst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        drv = u.str_id(d.get("driver_id"))
        sd = u.int_in(d.get("sea_days"), 0, 366)
        wd = u.int_in(d.get("work_days"), 1, 366)
        cc = u.int_in(d.get("comp_cents"), 0, 100000000)
        if drv is None or sd is None or wd is None or cc is None:
            return u.inv(tid, "bad_field")
        if sd > wd:
            return u.inv(tid, "bad_days")
        rate = u.div_he(cc, wd)
        return {"task_id": tid, "status": "valid", "driver_id": drv,
                "psst_days": sd // 30, "daily_rate_cents": rate}

    def fn_check_audiogram(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        emp = u.str_id(d.get("emp"))
        td = u.parse_date(d.get("test_date"))
        nd = u.parse_date(d.get("notice_date"))
        if emp is None or td is None or nd is None:
            return u.inv(tid, "bad_field")
        ndays = (nd - td).days
        if ndays < 0:
            return u.inv(tid, "bad_date")
        raw = d.get("rows_csv")
        shifts = []
        flags = []
        if raw is not None:
            rows = u.parse_csv(raw, ("freq", "current_db", "baseline_db", "notified"), max_rows=3)
            if rows is None or len(rows) != 3:
                return u.inv(tid, "bad_csv")
            seen = []
            for row in rows:
                if type(row) is not list or len(row) != 4:
                    return u.inv(tid, "bad_csv")
                f = u.csv_int(row[0], 0, 20000)
                c = u.csv_int(row[1], -20, 140)
                b = u.csv_int(row[2], -20, 140)
                n = u.csv_bool(row[3])
                if f is None or c is None or b is None or n is None:
                    return u.inv(tid, "bad_csv")
                if f not in (2000, 3000, 4000) or f in seen:
                    return u.inv(tid, "bad_csv")
                seen.append(f)
                shifts.append(c - b)
                flags.append(n)
            if len(seen) != 3:
                return u.inv(tid, "bad_csv")
        else:
            rows = d.get("rows")
            if type(rows) is not list or len(rows) != 3:
                return u.inv(tid, "bad_rows")
            for item in rows:
                if type(item) is not list or len(item) != 3:
                    return u.inv(tid, "bad_rows")
                c = u.int_in(item[0], -20, 140)
                b = u.int_in(item[1], -20, 140)
                n = item[2]
                if c is None or b is None or type(n) is not bool:
                    return u.inv(tid, "bad_rows")
                shifts.append(c - b)
                flags.append(n)
        total_shift = 0
        for x in shifts:
            total_shift += x
        avg = u.div_he(total_shift, 3)
        sts = avg >= 10
        notified = True
        for n in flags:
            if not n:
                notified = False
        if sts and ndays > 21:
            return u.inv(tid, "late_notice")
        if sts and not notified:
            return u.inv(tid, "no_notice")
        return {"task_id": tid, "status": "valid", "emp": emp, "avg_shift": avg,
                "sts": sts, "notice_days": ndays, "log300": sts}

    def fn_check_pit(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        emp = u.str_id(d.get("emp"))
        site = u.str_id(d.get("site"))
        le = u.parse_date(d.get("last_eval"))
        ao = u.parse_date(d.get("as_of"))
        if emp is None or site is None or le is None or ao is None:
            return u.inv(tid, "bad_field")
        if le > ao:
            return u.inv(tid, "bad_date")
        if (le.year, le.month, le.day) < (ao.year - 3, ao.month, ao.day):
            return u.inv(tid, "stale_eval")
        inc = d.get("inc_date")
        rev = d.get("reval_date")
        if inc is None:
            if rev is not None:
                return u.inv(tid, "bad_reval")
        else:
            incd = u.parse_date(inc)
            if incd is None:
                return u.inv(tid, "bad_field")
            if rev is None:
                return u.inv(tid, "no_reval")
            revd = u.parse_date(rev)
            if revd is None:
                return u.inv(tid, "bad_field")
            if (revd - incd).days < 0 or (revd - incd).days > 1:
                return u.inv(tid, "bad_reval")
        return {"task_id": tid, "status": "valid", "emp": emp,
                "site": site, "eval_ok": True, "incident_ok": True}

    def fn_check_loto(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        emp = u.str_id(d.get("emp"))
        rev = u.str_id(d.get("reviewer"))
        ins = u.parse_date(d.get("insp_date"))
        ao = u.parse_date(d.get("as_of"))
        if emp is None or rev is None or ins is None or ao is None:
            return u.inv(tid, "bad_field")
        if emp == rev:
            return u.inv(tid, "self_review")
        days = (ao - ins).days
        if not (0 <= days <= 365):
            return u.inv(tid, "stale_loto")
        return {"task_id": tid, "status": "valid", "emp": emp,
                "reviewer": rev, "days_ago": days, "compliant": True}

    CHECK_FNS = {
        "hr-pto-cashout-constructive-rec": fn_check_pto,
        "hr-pto-seattle-gig-app-sick": fn_check_psst,
        "hr-safety-audiometric-sts-log": fn_check_audiogram,
        "hr-safety-forklift-3yr-eval": fn_check_pit,
        "hr-safety-loto-annual-inspect": fn_check_loto,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_union(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if any((not isinstance(k, str)) or k not in {"site", "worker_ids", "apprentice_ids"} for k in d):
            return u.inv(tid, "bad_input")
        missing = []
        for f in ("site", "worker_ids", "apprentice_ids"):
            if f not in d or d[f] is None or d[f] == "":
                missing.append(f)
        if missing:
            return u.need(tid, missing)
        site = u.str_id(d["site"])
        if site is None:
            return u.inv(tid, "bad_input")
        w, a = d["worker_ids"], d["apprentice_ids"]
        if type(w) is not list or type(a) is not list or len(w) > 200 or len(a) > 200:
            return u.inv(tid, "bad_input")
        wc = [u.str_id(x, cap=80) for x in w]
        ac = [u.str_id(x, cap=80) for x in a]
        if any(x is None for x in wc) or any(x is None for x in ac):
            return u.inv(tid, "bad_input")
        ws, as_ = set(wc), set(ac)
        if len(ws) != len(wc) or len(as_) != len(ac) or not as_.issubset(ws):
            return u.inv(tid, "bad_input")
        jour = len(ws) - len(as_)
        appr = len(as_)
        return {"task_id": tid, "status": "valid", "site": site,
                "total_workers": len(wc), "journeymen": jour,
                "apprentices": appr, "ratio_limit": 3,
                "compliant": appr <= 3 * jour}

    def fn_check_409a(tid, d, u):
        import calendar
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"employee_id", "separation_date", "payout_date", "top_50", "owner_1pct"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("employee_id", "separation_date", "payout_date", "top_50", "owner_1pct")
                   if f not in d or d[f] is None or d[f] == ""]
        if missing:
            return u.need(tid, missing)
        eid = u.str_id(d["employee_id"])
        sep = u.parse_date(d["separation_date"])
        pay = u.parse_date(d["payout_date"])
        t50, own = d["top_50"], d["owner_1pct"]
        if eid is None or sep is None or pay is None or type(t50) is not bool or type(own) is not bool:
            return u.inv(tid, "bad_input")
        spec = bool(t50 or own)
        earliest = sep
        if spec:
            idx = sep.year * 12 + (sep.month - 1) + 6
            y, mo = idx // 12, idx % 12 + 1
            day = min(sep.day, calendar.monthrange(y, mo)[1])
            earliest = datetime.date(y, mo, day)
        ok = not (pay < earliest)
        return {"task_id": tid, "status": "valid", "employee_id": eid,
                "specified_employee": spec,
                "earliest_payout_date": earliest.isoformat(),
                "payout_ok": ok, "days_early": 0 if ok else (earliest - pay).days}

    def fn_check_asset(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"employee_id", "termination_date", "as_of_date", "assigned_serials", "delivered_serials"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("employee_id", "termination_date", "as_of_date", "assigned_serials", "delivered_serials")
                   if f not in d or d[f] is None or d[f] == ""]
        if missing:
            return u.need(tid, missing)
        eid = u.str_id(d["employee_id"])
        term = u.parse_date(d["termination_date"])
        asof = u.parse_date(d["as_of_date"])
        if eid is None or term is None or asof is None or asof < term:
            return u.inv(tid, "bad_input")
        a, r = d["assigned_serials"], d["delivered_serials"]
        if type(a) is not list or type(r) is not list or len(a) > 200 or len(r) > 200:
            return u.inv(tid, "bad_input")
        ac = [u.str_id(x, cap=80) for x in a]
        rc = [u.str_id(x, cap=80) for x in r]
        if any(x is None for x in ac) or any(x is None for x in rc):
            return u.inv(tid, "bad_input")
        aset, rset = set(ac), set(rc)
        if len(aset) != len(ac) or len(rset) != len(rc) or not rset.issubset(aset):
            return u.inv(tid, "bad_input")
        un = sorted(aset.difference(rset))
        days = (asof - term).days
        return {"task_id": tid, "status": "valid", "employee_id": eid,
                "assigned_count": len(ac), "returned_count": len(rc),
                "unreturned": un, "days_since_termination": days,
                "sla_days": 14, "overdue": bool(un) and days > 14}

    def fn_check_offboard(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"site", "events", "events_csv"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        if "site" not in d or d["site"] is None or d["site"] == "":
            return u.need(tid, ["site"])
        site = u.str_id(d["site"])
        if site is None:
            return u.inv(tid, "bad_input")
        j = d.get("events") if "events" in d else None
        c = d.get("events_csv") if "events_csv" in d else None
        has_j = j is not None and j != ""
        has_c = c is not None and c != ""
        if has_j and has_c:
            return u.inv(tid, "bad_input")
        if not has_j and not has_c:
            return u.need(tid, ["events"])
        header = ("emp_id", "term_minute", "sso_minute", "vpn_minute", "badge_minute")
        rows = []
        if has_j:
            if type(j) is not list or len(j) > 50:
                return u.inv(tid, "bad_input")
            for e in j:
                if type(e) is not dict or any(not isinstance(k, str) for k in e):
                    return u.inv(tid, "bad_input")
                if set(e) != set(header):
                    return u.inv(tid, "bad_input")
                vals = (u.str_id(e["emp_id"]),
                        u.int_in(e["term_minute"], 0, 1000000000),
                        u.int_in(e["sso_minute"], 0, 1000000000),
                        u.int_in(e["vpn_minute"], 0, 1000000000),
                        u.int_in(e["badge_minute"], 0, 1000000000))
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_input")
                rows.append(vals)
        else:
            if not isinstance(c, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(c, header, max_rows=50)
            if not isinstance(parsed, list):
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_input")
                vals = (u.str_id(row[0]),
                        u.csv_int(row[1], 0, 1000000000),
                        u.csv_int(row[2], 0, 1000000000),
                        u.csv_int(row[3], 0, 1000000000),
                        u.csv_int(row[4], 0, 1000000000))
                if any(v is None for v in vals):
                    return u.inv(tid, "bad_input")
                rows.append(vals)
        seen = set()
        out = []
        breaches = 0
        for eid, tm, sm, vm, bm in rows:
            if eid in seen:
                return u.inv(tid, "bad_input")
            seen.add(eid)
            sl = sm - tm if sm > tm else 0
            vl = vm - tm if vm > tm else 0
            bl = bm - tm if bm > tm else 0
            flags = (sl > 15, vl > 240, bl > 240)
            any_b = any(flags)
            if any_b:
                breaches += 1
            out.append({"emp_id": eid, "sso_lag_min": sl, "vpn_lag_min": vl,
                        "badge_lag_min": bl, "breach": any_b})
        return {"task_id": tid, "status": "valid", "site": site,
                "count": len(out), "breach_count": breaches, "results": out}

    def fn_check_rif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"department", "roster_ids", "monthly_savings", "severance_cost", "cobra_cost"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        missing = [f for f in ("department", "roster_ids", "monthly_savings", "severance_cost", "cobra_cost")
                   if f not in d or d[f] is None or d[f] == ""]
        if missing:
            return u.need(tid, missing)
        dept = u.str_id(d["department"])
        if dept is None:
            return u.inv(tid, "bad_input")
        roster = d["roster_ids"]
        if type(roster) is not list or len(roster) > 200:
            return u.inv(tid, "bad_input")
        ids = [u.str_id(x, cap=80) for x in roster]
        if any(x is None for x in ids):
            return u.inv(tid, "bad_input")
        idset = set(ids)
        if len(idset) != len(ids):
            return u.inv(tid, "bad_input")
        save = u.int_in(d["monthly_savings"], 1, 1000000000000)
        sev = u.int_in(d["severance_cost"], 0, 1000000000000)
        cob = u.int_in(d["cobra_cost"], 0, 1000000000000)
        if save is None or sev is None or cob is None:
            return u.inv(tid, "bad_input")
        outlay = sev + cob
        return {"task_id": tid, "status": "valid", "department": dept,
                "headcount": len(ids), "one_time_outlay": outlay,
                "monthly_savings": save,
                "payback_month": (outlay + save - 1) // save}

    CHECK_FNS = {
        "hr-screen-union-apprentice-tier": fn_check_union,
        "hr-sep-deferred-comp-409a-6mo": fn_check_409a,
        "hr-sep-laptop-asset-return-log": fn_check_asset,
        "hr-sep-offboard-access-revoke": fn_check_offboard,
        "hr-sep-rif-budget-payback-model": fn_check_rif,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_alvc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("employee_id", "fmv_dollars", "personal_miles", "total_miles")
        miss = [k for k in keys if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        eid = u.str_id(d.get("employee_id"))
        fmv = u.int_in(d.get("fmv_dollars"), 20000, 99999)
        pm = u.int_in(d.get("personal_miles"), 0, 1000000)
        tm = u.int_in(d.get("total_miles"), 1, 1000000)
        if eid is None or fmv is None or pm is None or tm is None or pm > tm:
            return u.inv(tid, "bad_input")
        alv = (5400 + ((fmv - 20000) // 1000) * 250) * 100
        bp = u.div_he(pm * 10000, tm)
        lease = u.div_he(alv * pm, tm)
        fuel = u.div_he(11 * pm, 2)
        total = lease + fuel
        return {"task_id": tid, "status": "valid", "alv_cents": alv,
                "personal_pct_bp": bp, "fuel_addon_cents": fuel,
                "box1_cents": total, "box3_cents": total, "box5_cents": total}

    def fn_check_mctmt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("quarter", "county", "payroll_cents")
        miss = [k for k in keys if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        q = u.str_id(d.get("quarter"))
        county = d.get("county")
        pay = u.int_in(d.get("payroll_cents"), 0, 10**13)
        if q is None or not isinstance(county, str) or pay is None:
            return u.inv(tid, "bad_input")
        zmap = {"new_york": 1, "kings": 1, "queens": 1, "bronx": 1, "richmond": 1,
                "nassau": 2, "suffolk": 2, "westchester": 2, "rockland": 2,
                "orange": 2, "putnam": 2, "dutchess": 2}
        zone = zmap.get(county.strip().lower())
        if zone is None:
            return u.inv(tid, "bad_input")
        taxable = pay - 31250000
        if taxable < 0:
            taxable = 0
        tax = u.div_he(taxable * 34, 10000)
        return {"task_id": tid, "status": "valid", "zone": zone,
                "threshold_cents": 31250000, "taxable_cents": taxable,
                "rate_bp": 34, "tax_cents": tax}

    def fn_check_payroll_gl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("dept", "gross_cents", "net_cents", "withheld_cents", "er_tax_cents", "benefits_cents")
        recs = []
        if "payroll_csv" in d and d.get("payroll_csv") is not None:
            raw = d.get("payroll_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, hdr, 50)
            if rows is None:
                return u.inv(tid, "bad_input")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 6:
                    return u.inv(tid, "bad_input")
                dept = u.str_id(r[0])
                vals = [u.csv_int(r[i], 0, 10**11) for i in range(1, 6)]
                if dept is None or any(v is None for v in vals):
                    return u.inv(tid, "bad_input")
                recs.append((dept, vals))
        elif "rows" in d and d.get("rows") is not None:
            rows = d.get("rows")
            if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                dept = u.str_id(r.get("dept"))
                vals = [u.int_in(r.get(k), 0, 10**11) for k in ("gross_cents", "net_cents", "withheld_cents", "er_tax_cents", "benefits_cents")]
                if dept is None or any(v is None for v in vals):
                    return u.inv(tid, "bad_input")
                recs.append((dept, vals))
        else:
            return u.need(tid, ["payroll_csv", "rows"])
        if not recs:
            return u.inv(tid, "bad_input")
        tg = tn = tw = te = tb = 0
        for dept, v in recs:
            g, n, w, e, b = v
            if g != n + w:
                return u.inv(tid, "bad_input")
            tg += g; tn += n; tw += w; te += e; tb += b
        dr = tg + te + tb
        cr = tn + tw + te + tb
        return {"task_id": tid, "status": "valid", "row_count": len(recs),
                "total_debits_cents": dr, "total_credits_cents": cr,
                "balanced": dr == cr, "debit_wages_cents": tg,
                "debit_er_tax_cents": te, "debit_benefits_cents": tb,
                "credit_net_cents": tn, "credit_withheld_cents": tw,
                "credit_er_tax_cents": te, "credit_benefits_cents": tb}

    def fn_check_scorp_w2(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        entries = []
        if d.get("benefits_csv") is not None:
            txt = d["benefits_csv"]
            if type(txt) is not str:
                return u.inv(tid, "bad_input")
            tbl = u.parse_csv(txt, ("employee", "owner_gt2", "wages_cents", "health_cents", "hsa_cents"), 50)
            if tbl is None:
                return u.inv(tid, "bad_input")
            for row in tbl:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_input")
                emp_id = u.str_id(row[0])
                is_owner = u.csv_bool(row[1])
                amts = (u.csv_int(row[2], 0, 10**11), u.csv_int(row[3], 0, 10**11), u.csv_int(row[4], 0, 10**11))
                if emp_id is None or is_owner is None or any(x is None for x in amts):
                    return u.inv(tid, "bad_input")
                entries.append((is_owner, *amts))
        elif d.get("rows") is not None:
            src = d["rows"]
            if type(src) is not list or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_input")
            for rec in src:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_input")
                emp_id = u.str_id(rec.get("employee"))
                is_owner = rec.get("owner_gt2")
                amts = (
                    u.int_in(rec.get("wages_cents"), 0, 10**11),
                    u.int_in(rec.get("health_cents"), 0, 10**11),
                    u.int_in(rec.get("hsa_cents"), 0, 10**11),
                )
                if emp_id is None or type(is_owner) is not bool or any(x is None for x in amts):
                    return u.inv(tid, "bad_input")
                entries.append((is_owner, *amts))
        else:
            return u.need(tid, ["benefits_csv", "rows"])
        if not entries:
            return u.inv(tid, "bad_input")
        wages_sum = sum(w for _, w, _, _ in entries)
        own_health = sum(h for own, _, h, _ in entries if own)
        own_hsa = sum(hs for own, _, _, hs in entries if own)
        return {
            "task_id": tid, "status": "valid", "employee_count": len(entries),
            "box1_cents": wages_sum + own_health + own_hsa,
            "box3_cents": wages_sum, "box5_cents": wages_sum,
            "box14_health_cents": own_health, "box12_w_hsa_cents": own_hsa,
        }

    def fn_check_sui(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("from_state", "to_state", "ytd_wages_cents", "new_wages_cents")
        miss = [k for k in keys if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        fs = u.str_id(d.get("from_state"))
        ts = u.str_id(d.get("to_state"))
        ytd = u.int_in(d.get("ytd_wages_cents"), 0, 10**13)
        new = u.int_in(d.get("new_wages_cents"), 0, 10**13)
        if fs is None or ts is None or ytd is None or new is None:
            return u.inv(tid, "bad_input")
        tbl = {"CA": (4700000, 420, True), "NY": (1280000, 490, True),
               "TX": (900000, 270, False), "FL": (700000, 270, False),
               "WA": (7290000, 530, True), "CO": (1740000, 170, True)}
        a = tbl.get(fs.upper())
        b = tbl.get(ts.upper())
        if a is None or b is None or fs.upper() == ts.upper():
            return u.inv(tid, "bad_input")
        base, rate, credit = b
        remaining = base - ytd if credit else base
        if remaining < 0:
            remaining = 0
        taxable = new if new < remaining else remaining
        tax = u.div_he(taxable * rate, 10000)
        return {"task_id": tid, "status": "valid", "credit_allowed": credit,
                "to_base_cents": base, "remaining_base_cents": remaining,
                "to_taxable_cents": taxable, "tax_cents": tax}

    CHECK_FNS = {
        "hr-tax-imputed-auto-alvc-lease": fn_check_alvc,
        "hr-tax-ny-mctmt-zone-tier": fn_check_mctmt,
        "hr-tax-payroll-gl-costcenter": fn_check_payroll_gl,
        "hr-tax-s-corp-2pct-health-w2": fn_check_scorp_w2,
        "hr-tax-sui-wage-base-transfer": fn_check_sui,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Legacy payroll register vs new HRIS parallel test CSV to penny diff QA": "hr-biz-parallel-payroll-cutover",
  "Payroll check register vs IT SSO logins & badge swipes to ghost check": "hr-biz-payroll-audit-phantom-ee",
  "NACHA ACH direct-deposit batch file vs approved payroll register to hash": "hr-biz-payroll-bank-nacha-audit",
  "Payroll provider tax-impound bank debits vs 941/state filings to tie": "hr-biz-payroll-tax-escrow-recon",
  "PEO admin PEPM + bundled SUI/WC rates vs standalone quotes to TCO diff": "hr-biz-peo-vs-inhouse-cost-model",
  "Optional annual PTO buyback election window JSON to IRS constructive-rec": "hr-pto-cashout-constructive-rec",
  "App-based courier/driver trip logs to Seattle PSST day-worked accrual": "hr-pto-seattle-gig-app-sick",
  "Hearing conservation audiogram CSV to OSHA 1910.95 STS 10dB shift QA": "hr-safety-audiometric-sts-log",
  "Warehouse/plant operator roster to OSHA 1910.178 3-year PIT eval log": "hr-safety-forklift-3yr-eval",
  "Authorized maintenance tech roster to OSHA 1910.147 annual LOTO audit": "hr-safety-loto-annual-inspect",
  "Union craft dispatch list + job req to apprentice/journeyman ratio check": "hr-screen-union-apprentice-tier",
  "Public-company specified-employee separations to IRC §409A 6-mo delay": "hr-sep-deferred-comp-409a-6mo",
  "Terminated staff IT asset ledger + FedEx return tracking to recovery QA": "hr-sep-laptop-asset-return-log",
  "Termination timestamps CSV + IAM/SSO/VPN deprovision logs to SLA audit": "hr-sep-offboard-access-revoke",
  "Proposed RIF roster + severance/COBRA costs to monthly payback-period": "hr-sep-rif-budget-payback-model",
  "Company-car mileage logs + vehicle FMV to IRS Annual Lease Value W-2": "hr-tax-imputed-auto-alvc-lease",
  "NYC/suburban quarterly payroll totals to NY MCTMT Zone 1/2 tax tiers": "hr-tax-ny-mctmt-zone-tier",
  "Multi-department payroll register CSV to balanced ERP GL journal entry": "hr-tax-payroll-gl-costcenter",
  "S-Corp >2% shareholder health/HSA benefits CSV to W-2 Box 1/14/12": "hr-tax-s-corp-2pct-health-w2",
  "Multi-state mid-year transfer employee YTD wages to SUI credit rules": "hr-tax-sui-wage-base-transfer"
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
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_esc:
                hints.append("Preserve single \n and \t escapes verbatim (do NOT double-escape to \\n or \\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append('Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote as "\"\"...\"" or trim spaces).')
        hints.append("Emit compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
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
