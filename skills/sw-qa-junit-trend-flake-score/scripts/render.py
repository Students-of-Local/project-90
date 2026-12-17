#!/usr/bin/env python3
"""Deterministic renderer for sw-qa-junit-trend-flake-score."""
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
    def fn_render_flake(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed = {"window_days", "tests"}
        for k in d:
            if k not in allowed:
                return u.inv(tid, "unknown_field")
        for f in ("window_days", "tests"):
            if f not in d or d[f] is None:
                return u.need(tid, [f])
        wd = u.int_in(d.get("window_days"), 1, 60)
        if wd is None:
            return u.inv(tid, "bad_window_days")
        tests = d.get("tests")
        if not isinstance(tests, list) or len(tests) < 1 or len(tests) > 50:
            return u.inv(tid, "bad_tests")
        seen = set()
        rows = []
        for t in tests:
            if not isinstance(t, dict):
                return u.inv(tid, "bad_test")
            for k in t:
                if k not in {"id", "pass", "fail", "flip", "min", "age"}:
                    return u.inv(tid, "bad_test")
            for f in ("id", "pass", "fail", "flip", "min"):
                if f not in t or t[f] is None:
                    return u.inv(tid, "bad_test")
            nm = u.str_id(t.get("id"))
            if nm is None:
                return u.inv(tid, "bad_test")
            if nm in seen:
                return u.inv(tid, "dup_id")
            seen.add(nm)
            ps = u.int_in(t.get("pass"), 0, 1000000)
            fl = u.int_in(t.get("fail"), 0, 1000000)
            fx = u.int_in(t.get("flip"), 0, 1000000)
            mn = u.int_in(t.get("min"), 0, 1000000)
            if ps is None or fl is None or fx is None or mn is None:
                return u.inv(tid, "bad_test")
            age = 0
            if "age" in t and t["age"] is not None:
                age = u.int_in(t.get("age"), 0, wd)
                if age is None:
                    return u.inv(tid, "bad_age")
            if ps + fl <= 0:
                return u.inv(tid, "no_runs")
            rate = u.div_he(fx * 1000, ps + fl)
            wasted = mn * fl
            score = u.div_he((rate + wasted * 10) * (wd - age + 1), wd + 1)
            rows.append((score, fx, nm, wasted))
        rows.sort(key=lambda x: (-x[0], -x[1], x[2]))
        ranking = [{"id": x[2], "score": x[0], "flips": x[1], "wasted": x[3]} for x in rows]
        return {
            "task_id": tid, "status": "valid", "window_days": wd,
            "count": len(rows), "total_flips": sum(x[1] for x in rows),
            "wasted_min": sum(x[3] for x in rows),
            "total_score": sum(x[0] for x in rows), "ranking": ranking,
        }

    def fn_render_lat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if any(k not in {"workers", "buckets", "buckets_csv"} for k in d):
            return u.inv(tid, "unknown_field")
        if "workers" not in d or d["workers"] is None:
            return u.need(tid, ["workers"])
        workers = u.int_in(d.get("workers"), 1, 1000)
        if workers is None:
            return u.inv(tid, "bad_workers")
        has_j = "buckets" in d and d["buckets"] is not None
        has_c = "buckets_csv" in d and d["buckets_csv"] is not None
        if not has_j and not has_c:
            return u.need(tid, ["buckets"])
        if has_j and has_c:
            return u.inv(tid, "both_sources")
        buckets = []
        if has_c:
            raw = d.get("buckets_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            rows = u.parse_csv(raw, ("le", "count"), 50)
            if not isinstance(rows, (list, tuple)) or len(rows) == 0:
                return u.inv(tid, "bad_csv")
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) != 2:
                    return u.inv(tid, "bad_csv")
                le = u.csv_int(row[0], 1, 3600000)
                ct = u.csv_int(row[1], 0, 100000000)
                if le is None or ct is None:
                    return u.inv(tid, "bad_csv")
                buckets.append((le, ct))
        else:
            js = d.get("buckets")
            if not isinstance(js, list) or len(js) < 1 or len(js) > 50:
                return u.inv(tid, "bad_buckets")
            for b in js:
                if not isinstance(b, dict) or len(b) != 2 or "le" not in b or "count" not in b:
                    return u.inv(tid, "bad_buckets")
                le = u.int_in(b.get("le"), 1, 3600000)
                ct = u.int_in(b.get("count"), 0, 100000000)
                if le is None or ct is None:
                    return u.inv(tid, "bad_buckets")
                buckets.append((le, ct))
        prev = 0
        total = 0
        checksum = 0
        for le, ct in buckets:
            if le <= prev:
                return u.inv(tid, "bad_order")
            prev = le
            total += ct
            checksum += le * ct
        if total <= 0:
            return u.inv(tid, "empty_total")

        def pick(p):
            rank = (total * p + 999) // 1000
            cum = 0
            for le, ct in buckets:
                cum += ct
                if cum >= rank:
                    return le
            return prev

        return {
            "task_id": tid, "status": "valid", "workers": workers,
            "bucket_count": len(buckets), "total": total, "checksum": checksum,
            "p50": pick(500), "p90": pick(900), "p99": pick(990), "p999": pick(999),
        }

    def fn_render_ramp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if any(k not in {"rps", "think", "lat", "stages"} for k in d):
            return u.inv(tid, "unknown_field")
        for f in ("rps", "think", "lat", "stages"):
            if f not in d or d[f] is None:
                return u.need(tid, [f])
        rps = u.int_in(d.get("rps"), 1, 10000000)
        if rps is None:
            return u.inv(tid, "bad_rps")
        think = u.int_in(d.get("think"), 0, 600000)
        if think is None:
            return u.inv(tid, "bad_think")
        lat = u.int_in(d.get("lat"), 1, 600000)
        if lat is None:
            return u.inv(tid, "bad_lat")
        stages = d.get("stages")
        if not isinstance(stages, list) or len(stages) < 1 or len(stages) > 20:
            return u.inv(tid, "bad_stages")
        parsed = []
        for st in stages:
            if not isinstance(st, dict) or len(st) != 2 or "s" not in st or "v" not in st:
                return u.inv(tid, "bad_stage")
            sec = u.int_in(st.get("s"), 1, 86400)
            vus = u.int_in(st.get("v"), 1, 100000)
            if sec is None or vus is None:
                return u.inv(tid, "bad_stage")
            parsed.append((sec, vus))
        cycle = lat + think
        total_s = sum(x[0] for x in parsed)
        peak = max(x[1] for x in parsed)
        required = (rps * cycle + 999) // 1000
        capacity = (peak * 1000) // cycle
        requests = sum((x[0] * x[1] * 1000) // cycle for x in parsed)
        return {
            "task_id": tid, "status": "valid", "total_s": total_s, "peak_vus": peak,
            "required_vus": required, "capacity_rps": capacity, "requests": requests,
            "meets_sla": peak >= required, "vu_deficit": max(0, required - peak),
        }

    def fn_render_mutant(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if any(k != "mutants" for k in d):
            return u.inv(tid, "unknown_field")
        if "mutants" not in d or d["mutants"] is None:
            return u.need(tid, ["mutants"])
        muts = d.get("mutants")
        if not isinstance(muts, list) or len(muts) < 1 or len(muts) > 50:
            return u.inv(tid, "bad_mutants")
        kinds = ("arith", "boundary", "auth", "log", "debug")
        seen = set()
        kept = []
        for m in muts:
            if not isinstance(m, dict):
                return u.inv(tid, "bad_mutant")
            for k in m:
                if k not in {"i", "f", "l", "k", "s", "r"}:
                    return u.inv(tid, "bad_mutant")
            for f in ("i", "f", "l", "k", "s", "r"):
                if f not in m or m[f] is None:
                    return u.inv(tid, "bad_mutant")
            mid = u.str_id(m.get("i"))
            fname = u.str_id(m.get("f"))
            line = u.int_in(m.get("l"), 1, 1000000)
            kind = m.get("k")
            status = m.get("s")
            risk = u.int_in(m.get("r"), 1, 10)
            if mid is None or fname is None or line is None or risk is None:
                return u.inv(tid, "bad_mutant")
            if not isinstance(kind, str) or kind not in kinds:
                return u.inv(tid, "bad_kind")
            if not isinstance(status, str) or status not in ("surv", "kill"):
                return u.inv(tid, "bad_status")
            if mid in seen:
                return u.inv(tid, "dup_id")
            seen.add(mid)
            if status == "surv" and kind in ("arith", "boundary", "auth"):
                kept.append((mid, fname, line, kind, risk))
        franks = {}
        for mid, fname, line, kind, risk in kept:
            franks[fname] = franks.get(fname, 0) + risk
        files = sorted(((v, k) for k, v in franks.items()), key=lambda x: (-x[0], x[1]))
        queue = sorted(kept, key=lambda x: (-franks[x[1]], -x[4], x[1], x[2], x[0]))
        return {
            "task_id": tid, "status": "valid", "total": len(muts),
            "kept": len(kept), "filtered": len(muts) - len(kept),
            "risk_sum": sum(x[4] for x in kept),
            "files": [{"f": k, "r": v} for v, k in files],
            "queue": [{"i": x[0], "f": x[1], "l": x[2], "k": x[3], "r": x[4], "fr": franks[x[1]]} for x in queue],
        }

    def fn_render_openapi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if any(k not in {"op", "method", "fields"} for k in d):
            return u.inv(tid, "unknown_field")
        for f in ("op", "method", "fields"):
            if f not in d or d[f] is None:
                return u.need(tid, [f])
        op = u.str_id(d.get("op"))
        if op is None:
            return u.inv(tid, "bad_op")
        method = d.get("method")
        if not isinstance(method, str) or method not in ("get", "post", "put", "patch", "delete"):
            return u.inv(tid, "bad_method")
        flds = d.get("fields")
        if not isinstance(flds, list) or len(flds) < 1 or len(flds) > 20:
            return u.inv(tid, "bad_fields")
        seen = set()
        specs = []
        for fd in flds:
            if not isinstance(fd, dict):
                return u.inv(tid, "bad_field")
            for k in fd:
                if k not in {"n", "t", "r", "lo", "hi", "enum"}:
                    return u.inv(tid, "bad_field")
            for f in ("n", "t", "r"):
                if f not in fd or fd[f] is None:
                    return u.inv(tid, "bad_field")
            nm = u.str_id(fd.get("n"))
            if nm is None:
                return u.inv(tid, "bad_field")
            if nm in seen:
                return u.inv(tid, "dup_field")
            seen.add(nm)
            tp = fd.get("t")
            if not isinstance(tp, str) or tp not in ("string", "integer", "boolean"):
                return u.inv(tid, "bad_type")
            req = fd.get("r")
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
            en = None
            if "enum" in fd and fd["enum"] is not None:
                raw_en = fd["enum"]
                if not isinstance(raw_en, list) or len(raw_en) < 1 or len(raw_en) > 20 or tp != "string":
                    return u.inv(tid, "bad_enum")
                en = []
                for x in raw_en:
                    sx = u.str_id(x)
                    if sx is None:
                        return u.inv(tid, "bad_enum")
                    en.append(sx)
            specs.append((nm, tp, req, lo, hi, en))
        by_kind = {"unauthenticated": 1, "missing_required": 0, "invalid_type": 0, "out_of_range": 0, "invalid_enum": 0}
        cases = [{"kind": "unauthenticated", "field": "*", "expected": 401}]
        for nm, tp, req, lo, hi, en in specs:
            if req:
                cases.append({"kind": "missing_required", "field": nm, "expected": 400})
                by_kind["missing_required"] += 1
            cases.append({"kind": "invalid_type", "field": nm, "expected": 422})
            by_kind["invalid_type"] += 1
            if tp == "integer" and (lo is not None or hi is not None):
                val = lo - 1 if lo is not None else hi + 1
                cases.append({"kind": "out_of_range", "field": nm, "expected": 422, "value": val})
                by_kind["out_of_range"] += 1
            if en is not None:
                cases.append({"kind": "invalid_enum", "field": nm, "expected": 422})
                by_kind["invalid_enum"] += 1
        covered = sum(1 for k in by_kind if by_kind[k] > 0)
        return {
            "task_id": tid, "status": "valid", "op": op, "method": method,
            "total": len(cases), "covered": covered, "coverage_pct": covered * 20,
            "by_kind": by_kind, "cases": cases,
        }

    RENDER_FNS = {
        "sw-qa-junit-trend-flake-score": fn_render_flake,
        "sw-qa-latency-histogram-merge": fn_render_lat,
        "sw-qa-load-ramp-profile-math": fn_render_ramp,
        "sw-qa-mutant-survivor-triage": fn_render_mutant,
        "sw-qa-openapi-negative-matrix": fn_render_openapi,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_quarantine(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("today", "sla_days", "entries") if k not in d]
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

    def fn_render_nplus1(tid, d, u):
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

    def fn_render_race(tid, d, u):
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

    def fn_render_soak(tid, d, u):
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

    def fn_render_artifacts(tid, d, u):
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

    RENDER_FNS = {
        "sw-qa-quarantine-sla-audit": fn_render_quarantine,
        "sw-qa-query-count-nplus1-gate": fn_render_nplus1,
        "sw-qa-race-interleave-test-plan": fn_render_race,
        "sw-qa-rc-soak-crashfree-calc": fn_render_soak,
        "sw-qa-release-checklist-artifact-tie": fn_render_artifacts,
    }

    SHA_A = "a" * 64

    SHA_B = "b" * 64
    return RENDER_FNS


def _init_b2():
    def render_tenant(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("routes", "token_tenant", "resource_tenant", "statuses") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        routes = d.get("routes")
        if not isinstance(routes, list) or len(routes) < 1 or len(routes) > 100:
            return u.inv(tid, "bad_routes")
        rs = []
        for r in routes:
            s = u.str_id(r, 80)
            if s is None:
                return u.inv(tid, "bad_routes")
            rs.append(s)
        if len(set(rs)) != len(rs):
            return u.inv(tid, "dup_route")
        ta = u.str_id(d.get("token_tenant"), 40)
        tb = u.str_id(d.get("resource_tenant"), 40)
        if ta is None or tb is None:
            return u.inv(tid, "bad_tenant")
        if ta == tb:
            return u.inv(tid, "same_tenant")
        st = d.get("statuses")
        if not isinstance(st, list) or len(st) != len(rs):
            return u.inv(tid, "bad_status")
        for x in st:
            v = u.int_in(x, 100, 599)
            if v is None or (v != 403 and v != 404):
                return u.inv(tid, "bad_status")
        return {"task_id": tid, "status": "valid", "route_count": len(rs), "pair_count": len(rs), "all_denied": True, "matrix_complete": True}

    def render_tar(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("build_a", "build_b") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        def pb(x):
            if not isinstance(x, list) or len(x) < 1 or len(x) > 100:
                return None
            m = {}
            for it in x:
                if not isinstance(it, dict):
                    return None
                p = u.str_id(it.get("path"), 80)
                mo = u.int_in(it.get("mode"), 0, 65535)
                mt = u.int_in(it.get("mtime"), 0, 9999999999)
                sh = u.str_id(it.get("sha256"), 64)
                if p is None or mo is None or mt is None or sh is None:
                    return None
                if len(sh) < 8 or any(c not in "0123456789abcdefABCDEF" for c in sh) or p in m:
                    return None
                m[p] = (mo, mt, sh)
            return m
        ma = pb(d.get("build_a"))
        mb = pb(d.get("build_b"))
        if ma is None or mb is None:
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
        pa = list(ma.keys())
        pb_ = list(mb.keys())
        bij = len(pa) == len(pb_) and set(pa) == set(pb_)
        ordx = pa == pb_
        sha_m = 0
        mt_m = 0
        mode_m = 0
        leak = False
        for p in set(pa) | set(pb_):
            if p.startswith("/") or "/build/" in p or "/tmp/" in p:
                leak = True
            if p not in ma or p not in mb:
                sha_m += 1
                continue
            if ma[p][0] != mb[p][0]:
                mode_m += 1
            if ma[p][2] != mb[p][2]:
                sha_m += 1
            if ma[p][1] != mb[p][1]:
                mt_m += 1
        gm = ga == gb
        det = bij and ordx and sha_m == 0 and mt_m == 0 and mode_m == 0 and gm and not leak
        return {"task_id": tid, "status": "valid", "entries_a": len(ma), "entries_b": len(mb), "path_bijection": bij, "order_matches": ordx, "sha_mismatches": sha_m, "mtime_mismatches": mt_m, "gzip_headers_match": gm, "build_path_leak": leak, "deterministic": det}

    def render_tel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        flds = ("emitted_events", "expected_events", "emitted_props", "required_props", "enum_set", "allowed_enum", "emitted_types", "expected_types")
        miss = [k for k in flds if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        vals = {}
        for k in flds:
            a = d.get(k)
            if not isinstance(a, list) or len(a) > 100:
                return u.inv(tid, "bad_field")
            b = []
            for x in a:
                s = u.str_id(x, 80)
                if s is None:
                    return u.inv(tid, "bad_field")
                b.append(s)
            vals[k] = b
        ee = vals["emitted_events"]
        xe = vals["expected_events"]
        ep = vals["emitted_props"]
        rp = vals["required_props"]
        en = vals["enum_set"]
        al = vals["allowed_enum"]
        et = vals["emitted_types"]
        xt = vals["expected_types"]
        ev_ok = len(ee) == len(set(ee)) and len(xe) == len(set(xe)) and set(ee) == set(xe)
        rp_ok = set(rp).issubset(set(ep))
        en_ok = set(en).issubset(set(al))
        ty_ok = len(et) == len(set(et)) and len(xt) == len(set(xt)) and set(et) == set(xt)
        comp = ev_ok and rp_ok and en_ok and ty_ok
        return {"task_id": tid, "status": "valid", "events_bijection": ev_ok, "required_props_ok": rp_ok, "enums_subset": en_ok, "types_match": ty_ok, "compatible": comp}

    def render_pii(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        has_j = "fixtures" in d and d.get("fixtures") is not None
        has_c = "fixtures_csv" in d and d.get("fixtures_csv") is not None
        if not has_j and not has_c:
            return u.need(tid, ["fixtures"])
        if has_j and has_c:
            return u.inv(tid, "both_modes")
        rows = []
        if has_c:
            raw = d.get("fixtures_csv")
            if not isinstance(raw, str) or len(raw) < 1 or len(raw) > 4000:
                return u.inv(tid, "bad_csv")
            got = u.parse_csv(raw, ("kind", "value", "count", "synthetic"), 50)
            if not isinstance(got, list) or len(got) < 1 or len(got) > 50:
                return u.inv(tid, "bad_csv")
            for row in got:
                if not isinstance(row, (list, tuple)) or len(row) != 4 or not all(isinstance(c, str) for c in row):
                    return u.inv(tid, "bad_row")
                kd = u.str_id(row[0], 20)
                vl = u.str_id(row[1], 120)
                ct = u.csv_int(row[2], 0, 100000)
                sy = u.csv_bool(row[3])
                if kd is None or vl is None or ct is None or sy is None:
                    return u.inv(tid, "bad_row")
                rows.append((kd, vl, ct, sy))
        else:
            fx = d.get("fixtures")
            if not isinstance(fx, list) or len(fx) < 1 or len(fx) > 50:
                return u.inv(tid, "bad_rows")
            for it in fx:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_row")
                kd = u.str_id(it.get("kind"), 20)
                vl = u.str_id(it.get("value"), 120)
                ct = u.int_in(it.get("count"), 0, 100000)
                sy = it.get("synthetic")
                if kd is None or vl is None or ct is None or not isinstance(sy, bool):
                    return u.inv(tid, "bad_row")
                rows.append((kd, vl, ct, sy))
        total = 0
        bad = 0
        for kd, vl, ct, sy in rows:
            if kd not in ("email", "ip", "token"):
                return u.inv(tid, "bad_kind")
            total += ct
            ok = sy
            if kd == "email":
                parts = vl.split("@")
                okv = len(parts) == 2 and len(parts[0]) > 0
                dm = parts[1].lower() if len(parts) == 2 else ""
                if not (dm in ("example.com", "example.net", "example.org", "test", "invalid", "localhost") or dm.endswith(".example.com") or dm.endswith(".example.net") or dm.endswith(".example.org") or dm.endswith(".test") or dm.endswith(".invalid") or dm.endswith(".localhost")):
                    okv = False
            elif kd == "ip":
                ps = vl.split(".")
                okv = len(ps) == 4
                nums = []
                if okv:
                    for p in ps:
                        if len(p) < 1 or len(p) > 3 or (len(p) > 1 and p[0] == "0") or any(ch not in "0123456789" for ch in p):
                            okv = False
                            break
                        n = int(p)
                        if n < 0 or n > 255:
                            okv = False
                            break
                        nums.append(n)
                if okv:
                    a, b, c, _ = nums
                    okv = (a == 192 and b == 0 and c == 2) or (a == 198 and b == 51 and c == 100) or (a == 203 and b == 0 and c == 113)
            else:
                okv = vl.startswith("test_") or vl.startswith("fake_") or vl.startswith("dummy_") or vl.startswith("example_")
            if not (ok and okv):
                bad += 1
        return {"task_id": tid, "status": "valid", "rows": len(rows), "samples": total, "violations": bad, "all_safe": bad == 0}

    def render_order(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        miss = [k for k in ("failing", "target", "prefixes") if k not in d or d.get(k) is None]
        if miss:
            return u.need(tid, miss)
        fl = d.get("failing")
        if not isinstance(fl, list) or len(fl) < 1 or len(fl) > 100:
            return u.inv(tid, "bad_field")
        fs = []
        for x in fl:
            s = u.str_id(x, 80)
            if s is None:
                return u.inv(tid, "bad_field")
            fs.append(s)
        tg = u.str_id(d.get("target"), 80)
        if tg is None:
            return u.inv(tid, "bad_field")
        if tg not in fs:
            return u.inv(tid, "target_not_failed")
        pfx = d.get("prefixes")
        if not isinstance(pfx, list) or len(pfx) < 1 or len(pfx) > 50:
            return u.inv(tid, "bad_field")
        sets = []
        for p in pfx:
            s = u.str_id(p, 500)
            if s is None or len(s) < 1:
                return u.inv(tid, "bad_prefix")
            cur = set()
            for t in s.split(">"):
                q = u.str_id(t, 80)
                if q is None:
                    return u.inv(tid, "bad_prefix")
                if q != tg:
                    cur.add(q)
            sets.append(cur)
        common = set(sets[0])
        for s in sets[1:]:
            common &= s
        n = len(common)
        return {"task_id": tid, "status": "valid", "run_count": len(pfx), "common_predecessors": n, "unique_polluter": n == 1, "state_pollution": n > 0}

    RENDER_FNS = {
        "sw-qa-synthetic-tenant-isolation-tests": render_tenant,
        "sw-qa-tarball-reproducibility-diff": render_tar,
        "sw-qa-telemetry-sdk-compat-check": render_tel,
        "sw-qa-test-fixture-pii-audit": render_pii,
        "sw-qa-test-order-pollution-check": render_order,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_webhook(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("events",) if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        ev = d["events"]
        if not isinstance(ev, list) or not ev:
            return u.inv(tid, "bad_input")
        clean = []
        for x in ev:
            if not isinstance(x, str):
                return u.inv(tid, "bad_input")
            s = x.strip()
            if not s or len(s) > 80:
                return u.inv(tid, "bad_input")
            clean.append(s)
        fin = sorted(set(clean))
        rev = sorted(set(reversed(clean)))
        dup = sorted(set(clean + clean))
        return {
            "task_id": tid,
            "status": "valid",
            "final_state": fin,
            "unique_count": len(fin),
            "event_count": len(clean),
            "converged": fin == rev == dup,
        }

    def fn_render_archive(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("entries",) if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["entries"]
        if not isinstance(raw, list) or not raw:
            return u.inv(tid, "bad_input")
        pats = (".env", ".git", "test", "fixture", "-----begin", ".pem", "secret", "id_rsa")
        hits = []
        for x in raw:
            if not isinstance(x, str):
                return u.inv(tid, "bad_input")
            p = x.strip()
            if not p or len(p) > 200:
                return u.inv(tid, "bad_input")
            low = p.lower()
            if any(k in low for k in pats):
                hits.append(p)
        hits = sorted(set(hits))
        return {
            "task_id": tid,
            "status": "valid",
            "hits": hits,
            "hit_count": len(hits),
            "clean": len(hits) == 0,
        }

    def fn_render_drain(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = (
            "termination_grace_period_seconds",
            "prestop_sleep_seconds",
            "max_inflight_timeout_seconds",
            "lb_deregister_seconds",
        )
        miss = [k for k in keys if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vals = []
        for k in keys:
            v = u.int_in(d[k], 0, 86400)
            if v is None:
                return u.inv(tid, "bad_input")
            vals.append(v)
        grace, pre, inflight, lb = vals
        required_seconds = pre + inflight + lb
        return {
            "task_id": tid,
            "status": "valid",
            "ok": grace > required_seconds,
            "margin": grace - required_seconds,
            "required_seconds": required_seconds,
        }

    def fn_render_shard(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("n_runners", "durations") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        nr = u.int_in(d["n_runners"], 1, 256)
        if nr is None:
            return u.inv(tid, "bad_input")
        ds = d["durations"]
        if not isinstance(ds, list) or not ds:
            return u.inv(tid, "bad_input")
        durs = []
        for x in ds:
            v = u.int_in(x, 0, 1000000000)
            if v is None:
                return u.inv(tid, "bad_input")
            durs.append(v)
        order = sorted(range(len(durs)), key=lambda i: (-durs[i], i))
        loads = [0] * nr
        assign = [0] * len(durs)
        for i in order:
            r = min(range(nr), key=lambda j: (loads[j], j))
            loads[r] += durs[i]
            assign[i] = r
        total = sum(durs)
        bijection = len(assign) == len(durs) and all(0 <= a < nr for a in assign)
        return {
            "task_id": tid,
            "status": "valid",
            "assignment": assign,
            "shard_sums": loads,
            "makespan": max(loads),
            "total": total,
            "bijection": bijection,
            "sum_matches": sum(loads) == total,
        }

    def fn_render_vpat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("findings",) if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        findings = d["findings"]
        if not isinstance(findings, list) or not findings:
            return u.inv(tid, "bad_input")
        allow = (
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
        for f in findings:
            if not isinstance(f, dict):
                return u.inv(tid, "bad_input")
            c = f.get("criterion")
            s = f.get("status")
            if not isinstance(c, str) or not isinstance(s, str):
                return u.inv(tid, "bad_input")
            c = c.strip()
            s = s.strip()
            if c not in allow or s not in rank:
                return u.inv(tid, "bad_input")
            if worst.get(c, 0) < rank[s]:
                worst[c] = rank[s]
        verdict = {1: "Supports", 2: "Partial", 3: "Not"}
        entries = [{"criterion": c, "verdict": verdict[worst[c]]} for c in sorted(worst)]
        counts = {"Supports": 0, "Partial": 0, "Not": 0}
        for e in entries:
            counts[e["verdict"]] += 1
        return {
            "task_id": tid,
            "status": "valid",
            "entries": entries,
            "counts": counts,
            "total": len(entries),
        }

    RENDER_FNS = {
        "sw-qa-webhook-replay-order-suite": fn_render_webhook,
        "sw-qa-wheel-crate-tar-file-audit": fn_render_archive,
        "sw-qa-zero-downtime-drain-check": fn_render_drain,
        "test-shard-balance-plan": fn_render_shard,
        "vpat-wcag-evidence-table": fn_render_vpat,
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
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    payload = inp[rk]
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
