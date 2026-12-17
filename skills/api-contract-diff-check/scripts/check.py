#!/usr/bin/env python3
"""Clean-room independent verifier for api-contract-diff-check."""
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

    def check_api_contract(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("consumer", "expectations", "provider")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        allowed = {"consumer", "expectations", "provider"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        consumer = u.str_id(d["consumer"])
        if consumer is None:
            return u.inv(tid, "bad_input")

        def parse_side(raw):
            if not isinstance(raw, list) or len(raw) == 0 or len(raw) > 50:
                return None
            table = {}
            for entry in raw:
                if not isinstance(entry, dict):
                    return None
                if set(entry.keys()) != {"path", "status", "keys"}:
                    return None
                p = entry["path"]
                if not isinstance(p, str) or len(p) > 80 or not p.startswith("/"):
                    return None
                code = u.int_in(entry["status"], 100, 599)
                if code is None:
                    return None
                raw_keys = entry["keys"]
                if not isinstance(raw_keys, str) or len(raw_keys) > 200:
                    return None
                key_list = []
                if raw_keys != "":
                    for chunk in raw_keys.split(","):
                        key = chunk.strip()
                        if key == "" or len(key) > 40:
                            return None
                        key_list.append(key)
                table[p] = (code, key_list)
            return table

        exp_table = parse_side(d["expectations"])
        prov_table = parse_side(d["provider"])
        if exp_table is None or prov_table is None:
            return u.inv(tid, "bad_input")
        issues = set()
        for p in sorted(exp_table):
            code, key_list = exp_table[p]
            if p not in prov_table:
                issues.add("missing_path:" + p)
                continue
            pcode, pkeys = prov_table[p]
            if code != pcode:
                issues.add("status:" + p + ":" + str(code) + "!=" + str(pcode))
            for key in key_list:
                if key not in pkeys:
                    issues.add("removed_key:" + p + ":" + key)
        return {"task_id": tid, "status": "valid", "consumer": consumer, "breaking": sorted(issues)}

    def check_boundary_vectors(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("name", "kind", "lo", "hi")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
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

        def strict_int(x):
            return isinstance(x, int) and not isinstance(x, bool) and -10**9 <= x <= 10**9

        out = []
        if kind == "int":
            if not strict_int(lo) or not strict_int(hi) or lo > hi:
                return u.inv(tid, "bad_input")
            out = [
                {"input": lo - 1, "expected": False},
                {"input": lo, "expected": True},
                {"input": hi, "expected": True},
                {"input": hi + 1, "expected": False},
            ]
        elif kind == "text":
            if not strict_int(lo) or not strict_int(hi) or lo < 0 or hi > 64 or lo > hi:
                return u.inv(tid, "bad_input")
            candidates = ["", "a" * lo, "a" * hi, "a" * (hi + 1), "é" * max(lo, 1), "😀" * max(lo, 1)]
            if lo > 0:
                candidates.insert(1, "a" * (lo - 1))
            seen = set()
            for s in candidates:
                if s in seen:
                    continue
                seen.add(s)
                out.append({"input": s, "expected": lo <= len(s) <= hi})
        else:
            if not isinstance(lo, str) or not isinstance(hi, str):
                return u.inv(tid, "bad_input")
            lo_d = u.parse_date(lo)
            hi_d = u.parse_date(hi)
            if lo_d is None or hi_d is None or lo_d > hi_d:
                return u.inv(tid, "bad_input")
            date_cls = type(lo_d)
            raw = [
                date_cls.fromordinal(lo_d.toordinal() - 1).isoformat(),
                lo_d.isoformat(),
                hi_d.isoformat(),
                date_cls.fromordinal(hi_d.toordinal() + 1).isoformat(),
                "2024-02-29",
                "2023-02-29",
                "2024-03-10",
            ]
            seen = set()
            for s in raw:
                if s in seen:
                    continue
                seen.add(s)
                parsed = u.parse_date(s)
                out.append({"input": s, "expected": parsed is not None and lo_d <= parsed <= hi_d})
        return {"task_id": tid, "status": "valid", "name": name, "kind": kind, "vectors": out}

    def check_browser_matrix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("os", "browser", "viewport", "auth")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        allowed = {"os", "browser", "viewport", "auth"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")

        def axis_values(raw):
            if not isinstance(raw, str) or raw == "" or len(raw) > 120:
                return None
            values = []
            seen = set()
            for token in raw.split(","):
                token = token.strip()
                if token == "" or len(token) > 20 or " " in token:
                    return None
                if token not in seen:
                    seen.add(token)
                    values.append(token)
            if not values or len(values) > 5:
                return None
            return values

        axes = []
        for k in req:
            vals = axis_values(d[k])
            if vals is None:
                return u.inv(tid, "bad_input")
            axes.append(vals)
        count = 1
        for vals in axes:
            count *= len(vals)
        if count > 625:
            return u.inv(tid, "bad_input")
        import itertools
        todo = set()
        for i in range(4):
            for j in range(i + 1, 4):
                for a in axes[i]:
                    for b in axes[j]:
                        todo.add((i, a, j, b))
        total = len(todo)
        choices = list(itertools.product(axes[0], axes[1], axes[2], axes[3]))
        rows = []
        while todo:
            winner = None
            winner_gain = -1
            for combo in choices:
                gain = 0
                for i in range(4):
                    for j in range(i + 1, 4):
                        if (i, combo[i], j, combo[j]) in todo:
                            gain += 1
                if gain > winner_gain:
                    winner_gain = gain
                    winner = combo
            if winner is None or winner_gain <= 0:
                break
            rows.append({"os": winner[0], "browser": winner[1], "viewport": winner[2], "auth": winner[3]})
            for i in range(4):
                for j in range(i + 1, 4):
                    todo.discard((i, winner[i], j, winner[j]))
        return {
            "task_id": tid,
            "status": "valid",
            "rows": rows,
            "covered": total - len(todo),
            "total_pairs": total,
        }

    def check_bug_triage(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("components", "reports")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        allowed = {"components", "reports"}
        if any((not isinstance(k, str)) or k not in allowed for k in d):
            return u.inv(tid, "bad_input")
        raw_comps = d["components"]
        if not isinstance(raw_comps, str) or raw_comps == "" or len(raw_comps) > 200:
            return u.inv(tid, "bad_input")
        comps = set()
        for token in raw_comps.split(","):
            token = token.strip()
            if token == "" or u.str_id(token) is None:
                return u.inv(tid, "bad_input")
            comps.add(token)
        if not comps:
            return u.inv(tid, "bad_input")
        raw_reports = d["reports"]
        if not isinstance(raw_reports, list) or not raw_reports or len(raw_reports) > 50:
            return u.inv(tid, "bad_input")
        ids = set()
        rows = []
        for r in raw_reports:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_input")
            if set(r.keys()) != {"id", "title", "component", "severity", "reporter"}:
                return u.inv(tid, "bad_input")
            rid = u.str_id(r["id"])
            if rid is None or rid in ids:
                return u.inv(tid, "bad_input")
            title = r["title"]
            if not isinstance(title, str) or title.strip() == "" or len(title) > 80:
                return u.inv(tid, "bad_input")
            comp = r["component"]
            if not isinstance(comp, str) or comp not in comps:
                return u.inv(tid, "bad_input")
            sev = r["severity"]
            if not isinstance(sev, str) or sev not in ("P0", "P1", "P2", "P3"):
                return u.inv(tid, "bad_input")
            rep = u.str_id(r["reporter"])
            if rep is None:
                return u.inv(tid, "bad_input")
            ids.add(rid)
            rows.append((rid, title, comp, sev, rep))
        buckets = {}
        for row in rows:
            buckets.setdefault(row[1].strip().lower(), []).append(row)
        rank = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
        clusters = []
        for norm in sorted(buckets):
            bucket = buckets[norm]
            lead = sorted(bucket, key=lambda x: x[0])[0]
            sev = min((x[3] for x in bucket), key=lambda s: rank[s])
            clusters.append({
                "id": lead[0],
                "title": lead[1],
                "component": lead[2],
                "severity": sev,
                "bug_ids": sorted(x[0] for x in bucket),
                "reporters": sorted(set(x[4] for x in bucket)),
            })
        clusters.sort(key=lambda c: (rank[c["severity"]], c["id"]))
        return {"task_id": tid, "status": "valid", "clusters": clusters}

    def check_flag_audit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("as_of", "stale_days", "flags", "refs")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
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
        flags = {}
        for f in raw_flags:
            if not isinstance(f, dict):
                return u.inv(tid, "bad_input")
            if set(f.keys()) != {"id", "rollout", "updated"}:
                return u.inv(tid, "bad_input")
            fid = u.str_id(f["id"])
            if fid is None or fid in flags:
                return u.inv(tid, "bad_input")
            ro = u.int_in(f["rollout"], 0, 100)
            if ro is None:
                return u.inv(tid, "bad_input")
            up = u.parse_date(f["updated"])
            if up is None:
                return u.inv(tid, "bad_input")
            flags[fid] = (ro, up)
        raw_refs = d["refs"]
        if not isinstance(raw_refs, list) or len(raw_refs) > 50:
            return u.inv(tid, "bad_input")
        refs = {}
        for r in raw_refs:
            if not isinstance(r, dict):
                return u.inv(tid, "bad_input")
            if set(r.keys()) != {"flag", "file", "line"}:
                return u.inv(tid, "bad_input")
            fid = u.str_id(r["flag"])
            if fid is None or fid not in flags:
                return u.inv(tid, "bad_input")
            fn = r["file"]
            if not isinstance(fn, str) or fn.strip() == "" or len(fn) > 120:
                return u.inv(tid, "bad_input")
            ln = u.int_in(r["line"], 1, 1000000)
            if ln is None:
                return u.inv(tid, "bad_input")
            refs.setdefault(fid, []).append((fn, ln))
        cleanup = []
        active = []
        for fid in sorted(flags):
            ro, up = flags[fid]
            age = (as_of - up).days
            if (ro == 0 or ro == 100) and age > days:
                cleanup.append({
                    "id": fid,
                    "rollout": ro,
                    "age_days": age,
                    "action": "remove_100" if ro == 100 else "remove_0",
                })
            else:
                entries = sorted(refs.get(fid, []))
                active.append({
                    "id": fid,
                    "rollout": ro,
                    "age_days": age,
                    "refs": [{"file": a, "line": b} for a, b in entries],
                })
        return {"task_id": tid, "status": "valid", "cleanup": cleanup, "active": active}

    CHECK_FNS = {
        "api-contract-diff-check": check_api_contract,
        "boundary-test-vectors": check_boundary_vectors,
        "browser-matrix-pairwise": check_browser_matrix,
        "bug-bash-triage-dedupe": check_bug_triage,
        "feature-flag-stale-audit": check_flag_audit,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_bench(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("base", "pr", "threshold_pct")
        lacking = [k for k in fields if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if len(d) != len(fields):
            return u.inv(tid, "unknown_field")
        thresh = u.int_in(d["threshold_pct"], 0, 100)
        if thresh is None:
            return u.inv(tid, "bad_threshold")

        def load_series(entries):
            if type(entries) is not list or not (1 <= len(entries) <= 20):
                return None
            table = {}
            for rec in entries:
                if type(rec) is not dict or set(rec.keys()) != {"id", "vals"}:
                    return None
                name = u.str_id(rec["id"], 40)
                raw_s = rec["vals"]
                if name is None or name in table or type(raw_s) is not str or not (1 <= len(raw_s) <= 120):
                    return None
                nums = []
                for tok in raw_s.split(","):
                    if not (1 <= len(tok) <= 9) or not (tok.isascii() and tok.isdigit()):
                        return None
                    val = u.int_in(int(tok), 1, 10 ** 9)
                    if val is None:
                        return None
                    nums.append(val)
                if not (1 <= len(nums) <= 20):
                    return None
                table[name] = sorted(nums)
            return table

        base_map = load_series(d["base"])
        pr_map = load_series(d["pr"])
        if base_map is None or pr_map is None:
            return u.inv(tid, "bad_series")
        if set(base_map.keys()) != set(pr_map.keys()):
            return u.inv(tid, "bench_id_mismatch")

        def summarize(ordered):
            cnt = len(ordered)
            mid = cnt >> 1
            med_val = ordered[mid] if (cnt & 1) else u.div_he(ordered[mid - 1] + ordered[mid], 2)
            p95_pos = min(cnt - 1, max(0, (95 * cnt + 99) // 100 - 1))
            return med_val, ordered[p95_pos]

        rows_out = []
        reg_ids = []
        for bid in sorted(base_map):
            b_med, b_p95 = summarize(base_map[bid])
            p_med, p_p95 = summarize(pr_map[bid])
            d_med = u.div_he((p_med - b_med) * 100, b_med)
            d_p95 = u.div_he((p_p95 - b_p95) * 100, b_p95)
            is_reg = (d_med > thresh) or (d_p95 > thresh)
            if is_reg:
                reg_ids.append(bid)
            rows_out.append({
                "id": bid,
                "base_median": b_med,
                "pr_median": p_med,
                "base_p95": b_p95,
                "pr_p95": p_p95,
                "median_delta_pct": d_med,
                "p95_delta_pct": d_p95,
                "regression": is_reg,
            })
        return {"task_id": tid, "status": "valid", "results": rows_out, "regressions": reg_ids}

    def fn_check_cutover(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        bounds = (
            ("blue_weight", 0, 100), ("green_weight", 0, 100),
            ("healthy_hosts", 0, 100000), ("total_hosts", 0, 100000),
            ("min_healthy_pct", 0, 100), ("cache_hit_pct", 0, 100),
            ("min_cache_pct", 0, 100), ("db_pool_ready_pct", 0, 100),
            ("min_db_pool_pct", 0, 100),
        )
        lacking = [k for k, _, _ in bounds if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if len(d) != len(bounds):
            return u.inv(tid, "unknown_field")
        m = {}
        for k, lo_b, hi_b in bounds:
            v = u.int_in(d[k], lo_b, hi_b)
            if v is None:
                return u.inv(tid, "bad_metric")
            m[k] = v
        if m["total_hosts"] == 0:
            return u.inv(tid, "bad_total_hosts")
        checks = {
            "weights": m["blue_weight"] + m["green_weight"] == 100,
            "healthy": m["healthy_hosts"] * 100 >= m["min_healthy_pct"] * m["total_hosts"],
            "cache": m["cache_hit_pct"] >= m["min_cache_pct"],
            "db_pool": m["db_pool_ready_pct"] >= m["min_db_pool_pct"],
        }
        return {"task_id": tid, "status": "valid", "cutover_ok": all(checks.values()), "checks": checks}

    def fn_check_gaps(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        lacking = [k for k in ("cov", "arms") if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if len(d) != 2:
            return u.inv(tid, "unknown_field")
        raw_cov, raw_arms = d["cov"], d["arms"]
        if type(raw_cov) is not list or not (1 <= len(raw_cov) <= 50):
            return u.inv(tid, "bad_cov")
        if type(raw_arms) is not list or not (1 <= len(raw_arms) <= 50):
            return u.inv(tid, "bad_arms")
        missed_by_loc = {}
        for rec in raw_cov:
            if type(rec) is not dict or set(rec.keys()) != {"f", "l", "m"}:
                return u.inv(tid, "bad_cov")
            fname = u.str_id(rec["f"], 80)
            lno = u.int_in(rec["l"], 1, 1000000)
            mcnt = u.int_in(rec["m"], 0, 100000)
            if fname is None or lno is None or mcnt is None:
                return u.inv(tid, "bad_cov")
            loc = (fname, lno)
            if loc in missed_by_loc:
                return u.inv(tid, "dup_cov")
            missed_by_loc[loc] = mcnt
        valid_kinds = frozenset(("exception", "Err", "panic"))
        seen_arms = set()
        found_gaps = []
        for rec in raw_arms:
            if type(rec) is not dict or set(rec.keys()) != {"f", "l", "k"}:
                return u.inv(tid, "bad_arms")
            fname = u.str_id(rec["f"], 80)
            lno = u.int_in(rec["l"], 1, 1000000)
            kind = u.str_id(rec["k"], 20)
            if fname is None or lno is None or kind is None or kind not in valid_kinds:
                return u.inv(tid, "bad_arms")
            arm_key = (fname, lno, kind)
            if arm_key in seen_arms:
                return u.inv(tid, "dup_arms")
            seen_arms.add(arm_key)
            missed = missed_by_loc.get((fname, lno), 0)
            if missed > 0:
                found_gaps.append({"file": fname, "line": lno, "kind": kind, "missed_lines": missed})
        found_gaps.sort(key=lambda item: (-item["missed_lines"], item["file"], item["line"], item["kind"]))
        return {
            "task_id": tid,
            "status": "valid",
            "gaps": found_gaps,
            "total_missing_lines": sum(item["missed_lines"] for item in found_gaps),
        }

    def fn_check_taxonomy(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if "tickets" not in d:
            return u.need(tid, ["tickets"])
        if len(d) != 1:
            return u.inv(tid, "unknown_field")
        raw_t = d["tickets"]
        if type(raw_t) is not list or not (1 <= len(raw_t) <= 100):
            return u.inv(tid, "bad_tickets")
        cats = ("unit-gap", "integration-contract-gap", "migration-hazard", "config-drift", "performance-load")
        grouped = {c: [] for c in cats}
        seen_ids = set()
        for rec in raw_t:
            if type(rec) is not dict or set(rec.keys()) != {"id", "bucket"}:
                return u.inv(tid, "bad_ticket")
            ticket_id = u.str_id(rec["id"], 80)
            cat = u.str_id(rec["bucket"], 40)
            if ticket_id is None or cat is None or cat not in grouped:
                return u.inv(tid, "bad_ticket")
            if ticket_id in seen_ids:
                return u.inv(tid, "dup_ticket")
            seen_ids.add(ticket_id)
            grouped[cat].append(ticket_id)
        for cat in cats:
            grouped[cat].sort()
        return {"task_id": tid, "status": "valid", "buckets": grouped, "ticket_count": len(seen_ids)}

    def fn_check_repro(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        fields = ("stack", "log", "expected", "actual")
        lacking = [k for k in fields if k not in d]
        if lacking:
            return u.need(tid, lacking)
        if len(d) != len(fields):
            return u.inv(tid, "unknown_field")
        raw_stack, raw_log = d["stack"], d["log"]
        exp_val = u.str_id(d["expected"], 80)
        act_val = u.str_id(d["actual"], 80)
        if type(raw_stack) is not str or not (1 <= len(raw_stack) <= 200) or "\n" in raw_stack or "\r" in raw_stack:
            return u.inv(tid, "bad_stack")
        if type(raw_log) is not str or not (1 <= len(raw_log) <= 200) or "\n" in raw_log or "\r" in raw_log:
            return u.inv(tid, "bad_log")
        if exp_val is None or act_val is None:
            return u.inv(tid, "bad_assert")
        segs = raw_stack.split(":", 3)
        if len(segs) < 3:
            return u.inv(tid, "bad_stack")
        src_file = u.str_id(segs[0], 80)
        line_tok = segs[1]
        if src_file is None or not (1 <= len(line_tok) <= 9) or not (line_tok.isascii() and line_tok.isdigit()):
            return u.inv(tid, "bad_stack")
        line_no = u.int_in(int(line_tok), 1, 1000000)
        err_kind = u.str_id(segs[2], 80)
        detail = segs[3] if len(segs) == 4 else ""
        if line_no is None or err_kind is None or len(detail) > 120:
            return u.inv(tid, "bad_stack")
        kv_pairs = {}
        for chunk in raw_log.split(";"):
            eq_pos = chunk.find("=")
            if eq_pos <= 0:
                return u.inv(tid, "bad_log")
            k_part, v_part = chunk[:eq_pos], chunk[eq_pos + 1:]
            if len(k_part) > 40 or len(v_part) > 80 or k_part in kv_pairs:
                return u.inv(tid, "bad_log")
            kv_pairs[k_part] = v_part
        ordered_fix = {k: kv_pairs[k] for k in sorted(kv_pairs)}
        test_src = (
            f"def test_regression():\n"
            f"    # {src_file}:{line_no} {err_kind}\n"
            f"    fixture = {ordered_fix!r}\n"
            f"    assert {act_val!r} == {exp_val!r}\n"
        )
        return {
            "task_id": tid,
            "status": "valid",
            "location": {"file": src_file, "line": line_no, "error": err_kind, "message": detail},
            "fixture": ordered_fix,
            "assertion": {"expected": exp_val, "actual": act_val, "matches": exp_val == act_val},
            "test_template": test_src,
        }

    CHECK_FNS = {
        "sw-qa-benchmark-regression-gate": fn_check_bench,
        "sw-qa-bluegreen-cutover-verify": fn_check_cutover,
        "sw-qa-branch-cov-error-gaps": fn_check_gaps,
        "sw-qa-bug-escape-taxonomy": fn_check_taxonomy,
        "sw-qa-bug-reproducer-minimal-spec": fn_check_repro,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_dup(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if not set(d.keys()).issubset({"tests"}):
            return u.inv(tid, "unknown_field")
        if "tests" not in d or d["tests"] is None:
            return u.need(tid, ["tests"])
        raw_tests = d["tests"]
        if type(raw_tests) is not list or len(raw_tests) > 50:
            return u.inv(tid, "bad_tests")
        seen_ids = set()
        buckets = {}
        for rec in raw_tests:
            if type(rec) is not dict or set(rec.keys()) != {"i", "chain", "shape"}:
                return u.inv(tid, "bad_test_item")
            t_idx = u.int_in(rec["i"], 1, 1000000)
            c_str = u.str_id(rec["chain"], 80)
            s_str = u.str_id(rec["shape"], 80)
            if t_idx is None or c_str is None or s_str is None:
                return u.inv(tid, "bad_test_item")
            if t_idx in seen_ids:
                return u.inv(tid, "duplicate_id")
            seen_ids.add(t_idx)
            buckets.setdefault((c_str, s_str), []).append(t_idx)
        dup_groups = [ids for ids in buckets.values() if len(ids) > 1]
        redundant = sorted(i for grp in dup_groups for i in grp)
        return {
            "task_id": tid,
            "status": "valid",
            "group_count": len(dup_groups),
            "redundant_count": len(redundant),
            "redundant_ids": redundant,
        }

    def fn_check_journey(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if not set(d.keys()).issubset({"journeys", "specs"}):
            return u.inv(tid, "unknown_field")
        lacking = [k for k in ("journeys", "specs") if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        raw_j, raw_s = d["journeys"], d["specs"]
        if type(raw_j) is not list or len(raw_j) > 50:
            return u.inv(tid, "bad_journeys")
        if type(raw_s) is not list or len(raw_s) > 100:
            return u.inv(tid, "bad_specs")
        j_list = []
        j_seen = set()
        for entry in raw_j:
            val = u.str_id(entry, 80)
            if val is None:
                return u.inv(tid, "bad_journey_item")
            if val in j_seen:
                return u.inv(tid, "duplicate_journey")
            j_seen.add(val)
            j_list.append(val)
        s_list = []
        for entry in raw_s:
            val = u.str_id(entry, 120)
            if val is None:
                return u.inv(tid, "bad_spec_item")
            s_list.append(val)
        uncovered = [idx for idx, jname in enumerate(j_list) if not any(jname in spec for spec in s_list)]
        return {
            "task_id": tid,
            "status": "valid",
            "journey_count": len(j_list),
            "covered_count": len(j_list) - len(uncovered),
            "uncovered_index": uncovered,
        }

    def fn_check_matrix(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if not set(d.keys()).issubset({"db", "cache", "runtime"}):
            return u.inv(tid, "unknown_field")
        lacking = [k for k in ("db", "cache", "runtime") if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        tiers = {}
        for tier in ("db", "cache", "runtime"):
            raw = d[tier]
            if type(raw) is not list or len(raw) > 50:
                return u.inv(tid, "bad_version_list")
            uniq = set()
            for item in raw:
                ver = u.int_in(item, 1, 10000)
                if ver is None:
                    return u.inv(tid, "bad_version_item")
                uniq.add(ver)
            if not uniq:
                return u.inv(tid, "empty_version_list")
            tiers[tier] = sorted(uniq)
        db_v, ca_v, rt_v = tiers["db"], tiers["cache"], tiers["runtime"]
        db_e = sum(1 for a, b in zip(db_v, db_v[1:]) if b - a == 1)
        ca_e = sum(1 for a, b in zip(ca_v, ca_v[1:]) if b - a == 1)
        rt_e = sum(1 for a, b in zip(rt_v, rt_v[1:]) if b - a == 1)
        upgrades = db_e * len(ca_v) * len(rt_v) + len(db_v) * ca_e * len(rt_v) + len(db_v) * len(ca_v) * rt_e
        return {
            "task_id": tid,
            "status": "valid",
            "db_edges": db_e,
            "cache_edges": ca_e,
            "runtime_edges": rt_e,
            "upgrade_cases": upgrades,
            "downgrade_cases": upgrades,
            "total_cases": upgrades * 2,
        }

    def fn_check_eol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if not set(d.keys()).issubset({"today", "pins", "table"}):
            return u.inv(tid, "unknown_field")
        lacking = [k for k in ("today", "pins", "table") if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        ref_dt = u.parse_date(d["today"])
        if ref_dt is None:
            return u.inv(tid, "bad_date")
        raw_pins, raw_tbl = d["pins"], d["table"]
        if type(raw_pins) is not list or len(raw_pins) > 50:
            return u.inv(tid, "bad_pins")
        if type(raw_tbl) is not list or len(raw_tbl) > 50:
            return u.inv(tid, "bad_table")
        pin_list = []
        for entry in raw_pins:
            val = u.str_id(entry, 80)
            if val is None:
                return u.inv(tid, "bad_pin_item")
            pin_list.append(val)
        eol_by_ver = {}
        for row in raw_tbl:
            if type(row) is not dict or set(row.keys()) != {"ver", "eol"}:
                return u.inv(tid, "bad_table_row")
            ver = u.str_id(row["ver"], 80)
            dt_v = u.parse_date(row["eol"])
            if ver is None or dt_v is None:
                return u.inv(tid, "bad_table_row")
            if ver in eol_by_ver:
                return u.inv(tid, "duplicate_version")
            eol_by_ver[ver] = dt_v
        eol_positions = []
        sunset_positions = []
        missing_cnt = 0
        for idx, p in enumerate(pin_list):
            if p not in eol_by_ver:
                missing_cnt += 1
                continue
            rem_days = (eol_by_ver[p] - ref_dt).days
            if rem_days <= 0:
                eol_positions.append(idx)
            elif rem_days < 90:
                sunset_positions.append(idx)
        flagged = sorted(eol_positions + sunset_positions)
        return {
            "task_id": tid,
            "status": "valid",
            "flagged_count": len(flagged),
            "flagged_index": flagged,
            "eol_index": eol_positions,
            "sunset_index": sunset_positions,
            "unmatched_count": missing_cnt,
        }

    def fn_check_slo(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_payload")
        if not set(d.keys()).issubset({"target_bp", "total", "bad", "releases"}):
            return u.inv(tid, "unknown_field")
        lacking = [k for k in ("target_bp", "total", "bad", "releases") if k not in d or d[k] is None]
        if lacking:
            return u.need(tid, lacking)
        tgt_bp = u.int_in(d["target_bp"], 1, 9999)
        tot_req = u.int_in(d["total"], 1, 10 ** 9)
        if tgt_bp is None or tot_req is None:
            return u.inv(tid, "bad_int")
        bad_req = u.int_in(d["bad"], 0, tot_req)
        if bad_req is None:
            return u.inv(tid, "bad_int")
        raw_rels = d["releases"]
        if type(raw_rels) is not list or len(raw_rels) > 50:
            return u.inv(tid, "bad_releases")
        rel_items = []
        seen_rids = set()
        for obj in raw_rels:
            if type(obj) is not dict or set(obj.keys()) != {"id", "kind"}:
                return u.inv(tid, "bad_release_item")
            rid = u.int_in(obj["id"], 1, 1000000)
            rkind = u.str_id(obj["kind"], 40)
            if rid is None or rkind is None or rkind not in frozenset(("feature", "reliability")):
                return u.inv(tid, "bad_release_item")
            if rid in seen_rids:
                return u.inv(tid, "duplicate_release")
            seen_rids.add(rid)
            rel_items.append((rid, rkind))
        budget = (tot_req * (10000 - tgt_bp)) // 10000
        if budget > 0:
            rem_bp = u.div_he((budget - bad_req) * 10000, budget)
        else:
            rem_bp = 10000 if bad_req == 0 else -10000
        frozen = 1 if rem_bp <= 0 else 0
        blocked_ids = sorted(rid for rid, rkind in rel_items if frozen == 1 and rkind != "reliability")
        return {
            "task_id": tid,
            "status": "valid",
            "remaining_bp": rem_bp,
            "freeze": frozen,
            "blocked_count": len(blocked_ids),
            "blocked_ids": blocked_ids,
            "allowed_count": len(rel_items) - len(blocked_ids),
        }

    CHECK_FNS = {
        "sw-qa-duplicate-test-fingerprint": fn_check_dup,
        "sw-qa-e2e-critical-path-coverage": fn_check_journey,
        "sw-qa-env-matrix-compat-test-plan": fn_check_matrix,
        "sw-qa-eol-runtime-audit": fn_check_eol,
        "sw-qa-error-budget-release-freeze": fn_check_slo,
    }
    return CHECK_FNS


def _init_b3():
    def chk_graphql(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_GRAPHQL_INPUT")
        if "sdl_fields" not in d or d.get("sdl_fields") is None or "persisted" not in d or d.get("persisted") is None:
            miss = []
            if "sdl_fields" not in d or d.get("sdl_fields") is None:
                miss.append("sdl_fields")
            if "persisted" not in d or d.get("persisted") is None:
                miss.append("persisted")
            return u.need(tid, miss)
        sdl = d["sdl_fields"]
        pers = d["persisted"]
        if not isinstance(sdl, list) or not isinstance(pers, list):
            return u.inv(tid, "BAD_GRAPHQL_INPUT")
        known = set()
        for name in sdl:
            if type(name) is not str or len(name) == 0 or len(name) > 80:
                return u.inv(tid, "BAD_GRAPHQL_INPUT")
            known.add(name)
        if not known or len(pers) > 200:
            return u.inv(tid, "BAD_GRAPHQL_INPUT")
        bad_clients = []
        for entry in pers:
            if not isinstance(entry, dict):
                return u.inv(tid, "BAD_GRAPHQL_INPUT")
            client = entry.get("client")
            fields = entry.get("fields")
            if type(client) is not str or len(client) == 0 or len(client) > 80:
                return u.inv(tid, "BAD_GRAPHQL_INPUT")
            if not isinstance(fields, list):
                return u.inv(tid, "BAD_GRAPHQL_INPUT")
            valid_query = True
            for fld in fields:
                if type(fld) is not str or len(fld) == 0 or len(fld) > 80:
                    return u.inv(tid, "BAD_GRAPHQL_INPUT")
                if fld not in known:
                    valid_query = False
            if not valid_query:
                bad_clients.append(client)
        if len(bad_clients) > 0:
            return u.inv(tid, "GRAPHQL_CLIENT_BREAKAGE")
        return {"task_id": tid, "status": "valid", "queries_checked": len(pers), "broken_clients": []}

    def chk_hil(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_HIL_INPUT")
        miss = []
        if "runners" not in d or d.get("runners") is None:
            miss.append("runners")
        if "suites" not in d or d.get("suites") is None:
            miss.append("suites")
        if miss:
            return u.need(tid, miss)
        runners = d["runners"]
        suites = d["suites"]
        if not isinstance(runners, list) or not isinstance(suites, list):
            return u.inv(tid, "BAD_HIL_INPUT")
        if len(runners) < 1 or len(runners) > 50 or len(suites) < 1 or len(suites) > 200:
            return u.inv(tid, "BAD_HIL_INPUT")
        rs = []
        seen_rids = set()
        for r in runners:
            if not isinstance(r, dict):
                return u.inv(tid, "BAD_HIL_INPUT")
            rid = r.get("id")
            ros = r.get("os")
            if type(rid) is not str or len(rid) == 0 or len(rid) > 40 or rid in seen_rids:
                return u.inv(tid, "BAD_HIL_INPUT")
            seen_rids.add(rid)
            if type(ros) is not str or len(ros) == 0 or len(ros) > 40:
                return u.inv(tid, "BAD_HIL_INPUT")
            rapi = u.int_in(r.get("api"), 1, 100)
            rslots = u.int_in(r.get("slots"), 1, 1000)
            if rapi is None or rslots is None:
                return u.inv(tid, "BAD_HIL_INPUT")
            rs.append((rid, ros, rapi, rslots))
        ss = []
        seen_sids = set()
        for s in suites:
            if not isinstance(s, dict):
                return u.inv(tid, "BAD_HIL_INPUT")
            sid = s.get("id")
            sos = s.get("os")
            if type(sid) is not str or len(sid) == 0 or len(sid) > 40 or sid in seen_sids:
                return u.inv(tid, "BAD_HIL_INPUT")
            seen_sids.add(sid)
            if type(sos) is not str or len(sos) == 0 or len(sos) > 40:
                return u.inv(tid, "BAD_HIL_INPUT")
            sapi = u.int_in(s.get("api"), 1, 100)
            smin = u.int_in(s.get("minutes"), 1, 100000)
            if sapi is None or smin is None:
                return u.inv(tid, "BAD_HIL_INPUT")
            ss.append((sid, sos, sapi, smin))
        ss.sort(key=lambda x: (-x[3], x[0]))
        loads = {r[0]: 0 for r in rs}
        for sid, sos, sapi, smin in ss:
            eligible = [r for r in rs if r[1] == sos and r[2] >= sapi]
            if len(eligible) == 0:
                return u.inv(tid, "NO_ELIGIBLE_RUNNER")
            pick = min(eligible, key=lambda r: (loads[r[0]], r[0]))
            loads[pick[0]] += -(-smin // pick[3])
        return {"task_id": tid, "status": "valid", "makespan": max(loads.values()), "assigned": len(ss)}

    def chk_prop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_PROP_INPUT")
        miss = []
        for k in ("function_name", "params", "invariant", "language"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        fname = u.str_id(d.get("function_name"), 80)
        if fname is None:
            return u.inv(tid, "BAD_PROP_INPUT")
        params = d.get("params")
        if not isinstance(params, list) or len(params) > 20:
            return u.inv(tid, "BAD_PROP_INPUT")
        for p in params:
            if not isinstance(p, dict):
                return u.inv(tid, "BAD_PROP_INPUT")
            pn = u.str_id(p.get("name"), 40)
            pt = p.get("type")
            if pn is None:
                return u.inv(tid, "BAD_PROP_INPUT")
            if type(pt) is not str or pt not in ("int", "str", "bool", "list_int"):
                return u.inv(tid, "BAD_PROP_INPUT")
        inv = d.get("invariant")
        if type(inv) is not str or inv not in ("idempotent", "commutative", "roundtrip"):
            return u.inv(tid, "BAD_PROP_INPUT")
        lang = d.get("language")
        if type(lang) is not str or lang not in ("python", "rust"):
            return u.inv(tid, "BAD_PROP_INPUT")
        fw = "hypothesis" if lang == "python" else "proptest"
        return {"task_id": tid, "status": "valid", "framework": fw, "invariant": inv, "strategy_count": len(params)}

    def chk_replay(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_REPLAY_INPUT")
        miss = []
        for k in ("method", "path", "replays", "expected_status"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        method = d.get("method")
        if type(method) is not str or method not in ("POST", "PUT", "PATCH"):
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

    def chk_ctrf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "BAD_CTRF_INPUT")
        miss = []
        for k in ("format", "passed", "failed", "skipped", "pending"):
            if k not in d or d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        fmt = d.get("format")
        if type(fmt) is not str or fmt not in ("junit", "tap"):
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
        return {"task_id": tid, "status": "valid", "total": total, "passed": passed,
                "failed": failed, "skipped": skipped, "pending": pending}

    CHECK_FNS = {
        "sw-qa-graphql-persisted-compat": chk_graphql,
        "sw-qa-hil-emulator-queue-plan": chk_hil,
        "sw-qa-hypothesis-proptest-gen": chk_prop,
        "sw-qa-idempotency-replay-suite": chk_replay,
        "sw-qa-junit-tap-ctrf-convert": chk_ctrf,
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
