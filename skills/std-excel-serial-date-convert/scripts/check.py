#!/usr/bin/env python3
"""Clean-room independent verifier for std-excel-serial-date-convert."""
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
    def fn_check_excel(tid, d, u):
        import datetime
        mode = d.get("mode")
        value = d.get("value")
        system = d.get("date_system")
        if type(mode) is not str or mode not in ("serial_to_iso", "iso_to_serial"):
            return u.inv(tid, "bad_mode")
        if type(system) is not int or system not in (1900, 1904):
            return u.inv(tid, "bad_system")
        if mode == "serial_to_iso":
            s = u.int_in(value, 0, 100000)
            if s is None:
                return u.inv(tid, "bad_value")
            if system == 1900:
                if s == 0:
                    return u.inv(tid, "bad_value")
                if s == 60:
                    return {"task_id": tid, "status": "valid", "date_system": 1900, "serial": 60, "iso": "1900-02-29", "lotus_bug": True}
                offset = s if s < 60 else s - 1
                start = datetime.date(1899, 12, 31)
            else:
                offset = s
                start = datetime.date(1904, 1, 1)
            out_day = start + datetime.timedelta(days=offset)
            return {"task_id": tid, "status": "valid", "date_system": system, "serial": s, "iso": out_day.isoformat(), "lotus_bug": False}
        if type(value) is not str:
            return u.inv(tid, "bad_value")
        day = u.parse_date(value)
        if day is None:
            return u.inv(tid, "bad_date")
        if system == 1900:
            if day < datetime.date(1900, 1, 1):
                return u.inv(tid, "bad_date")
            if day <= datetime.date(1900, 2, 28):
                serial = (day - datetime.date(1899, 12, 31)).days
            else:
                serial = (day - datetime.date(1899, 12, 30)).days
        else:
            if day < datetime.date(1904, 1, 1):
                return u.inv(tid, "bad_date")
            serial = (day - datetime.date(1904, 1, 1)).days
        if serial < 0 or serial > 100000:
            return u.inv(tid, "bad_value")
        return {"task_id": tid, "status": "valid", "date_system": system, "serial": serial, "iso": day.isoformat(), "lotus_bug": False}

    def fn_check_fx(tid, d, u):
        base = d.get("base")
        frm = d.get("from_ccy")
        to = d.get("to_ccy")

        def code_ok(x):
            return type(x) is str and len(x) == 3 and all("A" <= c <= "Z" for c in x)

        if not code_ok(base) or not code_ok(frm) or not code_ok(to):
            return u.inv(tid, "bad_ccy")
        if len({base, frm, to}) != 3:
            return u.inv(tid, "bad_ccy")
        rates = d.get("rates")
        if type(rates) is not list or not (1 <= len(rates) <= 20):
            return u.inv(tid, "bad_rates")
        table = {}
        for row in rates:
            if type(row) not in (list, tuple) or len(row) != 2:
                return u.inv(tid, "bad_rates")
            ccy = row[0]
            if not code_ok(ccy) or ccy == base or ccy in table:
                return u.inv(tid, "bad_rates")
            rate = u.int_in(row[1], 1, 10 ** 12)
            if rate is None:
                return u.inv(tid, "bad_rates")
            table[ccy] = rate
        if frm not in table or to not in table:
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
        cross = u.div_he(table[to] * 1000000, table[frm])
        converted = u.div_he(amt * cross, 1000000)
        gap = abs(cross - direct)
        bps = u.div_he(gap * 10000, direct)
        flag = gap * 10000 > tol * direct
        return {"task_id": tid, "status": "valid", "base": base, "from_ccy": frm, "to_ccy": to, "cross_micro": cross, "converted_minor": converted, "discrepancy_bps": bps, "arbitrage": flag}

    def fn_check_gini(tid, d, u):
        values = d.get("values")
        if type(values) is not list or len(values) < 2 or len(values) > 200:
            return u.inv(tid, "bad_values")
        xs = []
        for v in values:
            iv = u.int_in(v, 0, 10 ** 12)
            if iv is None:
                return u.inv(tid, "bad_values")
            xs.append(iv)
        xs.sort()
        n = len(xs)
        total = sum(xs)
        if total <= 0:
            return u.inv(tid, "zero_total")
        w = sum((i + 1) * x for i, x in enumerate(xs))
        gini = u.div_he((2 * w - (n + 1) * total) * 1000000, n * total)
        hoover = u.div_he(sum(abs(n * x - total) for x in xs) * 1000000, 2 * n * total)
        pref = []
        acc = 0
        for x in xs:
            acc += x
            pref.append(acc)
        dec = []
        for k in range(1, 10):
            num = k * n
            q, rem = divmod(num, 10)
            s10 = (pref[q - 1] if q > 0 else 0) * 10 + rem * xs[q]
            dec.append(u.div_he(s10 * 1000000, total * 10))
        pcts = {}
        for pct in (10, 50, 90, 99):
            i = (pct * n + 99) // 100 - 1
            i = 0 if i < 0 else (n - 1 if i >= n else i)
            pcts[pct] = xs[i]
        q90 = u.div_he(pcts[90] * 1000000, pcts[10]) if pcts[10] > 0 else None
        q99 = u.div_he(pcts[99] * 1000000, pcts[50]) if pcts[50] > 0 else None
        return {"task_id": tid, "status": "valid", "n": n, "total": total, "gini_ppm": gini, "hoover_ppm": hoover, "lorenz_deciles_ppm": dec, "p10": pcts[10], "p50": pcts[50], "p90": pcts[90], "p99": pcts[99], "p90_p10_ppm": q90, "p99_p50_ppm": q99}

    def fn_check_gx(tid, d, u):
        suite_name = u.str_id(d.get("suite_name"), 40)
        if suite_name is None:
            return u.inv(tid, "bad_name")
        cols = d.get("columns")
        if type(cols) is not list or len(cols) < 1 or len(cols) > 20:
            return u.inv(tid, "bad_cols")
        allowed_keys = {"name", "kind", "nullable", "unique", "allowed", "min", "max"}
        names = set()
        exps = []
        for spec in cols:
            if type(spec) is not dict or not set(spec.keys()).issubset(allowed_keys):
                return u.inv(tid, "bad_col")
            nm = u.str_id(spec.get("name"), 40)
            if nm is None:
                return u.inv(tid, "bad_col")
            if nm in names:
                return u.inv(tid, "dup_col")
            names.add(nm)
            kind = spec.get("kind")
            if type(kind) is not str or kind not in ("int", "str"):
                return u.inv(tid, "bad_kind")
            nullable = spec.get("nullable", True)
            if type(nullable) is not bool:
                return u.inv(tid, "bad_bool")
            unique = spec.get("unique", False)
            if type(unique) is not bool:
                return u.inv(tid, "bad_bool")
            vals = None
            if "allowed" in spec:
                raw = spec.get("allowed")
                if type(raw) is not list or len(raw) < 1 or len(raw) > 20:
                    return u.inv(tid, "bad_set")
                vals = []
                used = set()
                for item in raw:
                    if kind == "str":
                        item_val = u.str_id(item, 40)
                        if item_val is None:
                            return u.inv(tid, "bad_set")
                    else:
                        item_val = u.int_in(item, -10 ** 15, 10 ** 15)
                        if item_val is None:
                            return u.inv(tid, "bad_set")
                    if item_val in used:
                        return u.inv(tid, "bad_set")
                    used.add(item_val)
                    vals.append(item_val)
            lo_flag = "min" in spec
            hi_flag = "max" in spec
            lo = hi = None
            if kind == "int":
                if lo_flag:
                    lo = u.int_in(spec.get("min"), -10 ** 15, 10 ** 15)
                    if lo is None:
                        return u.inv(tid, "bad_rng")
                if hi_flag:
                    hi = u.int_in(spec.get("max"), -10 ** 15, 10 ** 15)
                    if hi is None:
                        return u.inv(tid, "bad_rng")
            elif lo_flag or hi_flag:
                return u.inv(tid, "bad_rng")
            if lo_flag and hi_flag and lo is not None and hi is not None and lo > hi:
                return u.inv(tid, "bad_rng")
            if not nullable:
                exps.append({"expectation_type": "expect_column_values_to_not_be_null", "kwargs": {"column": nm}})
            if unique:
                exps.append({"expectation_type": "expect_column_values_to_be_unique", "kwargs": {"column": nm}})
            if "allowed" in spec:
                exps.append({"expectation_type": "expect_column_values_to_be_in_set", "kwargs": {"column": nm, "value_set": vals}})
            if lo_flag or hi_flag:
                kwargs = {"column": nm}
                if lo_flag:
                    kwargs["min_value"] = lo
                if hi_flag:
                    kwargs["max_value"] = hi
                exps.append({"expectation_type": "expect_column_values_to_be_between", "kwargs": kwargs})
        suite = {
            "expectation_suite_name": suite_name,
            "data_asset_type": "Dataset",
            "expectations": exps,
            "meta": {"great_expectations_version": "0.18.0"},
        }
        return {"task_id": tid, "status": "valid", "suite_name": suite_name, "column_count": len(names), "expectation_count": len(exps), "suite": suite}

    def fn_check_hive(tid, d, u):
        objects = d.get("objects")
        if type(objects) is not list or len(objects) < 1 or len(objects) > 200:
            return u.inv(tid, "bad_objects")
        expected = d.get("expected_dates")
        if type(expected) is not list or len(expected) > 200:
            return u.inv(tid, "bad_dates")
        exp_dates = []
        seen_dates = set()
        for raw_date in expected:
            day = u.parse_date(raw_date)
            if day is None:
                return u.inv(tid, "bad_dates")
            s = day.isoformat()
            if s in seen_dates:
                return u.inv(tid, "bad_dates")
            seen_dates.add(s)
            exp_dates.append(s)
        tiny = u.int_in(d.get("tiny_bytes"), 0, 10 ** 15)
        if tiny is None:
            return u.inv(tid, "bad_tiny")
        by_date = {}
        bad_count = 0
        for obj in objects:
            if type(obj) not in (list, tuple) or len(obj) != 2:
                return u.inv(tid, "bad_object")
            path = obj[0]
            if type(path) is not str or not path or len(path) > 300 or path != path.strip():
                return u.inv(tid, "bad_object")
            if any(ord(c) < 32 or ord(c) == 127 for c in path):
                return u.inv(tid, "bad_object")
            size = u.int_in(obj[1], 0, 10 ** 15)
            if size is None:
                return u.inv(tid, "bad_object")
            kv = []
            ok = True
            for seg in path.split("/"):
                if "=" not in seg:
                    continue
                key, _, val = seg.partition("=")
                if not key or not val or "=" in val:
                    ok = False
                    break
                if any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "_") for c in key):
                    ok = False
                    break
                kv.append((key, val))
            if not ok or [k for k, _ in kv] != ["year", "month", "day"]:
                bad_count += 1
                continue
            yv, mv, dv = kv[0][1], kv[1][1], kv[2][1]
            if len(yv) != 4 or len(mv) != 2 or len(dv) != 2 or not u.digits(yv + mv + dv):
                bad_count += 1
                continue
            if any(not ("0" <= c <= "9") for c in yv + mv + dv):
                bad_count += 1
                continue
            day = u.parse_date(yv + "-" + mv + "-" + dv)
            if day is None:
                bad_count += 1
                continue
            s = day.isoformat()
            rec = by_date.get(s)
            if rec is None:
                rec = [0, 0, 0]
                by_date[s] = rec
            rec[0] += 1
            rec[1] += size
            if size < tiny:
                rec[2] += 1
        partitions = []
        tiny_total = 0
        for s in sorted(by_date):
            files, byte_count, tiny_files = by_date[s]
            tiny_total += tiny_files
            partitions.append({"date": s, "files": files, "bytes": byte_count, "tiny_files": tiny_files})
        missing = sorted(x for x in exp_dates if x not in by_date)
        byte_totals = [by_date[s][1] for s in by_date]
        if byte_totals:
            max_b = max(byte_totals)
            min_b = min(byte_totals)
            skew = u.div_he((max_b - min_b) * 1000000, max_b) if max_b > 0 else 0
        else:
            max_b = 0
            skew = 0
        return {"task_id": tid, "status": "valid", "object_count": len(objects), "malformed_count": bad_count, "partition_count": len(partitions), "partitions": partitions, "missing_dates": missing, "tiny_file_count": tiny_total, "max_partition_bytes": max_b, "skew_ppm": skew}

    CHECK_FNS = {
        "std-excel-serial-date-convert": fn_check_excel,
        "std-fx-triangulation-cross-rate": fn_check_fx,
        "std-gini-lorenz-inequality-calc": fn_check_gini,
        "std-great-expectations-suite": fn_check_gx,
        "std-hive-partition-path-parse": fn_check_hive,
    }
    return CHECK_FNS


def _init_b1():
    from fractions import Fraction

    def fn_check_iceberg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        for req_k in ("transform", "column"):
            if d.get(req_k) is None:
                return u.need(tid, [req_k])
        kind = d["transform"]
        if type(kind) is not str or kind not in ("day", "hour", "month", "bucket", "truncate"):
            return u.inv(tid, "bad_transform")
        col_name = u.str_id(d["column"])
        if col_name is None:
            return u.inv(tid, "bad_column")
        if kind in ("bucket", "truncate"):
            raw_p = d.get("param")
            if raw_p is None:
                return u.need(tid, ["param"])
            arg = u.int_in(raw_p, 1, 1000000)
            if arg is None:
                return u.inv(tid, "bad_param")
            expr = f"{kind}({arg}, {col_name})"
        else:
            expr = f"{kind}({col_name})"
        raw_sid = d.get("source_id")
        src_id = 1 if raw_sid is None else u.int_in(raw_sid, 1, 1000000)
        if src_id is None:
            return u.inv(tid, "bad_source_id")
        part_spec = {
            "spec-id": 0,
            "fields": [{
                "source-id": src_id,
                "field-id": 1000,
                "name": f"{col_name}_{kind}",
                "transform": expr,
            }],
        }
        return {
            "task_id": tid,
            "status": "valid",
            "source_column": col_name,
            "source_id": src_id,
            "transform": expr,
            "partition_spec": part_spec,
        }

    def fn_check_jsonschema(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        for req_k in ("table", "column", "type", "required"):
            if d.get(req_k) is None:
                return u.need(tid, [req_k])
        tbl = u.str_id(d["table"])
        if tbl is None or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", tbl):
            return u.inv(tid, "bad_table")
        col = u.str_id(d["column"])
        if col is None or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", col):
            return u.inv(tid, "bad_column")
        jtype = d["type"]
        sql_map = {"string": "TEXT", "integer": "BIGINT", "number": "DOUBLE PRECISION", "boolean": "BOOLEAN"}
        if type(jtype) is not str or jtype not in sql_map:
            return u.inv(tid, "bad_type")
        is_req = d["required"]
        if type(is_req) is not bool:
            return u.inv(tid, "bad_required")
        max_len = None
        if d.get("max_length") is not None:
            max_len = u.int_in(d["max_length"], 1, 10485760)
            if max_len is None:
                return u.inv(tid, "bad_max_length")
        lo_bound = None if d.get("minimum") is None else u.int_in(d["minimum"], -(10**12), 10**12)
        hi_bound = None if d.get("maximum") is None else u.int_in(d["maximum"], -(10**12), 10**12)
        if (d.get("minimum") is not None and lo_bound is None) or (d.get("maximum") is not None and hi_bound is None):
            return u.inv(tid, "bad_range")
        if lo_bound is not None and hi_bound is not None and lo_bound > hi_bound:
            return u.inv(tid, "bad_range")
        enum_vals = None
        if d.get("enum") is not None:
            raw_enum = d["enum"]
            if type(raw_enum) is not list or not (1 <= len(raw_enum) <= 20):
                return u.inv(tid, "bad_enum")
            enum_vals = []
            for elem in raw_enum:
                tok = u.str_id(elem) if type(elem) is str else None
                if tok is None:
                    return u.inv(tid, "bad_enum")
                enum_vals.append(tok)
        col_type = f"VARCHAR({max_len})" if (jtype == "string" and max_len is not None) else sql_map[jtype]
        clauses = ["NOT NULL" if is_req else "NULL"]
        if enum_vals is not None:
            quoted = ", ".join(f"'{v.replace(chr(39), chr(39) * 2)}'" for v in enum_vals)
            clauses.append(f"CHECK ({col} IN ({quoted}))")
        if jtype in ("integer", "number"):
            if lo_bound is not None:
                clauses.append(f"CHECK ({col} >= {lo_bound})")
            if hi_bound is not None:
                clauses.append(f"CHECK ({col} <= {hi_bound})")
        return {"task_id": tid, "status": "valid", "ddl": f"CREATE TABLE {tbl} ({col} {col_type} {' '.join(clauses)});"}

    def fn_check_kafka(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        for req_k in ("event", "ops"):
            if d.get(req_k) is None:
                return u.need(tid, [req_k])
        raw_ev = d["event"]
        if type(raw_ev) is not dict:
            return u.inv(tid, "bad_event")
        state = {}
        for k, v in raw_ev.items():
            if type(k) is not str or not (1 <= len(k) <= 80) or type(v) is not str or len(v) > 200:
                return u.inv(tid, "bad_event")
            state[k] = v
        raw_ops = d["ops"]
        if type(raw_ops) is not list or len(raw_ops) > 20:
            return u.inv(tid, "bad_ops")
        for step in raw_ops:
            if type(step) is not dict:
                return u.inv(tid, "bad_ops")
            action = step.get("op")
            fld = step.get("field")
            if type(action) is not str or action not in ("extract", "replace", "drop", "mask"):
                return u.inv(tid, "bad_ops")
            if type(fld) is not str or not (1 <= len(fld) <= 80):
                return u.inv(tid, "bad_ops")
            if action == "replace":
                dst = step.get("target")
                if type(dst) is not str or not (1 <= len(dst) <= 80):
                    return u.inv(tid, "bad_ops")
                if fld in state:
                    val = state.pop(fld)
                    state[dst] = val
            elif action == "extract":
                state = {fld: state[fld]} if fld in state else {}
            elif action == "drop":
                state.pop(fld, None)
            else:
                mask_val = "***" if step.get("replacement") is None else step.get("replacement")
                if type(mask_val) is not str or len(mask_val) > 80:
                    return u.inv(tid, "bad_ops")
                if fld in state:
                    state[fld] = mask_val
        return {"task_id": tid, "status": "valid", "event": state, "ops_applied": len(raw_ops)}

    def fn_check_km(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if d.get("rows") is None:
            return u.need(tid, ["rows"])
        raw_rows = d["rows"]
        if type(raw_rows) is not list or not (1 <= len(raw_rows) <= 50):
            return u.inv(tid, "bad_rows")
        by_time: dict[int, list[int]] = {}
        total_obs = 0
        for rec in raw_rows:
            if type(rec) is not dict:
                return u.inv(tid, "bad_rows")
            t_val = u.int_in(rec.get("t"), 0, 100000)
            ev_val = u.int_in(rec.get("e"), 0, 1)
            if t_val is None or ev_val is None:
                return u.inv(tid, "bad_rows")
            bucket = by_time.setdefault(t_val, [0, 0])
            bucket[0] += 1
            bucket[1] += ev_val
            total_obs += 1
        surv = Fraction(1, 1)
        gw_sum = Fraction(0, 1)
        hit_zero = False
        at_risk = total_obs
        curve = []
        med_t = None
        for t_val in sorted(by_time):
            leaving, deaths = by_time[t_val]
            if deaths > 0:
                surv *= Fraction(at_risk - deaths, at_risk)
                if at_risk > deaths:
                    gw_sum += Fraction(deaths, at_risk * (at_risk - deaths))
                else:
                    hit_zero = True
                if med_t is None and surv * 2 <= 1:
                    med_t = t_val
                s_str = str(surv.numerator) if surv.denominator == 1 else f"{surv.numerator}/{surv.denominator}"
                curve.append({"t": t_val, "n": at_risk, "d": deaths, "s": s_str})
            at_risk -= leaving
        gw_var = Fraction(0, 1) if (hit_zero or surv == 0) else (surv * surv * gw_sum)
        v_str = str(gw_var.numerator) if gw_var.denominator == 1 else f"{gw_var.numerator}/{gw_var.denominator}"
        return {"task_id": tid, "status": "valid", "points": curve, "median": med_t, "greenwood_var": v_str}

    def fn_check_lease(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        for req_k in ("payment_cents", "term_months", "annual_rate_bp"):
            if d.get(req_k) is None:
                return u.need(tid, [req_k])
        pmt_c = u.int_in(d["payment_cents"], 1, 10**12)
        if pmt_c is None:
            return u.inv(tid, "bad_payment_cents")
        months = u.int_in(d["term_months"], 1, 360)
        if months is None:
            return u.inv(tid, "bad_term_months")
        rate_bp = u.int_in(d["annual_rate_bp"], 0, 20000)
        if rate_bp is None:
            return u.inv(tid, "bad_annual_rate_bp")
        # Independent closed-form annuity factor PV = pmt * (1 - (1+r)^(-n)) / r (or pmt * n if r == 0).
        if rate_bp == 0:
            pv_exact = Fraction(pmt_c * months, 1)
        else:
            m_rate = Fraction(rate_bp, 120000)
            disc = (1 + m_rate) ** months
            pv_exact = Fraction(pmt_c, 1) * (disc - 1) / (m_rate * disc)
        init_liab = u.div_he(pv_exact.numerator, pv_exact.denominator)
        balance = init_liab
        rows = []
        for idx in range(1, months + 1):
            open_b = balance
            if open_b == 0:
                intr, prin, pay_now = 0, 0, 0
            else:
                intr = u.div_he(open_b * rate_bp, 120000)
                if idx == months:
                    prin = open_b
                    pay_now = intr + prin
                else:
                    prin = pmt_c - intr
                    if prin < 0:
                        return u.inv(tid, "bad_payment_cents")
                    if prin >= open_b:
                        prin = open_b
                        pay_now = intr + prin
                    else:
                        pay_now = pmt_c
            close_b = open_b - prin
            rows.append({
                "month": idx,
                "opening_cents": open_b,
                "interest_cents": intr,
                "payment_cents": pay_now,
                "principal_cents": prin,
                "closing_cents": close_b,
            })
            balance = close_b
        return {
            "task_id": tid,
            "status": "valid",
            "initial_liability_cents": init_liab,
            "rou_asset_cents": init_liab,
            "schedule": rows,
        }

    CHECK_FNS = {
        "std-iceberg-partition-spec-gen": fn_check_iceberg,
        "std-jsonschema-to-sql-ddl": fn_check_jsonschema,
        "std-kafka-connect-smt-config": fn_check_kafka,
        "std-kaplan-meier-survival-table": fn_check_km,
        "std-lease-ifrs16-asc842-schedule": fn_check_lease,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_ledger(tid, d, u):
        rows = d["rows"]
        if type(rows) is not list:
            return u.inv(tid, "bad_rows")
        if len(rows) < 1 or len(rows) > 200:
            return u.inv(tid, "bad_len")
        per_entry = {}
        sa = sl = se = sr = sx = 0
        valid_accts = ("asset", "liability", "equity", "revenue", "expense")
        for item in rows:
            if type(item) is not dict:
                return u.inv(tid, "bad_row")
            for key in ("eid", "acct", "dr", "cr"):
                if key not in item:
                    return u.inv(tid, "bad_row")
            entry_id = u.int_in(item["eid"], 1, 1000000)
            kind = item["acct"]
            debit = u.int_in(item["dr"], 0, 10 ** 12)
            credit = u.int_in(item["cr"], 0, 10 ** 12)
            if entry_id is None or type(kind) is not str or debit is None or credit is None:
                return u.inv(tid, "bad_row")
            if kind not in valid_accts:
                return u.inv(tid, "bad_row")
            pair = per_entry.get(entry_id)
            if pair is None:
                pair = [0, 0]
                per_entry[entry_id] = pair
            pair[0] = pair[0] + debit
            pair[1] = pair[1] + credit
            if kind == "asset":
                sa = sa + debit - credit
            elif kind == "liability":
                sl = sl + credit - debit
            elif kind == "equity":
                se = se + credit - debit
            elif kind == "revenue":
                sr = sr + credit - debit
            else:
                sx = sx + debit - credit
        bal = True
        for pair in per_entry.values():
            if pair[0] != pair[1]:
                bal = False
        ni = sr - sx
        ident = sa == sl + se + ni
        return {"task_id": tid, "status": "valid", "balanced": bal, "assets": sa,
                "liabilities": sl, "equity": se, "net_income": ni, "identity": ident}

    def fn_check_canon(tid, d, u):
        labels = d["labels"]
        if type(labels) is not list:
            return u.inv(tid, "bad_labels")
        if len(labels) < 1 or len(labels) > 100:
            return u.inv(tid, "bad_len")
        words = ("food", "toys", "books", "tools", "sport", "music")
        synonyms = {"beverage": "food", "snack": "food", "grocery": "food", "groceries": "food",
                    "game": "toys", "toy": "toys", "novel": "books", "reading": "books",
                    "hardware": "tools", "diy": "tools", "sports": "sport", "athletic": "sport",
                    "audio": "music", "cd": "music"}

        def dist(x, y):
            row = list(range(len(y) + 1))
            for i in range(1, len(x) + 1):
                nxt = [i] + [0] * len(y)
                for j in range(1, len(y) + 1):
                    sub = row[j - 1] + (0 if x[i - 1] == y[j - 1] else 1)
                    ins = nxt[j - 1] + 1
                    dele = row[j] + 1
                    best = ins if ins < dele else dele
                    nxt[j] = best if best < sub else sub
                row = nxt
            return row[-1]

        out = []
        ok = miss = amb = 0
        for val in labels:
            if type(val) is not str or len(val) < 1 or len(val) > 80:
                return u.inv(tid, "bad_label")
            if not val.strip() or any(ord(ch) < 32 or ord(ch) == 127 for ch in val):
                return u.inv(tid, "bad_label")
            clean = " ".join(val.strip().split()).lower()
            if clean in words:
                target = clean
                method = "exact"
            elif clean in synonyms:
                target = synonyms[clean]
                method = "synonym"
            else:
                hits = [w for w in words if dist(clean, w) <= 2]
                if len(hits) == 1:
                    target = hits[0]
                    method = "fuzzy"
                elif len(hits) == 0:
                    target = ""
                    method = "unmatched"
                else:
                    target = ""
                    method = "ambiguous"
            if method == "unmatched":
                miss += 1
            elif method == "ambiguous":
                amb += 1
            else:
                ok += 1
            out.append({"dst": target, "how": method})
        return {"task_id": tid, "status": "valid", "maps": out, "matched": ok,
                "unmatched": miss, "ambiguous": amb}

    def fn_check_mw(tid, d, u):
        import math
        a = d["a"]
        b = d["b"]
        if type(a) is not list or type(b) is not list:
            return u.inv(tid, "bad_list")
        if len(a) < 1 or len(b) < 1 or len(a) > 200 or len(b) > 200:
            return u.inv(tid, "bad_len")
        first = []
        second = []
        for val in a:
            num = u.int_in(val, -10 ** 12, 10 ** 12)
            if num is None:
                return u.inv(tid, "bad_val")
            first.append(num)
        for val in b:
            num = u.int_in(val, -10 ** 12, 10 ** 12)
            if num is None:
                return u.inv(tid, "bad_val")
            second.append(num)
        na = len(first)
        nb = len(second)
        tagged = [(v, 0) for v in first] + [(v, 1) for v in second]
        tagged.sort(key=lambda pair: pair[0])
        total_n = na + nb
        sum_a2 = sum_b2 = ties = 0
        pos = 0
        while pos < total_n:
            end = pos + 1
            while end < total_n and tagged[end][0] == tagged[pos][0]:
                end += 1
            cnt = end - pos
            ties += cnt * cnt * cnt - cnt
            rank2 = (pos + 1) + end
            for idx in range(pos, end):
                if tagged[idx][1] == 0:
                    sum_a2 += rank2
                else:
                    sum_b2 += rank2
            pos = end
        U1x2 = sum_a2 - na * (na + 1)
        U2x2 = 2 * na * nb - U1x2
        prod = na * nb
        B = (total_n + 1) * total_n * (total_n - 1) - ties
        if B <= 0:
            return u.inv(tid, "zero_var")
        C = 12 * total_n * (total_n - 1)
        delta = U1x2 - prod
        denom = 4 * prod * B
        num = delta * delta * C * 10 ** 12
        root = math.isqrt(num // denom)
        if (2 * root + 1) * (2 * root + 1) * denom <= 4 * num:
            root += 1
        zscaled = root if delta >= 0 else -root
        if root >= 6000000:
            prob = 0
        else:
            scale = 10 ** 9
            zf = root * 1000
            bottom = scale + (231641900 * zf) // scale
            tt = (scale * scale) // bottom
            acc = 1330274429
            acc = -1821255978 + (tt * acc) // scale
            acc = 1781477937 + (tt * acc) // scale
            acc = -356563782 + (tt * acc) // scale
            acc = 319381530 + (tt * acc) // scale
            series = (tt * acc) // scale
            xf = (zf * zf) // (2 * scale)
            halvings = 0
            yy = xf
            while yy > scale // 2 and halvings < 30:
                yy //= 2
                halvings += 1
            t1 = scale
            total = scale
            for n in range(1, 40):
                t1 = u.div_he(-t1 * yy, scale * n)
                total += t1
                if t1 == 0:
                    break
            for _ in range(halvings):
                total = u.div_he(total * total, scale)
            density = u.div_he(total * 398942280, scale)
            tail = u.div_he(density * series, scale)
            if tail < 0:
                tail = 0
            if tail > scale:
                tail = scale
            prob = u.div_he(2 * tail, 1000)
            if prob < 0:
                prob = 0
            if prob > 1000000:
                prob = 1000000
        r_rb = u.div_he(U1x2 * 1000000, prod) - 1000000
        return {"task_id": tid, "status": "valid", "n1": na, "n2": nb, "u1_x2": U1x2,
                "u2_x2": U2x2, "z_ppm": zscaled, "p_ppm": prob, "rb_ppm": r_rb}

    def fn_check_basket(tid, d, u):
        baskets = d["baskets"]
        if type(baskets) is not list:
            return u.inv(tid, "bad_list")
        if len(baskets) < 1 or len(baskets) > 40:
            return u.inv(tid, "bad_len")
        one = {}
        two = {}
        ids = set()
        for basket in baskets:
            if type(basket) is not dict:
                return u.inv(tid, "bad_basket")
            if "id" not in basket or "items" not in basket:
                return u.inv(tid, "bad_basket")
            ident = u.int_in(basket["id"], 1, 1000000)
            if ident is None or ident in ids:
                return u.inv(tid, "bad_basket")
            ids.add(ident)
            items = basket["items"]
            if type(items) is not list:
                return u.inv(tid, "bad_items")
            if len(items) < 1 or len(items) > 12:
                return u.inv(tid, "bad_len")
            vals = []
            for raw in items:
                label = u.str_id(raw, 40)
                if label is None:
                    return u.inv(tid, "bad_item")
                vals.append(label)
            if len(set(vals)) != len(vals):
                return u.inv(tid, "dup_item")
            vals.sort()
            for label in vals:
                one[label] = one.get(label, 0) + 1
            for left in range(len(vals)):
                for right in range(left + 1, len(vals)):
                    key = (vals[left], vals[right])
                    two[key] = two.get(key, 0) + 1
        count_baskets = len(baskets)
        item_rows = [{"item": key, "count": one[key]} for key in sorted(one)]
        pair_rows = []
        for key in sorted(two):
            x, y = key
            both = two[key]
            cx = one[x]
            cy = one[y]
            sup = u.div_he(both * 1000000, count_baskets)
            cab = u.div_he(both * 1000000, cx)
            cba = u.div_he(both * 1000000, cy)
            lft = u.div_he(both * count_baskets * 1000000, cx * cy)
            vab = -1 if cx == both else u.div_he((count_baskets - cy) * cx * 1000000, count_baskets * (cx - both))
            vba = -1 if cy == both else u.div_he((count_baskets - cx) * cy * 1000000, count_baskets * (cy - both))
            pair_rows.append({"a": x, "b": y, "count": both, "support_ppm": sup,
                              "conf_ab_ppm": cab, "conf_ba_ppm": cba, "lift_ppm": lft,
                              "conv_ab_ppm": vab, "conv_ba_ppm": vba})
        return {"task_id": tid, "status": "valid", "n": count_baskets, "items": item_rows, "pairs": pair_rows}

    def fn_check_ranking(tid, d, u):
        qrels = d["qrels"]
        runs = d["runs"]
        if type(qrels) is not list:
            return u.inv(tid, "bad_qrels")
        if type(runs) is not list:
            return u.inv(tid, "bad_runs")
        if len(qrels) < 1 or len(qrels) > 100 or len(runs) < 1 or len(runs) > 50:
            return u.inv(tid, "bad_len")
        cutoff = u.int_in(d["k"], 1, 20)
        if cutoff is None:
            return u.inv(tid, "bad_k")
        discounts = (1000000, 630930, 500000, 430677, 386853, 356207, 333333, 315465, 301030, 289065,
                     278943, 270238, 262650, 255958, 250000, 244651, 239812, 235409, 231378, 227670)
        truth = {}
        for entry in qrels:
            if type(entry) is not dict:
                return u.inv(tid, "bad_qrel")
            for key in ("q", "doc", "rel"):
                if key not in entry:
                    return u.inv(tid, "bad_qrel")
            q = u.str_id(entry["q"], 40)
            doc = u.str_id(entry["doc"], 40)
            rel = u.int_in(entry["rel"], 0, 100)
            if q is None or doc is None or rel is None:
                return u.inv(tid, "bad_qrel")
            bucket = truth.get(q)
            if bucket is None:
                bucket = {}
                truth[q] = bucket
            if doc in bucket:
                return u.inv(tid, "dup_qrel")
            bucket[doc] = rel
        used = set()
        per = []
        tot_rr = tot_ap = tot_rec = tot_ndcg = 0
        for run in runs:
            if type(run) is not dict:
                return u.inv(tid, "bad_run")
            if "q" not in run or "docs" not in run:
                return u.inv(tid, "bad_run")
            q = u.str_id(run["q"], 40)
            if q is None or q in used:
                return u.inv(tid, "bad_run")
            used.add(q)
            docs = run["docs"]
            if type(docs) is not list:
                return u.inv(tid, "bad_docs")
            if len(docs) > 100:
                return u.inv(tid, "bad_len")
            ordered = []
            for raw in docs:
                doc = u.str_id(raw, 40)
                if doc is None:
                    return u.inv(tid, "bad_doc")
                ordered.append(doc)
            if len(set(ordered)) != len(ordered):
                return u.inv(tid, "dup_doc")
            bucket = truth.get(q, {})
            R = len([1 for v in bucket.values() if v > 0])
            hits = 0
            psum = 0
            dcg_ppm = 0
            rr_ppm = 0
            rank = 0
            for doc in ordered[:cutoff]:
                rank += 1
                rel = bucket.get(doc, 0)
                if rel > 0:
                    hits += 1
                    psum += u.div_he(hits * 1000000, rank)
                    if rr_ppm == 0:
                        rr_ppm = u.div_he(1000000, rank)
                dcg_ppm += rel * discounts[rank - 1]
            if R > 0:
                limit = R if R < cutoff else cutoff
                ap_ppm = u.div_he(psum, limit)
                recall_ppm = u.div_he(hits * 1000000, R)
            else:
                ap_ppm = 0
                recall_ppm = 0
            ideal = sorted([v for v in bucket.values() if v > 0], reverse=True)[:cutoff]
            idcg_ppm = 0
            for i, grade in enumerate(ideal):
                idcg_ppm += grade * discounts[i]
            ndcg_ppm = 0 if idcg_ppm == 0 else u.div_he(dcg_ppm * 1000000, idcg_ppm)
            per.append({"q": q, "rr_ppm": rr_ppm, "ap_ppm": ap_ppm, "recall_ppm": recall_ppm, "ndcg_ppm": ndcg_ppm})
            tot_rr += rr_ppm
            tot_ap += ap_ppm
            tot_rec += recall_ppm
            tot_ndcg += ndcg_ppm
        nq = len(per)
        return {"task_id": tid, "status": "valid", "k": cutoff, "queries": nq,
                "mrr_ppm": u.div_he(tot_rr, nq), "map_ppm": u.div_he(tot_ap, nq),
                "recall_ppm": u.div_he(tot_rec, nq), "ndcg_ppm": u.div_he(tot_ndcg, nq),
                "per": per}

    CHECK_FNS = {
        "std-ledger-trial-balance-check": fn_check_ledger,
        "std-lookup-fuzzy-canon-map": fn_check_canon,
        "std-mann-whitney-u-rank-test": fn_check_mw,
        "std-market-basket-apriori-lift": fn_check_basket,
        "std-ndcg-mrr-ranking-eval": fn_check_ranking,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_odcs(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        missing = sorted(f for f in ("apiVersion", "kind", "columns", "primary_key", "sla") if f not in d)
        if missing: return u.need(tid, missing)
        ver, kd, cols, pk, sla = d.get("apiVersion"), d.get("kind"), d.get("columns"), d.get("primary_key"), d.get("sla")
        if type(ver) is not str or type(kd) is not str or type(cols) is not list or type(pk) is not str or type(sla) is not dict: return u.inv(tid, "bad_input")
        if ver != "v3.0.0" or kd != "DataContract": return u.inv(tid, "bad_input")
        allowed = {"STRING", "INTEGER", "LONG", "FLOAT", "DOUBLE", "BOOLEAN", "DATE", "TIMESTAMP", "DECIMAL", "BINARY"}
        names, pii = [], []
        for entry in cols:
            if type(entry) is not str: return u.inv(tid, "bad_input")
            seg = entry.split(":")
            if len(seg) not in (2, 3): return u.inv(tid, "bad_input")
            nm, tp = seg[0], seg[1]
            if nm == "" or not nm.isascii() or len(nm) > 40 or any(ch.isspace() for ch in nm): return u.inv(tid, "bad_input")
            if tp not in allowed: return u.inv(tid, "bad_input")
            if len(seg) == 3:
                if seg[2] != "PII": return u.inv(tid, "bad_input")
                pii.append(nm)
            names.append(nm)
        if len(names) == 0 or len(set(names)) != len(names): return u.inv(tid, "bad_input")
        if pk not in names: return u.inv(tid, "bad_input")
        uniq = d.get("unique_cols", [])
        if type(uniq) is not list: return u.inv(tid, "bad_input")
        for x in uniq:
            if type(x) is not str or x not in names: return u.inv(tid, "bad_input")
        if len(set(uniq)) != len(uniq): return u.inv(tid, "bad_input")
        pdecl = d.get("pii_cols")
        if pdecl is not None:
            if type(pdecl) is not list: return u.inv(tid, "bad_input")
            for x in pdecl:
                if type(x) is not str or x not in pii: return u.inv(tid, "bad_input")
            if len(set(pdecl)) != len(pdecl): return u.inv(tid, "bad_input")
        fh = u.int_in(sla.get("freshness_hours"), 1, 8760)
        qs = u.int_in(sla.get("quality_score"), 0, 100)
        if fh is None or qs is None: return u.inv(tid, "bad_input")
        return {"task_id": tid, "status": "valid", "apiVersion": ver, "kind": kd, "column_count": len(names), "primary_key": pk, "unique_count": len(uniq), "pii_count": len(pii), "freshness_hours": fh, "quality_score": qs}

    def fn_check_ols(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = sorted(f for f in ("x", "y") if f not in d)
        if need: return u.need(tid, need)
        xv, yv = d.get("x"), d.get("y")
        if type(xv) is not list or type(yv) is not list or len(xv) != len(yv) or len(xv) < 3: return u.inv(tid, "bad_input")
        xs, ys = [], []
        for v in xv:
            z = u.int_in(v, -1000000, 1000000)
            if z is None: return u.inv(tid, "bad_input")
            xs.append(z)
        for v in yv:
            z = u.int_in(v, -1000000, 1000000)
            if z is None: return u.inv(tid, "bad_input")
            ys.append(z)
        import fractions as fr
        import decimal as dc
        dc.getcontext().prec = 50
        n = len(xs)
        sx, sy = sum(xs), sum(ys)
        sxy = sum(xs[i] * ys[i] for i in range(n))
        sx2 = sum(xs[i] * xs[i] for i in range(n))
        sy2 = sum(ys[i] * ys[i] for i in range(n))
        sxx = fr.Fraction(n * sx2 - sx * sx, n)
        if sxx == 0: return u.inv(tid, "bad_input")
        cov = fr.Fraction(n * sxy - sx * sy, n)
        syy = fr.Fraction(n * sy2 - sy * sy, n)
        if syy == 0: return u.inv(tid, "bad_input")
        m = cov / sxx
        b = fr.Fraction(sy, n) - m * fr.Fraction(sx, n)
        sse = syy - m * cov
        if sse <= 0: return u.inv(tid, "bad_input")
        mse = sse / (n - 2)
        r2 = 1 - sse / syy
        adj = 1 - (1 - r2) * fr.Fraction(n - 1, n - 2)
        def todec(q): return dc.Decimal(q.numerator) / dc.Decimal(q.denominator)
        def fmt(v): return format(v, ".10f")
        se_s = (todec(mse) / todec(sxx)).sqrt()
        se_i = todec(mse * (fr.Fraction(1, n) + fr.Fraction(sx, n) * fr.Fraction(sx, n) / sxx)).sqrt()
        rmse = todec(sse / n).sqrt()
        md, bd = todec(m), todec(b)
        return {"task_id": tid, "status": "valid", "n": n, "slope": fmt(md), "intercept": fmt(bd), "r2": fmt(todec(r2)), "adj_r2": fmt(todec(adj)), "se_slope": fmt(se_s), "se_intercept": fmt(se_i), "t_slope": fmt(md / se_s), "t_intercept": fmt(bd / se_i), "rmse": fmt(rmse), "sse": fmt(todec(sse)), "sst": fmt(todec(syy))}

    def fn_check_bsm(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = sorted(f for f in ("S", "K", "days", "r_bps", "q_bps", "sigma_bps") if f not in d)
        if need: return u.need(tid, need)
        S = u.int_in(d.get("S"), 1, 100000000)
        K = u.int_in(d.get("K"), 1, 100000000)
        days = u.int_in(d.get("days"), 1, 36500)
        rb = u.int_in(d.get("r_bps"), -10000, 10000)
        qb = u.int_in(d.get("q_bps"), -10000, 10000)
        sb = u.int_in(d.get("sigma_bps"), 1, 10000)
        if None in (S, K, days, rb, qb, sb): return u.inv(tid, "bad_input")
        import decimal as dc
        dc.getcontext().prec = 50
        D = dc.Decimal
        PI = D("3.14159265358979323846264338327950288419716939937510")
        Sd, Kd = D(S), D(K)
        T = D(days) / D(365)
        r, q, sig = D(rb) / D(10000), D(qb) / D(10000), D(sb) / D(10000)
        rt = T.sqrt()
        d1 = ((Sd / Kd).ln() + (r - q + sig * sig / D(2)) * T) / (sig * rt)
        d2 = d1 - sig * rt
        def norm(x):
            if x > D(9): return D(1)
            if x < D(-9): return D(0)
            z = x / D(2).sqrt()
            term, total, k, sq = z, z, 1, z * z
            limit = D("1e-40")
            while abs(term) >= limit and k < 400:
                term = -term * sq * D(2 * k - 1) / (D(k) * D(2 * k + 1))
                total += term
                k += 1
            return (D(1) + total * D(2) / PI.sqrt()) / D(2)
        er, eq = (-r * T).exp(), (-q * T).exp()
        a, b, na, nb = norm(d1), norm(d2), norm(-d1), norm(-d2)
        pdf = (-(d1 * d1) / D(2)).exp() / (D(2) * PI).sqrt()
        call = Sd * eq * a - Kd * er * b
        put = call - Sd * eq + Kd * er
        dc_ = eq * a
        th = -(Sd * eq * pdf * sig) / (D(2) * rt)
        err = put - (call - Sd * eq + Kd * er)
        def fmt(v):
            if abs(v) < D("5e-11"): v = D(0)
            return format(v, ".10f")
        return {"task_id": tid, "status": "valid", "call": fmt(call), "put": fmt(put), "delta_call": fmt(dc_), "delta_put": fmt(dc_ - eq), "gamma": fmt(eq * pdf / (Sd * sig * rt)), "vega": fmt(Sd * eq * pdf * rt), "theta_call": fmt(th + q * Sd * eq * a - r * Kd * er * b), "theta_put": fmt(th - q * Sd * eq * na + r * Kd * er * nb), "rho_call": fmt(Kd * T * er * b), "rho_put": fmt(-Kd * T * er * nb), "parity_error": fmt(err)}

    def fn_check_pagerank(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        if "edges" not in d: return u.need(tid, ["edges"])
        es = d.get("edges")
        if type(es) is not list or len(es) == 0 or len(es) > 500: return u.inv(tid, "bad_input")
        pr, top = [], 0
        for e in es:
            if type(e) is not list or len(e) != 2: return u.inv(tid, "bad_input")
            x, y = u.int_in(e[0], 0, 99), u.int_in(e[1], 0, 99)
            if x is None or y is None: return u.inv(tid, "bad_input")
            pr.append((x, y))
            top = max(top, x, y)
        n = top + 1
        import decimal as dc
        dc.getcontext().prec = 50
        D = dc.Decimal
        deg = [0] * n
        links = [[] for _ in range(n)]
        for x, y in pr:
            deg[x] += 1
            links[x].append(y)
        damp = D("0.85")
        rv = [D(1) / D(n) for _ in range(n)]
        res, loops = D(1), 0
        while loops < 2000:
            loops += 1
            hang = D(0)
            for i in range(n):
                if deg[i] == 0: hang += rv[i]
            start = (D(1) - damp) / D(n) + damp * hang / D(n)
            nv = [start for _ in range(n)]
            for i in range(n):
                if deg[i] > 0:
                    part = damp * rv[i] / D(deg[i])
                    for j in links[i]: nv[j] += part
            res = D(0)
            for i in range(n): res += abs(nv[i] - rv[i])
            rv = nv
            if res < D("1e-14"): break
        if res >= D("1e-10"): return u.inv(tid, "bad_input")
        s = D(0)
        for v in rv: s += v
        def fmt(x): return format(x, ".15f")
        return {"task_id": tid, "status": "valid", "vector": [fmt(v) for v in rv], "sum": fmt(s), "iterations": loops, "l1_residual": format(res, ".12E")}

    def fn_check_parquet(tid, d, u):
        if type(d) is not dict: return u.inv(tid, "bad_input")
        need = sorted(f for f in ("rows", "columns") if f not in d)
        if need: return u.need(tid, need)
        rows = u.int_in(d.get("rows"), 1, 1000000000)
        cols = d.get("columns")
        if rows is None or type(cols) is not list or len(cols) == 0 or len(cols) > 100: return u.inv(tid, "bad_input")
        allowed = {"INT32", "INT64", "FLOAT", "DOUBLE", "BOOLEAN", "BYTE_ARRAY"}
        used, plan = set(), []
        for c in cols:
            if type(c) is not list or len(c) != 4: return u.inv(tid, "bad_input")
            nm = u.str_id(c[0], 40)
            if nm is None or nm in used: return u.inv(tid, "bad_input")
            used.add(nm)
            tp = c[1]
            if type(tp) is not str or tp not in allowed: return u.inv(tid, "bad_input")
            card = u.int_in(c[2], 0, rows)
            if card is None or type(c[3]) is not bool: return u.inv(tid, "bad_input")
            if tp == "FLOAT" or tp == "DOUBLE": enc = "BYTE_STREAM_SPLIT"
            elif c[3] and (tp == "INT32" or tp == "INT64"): enc = "DELTA_BINARY_PACKED"
            elif tp != "BOOLEAN" and (card <= 16 or card * 2 <= rows): enc = "RLE_DICTIONARY"
            else: enc = "PLAIN"
            if tp == "FLOAT" or tp == "DOUBLE": codec = "SNAPPY"
            elif enc == "RLE_DICTIONARY": codec = "ZSTD"
            elif card * 4 <= rows: codec = "ZSTD"
            else: codec = "SNAPPY"
            plan.append([nm, enc, codec])
        zc = sum(1 for p in plan if p[2] == "ZSTD")
        sc = sum(1 for p in plan if p[2] == "SNAPPY")
        return {"task_id": tid, "status": "valid", "column_count": len(plan), "plan": plan, "zstd_codecs": zc, "snappy_codecs": sc}

    CHECK_FNS = {
        "std-odcs-data-contract-validate": fn_check_odcs,
        "std-ols-linear-regression-stats": fn_check_ols,
        "std-options-black-scholes-greeks": fn_check_bsm,
        "std-pagerank-power-iter-check": fn_check_pagerank,
        "std-parquet-compression-bench": fn_check_parquet,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Excel 1900 (Lotus 1900-02-29 bug) & 1904 serial numbers to ISO dates": "std-excel-serial-date-convert",
  "Multi-currency FX quotes to exact cross rates & triangular arb check": "std-fx-triangulation-cross-rate",
  "Value distribution vector to Lorenz curve, Gini & P90/P10 ratio": "std-gini-lorenz-inequality-calc",
  "Column profile stats & rules to Great Expectations suite JSON": "std-great-expectations-suite",
  "S3/GCS Hive partition paths audited for key consistency, skew & gaps": "std-hive-partition-path-parse",
  "Event table DDL + filter patterns to Apache Iceberg partition spec": "std-iceberg-partition-spec-gen",
  "JSON Schema Draft 2020-12 objects compiled to typed SQL DDL": "std-jsonschema-to-sql-ddl",
  "Source event JSON + transform rules to Kafka Connect SMT config JSON": "std-kafka-connect-smt-config",
  "Time-to-event + censor data to Kaplan-Meier S(t) & median survival": "std-kaplan-meier-survival-table",
  "IFRS 16 / ASC 842 lease liability & ROU asset PV schedule to cents": "std-lease-ifrs16-asc842-schedule",
  "General ledger journal entries to balanced trial-balance & A=L+E proof": "std-ledger-trial-balance-check",
  "Dirty free-text category strings mapped to canonical enum vocabulary": "std-lookup-fuzzy-canon-map",
  "Two numeric samples to tie-corrected Mann-Whitney U, z & effect size": "std-mann-whitney-u-rank-test",
  "Basket transactions to exact pair support, confidence & lift metrics": "std-market-basket-apriori-lift",
  "Ranked search hits + relevance judgments to MRR, MAP@K & NDCG@K": "std-ndcg-mrr-ranking-eval",
  "Open Data Contract Standard (ODCS) YAML validator for SLA & quality": "std-odcs-data-contract-validate",
  "(x, y) observations to OLS slope, intercept, R^2, SE & t-stats": "std-ols-linear-regression-stats",
  "European option inputs (S, K, T, r, q, sigma) to BSM price & Greeks": "std-options-black-scholes-greeks",
  "Directed graph edges to stationary PageRank vector (L1 < 1e-10)": "std-pagerank-power-iter-check",
  "Column cardinality & dtype profile to Parquet encoding & codec plan": "std-parquet-compression-bench"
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
