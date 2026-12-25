#!/usr/bin/env python3
"""Deterministic renderer for hr-biz-parallel-payroll-cutover."""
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
    def fn_render_payroll_cutover(tid, d, u):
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
        records = []
        if has_rows:
            raw = d["rows"]
            if not isinstance(raw, list):
                return u.inv(tid, "bad_field")
            for row in raw:
                if not isinstance(row, (list, tuple)) or len(row) != 7:
                    return u.inv(tid, "bad_field")
                rid = u.str_id(row[0], 80)
                side = u.str_id(row[1], 8)
                gross = u.int_in(row[2], 0, 1000000000000)
                tax = u.str_id(row[3], 8)
                k401 = u.int_in(row[4], 0, 1000000000000)
                health = u.int_in(row[5], 0, 1000000000000)
                net = u.int_in(row[6], 0, 1000000000000)
                if rid is None or side not in ("legacy", "new") or gross is None or tax is None or k401 is None or health is None or net is None:
                    return u.inv(tid, "bad_field")
                records.append((rid, side, gross, tax, k401, health, net))
        else:
            raw = d["rows_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_field")
            table = u.parse_csv(raw, header)
            if table is None:
                return u.inv(tid, "bad_field")
            if table and len(table[0]) == 7 and table[0][0] == "id" and table[0][1] == "side":
                table = table[1:]
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 7:
                    return u.inv(tid, "bad_field")
                rid = u.str_id(row[0], 80)
                side = u.str_id(row[1], 8)
                gross = u.csv_int(row[2], 0, 1000000000000)
                tax = u.str_id(row[3], 8)
                k401 = u.csv_int(row[4], 0, 1000000000000)
                health = u.csv_int(row[5], 0, 1000000000000)
                net = u.csv_int(row[6], 0, 1000000000000)
                if rid is None or side not in ("legacy", "new") or gross is None or tax is None or k401 is None or health is None or net is None:
                    return u.inv(tid, "bad_field")
                records.append((rid, side, gross, tax, k401, health, net))
        leg = {}
        new = {}
        for rid, side, gross, tax, k401, health, net in records:
            bucket = leg if side == "legacy" else new
            if rid in bucket:
                return u.inv(tid, "bad_field")
            bucket[rid] = (gross, tax, k401, health, net)
        if set(leg.keys()) != set(new.keys()):
            return u.inv(tid, "bad_field")
        drift_count = 0
        max_drift = 0
        net_delta = 0
        for rid in leg:
            a = leg[rid]
            b = new[rid]
            dmax = 0
            for i in (0, 2, 3, 4):
                diff = b[i] - a[i]
                if diff < 0:
                    diff = -diff
                if diff > dmax:
                    dmax = diff
            net_delta += b[4] - a[4]
            if a[1] != b[1] or dmax > 0:
                drift_count += 1
            if dmax > max_drift:
                max_drift = dmax
        return {"task_id": tid, "status": "valid", "drift_count": drift_count, "max_drift_cents": max_drift, "net_delta_cents": net_delta, "clean": drift_count == 0}

    def fn_render_phantom_ee(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"paid", "sso", "badge", "loa"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        missing = []
        for k in ("paid", "sso", "badge", "loa"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        groups = {}
        for k in ("paid", "sso", "badge", "loa"):
            raw = d[k]
            if not isinstance(raw, list):
                return u.inv(tid, "bad_field")
            vals = set()
            for x in raw:
                v = u.str_id(x, 80)
                if v is None:
                    return u.inv(tid, "bad_field")
                vals.add(v)
            groups[k] = vals
        ghosts = 0
        for x in groups["paid"]:
            if x not in groups["sso"] and x not in groups["badge"] and x not in groups["loa"]:
                ghosts += 1
        return {"task_id": tid, "status": "valid", "ghost_count": ghosts, "clean": ghosts == 0}

    def fn_render_nacha_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"e", "cc", "ch", "cd", "cr", "ad", "ac"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        missing = []
        for k in ("e", "cc", "ch", "cd", "cr", "ad", "ac"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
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
        if cc is None or ch is None or cd is None or cr is None or ad is None or ac is None:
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
            if len(aba) != 9 or any(c not in "0123456789" for c in aba):
                aba_ok = False
                first8 = 0
            else:
                chk = sum(int(aba[i]) * (3, 7, 1)[i % 3] for i in range(9))
                if chk % 10 != 0:
                    aba_ok = False
                first8 = int(aba[:8])
            count += 1
            hash_sum += first8
            if kind == "D":
                debit_total += cents
            else:
                credit_total += cents
        hash_sum = hash_sum % 10000000000
        count_ok = cc == count
        hash_ok = ch == hash_sum
        debit_ok = cd == debit_total and ad == debit_total
        credit_ok = cr == credit_total and ac == credit_total
        reconciled = count_ok and hash_ok and debit_ok and credit_ok and aba_ok
        return {"task_id": tid, "status": "valid", "count_ok": count_ok, "hash_ok": hash_ok, "debit_ok": debit_ok, "credit_ok": credit_ok, "aba_ok": aba_ok, "reconciled": reconciled}

    def fn_render_tax_escrow(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"debits", "filings"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        missing = []
        for k in ("debits", "filings"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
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
        for jur in set(totals["debits"].keys()) | set(totals["filings"].keys()):
            db = totals["debits"].get(jur, 0)
            fl = totals["filings"].get(jur, 0)
            diff = db - fl
            variance += diff if diff >= 0 else -diff
            if diff > 0:
                unremitted += diff
        return {"task_id": tid, "status": "valid", "variance_cents": variance, "unremitted_cents": unremitted, "tied": variance == 0}

    def fn_render_peo_tco(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"n", "pp", "ps", "pw", "pb", "sp", "ss", "sw", "sb"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "bad_field")
        missing = []
        for k in ("n", "pp", "ps", "pw", "pb", "sp", "ss", "sw", "sb"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        n = u.int_in(d["n"], 1, 1000000)
        vals = {}
        for k in ("pp", "ps", "pw", "pb", "sp", "ss", "sw", "sb"):
            v = u.int_in(d[k], 0, 1000000000000)
            if v is None:
                return u.inv(tid, "bad_field")
            vals[k] = v
        if n is None:
            return u.inv(tid, "bad_field")
        peo = vals["pp"] * n * 12 + vals["ps"] + vals["pw"] + vals["pb"]
        sa = vals["sp"] * n * 12 + vals["ss"] + vals["sw"] + vals["sb"]
        delta = sa - peo
        return {"task_id": tid, "status": "valid", "peo_annual_cents": peo, "standalone_annual_cents": sa, "delta_cents": delta, "peo_cheaper": delta > 0, "standalone_cheaper": delta < 0}

    RENDER_FNS = {
        "hr-biz-parallel-payroll-cutover": fn_render_payroll_cutover,
        "hr-biz-payroll-audit-phantom-ee": fn_render_phantom_ee,
        "hr-biz-payroll-bank-nacha-audit": fn_render_nacha_audit,
        "hr-biz-payroll-tax-escrow-recon": fn_render_tax_escrow,
        "hr-biz-peo-vs-inhouse-cost-model": fn_render_peo_tco,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_pto(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        emp = u.str_id(d.get("emp"))
        ed = u.parse_date(d.get("elec_date"))
        ty = u.int_in(d.get("tax_year"), 1900, 2100)
        hrs = u.int_in(d.get("hours"), 1, 10000)
        rate = u.int_in(d.get("rate_cents"), 0, 10000000)
        if emp is None or ed is None or ty is None or hrs is None or rate is None:
            return u.inv(tid, "bad_field")
        if ed.year >= ty:
            return u.inv(tid, "late_elec")
        return {"task_id": tid, "status": "valid", "emp": emp,
                "tax_year": ty, "irrevocable": True, "cashout_cents": hrs * rate}

    def fn_render_psst(tid, d, u):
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
        return {"task_id": tid, "status": "valid", "driver_id": drv,
                "psst_days": sd // 30, "daily_rate_cents": u.div_he(cc, wd)}

    def fn_render_audiogram(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        emp = u.str_id(d.get("emp"))
        td = u.parse_date(d.get("test_date"))
        nd = u.parse_date(d.get("notice_date"))
        if emp is None or td is None or nd is None:
            return u.inv(tid, "bad_field")
        days = (nd - td).days
        if days < 0:
            return u.inv(tid, "bad_date")
        sum_shift = 0
        all_notified = True
        raw = d.get("rows_csv")
        if raw is not None:
            rows = u.parse_csv(raw, ("freq", "current_db", "baseline_db", "notified"), max_rows=3)
            if rows is None or len(rows) != 3:
                return u.inv(tid, "bad_csv")
            mp = {}
            flags = []
            for row in rows:
                if type(row) is not list or len(row) != 4:
                    return u.inv(tid, "bad_csv")
                f = u.csv_int(row[0], 0, 20000)
                c = u.csv_int(row[1], -20, 140)
                b = u.csv_int(row[2], -20, 140)
                n = u.csv_bool(row[3])
                if f is None or c is None or b is None or n is None:
                    return u.inv(tid, "bad_csv")
                if f not in (2000, 3000, 4000) or f in mp:
                    return u.inv(tid, "bad_csv")
                mp[f] = c - b
                flags.append(n)
            if len(mp) != 3:
                return u.inv(tid, "bad_csv")
            sum_shift = mp[2000] + mp[3000] + mp[4000]
            all_notified = flags[0] and flags[1] and flags[2]
        else:
            rows = d.get("rows")
            if type(rows) is not list or len(rows) != 3:
                return u.inv(tid, "bad_rows")
            sum_shift = 0
            all_notified = True
            for item in rows:
                if type(item) is not list or len(item) != 3:
                    return u.inv(tid, "bad_rows")
                c = u.int_in(item[0], -20, 140)
                b = u.int_in(item[1], -20, 140)
                n = item[2]
                if c is None or b is None or type(n) is not bool:
                    return u.inv(tid, "bad_rows")
                sum_shift += c - b
                if not n:
                    all_notified = False
        avg = u.div_he(sum_shift, 3)
        sts = avg >= 10
        if sts and days > 21:
            return u.inv(tid, "late_notice")
        if sts and not all_notified:
            return u.inv(tid, "no_notice")
        return {"task_id": tid, "status": "valid", "emp": emp, "avg_shift": avg,
                "sts": sts, "notice_days": days, "log300": sts}

    def fn_render_pit(tid, d, u):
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
            gap = (revd - incd).days
            if gap < 0 or gap > 1:
                return u.inv(tid, "bad_reval")
        return {"task_id": tid, "status": "valid", "emp": emp,
                "site": site, "eval_ok": True, "incident_ok": True}

    def fn_render_loto(tid, d, u):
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
        if days < 0 or days > 365:
            return u.inv(tid, "stale_loto")
        return {"task_id": tid, "status": "valid", "emp": emp,
                "reviewer": rev, "days_ago": days, "compliant": True}

    RENDER_FNS = {
        "hr-pto-cashout-constructive-rec": fn_render_pto,
        "hr-pto-seattle-gig-app-sick": fn_render_psst,
        "hr-safety-audiometric-sts-log": fn_render_audiogram,
        "hr-safety-forklift-3yr-eval": fn_render_pit,
        "hr-safety-loto-annual-inspect": fn_render_loto,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_union(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"site", "worker_ids", "apprentice_ids"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        req = ("site", "worker_ids", "apprentice_ids")
        missing = [f for f in req if f not in d or d[f] is None or d[f] == ""]
        if missing:
            return u.need(tid, missing)
        site = u.str_id(d["site"])
        if site is None:
            return u.inv(tid, "bad_input")
        w, a = d["worker_ids"], d["apprentice_ids"]
        if not isinstance(w, list) or not isinstance(a, list) or len(w) > 200 or len(a) > 200:
            return u.inv(tid, "bad_input")
        wc, ac = [], []
        for x in w:
            s = u.str_id(x, cap=80)
            if s is None:
                return u.inv(tid, "bad_input")
            wc.append(s)
        for x in a:
            s = u.str_id(x, cap=80)
            if s is None:
                return u.inv(tid, "bad_input")
            ac.append(s)
        if len(set(wc)) != len(wc) or len(set(ac)) != len(ac):
            return u.inv(tid, "bad_input")
        wset = set(wc)
        for s in ac:
            if s not in wset:
                return u.inv(tid, "bad_input")
        jour = len(wc) - len(ac)
        appr = len(ac)
        return {"task_id": tid, "status": "valid", "site": site,
                "total_workers": len(wc), "journeymen": jour,
                "apprentices": appr, "ratio_limit": 3,
                "compliant": appr <= 3 * jour}

    def fn_render_409a(tid, d, u):
        import calendar
        import datetime
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"employee_id", "separation_date", "payout_date", "top_50", "owner_1pct"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        req = ("employee_id", "separation_date", "payout_date", "top_50", "owner_1pct")
        missing = [f for f in req if f not in d or d[f] is None or d[f] == ""]
        if missing:
            return u.need(tid, missing)
        eid = u.str_id(d["employee_id"])
        sep = u.parse_date(d["separation_date"])
        pay = u.parse_date(d["payout_date"])
        if eid is None or sep is None or pay is None:
            return u.inv(tid, "bad_input")
        t50, own = d["top_50"], d["owner_1pct"]
        if not isinstance(t50, bool) or not isinstance(own, bool):
            return u.inv(tid, "bad_input")
        spec = t50 or own
        earliest = sep
        if spec:
            m = sep.month - 1 + 6
            y = sep.year + m // 12
            mo = m % 12 + 1
            day = min(sep.day, calendar.monthrange(y, mo)[1])
            earliest = datetime.date(y, mo, day)
        ok = pay >= earliest
        days_early = 0 if ok else (earliest - pay).days
        return {"task_id": tid, "status": "valid", "employee_id": eid,
                "specified_employee": spec,
                "earliest_payout_date": earliest.isoformat(),
                "payout_ok": ok, "days_early": days_early}

    def fn_render_asset(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"employee_id", "termination_date", "as_of_date", "assigned_serials", "delivered_serials"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        req = ("employee_id", "termination_date", "as_of_date", "assigned_serials", "delivered_serials")
        missing = [f for f in req if f not in d or d[f] is None or d[f] == ""]
        if missing:
            return u.need(tid, missing)
        eid = u.str_id(d["employee_id"])
        term = u.parse_date(d["termination_date"])
        asof = u.parse_date(d["as_of_date"])
        if eid is None or term is None or asof is None or asof < term:
            return u.inv(tid, "bad_input")
        a, r = d["assigned_serials"], d["delivered_serials"]
        if not isinstance(a, list) or not isinstance(r, list) or len(a) > 200 or len(r) > 200:
            return u.inv(tid, "bad_input")
        ac, rc = [], []
        for x in a:
            s = u.str_id(x, cap=80)
            if s is None:
                return u.inv(tid, "bad_input")
            ac.append(s)
        for x in r:
            s = u.str_id(x, cap=80)
            if s is None:
                return u.inv(tid, "bad_input")
            rc.append(s)
        if len(set(ac)) != len(ac) or len(set(rc)) != len(rc):
            return u.inv(tid, "bad_input")
        aset, rset = set(ac), set(rc)
        for s in rc:
            if s not in aset:
                return u.inv(tid, "bad_input")
        un = sorted(aset - rset)
        days = (asof - term).days
        return {"task_id": tid, "status": "valid", "employee_id": eid,
                "assigned_count": len(ac), "returned_count": len(rc),
                "unreturned": un, "days_since_termination": days,
                "sla_days": 14, "overdue": bool(un) and days > 14}

    def fn_render_offboard(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"site", "events", "events_csv"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        if "site" not in d or d["site"] is None or d["site"] == "":
            return u.need(tid, ["site"])
        site = u.str_id(d["site"])
        if site is None:
            return u.inv(tid, "bad_input")
        has_json = "events" in d and d["events"] is not None and d["events"] != ""
        has_csv = "events_csv" in d and d["events_csv"] is not None and d["events_csv"] != ""
        if has_json and has_csv:
            return u.inv(tid, "bad_input")
        if not has_json and not has_csv:
            return u.need(tid, ["events"])
        header = ("emp_id", "term_minute", "sso_minute", "vpn_minute", "badge_minute")
        rows = []
        if has_json:
            ev = d["events"]
            if not isinstance(ev, list) or len(ev) > 50:
                return u.inv(tid, "bad_input")
            for e in ev:
                if not isinstance(e, dict) or any(not isinstance(k, str) for k in e):
                    return u.inv(tid, "bad_input")
                if set(e.keys()) != set(header):
                    return u.inv(tid, "bad_input")
                eid = u.str_id(e["emp_id"])
                tm = u.int_in(e["term_minute"], 0, 1000000000)
                sm = u.int_in(e["sso_minute"], 0, 1000000000)
                vm = u.int_in(e["vpn_minute"], 0, 1000000000)
                bm = u.int_in(e["badge_minute"], 0, 1000000000)
                if eid is None or tm is None or sm is None or vm is None or bm is None:
                    return u.inv(tid, "bad_input")
                rows.append((eid, tm, sm, vm, bm))
        else:
            raw = d["events_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, header, max_rows=50)
            if not isinstance(parsed, list):
                return u.inv(tid, "bad_input")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 5:
                    return u.inv(tid, "bad_input")
                eid = u.str_id(row[0])
                tm = u.csv_int(row[1], 0, 1000000000)
                sm = u.csv_int(row[2], 0, 1000000000)
                vm = u.csv_int(row[3], 0, 1000000000)
                bm = u.csv_int(row[4], 0, 1000000000)
                if eid is None or tm is None or sm is None or vm is None or bm is None:
                    return u.inv(tid, "bad_input")
                rows.append((eid, tm, sm, vm, bm))
        seen = set()
        out = []
        breaches = 0
        for eid, tm, sm, vm, bm in rows:
            if eid in seen:
                return u.inv(tid, "bad_input")
            seen.add(eid)
            sl = max(0, sm - tm)
            vl = max(0, vm - tm)
            bl = max(0, bm - tm)
            sb, vb, bb = sl > 15, vl > 240, bl > 240
            if sb or vb or bb:
                breaches += 1
            out.append({"emp_id": eid, "sso_lag_min": sl, "vpn_lag_min": vl,
                        "badge_lag_min": bl, "breach": sb or vb or bb})
        return {"task_id": tid, "status": "valid", "site": site,
                "count": len(out), "breach_count": breaches, "results": out}

    def fn_render_rif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        allowed = {"department", "roster_ids", "monthly_savings", "severance_cost", "cobra_cost"}
        for k in d:
            if not isinstance(k, str) or k not in allowed:
                return u.inv(tid, "bad_input")
        req = ("department", "roster_ids", "monthly_savings", "severance_cost", "cobra_cost")
        missing = [f for f in req if f not in d or d[f] is None or d[f] == ""]
        if missing:
            return u.need(tid, missing)
        dept = u.str_id(d["department"])
        if dept is None:
            return u.inv(tid, "bad_input")
        roster = d["roster_ids"]
        if not isinstance(roster, list) or len(roster) > 200:
            return u.inv(tid, "bad_input")
        ids = []
        for x in roster:
            s = u.str_id(x, cap=80)
            if s is None:
                return u.inv(tid, "bad_input")
            ids.append(s)
        if len(set(ids)) != len(ids):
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

    RENDER_FNS = {
        "hr-screen-union-apprentice-tier": fn_render_union,
        "hr-sep-deferred-comp-409a-6mo": fn_render_409a,
        "hr-sep-laptop-asset-return-log": fn_render_asset,
        "hr-sep-offboard-access-revoke": fn_render_offboard,
        "hr-sep-rif-budget-payback-model": fn_render_rif,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_alvc(tid, d, u):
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
        alv_cents = (5400 + ((fmv - 20000) // 1000) * 250) * 100
        pct_bp = u.div_he(pm * 10000, tm)
        lease_cents = u.div_he(alv_cents * pm, tm)
        fuel_cents = u.div_he(11 * pm, 2)
        imputed = lease_cents + fuel_cents
        return {"task_id": tid, "status": "valid", "alv_cents": alv_cents,
                "personal_pct_bp": pct_bp, "fuel_addon_cents": fuel_cents,
                "box1_cents": imputed, "box3_cents": imputed, "box5_cents": imputed}

    def fn_render_mctmt(tid, d, u):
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
        zones = {"new_york": 1, "kings": 1, "queens": 1, "bronx": 1, "richmond": 1,
                 "nassau": 2, "suffolk": 2, "westchester": 2, "rockland": 2,
                 "orange": 2, "putnam": 2, "dutchess": 2}
        zone = zones.get(county.strip().lower())
        if zone is None:
            return u.inv(tid, "bad_input")
        threshold = 31250000
        taxable = pay - threshold
        if taxable < 0:
            taxable = 0
        tax = u.div_he(taxable * 34, 10000)
        return {"task_id": tid, "status": "valid", "zone": zone,
                "threshold_cents": threshold, "taxable_cents": taxable,
                "rate_bp": 34, "tax_cents": tax}

    def fn_render_payroll_gl(tid, d, u):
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
            if n + w != g:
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

    def fn_render_scorp_w2(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        hdr = ("employee", "owner_gt2", "wages_cents", "health_cents", "hsa_cents")
        recs = []
        if "benefits_csv" in d and d.get("benefits_csv") is not None:
            raw = d.get("benefits_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            rows = u.parse_csv(raw, hdr, 50)
            if rows is None:
                return u.inv(tid, "bad_input")
            for r in rows:
                if not isinstance(r, (list, tuple)) or len(r) != 5:
                    return u.inv(tid, "bad_input")
                emp = u.str_id(r[0])
                own = u.csv_bool(r[1])
                vals = [u.csv_int(r[i], 0, 10**11) for i in (2, 3, 4)]
                if emp is None or own is None or any(v is None for v in vals):
                    return u.inv(tid, "bad_input")
                recs.append((own, vals))
        elif "rows" in d and d.get("rows") is not None:
            rows = d.get("rows")
            if not isinstance(rows, list) or len(rows) == 0 or len(rows) > 50:
                return u.inv(tid, "bad_input")
            for r in rows:
                if not isinstance(r, dict):
                    return u.inv(tid, "bad_input")
                emp = u.str_id(r.get("employee"))
                own = r.get("owner_gt2")
                vals = [u.int_in(r.get(k), 0, 10**11) for k in ("wages_cents", "health_cents", "hsa_cents")]
                if emp is None or not isinstance(own, bool) or any(v is None for v in vals):
                    return u.inv(tid, "bad_input")
                recs.append((own, vals))
        else:
            return u.need(tid, ["benefits_csv", "rows"])
        if not recs:
            return u.inv(tid, "bad_input")
        b1 = b3 = b5 = b14 = b12 = 0
        for own, v in recs:
            w, h, hs = v
            b3 += w; b5 += w
            if own:
                b1 += w + h + hs; b14 += h; b12 += hs
            else:
                b1 += w
        return {"task_id": tid, "status": "valid", "employee_count": len(recs),
                "box1_cents": b1, "box3_cents": b3, "box5_cents": b5,
                "box14_health_cents": b14, "box12_w_hsa_cents": b12}

    def fn_render_sui(tid, d, u):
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
        if credit:
            remaining = base - ytd
            if remaining < 0:
                remaining = 0
        else:
            remaining = base
        taxable = new if new < remaining else remaining
        tax = u.div_he(taxable * rate, 10000)
        return {"task_id": tid, "status": "valid", "credit_allowed": credit,
                "to_base_cents": base, "remaining_base_cents": remaining,
                "to_taxable_cents": taxable, "tax_cents": tax}

    RENDER_FNS = {
        "hr-tax-imputed-auto-alvc-lease": fn_render_alvc,
        "hr-tax-ny-mctmt-zone-tier": fn_render_mctmt,
        "hr-tax-payroll-gl-costcenter": fn_render_payroll_gl,
        "hr-tax-s-corp-2pct-health-w2": fn_render_scorp_w2,
        "hr-tax-sui-wage-base-transfer": fn_render_sui,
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
