#!/usr/bin/env python3
"""Clean-room independent verifier for sw-qa-junit-trend-flake-score."""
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

KEY_TO_TASK = {
  "sw-qa-junit-trend-flake-score": "sw-qa-junit-trend-flake-score",
  "sw-qa-latency-histogram-merge": "sw-qa-latency-histogram-merge",
  "sw-qa-load-ramp-profile-math": "sw-qa-load-ramp-profile-math",
  "sw-qa-mutant-survivor-triage": "sw-qa-mutant-survivor-triage",
  "sw-qa-openapi-negative-matrix": "sw-qa-openapi-negative-matrix",
  "sw-qa-quarantine-sla-audit": "sw-qa-quarantine-sla-audit",
  "sw-qa-query-count-nplus1-gate": "sw-qa-query-count-nplus1-gate",
  "sw-qa-race-interleave-test-plan": "sw-qa-race-interleave-test-plan",
  "sw-qa-rc-soak-crashfree-calc": "sw-qa-rc-soak-crashfree-calc",
  "sw-qa-release-checklist-artifact-tie": "sw-qa-release-checklist-artifact-tie",
  "sw-qa-synthetic-tenant-isolation-tests": "sw-qa-synthetic-tenant-isolation-tests",
  "sw-qa-tarball-reproducibility-diff": "sw-qa-tarball-reproducibility-diff",
  "sw-qa-telemetry-sdk-compat-check": "sw-qa-telemetry-sdk-compat-check",
  "sw-qa-test-fixture-pii-audit": "sw-qa-test-fixture-pii-audit",
  "sw-qa-test-order-pollution-check": "sw-qa-test-order-pollution-check",
  "sw-qa-webhook-replay-order-suite": "sw-qa-webhook-replay-order-suite",
  "sw-qa-wheel-crate-tar-file-audit": "sw-qa-wheel-crate-tar-file-audit",
  "sw-qa-zero-downtime-drain-check": "sw-qa-zero-downtime-drain-check",
  "test-shard-balance-plan": "test-shard-balance-plan",
  "vpat-wcag-evidence-table": "vpat-wcag-evidence-table"
}
REQ_FIELDS = {
  "sw-qa-junit-trend-flake-score": [
    "window_days",
    "tests"
  ],
  "sw-qa-latency-histogram-merge": [
    "workers"
  ],
  "sw-qa-load-ramp-profile-math": [
    "rps",
    "think",
    "lat",
    "stages"
  ],
  "sw-qa-mutant-survivor-triage": [
    "mutants"
  ],
  "sw-qa-openapi-negative-matrix": [
    "op",
    "method",
    "fields"
  ],
  "sw-qa-quarantine-sla-audit": [
    "today",
    "sla_days",
    "entries"
  ],
  "sw-qa-query-count-nplus1-gate": [
    "route",
    "base_10",
    "base_100",
    "pr_10",
    "pr_100"
  ],
  "sw-qa-race-interleave-test-plan": [
    "endpoint",
    "patterns",
    "workers"
  ],
  "sw-qa-rc-soak-crashfree-calc": [
    "sessions",
    "crashes",
    "uptime_hours",
    "required_hours",
    "bar_bp"
  ],
  "sw-qa-release-checklist-artifact-tie": [
    "head_date",
    "gates"
  ],
  "sw-qa-synthetic-tenant-isolation-tests": [
    "routes",
    "token_tenant",
    "resource_tenant",
    "statuses"
  ],
  "sw-qa-tarball-reproducibility-diff": [
    "build_a",
    "build_b"
  ],
  "sw-qa-telemetry-sdk-compat-check": [
    "emitted_events",
    "expected_events",
    "emitted_props",
    "required_props",
    "enum_set",
    "allowed_enum",
    "emitted_types",
    "expected_types"
  ],
  "sw-qa-test-fixture-pii-audit": [
    "fixtures"
  ],
  "sw-qa-test-order-pollution-check": [
    "failing",
    "target",
    "prefixes"
  ],
  "sw-qa-webhook-replay-order-suite": [
    "events"
  ],
  "sw-qa-wheel-crate-tar-file-audit": [
    "entries"
  ],
  "sw-qa-zero-downtime-drain-check": [
    "termination_grace_period_seconds",
    "prestop_sleep_seconds",
    "max_inflight_timeout_seconds",
    "lb_deregister_seconds"
  ],
  "test-shard-balance-plan": [
    "n_runners",
    "durations"
  ],
  "vpat-wcag-evidence-table": [
    "findings"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-qa-junit-trend-flake-score": [
    "tests",
    "window_days"
  ],
  "sw-qa-latency-histogram-merge": [
    "buckets",
    "buckets_csv",
    "workers"
  ],
  "sw-qa-load-ramp-profile-math": [
    "lat",
    "rps",
    "stages",
    "think"
  ],
  "sw-qa-mutant-survivor-triage": [
    "mutants"
  ],
  "sw-qa-openapi-negative-matrix": [
    "fields",
    "method",
    "op"
  ],
  "sw-qa-quarantine-sla-audit": [
    "entries",
    "sla_days",
    "today"
  ],
  "sw-qa-query-count-nplus1-gate": [
    "base_10",
    "base_100",
    "pr_10",
    "pr_100",
    "route"
  ],
  "sw-qa-race-interleave-test-plan": [
    "endpoint",
    "patterns",
    "workers"
  ],
  "sw-qa-rc-soak-crashfree-calc": [
    "bar_bp",
    "crashes",
    "required_hours",
    "sessions",
    "uptime_hours"
  ],
  "sw-qa-release-checklist-artifact-tie": [
    "gates",
    "head_date"
  ],
  "sw-qa-synthetic-tenant-isolation-tests": [
    "resource_tenant",
    "routes",
    "statuses",
    "token_tenant"
  ],
  "sw-qa-tarball-reproducibility-diff": [
    "build_a",
    "build_b",
    "gzip_mtime_a",
    "gzip_mtime_b"
  ],
  "sw-qa-telemetry-sdk-compat-check": [
    "allowed_enum",
    "emitted_events",
    "emitted_props",
    "emitted_types",
    "enum_set",
    "expected_events",
    "expected_types",
    "required_props"
  ],
  "sw-qa-test-fixture-pii-audit": [
    "fixtures",
    "fixtures_csv"
  ],
  "sw-qa-test-order-pollution-check": [
    "failing",
    "prefixes",
    "target"
  ],
  "sw-qa-webhook-replay-order-suite": [
    "events"
  ],
  "sw-qa-wheel-crate-tar-file-audit": [
    "entries"
  ],
  "sw-qa-zero-downtime-drain-check": [
    "lb_deregister_seconds",
    "max_inflight_timeout_seconds",
    "prestop_sleep_seconds",
    "termination_grace_period_seconds"
  ],
  "test-shard-balance-plan": [
    "durations",
    "n_runners"
  ],
  "vpat-wcag-evidence-table": [
    "findings"
  ]
}.items()}
CSV_MODES = {
  "sw-qa-latency-histogram-merge": [
    "buckets",
    "buckets_csv"
  ],
  "sw-qa-test-fixture-pii-audit": [
    "fixtures",
    "fixtures_csv"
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
    def fn_check_flake(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys_ok = {"window_days", "tests"}
        for key in d.keys():
            if key not in keys_ok:
                return u.inv(tid, "unknown_field")
        missing = []
        if "window_days" not in d or d["window_days"] is None:
            missing.append("window_days")
        if "tests" not in d or d["tests"] is None:
            missing.append("tests")
        if missing:
            return u.need(tid, sorted(missing))
        wd = u.int_in(d["window_days"], 1, 60)
        if wd is None:
            return u.inv(tid, "bad_window_days")
        tl = d["tests"]
        if not isinstance(tl, list) or not (1 <= len(tl) <= 50):
            return u.inv(tid, "bad_tests")
        ids = set()
        calc = []
        for item in tl:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_test")
            for k in item.keys():
                if k not in ("id", "pass", "fail", "flip", "min", "age"):
                    return u.inv(tid, "bad_test")
            for req in ("id", "pass", "fail", "flip", "min"):
                if req not in item or item[req] is None:
                    return u.inv(tid, "bad_test")
            name = u.str_id(item["id"])
            if name is None:
                return u.inv(tid, "bad_test")
            if name in ids:
                return u.inv(tid, "dup_id")
            ids.add(name)
            p = u.int_in(item["pass"], 0, 1000000)
            f = u.int_in(item["fail"], 0, 1000000)
            flp = u.int_in(item["flip"], 0, 1000000)
            minutes = u.int_in(item["min"], 0, 1000000)
            if p is None or f is None or flp is None or minutes is None:
                return u.inv(tid, "bad_test")
            age = 0
            if "age" in item and item["age"] is not None:
                age = u.int_in(item["age"], 0, wd)
                if age is None:
                    return u.inv(tid, "bad_age")
            total_runs = p + f
            if total_runs <= 0:
                return u.inv(tid, "no_runs")
            flip_rate = u.div_he(flp * 1000, total_runs)
            wasted = minutes * f
            decay = u.div_he((flip_rate + wasted * 10) * (wd - age + 1), wd + 1)
            calc.append((decay, flp, name, wasted))
        calc.sort(key=lambda z: (-z[0], -z[1], z[2]))
        return {
            "task_id": tid, "status": "valid", "window_days": wd,
            "count": len(calc), "total_flips": sum(z[1] for z in calc),
            "wasted_min": sum(z[3] for z in calc),
            "total_score": sum(z[0] for z in calc),
            "ranking": [{"id": z[2], "score": z[0], "flips": z[1], "wasted": z[3]} for z in calc],
        }

    def fn_check_lat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d.keys():
            if k not in ("workers", "buckets", "buckets_csv"):
                return u.inv(tid, "unknown_field")
        if "workers" not in d or d["workers"] is None:
            return u.need(tid, ["workers"])
        workers = u.int_in(d["workers"], 1, 1000)
        if workers is None:
            return u.inv(tid, "bad_workers")
        jv = d["buckets"] if "buckets" in d else None
        cv = d["buckets_csv"] if "buckets_csv" in d else None
        if jv is None and cv is None:
            return u.need(tid, ["buckets"])
        if jv is not None and cv is not None:
            return u.inv(tid, "both_sources")
        pairs = []
        if cv is not None:
            if not isinstance(cv, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(cv, ("le", "count"), 50)
            if not isinstance(parsed, (list, tuple)) or len(parsed) < 1:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_csv")
                a = u.csv_int(row[0], 1, 3600000)
                b = u.csv_int(row[1], 0, 100000000)
                if a is None or b is None:
                    return u.inv(tid, "bad_csv")
                pairs.append((a, b))
        else:
            if not isinstance(jv, list) or len(jv) < 1 or len(jv) > 50:
                return u.inv(tid, "bad_buckets")
            for entry in jv:
                if not isinstance(entry, dict) or len(entry) != 2 or "le" not in entry or "count" not in entry:
                    return u.inv(tid, "bad_buckets")
                a = u.int_in(entry["le"], 1, 3600000)
                b = u.int_in(entry["count"], 0, 100000000)
                if a is None or b is None:
                    return u.inv(tid, "bad_buckets")
                pairs.append((a, b))
        last = 0
        total = 0
        weighted = 0
        for bound, count in pairs:
            if bound <= last:
                return u.inv(tid, "bad_order")
            last = bound
            total += count
            weighted += bound * count
        if total <= 0:
            return u.inv(tid, "empty_total")

        def quant(permille):
            need = (total * permille + 999) // 1000
            acc = 0
            for bound, count in pairs:
                acc += count
                if acc >= need:
                    return bound
            return last

        return {
            "task_id": tid, "status": "valid", "workers": workers,
            "bucket_count": len(pairs), "total": total, "checksum": weighted,
            "p50": quant(500), "p90": quant(900), "p99": quant(990), "p999": quant(999),
        }

    def fn_check_ramp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d.keys():
            if k not in ("rps", "think", "lat", "stages"):
                return u.inv(tid, "unknown_field")
        missing = [f for f in ("rps", "think", "lat", "stages") if f not in d or d[f] is None]
        if missing:
            return u.need(tid, sorted(missing))
        rps = u.int_in(d["rps"], 1, 10000000)
        if rps is None:
            return u.inv(tid, "bad_rps")
        think = u.int_in(d["think"], 0, 600000)
        if think is None:
            return u.inv(tid, "bad_think")
        lat = u.int_in(d["lat"], 1, 600000)
        if lat is None:
            return u.inv(tid, "bad_lat")
        stg = d["stages"]
        if not isinstance(stg, list) or not (1 <= len(stg) <= 20):
            return u.inv(tid, "bad_stages")
        seq = []
        for row in stg:
            if not isinstance(row, dict) or len(row) != 2 or "s" not in row or "v" not in row:
                return u.inv(tid, "bad_stage")
            secs = u.int_in(row["s"], 1, 86400)
            vus = u.int_in(row["v"], 1, 100000)
            if secs is None or vus is None:
                return u.inv(tid, "bad_stage")
            seq.append((secs, vus))
        per_req = lat + think
        total_secs = 0
        peak_vus = 0
        reqs = 0
        for secs, vus in seq:
            total_secs += secs
            if vus > peak_vus:
                peak_vus = vus
            reqs += (secs * vus * 1000) // per_req
        req_vus = (rps * per_req + 999) // 1000
        cap_rps = (peak_vus * 1000) // per_req
        return {
            "task_id": tid, "status": "valid", "total_s": total_secs, "peak_vus": peak_vus,
            "required_vus": req_vus, "capacity_rps": cap_rps, "requests": reqs,
            "meets_sla": peak_vus >= req_vus, "vu_deficit": max(0, req_vus - peak_vus),
        }

    def fn_check_mutant(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d.keys():
            if k != "mutants":
                return u.inv(tid, "unknown_field")
        if "mutants" not in d or d["mutants"] is None:
            return u.need(tid, ["mutants"])
        ml = d["mutants"]
        if not isinstance(ml, list) or len(ml) < 1 or len(ml) > 50:
            return u.inv(tid, "bad_mutants")
        all_kinds = ("arith", "boundary", "auth", "log", "debug")
        ids = set()
        survivors = []
        for entry in ml:
            if not isinstance(entry, dict):
                return u.inv(tid, "bad_mutant")
            for k in entry.keys():
                if k not in ("i", "f", "l", "k", "s", "r"):
                    return u.inv(tid, "bad_mutant")
            for req in ("i", "f", "l", "k", "s", "r"):
                if req not in entry or entry[req] is None:
                    return u.inv(tid, "bad_mutant")
            mid = u.str_id(entry["i"])
            fname = u.str_id(entry["f"])
            line = u.int_in(entry["l"], 1, 1000000)
            kind = entry["k"]
            status = entry["s"]
            risk = u.int_in(entry["r"], 1, 10)
            if mid is None or fname is None or line is None or risk is None:
                return u.inv(tid, "bad_mutant")
            if not isinstance(kind, str) or kind not in all_kinds:
                return u.inv(tid, "bad_kind")
            if not isinstance(status, str) or status not in ("surv", "kill"):
                return u.inv(tid, "bad_status")
            if mid in ids:
                return u.inv(tid, "dup_id")
            ids.add(mid)
            if status == "surv" and kind != "log" and kind != "debug":
                survivors.append((mid, fname, line, kind, risk))
        fscores = {}
        for mid, fname, line, kind, risk in survivors:
            fscores[fname] = fscores.get(fname, 0) + risk
        frows = [{"f": f, "r": fscores[f]} for f in sorted(fscores.keys(), key=lambda f: (-fscores[f], f))]
        q = sorted(survivors, key=lambda x: (-fscores[x[1]], -x[4], x[1], x[2], x[0]))
        return {
            "task_id": tid, "status": "valid", "total": len(ml),
            "kept": len(survivors), "filtered": len(ml) - len(survivors),
            "risk_sum": sum(x[4] for x in survivors), "files": frows,
            "queue": [{"i": x[0], "f": x[1], "l": x[2], "k": x[3], "r": x[4], "fr": fscores[x[1]]} for x in q],
        }

    def fn_check_openapi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        for k in d.keys():
            if k not in ("op", "method", "fields"):
                return u.inv(tid, "unknown_field")
        missing = [f for f in ("op", "method", "fields") if f not in d or d[f] is None]
        if missing:
            return u.need(tid, sorted(missing))
        op = u.str_id(d["op"])
        if op is None:
            return u.inv(tid, "bad_op")
        method = d["method"]
        if not isinstance(method, str) or method not in ("get", "post", "put", "patch", "delete"):
            return u.inv(tid, "bad_method")
        flds = d["fields"]
        if not isinstance(flds, list) or not (1 <= len(flds) <= 20):
            return u.inv(tid, "bad_fields")
        names = set()
        parsed = []
        for fd in flds:
            if not isinstance(fd, dict):
                return u.inv(tid, "bad_field")
            for k in fd.keys():
                if k not in ("n", "t", "r", "lo", "hi", "enum"):
                    return u.inv(tid, "bad_field")
            for reqk in ("n", "t", "r"):
                if reqk not in fd or fd[reqk] is None:
                    return u.inv(tid, "bad_field")
            nm = u.str_id(fd["n"])
            if nm is None:
                return u.inv(tid, "bad_field")
            if nm in names:
                return u.inv(tid, "dup_field")
            names.add(nm)
            tp = fd["t"]
            if not isinstance(tp, str) or tp not in ("string", "integer", "boolean"):
                return u.inv(tid, "bad_type")
            req = fd["r"]
            if type(req) is not bool:
                return u.inv(tid, "bad_field")
            lo = None
            hi = None
            if "lo" in fd and fd["lo"] is not None:
                lo = u.int_in(fd["lo"], -1000000, 1000000)
                if lo is None:
                    return u.inv(tid, "bad_bounds")
            if "hi" in fd and fd["hi"] is not None:
                hi = u.int_in(fd["hi"], -1000000, 1000000)
                if hi is None:
                    return u.inv(tid, "bad_bounds")
            if (lo is not None or hi is not None) and tp != "integer":
                return u.inv(tid, "bad_bounds")
            if lo is not None and hi is not None and lo > hi:
                return u.inv(tid, "bad_bounds")
            vals = None
            if "enum" in fd and fd["enum"] is not None:
                ev = fd["enum"]
                if not isinstance(ev, list) or len(ev) < 1 or len(ev) > 20 or tp != "string":
                    return u.inv(tid, "bad_enum")
                vals = []
                for item in ev:
                    sitem = u.str_id(item)
                    if sitem is None:
                        return u.inv(tid, "bad_enum")
                    vals.append(sitem)
            parsed.append((nm, tp, req, lo, hi, vals))
        counts = {"unauthenticated": 1, "missing_required": 0, "invalid_type": 0, "out_of_range": 0, "invalid_enum": 0}
        cases = [{"kind": "unauthenticated", "field": "*", "expected": 401}]
        for nm, tp, req, lo, hi, vals in parsed:
            if req:
                cases.append({"kind": "missing_required", "field": nm, "expected": 400})
                counts["missing_required"] += 1
            cases.append({"kind": "invalid_type", "field": nm, "expected": 422})
            counts["invalid_type"] += 1
            if tp == "integer" and (lo is not None or hi is not None):
                out = lo - 1 if lo is not None else hi + 1
                cases.append({"kind": "out_of_range", "field": nm, "expected": 422, "value": out})
                counts["out_of_range"] += 1
            if vals is not None:
                cases.append({"kind": "invalid_enum", "field": nm, "expected": 422})
                counts["invalid_enum"] += 1
        hit = 0
        for k in counts:
            if counts[k] > 0:
                hit += 1
        return {
            "task_id": tid, "status": "valid", "op": op, "method": method,
            "total": len(cases), "covered": hit, "coverage_pct": hit * 20,
            "by_kind": counts, "cases": cases,
        }

    CHECK_FNS = {
        "sw-qa-junit-trend-flake-score": fn_check_flake,
        "sw-qa-latency-histogram-merge": fn_check_lat,
        "sw-qa-load-ramp-profile-math": fn_check_ramp,
        "sw-qa-mutant-survivor-triage": fn_check_mutant,
        "sw-qa-openapi-negative-matrix": fn_check_openapi,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_quarantine(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = []
        for k in ("today", "sla_days", "entries"):
            if k not in d:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        today = u.parse_date(d["today"]) if isinstance(d["today"], str) else None
        sla = u.int_in(d["sla_days"], 1, 3650)
        entries = d["entries"]
        if today is None or sla is None or not isinstance(entries, list):
            return u.inv(tid, "bad_fields")
        if len(entries) > 200:
            return u.inv(tid, "too_many")
        pat = re.compile(r"^[A-Z]{2,8}-[0-9]{1,8}$")
        valid_tickets = 0
        violations = 0
        max_age = 0
        for e in entries:
            if not isinstance(e, dict):
                return u.inv(tid, "bad_entry")
            test = e.get("test")
            marker = e.get("marker")
            ticket = e.get("ticket")
            since_s = e.get("since")
            if not isinstance(test, str) or not (1 <= len(test) <= 80):
                return u.inv(tid, "bad_entry")
            if marker not in ("skip", "xfail", "ignore", "quarantine"):
                return u.inv(tid, "bad_marker")
            if not isinstance(ticket, str) or len(ticket) > 80:
                return u.inv(tid, "bad_ticket")
            since = u.parse_date(since_s) if isinstance(since_s, str) else None
            if since is None or since > today:
                return u.inv(tid, "bad_since")
            if pat.match(ticket):
                valid_tickets += 1
            age = (today - since).days
            if age > max_age:
                max_age = age
            if age > sla:
                violations += 1
        ok = violations == 0 and valid_tickets == len(entries)
        return {"task_id": tid, "status": "valid", "total": len(entries), "valid_tickets": valid_tickets,
                "violations": violations, "max_age_days": max_age, "ok": ok}

    def fn_check_nplus1(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("route", "base_10", "base_100", "pr_10", "pr_100")
        miss = [k for k in keys if k not in d]
        if miss:
            return u.need(tid, miss)
        route = u.str_id(d["route"])
        b10 = u.int_in(d["base_10"], 0, 10000000)
        b100 = u.int_in(d["base_100"], 0, 10000000)
        p10 = u.int_in(d["pr_10"], 0, 10000000)
        p100 = u.int_in(d["pr_100"], 0, 10000000)
        if route is None or b10 is None or b100 is None or p10 is None or p100 is None:
            return u.inv(tid, "bad_fields")
        if b100 < b10 or p100 < p10:
            return u.inv(tid, "non_monotonic")
        base_delta = b100 - b10
        pr_delta = p100 - p10
        return {"task_id": tid, "status": "valid", "route": route, "base_delta": base_delta,
                "pr_delta": pr_delta, "regressed": pr_delta > base_delta,
                "constant": pr_delta == 0, "ok": pr_delta == 0}

    def fn_check_race(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("endpoint", "patterns", "workers") if k not in d]
        if miss:
            return u.need(tid, miss)
        endpoint = u.str_id(d["endpoint"])
        workers = u.int_in(d["workers"], 1, 1000)
        pats = d["patterns"]
        if endpoint is None or workers is None or not isinstance(pats, list):
            return u.inv(tid, "bad_fields")
        allowed = ("double_submit", "stale_version", "out_of_order_webhook")
        for p in pats:
            if not isinstance(p, str) or p not in allowed:
                return u.inv(tid, "bad_pattern")
        uniq = sorted(set(pats))
        cases = [endpoint + ":" + p + ":w" + str(workers) for p in uniq]
        return {"task_id": tid, "status": "valid", "endpoint": endpoint, "cases": cases,
                "covered": len(uniq), "complete": len(uniq) == 3}

    def fn_check_soak(tid, d, u):
        import math
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("sessions", "crashes", "uptime_hours", "required_hours", "bar_bp")
        miss = [k for k in keys if k not in d]
        if miss:
            return u.need(tid, miss)
        sessions = u.int_in(d["sessions"], 1, 1000000000)
        crashes = u.int_in(d["crashes"], 0, 1000000000)
        uptime = u.int_in(d["uptime_hours"], 0, 10000000)
        reqh = u.int_in(d["required_hours"], 0, 10000000)
        bar = u.int_in(d["bar_bp"], 0, 10000)
        if sessions is None or crashes is None or uptime is None or reqh is None or bar is None:
            return u.inv(tid, "bad_fields")
        if crashes > sessions:
            return u.inv(tid, "crashes_gt_sessions")
        a = sessions - crashes
        cf = u.div_he(a * 10000, sessions)
        A = a * crashes * 40000 + 38416 * sessions
        sK = math.isqrt(A * sessions * 10 ** 12)
        margin = u.div_he(980000 * sK, sessions * (10000 * sessions + 38416) * 1000000)
        center = u.div_he((a * 10000 + 19208) * 10000, 10000 * sessions + 38416)
        low = center - margin
        if low < 0:
            low = 0
        if low > 10000:
            low = 10000
        soak = uptime >= reqh
        return {"task_id": tid, "status": "valid", "crash_free_bp": cf, "ci_low_bp": low,
                "soak_ok": soak, "ok": cf >= bar and soak}

    def fn_check_artifacts(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("head_date", "gates") if k not in d]
        if miss:
            return u.need(tid, miss)
        head = u.parse_date(d["head_date"]) if isinstance(d["head_date"], str) else None
        gates = d["gates"]
        if head is None or not isinstance(gates, list):
            return u.inv(tid, "bad_fields")
        if len(gates) > 200:
            return u.inv(tid, "too_many")
        jre = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,39}$")
        sre = re.compile(r"^[0-9a-f]{64}$")
        bad = []
        seen = set()
        total = 0
        for g in gates:
            if not isinstance(g, dict):
                return u.inv(tid, "bad_gate")
            gate = g.get("gate")
            job = g.get("job_id")
            sha = g.get("artifact_sha256")
            rd = g.get("run_date")
            appr = g.get("approver")
            if not isinstance(gate, str) or not (1 <= len(gate) <= 80):
                return u.inv(tid, "bad_gate")
            if not isinstance(job, str) or not isinstance(sha, str) or not isinstance(appr, str):
                return u.inv(tid, "bad_gate")
            ar = u.str_id(appr)
            if ar is None:
                return u.inv(tid, "bad_gate")
            total += 1
            dup = ar in seen
            if not dup:
                seen.add(ar)
            rdate = u.parse_date(rd) if isinstance(rd, str) else None
            good = bool(jre.match(job)) and bool(sre.match(sha)) and rdate is not None and rdate > head and not dup
            if not good:
                bad.append(gate)
        return {"task_id": tid, "status": "valid", "total": total, "distinct_approvers": len(seen),
                "bad_gates": bad, "ok": len(bad) == 0}

    CHECK_FNS = {
        "sw-qa-quarantine-sla-audit": fn_check_quarantine,
        "sw-qa-query-count-nplus1-gate": fn_check_nplus1,
        "sw-qa-race-interleave-test-plan": fn_check_race,
        "sw-qa-rc-soak-crashfree-calc": fn_check_soak,
        "sw-qa-release-checklist-artifact-tie": fn_check_artifacts,
    }

    SHA_A = "a" * 64

    SHA_B = "b" * 64
    return CHECK_FNS


def _init_b2():
    def check_tenant(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [k for k in ("routes", "token_tenant", "resource_tenant", "statuses") if k not in d or d.get(k) is None]
        if need:
            return u.need(tid, need)
        rv = d.get("routes")
        if not isinstance(rv, list) or len(rv) < 1 or len(rv) > 100:
            return u.inv(tid, "bad_routes")
        clean = []
        for item in rv:
            s = u.str_id(item, 80)
            if s is None:
                return u.inv(tid, "bad_routes")
            clean.append(s)
        if len(set(clean)) != len(clean):
            return u.inv(tid, "dup_route")
        a = u.str_id(d.get("token_tenant"), 40)
        b = u.str_id(d.get("resource_tenant"), 40)
        if a is None or b is None:
            return u.inv(tid, "bad_tenant")
        if a == b:
            return u.inv(tid, "same_tenant")
        ss = d.get("statuses")
        if not isinstance(ss, list) or len(ss) != len(clean):
            return u.inv(tid, "bad_status")
        for item in ss:
            v = u.int_in(item, 100, 599)
            if v is None or (v != 403 and v != 404):
                return u.inv(tid, "bad_status")
        return {"task_id": tid, "status": "valid", "route_count": len(clean), "pair_count": len(clean), "all_denied": True, "matrix_complete": True}

    def check_tar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [k for k in ("build_a", "build_b") if k not in d or d.get(k) is None]
        if need:
            return u.need(tid, need)
        def qbuild(v):
            if not isinstance(v, list) or len(v) < 1 or len(v) > 100:
                return None
            out = {}
            for row in v:
                if not isinstance(row, dict):
                    return None
                path = u.str_id(row.get("path"), 80)
                mode = u.int_in(row.get("mode"), 0, 65535)
                mtime = u.int_in(row.get("mtime"), 0, 9999999999)
                sha = u.str_id(row.get("sha256"), 64)
                if path is None or mode is None or mtime is None or sha is None:
                    return None
                if len(sha) < 8 or any(ch not in "0123456789abcdefABCDEF" for ch in sha) or path in out:
                    return None
                out[path] = (mode, mtime, sha)
            return out
        ba = qbuild(d.get("build_a"))
        bb = qbuild(d.get("build_b"))
        if ba is None or bb is None:
            return u.inv(tid, "bad_build")
        ga = d.get("gzip_mtime_a")
        gb = d.get("gzip_mtime_b")
        if ga is not None:
            ga = u.int_in(ga, 0, 9999999999)
            if ga is None:
                return u.inv(tid, "bad_gzip")
        if gb is not None:
            gb = u.int_in(gb, 0, 9999999999)
            if gb is None:
                return u.inv(tid, "bad_gzip")
        ka = list(ba.keys())
        kb = list(bb.keys())
        bijection = len(ka) == len(kb) and set(ka) == set(kb)
        order_ok = ka == kb
        sha_diff = 0
        mt_diff = 0
        mode_diff = 0
        leak = False
        allk = set(ka) | set(kb)
        for path in allk:
            if path.startswith("/") or "/build/" in path or "/tmp/" in path:
                leak = True
            if path not in ba or path not in bb:
                sha_diff += 1
            else:
                if ba[path][0] != bb[path][0]:
                    mode_diff += 1
                if ba[path][2] != bb[path][2]:
                    sha_diff += 1
                if ba[path][1] != bb[path][1]:
                    mt_diff += 1
        gzip_ok = ga == gb
        det = bijection and order_ok and sha_diff == 0 and mt_diff == 0 and mode_diff == 0 and gzip_ok and not leak
        return {"task_id": tid, "status": "valid", "entries_a": len(ba), "entries_b": len(bb), "path_bijection": bijection, "order_matches": order_ok, "sha_mismatches": sha_diff, "mtime_mismatches": mt_diff, "gzip_headers_match": gzip_ok, "build_path_leak": leak, "deterministic": det}

    def check_tel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        keys = ("emitted_events", "expected_events", "emitted_props", "required_props", "enum_set", "allowed_enum", "emitted_types", "expected_types")
        need = [k for k in keys if k not in d or d.get(k) is None]
        if need:
            return u.need(tid, need)
        clean = {}
        for k in keys:
            v = d.get(k)
            if not isinstance(v, list) or len(v) > 100:
                return u.inv(tid, "bad_field")
            arr = []
            for item in v:
                s = u.str_id(item, 80)
                if s is None:
                    return u.inv(tid, "bad_field")
                arr.append(s)
            clean[k] = arr
        ev_e = clean["emitted_events"]
        ev_x = clean["expected_events"]
        pr_e = clean["emitted_props"]
        pr_r = clean["required_props"]
        en_e = clean["enum_set"]
        en_a = clean["allowed_enum"]
        ty_e = clean["emitted_types"]
        ty_x = clean["expected_types"]
        events_ok = len(ev_e) == len(set(ev_e)) and len(ev_x) == len(set(ev_x)) and set(ev_e) == set(ev_x)
        req_ok = set(pr_r).issubset(set(pr_e))
        enum_ok = set(en_e).issubset(set(en_a))
        types_ok = len(ty_e) == len(set(ty_e)) and len(ty_x) == len(set(ty_x)) and set(ty_e) == set(ty_x)
        compatible = events_ok and req_ok and enum_ok and types_ok
        return {"task_id": tid, "status": "valid", "events_bijection": events_ok, "required_props_ok": req_ok, "enums_subset": enum_ok, "types_match": types_ok, "compatible": compatible}

    def check_pii(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        hj = "fixtures" in d and d.get("fixtures") is not None
        hc = "fixtures_csv" in d and d.get("fixtures_csv") is not None
        if not hj and not hc:
            return u.need(tid, ["fixtures"])
        if hj and hc:
            return u.inv(tid, "both_modes")
        recs = []
        if hc:
            raw = d.get("fixtures_csv")
            if not isinstance(raw, str) or len(raw) < 1 or len(raw) > 4000:
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("kind", "value", "count", "synthetic"), 50)
            if not isinstance(parsed, list) or len(parsed) < 1 or len(parsed) > 50:
                return u.inv(tid, "bad_csv")
            for row in parsed:
                if not isinstance(row, (list, tuple)) or len(row) != 4 or not all(isinstance(c, str) for c in row):
                    return u.inv(tid, "bad_row")
                kind = u.str_id(row[0], 20)
                val = u.str_id(row[1], 120)
                cnt = u.csv_int(row[2], 0, 100000)
                syn = u.csv_bool(row[3])
                if kind is None or val is None or cnt is None or syn is None:
                    return u.inv(tid, "bad_row")
                recs.append((kind, val, cnt, syn))
        else:
            items = d.get("fixtures")
            if not isinstance(items, list) or len(items) < 1 or len(items) > 50:
                return u.inv(tid, "bad_rows")
            for it in items:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                kind = u.str_id(it.get("kind"), 20)
                val = u.str_id(it.get("value"), 120)
                cnt = u.int_in(it.get("count"), 0, 100000)
                syn = it.get("synthetic")
                if kind is None or val is None or cnt is None or not isinstance(syn, bool):
                    return u.inv(tid, "bad_row")
                recs.append((kind, val, cnt, syn))
        samples = 0
        violations = 0
        for kind, val, cnt, syn in recs:
            if kind not in ("email", "ip", "token"):
                return u.inv(tid, "bad_kind")
            samples += cnt
            good = syn
            if kind == "email":
                chunks = val.split("@")
                val_ok = len(chunks) == 2 and len(chunks[0]) > 0
                domain = chunks[1].lower() if len(chunks) == 2 else ""
                if not (domain in ("example.com", "example.net", "example.org", "test", "invalid", "localhost") or domain.endswith(".example.com") or domain.endswith(".example.net") or domain.endswith(".example.org") or domain.endswith(".test") or domain.endswith(".invalid") or domain.endswith(".localhost")):
                    val_ok = False
            elif kind == "ip":
                segs = val.split(".")
                val_ok = len(segs) == 4
                octs = []
                if val_ok:
                    for seg in segs:
                        if len(seg) < 1 or len(seg) > 3 or (len(seg) > 1 and seg[0] == "0") or any(ch not in "0123456789" for ch in seg):
                            val_ok = False
                            break
                        n = int(seg)
                        if n < 0 or n > 255:
                            val_ok = False
                            break
                        octs.append(n)
                if val_ok:
                    x, y, z, _ = octs
                    val_ok = (x == 192 and y == 0 and z == 2) or (x == 198 and y == 51 and z == 100) or (x == 203 and y == 0 and z == 113)
            else:
                val_ok = val.startswith("test_") or val.startswith("fake_") or val.startswith("dummy_") or val.startswith("example_")
            if not (good and val_ok):
                violations += 1
        return {"task_id": tid, "status": "valid", "rows": len(recs), "samples": samples, "violations": violations, "all_safe": violations == 0}

    def check_order(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        need = [k for k in ("failing", "target", "prefixes") if k not in d or d.get(k) is None]
        if need:
            return u.need(tid, need)
        failv = d.get("failing")
        if not isinstance(failv, list) or len(failv) < 1 or len(failv) > 100:
            return u.inv(tid, "bad_field")
        failures = []
        for item in failv:
            s = u.str_id(item, 80)
            if s is None:
                return u.inv(tid, "bad_field")
            failures.append(s)
        target = u.str_id(d.get("target"), 80)
        if target is None:
            return u.inv(tid, "bad_field")
        if target not in failures:
            return u.inv(tid, "target_not_failed")
        pref = d.get("prefixes")
        if not isinstance(pref, list) or len(pref) < 1 or len(pref) > 50:
            return u.inv(tid, "bad_field")
        pred_sets = []
        for p in pref:
            s = u.str_id(p, 500)
            if s is None or len(s) < 1:
                return u.inv(tid, "bad_prefix")
            current = set()
            for t in s.split(">"):
                q = u.str_id(t, 80)
                if q is None:
                    return u.inv(tid, "bad_prefix")
                if q != target:
                    current.add(q)
            pred_sets.append(current)
        common = set(pred_sets[0])
        for s in pred_sets[1:]:
            common &= s
        cnt = len(common)
        return {"task_id": tid, "status": "valid", "run_count": len(pref), "common_predecessors": cnt, "unique_polluter": cnt == 1, "state_pollution": cnt > 0}

    CHECK_FNS = {
        "sw-qa-synthetic-tenant-isolation-tests": check_tenant,
        "sw-qa-tarball-reproducibility-diff": check_tar,
        "sw-qa-telemetry-sdk-compat-check": check_tel,
        "sw-qa-test-fixture-pii-audit": check_pii,
        "sw-qa-test-order-pollution-check": check_order,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_webhook(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        required = ("events",)
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        events = d["events"]
        if not isinstance(events, list) or len(events) == 0:
            return u.inv(tid, "bad_input")
        vals = []
        for item in events:
            if not isinstance(item, str):
                return u.inv(tid, "bad_input")
            val = item.strip()
            if not val or len(val) > 80:
                return u.inv(tid, "bad_input")
            vals.append(val)
        final_state = sorted(set(vals))
        reversed_state = sorted(set(vals[::-1]))
        duplicated_state = sorted(set(vals + vals))
        return {
            "task_id": tid,
            "status": "valid",
            "final_state": final_state,
            "unique_count": len(final_state),
            "event_count": len(vals),
            "converged": final_state == reversed_state == duplicated_state,
        }

    def fn_check_archive(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        required = ("entries",)
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        entries = d["entries"]
        if not isinstance(entries, list) or len(entries) == 0:
            return u.inv(tid, "bad_input")
        bad = (".env", ".git", "test", "fixture", "-----begin", ".pem", "secret", "id_rsa")
        found = []
        for item in entries:
            if not isinstance(item, str):
                return u.inv(tid, "bad_input")
            path = item.strip()
            if not path or len(path) > 200:
                return u.inv(tid, "bad_input")
            lowered = path.lower()
            if any(token in lowered for token in bad):
                found.append(path)
        found = sorted(set(found))
        return {
            "task_id": tid,
            "status": "valid",
            "hits": found,
            "hit_count": len(found),
            "clean": len(found) == 0,
        }

    def fn_check_drain(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = (
            "termination_grace_period_seconds",
            "prestop_sleep_seconds",
            "max_inflight_timeout_seconds",
            "lb_deregister_seconds",
        )
        missing = [k for k in fields if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        parsed = {}
        for k in fields:
            v = u.int_in(d[k], 0, 86400)
            if v is None:
                return u.inv(tid, "bad_input")
            parsed[k] = v
        total_need = (
            parsed["prestop_sleep_seconds"]
            + parsed["max_inflight_timeout_seconds"]
            + parsed["lb_deregister_seconds"]
        )
        grace = parsed["termination_grace_period_seconds"]
        return {
            "task_id": tid,
            "status": "valid",
            "ok": grace > total_need,
            "margin": grace - total_need,
            "required_seconds": total_need,
        }

    def fn_check_shard(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        required = ("n_runners", "durations")
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        runners = u.int_in(d["n_runners"], 1, 256)
        if runners is None:
            return u.inv(tid, "bad_input")
        durations = d["durations"]
        if not isinstance(durations, list) or len(durations) == 0:
            return u.inv(tid, "bad_input")
        clean = []
        for item in durations:
            v = u.int_in(item, 0, 1000000000)
            if v is None:
                return u.inv(tid, "bad_input")
            clean.append(v)
        indices = sorted(range(len(clean)), key=lambda i: (-clean[i], i))
        sums = [0] * runners
        placement = [0] * len(clean)
        for idx in indices:
            target = min(range(runners), key=lambda j: (sums[j], j))
            sums[target] += clean[idx]
            placement[idx] = target
        total = sum(clean)
        bijection = len(placement) == len(clean) and all(0 <= p < runners for p in placement)
        return {
            "task_id": tid,
            "status": "valid",
            "assignment": placement,
            "shard_sums": sums,
            "makespan": max(sums),
            "total": total,
            "bijection": bijection,
            "sum_matches": sum(sums) == total,
        }

    def fn_check_vpat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        required = ("findings",)
        missing = [k for k in required if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        findings = d["findings"]
        if not isinstance(findings, list) or len(findings) == 0:
            return u.inv(tid, "bad_input")
        allowed = (
            "1.1.1", "1.2.1", "1.2.2", "1.2.3", "1.2.4", "1.2.5", "1.3.1", "1.3.2",
            "1.3.3", "1.3.4", "1.3.5", "1.4.1", "1.4.3", "1.4.4", "1.4.5", "1.4.10",
            "1.4.11", "1.4.12", "1.4.13", "2.1.1", "2.1.2", "2.1.4", "2.2.1", "2.2.2",
            "2.3.1", "2.4.1", "2.4.2", "2.4.3", "2.4.4", "2.4.5", "2.4.6", "2.4.7",
            "2.4.11", "2.4.12", "2.5.1", "2.5.2", "2.5.3", "2.5.4", "2.5.7", "2.5.8",
            "3.1.1", "3.1.2", "3.2.1", "3.2.2", "3.2.3", "3.2.4", "3.2.6", "3.3.1",
            "3.3.2", "3.3.3", "3.3.4", "3.3.7", "3.3.8", "4.1.2", "4.1.3",
        )
        rank = {"pass": 1, "partial": 2, "fail": 3}
        worst = {}
        for item in findings:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_input")
            criterion = item.get("criterion")
            status = item.get("status")
            if not isinstance(criterion, str) or not isinstance(status, str):
                return u.inv(tid, "bad_input")
            criterion = criterion.strip()
            status = status.strip()
            if criterion not in allowed or status not in rank:
                return u.inv(tid, "bad_input")
            if worst.get(criterion, 0) < rank[status]:
                worst[criterion] = rank[status]
        labels = {1: "Supports", 2: "Partial", 3: "Not"}
        entries = [{"criterion": c, "verdict": labels[worst[c]]} for c in sorted(worst)]
        counts = {"Supports": 0, "Partial": 0, "Not": 0}
        for entry in entries:
            counts[entry["verdict"]] += 1
        return {
            "task_id": tid,
            "status": "valid",
            "entries": entries,
            "counts": counts,
            "total": len(entries),
        }

    CHECK_FNS = {
        "sw-qa-webhook-replay-order-suite": fn_check_webhook,
        "sw-qa-wheel-crate-tar-file-audit": fn_check_archive,
        "sw-qa-zero-downtime-drain-check": fn_check_drain,
        "test-shard-balance-plan": fn_check_shard,
        "vpat-wcag-evidence-table": fn_check_vpat,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(raw_input.strip())
    except Exception:
        return None, None
    if type(doc) is not dict or len(doc) != 1:
        return None, None
    rk = next(iter(doc))
    tid = KEY_TO_TASK.get(rk)
    if tid is None:
        return None, None
    payload = doc[rk]
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))

def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: output must be a single valid JSON object."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: output must be a single valid JSON object."]
    if type(out) is not dict:
        return ["FIX: output must be a single valid JSON object."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "handler" in out and "input" in out:
            return ["FIX: renderer rejected envelope. Set handler to the exact top-level key in the user JSON and copy the user input object unchanged into input."]
        return ["FIX: task_id is missing or unsupported."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: input payload is not a valid single-route object."]
    if tid != det_tid:
        return ["FIX: handler does not match input route key."]
    if not _eq(out, exp):
        return ["FIX: rendered output disagrees with deterministic verification."]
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
