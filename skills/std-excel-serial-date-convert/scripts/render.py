#!/usr/bin/env python3
"""Deterministic renderer for std-excel-serial-date-convert."""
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
import sys

KEY_TO_TASK = {
  "std-excel-serial-date-convert": "std-excel-serial-date-convert",
  "std-fx-triangulation-cross-rate": "std-fx-triangulation-cross-rate",
  "std-gini-lorenz-inequality-calc": "std-gini-lorenz-inequality-calc",
  "std-great-expectations-suite": "std-great-expectations-suite",
  "std-hive-partition-path-parse": "std-hive-partition-path-parse",
  "std-iceberg-partition-spec-gen": "std-iceberg-partition-spec-gen",
  "std-jsonschema-to-sql-ddl": "std-jsonschema-to-sql-ddl",
  "std-kafka-connect-smt-config": "std-kafka-connect-smt-config",
  "std-kaplan-meier-survival-table": "std-kaplan-meier-survival-table",
  "std-lease-ifrs16-asc842-schedule": "std-lease-ifrs16-asc842-schedule",
  "std-ledger-trial-balance-check": "std-ledger-trial-balance-check",
  "std-lookup-fuzzy-canon-map": "std-lookup-fuzzy-canon-map",
  "std-mann-whitney-u-rank-test": "std-mann-whitney-u-rank-test",
  "std-market-basket-apriori-lift": "std-market-basket-apriori-lift",
  "std-ndcg-mrr-ranking-eval": "std-ndcg-mrr-ranking-eval",
  "std-odcs-data-contract-validate": "std-odcs-data-contract-validate",
  "std-ols-linear-regression-stats": "std-ols-linear-regression-stats",
  "std-options-black-scholes-greeks": "std-options-black-scholes-greeks",
  "std-pagerank-power-iter-check": "std-pagerank-power-iter-check",
  "std-parquet-compression-bench": "std-parquet-compression-bench"
}
REQ_FIELDS = {
  "std-excel-serial-date-convert": [
    "mode",
    "value",
    "date_system"
  ],
  "std-fx-triangulation-cross-rate": [
    "base",
    "rates",
    "from_ccy",
    "to_ccy",
    "amount_minor",
    "direct_micro",
    "tol_bps"
  ],
  "std-gini-lorenz-inequality-calc": [
    "values"
  ],
  "std-great-expectations-suite": [
    "suite_name",
    "columns"
  ],
  "std-hive-partition-path-parse": [
    "objects",
    "expected_dates",
    "tiny_bytes"
  ],
  "std-iceberg-partition-spec-gen": [
    "transform",
    "column"
  ],
  "std-jsonschema-to-sql-ddl": [
    "table",
    "column",
    "type",
    "required"
  ],
  "std-kafka-connect-smt-config": [
    "event",
    "ops"
  ],
  "std-kaplan-meier-survival-table": [
    "rows"
  ],
  "std-lease-ifrs16-asc842-schedule": [
    "payment_cents",
    "term_months",
    "annual_rate_bp"
  ],
  "std-ledger-trial-balance-check": [
    "rows"
  ],
  "std-lookup-fuzzy-canon-map": [
    "labels"
  ],
  "std-mann-whitney-u-rank-test": [
    "a",
    "b"
  ],
  "std-market-basket-apriori-lift": [
    "baskets"
  ],
  "std-ndcg-mrr-ranking-eval": [
    "qrels",
    "runs",
    "k"
  ],
  "std-odcs-data-contract-validate": [
    "apiVersion",
    "kind",
    "columns",
    "primary_key",
    "sla"
  ],
  "std-ols-linear-regression-stats": [
    "x",
    "y"
  ],
  "std-options-black-scholes-greeks": [
    "S",
    "K",
    "days",
    "r_bps",
    "q_bps",
    "sigma_bps"
  ],
  "std-pagerank-power-iter-check": [
    "edges"
  ],
  "std-parquet-compression-bench": [
    "rows",
    "columns"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "std-excel-serial-date-convert": [
    "date_system",
    "mode",
    "value"
  ],
  "std-fx-triangulation-cross-rate": [
    "amount_minor",
    "base",
    "direct_micro",
    "from_ccy",
    "rates",
    "to_ccy",
    "tol_bps"
  ],
  "std-gini-lorenz-inequality-calc": [
    "values"
  ],
  "std-great-expectations-suite": [
    "columns",
    "suite_name"
  ],
  "std-hive-partition-path-parse": [
    "expected_dates",
    "objects",
    "tiny_bytes"
  ],
  "std-iceberg-partition-spec-gen": [
    "column",
    "param",
    "source_id",
    "transform"
  ],
  "std-jsonschema-to-sql-ddl": [
    "column",
    "enum",
    "max_length",
    "maximum",
    "minimum",
    "required",
    "table",
    "type"
  ],
  "std-kafka-connect-smt-config": [
    "event",
    "ops"
  ],
  "std-kaplan-meier-survival-table": [
    "rows"
  ],
  "std-lease-ifrs16-asc842-schedule": [
    "annual_rate_bp",
    "payment_cents",
    "term_months"
  ],
  "std-ledger-trial-balance-check": [
    "rows"
  ],
  "std-lookup-fuzzy-canon-map": [
    "labels"
  ],
  "std-mann-whitney-u-rank-test": [
    "a",
    "b"
  ],
  "std-market-basket-apriori-lift": [
    "baskets"
  ],
  "std-ndcg-mrr-ranking-eval": [
    "k",
    "qrels",
    "runs"
  ],
  "std-odcs-data-contract-validate": [
    "apiVersion",
    "columns",
    "kind",
    "pii_cols",
    "primary_key",
    "sla",
    "unique_cols"
  ],
  "std-ols-linear-regression-stats": [
    "x",
    "y"
  ],
  "std-options-black-scholes-greeks": [
    "K",
    "S",
    "days",
    "q_bps",
    "r_bps",
    "sigma_bps"
  ],
  "std-pagerank-power-iter-check": [
    "edges",
    "n"
  ],
  "std-parquet-compression-bench": [
    "columns",
    "rows"
  ]
}.items()}
CSV_MODES = {}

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
        return _check_envelope(tid, {})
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
    def fn_render_excel(tid, d, u):
        import datetime
        mode = d.get("mode")
        value = d.get("value")
        system = d.get("date_system")
        if type(mode) is not str or mode not in ("serial_to_iso", "iso_to_serial"):
            return u.inv(tid, "bad_mode")
        if type(system) is not int or (system != 1900 and system != 1904):
            return u.inv(tid, "bad_system")
        if mode == "serial_to_iso":
            s = u.int_in(value, 0, 100000)
            if s is None:
                return u.inv(tid, "bad_value")
            if system == 1900:
                if s < 1:
                    return u.inv(tid, "bad_value")
                if s == 60:
                    return {"task_id": tid, "status": "valid", "date_system": system, "serial": s, "iso": "1900-02-29", "lotus_bug": True}
                base = datetime.date(1899, 12, 31) if s < 60 else datetime.date(1899, 12, 30)
            else:
                base = datetime.date(1904, 1, 1)
            iso = (base + datetime.timedelta(days=s)).isoformat()
            return {"task_id": tid, "status": "valid", "date_system": system, "serial": s, "iso": iso, "lotus_bug": False}
        if type(value) is not str:
            return u.inv(tid, "bad_value")
        day = u.parse_date(value)
        if day is None:
            return u.inv(tid, "bad_date")
        if system == 1900:
            if day < datetime.date(1900, 1, 1):
                return u.inv(tid, "bad_date")
            anchor = datetime.date(1899, 12, 31) if day <= datetime.date(1900, 2, 28) else datetime.date(1899, 12, 30)
            serial = (day - anchor).days
        else:
            if day < datetime.date(1904, 1, 1):
                return u.inv(tid, "bad_date")
            serial = (day - datetime.date(1904, 1, 1)).days
        if serial > 100000:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "date_system": system, "serial": serial, "iso": day.isoformat(), "lotus_bug": False}

    def fn_render_fx(tid, d, u):
        base = d.get("base")
        frm = d.get("from_ccy")
        to = d.get("to_ccy")

        def okc(x):
            if type(x) is not str or len(x) != 3:
                return False
            for c in x:
                if c < "A" or c > "Z":
                    return False
            return True

        if not (okc(base) and okc(frm) and okc(to)):
            return u.inv(tid, "bad_ccy")
        if base == frm or base == to or frm == to:
            return u.inv(tid, "bad_ccy")
        rates = d.get("rates")
        if type(rates) is not list or len(rates) < 1 or len(rates) > 20:
            return u.inv(tid, "bad_rates")
        mp = {}
        for item in rates:
            if type(item) not in (list, tuple) or len(item) != 2:
                return u.inv(tid, "bad_rates")
            cc = item[0]
            if not okc(cc) or cc == base or cc in mp:
                return u.inv(tid, "bad_rates")
            ri = u.int_in(item[1], 1, 10 ** 12)
            if ri is None:
                return u.inv(tid, "bad_rates")
            mp[cc] = ri
        if frm not in mp or to not in mp:
            return u.inv(tid, "no_rate")
        amt = u.int_in(d.get("amount_minor"), 0, 10 ** 15)
        if amt is None:
            return u.inv(tid, "bad_amount")
        direct = u.int_in(d.get("direct_micro"), 1, 10 ** 12)
        if direct is None:
            return u.inv(tid, "bad_rate")
        tol = u.int_in(d.get("tol_bps"), 0, 10000)
        if tol is None:
            return u.inv(tid, "bad_tol")
        cross = u.div_he(mp[to] * 1000000, mp[frm])
        conv = u.div_he(amt * cross, 1000000)
        diff = abs(cross - direct)
        bps = u.div_he(diff * 10000, direct)
        arb = diff * 10000 > tol * direct
        return {"task_id": tid, "status": "valid", "base": base, "from_ccy": frm, "to_ccy": to, "cross_micro": cross, "converted_minor": conv, "discrepancy_bps": bps, "arbitrage": arb}

    def fn_render_gini(tid, d, u):
        values = d.get("values")
        if type(values) is not list or len(values) < 2 or len(values) > 200:
            return u.inv(tid, "bad_values")
        arr = []
        for v in values:
            iv = u.int_in(v, 0, 10 ** 12)
            if iv is None:
                return u.inv(tid, "bad_values")
            arr.append(iv)
        arr.sort()
        n = len(arr)
        total = sum(arr)
        if total <= 0:
            return u.inv(tid, "zero_total")
        prefix = [0]
        weighted = 0
        for i, x in enumerate(arr, 1):
            weighted += i * x
            prefix.append(prefix[-1] + x)
        gini = u.div_he((2 * weighted - (n + 1) * total) * 1000000, n * total)
        dev = 0
        for x in arr:
            dev += abs(n * x - total)
        hoover = u.div_he(dev * 1000000, 2 * n * total)
        deciles = []
        for k in range(1, 10):
            rank10 = k * n
            idx = rank10 // 10
            frac = rank10 % 10
            part10 = prefix[idx] * 10 + frac * arr[idx]
            deciles.append(u.div_he(part10 * 1000000, total * 10))

        def pick(pct):
            idx = (pct * n + 99) // 100 - 1
            if idx < 0:
                idx = 0
            if idx >= n:
                idx = n - 1
            return arr[idx]

        p10 = pick(10)
        p50 = pick(50)
        p90 = pick(90)
        p99 = pick(99)
        r90 = u.div_he(p90 * 1000000, p10) if p10 > 0 else None
        r99 = u.div_he(p99 * 1000000, p50) if p50 > 0 else None
        return {"task_id": tid, "status": "valid", "n": n, "total": total, "gini_ppm": gini, "hoover_ppm": hoover, "lorenz_deciles_ppm": deciles, "p10": p10, "p50": p50, "p90": p90, "p99": p99, "p90_p10_ppm": r90, "p99_p50_ppm": r99}

    def fn_render_gx(tid, d, u):
        suite_name = u.str_id(d.get("suite_name"), 40)
        if suite_name is None:
            return u.inv(tid, "bad_name")
        cols = d.get("columns")
        if type(cols) is not list or len(cols) < 1 or len(cols) > 20:
            return u.inv(tid, "bad_cols")
        seen = set()
        expectations = []
        for spec in cols:
            if type(spec) is not dict:
                return u.inv(tid, "bad_col")
            if not set(spec.keys()).issubset({"name", "kind", "nullable", "unique", "allowed", "min", "max"}):
                return u.inv(tid, "bad_col")
            nm = u.str_id(spec.get("name"), 40)
            if nm is None:
                return u.inv(tid, "bad_col")
            if nm in seen:
                return u.inv(tid, "dup_col")
            seen.add(nm)
            kind = spec.get("kind")
            if type(kind) is not str or kind not in ("int", "str"):
                return u.inv(tid, "bad_kind")
            nullable = spec.get("nullable", True)
            if type(nullable) is not bool:
                return u.inv(tid, "bad_bool")
            unique = spec.get("unique", False)
            if type(unique) is not bool:
                return u.inv(tid, "bad_bool")
            has_allowed = "allowed" in spec
            allowed_vals = None
            if has_allowed:
                raw_allowed = spec.get("allowed")
                if type(raw_allowed) is not list or len(raw_allowed) < 1 or len(raw_allowed) > 20:
                    return u.inv(tid, "bad_set")
                allowed_vals = []
                aseen = set()
                for item in raw_allowed:
                    if kind == "str":
                        sv = u.str_id(item, 40)
                        if sv is None:
                            return u.inv(tid, "bad_set")
                        val = sv
                    else:
                        val = u.int_in(item, -10 ** 15, 10 ** 15)
                        if val is None:
                            return u.inv(tid, "bad_set")
                    if val in aseen:
                        return u.inv(tid, "bad_set")
                    aseen.add(val)
                    allowed_vals.append(val)
            has_min = "min" in spec
            has_max = "max" in spec
            mn = mx = None
            if kind == "int":
                if has_min:
                    mn = u.int_in(spec.get("min"), -10 ** 15, 10 ** 15)
                    if mn is None:
                        return u.inv(tid, "bad_rng")
                if has_max:
                    mx = u.int_in(spec.get("max"), -10 ** 15, 10 ** 15)
                    if mx is None:
                        return u.inv(tid, "bad_rng")
            elif has_min or has_max:
                return u.inv(tid, "bad_rng")
            if has_min and has_max and mn is not None and mx is not None and mn > mx:
                return u.inv(tid, "bad_rng")
            if nullable is False:
                expectations.append({"expectation_type": "expect_column_values_to_not_be_null", "kwargs": {"column": nm}})
            if unique is True:
                expectations.append({"expectation_type": "expect_column_values_to_be_unique", "kwargs": {"column": nm}})
            if has_allowed:
                expectations.append({"expectation_type": "expect_column_values_to_be_in_set", "kwargs": {"column": nm, "value_set": allowed_vals}})
            if has_min or has_max:
                kw = {"column": nm}
                if has_min:
                    kw["min_value"] = mn
                if has_max:
                    kw["max_value"] = mx
                expectations.append({"expectation_type": "expect_column_values_to_be_between", "kwargs": kw})
        suite = {
            "expectation_suite_name": suite_name,
            "data_asset_type": "Dataset",
            "expectations": expectations,
            "meta": {"great_expectations_version": "0.18.0"},
        }
        return {"task_id": tid, "status": "valid", "suite_name": suite_name, "column_count": len(seen), "expectation_count": len(expectations), "suite": suite}

    def fn_render_hive(tid, d, u):
        objects = d.get("objects")
        if type(objects) is not list or len(objects) < 1 or len(objects) > 200:
            return u.inv(tid, "bad_objects")
        expected = d.get("expected_dates")
        if type(expected) is not list or len(expected) > 200:
            return u.inv(tid, "bad_dates")
        exp_seen = set()
        exp_dates = []
        for raw_date in expected:
            day = u.parse_date(raw_date)
            if day is None:
                return u.inv(tid, "bad_dates")
            s = day.isoformat()
            if s in exp_seen:
                return u.inv(tid, "bad_dates")
            exp_seen.add(s)
            exp_dates.append(s)
        tiny = u.int_in(d.get("tiny_bytes"), 0, 10 ** 15)
        if tiny is None:
            return u.inv(tid, "bad_tiny")
        agg = {}
        malformed = 0
        for obj in objects:
            if type(obj) not in (list, tuple) or len(obj) != 2:
                return u.inv(tid, "bad_object")
            path = obj[0]
            if type(path) is not str or not path or len(path) > 300 or path != path.strip():
                return u.inv(tid, "bad_object")
            for c in path:
                if ord(c) < 32 or ord(c) == 127:
                    return u.inv(tid, "bad_object")
            size = u.int_in(obj[1], 0, 10 ** 15)
            if size is None:
                return u.inv(tid, "bad_object")
            parts = []
            bad = False
            for seg in path.split("/"):
                if "=" not in seg:
                    continue
                key, _, val = seg.partition("=")
                if not key or not val or "=" in val:
                    bad = True
                    break
                for c in key:
                    if not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "_"):
                        bad = True
                        break
                if bad:
                    break
                parts.append((key, val))
            if bad or len(parts) != 3 or parts[0][0] != "year" or parts[1][0] != "month" or parts[2][0] != "day":
                malformed += 1
                continue
            yv, mv, dv = parts[0][1], parts[1][1], parts[2][1]
            if len(yv) != 4 or len(mv) != 2 or len(dv) != 2:
                malformed += 1
                continue
            if not all("0" <= c <= "9" for c in yv + mv + dv):
                malformed += 1
                continue
            day = u.parse_date(yv + "-" + mv + "-" + dv)
            if day is None:
                malformed += 1
                continue
            s = day.isoformat()
            if s not in agg:
                agg[s] = [0, 0, 0]
            agg[s][0] += 1
            agg[s][1] += size
            if size < tiny:
                agg[s][2] += 1
        partitions = []
        tiny_total = 0
        for s in sorted(agg):
            files, byte_count, tiny_files = agg[s]
            tiny_total += tiny_files
            partitions.append({"date": s, "files": files, "bytes": byte_count, "tiny_files": tiny_files})
        missing = sorted(s for s in exp_dates if s not in agg)
        if agg:
            totals = [agg[s][1] for s in agg]
            max_b = max(totals)
            min_b = min(totals)
            skew = u.div_he((max_b - min_b) * 1000000, max_b) if max_b > 0 else 0
        else:
            max_b = 0
            skew = 0
        return {"task_id": tid, "status": "valid", "object_count": len(objects), "malformed_count": malformed, "partition_count": len(partitions), "partitions": partitions, "missing_dates": missing, "tiny_file_count": tiny_total, "max_partition_bytes": max_b, "skew_ppm": skew}

    RENDER_FNS = {
        "std-excel-serial-date-convert": fn_render_excel,
        "std-fx-triangulation-cross-rate": fn_render_fx,
        "std-gini-lorenz-inequality-calc": fn_render_gini,
        "std-great-expectations-suite": fn_render_gx,
        "std-hive-partition-path-parse": fn_render_hive,
    }
    return RENDER_FNS


def _init_b1():
    from fractions import Fraction

    def fn_render_iceberg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in ("transform", "column"):
            if k not in d or d.get(k) is None:
                return u.need(tid, [k])
        tr = d.get("transform")
        if not isinstance(tr, str) or tr not in ("day", "hour", "month", "bucket", "truncate"):
            return u.inv(tid, "bad_transform")
        col = u.str_id(d.get("column"))
        if col is None:
            return u.inv(tid, "bad_column")
        param = d.get("param")
        if tr in ("bucket", "truncate"):
            if param is None:
                return u.need(tid, ["param"])
            p = u.int_in(param, 1, 1000000)
            if p is None:
                return u.inv(tid, "bad_param")
            tstr = f"{tr}({p}, {col})"
        else:
            tstr = f"{tr}({col})"
        sid = d.get("source_id")
        if sid is None:
            sid = 1
        else:
            sid = u.int_in(sid, 1, 1000000)
            if sid is None:
                return u.inv(tid, "bad_source_id")
        spec = {"spec-id": 0, "fields": [{"source-id": sid, "field-id": 1000,
                "name": f"{col}_{tr}", "transform": tstr}]}
        return {"task_id": tid, "status": "valid", "source_column": col,
                "source_id": sid, "transform": tstr, "partition_spec": spec}

    def fn_render_jsonschema(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in ("table", "column", "type", "required"):
            if k not in d or d.get(k) is None:
                return u.need(tid, [k])
        table = u.str_id(d.get("table"))
        if table is None or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", table):
            return u.inv(tid, "bad_table")
        col = u.str_id(d.get("column"))
        if col is None or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", col):
            return u.inv(tid, "bad_column")
        tp = d.get("type")
        if not isinstance(tp, str) or tp not in ("string", "integer", "number", "boolean"):
            return u.inv(tid, "bad_type")
        req = d.get("required")
        if not isinstance(req, bool):
            return u.inv(tid, "bad_required")
        ml = d.get("max_length")
        if ml is not None:
            ml = u.int_in(ml, 1, 10485760)
            if ml is None:
                return u.inv(tid, "bad_max_length")
        mn = d.get("minimum")
        if mn is not None:
            mn = u.int_in(mn, -10**12, 10**12)
            if mn is None:
                return u.inv(tid, "bad_range")
        mx = d.get("maximum")
        if mx is not None:
            mx = u.int_in(mx, -10**12, 10**12)
            if mx is None:
                return u.inv(tid, "bad_range")
        if mn is not None and mx is not None and mn > mx:
            return u.inv(tid, "bad_range")
        enum = d.get("enum")
        evs = None
        if enum is not None:
            if not isinstance(enum, list) or not enum or len(enum) > 20:
                return u.inv(tid, "bad_enum")
            evs = []
            for it in enum:
                if not isinstance(it, str):
                    return u.inv(tid, "bad_enum")
                sid = u.str_id(it)
                if sid is None:
                    return u.inv(tid, "bad_enum")
                evs.append(sid)
        if tp == "string":
            sql = f"VARCHAR({ml})" if ml is not None else "TEXT"
        elif tp == "integer":
            sql = "BIGINT"
        elif tp == "number":
            sql = "DOUBLE PRECISION"
        else:
            sql = "BOOLEAN"
        parts = ["NOT NULL" if req else "NULL"]
        if evs is not None:
            vals = ", ".join("'" + x.replace("'", "''") + "'" for x in evs)
            parts.append(f"CHECK ({col} IN ({vals}))")
        if tp in ("integer", "number"):
            if mn is not None:
                parts.append(f"CHECK ({col} >= {mn})")
            if mx is not None:
                parts.append(f"CHECK ({col} <= {mx})")
        ddl = f"CREATE TABLE {table} ({col} {sql} {' '.join(parts)});"
        return {"task_id": tid, "status": "valid", "ddl": ddl}

    def fn_render_kafka(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in ("event", "ops"):
            if k not in d or d.get(k) is None:
                return u.need(tid, [k])
        ev = d.get("event")
        if not isinstance(ev, dict):
            return u.inv(tid, "bad_event")
        res = {}
        for k, v in ev.items():
            if not isinstance(k, str) or not k or len(k) > 80:
                return u.inv(tid, "bad_event")
            if not isinstance(v, str) or len(v) > 200:
                return u.inv(tid, "bad_event")
            res[k] = v
        ops = d.get("ops")
        if not isinstance(ops, list) or len(ops) > 20:
            return u.inv(tid, "bad_ops")
        for op in ops:
            if not isinstance(op, dict):
                return u.inv(tid, "bad_ops")
            o = op.get("op")
            if not isinstance(o, str) or o not in ("extract", "replace", "drop", "mask"):
                return u.inv(tid, "bad_ops")
            field = op.get("field")
            if not isinstance(field, str) or not field or len(field) > 80:
                return u.inv(tid, "bad_ops")
            if o == "replace":
                target = op.get("target")
                if not isinstance(target, str) or not target or len(target) > 80:
                    return u.inv(tid, "bad_ops")
                if field in res:
                    res[target] = res.pop(field)
            elif o == "extract":
                res = {field: res[field]} if field in res else {}
            elif o == "drop":
                res.pop(field, None)
            else:
                rep = op.get("replacement", "***")
                if rep is None:
                    rep = "***"
                if not isinstance(rep, str) or len(rep) > 80:
                    return u.inv(tid, "bad_ops")
                if field in res:
                    res[field] = rep
        return {"task_id": tid, "status": "valid", "event": res, "ops_applied": len(ops)}

    def fn_render_km(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "rows" not in d or d.get("rows") is None:
            return u.need(tid, ["rows"])
        rows = d.get("rows")
        if not isinstance(rows, list) or not rows or len(rows) > 50:
            return u.inv(tid, "bad_rows")
        obs = []
        for r in rows:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_rows")
            t = u.int_in(r.get("t"), 0, 100000)
            e = u.int_in(r.get("e"), 0, 1)
            if t is None or e is None:
                return u.inv(tid, "bad_rows")
            obs.append((t, e))
        s = Fraction(1, 1)
        g = Fraction(0, 1)
        zero = False
        points = []
        median = None
        for t in sorted(set(x[0] for x in obs)):
            n = sum(1 for tt, ee in obs if tt >= t)
            nd = sum(1 for tt, ee in obs if tt == t and ee == 1)
            if nd == 0:
                continue
            s = s * Fraction(n - nd, n)
            if n - nd > 0:
                g += Fraction(nd, n * (n - nd))
            else:
                zero = True
            if median is None and s <= Fraction(1, 2):
                median = t
            st = str(s.numerator) if s.denominator == 1 else f"{s.numerator}/{s.denominator}"
            points.append({"t": t, "n": n, "d": nd, "s": st})
        var = Fraction(0, 1) if zero or s == 0 else s * s * g
        vt = str(var.numerator) if var.denominator == 1 else f"{var.numerator}/{var.denominator}"
        return {"task_id": tid, "status": "valid", "points": points,
                "median": median, "greenwood_var": vt}

    def fn_render_lease(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in ("payment_cents", "term_months", "annual_rate_bp"):
            if k not in d or d.get(k) is None:
                return u.need(tid, [k])
        pay = u.int_in(d.get("payment_cents"), 1, 10**12)
        if pay is None:
            return u.inv(tid, "bad_payment_cents")
        n = u.int_in(d.get("term_months"), 1, 360)
        if n is None:
            return u.inv(tid, "bad_term_months")
        rate = u.int_in(d.get("annual_rate_bp"), 0, 20000)
        if rate is None:
            return u.inv(tid, "bad_annual_rate_bp")

        def rhe(fr):
            q, r = divmod(fr.numerator, fr.denominator)
            twice = 2 * r
            if twice > fr.denominator or (twice == fr.denominator and q % 2 == 1):
                q += 1
            return q

        r = Fraction(rate, 120000)
        pv = Fraction(0, 1)
        for i in range(1, n + 1):
            pv += Fraction(pay, 1) / ((1 + r) ** i)
        initial = rhe(pv)
        bal = initial
        sched = []
        for m in range(1, n + 1):
            opening = bal
            if opening == 0:
                interest = 0
                principal = 0
                pmt = 0
            else:
                interest = rhe(Fraction(opening * rate, 120000))
                if m == n:
                    principal = opening
                    pmt = interest + principal
                else:
                    principal = pay - interest
                    pmt = pay
                    if principal >= opening:
                        principal = opening
                        pmt = interest + principal
                    elif principal < 0:
                        return u.inv(tid, "bad_payment_cents")
            closing = opening - principal
            sched.append({"month": m, "opening_cents": opening,
                          "interest_cents": interest, "payment_cents": pmt,
                          "principal_cents": principal, "closing_cents": closing})
            bal = closing
        return {"task_id": tid, "status": "valid", "initial_liability_cents": initial,
                "rou_asset_cents": initial, "schedule": sched}

    RENDER_FNS = {
        "std-iceberg-partition-spec-gen": fn_render_iceberg,
        "std-jsonschema-to-sql-ddl": fn_render_jsonschema,
        "std-kafka-connect-smt-config": fn_render_kafka,
        "std-kaplan-meier-survival-table": fn_render_km,
        "std-lease-ifrs16-asc842-schedule": fn_render_lease,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_ledger(tid, d, u):
        rows = d["rows"]
        if type(rows) is not list:
            return u.inv(tid, "bad_rows")
        if len(rows) < 1 or len(rows) > 200:
            return u.inv(tid, "bad_len")
        eb = {}
        assets = liabilities = equity = revenue = expense = 0
        for r in rows:
            if type(r) is not dict:
                return u.inv(tid, "bad_row")
            if not all(k in r for k in ("eid", "acct", "dr", "cr")):
                return u.inv(tid, "bad_row")
            eid = u.int_in(r["eid"], 1, 1000000)
            acct = r["acct"]
            dr = u.int_in(r["dr"], 0, 10 ** 12)
            cr = u.int_in(r["cr"], 0, 10 ** 12)
            if eid is None or type(acct) is not str or dr is None or cr is None:
                return u.inv(tid, "bad_row")
            if acct not in ("asset", "liability", "equity", "revenue", "expense"):
                return u.inv(tid, "bad_row")
            if eid not in eb:
                eb[eid] = [0, 0]
            eb[eid][0] += dr
            eb[eid][1] += cr
            if acct == "asset":
                assets += dr - cr
            elif acct == "liability":
                liabilities += cr - dr
            elif acct == "equity":
                equity += cr - dr
            elif acct == "revenue":
                revenue += cr - dr
            else:
                expense += dr - cr
        balanced = all(v[0] == v[1] for v in eb.values())
        net_income = revenue - expense
        identity = assets == liabilities + equity + net_income
        return {"task_id": tid, "status": "valid", "balanced": balanced, "assets": assets,
                "liabilities": liabilities, "equity": equity, "net_income": net_income,
                "identity": identity}

    def fn_render_canon(tid, d, u):
        labels = d["labels"]
        if type(labels) is not list:
            return u.inv(tid, "bad_labels")
        if len(labels) < 1 or len(labels) > 100:
            return u.inv(tid, "bad_len")
        vocab = ("food", "toys", "books", "tools", "sport", "music")
        syn = {"beverage": "food", "snack": "food", "grocery": "food", "groceries": "food",
               "game": "toys", "toy": "toys", "novel": "books", "reading": "books",
               "hardware": "tools", "diy": "tools", "sports": "sport", "athletic": "sport",
               "audio": "music", "cd": "music"}

        def lev(s, t):
            prev = list(range(len(t) + 1))
            for i, cs in enumerate(s, 1):
                cur = [i] + [0] * len(t)
                for j, ct in enumerate(t, 1):
                    cost = 0 if cs == ct else 1
                    a = prev[j] + 1
                    b = cur[j - 1] + 1
                    c = prev[j - 1] + cost
                    m = a if a < b else b
                    cur[j] = m if m < c else c
                prev = cur
            return prev[-1]

        maps = []
        matched = unmatched = ambiguous = 0
        for raw in labels:
            if type(raw) is not str or len(raw) < 1 or len(raw) > 80:
                return u.inv(tid, "bad_label")
            if raw.strip() == "" or any(ord(c) < 32 or ord(c) == 127 for c in raw):
                return u.inv(tid, "bad_label")
            norm = " ".join(raw.strip().split()).lower()
            if norm in vocab:
                dst = norm
                how = "exact"
            elif norm in syn:
                dst = syn[norm]
                how = "synonym"
            else:
                cands = []
                for v in vocab:
                    if lev(norm, v) <= 2:
                        cands.append(v)
                if len(cands) == 1:
                    dst = cands[0]
                    how = "fuzzy"
                elif len(cands) == 0:
                    dst = ""
                    how = "unmatched"
                else:
                    dst = ""
                    how = "ambiguous"
            if how == "unmatched":
                unmatched += 1
            elif how == "ambiguous":
                ambiguous += 1
            else:
                matched += 1
            maps.append({"dst": dst, "how": how})
        return {"task_id": tid, "status": "valid", "maps": maps, "matched": matched,
                "unmatched": unmatched, "ambiguous": ambiguous}

    def fn_render_mw(tid, d, u):
        import math
        a = d["a"]
        b = d["b"]
        if type(a) is not list or type(b) is not list:
            return u.inv(tid, "bad_list")
        if len(a) < 1 or len(b) < 1 or len(a) > 200 or len(b) > 200:
            return u.inv(tid, "bad_len")
        xs = []
        ys = []
        for v in a:
            z = u.int_in(v, -10 ** 12, 10 ** 12)
            if z is None:
                return u.inv(tid, "bad_val")
            xs.append(z)
        for v in b:
            z = u.int_in(v, -10 ** 12, 10 ** 12)
            if z is None:
                return u.inv(tid, "bad_val")
            ys.append(z)
        n1 = len(xs)
        n2 = len(ys)
        pooled = [(v, 0) for v in xs] + [(v, 1) for v in ys]
        pooled.sort(key=lambda t: t[0])
        N = n1 + n2
        r1x2 = r2x2 = tie_sum = 0
        i = 0
        while i < N:
            j = i + 1
            while j < N and pooled[j][0] == pooled[i][0]:
                j += 1
            t = j - i
            tie_sum += t * t * t - t
            dr = (i + 1) + j
            for k in range(i, j):
                if pooled[k][1] == 0:
                    r1x2 += dr
                else:
                    r2x2 += dr
            i = j
        u1x2 = r1x2 - n1 * (n1 + 1)
        u2x2 = 2 * n1 * n2 - u1x2
        A = n1 * n2
        B = (N + 1) * N * (N - 1) - tie_sum
        if B <= 0:
            return u.inv(tid, "zero_var")
        C = 12 * N * (N - 1)
        diff = u1x2 - A
        D = 4 * A * B
        Nbig = diff * diff * C * 10 ** 12
        tmag = math.isqrt(Nbig // D)
        if (2 * tmag + 1) * (2 * tmag + 1) * D <= 4 * Nbig:
            tmag += 1
        z_ppm = tmag if diff >= 0 else -tmag
        if tmag >= 6000000:
            p_ppm = 0
        else:
            S = 10 ** 9
            z_fp = tmag * 1000
            den = S + (231641900 * z_fp) // S
            tf = (S * S) // den
            p = 1330274429
            p = -1821255978 + (tf * p) // S
            p = 1781477937 + (tf * p) // S
            p = -356563782 + (tf * p) // S
            p = 319381530 + (tf * p) // S
            poly = (tf * p) // S
            x_fp = (z_fp * z_fp) // (2 * S)
            kk = 0
            y = x_fp
            while y > S // 2 and kk < 30:
                y //= 2
                kk += 1
            term = S
            total = S
            for n in range(1, 40):
                term = u.div_he(-term * y, S * n)
                total += term
                if term == 0:
                    break
            for _ in range(kk):
                total = u.div_he(total * total, S)
            phi = u.div_he(total * 398942280, S)
            q = u.div_he(phi * poly, S)
            if q < 0:
                q = 0
            if q > S:
                q = S
            p_ppm = u.div_he(2 * q, 1000)
            if p_ppm < 0:
                p_ppm = 0
            if p_ppm > 1000000:
                p_ppm = 1000000
        rb_ppm = u.div_he(u1x2 * 1000000, A) - 1000000
        return {"task_id": tid, "status": "valid", "n1": n1, "n2": n2, "u1_x2": u1x2,
                "u2_x2": u2x2, "z_ppm": z_ppm, "p_ppm": p_ppm, "rb_ppm": rb_ppm}

    def fn_render_basket(tid, d, u):
        baskets = d["baskets"]
        if type(baskets) is not list:
            return u.inv(tid, "bad_list")
        if len(baskets) < 1 or len(baskets) > 40:
            return u.inv(tid, "bad_len")
        singles = {}
        pairs = {}
        seen_ids = set()
        for b in baskets:
            if type(b) is not dict:
                return u.inv(tid, "bad_basket")
            if "id" not in b or "items" not in b:
                return u.inv(tid, "bad_basket")
            bid = u.int_in(b["id"], 1, 1000000)
            if bid is None or bid in seen_ids:
                return u.inv(tid, "bad_basket")
            seen_ids.add(bid)
            items = b["items"]
            if type(items) is not list:
                return u.inv(tid, "bad_items")
            if len(items) < 1 or len(items) > 12:
                return u.inv(tid, "bad_len")
            clean = []
            for x in items:
                item = u.str_id(x, 40)
                if item is None:
                    return u.inv(tid, "bad_item")
                clean.append(item)
            if len(set(clean)) != len(clean):
                return u.inv(tid, "dup_item")
            clean.sort()
            for item in clean:
                singles[item] = singles.get(item, 0) + 1
            for i in range(len(clean)):
                for j in range(i + 1, len(clean)):
                    key = (clean[i], clean[j])
                    pairs[key] = pairs.get(key, 0) + 1
        n = len(baskets)
        item_rows = [{"item": k, "count": singles[k]} for k in sorted(singles)]
        pair_rows = []
        for a, b in sorted(pairs):
            k = pairs[(a, b)]
            ca = singles[a]
            cb = singles[b]
            support = u.div_he(k * 1000000, n)
            conf_ab = u.div_he(k * 1000000, ca)
            conf_ba = u.div_he(k * 1000000, cb)
            lift = u.div_he(k * n * 1000000, ca * cb)
            conv_ab = -1 if ca == k else u.div_he((n - cb) * ca * 1000000, n * (ca - k))
            conv_ba = -1 if cb == k else u.div_he((n - ca) * cb * 1000000, n * (cb - k))
            pair_rows.append({"a": a, "b": b, "count": k, "support_ppm": support,
                              "conf_ab_ppm": conf_ab, "conf_ba_ppm": conf_ba,
                              "lift_ppm": lift, "conv_ab_ppm": conv_ab, "conv_ba_ppm": conv_ba})
        return {"task_id": tid, "status": "valid", "n": n, "items": item_rows, "pairs": pair_rows}

    def fn_render_ranking(tid, d, u):
        qrels = d["qrels"]
        runs = d["runs"]
        if type(qrels) is not list:
            return u.inv(tid, "bad_qrels")
        if type(runs) is not list:
            return u.inv(tid, "bad_runs")
        if len(qrels) < 1 or len(qrels) > 100 or len(runs) < 1 or len(runs) > 50:
            return u.inv(tid, "bad_len")
        k = u.int_in(d["k"], 1, 20)
        if k is None:
            return u.inv(tid, "bad_k")
        disc = (1000000, 630930, 500000, 430677, 386853, 356207, 333333, 315465, 301030, 289065,
                278943, 270238, 262650, 255958, 250000, 244651, 239812, 235409, 231378, 227670)
        judgments = {}
        for row in qrels:
            if type(row) is not dict:
                return u.inv(tid, "bad_qrel")
            if not all(key in row for key in ("q", "doc", "rel")):
                return u.inv(tid, "bad_qrel")
            q = u.str_id(row["q"], 40)
            doc = u.str_id(row["doc"], 40)
            rel = u.int_in(row["rel"], 0, 100)
            if q is None or doc is None or rel is None:
                return u.inv(tid, "bad_qrel")
            table = judgments.get(q)
            if table is None:
                table = {}
                judgments[q] = table
            if doc in table:
                return u.inv(tid, "dup_qrel")
            table[doc] = rel
        seen_q = set()
        per = []
        sum_rr = sum_ap = sum_rec = sum_ndcg = 0
        for run in runs:
            if type(run) is not dict:
                return u.inv(tid, "bad_run")
            if "q" not in run or "docs" not in run:
                return u.inv(tid, "bad_run")
            q = u.str_id(run["q"], 40)
            if q is None or q in seen_q:
                return u.inv(tid, "bad_run")
            seen_q.add(q)
            docs = run["docs"]
            if type(docs) is not list:
                return u.inv(tid, "bad_docs")
            if len(docs) > 100:
                return u.inv(tid, "bad_len")
            seq = []
            for raw in docs:
                doc = u.str_id(raw, 40)
                if doc is None:
                    return u.inv(tid, "bad_doc")
                seq.append(doc)
            if len(set(seq)) != len(seq):
                return u.inv(tid, "dup_doc")
            table = judgments.get(q, {})
            relevant = 0
            for relv in table.values():
                if relv > 0:
                    relevant += 1
            seen_hits = 0
            prec_total = 0
            dcg = 0
            rr = 0
            for pos, doc in enumerate(seq[:k], 1):
                relv = table.get(doc, 0)
                if relv > 0:
                    seen_hits += 1
                    prec_total += u.div_he(seen_hits * 1000000, pos)
                    if rr == 0:
                        rr = u.div_he(1000000, pos)
                dcg += relv * disc[pos - 1]
            if relevant > 0:
                denom = relevant if relevant < k else k
                ap = u.div_he(prec_total, denom)
                rec = u.div_he(seen_hits * 1000000, relevant)
            else:
                ap = 0
                rec = 0
            grades = sorted([v for v in table.values() if v > 0], reverse=True)[:k]
            idcg = 0
            for idx, g in enumerate(grades):
                idcg += g * disc[idx]
            ndcg = 0 if idcg == 0 else u.div_he(dcg * 1000000, idcg)
            per.append({"q": q, "rr_ppm": rr, "ap_ppm": ap, "recall_ppm": rec, "ndcg_ppm": ndcg})
            sum_rr += rr
            sum_ap += ap
            sum_rec += rec
            sum_ndcg += ndcg
        nq = len(per)
        return {"task_id": tid, "status": "valid", "k": k, "queries": nq,
                "mrr_ppm": u.div_he(sum_rr, nq), "map_ppm": u.div_he(sum_ap, nq),
                "recall_ppm": u.div_he(sum_rec, nq), "ndcg_ppm": u.div_he(sum_ndcg, nq),
                "per": per}

    RENDER_FNS = {
        "std-ledger-trial-balance-check": fn_render_ledger,
        "std-lookup-fuzzy-canon-map": fn_render_canon,
        "std-mann-whitney-u-rank-test": fn_render_mw,
        "std-market-basket-apriori-lift": fn_render_basket,
        "std-ndcg-mrr-ranking-eval": fn_render_ranking,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_odcs(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("apiVersion", "kind", "columns", "primary_key", "sla")
        miss = sorted(k for k in req if k not in d)
        if miss: return u.need(tid, miss)
        av, kind, cols, pk, sla = d.get("apiVersion"), d.get("kind"), d.get("columns"), d.get("primary_key"), d.get("sla")
        if not isinstance(av, str) or not isinstance(kind, str) or not isinstance(cols, list) or not isinstance(pk, str) or not isinstance(sla, dict): return u.inv(tid, "bad_input")
        if av != "v3.0.0" or kind != "DataContract": return u.inv(tid, "bad_input")
        types = {"STRING", "INTEGER", "LONG", "FLOAT", "DOUBLE", "BOOLEAN", "DATE", "TIMESTAMP", "DECIMAL", "BINARY"}
        names, pii = [], []
        for c in cols:
            if not isinstance(c, str): return u.inv(tid, "bad_input")
            p = c.split(":")
            if len(p) not in (2, 3): return u.inv(tid, "bad_input")
            nm, tp = p[0], p[1]
            if not nm or not nm.isascii() or len(nm) > 40 or any(ch.isspace() for ch in nm): return u.inv(tid, "bad_input")
            if tp not in types: return u.inv(tid, "bad_input")
            if len(p) == 3:
                if p[2] != "PII": return u.inv(tid, "bad_input")
                pii.append(nm)
            names.append(nm)
        if not names or len(set(names)) != len(names): return u.inv(tid, "bad_input")
        if pk not in names: return u.inv(tid, "bad_input")
        uniq = d.get("unique_cols", [])
        if not isinstance(uniq, list) or any(not isinstance(x, str) or x not in names for x in uniq) or len(set(uniq)) != len(uniq): return u.inv(tid, "bad_input")
        pdecl = d.get("pii_cols")
        if pdecl is not None:
            if not isinstance(pdecl, list) or any(not isinstance(x, str) or x not in pii for x in pdecl) or len(set(pdecl)) != len(pdecl): return u.inv(tid, "bad_input")
        fh = u.int_in(sla.get("freshness_hours"), 1, 8760)
        qs = u.int_in(sla.get("quality_score"), 0, 100)
        if fh is None or qs is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "apiVersion": av, "kind": kind, "column_count": len(names), "primary_key": pk, "unique_count": len(uniq), "pii_count": len(pii), "freshness_hours": fh, "quality_score": qs}

    def fn_render_ols(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = sorted(k for k in ("x", "y") if k not in d)
        if miss: return u.need(tid, miss)
        xv, yv = d.get("x"), d.get("y")
        if not isinstance(xv, list) or not isinstance(yv, list) or len(xv) != len(yv) or len(xv) < 3: return u.inv(tid, "bad_input")
        xs, ys = [], []
        for v in xv:
            w = u.int_in(v, -1000000, 1000000)
            if w is None: return u.inv(tid, "bad_input")
            xs.append(w)
        for v in yv:
            w = u.int_in(v, -1000000, 1000000)
            if w is None: return u.inv(tid, "bad_input")
            ys.append(w)
        from fractions import Fraction
        from decimal import Decimal, getcontext
        getcontext().prec = 50
        n = len(xs)
        sx, sy = sum(xs), sum(ys)
        sxy = sum(a * b for a, b in zip(xs, ys))
        sx2 = sum(a * a for a in xs)
        sy2 = sum(b * b for b in ys)
        sxx = Fraction(n * sx2 - sx * sx, n)
        if sxx == 0: return u.inv(tid, "bad_input")
        cov = Fraction(n * sxy - sx * sy, n)
        syy = Fraction(n * sy2 - sy * sy, n)
        if syy == 0: return u.inv(tid, "bad_input")
        slope = cov / sxx
        inter = Fraction(sy, n) - slope * Fraction(sx, n)
        sse = syy - slope * cov
        if sse <= 0: return u.inv(tid, "bad_input")
        mse = sse / (n - 2)
        r2 = 1 - sse / syy
        adj = 1 - (1 - r2) * Fraction(n - 1, n - 2)
        def fd(fr): return Decimal(fr.numerator) / Decimal(fr.denominator)
        def fmt(x): return format(x, ".10f")
        se_s = (fd(mse) / fd(sxx)).sqrt()
        se_i = fd(mse * (Fraction(1, n) + Fraction(sx, n) ** 2 / sxx)).sqrt()
        rmse = fd(sse / n).sqrt()
        sd, idc = fd(slope), fd(inter)
        return {"task_id": tid, "status": "valid", "n": n, "slope": fmt(sd), "intercept": fmt(idc), "r2": fmt(fd(r2)), "adj_r2": fmt(fd(adj)), "se_slope": fmt(se_s), "se_intercept": fmt(se_i), "t_slope": fmt(sd / se_s), "t_intercept": fmt(idc / se_i), "rmse": fmt(rmse), "sse": fmt(fd(sse)), "sst": fmt(fd(syy))}

    def fn_render_bsm(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        req = ("S", "K", "days", "r_bps", "q_bps", "sigma_bps")
        miss = sorted(k for k in req if k not in d)
        if miss: return u.need(tid, miss)
        S = u.int_in(d.get("S"), 1, 100000000)
        K = u.int_in(d.get("K"), 1, 100000000)
        days = u.int_in(d.get("days"), 1, 36500)
        rb = u.int_in(d.get("r_bps"), -10000, 10000)
        qb = u.int_in(d.get("q_bps"), -10000, 10000)
        sb = u.int_in(d.get("sigma_bps"), 1, 10000)
        if S is None or K is None or days is None or rb is None or qb is None or sb is None: return u.inv(tid, "bad_input")
        from decimal import Decimal, getcontext
        getcontext().prec = 50
        PI = Decimal("3.14159265358979323846264338327950288419716939937510")
        ds, dk = Decimal(S), Decimal(K)
        T = Decimal(days) / Decimal(365)
        r, q, sig = Decimal(rb) / Decimal(10000), Decimal(qb) / Decimal(10000), Decimal(sb) / Decimal(10000)
        rt = T.sqrt()
        d1 = ((ds / dk).ln() + (r - q + sig * sig / Decimal(2)) * T) / (sig * rt)
        d2 = d1 - sig * rt
        def ncdf(x):
            if x > Decimal(9): return Decimal(1)
            if x < Decimal(-9): return Decimal(0)
            z = x / Decimal(2).sqrt()
            term, acc, n, zz = z, z, 1, z * z
            eps = Decimal("1e-40")
            while abs(term) >= eps and n < 400:
                term = -term * zz * Decimal(2 * n - 1) / (Decimal(n) * Decimal(2 * n + 1))
                acc += term
                n += 1
            return (Decimal(1) + acc * Decimal(2) / PI.sqrt()) / Decimal(2)
        dr, dq = (-r * T).exp(), (-q * T).exp()
        nd1, nd2, nmd1, nmd2 = ncdf(d1), ncdf(d2), ncdf(-d1), ncdf(-d2)
        phi = (-(d1 * d1) / Decimal(2)).exp() / (Decimal(2) * PI).sqrt()
        call = ds * dq * nd1 - dk * dr * nd2
        put = call - ds * dq + dk * dr
        delta_c = dq * nd1
        base = -(ds * dq * phi * sig) / (Decimal(2) * rt)
        err = put - (call - ds * dq + dk * dr)
        def fmt(x):
            if abs(x) < Decimal("5e-11"): x = Decimal(0)
            return format(x, ".10f")
        return {"task_id": tid, "status": "valid", "call": fmt(call), "put": fmt(put), "delta_call": fmt(delta_c), "delta_put": fmt(delta_c - dq), "gamma": fmt(dq * phi / (ds * sig * rt)), "vega": fmt(ds * dq * phi * rt), "theta_call": fmt(base + q * ds * dq * nd1 - r * dk * dr * nd2), "theta_put": fmt(base - q * ds * dq * nmd1 + r * dk * dr * nmd2), "rho_call": fmt(dk * T * dr * nd2), "rho_put": fmt(-dk * T * dr * nmd2), "parity_error": fmt(err)}

    def fn_render_pagerank(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        if "edges" not in d: return u.need(tid, ["edges"])
        edges = d.get("edges")
        if not isinstance(edges, list) or not edges or len(edges) > 500: return u.inv(tid, "bad_input")
        parsed, mx = [], 0
        for e in edges:
            if not isinstance(e, list) or len(e) != 2: return u.inv(tid, "bad_input")
            a, b = u.int_in(e[0], 0, 99), u.int_in(e[1], 0, 99)
            if a is None or b is None: return u.inv(tid, "bad_input")
            parsed.append((a, b))
            if a > mx: mx = a
            if b > mx: mx = b
        n = mx + 1
        from decimal import Decimal, getcontext
        getcontext().prec = 50
        out = [0] * n
        adj = [[] for _ in range(n)]
        for a, b in parsed:
            out[a] += 1
            adj[a].append(b)
        damp = Decimal("0.85")
        rank = [Decimal(1) / Decimal(n) for _ in range(n)]
        diff, it = Decimal(1), 0
        while it < 2000:
            it += 1
            dangling = Decimal(0)
            for i in range(n):
                if out[i] == 0: dangling += rank[i]
            base = (Decimal(1) - damp) / Decimal(n) + damp * dangling / Decimal(n)
            nxt = [base for _ in range(n)]
            for i in range(n):
                if out[i]:
                    share = damp * rank[i] / Decimal(out[i])
                    for j in adj[i]: nxt[j] += share
            diff = Decimal(0)
            for i in range(n): diff += abs(nxt[i] - rank[i])
            rank = nxt
            if diff < Decimal("1e-14"): break
        if diff >= Decimal("1e-10"): return u.inv(tid, "bad_input")
        total = Decimal(0)
        for v in rank: total += v
        def fmt(x): return format(x, ".15f")
        return {"task_id": tid, "status": "valid", "vector": [fmt(v) for v in rank], "sum": fmt(total), "iterations": it, "l1_residual": format(diff, ".12E")}

    def fn_render_parquet(tid, d, u):
        if not isinstance(d, dict): return u.inv(tid, "bad_input")
        miss = sorted(k for k in ("rows", "columns") if k not in d)
        if miss: return u.need(tid, miss)
        rows = u.int_in(d.get("rows"), 1, 1000000000)
        cols = d.get("columns")
        if rows is None or not isinstance(cols, list) or not cols or len(cols) > 100: return u.inv(tid, "bad_input")
        types = {"INT32", "INT64", "FLOAT", "DOUBLE", "BOOLEAN", "BYTE_ARRAY"}
        seen, plan = set(), []
        for c in cols:
            if not isinstance(c, list) or len(c) != 4: return u.inv(tid, "bad_input")
            nm = u.str_id(c[0], 40)
            if nm is None or nm in seen: return u.inv(tid, "bad_input")
            seen.add(nm)
            tp = c[1]
            if not isinstance(tp, str) or tp not in types: return u.inv(tid, "bad_input")
            card = u.int_in(c[2], 0, rows)
            if card is None or not isinstance(c[3], bool): return u.inv(tid, "bad_input")
            if tp in ("FLOAT", "DOUBLE"): enc = "BYTE_STREAM_SPLIT"
            elif c[3] and tp in ("INT32", "INT64"): enc = "DELTA_BINARY_PACKED"
            elif tp != "BOOLEAN" and (card <= 16 or card * 2 <= rows): enc = "RLE_DICTIONARY"
            else: enc = "PLAIN"
            if tp in ("FLOAT", "DOUBLE"): codec = "SNAPPY"
            elif enc == "RLE_DICTIONARY": codec = "ZSTD"
            elif card * 4 <= rows: codec = "ZSTD"
            else: codec = "SNAPPY"
            plan.append([nm, enc, codec])
        z = sum(1 for p in plan if p[2] == "ZSTD")
        s = sum(1 for p in plan if p[2] == "SNAPPY")
        return {"task_id": tid, "status": "valid", "column_count": len(plan), "plan": plan, "zstd_codecs": z, "snappy_codecs": s}

    RENDER_FNS = {
        "std-odcs-data-contract-validate": fn_render_odcs,
        "std-ols-linear-regression-stats": fn_render_ols,
        "std-options-black-scholes-greeks": fn_render_bsm,
        "std-pagerank-power-iter-check": fn_render_pagerank,
        "std-parquet-compression-bench": fn_render_parquet,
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
