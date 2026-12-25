#!/usr/bin/env python3
"""Deterministic renderer for junit-flaky-test-rollup."""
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
import sys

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

    def fn_render_jun(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["junit_runs"]
        mb = u.int_in(d["max_flake_bps"], 0, 5000)
        if mb is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
            return u.inv(tid, "bad_input")
        seen_pairs = set()
        by_test = {}
        cnt = 0
        for seg in s.split(";"):
            rec = seg.strip()
            if not rec:
                return u.inv(tid, "bad_input")
            kv = {}
            cols = rec.split("|")
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            for col in cols:
                if "=" not in col:
                    return u.inv(tid, "bad_input")
                k, v = col.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"run", "name", "status", "ms"}:
                return u.inv(tid, "bad_input")
            rn, nm, st, ms_s = kv["run"], kv["name"], kv["status"], kv["ms"]
            if len(rn) > 24 or any(not (c.isalnum() or c in "_-") for c in rn):
                return u.inv(tid, "bad_input")
            if len(nm) > 64 or any(not (c.isalnum() or c in "_.-") for c in nm):
                return u.inv(tid, "bad_input")
            if st not in ("pass", "fail") or not u.digits(ms_s):
                return u.inv(tid, "bad_input")
            ms = int(ms_s)
            if ms > 3600000 or (rn, nm) in seen_pairs:
                return u.inv(tid, "bad_input")
            seen_pairs.add((rn, nm))
            cnt += 1
            info = by_test.setdefault(nm, [0, 0, 0])
            if st == "pass":
                info[0] += 1
            else:
                info[1] += 1
            if ms > info[2]:
                info[2] = ms
        if not (1 <= cnt <= 100):
            return u.inv(tid, "bad_input")
        flaky = sorted(nm for nm, v in by_test.items() if v[0] > 0 and v[1] > 0)
        hard_f = sum(1 for v in by_test.values() if v[0] == 0 and v[1] > 0)
        fbps = u.div_he(len(flaky) * 10000, len(by_test))
        slow_nm, slow_ms = min(by_test.items(), key=lambda kv: (-kv[1][2], kv[0]))
        return {
            "task_id": tid,
            "status": "valid",
            "test_count": len(by_test),
            "flaky_tests": flaky,
            "hard_fail_cnt": hard_f,
            "flaky_bps": fbps,
            "slowest_test": slow_nm,
            "slowest_ms": slow_ms[2],
            "suite_ok": fbps <= mb and hard_f == 0,
        }

    def fn_render_lcv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mb = u.int_in(d["min_bps"], 1000, 10000)
        lt = d["lcov_txt"]
        dh = d["diff_hunks"]
        if mb is None:
            return u.inv(tid, "bad_input")
        for v in (lt, dh):
            if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
                return u.inv(tid, "bad_input")
            st = v.strip()
            if not st or len(st) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in st):
                return u.inv(tid, "bad_input")
        cov = {}
        cur_f = None
        blocks = 0
        for seg in lt.strip().split(";"):
            tok = seg.strip()
            if not tok:
                return u.inv(tid, "bad_input")
            if tok.startswith("SF="):
                if cur_f is not None:
                    return u.inv(tid, "bad_input")
                fp = tok[3:].strip()
                if not fp or len(fp) > 120 or any(c.isspace() for c in fp):
                    return u.inv(tid, "bad_input")
                cur_f = fp
                cov.setdefault(cur_f, {})
            elif tok.startswith("DA="):
                if cur_f is None:
                    return u.inv(tid, "bad_input")
                pair = tok[3:].strip().split(",")
                if len(pair) != 2 or not u.digits(pair[0].strip()) or not u.digits(pair[1].strip()):
                    return u.inv(tid, "bad_input")
                ln_no, hits = int(pair[0].strip()), int(pair[1].strip())
                if not (1 <= ln_no <= 100000 and 0 <= hits <= 10**7):
                    return u.inv(tid, "bad_input")
                cov[cur_f][ln_no] = cov[cur_f].get(ln_no, 0) + hits
            elif tok == "end_of_record":
                if cur_f is None:
                    return u.inv(tid, "bad_input")
                cur_f = None
                blocks += 1
            else:
                return u.inv(tid, "bad_input")
        if cur_f is not None or blocks < 1:
            return u.inv(tid, "bad_input")
        changed = set()
        for seg in dh.strip().split(";"):
            ent = seg.strip()
            if not ent:
                return u.inv(tid, "bad_input")
            cols = ent.split("|")
            if len(cols) != 2 or not cols[0].strip().startswith("file=") or not cols[1].strip().startswith("lines="):
                return u.inv(tid, "bad_input")
            fp = cols[0].strip()[5:].strip()
            lns = cols[1].strip()[6:].strip()
            if not fp or not lns or len(fp) > 120 or any(c.isspace() for c in fp):
                return u.inv(tid, "bad_input")
            for rng_s in lns.split(","):
                tok = rng_s.strip()
                if not tok:
                    return u.inv(tid, "bad_input")
                if "-" in tok:
                    ab = tok.split("-")
                    if len(ab) != 2 or not u.digits(ab[0]) or not u.digits(ab[1]):
                        return u.inv(tid, "bad_input")
                    a, b = int(ab[0]), int(ab[1])
                    if not (1 <= a <= b <= 100000 and b - a <= 500):
                        return u.inv(tid, "bad_input")
                    for n in range(a, b + 1):
                        changed.add((fp, n))
                else:
                    if not u.digits(tok):
                        return u.inv(tid, "bad_input")
                    n = int(tok)
                    if not (1 <= n <= 100000):
                        return u.inv(tid, "bad_input")
                    changed.add((fp, n))
        if not changed:
            return u.inv(tid, "bad_input")
        hit = sum(1 for fp, ln in changed if cov.get(fp, {}).get(ln, 0) > 0)
        tot = len(changed)
        cbps = u.div_he(hit * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "changed_lines": tot,
            "covered_lines": hit,
            "missed_lines": tot - hit,
            "cov_bps": cbps,
            "gate_ok": cbps >= mb,
        }

    def fn_render_tpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs_n"], 1, 50000)
        cs = u.int_in(d["cases_n"], 1, 100000)
        au = u.int_in(d["auto_n"], 0, 100000)
        un = u.int_in(d["uncov_n"], 0, 50000)
        if None in (rq, cs, au, un) or au > cs or un > rq:
            return u.inv(tid, "bad_input")
        abps = u.div_he(au * 10000, cs)
        return {
            "task_id": tid,
            "status": "valid",
            "auto_bps": abps,
            "cov_reqs": rq - un,
            "plan_ok": un == 0 and abps >= 7000,
        }

    def fn_render_bgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bg = u.int_in(d["bugs_n"], 1, 50000)
        rp = u.int_in(d["repro_n"], 0, 50000)
        s1 = u.int_in(d["sev1_n"], 0, 5000)
        tr = u.int_in(d["triage_n"], 0, 50000)
        if None in (bg, rp, s1, tr) or rp > bg or tr > bg or s1 > bg:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rp * 10000, bg)
        return {
            "task_id": tid,
            "status": "valid",
            "repro_bps": rbps,
            "untriaged": bg - tr,
            "triage_ok": tr == bg and s1 == 0,
        }

    def fn_render_prb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pb = u.int_in(d["probs_n"], 1, 50000)
        rt = u.int_in(d["root_n"], 0, 50000)
        op = u.int_in(d["open_n"], 0, 50000)
        hm = u.int_in(d["hrs_mttr"], 1, 5000)
        if None in (pb, rt, op, hm) or rt > pb or op > pb:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rt * 10000, pb)
        return {
            "task_id": tid,
            "status": "valid",
            "root_bps": rbps,
            "closed_n": pb - op,
            "rca_ok": rt == pb and hm <= 24,
        }

    RENDER_FNS = {
        "junit-flaky-test-rollup": fn_render_jun,
        "lcov-diff-coverage-gate": fn_render_lcv,
        "onet-14638-design-test-plans-scenarios-scripts": fn_render_tpl,
        "onet-14641-document-software-defects-bug-tracking": fn_render_bgt,
        "onet-14642-identify-analyze-document-problems-program": fn_render_prb,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "bug_res": "onet-14643-monitor-bug-resolution-efforts-track",
        "doc_acc": "onet-14647-review-software-documentation-technical-accuracy",
        "tst_rep": "onet-14648-document-test-replicability-compliance-standards",
        "aut_cur": "onet-14650-update-automated-test-scripts-currency",
        "prg_prf": "onet-14654-monitor-program-performance-efficient-problem",
    }

    def fn_render_bgr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["opened"], 1, 50000)
        cl = u.int_in(d["closed"], 0, 50000)
        sh = u.int_in(d["sla_hit"], 0, 50000)
        ro = u.int_in(d["reopen"], 0, 50000)
        if None in (op, cl, sh, ro) or sh > cl or ro > cl:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sh * 10000, cl) if cl > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "net_delta": op - cl,
            "sla_bps": sbps,
            "res_ok": cl >= op and sbps >= 9000 and ro == 0,
        }

    def fn_render_dac(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pg = u.int_in(d["pages"], 1, 50000)
        ck = u.int_in(d["checked"], 0, 50000)
        te = u.int_in(d["tech_er"], 0, 50000)
        sp = u.int_in(d["stale_p"], 0, 50000)
        if None in (pg, ck, te, sp) or ck > pg:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ck * 10000, pg)
        return {
            "task_id": tid,
            "status": "valid",
            "chk_bps": cbps,
            "issues": te + sp,
            "doc_ok": ck == pg and te == 0 and sp == 0,
        }

    def fn_render_trp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["runs_n"], 1, 50000)
        mt = u.int_in(d["matched"], 0, 50000)
        so = u.int_in(d["seed_ok"], 0, 50000)
        ee = u.int_in(d["env_err"], 0, 50000)
        if None in (rn, mt, so, ee) or mt > rn or so > rn:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mt * 10000, rn)
        return {
            "task_id": tid,
            "status": "valid",
            "match_bps": mbps,
            "drift_n": rn - mt,
            "rep_ok": mt == rn and so == rn and ee == 0,
        }

    def fn_render_cur(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sc = u.int_in(d["scripts"], 1, 50000)
        cr = u.int_in(d["current"], 0, 50000)
        br = u.int_in(d["broken"], 0, 50000)
        sk = u.int_in(d["skipped"], 0, 50000)
        if None in (sc, cr, br, sk) or cr + br + sk != sc:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(cr * 10000, sc)
        return {
            "task_id": tid,
            "status": "valid",
            "curr_bps": cbps,
            "bad_cnt": br + sk,
            "suite_fresh": br == 0 and sk == 0,
        }

    def fn_render_prf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        p9 = u.int_in(d["p95_ms"], 1, 60000)
        sl = u.int_in(d["slo_ms"], 1, 60000)
        eb = u.int_in(d["err_bps"], 0, 10000)
        me = u.int_in(d["max_err"], 1, 10000)
        if None in (p9, sl, eb, me):
            return u.inv(tid, "bad_input")
        lm = sl - p9
        em = me - eb
        return {
            "task_id": tid,
            "status": "valid",
            "lat_margin": lm,
            "err_margin": em,
            "slo_ok": lm >= 0 and em >= 0,
        }

    RENDER_FNS = {
        "onet-14643-monitor-bug-resolution-efforts-track": fn_render_bgr,
        "onet-14647-review-software-documentation-technical-accuracy": fn_render_dac,
        "onet-14648-document-test-replicability-compliance-standards": fn_render_trp,
        "onet-14650-update-automated-test-scripts-currency": fn_render_cur,
        "onet-14654-monitor-program-performance-efficient-problem": fn_render_prf,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "prg_dev": "onet-14658-identify-program-deviance-standards-suggest",
        "cfg_dbg": "onet-14661-perform-initial-debugging-reviewing-configuration",
        "tst_evl": "onet-14663-evaluate-recommend-software-testing-bug",
        "hws_tst": "onet-14683-design-conduct-hardware-software-tests",
        "ver_fnc": "onet-14686-research-test-verify-proper-functioning",
    }

    def fn_render_dev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ck = u.int_in(d["checks"], 1, 50000)
        pc = u.int_in(d["pass_c"], 0, 50000)
        dv = u.int_in(d["devs_n"], 0, 50000)
        cr = u.int_in(d["crit_n"], 0, 50000)
        if None in (ck, pc, dv, cr) or pc + dv != ck or cr > dv:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pc * 10000, ck)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "dev_cnt": dv,
            "std_ok": dv == 0 and cr == 0,
        }

    def fn_render_cfg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        kn = u.int_in(d["keys_n"], 1, 50000)
        vk = u.int_in(d["valid_k"], 0, 50000)
        dk = u.int_in(d["drift_k"], 0, 50000)
        se = u.int_in(d["sec_err"], 0, 50000)
        if None in (kn, vk, dk, se) or vk + dk != kn:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vk * 10000, kn)
        return {
            "task_id": tid,
            "status": "valid",
            "valid_bps": vbps,
            "drift_cnt": dk,
            "cfg_ok": dk == 0 and se == 0,
        }

    def fn_render_tev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tools_n"], 1, 500)
        st = u.int_in(d["score_t"], 0, 100)
        ms = u.int_in(d["min_sc"], 1, 100)
        cu = u.int_in(d["cost_u"], 0, 10**6)
        if None in (tn, st, ms, cu):
            return u.inv(tid, "bad_input")
        mg = st - ms
        return {
            "task_id": tid,
            "status": "valid",
            "sc_margin": mg,
            "cost_per_pt": u.div_he(cu, st) if st > 0 else 0,
            "rec_ok": mg >= 0,
        }

    def fn_render_hws(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ts = u.int_in(d["tests"], 1, 50000)
        pt = u.int_in(d["pass_t"], 0, 50000)
        hf = u.int_in(d["hw_fail"], 0, 50000)
        sf = u.int_in(d["sw_fail"], 0, 50000)
        if None in (ts, pt, hf, sf) or pt + hf + sf != ts:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pt * 10000, ts)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "fail_tot": hf + sf,
            "sys_ok": hf == 0 and sf == 0,
        }

    def fn_render_vfn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["feats"], 1, 5000)
        vf = u.int_in(d["ver_f"], 0, 5000)
        rc = u.int_in(d["reg_cnt"], 0, 5000)
        cb = u.int_in(d["cov_bps"], 0, 10000)
        if None in (ft, vf, rc, cb) or vf > ft:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vf * 10000, ft)
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "unver_f": ft - vf,
            "func_ok": vf == ft and rc == 0 and cb >= 8000,
        }

    RENDER_FNS = {
        "onet-14658-identify-program-deviance-standards-suggest": fn_render_dev,
        "onet-14661-perform-initial-debugging-reviewing-configuration": fn_render_cfg,
        "onet-14663-evaluate-recommend-software-testing-bug": fn_render_tev,
        "onet-14683-design-conduct-hardware-software-tests": fn_render_hws,
        "onet-14686-research-test-verify-proper-functioning": fn_render_vfn,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "hws_eff": "onet-16061-test-evaluate-hardware-software-efficiency",
        "exe_pln": "onet-16220-write-review-execute-plans-testing",
        "new_tol": "onet-17718-test-new-updated-software-tools",
        "dir_val": "onet-21669-develop-direct-software-testing-validation",
        "geo_tst": "onet-21730-document-design-code-test-geographic",
    }

    def fn_render_eff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        op = u.int_in(d["ops_s"], 1, 10**7)
        wt = u.int_in(d["watts_v"], 1, 10000)
        mo = u.int_in(d["min_opw"], 1, 10**6)
        cp = u.int_in(d["cpu_pct"], 1, 100)
        if None in (op, wt, mo, cp):
            return u.inv(tid, "bad_input")
        ow = u.div_he(op, wt)
        return {
            "task_id": tid,
            "status": "valid",
            "ops_per_w": ow,
            "opw_margin": ow - mo,
            "eff_ok": ow >= mo and cp <= 85,
        }

    def fn_render_xpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cases"], 1, 50000)
        ex = u.int_in(d["exec_n"], 0, 50000)
        ps = u.int_in(d["pass_n"], 0, 50000)
        bk = u.int_in(d["block_n"], 0, 50000)
        if None in (cs, ex, ps, bk) or ex + bk > cs or ps > ex:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(ps * 10000, cs)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "fail_n": ex - ps,
            "run_ok": ps == cs and bk == 0,
        }

    def fn_render_ntl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ck = u.int_in(d["checks"], 1, 50000)
        ps = u.int_in(d["pass_n"], 0, 50000)
        rg = u.int_in(d["reg_n"], 0, 50000)
        sp = u.int_in(d["speed_p"], 10, 500)
        if None in (ck, ps, rg, sp) or ps > ck:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(ps * 10000, ck)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "fail_n": ck - ps,
            "adopt_ok": ps == ck and rg == 0 and sp >= 100,
        }

    def fn_render_val(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gt = u.int_in(d["gates"], 1, 500)
        pg = u.int_in(d["pass_g"], 0, 500)
        df = u.int_in(d["def_open"], 0, 50000)
        cb = u.int_in(d["cov_bps"], 0, 10000)
        if None in (gt, pg, df, cb) or pg > gt:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(pg * 10000, gt)
        return {
            "task_id": tid,
            "status": "valid",
            "gate_bps": gbps,
            "rem_gates": gt - pg,
            "rel_ok": pg == gt and df == 0 and cb >= 8500,
        }

    def fn_render_gts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ly = u.int_in(d["layers"], 1, 5000)
        vl = u.int_in(d["ver_l"], 0, 5000)
        em = u.int_in(d["err_m"], 0, 5000)
        mm = u.int_in(d["max_m"], 1, 5000)
        if None in (ly, vl, em, mm) or vl > ly:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vl * 10000, ly)
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "acc_margin": mm - em,
            "gis_ok": vl == ly and em <= mm,
        }

    RENDER_FNS = {
        "onet-16061-test-evaluate-hardware-software-efficiency": fn_render_eff,
        "onet-16220-write-review-execute-plans-testing": fn_render_xpl,
        "onet-17718-test-new-updated-software-tools": fn_render_ntl,
        "onet-21669-develop-direct-software-testing-validation": fn_render_val,
        "onet-21730-document-design-code-test-geographic": fn_render_gts,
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
