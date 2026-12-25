#!/usr/bin/env python3
"""Clean-room independent verifier for onet-21805-write-technical-summaries-report-findings."""
from __future__ import annotations
from datetime import date
import json
import re
from typing import Any

_PIPE_SHELL_RE = re.compile(r"\|\s*(?:sh|bash|dash|zsh)\b")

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
  "onet-21805-write-technical-summaries-report-findings": "onet-21805-write-technical-summaries-report-findings",
  "onet-21808-design-deploy-blockchain-design-patterns": "onet-21808-design-deploy-blockchain-design-patterns",
  "onet-21813-specifications-implement-logging": "onet-21813-specifications-implement-logging",
  "onet-21814-develop-maintainable-code-base-object": "onet-21814-develop-maintainable-code-base-object",
  "onet-3472-computer-software-hardware-set-alter": "onet-3472-computer-software-hardware-set-alter",
  "onet-3478-review-analyze-computer-printouts-performance": "onet-3478-review-analyze-computer-printouts-performance",
  "onet-3480-read-manuals-periodicals-technical-reports": "onet-3480-read-manuals-periodicals-technical-reports",
  "onet-3482-use-computer-analysis-solution-business": "onet-3482-use-computer-analysis-solution-business",
  "onet-3483-prepare-cost-benefit-return-investment": "onet-3483-prepare-cost-benefit-return-investment",
  "onet-7384-prepare-management-reports-defining-evaluating": "onet-7384-prepare-management-reports-defining-evaluating",
  "onet-7390-develop-business-methods-accounting-file": "onet-7390-develop-business-methods-accounting-file",
  "openapi-curl-examples": "openapi-curl-examples",
  "openapi-endpoint-stub": "openapi-endpoint-stub",
  "package-scripts-audit": "package-scripts-audit",
  "protobuf-from-json": "protobuf-from-json",
  "pure-unit-tests": "pure-unit-tests",
  "pydantic-model-gen": "pydantic-model-gen",
  "pyproject-pep621-lint": "pyproject-pep621-lint",
  "regex-builder": "regex-builder",
  "regex-test-matrix": "regex-test-matrix"
}
REQ_FIELDS = {
  "onet-21805-write-technical-summaries-report-findings": [
    "findings",
    "summ_ok",
    "evd_link",
    "rev_ok"
  ],
  "onet-21808-design-deploy-blockchain-design-patterns": [
    "tx_cnt",
    "signed_t",
    "quorum_n",
    "nodes_n"
  ],
  "onet-21813-specifications-implement-logging": [
    "services",
    "struct_l",
    "ret_days",
    "min_days"
  ],
  "onet-21814-develop-maintainable-code-base-object": [
    "classes",
    "solid_ok",
    "max_dep",
    "cap_dep"
  ],
  "onet-3472-computer-software-hardware-set-alter": [
    "nodes",
    "ram_gb",
    "min_gb",
    "os_ok"
  ],
  "onet-3478-review-analyze-computer-printouts-performance": [
    "traces",
    "hotspots",
    "fixed_h",
    "p95_ms"
  ],
  "onet-3480-read-manuals-periodicals-technical-reports": [
    "reports",
    "digests",
    "hrs_log",
    "quota_r"
  ],
  "onet-3482-use-computer-analysis-solution-business": [
    "datasets",
    "modeled",
    "acc_bps",
    "min_bps"
  ],
  "onet-3483-prepare-cost-benefit-return-investment": [
    "ben_k",
    "cost_k",
    "yrs_n",
    "min_roi"
  ],
  "onet-7384-prepare-management-reports-defining-evaluating": [
    "probs",
    "eval_ok",
    "recs_ok",
    "exec_ok"
  ],
  "onet-7390-develop-business-methods-accounting-file": [
    "ledgers",
    "recon_ok",
    "rules_n",
    "err_cnt"
  ],
  "openapi-curl-examples": [
    "op_spec"
  ],
  "openapi-endpoint-stub": [
    "route_spec"
  ],
  "package-scripts-audit": [
    "scripts_spec"
  ],
  "protobuf-from-json": [
    "fields",
    "typed_ok",
    "tag_uniq",
    "msgs_n"
  ],
  "pure-unit-tests": [
    "funcs",
    "edge_cnt",
    "pass_cnt",
    "br_bps"
  ],
  "pydantic-model-gen": [
    "fields",
    "typed_f",
    "strict_f",
    "models_n"
  ],
  "pyproject-pep621-lint": [
    "pyproject_spec"
  ],
  "regex-builder": [
    "pos_ex",
    "pos_hit",
    "neg_ex",
    "neg_hit"
  ],
  "regex-test-matrix": [
    "pattern",
    "samples_spec"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-21805-write-technical-summaries-report-findings": [
    "evd_link",
    "findings",
    "rev_ok",
    "summ_ok"
  ],
  "onet-21808-design-deploy-blockchain-design-patterns": [
    "nodes_n",
    "quorum_n",
    "signed_t",
    "tx_cnt"
  ],
  "onet-21813-specifications-implement-logging": [
    "min_days",
    "ret_days",
    "services",
    "struct_l"
  ],
  "onet-21814-develop-maintainable-code-base-object": [
    "cap_dep",
    "classes",
    "max_dep",
    "solid_ok"
  ],
  "onet-3472-computer-software-hardware-set-alter": [
    "min_gb",
    "nodes",
    "os_ok",
    "ram_gb"
  ],
  "onet-3478-review-analyze-computer-printouts-performance": [
    "fixed_h",
    "hotspots",
    "p95_ms",
    "traces"
  ],
  "onet-3480-read-manuals-periodicals-technical-reports": [
    "digests",
    "hrs_log",
    "quota_r",
    "reports"
  ],
  "onet-3482-use-computer-analysis-solution-business": [
    "acc_bps",
    "datasets",
    "min_bps",
    "modeled"
  ],
  "onet-3483-prepare-cost-benefit-return-investment": [
    "ben_k",
    "cost_k",
    "min_roi",
    "yrs_n"
  ],
  "onet-7384-prepare-management-reports-defining-evaluating": [
    "eval_ok",
    "exec_ok",
    "probs",
    "recs_ok"
  ],
  "onet-7390-develop-business-methods-accounting-file": [
    "err_cnt",
    "ledgers",
    "recon_ok",
    "rules_n"
  ],
  "openapi-curl-examples": [
    "op_spec"
  ],
  "openapi-endpoint-stub": [
    "route_spec"
  ],
  "package-scripts-audit": [
    "scripts_spec"
  ],
  "protobuf-from-json": [
    "fields",
    "msgs_n",
    "tag_uniq",
    "typed_ok"
  ],
  "pure-unit-tests": [
    "br_bps",
    "edge_cnt",
    "funcs",
    "pass_cnt"
  ],
  "pydantic-model-gen": [
    "fields",
    "models_n",
    "strict_f",
    "typed_f"
  ],
  "pyproject-pep621-lint": [
    "pyproject_spec"
  ],
  "regex-builder": [
    "neg_ex",
    "neg_hit",
    "pos_ex",
    "pos_hit"
  ],
  "regex-test-matrix": [
    "pattern",
    "samples_spec"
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
        "tch_sum": "onet-21805-write-technical-summaries-report-findings",
        "blk_pat": "onet-21808-design-deploy-blockchain-design-patterns",
        "log_spc": "onet-21813-specifications-implement-logging",
        "oop_cod": "onet-21814-develop-maintainable-code-base-object",
        "sys_alt": "onet-3472-computer-software-hardware-set-alter",
    }

    def fn_check_tsm(tid, d, u):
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
        f = u.int_in(d["findings"], 1, 5000)
        s = u.int_in(d["summ_ok"], 0, 5000)
        e = u.int_in(d["evd_link"], 0, 5000)
        r = u.int_in(d["rev_ok"], 0, 5000)
        if any(v is None for v in (f, s, e, r)) or max(s, e, r) > f:
            return u.inv(tid, "bad_input")
        rs = rhe(s * 10000, f)
        re_ = rhe(e * 10000, f)
        res = {"task_id": tid, "status": "valid"}
        res["summ_bps"] = rs
        res["evd_bps"] = re_
        res["report_ready"] = (s == f) and (e == f) and (r == f)
        return res

    def fn_check_blk(tid, d, u):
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
        t = u.int_in(d["tx_cnt"], 1, 10**7)
        s = u.int_in(d["signed_t"], 0, 10**7)
        q = u.int_in(d["quorum_n"], 1, 1000)
        n = u.int_in(d["nodes_n"], 1, 1000)
        if any(v is None for v in (t, s, q, n)) or s > t or q > n:
            return u.inv(tid, "bad_input")
        rs = rhe(s * 10000, t)
        rq = rhe(q * 10000, n)
        out = {"task_id": tid, "status": "valid"}
        out["sig_bps"] = rs
        out["quorum_bps"] = rq
        out["bft_safe"] = (s == t) and (q * 3 > n * 2)
        return out

    def fn_check_lgs(tid, d, u):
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
        s = u.int_in(d["services"], 1, 5000)
        l = u.int_in(d["struct_l"], 0, 5000)
        r = u.int_in(d["ret_days"], 1, 3650)
        m = u.int_in(d["min_days"], 1, 3650)
        if any(v is None for v in (s, l, r, m)) or l > s:
            return u.inv(tid, "bad_input")
        rate = rhe(l * 10000, s)
        short = m - r if m > r else 0
        res = {"task_id": tid, "status": "valid"}
        res["struct_bps"] = rate
        res["ret_gap_d"] = short
        res["log_ready"] = (l == s) and (r >= m)
        return res

    def fn_check_oop(tid, d, u):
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
        c = u.int_in(d["classes"], 1, 50000)
        s = u.int_in(d["solid_ok"], 0, 50000)
        m = u.int_in(d["max_dep"], 0, 50)
        cp = u.int_in(d["cap_dep"], 1, 50)
        if any(v is None for v in (c, s, m, cp)) or s > c:
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, c)
        ex = m - cp if m > cp else 0
        out = {"task_id": tid, "status": "valid"}
        out["solid_bps"] = rate
        out["dep_excess"] = ex
        out["clean_oop"] = (s == c) and (m <= cp)
        return out

    def fn_check_sal(tid, d, u):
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
        n = u.int_in(d["nodes"], 1, 50000)
        r = u.int_in(d["ram_gb"], 1, 4096)
        m = u.int_in(d["min_gb"], 1, 4096)
        o = u.int_in(d["os_ok"], 0, 50000)
        if any(v is None for v in (n, r, m, o)) or o > n:
            return u.inv(tid, "bad_input")
        cap = r * n
        rate = rhe(o * 10000, n)
        res = {"task_id": tid, "status": "valid"}
        res["total_gb"] = cap
        res["os_bps"] = rate
        res["fleet_ok"] = (r >= m) and (o == n)
        return res

    CHECK_FNS = {
        "onet-21805-write-technical-summaries-report-findings": fn_check_tsm,
        "onet-21808-design-deploy-blockchain-design-patterns": fn_check_blk,
        "onet-21813-specifications-implement-logging": fn_check_lgs,
        "onet-21814-develop-maintainable-code-base-object": fn_check_oop,
        "onet-3472-computer-software-hardware-set-alter": fn_check_sal,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "prf_loc": "onet-3478-review-analyze-computer-printouts-performance",
        "tec_rdg": "onet-3480-read-manuals-periodicals-technical-reports",
        "biz_anl": "onet-3482-use-computer-analysis-solution-business",
        "cb_roi": "onet-3483-prepare-cost-benefit-return-investment",
        "mgt_rpt": "onet-7384-prepare-management-reports-defining-evaluating",
    }

    def fn_check_plo(tid, d, u):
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
        t = u.int_in(d["traces"], 1, 100000)
        h = u.int_in(d["hotspots"], 0, 50000)
        f = u.int_in(d["fixed_h"], 0, 50000)
        p = u.int_in(d["p95_ms"], 1, 600000)
        if any(v is None for v in (t, h, f, p)) or f > h:
            return u.inv(tid, "bad_input")
        left = h - f
        rate = rhe(f * 10000, h) if h else 10000
        res = {"task_id": tid, "status": "valid"}
        res["open_hot"] = left
        res["fix_bps"] = rate
        res["perf_clean"] = (left == 0) and (p <= 200)
        return res

    def fn_check_rdg(tid, d, u):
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
        r = u.int_in(d["reports"], 0, 5000)
        g = u.int_in(d["digests"], 0, 5000)
        h = u.int_in(d["hrs_log"], 1, 5000)
        q = u.int_in(d["quota_r"], 1, 5000)
        if any(v is None for v in (r, g, h, q)) or g > r:
            return u.inv(tid, "bad_input")
        cap = r if r < q else q
        rq = rhe(cap * 10000, q)
        rg = rhe(g * 10000, r) if r else 0
        out = {"task_id": tid, "status": "valid"}
        out["quota_bps"] = rq
        out["digest_bps"] = rg
        out["quota_met"] = (r >= q) and (g == r)
        return out

    def fn_check_biz(tid, d, u):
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
        n = u.int_in(d["datasets"], 1, 5000)
        m = u.int_in(d["modeled"], 0, 5000)
        a = u.int_in(d["acc_bps"], 0, 10000)
        b = u.int_in(d["min_bps"], 1, 10000)
        if any(v is None for v in (n, m, a, b)) or m > n:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, n)
        short = b - a if b > a else 0
        res = {"task_id": tid, "status": "valid"}
        res["model_bps"] = rate
        res["acc_gap"] = short
        res["model_pass"] = (m == n) and (a >= b)
        return res

    def fn_check_cbr(tid, d, u):
        def rhe(n, q):
            sgn = -1 if n < 0 else 1
            a, b = divmod(abs(n), q)
            r = a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
            return sgn * r
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["ben_k"], 0, 10**8)
        c = u.int_in(d["cost_k"], 1, 10**8)
        y = u.int_in(d["yrs_n"], 1, 30)
        m = u.int_in(d["min_roi"], 0, 50000)
        if any(v is None for v in (b, c, y, m)):
            return u.inv(tid, "bad_input")
        diff = b - c
        rate = rhe(diff * 10000, c)
        per = rhe(diff, y)
        out = {"task_id": tid, "status": "valid"}
        out["net_k"] = diff
        out["roi_bps"] = rate
        out["ann_net_k"] = per
        out["viable"] = rate >= m
        return out

    def fn_check_mgt(tid, d, u):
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
        p = u.int_in(d["probs"], 1, 5000)
        e = u.int_in(d["eval_ok"], 0, 5000)
        r = u.int_in(d["recs_ok"], 0, 5000)
        x = u.int_in(d["exec_ok"], 0, 5000)
        if any(v is None for v in (p, e, r, x)) or max(e, r, x) > p:
            return u.inv(tid, "bad_input")
        sm = e + r + x
        rate = rhe(sm * 10000, 3 * p)
        miss_c = (p - e) + (p - r) + (p - x)
        res = {"task_id": tid, "status": "valid"}
        res["comp_bps"] = rate
        res["open_gaps"] = miss_c
        res["exec_ready"] = miss_c == 0
        return res

    CHECK_FNS = {
        "onet-3478-review-analyze-computer-printouts-performance": fn_check_plo,
        "onet-3480-read-manuals-periodicals-technical-reports": fn_check_rdg,
        "onet-3482-use-computer-analysis-solution-business": fn_check_biz,
        "onet-3483-prepare-cost-benefit-return-investment": fn_check_cbr,
        "onet-7384-prepare-management-reports-defining-evaluating": fn_check_mgt,
    }
    return CHECK_FNS


def _init_b2():
    import json

    ROUTES = {
        "acc_mth": "onet-7390-develop-business-methods-accounting-file",
        "oap_crl": "openapi-curl-examples",
        "oap_stb": "openapi-endpoint-stub",
        "pkg_scr": "package-scripts-audit",
        "prb_jsn": "protobuf-from-json",
    }

    def fn_check_acm(tid, d, u):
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
        l = u.int_in(d["ledgers"], 1, 5000)
        r = u.int_in(d["recon_ok"], 0, 5000)
        n = u.int_in(d["rules_n"], 1, 50000)
        e = u.int_in(d["err_cnt"], 0, 50000)
        if any(v is None for v in (l, r, n, e)) or r > l:
            return u.inv(tid, "bad_input")
        rate = rhe(r * 10000, l)
        gap = l - r
        res = {"task_id": tid, "status": "valid"}
        res["recon_bps"] = rate
        res["unrecon"] = gap
        res["books_ok"] = (gap == 0) and (e == 0)
        return res

    def fn_check_ocl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["op_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        cfg = {}
        for tok in txt.split(";"):
            t = tok.strip()
            if not t:
                continue
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_spec")
            k = t[:eq].strip()
            if not k:
                return u.inv(tid, "bad_spec")
            cfg[k] = t[eq + 1:].strip()
        m = cfg.get("method", "").upper()
        s = cfg.get("server", "").rstrip("/")
        p = cfg.get("path", "")
        if m not in {"GET", "POST", "PUT", "PATCH", "DELETE"} or not (s.startswith("https://") or s.startswith("http://")) or not p.startswith("/"):
            return u.inv(tid, "bad_spec")
        pmap = {}
        if cfg.get("path_params"):
            for pair in cfg["path_params"].split(","):
                eq = pair.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_spec")
                pk = pair[:eq].strip()
                if not pk:
                    return u.inv(tid, "bad_spec")
                pmap[pk] = pair[eq + 1:].strip()
        out_p = []
        i = 0
        while i < len(p):
            if p[i] == "{":
                j = p.find("}", i + 1)
                if j < 0:
                    return u.inv(tid, "bad_spec")
                nm = p[i + 1:j]
                if not pmap.get(nm):
                    return u.inv(tid, "missing_param")
                out_p.append(pmap[nm])
                i = j + 1
            else:
                out_p.append(p[i])
                i += 1
        full_u = s + "".join(out_p)
        if cfg.get("query"):
            full_u = full_u + "?" + "&".join(cfg["query"].split(","))
        au = cfg.get("auth", "none").lower()
        if au not in {"none", "bearer", "apikey"}:
            return u.inv(tid, "bad_spec")
        bdict = {}
        if cfg.get("body"):
            for rec in cfg["body"].split(","):
                cl = rec.find(":")
                if cl <= 0:
                    return u.inv(tid, "bad_spec")
                k = rec[:cl].strip()
                if not k:
                    return u.inv(tid, "bad_spec")
                tp = rec[cl + 1:].strip()
                if tp == "str":
                    bdict[k] = "sample"
                elif tp == "int":
                    bdict[k] = 1
                elif tp == "bool":
                    bdict[k] = True
                else:
                    return u.inv(tid, "bad_type")
        def sh_sq(val: str) -> str:
            return "'" + val.replace("'", "'\"'\"'") + "'"
        cmd = ["curl", "-sS", "-X", m, sh_sq(full_u)]
        if au == "bearer":
            cmd.append("-H 'Authorization: Bearer <TOKEN>'")
        elif au == "apikey":
            cmd.append("-H 'X-API-Key: <KEY>'")
        if bdict:
            cmd.append("-H 'Content-Type: application/json'")
            cmd.append("-d " + sh_sq(json.dumps(bdict, separators=(",", ":"), sort_keys=True)))
        return {
            "task_id": tid,
            "status": "valid",
            "method": m,
            "resolved_url": full_u,
            "has_auth": au != "none",
            "sample_body": bdict,
            "curl_cmd": " ".join(cmd),
        }

    def fn_check_ost(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["route_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            if not s:
                continue
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_spec")
            k = s[:eq].strip()
            if not k:
                return u.inv(tid, "bad_spec")
            mp[k] = s[eq + 1:].strip()
        m = mp.get("method", "").lower()
        p = mp.get("path", "")
        oid = mp.get("op_id", "")
        if m not in {"get", "post", "put", "patch", "delete"} or not p.startswith("/") or not oid:
            return u.inv(tid, "bad_spec")
        need_pv = set()
        i = 0
        while i < len(p):
            if p[i] == "{":
                j = p.find("}", i + 1)
                if j <= i + 1:
                    return u.inv(tid, "bad_spec")
                need_pv.add(p[i + 1:j])
                i = j + 1
            else:
                i += 1
        plist = []
        got_pv = set()
        if mp.get("params"):
            for item in mp["params"].split(","):
                cols = [c.strip() for c in item.split(":")]
                if len(cols) != 3 or not cols[0] or cols[1] not in {"path", "query", "header"} or cols[2] not in {"str", "int", "bool"}:
                    return u.inv(tid, "bad_param")
                if cols[1] == "path":
                    got_pv.add(cols[0])
                plist.append({"in": cols[1], "name": cols[0], "required": cols[1] == "path", "type": cols[2]})
        if not need_pv.issubset(got_pv):
            return u.inv(tid, "missing_path_param")
        if not mp.get("resp"):
            return u.inv(tid, "bad_spec")
        codes = set()
        for item in mp["resp"].split(","):
            cl = item.find(":")
            if cl <= 0 or cl == len(item) - 1:
                return u.inv(tid, "bad_spec")
            cs = item[:cl].strip()
            sch = item[cl + 1:].strip()
            if not cs or not sch:
                return u.inv(tid, "bad_spec")
            code = u.csv_int(cs, 100, 599)
            if code is None:
                return u.inv(tid, "bad_resp")
            codes.add(code)
        csort = sorted(codes)
        err_ok = any(c >= 400 for c in csort)
        succ_ok = any(200 <= c <= 299 for c in csort)
        return {
            "task_id": tid,
            "status": "valid",
            "path": p,
            "method": m,
            "operation_id": oid,
            "parameters": plist,
            "response_codes": csort,
            "has_error_response": err_ok,
            "oas31_ok": err_ok and succ_ok,
        }

    def fn_check_psc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = u.str_id(d["scripts_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        def classify(nm):
            k = nm.lower()
            if k in ("test", "pytest", "unit"):
                return "test"
            if k in ("lint", "check", "typecheck"):
                return "lint"
            if k in ("build", "compile", "dist"):
                return "build"
            if k in ("fmt", "format"):
                return "format"
            if k in ("dev", "start", "serve"):
                return "dev"
            return "custom"
        rows = []
        used = set()
        counts = {}
        have_roles = set()
        errs = set()
        segs = []
        for part in txt.split("|"):
            ps = part.strip()
            if not ps:
                return u.inv(tid, "bad_spec")
            eq = ps.find("=")
            if eq == 0:
                return u.inv(tid, "bad_spec")
            if eq > 0 and not any(ch.isspace() for ch in ps[:eq].strip()):
                segs.append(part)
            elif segs:
                segs[-1] = segs[-1] + "|" + part
            else:
                return u.inv(tid, "bad_spec")
        for seg in segs:
            eq = seg.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_spec")
            nm = seg[:eq].strip()
            cmd = seg[eq + 1:].strip()
            if not nm or not cmd or nm in used:
                return u.inv(tid, "bad_spec")
            used.add(nm)
            rl = classify(nm)
            have_roles.add(rl)
            counts[cmd] = counts.get(cmd, 0) + 1
            cl = cmd.lower()
            if "sudo " in cl or "rm -rf /" in cl or _PIPE_SHELL_RE.search(cl) is not None:
                errs.add("unsafe_cmd")
            rows.append({"cmd": cmd, "name": nm, "role": rl})
        dup_c = sorted(k for k, v in counts.items() if v >= 2)
        if dup_c:
            errs.add("duplicate_cmd")
        gaps = sorted(r for r in ("build", "lint", "test") if r not in have_roles)
        return {
            "task_id": tid,
            "status": "valid",
            "task_table": rows,
            "script_count": len(rows),
            "duplicate_cmds": dup_c,
            "missing_core": gaps,
            "findings": sorted(errs),
            "scripts_ok": (len(gaps) + len(errs)) == 0,
        }

    def fn_check_pbj(tid, d, u):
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
        f = u.int_in(d["fields"], 1, 10000)
        t = u.int_in(d["typed_ok"], 0, 10000)
        q = u.int_in(d["tag_uniq"], 0, 10000)
        m = u.int_in(d["msgs_n"], 1, 2000)
        if any(v is None for v in (f, t, q, m)) or t > f or q > f:
            return u.inv(tid, "bad_input")
        rt = rhe(t * 10000, f)
        rq = rhe(q * 10000, f)
        res = {"task_id": tid, "status": "valid"}
        res["typed_bps"] = rt
        res["tag_bps"] = rq
        res["proto3_ok"] = (t == f) and (q == f)
        return res

    CHECK_FNS = {
        "onet-7390-develop-business-methods-accounting-file": fn_check_acm,
        "openapi-curl-examples": fn_check_ocl,
        "openapi-endpoint-stub": fn_check_ost,
        "package-scripts-audit": fn_check_psc,
        "protobuf-from-json": fn_check_pbj,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "pur_tst": "pure-unit-tests",
        "pyd_gen": "pydantic-model-gen",
        "pep_621": "pyproject-pep621-lint",
        "rgx_bld": "regex-builder",
        "rgx_mtx": "regex-test-matrix",
    }

    def fn_check_put(tid, d, u):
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
        f = u.int_in(d["funcs"], 1, 5000)
        e = u.int_in(d["edge_cnt"], 1, 50000)
        p = u.int_in(d["pass_cnt"], 0, 50000)
        b = u.int_in(d["br_bps"], 0, 10000)
        if any(v is None for v in (f, e, p, b)) or p > e:
            return u.inv(tid, "bad_input")
        rate = rhe(p * 10000, e)
        per = rhe(e * 100, f)
        res = {"task_id": tid, "status": "valid"}
        res["pass_bps"] = rate
        res["edges_x100"] = per
        res["tests_ok"] = (p == e) and (b >= 9000)
        return res

    def fn_check_pyd(tid, d, u):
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
        f = u.int_in(d["fields"], 1, 10000)
        t = u.int_in(d["typed_f"], 0, 10000)
        s = u.int_in(d["strict_f"], 0, 10000)
        m = u.int_in(d["models_n"], 1, 2000)
        if any(v is None for v in (f, t, s, m)) or t > f or s > t:
            return u.inv(tid, "bad_input")
        rt = rhe(t * 10000, f)
        rs = rhe(s * 10000, f)
        out = {"task_id": tid, "status": "valid"}
        out["typed_bps"] = rt
        out["strict_bps"] = rs
        out["pyd_v2_ok"] = s == f
        return out

    def fn_check_pep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = u.str_id(d["pyproject_spec"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        tables = {}
        tname = ""
        for row in txt.split("|"):
            s = row.strip()
            if not s or s[0] == "#":
                continue
            if s[0] == "[" and s[-1] == "]":
                tname = s[1:-1].strip()
                if not tname:
                    return u.inv(tid, "bad_toml")
                if tname not in tables:
                    tables[tname] = {}
            else:
                eq = s.find("=")
                if not tname or eq <= 0:
                    return u.inv(tid, "bad_toml")
                k = s[:eq].strip()
                if not k:
                    return u.inv(tid, "bad_toml")
                tables[tname][k] = s[eq + 1:].strip()
        if "project" not in tables:
            return u.inv(tid, "missing_project")
        pr = tables["project"]
        errs = []
        nm = pr.get("name", "")
        vr = pr.get("version", "")
        rp = pr.get("requires-python", "")
        lc = pr.get("license", "")
        if not nm or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "-_.") for c in nm):
            errs.append("bad_name")
        vp = vr.split(".")
        if len(vp) != 3 or any(not u.digits(x) for x in vp):
            errs.append("bad_version")
        ops = (">=", "<=", "==", "~=", ">", "<")
        if not rp or not any(o in rp for o in ops):
            errs.append("missing_requires_python")
        if not lc:
            errs.append("missing_license")
        dlist = [x.strip() for x in pr.get("deps", "").split(";") if x.strip()]
        unpin = [x for x in dlist if not any(o in x for o in ops)]
        if unpin:
            errs.append("unpinned_dep")
        errs.sort()
        unpin.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "project_name": nm,
            "version": vr,
            "dep_count": len(dlist),
            "unpinned_deps": unpin,
            "findings": errs,
            "pep621_ok": len(errs) == 0,
        }

    def fn_check_rbl(tid, d, u):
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
        p = u.int_in(d["pos_ex"], 1, 5000)
        h = u.int_in(d["pos_hit"], 0, 5000)
        n = u.int_in(d["neg_ex"], 1, 5000)
        f = u.int_in(d["neg_hit"], 0, 5000)
        if any(v is None for v in (p, h, n, f)) or h > p or f > n:
            return u.inv(tid, "bad_input")
        rr = rhe(h * 10000, p)
        rf = rhe(f * 10000, n)
        out = {"task_id": tid, "status": "valid"}
        out["recall_bps"] = rr
        out["fp_bps"] = rf
        out["regex_ok"] = (h == p) and (f == 0)
        return out

    def fn_check_rmx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        rx = u.str_id(d["pattern"], 120)
        sp = u.str_id(d["samples_spec"], 220)
        if rx is None or sp is None:
            return u.inv(tid, "bad_input")
        cases = [x for x in sp.split("|") if x != ""]
        if not cases:
            return u.inv(tid, "bad_input")
        has_s = rx[0] == "^"
        has_e = False
        if rx[-1] == "$":
            bs = 0
            idx_b = len(rx) - 2
            while idx_b >= 0 and rx[idx_b] == "\\":
                bs += 1
                idx_b -= 1
            has_e = (bs % 2 == 0)
        body = rx[1 if has_s else 0:len(rx) - (1 if has_e else 0)]
        if not body:
            return u.inv(tid, "bad_regex")
        ops = []
        toks = ["start"] if has_s else []
        p = 0
        while p < len(body):
            ch = body[p]
            if ch in "*+?{":
                return u.inv(tid, "bad_regex")
            if ch == "\\":
                if p + 1 >= len(body):
                    return u.inv(tid, "bad_regex")
                nx = body[p + 1]
                if nx == "d":
                    t = ("d", None, "digit")
                elif nx == "w":
                    t = ("w", None, "word")
                elif nx == "s":
                    t = ("s", None, "space")
                else:
                    t = ("l", nx, "lit(" + nx + ")")
                p += 2
            elif ch == "[":
                cl = body.find("]", p + 1)
                if cl <= p + 1:
                    return u.inv(tid, "bad_regex")
                raw_c = body[p + 1:cl]
                rngs = []
                k = 0
                while k < len(raw_c):
                    if k + 2 < len(raw_c) and raw_c[k + 1] == "-":
                        a, b = ord(raw_c[k]), ord(raw_c[k + 2])
                        if a > b:
                            return u.inv(tid, "bad_regex")
                        rngs.append((a, b))
                        k += 3
                    else:
                        oc = ord(raw_c[k])
                        rngs.append((oc, oc))
                        k += 1
                t = ("c", tuple(rngs), "class(" + raw_c + ")")
                p = cl + 1
            elif ch == ".":
                t = ("a", None, "any")
                p += 1
            else:
                t = ("l", ch, "lit(" + ch + ")")
                p += 1
            lo, hi, qtag = 1, 1, ""
            if p < len(body):
                q = body[p]
                if q == "*":
                    lo, hi, qtag = 0, None, "*"
                    p += 1
                elif q == "+":
                    lo, hi, qtag = 1, None, "+"
                    p += 1
                elif q == "?":
                    lo, hi, qtag = 0, 1, "?"
                    p += 1
                elif q == "{":
                    cb = body.find("}", p + 1)
                    if cb < 0:
                        return u.inv(tid, "bad_regex")
                    inner = body[p + 1:cb]
                    cm = inner.find(",")
                    if cm >= 0:
                        v0 = u.csv_int(inner[:cm], 0, 50)
                        if inner[cm + 1:]:
                            v1 = u.csv_int(inner[cm + 1:], 0, 50)
                            if v0 is None or v1 is None or v1 < v0:
                                return u.inv(tid, "bad_regex")
                        else:
                            if v0 is None:
                                return u.inv(tid, "bad_regex")
                            v1 = None
                        lo, hi = v0, v1
                    else:
                        v0 = u.csv_int(inner, 0, 50)
                        if v0 is None:
                            return u.inv(tid, "bad_regex")
                        lo, hi = v0, v0
                    qtag = "{" + inner + "}"
                    p = cb + 1
            ops.append((t[0], t[1], lo, hi))
            toks.append(t[2] + qtag)
        if has_e:
            toks.append("end")
        def hit(kd, vl, ch):
            if kd == "l":
                return ch == vl
            if kd == "a":
                return True
            if kd == "d":
                return "0" <= ch <= "9"
            if kd == "w":
                return ch.isalnum() or ch == "_"
            if kd == "s":
                return ch == " "
            oc = ord(ch)
            return any(a <= oc <= b for a, b in vl)
        def eval_case(s):
            memo_bad = set()
            def run(idx, op_i):
                if op_i == len(ops):
                    return (idx == len(s)) if has_e else True
                key = (idx, op_i)
                if key in memo_bad:
                    return False
                kd, vl, lo, hi = ops[op_i]
                lim = len(s) - idx if hi is None else min(hi, len(s) - idx)
                cnt = 0
                while cnt < lim and hit(kd, vl, s[idx + cnt]):
                    cnt += 1
                k = cnt
                while k >= lo:
                    if run(idx + k, op_i + 1):
                        return True
                    k -= 1
                memo_bad.add(key)
                return False
            return run(0, 0) if has_s else any(run(st, 0) for st in range(len(s) + 1))
        yes = []
        no = []
        for cs in cases:
            if eval_case(cs):
                yes.append(cs)
            else:
                no.append(cs)
        return {
            "task_id": tid,
            "status": "valid",
            "tokens": toks,
            "token_count": len(toks),
            "passing": yes,
            "failing": no,
            "pass_count": len(yes),
            "fail_count": len(no),
            "matrix_ok": (len(yes) >= 1) and (len(no) >= 1),
        }

    CHECK_FNS = {
        "pure-unit-tests": fn_check_put,
        "pydantic-model-gen": fn_check_pyd,
        "pyproject-pep621-lint": fn_check_pep,
        "regex-builder": fn_check_rbl,
        "regex-test-matrix": fn_check_rmx,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Write technical summaries to report findings": "onet-21805-write-technical-summaries-report-findings",
  "Design and deploy blockchain design patterns to make transactions secure, transparent, and immutable": "onet-21808-design-deploy-blockchain-design-patterns",
  "Determine specifications for, or implement, logging": "onet-21813-specifications-implement-logging",
  "Develop a maintainable code base using object-oriented design principles, practices, or patterns": "onet-21814-develop-maintainable-code-base-object",
  "Determine computer software or hardware needed to set up or alter systems": "onet-3472-computer-software-hardware-set-alter",
  "Review and analyze computer printouts and performance indicators to locate code problems": "onet-3478-review-analyze-computer-printouts-performance",
  "Read manuals, periodicals": "onet-3480-read-manuals-periodicals-technical-reports",
  "Use the computer in the analysis and solution of business problems": "onet-3482-use-computer-analysis-solution-business",
  "Prepare cost-benefit and return-on-investment analyses to aid in decisions on system implementation": "onet-3483-prepare-cost-benefit-return-investment",
  "Prepare management reports defining and evaluating problems and recommending solutions": "onet-7384-prepare-management-reports-defining-evaluating",
  "Develop business methods and procedures": "onet-7390-develop-business-methods-accounting-file",
  "OpenAPI 3.1 operation object to runnable curl + JSON examples": "openapi-curl-examples",
  "OpenAPI 3.1 path item from route spec": "openapi-endpoint-stub",
  "package.json / pyproject.toml scripts to standardized task table": "package-scripts-audit",
  "Sample JSON payload to valid proto3 message definitions": "protobuf-from-json",
  "Edge-case unit tests for pure functions": "pure-unit-tests",
  "JSON samples to strict Pydantic v2 BaseModel classes": "pydantic-model-gen",
  "Python pyproject.toml to PEP 621/639 metadata & dep-specifier lint": "pyproject-pep621-lint",
  "Spec & examples to verified regular expression": "regex-builder",
  "Existing regex to plain-English breakdown + pass/fail test suite": "regex-test-matrix"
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
