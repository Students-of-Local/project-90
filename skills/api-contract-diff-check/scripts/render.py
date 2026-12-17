#!/usr/bin/env python3
"""Deterministic renderer for api-contract-diff-check."""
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
  "api-contract-diff-check": "api-contract-diff-check",
  "boundary-test-vectors": "boundary-test-vectors",
  "browser-matrix-pairwise": "browser-matrix-pairwise",
  "bug-bash-triage-dedupe": "bug-bash-triage-dedupe",
  "feature-flag-stale-audit": "feature-flag-stale-audit",
  "sw-qa-benchmark-regression-gate": "sw-qa-benchmark-regression-gate",
  "sw-qa-bluegreen-cutover-verify": "sw-qa-bluegreen-cutover-verify",
  "sw-qa-branch-cov-error-gaps": "sw-qa-branch-cov-error-gaps",
  "sw-qa-bug-escape-taxonomy": "sw-qa-bug-escape-taxonomy",
  "sw-qa-bug-reproducer-minimal-spec": "sw-qa-bug-reproducer-minimal-spec",
  "sw-qa-duplicate-test-fingerprint": "sw-qa-duplicate-test-fingerprint",
  "sw-qa-e2e-critical-path-coverage": "sw-qa-e2e-critical-path-coverage",
  "sw-qa-env-matrix-compat-test-plan": "sw-qa-env-matrix-compat-test-plan",
  "sw-qa-eol-runtime-audit": "sw-qa-eol-runtime-audit",
  "sw-qa-error-budget-release-freeze": "sw-qa-error-budget-release-freeze",
  "sw-qa-graphql-persisted-compat": "sw-qa-graphql-persisted-compat",
  "sw-qa-hil-emulator-queue-plan": "sw-qa-hil-emulator-queue-plan",
  "sw-qa-hypothesis-proptest-gen": "sw-qa-hypothesis-proptest-gen",
  "sw-qa-idempotency-replay-suite": "sw-qa-idempotency-replay-suite",
  "sw-qa-junit-tap-ctrf-convert": "sw-qa-junit-tap-ctrf-convert"
}
REQ_FIELDS = {
  "api-contract-diff-check": [
    "consumer",
    "expectations",
    "provider"
  ],
  "boundary-test-vectors": [
    "name",
    "kind",
    "lo",
    "hi"
  ],
  "browser-matrix-pairwise": [
    "os",
    "browser",
    "viewport",
    "auth"
  ],
  "bug-bash-triage-dedupe": [
    "components",
    "reports"
  ],
  "feature-flag-stale-audit": [
    "as_of",
    "stale_days",
    "flags",
    "refs"
  ],
  "sw-qa-benchmark-regression-gate": [
    "base",
    "pr",
    "threshold_pct"
  ],
  "sw-qa-bluegreen-cutover-verify": [
    "blue_weight",
    "green_weight",
    "healthy_hosts",
    "total_hosts",
    "min_healthy_pct",
    "cache_hit_pct",
    "min_cache_pct",
    "db_pool_ready_pct",
    "min_db_pool_pct"
  ],
  "sw-qa-branch-cov-error-gaps": [
    "cov",
    "arms"
  ],
  "sw-qa-bug-escape-taxonomy": [
    "tickets"
  ],
  "sw-qa-bug-reproducer-minimal-spec": [
    "stack",
    "log",
    "expected",
    "actual"
  ],
  "sw-qa-duplicate-test-fingerprint": [
    "tests"
  ],
  "sw-qa-e2e-critical-path-coverage": [
    "journeys",
    "specs"
  ],
  "sw-qa-env-matrix-compat-test-plan": [
    "db",
    "cache",
    "runtime"
  ],
  "sw-qa-eol-runtime-audit": [
    "today",
    "pins",
    "table"
  ],
  "sw-qa-error-budget-release-freeze": [
    "target_bp",
    "total",
    "bad",
    "releases"
  ],
  "sw-qa-graphql-persisted-compat": [
    "sdl_fields",
    "persisted"
  ],
  "sw-qa-hil-emulator-queue-plan": [
    "runners",
    "suites"
  ],
  "sw-qa-hypothesis-proptest-gen": [
    "function_name",
    "params",
    "invariant",
    "language"
  ],
  "sw-qa-idempotency-replay-suite": [
    "method",
    "path",
    "replays",
    "expected_status"
  ],
  "sw-qa-junit-tap-ctrf-convert": [
    "format",
    "passed",
    "failed",
    "skipped",
    "pending"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "api-contract-diff-check": [
    "consumer",
    "expectations",
    "provider"
  ],
  "boundary-test-vectors": [
    "hi",
    "kind",
    "label",
    "lo",
    "name"
  ],
  "browser-matrix-pairwise": [
    "auth",
    "browser",
    "os",
    "viewport"
  ],
  "bug-bash-triage-dedupe": [
    "components",
    "reports"
  ],
  "feature-flag-stale-audit": [
    "as_of",
    "flags",
    "refs",
    "stale_days"
  ],
  "sw-qa-benchmark-regression-gate": [
    "base",
    "pr",
    "threshold_pct"
  ],
  "sw-qa-bluegreen-cutover-verify": [
    "blue_weight",
    "cache_hit_pct",
    "db_pool_ready_pct",
    "green_weight",
    "healthy_hosts",
    "min_cache_pct",
    "min_db_pool_pct",
    "min_healthy_pct",
    "total_hosts"
  ],
  "sw-qa-branch-cov-error-gaps": [
    "arms",
    "cov"
  ],
  "sw-qa-bug-escape-taxonomy": [
    "tickets"
  ],
  "sw-qa-bug-reproducer-minimal-spec": [
    "actual",
    "expected",
    "log",
    "stack"
  ],
  "sw-qa-duplicate-test-fingerprint": [
    "tests"
  ],
  "sw-qa-e2e-critical-path-coverage": [
    "journeys",
    "specs"
  ],
  "sw-qa-env-matrix-compat-test-plan": [
    "cache",
    "db",
    "runtime"
  ],
  "sw-qa-eol-runtime-audit": [
    "pins",
    "table",
    "today"
  ],
  "sw-qa-error-budget-release-freeze": [
    "bad",
    "releases",
    "target_bp",
    "total"
  ],
  "sw-qa-graphql-persisted-compat": [
    "persisted",
    "sdl_fields"
  ],
  "sw-qa-hil-emulator-queue-plan": [
    "runners",
    "suites"
  ],
  "sw-qa-hypothesis-proptest-gen": [
    "function_name",
    "invariant",
    "language",
    "params"
  ],
  "sw-qa-idempotency-replay-suite": [
    "expected_status",
    "method",
    "path",
    "replays"
  ],
  "sw-qa-junit-tap-ctrf-convert": [
    "failed",
    "format",
    "passed",
    "pending",
    "skipped"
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
    import datetime

    def render_api_contract(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("consumer", "expectations", "provider")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        allowed = {"consumer", "expectations", "provider"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        consumer = u.str_id(d["consumer"])
        if consumer is None:
            return u.inv(tid, "bad_input")

        def read_items(raw):
            if not isinstance(raw, list) or not raw or len(raw) > 50:
                return None
            res = {}
            for it in raw:
                if not isinstance(it, dict):
                    return None
                if set(it.keys()) != {"path", "status", "keys"}:
                    return None
                path = it["path"]
                if not isinstance(path, str) or not path.startswith("/") or len(path) > 80:
                    return None
                st = u.int_in(it["status"], 100, 599)
                if st is None:
                    return None
                ks_raw = it["keys"]
                if not isinstance(ks_raw, str) or len(ks_raw) > 200:
                    return None
                ks = []
                if ks_raw != "":
                    for part in ks_raw.split(","):
                        p = part.strip()
                        if p == "" or len(p) > 40:
                            return None
                        ks.append(p)
                res[path] = (st, ks)
            return res

        exps = read_items(d["expectations"])
        provs = read_items(d["provider"])
        if exps is None or provs is None:
            return u.inv(tid, "bad_input")
        breaking = set()
        for path in sorted(exps.keys()):
            st, ks = exps[path]
            if path not in provs:
                breaking.add("missing_path:" + path)
            else:
                pst, pks = provs[path]
                if st != pst:
                    breaking.add("status:" + path + ":" + str(st) + "!=" + str(pst))
                for k in ks:
                    if k not in pks:
                        breaking.add("removed_key:" + path + ":" + k)
        return {"task_id": tid, "status": "valid", "consumer": consumer, "breaking": sorted(breaking)}

    def render_boundary_vectors(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("name", "kind", "lo", "hi")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        allowed = {"name", "kind", "lo", "hi", "label"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        name = u.str_id(d["name"])
        if name is None:
            return u.inv(tid, "bad_input")
        if "label" in d and u.str_id(d["label"]) is None:
            return u.inv(tid, "bad_input")
        kind = d["kind"]
        if not isinstance(kind, str) or kind not in ("int", "text", "date"):
            return u.inv(tid, "bad_input")
        lo = d["lo"]
        hi = d["hi"]

        def is_int(x):
            return isinstance(x, int) and not isinstance(x, bool) and -10**9 <= x <= 10**9

        vectors = []
        if kind == "int":
            if not is_int(lo) or not is_int(hi) or lo > hi:
                return u.inv(tid, "bad_input")
            vectors = [
                {"input": lo - 1, "expected": False},
                {"input": lo, "expected": True},
                {"input": hi, "expected": True},
                {"input": hi + 1, "expected": False},
            ]
        elif kind == "text":
            if not is_int(lo) or not is_int(hi) or lo < 0 or hi > 64 or lo > hi:
                return u.inv(tid, "bad_input")
            tests = ["", "a" * lo, "a" * hi, "a" * (hi + 1), "é" * max(lo, 1), "😀" * max(lo, 1)]
            if lo > 0:
                tests.insert(1, "a" * (lo - 1))
            seen = set()
            for s in tests:
                if s in seen:
                    continue
                seen.add(s)
                vectors.append({"input": s, "expected": lo <= len(s) <= hi})
        else:
            if not isinstance(lo, str) or not isinstance(hi, str):
                return u.inv(tid, "bad_input")
            lo_d = u.parse_date(lo)
            hi_d = u.parse_date(hi)
            if lo_d is None or hi_d is None or lo_d > hi_d:
                return u.inv(tid, "bad_input")
            cls = type(lo_d)
            raw_vals = [
                cls.fromordinal(lo_d.toordinal() - 1).isoformat(),
                lo_d.isoformat(),
                hi_d.isoformat(),
                cls.fromordinal(hi_d.toordinal() + 1).isoformat(),
                "2024-02-29",
                "2023-02-29",
                "2024-03-10",
            ]
            seen = set()
            for s in raw_vals:
                if s in seen:
                    continue
                seen.add(s)
                dd = u.parse_date(s)
                vectors.append({"input": s, "expected": dd is not None and lo_d <= dd <= hi_d})
        return {"task_id": tid, "status": "valid", "name": name, "kind": kind, "vectors": vectors}

    def render_browser_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("os", "browser", "viewport", "auth")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        allowed = {"os", "browser", "viewport", "auth"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")

        def read_axis(raw):
            if not isinstance(raw, str) or raw == "" or len(raw) > 120:
                return None
            out = []
            seen = set()
            for part in raw.split(","):
                t = part.strip()
                if t == "" or len(t) > 20 or " " in t:
                    return None
                if t not in seen:
                    seen.add(t)
                    out.append(t)
            if not out or len(out) > 5:
                return None
            return out

        axes = []
        for k in req:
            ax = read_axis(d[k])
            if ax is None:
                return u.inv(tid, "bad_input")
            axes.append(ax)
        prod = 1
        for ax in axes:
            prod *= len(ax)
        if prod > 625:
            return u.inv(tid, "bad_input")
        import itertools
        uncovered = set()
        for i in range(4):
            for j in range(i + 1, 4):
                for a in axes[i]:
                    for b in axes[j]:
                        uncovered.add((i, a, j, b))
        total = len(uncovered)
        combos = list(itertools.product(axes[0], axes[1], axes[2], axes[3]))
        rows = []
        while uncovered:
            best = None
            best_cov = -1
            for combo in combos:
                cnt = 0
                for i in range(4):
                    for j in range(i + 1, 4):
                        if (i, combo[i], j, combo[j]) in uncovered:
                            cnt += 1
                if cnt > best_cov:
                    best_cov = cnt
                    best = combo
            if best is None or best_cov <= 0:
                break
            rows.append({"os": best[0], "browser": best[1], "viewport": best[2], "auth": best[3]})
            for i in range(4):
                for j in range(i + 1, 4):
                    uncovered.discard((i, best[i], j, best[j]))
        return {
            "task_id": tid,
            "status": "valid",
            "rows": rows,
            "covered": total - len(uncovered),
            "total_pairs": total,
        }

    def render_bug_triage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("components", "reports")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        allowed = {"components", "reports"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        comp_raw = d["components"]
        if not isinstance(comp_raw, str) or comp_raw == "" or len(comp_raw) > 200:
            return u.inv(tid, "bad_input")
        compset = set()
        for part in comp_raw.split(","):
            t = part.strip()
            if t == "" or u.str_id(t) is None:
                return u.inv(tid, "bad_input")
            compset.add(t)
        if not compset:
            return u.inv(tid, "bad_input")
        raw_reports = d["reports"]
        if not isinstance(raw_reports, list) or not raw_reports or len(raw_reports) > 50:
            return u.inv(tid, "bad_input")
        seen_ids = set()
        items = []
        for r in raw_reports:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_input")
            if set(r.keys()) != {"id", "title", "component", "severity", "reporter"}:
                return u.inv(tid, "bad_input")
            rid = u.str_id(r["id"])
            if rid is None or rid in seen_ids:
                return u.inv(tid, "bad_input")
            title = r["title"]
            if not isinstance(title, str) or title.strip() == "" or len(title) > 80:
                return u.inv(tid, "bad_input")
            comp = r["component"]
            if not isinstance(comp, str) or comp not in compset:
                return u.inv(tid, "bad_input")
            sev = r["severity"]
            if not isinstance(sev, str) or sev not in ("P0", "P1", "P2", "P3"):
                return u.inv(tid, "bad_input")
            reporter = u.str_id(r["reporter"])
            if reporter is None:
                return u.inv(tid, "bad_input")
            seen_ids.add(rid)
            items.append((rid, title, comp, sev, reporter))
        groups = {}
        for it in items:
            key = it[1].strip().lower()
            groups.setdefault(key, []).append(it)
        rank = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
        clusters = []
        for key in sorted(groups.keys()):
            g = groups[key]
            rep = sorted(g, key=lambda x: x[0])[0]
            sev = min((x[3] for x in g), key=lambda s: rank[s])
            clusters.append({
                "id": rep[0],
                "title": rep[1],
                "component": rep[2],
                "severity": sev,
                "bug_ids": sorted(x[0] for x in g),
                "reporters": sorted(set(x[4] for x in g)),
            })
        clusters.sort(key=lambda c: (rank[c["severity"]], c["id"]))
        return {"task_id": tid, "status": "valid", "clusters": clusters}

    def render_flag_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("as_of", "stale_days", "flags", "refs")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        allowed = {"as_of", "stale_days", "flags", "refs"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        as_of = u.parse_date(d["as_of"])
        if as_of is None:
            return u.inv(tid, "bad_input")
        days = u.int_in(d["stale_days"], 0, 3650)
        if days is None:
            return u.inv(tid, "bad_input")
        raw_flags = d["flags"]
        if not isinstance(raw_flags, list) or not raw_flags or len(raw_flags) > 50:
            return u.inv(tid, "bad_input")
        flag_map = {}
        for f in raw_flags:
            if not isinstance(f, dict):
                return u.inv(tid, "bad_input")
            if set(f.keys()) != {"id", "rollout", "updated"}:
                return u.inv(tid, "bad_input")
            fid = u.str_id(f["id"])
            if fid is None or fid in flag_map:
                return u.inv(tid, "bad_input")
            ro = u.int_in(f["rollout"], 0, 100)
            if ro is None:
                return u.inv(tid, "bad_input")
            up = u.parse_date(f["updated"])
            if up is None:
                return u.inv(tid, "bad_input")
            flag_map[fid] = (ro, up)
        raw_refs = d["refs"]
        if not isinstance(raw_refs, list) or len(raw_refs) > 50:
            return u.inv(tid, "bad_input")
        refs_by = {}
        for r in raw_refs:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_input")
            if set(r.keys()) != {"flag", "file", "line"}:
                return u.inv(tid, "bad_input")
            fid = u.str_id(r["flag"])
            if fid is None or fid not in flag_map:
                return u.inv(tid, "bad_input")
            fn = r["file"]
            if not isinstance(fn, str) or fn.strip() == "" or len(fn) > 120:
                return u.inv(tid, "bad_input")
            ln = u.int_in(r["line"], 1, 1000000)
            if ln is None:
                return u.inv(tid, "bad_input")
            refs_by.setdefault(fid, []).append((fn, ln))
        cleanup = []
        active = []
        for fid in sorted(flag_map.keys()):
            ro, up = flag_map[fid]
            age = (as_of - up).days
            if (ro == 0 or ro == 100) and age > days:
                act = "remove_100" if ro == 100 else "remove_0"
                cleanup.append({"id": fid, "rollout": ro, "age_days": age, "action": act})
            else:
                rr = sorted(refs_by.get(fid, []), key=lambda x: (x[0], x[1]))
                active.append({
                    "id": fid,
                    "rollout": ro,
                    "age_days": age,
                    "refs": [{"file": a, "line": b} for a, b in rr],
                })
        return {"task_id": tid, "status": "valid", "cleanup": cleanup, "active": active}

    RENDER_FNS = {
        "api-contract-diff-check": render_api_contract,
        "boundary-test-vectors": render_boundary_vectors,
        "browser-matrix-pairwise": render_browser_matrix,
        "bug-bash-triage-dedupe": render_bug_triage,
        "feature-flag-stale-audit": render_flag_audit,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_bench(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("base", "pr", "threshold_pct")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        th = u.int_in(d["threshold_pct"], 0, 100)
        if th is None:
            return u.inv(tid, "bad_threshold")
        def parse(rows):
            if not isinstance(rows, list) or not rows or len(rows) > 20:
                return None
            out = {}
            for row in rows:
                if not isinstance(row, dict) or len(row) != 2 or "id" not in row or "vals" not in row:
                    return None
                bid = u.str_id(row["id"], 40)
                if bid is None or bid in out:
                    return None
                vals = row["vals"]
                if not isinstance(vals, str) or not vals or len(vals) > 120:
                    return None
                arr = []
                for p in vals.split(","):
                    if not p or len(p) > 9 or not (p.isascii() and p.isdigit()):
                        return None
                    v = u.int_in(int(p), 1, 1000000000)
                    if v is None:
                        return None
                    arr.append(v)
                if not arr or len(arr) > 20:
                    return None
                out[bid] = arr
            return out
        base = parse(d["base"])
        pr = parse(d["pr"])
        if base is None or pr is None:
            return u.inv(tid, "bad_series")
        if sorted(base.keys()) != sorted(pr.keys()):
            return u.inv(tid, "bench_id_mismatch")
        def stats(vals):
            s = sorted(vals)
            n = len(s)
            if n % 2:
                med = s[n // 2]
            else:
                med = u.div_he(s[n // 2 - 1] + s[n // 2], 2)
            idx = (95 * n + 99) // 100 - 1
            if idx < 0:
                idx = 0
            if idx >= n:
                idx = n - 1
            return med, s[idx]
        res = []
        regs = []
        for bid in sorted(base):
            bm, bp = stats(base[bid])
            pm, pp = stats(pr[bid])
            md = u.div_he((pm - bm) * 100, bm)
            pd = u.div_he((pp - bp) * 100, bp)
            rg = md > th or pd > th
            if rg:
                regs.append(bid)
            res.append({"id": bid, "base_median": bm, "pr_median": pm, "base_p95": bp, "pr_p95": pp, "median_delta_pct": md, "p95_delta_pct": pd, "regression": rg})
        return {"task_id": tid, "status": "valid", "results": res, "regressions": regs}

    def fn_render_cutover(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("blue_weight", "green_weight", "healthy_hosts", "total_hosts", "min_healthy_pct", "cache_hit_pct", "min_cache_pct", "db_pool_ready_pct", "min_db_pool_pct")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        bw = u.int_in(d["blue_weight"], 0, 100)
        gw = u.int_in(d["green_weight"], 0, 100)
        hh = u.int_in(d["healthy_hosts"], 0, 100000)
        th = u.int_in(d["total_hosts"], 0, 100000)
        mh = u.int_in(d["min_healthy_pct"], 0, 100)
        ch = u.int_in(d["cache_hit_pct"], 0, 100)
        mc = u.int_in(d["min_cache_pct"], 0, 100)
        db = u.int_in(d["db_pool_ready_pct"], 0, 100)
        md = u.int_in(d["min_db_pool_pct"], 0, 100)
        if None in (bw, gw, hh, th, mh, ch, mc, db, md):
            return u.inv(tid, "bad_metric")
        if th == 0:
            return u.inv(tid, "bad_total_hosts")
        wok = bw + gw == 100
        hok = hh * 100 >= mh * th
        cok = ch >= mc
        dok = db >= md
        return {"task_id": tid, "status": "valid", "cutover_ok": wok and hok and cok and dok, "checks": {"weights": wok, "healthy": hok, "cache": cok, "db_pool": dok}}

    def fn_render_gaps(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("cov", "arms")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        cov = d["cov"]
        arms = d["arms"]
        if not isinstance(cov, list) or not cov or len(cov) > 50:
            return u.inv(tid, "bad_cov")
        if not isinstance(arms, list) or not arms or len(arms) > 50:
            return u.inv(tid, "bad_arms")
        cmap = {}
        for row in cov:
            if not isinstance(row, dict) or len(row) != 3 or "f" not in row or "l" not in row or "m" not in row:
                return u.inv(tid, "bad_cov")
            f = u.str_id(row["f"], 80)
            l = u.int_in(row["l"], 1, 1000000)
            m = u.int_in(row["m"], 0, 100000)
            if f is None or l is None or m is None:
                return u.inv(tid, "bad_cov")
            key = (f, l)
            if key in cmap:
                return u.inv(tid, "dup_cov")
            cmap[key] = m
        gaps = []
        seen = {}
        for row in arms:
            if not isinstance(row, dict) or len(row) != 3 or "f" not in row or "l" not in row or "k" not in row:
                return u.inv(tid, "bad_arms")
            f = u.str_id(row["f"], 80)
            l = u.int_in(row["l"], 1, 1000000)
            k = u.str_id(row["k"], 20)
            if f is None or l is None or k is None or k not in ("exception", "Err", "panic"):
                return u.inv(tid, "bad_arms")
            key = (f, l, k)
            if key in seen:
                return u.inv(tid, "dup_arms")
            seen[key] = 1
            m = cmap.get((f, l))
            if m is not None and m > 0:
                gaps.append({"file": f, "line": l, "kind": k, "missed_lines": m})
        gaps.sort(key=lambda x: (-x["missed_lines"], x["file"], x["line"], x["kind"]))
        total = 0
        for g in gaps:
            total += g["missed_lines"]
        return {"task_id": tid, "status": "valid", "gaps": gaps, "total_missing_lines": total}

    def fn_render_taxonomy(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if "tickets" not in d:
            return u.need(tid, ["tickets"])
        if len(d) != 1:
            return u.inv(tid, "unknown_field")
        ts = d["tickets"]
        if not isinstance(ts, list) or not ts or len(ts) > 100:
            return u.inv(tid, "bad_tickets")
        order = ("unit-gap", "integration-contract-gap", "migration-hazard", "config-drift", "performance-load")
        buckets = {}
        for b in order:
            buckets[b] = []
        seen = {}
        for row in ts:
            if not isinstance(row, dict) or len(row) != 2 or "id" not in row or "bucket" not in row:
                return u.inv(tid, "bad_ticket")
            tidv = u.str_id(row["id"], 80)
            b = u.str_id(row["bucket"], 40)
            if tidv is None or b is None or b not in order:
                return u.inv(tid, "bad_ticket")
            if tidv in seen:
                return u.inv(tid, "dup_ticket")
            seen[tidv] = 1
            buckets[b].append(tidv)
        for b in order:
            buckets[b].sort()
        return {"task_id": tid, "status": "valid", "buckets": buckets, "ticket_count": len(ts)}

    def fn_render_repro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("stack", "log", "expected", "actual")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        for k in d:
            if k not in req:
                return u.inv(tid, "unknown_field")
        stack = d["stack"]
        log = d["log"]
        exp = u.str_id(d["expected"], 80)
        act = u.str_id(d["actual"], 80)
        if not isinstance(stack, str) or not stack or len(stack) > 200 or "\n" in stack or "\r" in stack:
            return u.inv(tid, "bad_stack")
        if not isinstance(log, str) or not log or len(log) > 200 or "\n" in log or "\r" in log:
            return u.inv(tid, "bad_log")
        if exp is None or act is None:
            return u.inv(tid, "bad_assert")
        parts = stack.split(":")
        if len(parts) < 3:
            return u.inv(tid, "bad_stack")
        f = u.str_id(parts[0], 80)
        if f is None or len(parts[1]) > 9 or not (parts[1].isascii() and parts[1].isdigit()):
            return u.inv(tid, "bad_stack")
        ln = u.int_in(int(parts[1]), 1, 1000000)
        err = u.str_id(parts[2], 80)
        if ln is None or err is None:
            return u.inv(tid, "bad_stack")
        msg = ":".join(parts[3:]) if len(parts) > 3 else ""
        if len(msg) > 120:
            return u.inv(tid, "bad_stack")
        fixture = {}
        for item in log.split(";"):
            if "=" not in item:
                return u.inv(tid, "bad_log")
            k, v = item.split("=", 1)
            if not k or len(k) > 40 or len(v) > 80:
                return u.inv(tid, "bad_log")
            if k in fixture:
                return u.inv(tid, "bad_log")
            fixture[k] = v
        fixture = {k: fixture[k] for k in sorted(fixture)}
        loc = {"file": f, "line": ln, "error": err, "message": msg}
        assertion = {"expected": exp, "actual": act, "matches": exp == act}
        template = "def test_regression():\n    # " + f + ":" + str(ln) + " " + err + "\n    fixture = " + repr(fixture) + "\n    assert " + repr(act) + " == " + repr(exp) + "\n"
        return {"task_id": tid, "status": "valid", "location": loc, "fixture": fixture, "assertion": assertion, "test_template": template}

    RENDER_FNS = {
        "sw-qa-benchmark-regression-gate": fn_render_bench,
        "sw-qa-bluegreen-cutover-verify": fn_render_cutover,
        "sw-qa-branch-cov-error-gaps": fn_render_gaps,
        "sw-qa-bug-escape-taxonomy": fn_render_taxonomy,
        "sw-qa-bug-reproducer-minimal-spec": fn_render_repro,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_dup(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if set(d.keys()) - {"tests"}:
            return u.inv(tid, "unknown_field")
        if "tests" not in d or d["tests"] is None:
            return u.need(tid, ["tests"])
        tests = d["tests"]
        if not isinstance(tests, list) or len(tests) > 50:
            return u.inv(tid, "bad_tests")
        seen = set()
        groups = {}
        for item in tests:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_test_item")
            if set(item.keys()) != {"i", "chain", "shape"}:
                return u.inv(tid, "bad_test_item")
            idx = u.int_in(item["i"], 1, 1000000)
            chain = u.str_id(item["chain"], 80)
            shape = u.str_id(item["shape"], 80)
            if idx is None or chain is None or shape is None:
                return u.inv(tid, "bad_test_item")
            if idx in seen:
                return u.inv(tid, "duplicate_id")
            seen.add(idx)
            groups.setdefault((chain, shape), []).append(idx)
        gc = 0
        rid = []
        for ids in groups.values():
            if len(ids) >= 2:
                gc += 1
                rid.extend(ids)
        rid.sort()
        return {"task_id": tid, "status": "valid", "group_count": gc,
                "redundant_count": len(rid), "redundant_ids": rid}

    def fn_render_journey(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if set(d.keys()) - {"journeys", "specs"}:
            return u.inv(tid, "unknown_field")
        missing = [f for f in ("journeys", "specs") if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        jr = d["journeys"]
        sr = d["specs"]
        if not isinstance(jr, list) or len(jr) > 50:
            return u.inv(tid, "bad_journeys")
        if not isinstance(sr, list) or len(sr) > 100:
            return u.inv(tid, "bad_specs")
        js = []
        seen = set()
        for x in jr:
            v = u.str_id(x, 80)
            if v is None:
                return u.inv(tid, "bad_journey_item")
            if v in seen:
                return u.inv(tid, "duplicate_journey")
            seen.add(v)
            js.append(v)
        ss = []
        for x in sr:
            v = u.str_id(x, 120)
            if v is None:
                return u.inv(tid, "bad_spec_item")
            ss.append(v)
        unc = []
        cov = 0
        for i, j in enumerate(js):
            hit = False
            for s in ss:
                if j in s:
                    hit = True
                    break
            if hit:
                cov += 1
            else:
                unc.append(i)
        return {"task_id": tid, "status": "valid", "journey_count": len(js),
                "covered_count": cov, "uncovered_index": unc}

    def fn_render_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if set(d.keys()) - {"db", "cache", "runtime"}:
            return u.inv(tid, "unknown_field")
        missing = [f for f in ("db", "cache", "runtime") if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        vals = {}
        for name in ("db", "cache", "runtime"):
            raw = d[name]
            if not isinstance(raw, list) or len(raw) > 50:
                return u.inv(tid, "bad_version_list")
            s = set()
            for x in raw:
                v = u.int_in(x, 1, 10000)
                if v is None:
                    return u.inv(tid, "bad_version_item")
                s.add(v)
            if not s:
                return u.inv(tid, "empty_version_list")
            vals[name] = sorted(s)
        db = vals["db"]
        ca = vals["cache"]
        ru = vals["runtime"]
        de = ce = re_ = 0
        for k in range(1, len(db)):
            if db[k] == db[k - 1] + 1:
                de += 1
        for k in range(1, len(ca)):
            if ca[k] == ca[k - 1] + 1:
                ce += 1
        for k in range(1, len(ru)):
            if ru[k] == ru[k - 1] + 1:
                re_ += 1
        up = de * len(ca) * len(ru) + len(db) * ce * len(ru) + len(db) * len(ca) * re_
        return {"task_id": tid, "status": "valid", "db_edges": de, "cache_edges": ce,
                "runtime_edges": re_, "upgrade_cases": up, "downgrade_cases": up,
                "total_cases": up * 2}

    def fn_render_eol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        if set(d.keys()) - {"today", "pins", "table"}:
            return u.inv(tid, "unknown_field")
        missing = [f for f in ("today", "pins", "table") if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        today = u.parse_date(d["today"])
        if today is None:
            return u.inv(tid, "bad_date")
        pr = d["pins"]
        tr = d["table"]
        if not isinstance(pr, list) or len(pr) > 50:
            return u.inv(tid, "bad_pins")
        if not isinstance(tr, list) or len(tr) > 50:
            return u.inv(tid, "bad_table")
        pins = []
        for x in pr:
            v = u.str_id(x, 80)
            if v is None:
                return u.inv(tid, "bad_pin_item")
            pins.append(v)
        table = {}
        for row in tr:
            if not isinstance(row, dict):
                return u.inv(tid, "bad_table_row")
            if set(row.keys()) != {"ver", "eol"}:
                return u.inv(tid, "bad_table_row")
            ver = u.str_id(row["ver"], 80)
            eol = u.parse_date(row["eol"])
            if ver is None or eol is None:
                return u.inv(tid, "bad_table_row")
            if ver in table:
                return u.inv(tid, "duplicate_version")
            table[ver] = eol
        flagged = []
        eol_idx = []
        sunset_idx = []
        unmatched = 0
        for i, p in enumerate(pins):
            if p not in table:
                unmatched += 1
                continue
            days = (table[p] - today).days
            if days <= 0:
                eol_idx.append(i)
                flagged.append(i)
            elif days < 90:
                sunset_idx.append(i)
                flagged.append(i)
        return {"task_id": tid, "status": "valid", "flagged_count": len(flagged),
                "flagged_index": flagged, "eol_index": eol_idx,
                "sunset_index": sunset_idx, "unmatched_count": unmatched}

    def fn_render_slo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        allowed_keys = {"target_bp", "total", "bad", "releases"}
        if set(d.keys()) - allowed_keys:
            return u.inv(tid, "unknown_field")
        missing = [f for f in ("target_bp", "total", "bad", "releases")
                   if f not in d or d[f] is None]
        if missing:
            return u.need(tid, missing)
        target_bp = u.int_in(d["target_bp"], 1, 9999)
        if target_bp is None:
            return u.inv(tid, "bad_int")
        total = u.int_in(d["total"], 1, 1000000000)
        if total is None:
            return u.inv(tid, "bad_int")
        bad = u.int_in(d["bad"], 0, total)
        if bad is None:
            return u.inv(tid, "bad_int")
        rr = d["releases"]
        if not isinstance(rr, list) or len(rr) > 50:
            return u.inv(tid, "bad_releases")
        releases = []
        seen = set()
        for item in rr:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_release_item")
            if set(item.keys()) != {"id", "kind"}:
                return u.inv(tid, "bad_release_item")
            rid = u.int_in(item["id"], 1, 1000000)
            kind = u.str_id(item["kind"], 40)
            if rid is None or kind is None or kind not in ("feature", "reliability"):
                return u.inv(tid, "bad_release_item")
            if rid in seen:
                return u.inv(tid, "duplicate_release")
            seen.add(rid)
            releases.append((rid, kind))
        allowed_bad = (total * (10000 - target_bp)) // 10000
        if allowed_bad > 0:
            remaining_bp = u.div_he((allowed_bad - bad) * 10000, allowed_bad)
        else:
            remaining_bp = 10000 if bad == 0 else -10000
        freeze = 1 if remaining_bp <= 0 else 0
        blocked = []
        allowed_count = 0
        for rid, kind in releases:
            if freeze == 1 and kind != "reliability":
                blocked.append(rid)
            else:
                allowed_count += 1
        blocked.sort()
        return {"task_id": tid, "status": "valid", "remaining_bp": remaining_bp,
                "freeze": freeze, "blocked_count": len(blocked),
                "blocked_ids": blocked, "allowed_count": allowed_count}

    RENDER_FNS = {
        "sw-qa-duplicate-test-fingerprint": fn_render_dup,
        "sw-qa-e2e-critical-path-coverage": fn_render_journey,
        "sw-qa-env-matrix-compat-test-plan": fn_render_matrix,
        "sw-qa-eol-runtime-audit": fn_render_eol,
        "sw-qa-error-budget-release-freeze": fn_render_slo,
    }
    return RENDER_FNS


def _init_b3():
    def fn_graphql(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_GRAPHQL_INPUT")
        missing = [k for k in ("sdl_fields", "persisted") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        sdl = d.get("sdl_fields")
        pers = d.get("persisted")
        if not isinstance(sdl, list) or not isinstance(pers, list):
            return u.inv(tid, "BAD_GRAPHQL_INPUT")
        sdl_set = set()
        for f in sdl:
            if not isinstance(f, str) or not f or len(f) > 80:
                return u.inv(tid, "BAD_GRAPHQL_INPUT")
            sdl_set.add(f)
        if len(sdl_set) == 0 or len(pers) > 200:
            return u.inv(tid, "BAD_GRAPHQL_INPUT")
        broken = []
        for q in pers:
            if not isinstance(q, dict):
                return u.inv(tid, "BAD_GRAPHQL_INPUT")
            cid = q.get("client")
            fields = q.get("fields")
            if not isinstance(cid, str) or not cid or len(cid) > 80:
                return u.inv(tid, "BAD_GRAPHQL_INPUT")
            if not isinstance(fields, list):
                return u.inv(tid, "BAD_GRAPHQL_INPUT")
            ok = True
            for f in fields:
                if not isinstance(f, str) or not f or len(f) > 80:
                    return u.inv(tid, "BAD_GRAPHQL_INPUT")
                if f not in sdl_set:
                    ok = False
            if not ok:
                broken.append(cid)
        if broken:
            return u.inv(tid, "GRAPHQL_CLIENT_BREAKAGE")
        return {"task_id": tid, "status": "valid", "queries_checked": len(pers), "broken_clients": []}

    def fn_hil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_HIL_INPUT")
        missing = [k for k in ("runners", "suites") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        runners = d.get("runners")
        suites = d.get("suites")
        if not isinstance(runners, list) or not isinstance(suites, list):
            return u.inv(tid, "BAD_HIL_INPUT")
        if len(runners) == 0 or len(runners) > 50 or len(suites) == 0 or len(suites) > 200:
            return u.inv(tid, "BAD_HIL_INPUT")
        prs = []
        seen_r = set()
        for r in runners:
            if not isinstance(r, dict):
                return u.inv(tid, "BAD_HIL_INPUT")
            rid = r.get("id")
            ros = r.get("os")
            if not isinstance(rid, str) or not rid or len(rid) > 40 or rid in seen_r:
                return u.inv(tid, "BAD_HIL_INPUT")
            seen_r.add(rid)
            if not isinstance(ros, str) or not ros or len(ros) > 40:
                return u.inv(tid, "BAD_HIL_INPUT")
            api = u.int_in(r.get("api"), 1, 100)
            slots = u.int_in(r.get("slots"), 1, 1000)
            if api is None or slots is None:
                return u.inv(tid, "BAD_HIL_INPUT")
            prs.append((rid, ros, api, slots))
        pss = []
        seen_s = set()
        for s in suites:
            if not isinstance(s, dict):
                return u.inv(tid, "BAD_HIL_INPUT")
            sid = s.get("id")
            sos = s.get("os")
            if not isinstance(sid, str) or not sid or len(sid) > 40 or sid in seen_s:
                return u.inv(tid, "BAD_HIL_INPUT")
            seen_s.add(sid)
            if not isinstance(sos, str) or not sos or len(sos) > 40:
                return u.inv(tid, "BAD_HIL_INPUT")
            api = u.int_in(s.get("api"), 1, 100)
            mins = u.int_in(s.get("minutes"), 1, 100000)
            if api is None or mins is None:
                return u.inv(tid, "BAD_HIL_INPUT")
            pss.append((sid, sos, api, mins))
        order = sorted(pss, key=lambda x: (-x[3], x[0]))
        load = {r[0]: 0 for r in prs}
        for sid, sos, sapi, mins in order:
            cands = [r for r in prs if r[1] == sos and r[2] >= sapi]
            if not cands:
                return u.inv(tid, "NO_ELIGIBLE_RUNNER")
            best = min(cands, key=lambda r: (load[r[0]], r[0]))
            load[best[0]] += (mins + best[3] - 1) // best[3]
        return {"task_id": tid, "status": "valid", "makespan": max(load.values()), "assigned": len(order)}

    def fn_prop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PROP_INPUT")
        missing = [k for k in ("function_name", "params", "invariant", "language") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        fname = u.str_id(d.get("function_name"), 80)
        if fname is None:
            return u.inv(tid, "BAD_PROP_INPUT")
        params = d.get("params")
        if not isinstance(params, list) or len(params) > 20:
            return u.inv(tid, "BAD_PROP_INPUT")
        allowed_types = ("int", "str", "bool", "list_int")
        for p in params:
            if not isinstance(p, dict):
                return u.inv(tid, "BAD_PROP_INPUT")
            pn = u.str_id(p.get("name"), 40)
            pt = p.get("type")
            if pn is None or not isinstance(pt, str) or pt not in allowed_types:
                return u.inv(tid, "BAD_PROP_INPUT")
        inv = d.get("invariant")
        if not isinstance(inv, str) or inv not in ("idempotent", "commutative", "roundtrip"):
            return u.inv(tid, "BAD_PROP_INPUT")
        lang = d.get("language")
        if not isinstance(lang, str) or lang not in ("python", "rust"):
            return u.inv(tid, "BAD_PROP_INPUT")
        framework = "hypothesis" if lang == "python" else "proptest"
        return {"task_id": tid, "status": "valid", "framework": framework,
                "invariant": inv, "strategy_count": len(params)}

    def fn_replay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_REPLAY_INPUT")
        missing = [k for k in ("method", "path", "replays", "expected_status") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        method = d.get("method")
        if not isinstance(method, str) or method not in ("POST", "PUT", "PATCH"):
            return u.inv(tid, "BAD_REPLAY_INPUT")
        path = u.str_id(d.get("path"), 200)
        if path is None or not path.startswith("/"):
            return u.inv(tid, "BAD_REPLAY_INPUT")
        replays = u.int_in(d.get("replays"), 2, 10)
        if replays is None:
            return u.inv(tid, "BAD_REPLAY_INPUT")
        status = u.int_in(d.get("expected_status"), 200, 299)
        if status is None:
            return u.inv(tid, "BAD_REPLAY_INPUT")
        assertions = replays + (replays - 1) * 4
        return {"task_id": tid, "status": "valid", "replays": replays, "assertions": assertions}

    def fn_ctrf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_CTRF_INPUT")
        missing = [k for k in ("format", "passed", "failed", "skipped", "pending") if k not in d or d[k] is None]
        if missing:
            return u.need(tid, missing)
        fmt = d.get("format")
        if not isinstance(fmt, str) or fmt not in ("junit", "tap"):
            return u.inv(tid, "BAD_CTRF_INPUT")
        passed = u.int_in(d.get("passed"), 0, 1000000)
        failed = u.int_in(d.get("failed"), 0, 1000000)
        skipped = u.int_in(d.get("skipped"), 0, 1000000)
        pending = u.int_in(d.get("pending"), 0, 1000000)
        if passed is None or failed is None or skipped is None or pending is None:
            return u.inv(tid, "BAD_CTRF_INPUT")
        total = passed + failed + skipped + pending
        if total <= 0:
            return u.inv(tid, "BAD_CTRF_INPUT")
        return {"task_id": tid, "status": "valid", "total": total,
                "passed": passed, "failed": failed, "skipped": skipped, "pending": pending}

    RENDER_FNS = {
        "sw-qa-graphql-persisted-compat": fn_graphql,
        "sw-qa-hil-emulator-queue-plan": fn_hil,
        "sw-qa-hypothesis-proptest-gen": fn_prop,
        "sw-qa-idempotency-replay-suite": fn_replay,
        "sw-qa-junit-tap-ctrf-convert": fn_ctrf,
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
