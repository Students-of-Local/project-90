#!/usr/bin/env python3
"""Clean-room independent verifier for junit-flaky-test-rollup."""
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "junit-flaky-test-rollup": "junit-flaky-test-rollup",
  "lcov-diff-coverage-gate": "lcov-diff-coverage-gate",
  "onet-14638-design-test-plans-scenarios-scripts": "onet-14638-design-test-plans-scenarios-scripts",
  "onet-14641-document-software-defects-bug-tracking": "onet-14641-document-software-defects-bug-tracking",
  "onet-14642-identify-analyze-document-problems-program": "onet-14642-identify-analyze-document-problems-program",
  "onet-14643-monitor-bug-resolution-efforts-track": "onet-14643-monitor-bug-resolution-efforts-track",
  "onet-14647-review-software-documentation-technical-accuracy": "onet-14647-review-software-documentation-technical-accuracy",
  "onet-14648-document-test-replicability-compliance-standards": "onet-14648-document-test-replicability-compliance-standards",
  "onet-14650-update-automated-test-scripts-currency": "onet-14650-update-automated-test-scripts-currency",
  "onet-14654-monitor-program-performance-efficient-problem": "onet-14654-monitor-program-performance-efficient-problem",
  "onet-14658-identify-program-deviance-standards-suggest": "onet-14658-identify-program-deviance-standards-suggest",
  "onet-14661-perform-initial-debugging-reviewing-configuration": "onet-14661-perform-initial-debugging-reviewing-configuration",
  "onet-14663-evaluate-recommend-software-testing-bug": "onet-14663-evaluate-recommend-software-testing-bug",
  "onet-14683-design-conduct-hardware-software-tests": "onet-14683-design-conduct-hardware-software-tests",
  "onet-14686-research-test-verify-proper-functioning": "onet-14686-research-test-verify-proper-functioning",
  "onet-16061-test-evaluate-hardware-software-efficiency": "onet-16061-test-evaluate-hardware-software-efficiency",
  "onet-16220-write-review-execute-plans-testing": "onet-16220-write-review-execute-plans-testing",
  "onet-17718-test-new-updated-software-tools": "onet-17718-test-new-updated-software-tools",
  "onet-21669-develop-direct-software-testing-validation": "onet-21669-develop-direct-software-testing-validation",
  "onet-21730-document-design-code-test-geographic": "onet-21730-document-design-code-test-geographic"
}
REQ_FIELDS = {
  "junit-flaky-test-rollup": [
    "junit_runs",
    "max_flake_bps"
  ],
  "lcov-diff-coverage-gate": [
    "lcov_txt",
    "diff_hunks",
    "min_bps"
  ],
  "onet-14638-design-test-plans-scenarios-scripts": [
    "reqs_n",
    "cases_n",
    "auto_n",
    "uncov_n"
  ],
  "onet-14641-document-software-defects-bug-tracking": [
    "bugs_n",
    "repro_n",
    "sev1_n",
    "triage_n"
  ],
  "onet-14642-identify-analyze-document-problems-program": [
    "probs_n",
    "root_n",
    "open_n",
    "hrs_mttr"
  ],
  "onet-14643-monitor-bug-resolution-efforts-track": [
    "opened",
    "closed",
    "sla_hit",
    "reopen"
  ],
  "onet-14647-review-software-documentation-technical-accuracy": [
    "pages",
    "checked",
    "tech_er",
    "stale_p"
  ],
  "onet-14648-document-test-replicability-compliance-standards": [
    "runs_n",
    "matched",
    "seed_ok",
    "env_err"
  ],
  "onet-14650-update-automated-test-scripts-currency": [
    "scripts",
    "current",
    "broken",
    "skipped"
  ],
  "onet-14654-monitor-program-performance-efficient-problem": [
    "p95_ms",
    "slo_ms",
    "err_bps",
    "max_err"
  ],
  "onet-14658-identify-program-deviance-standards-suggest": [
    "checks",
    "pass_c",
    "devs_n",
    "crit_n"
  ],
  "onet-14661-perform-initial-debugging-reviewing-configuration": [
    "keys_n",
    "valid_k",
    "drift_k",
    "sec_err"
  ],
  "onet-14663-evaluate-recommend-software-testing-bug": [
    "tools_n",
    "score_t",
    "min_sc",
    "cost_u"
  ],
  "onet-14683-design-conduct-hardware-software-tests": [
    "tests",
    "pass_t",
    "hw_fail",
    "sw_fail"
  ],
  "onet-14686-research-test-verify-proper-functioning": [
    "feats",
    "ver_f",
    "reg_cnt",
    "cov_bps"
  ],
  "onet-16061-test-evaluate-hardware-software-efficiency": [
    "ops_s",
    "watts_v",
    "min_opw",
    "cpu_pct"
  ],
  "onet-16220-write-review-execute-plans-testing": [
    "cases",
    "exec_n",
    "pass_n",
    "block_n"
  ],
  "onet-17718-test-new-updated-software-tools": [
    "checks",
    "pass_n",
    "reg_n",
    "speed_p"
  ],
  "onet-21669-develop-direct-software-testing-validation": [
    "gates",
    "pass_g",
    "def_open",
    "cov_bps"
  ],
  "onet-21730-document-design-code-test-geographic": [
    "layers",
    "ver_l",
    "err_m",
    "max_m"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "junit-flaky-test-rollup": [
    "junit_runs",
    "max_flake_bps"
  ],
  "lcov-diff-coverage-gate": [
    "diff_hunks",
    "lcov_txt",
    "min_bps"
  ],
  "onet-14638-design-test-plans-scenarios-scripts": [
    "auto_n",
    "cases_n",
    "reqs_n",
    "uncov_n"
  ],
  "onet-14641-document-software-defects-bug-tracking": [
    "bugs_n",
    "repro_n",
    "sev1_n",
    "triage_n"
  ],
  "onet-14642-identify-analyze-document-problems-program": [
    "hrs_mttr",
    "open_n",
    "probs_n",
    "root_n"
  ],
  "onet-14643-monitor-bug-resolution-efforts-track": [
    "closed",
    "opened",
    "reopen",
    "sla_hit"
  ],
  "onet-14647-review-software-documentation-technical-accuracy": [
    "checked",
    "pages",
    "stale_p",
    "tech_er"
  ],
  "onet-14648-document-test-replicability-compliance-standards": [
    "env_err",
    "matched",
    "runs_n",
    "seed_ok"
  ],
  "onet-14650-update-automated-test-scripts-currency": [
    "broken",
    "current",
    "scripts",
    "skipped"
  ],
  "onet-14654-monitor-program-performance-efficient-problem": [
    "err_bps",
    "max_err",
    "p95_ms",
    "slo_ms"
  ],
  "onet-14658-identify-program-deviance-standards-suggest": [
    "checks",
    "crit_n",
    "devs_n",
    "pass_c"
  ],
  "onet-14661-perform-initial-debugging-reviewing-configuration": [
    "drift_k",
    "keys_n",
    "sec_err",
    "valid_k"
  ],
  "onet-14663-evaluate-recommend-software-testing-bug": [
    "cost_u",
    "min_sc",
    "score_t",
    "tools_n"
  ],
  "onet-14683-design-conduct-hardware-software-tests": [
    "hw_fail",
    "pass_t",
    "sw_fail",
    "tests"
  ],
  "onet-14686-research-test-verify-proper-functioning": [
    "cov_bps",
    "feats",
    "reg_cnt",
    "ver_f"
  ],
  "onet-16061-test-evaluate-hardware-software-efficiency": [
    "cpu_pct",
    "min_opw",
    "ops_s",
    "watts_v"
  ],
  "onet-16220-write-review-execute-plans-testing": [
    "block_n",
    "cases",
    "exec_n",
    "pass_n"
  ],
  "onet-17718-test-new-updated-software-tools": [
    "checks",
    "pass_n",
    "reg_n",
    "speed_p"
  ],
  "onet-21669-develop-direct-software-testing-validation": [
    "cov_bps",
    "def_open",
    "gates",
    "pass_g"
  ],
  "onet-21730-document-design-code-test-geographic": [
    "err_m",
    "layers",
    "max_m",
    "ver_l"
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
    ROUTES = {
        "jun_flk": "junit-flaky-test-rollup",
        "lcv_cov": "lcov-diff-coverage-gate",
        "tst_pln": "onet-14638-design-test-plans-scenarios-scripts",
        "bug_trk": "onet-14641-document-software-defects-bug-tracking",
        "prb_anl": "onet-14642-identify-analyze-document-problems-program",
    }

    def fn_check_jun(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        cap = u.int_in(d["max_flake_bps"], 0, 5000)
        txt = d["junit_runs"]
        if cap is None or type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        for ch in body:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        pairs = set()
        stats = {}
        rows = 0
        for item in body.split(";"):
            ent = item.strip()
            if not ent:
                return u.inv(tid, "bad_input")
            parts = ent.split("|")
            if len(parts) != 4:
                return u.inv(tid, "bad_input")
            row_d = {}
            for p in parts:
                idx = p.find("=")
                if idx <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = p[:idx].strip(), p[idx + 1:].strip()
                if not kk or not vv or kk in row_d:
                    return u.inv(tid, "bad_input")
                row_d[kk] = vv
            if set(row_d) != {"run", "name", "status", "ms"}:
                return u.inv(tid, "bad_input")
            rid, tname, stat, dur = row_d["run"], row_d["name"], row_d["status"], row_d["ms"]
            if len(rid) > 24 or any(not (c.isalnum() or c in "_-") for c in rid):
                return u.inv(tid, "bad_input")
            if len(tname) > 64 or any(not (c.isalnum() or c in "_.-") for c in tname):
                return u.inv(tid, "bad_input")
            if stat not in ("pass", "fail") or not u.digits(dur):
                return u.inv(tid, "bad_input")
            ms_v = int(dur)
            if ms_v > 3600000 or (rid, tname) in pairs:
                return u.inv(tid, "bad_input")
            pairs.add((rid, tname))
            rows += 1
            cur = stats.get(tname)
            if cur is None:
                stats[tname] = [1 if stat == "pass" else 0, 1 if stat == "fail" else 0, ms_v]
            else:
                if stat == "pass":
                    cur[0] += 1
                else:
                    cur[1] += 1
                if ms_v > cur[2]:
                    cur[2] = ms_v
        if rows < 1 or rows > 100:
            return u.inv(tid, "bad_input")
        flk = sorted(k for k, v in stats.items() if v[0] >= 1 and v[1] >= 1)
        hfail = sum(1 for v in stats.values() if v[0] == 0 and v[1] >= 1)
        rate = rhe(len(flk) * 10000, len(stats))
        best_t = None
        best_ms = -1
        for tname in sorted(stats):
            if stats[tname][2] > best_ms:
                best_ms = stats[tname][2]
                best_t = tname
        return {
            "task_id": tid,
            "status": "valid",
            "test_count": len(stats),
            "flaky_tests": flk,
            "hard_fail_cnt": hfail,
            "flaky_bps": rate,
            "slowest_test": best_t,
            "slowest_ms": best_ms,
            "suite_ok": (rate <= cap) and (hfail == 0),
        }

    def fn_check_lcv(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        floor_bps = u.int_in(d["min_bps"], 1000, 10000)
        if floor_bps is None:
            return u.inv(tid, "bad_input")
        def _clean(v):
            if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
                return None
            t = v.strip()
            if len(t) < 1 or len(t) > 2000:
                return None
            for ch in t:
                if ord(ch) < 32 or ord(ch) == 127:
                    return None
            return t
        l_s = _clean(d["lcov_txt"])
        d_s = _clean(d["diff_hunks"])
        if l_s is None or d_s is None:
            return u.inv(tid, "bad_input")
        hits_by_file = {}
        active = None
        rec_cnt = 0
        for part in l_s.split(";"):
            line = part.strip()
            if not line:
                return u.inv(tid, "bad_input")
            if line == "end_of_record":
                if active is None:
                    return u.inv(tid, "bad_input")
                active = None
                rec_cnt += 1
            elif line.startswith("SF="):
                if active is not None:
                    return u.inv(tid, "bad_input")
                fn = line[3:].strip()
                if not fn or len(fn) > 120 or any(c.isspace() for c in fn):
                    return u.inv(tid, "bad_input")
                active = fn
                if active not in hits_by_file:
                    hits_by_file[active] = {}
            elif line.startswith("DA="):
                if active is None:
                    return u.inv(tid, "bad_input")
                body = line[3:].strip()
                if "," not in body:
                    return u.inv(tid, "bad_input")
                p1, p2 = body.split(",", 1)
                if "," in p2:
                    return u.inv(tid, "bad_input")
                p1, p2 = p1.strip(), p2.strip()
                if not (u.digits(p1) and u.digits(p2)):
                    return u.inv(tid, "bad_input")
                lno, hcnt = int(p1), int(p2)
                if lno < 1 or lno > 100000 or hcnt > 10**7:
                    return u.inv(tid, "bad_input")
                hits_by_file[active][lno] = hits_by_file[active].get(lno, 0) + hcnt
            else:
                return u.inv(tid, "bad_input")
        if active is not None or rec_cnt < 1:
            return u.inv(tid, "bad_input")
        diff_set = set()
        for part in d_s.split(";"):
            rec = part.strip()
            if not rec:
                return u.inv(tid, "bad_input")
            bits = rec.split("|")
            if len(bits) != 2:
                return u.inv(tid, "bad_input")
            b0, b1 = bits[0].strip(), bits[1].strip()
            if not b0.startswith("file=") or not b1.startswith("lines="):
                return u.inv(tid, "bad_input")
            fname = b0[5:].strip()
            spec = b1[6:].strip()
            if not fname or len(fname) > 120 or any(c.isspace() for c in fname) or not spec:
                return u.inv(tid, "bad_input")
            for chunk in spec.split(","):
                ck = chunk.strip()
                if not ck:
                    return u.inv(tid, "bad_input")
                if "-" in ck:
                    lo_s, sep, hi_s = ck.partition("-")
                    if "-" in hi_s or not (u.digits(lo_s) and u.digits(hi_s)):
                        return u.inv(tid, "bad_input")
                    lo, hi = int(lo_s), int(hi_s)
                    if lo < 1 or hi < lo or hi > 100000 or (hi - lo) > 500:
                        return u.inv(tid, "bad_input")
                    for num in range(lo, hi + 1):
                        diff_set.add((fname, num))
                else:
                    if not u.digits(ck):
                        return u.inv(tid, "bad_input")
                    num = int(ck)
                    if num < 1 or num > 100000:
                        return u.inv(tid, "bad_input")
                    diff_set.add((fname, num))
        if not diff_set:
            return u.inv(tid, "bad_input")
        cov_n = 0
        for fn, ln in diff_set:
            if hits_by_file.get(fn, {}).get(ln, 0) >= 1:
                cov_n += 1
        chg_n = len(diff_set)
        bps = rhe(cov_n * 10000, chg_n)
        return {
            "task_id": tid,
            "status": "valid",
            "changed_lines": chg_n,
            "covered_lines": cov_n,
            "missed_lines": chg_n - cov_n,
            "cov_bps": bps,
            "gate_ok": bps >= floor_bps,
        }

    def fn_check_tpl(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["reqs_n"], 1, 50000)
        c = u.int_in(d["cases_n"], 1, 100000)
        a = u.int_in(d["auto_n"], 0, 100000)
        un = u.int_in(d["uncov_n"], 0, 50000)
        if any(v is None for v in (r, c, a, un)) or a > c or un > r:
            return u.inv(tid, "bad_input")
        rate = rhe(a * 10000, c)
        res = {"task_id": tid, "status": "valid"}
        res["auto_bps"] = rate
        res["cov_reqs"] = r - un
        res["plan_ok"] = (un == 0) and (rate >= 7000)
        return res

    def fn_check_bgt(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bugs_n"], 1, 50000)
        r = u.int_in(d["repro_n"], 0, 50000)
        s = u.int_in(d["sev1_n"], 0, 5000)
        t = u.int_in(d["triage_n"], 0, 50000)
        if any(v is None for v in (b, r, s, t)) or r > b or t > b or s > b:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["repro_bps"] = rhe(r * 10000, b)
        out["untriaged"] = b - t
        out["triage_ok"] = (t == b) and (s == 0)
        return out

    def fn_check_prb(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["probs_n"], 1, 50000)
        r = u.int_in(d["root_n"], 0, 50000)
        o = u.int_in(d["open_n"], 0, 50000)
        h = u.int_in(d["hrs_mttr"], 1, 5000)
        if any(v is None for v in (p, r, o, h)) or r > p or o > p:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["root_bps"] = rhe(r * 10000, p)
        res["closed_n"] = p - o
        res["rca_ok"] = (r == p) and (h <= 24)
        return res

    CHECK_FNS = {
        "junit-flaky-test-rollup": fn_check_jun,
        "lcov-diff-coverage-gate": fn_check_lcv,
        "onet-14638-design-test-plans-scenarios-scripts": fn_check_tpl,
        "onet-14641-document-software-defects-bug-tracking": fn_check_bgt,
        "onet-14642-identify-analyze-document-problems-program": fn_check_prb,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "bug_res": "onet-14643-monitor-bug-resolution-efforts-track",
        "doc_acc": "onet-14647-review-software-documentation-technical-accuracy",
        "tst_rep": "onet-14648-document-test-replicability-compliance-standards",
        "aut_cur": "onet-14650-update-automated-test-scripts-currency",
        "prg_prf": "onet-14654-monitor-program-performance-efficient-problem",
    }

    def fn_check_bgr(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["opened"], 1, 50000)
        c = u.int_in(d["closed"], 0, 50000)
        s = u.int_in(d["sla_hit"], 0, 50000)
        r = u.int_in(d["reopen"], 0, 50000)
        if any(v is None for v in (o, c, s, r)) or s > c or r > c:
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, c) if c > 0 else 0
        res = {"task_id": tid, "status": "valid"}
        res["net_delta"] = o - c
        res["sla_bps"] = rate
        res["res_ok"] = (c >= o) and (rate >= 9000) and (r == 0)
        return res

    def fn_check_dac(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pages"], 1, 50000)
        c = u.int_in(d["checked"], 0, 50000)
        t = u.int_in(d["tech_er"], 0, 50000)
        s = u.int_in(d["stale_p"], 0, 50000)
        if any(v is None for v in (p, c, t, s)) or c > p:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["chk_bps"] = rhe(c * 10000, p)
        out["issues"] = s + t
        out["doc_ok"] = (c == p) and (t == 0) and (s == 0)
        return out

    def fn_check_trp(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["runs_n"], 1, 50000)
        m = u.int_in(d["matched"], 0, 50000)
        s = u.int_in(d["seed_ok"], 0, 50000)
        e = u.int_in(d["env_err"], 0, 50000)
        if any(v is None for v in (r, m, s, e)) or m > r or s > r:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["match_bps"] = rhe(m * 10000, r)
        res["drift_n"] = r - m
        res["rep_ok"] = (m == r) and (s == r) and (e == 0)
        return res

    def fn_check_cur(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["scripts"], 1, 50000)
        c = u.int_in(d["current"], 0, 50000)
        b = u.int_in(d["broken"], 0, 50000)
        k = u.int_in(d["skipped"], 0, 50000)
        if any(v is None for v in (s, c, b, k)) or c + b + k != s:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["curr_bps"] = rhe(c * 10000, s)
        out["bad_cnt"] = k + b
        out["suite_fresh"] = (b == 0) and (k == 0)
        return out

    def fn_check_prf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["p95_ms"], 1, 60000)
        s = u.int_in(d["slo_ms"], 1, 60000)
        e = u.int_in(d["err_bps"], 0, 10000)
        m = u.int_in(d["max_err"], 1, 10000)
        if any(v is None for v in (p, s, e, m)):
            return u.inv(tid, "bad_input")
        dl = s - p
        de = m - e
        res = {"task_id": tid, "status": "valid"}
        res["lat_margin"] = dl
        res["err_margin"] = de
        res["slo_ok"] = (p <= s) and (e <= m)
        return res

    CHECK_FNS = {
        "onet-14643-monitor-bug-resolution-efforts-track": fn_check_bgr,
        "onet-14647-review-software-documentation-technical-accuracy": fn_check_dac,
        "onet-14648-document-test-replicability-compliance-standards": fn_check_trp,
        "onet-14650-update-automated-test-scripts-currency": fn_check_cur,
        "onet-14654-monitor-program-performance-efficient-problem": fn_check_prf,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "prg_dev": "onet-14658-identify-program-deviance-standards-suggest",
        "cfg_dbg": "onet-14661-perform-initial-debugging-reviewing-configuration",
        "tst_evl": "onet-14663-evaluate-recommend-software-testing-bug",
        "hws_tst": "onet-14683-design-conduct-hardware-software-tests",
        "ver_fnc": "onet-14686-research-test-verify-proper-functioning",
    }

    def fn_check_dev(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["checks"], 1, 50000)
        p = u.int_in(d["pass_c"], 0, 50000)
        dv = u.int_in(d["devs_n"], 0, 50000)
        cr = u.int_in(d["crit_n"], 0, 50000)
        if any(v is None for v in (c, p, dv, cr)) or p + dv != c or cr > dv:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["pass_bps"] = rhe(p * 10000, c)
        res["dev_cnt"] = dv
        res["std_ok"] = (dv == 0) and (cr == 0)
        return res

    def fn_check_cfg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        k = u.int_in(d["keys_n"], 1, 50000)
        v = u.int_in(d["valid_k"], 0, 50000)
        dr = u.int_in(d["drift_k"], 0, 50000)
        s = u.int_in(d["sec_err"], 0, 50000)
        if any(x is None for x in (k, v, dr, s)) or v + dr != k:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["valid_bps"] = rhe(v * 10000, k)
        out["drift_cnt"] = dr
        out["cfg_ok"] = (dr == 0) and (s == 0)
        return out

    def fn_check_tev(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tools_n"], 1, 500)
        s = u.int_in(d["score_t"], 0, 100)
        m = u.int_in(d["min_sc"], 1, 100)
        c = u.int_in(d["cost_u"], 0, 10**6)
        if any(v is None for v in (t, s, m, c)):
            return u.inv(tid, "bad_input")
        diff = s - m
        res = {"task_id": tid, "status": "valid"}
        res["sc_margin"] = diff
        res["cost_per_pt"] = rhe(c, s) if s > 0 else 0
        res["rec_ok"] = s >= m
        return res

    def fn_check_hws(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tests"], 1, 50000)
        p = u.int_in(d["pass_t"], 0, 50000)
        h = u.int_in(d["hw_fail"], 0, 50000)
        s = u.int_in(d["sw_fail"], 0, 50000)
        if any(v is None for v in (t, p, h, s)) or p + h + s != t:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["pass_bps"] = rhe(p * 10000, t)
        out["fail_tot"] = s + h
        out["sys_ok"] = (h == 0) and (s == 0)
        return out

    def fn_check_vfn(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["feats"], 1, 5000)
        v = u.int_in(d["ver_f"], 0, 5000)
        r = u.int_in(d["reg_cnt"], 0, 5000)
        c = u.int_in(d["cov_bps"], 0, 10000)
        if any(x is None for x in (f, v, r, c)) or v > f:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["ver_bps"] = rhe(v * 10000, f)
        res["unver_f"] = f - v
        res["func_ok"] = (v == f) and (r == 0) and (c >= 8000)
        return res

    CHECK_FNS = {
        "onet-14658-identify-program-deviance-standards-suggest": fn_check_dev,
        "onet-14661-perform-initial-debugging-reviewing-configuration": fn_check_cfg,
        "onet-14663-evaluate-recommend-software-testing-bug": fn_check_tev,
        "onet-14683-design-conduct-hardware-software-tests": fn_check_hws,
        "onet-14686-research-test-verify-proper-functioning": fn_check_vfn,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "hws_eff": "onet-16061-test-evaluate-hardware-software-efficiency",
        "exe_pln": "onet-16220-write-review-execute-plans-testing",
        "new_tol": "onet-17718-test-new-updated-software-tools",
        "dir_val": "onet-21669-develop-direct-software-testing-validation",
        "geo_tst": "onet-21730-document-design-code-test-geographic",
    }

    def fn_check_eff(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["ops_s"], 1, 10**7)
        w = u.int_in(d["watts_v"], 1, 10000)
        m = u.int_in(d["min_opw"], 1, 10**6)
        c = u.int_in(d["cpu_pct"], 1, 100)
        if any(v is None for v in (o, w, m, c)):
            return u.inv(tid, "bad_input")
        rat = rhe(o, w)
        res = {"task_id": tid, "status": "valid"}
        res["ops_per_w"] = rat
        res["opw_margin"] = rat - m
        res["eff_ok"] = (rat >= m) and (c <= 85)
        return res

    def fn_check_xpl(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cases"], 1, 50000)
        e = u.int_in(d["exec_n"], 0, 50000)
        p = u.int_in(d["pass_n"], 0, 50000)
        b = u.int_in(d["block_n"], 0, 50000)
        if any(v is None for v in (c, e, p, b)) or e + b > c or p > e:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["pass_bps"] = rhe(p * 10000, c)
        out["fail_n"] = e - p
        out["run_ok"] = (p == c) and (b == 0)
        return out

    def fn_check_ntl(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["checks"], 1, 50000)
        p = u.int_in(d["pass_n"], 0, 50000)
        r = u.int_in(d["reg_n"], 0, 50000)
        s = u.int_in(d["speed_p"], 10, 500)
        if any(v is None for v in (c, p, r, s)) or p > c:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["pass_bps"] = rhe(p * 10000, c)
        res["fail_n"] = c - p
        res["adopt_ok"] = (p == c) and (r == 0) and (s >= 100)
        return res

    def fn_check_val(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["gates"], 1, 500)
        p = u.int_in(d["pass_g"], 0, 500)
        df = u.int_in(d["def_open"], 0, 50000)
        c = u.int_in(d["cov_bps"], 0, 10000)
        if any(v is None for v in (g, p, df, c)) or p > g:
            return u.inv(tid, "bad_input")
        out = {"task_id": tid, "status": "valid"}
        out["gate_bps"] = rhe(p * 10000, g)
        out["rem_gates"] = g - p
        out["rel_ok"] = (p == g) and (df == 0) and (c >= 8500)
        return out

    def fn_check_gts(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["layers"], 1, 5000)
        v = u.int_in(d["ver_l"], 0, 5000)
        e = u.int_in(d["err_m"], 0, 5000)
        m = u.int_in(d["max_m"], 1, 5000)
        if any(x is None for x in (l, v, e, m)) or v > l:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["ver_bps"] = rhe(v * 10000, l)
        res["acc_margin"] = m - e
        res["gis_ok"] = (v == l) and (e <= m)
        return res

    CHECK_FNS = {
        "onet-16061-test-evaluate-hardware-software-efficiency": fn_check_eff,
        "onet-16220-write-review-execute-plans-testing": fn_check_xpl,
        "onet-17718-test-new-updated-software-tools": fn_check_ntl,
        "onet-21669-develop-direct-software-testing-validation": fn_check_val,
        "onet-21730-document-design-code-test-geographic": fn_check_gts,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Multi-run CI JUnit XML logs to exact flake-rate & slowest-test table": "junit-flaky-test-rollup",
  "LCOV coverage report + git diff hunks to changed-line coverage %": "lcov-diff-coverage-gate",
  "Design test plans, scenarios, scripts, or procedures": "onet-14638-design-test-plans-scenarios-scripts",
  "Document software defects, using a bug tracking system, and report defects to software developers": "onet-14641-document-software-defects-bug-tracking",
  "Identify, analyze, and document problems with program function, output, online screen, or content": "onet-14642-identify-analyze-document-problems-program",
  "Monitor bug resolution efforts and track successes": "onet-14643-monitor-bug-resolution-efforts-track",
  "Review software documentation to ensure technical accuracy, compliance, or completeness, or to mitigate risks": "onet-14647-review-software-documentation-technical-accuracy",
  "Document test procedures to ensure replicability and compliance with standards": "onet-14648-document-test-replicability-compliance-standards",
  "Update automated test scripts to ensure currency": "onet-14650-update-automated-test-scripts-currency",
  "Monitor program performance to ensure efficient and problem-free operations": "onet-14654-monitor-program-performance-efficient-problem",
  "Identify program deviance from standards, and suggest modifications to ensure compliance": "onet-14658-identify-program-deviance-standards-suggest",
  "Perform initial debugging procedures by reviewing configuration files, logs": "onet-14661-perform-initial-debugging-reviewing-configuration",
  "Evaluate or recommend software for testing or bug tracking": "onet-14663-evaluate-recommend-software-testing-bug",
  "Design and conduct hardware or software tests": "onet-14683-design-conduct-hardware-software-tests",
  "Research, test, or verify proper functioning of software patches and fixes": "onet-14686-research-test-verify-proper-functioning",
  "Test and evaluate hardware and software to determine efficiency, reliability": "onet-16061-test-evaluate-hardware-software-efficiency",
  "Write, review, or execute plans for testing new or established document management systems": "onet-16220-write-review-execute-plans-testing",
  "Test new or updated software or tools and provide feedback to developers": "onet-17718-test-new-updated-software-tools",
  "Develop or direct software system testing or validation procedures, programming, or documentation": "onet-21669-develop-direct-software-testing-validation",
  "Document, design, code, or test Geographic Information Systems (GIS) models, internet mapping solutions": "onet-21730-document-design-code-test-geographic"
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
