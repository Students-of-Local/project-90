#!/usr/bin/env python3
"""Deterministic renderer for onet-21805-write-technical-summaries-report-findings."""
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
import sys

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

    def fn_render_tsm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["findings"], 1, 5000)
        so = u.int_in(d["summ_ok"], 0, 5000)
        el = u.int_in(d["evd_link"], 0, 5000)
        ro = u.int_in(d["rev_ok"], 0, 5000)
        if None in (fn, so, el, ro) or so > fn or el > fn or ro > fn:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(so * 10000, fn)
        ebps = u.div_he(el * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "summ_bps": sbps,
            "evd_bps": ebps,
            "report_ready": so == fn and el == fn and ro == fn,
        }

    def fn_render_blk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tx = u.int_in(d["tx_cnt"], 1, 10**7)
        st = u.int_in(d["signed_t"], 0, 10**7)
        qn = u.int_in(d["quorum_n"], 1, 1000)
        nn = u.int_in(d["nodes_n"], 1, 1000)
        if None in (tx, st, qn, nn) or st > tx or qn > nn:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(st * 10000, tx)
        qbps = u.div_he(qn * 10000, nn)
        return {
            "task_id": tid,
            "status": "valid",
            "sig_bps": sbps,
            "quorum_bps": qbps,
            "bft_safe": st == tx and 3 * qn > 2 * nn,
        }

    def fn_render_lgs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sv = u.int_in(d["services"], 1, 5000)
        sl = u.int_in(d["struct_l"], 0, 5000)
        rd = u.int_in(d["ret_days"], 1, 3650)
        md = u.int_in(d["min_days"], 1, 3650)
        if None in (sv, sl, rd, md) or sl > sv:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sl * 10000, sv)
        gap = max(0, md - rd)
        return {
            "task_id": tid,
            "status": "valid",
            "struct_bps": sbps,
            "ret_gap_d": gap,
            "log_ready": sl == sv and gap == 0,
        }

    def fn_render_oop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["classes"], 1, 50000)
        so = u.int_in(d["solid_ok"], 0, 50000)
        md = u.int_in(d["max_dep"], 0, 50)
        cd = u.int_in(d["cap_dep"], 1, 50)
        if None in (cl, so, md, cd) or so > cl:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(so * 10000, cl)
        ov = max(0, md - cd)
        return {
            "task_id": tid,
            "status": "valid",
            "solid_bps": sbps,
            "dep_excess": ov,
            "clean_oop": so == cl and ov == 0,
        }

    def fn_render_sal(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nd = u.int_in(d["nodes"], 1, 50000)
        rg = u.int_in(d["ram_gb"], 1, 4096)
        mg = u.int_in(d["min_gb"], 1, 4096)
        oo = u.int_in(d["os_ok"], 0, 50000)
        if None in (nd, rg, mg, oo) or oo > nd:
            return u.inv(tid, "bad_input")
        tot_ram = nd * rg
        obps = u.div_he(oo * 10000, nd)
        return {
            "task_id": tid,
            "status": "valid",
            "total_gb": tot_ram,
            "os_bps": obps,
            "fleet_ok": rg >= mg and oo == nd,
        }

    RENDER_FNS = {
        "onet-21805-write-technical-summaries-report-findings": fn_render_tsm,
        "onet-21808-design-deploy-blockchain-design-patterns": fn_render_blk,
        "onet-21813-specifications-implement-logging": fn_render_lgs,
        "onet-21814-develop-maintainable-code-base-object": fn_render_oop,
        "onet-3472-computer-software-hardware-set-alter": fn_render_sal,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "prf_loc": "onet-3478-review-analyze-computer-printouts-performance",
        "tec_rdg": "onet-3480-read-manuals-periodicals-technical-reports",
        "biz_anl": "onet-3482-use-computer-analysis-solution-business",
        "cb_roi": "onet-3483-prepare-cost-benefit-return-investment",
        "mgt_rpt": "onet-7384-prepare-management-reports-defining-evaluating",
    }

    def fn_render_plo(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tr = u.int_in(d["traces"], 1, 100000)
        hs = u.int_in(d["hotspots"], 0, 50000)
        fh = u.int_in(d["fixed_h"], 0, 50000)
        p9 = u.int_in(d["p95_ms"], 1, 600000)
        if None in (tr, hs, fh, p9) or fh > hs:
            return u.inv(tid, "bad_input")
        rem = hs - fh
        fbps = u.div_he(fh * 10000, hs) if hs > 0 else 10000
        return {
            "task_id": tid,
            "status": "valid",
            "open_hot": rem,
            "fix_bps": fbps,
            "perf_clean": rem == 0 and p9 <= 200,
        }

    def fn_render_rdg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rp = u.int_in(d["reports"], 0, 5000)
        dg = u.int_in(d["digests"], 0, 5000)
        hl = u.int_in(d["hrs_log"], 1, 5000)
        qr = u.int_in(d["quota_r"], 1, 5000)
        if None in (rp, dg, hl, qr) or dg > rp:
            return u.inv(tid, "bad_input")
        qbps = u.div_he(min(rp, qr) * 10000, qr)
        dbps = u.div_he(dg * 10000, rp) if rp > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "quota_bps": qbps,
            "digest_bps": dbps,
            "quota_met": rp >= qr and dg == rp,
        }

    def fn_render_biz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ds = u.int_in(d["datasets"], 1, 5000)
        md = u.int_in(d["modeled"], 0, 5000)
        ab = u.int_in(d["acc_bps"], 0, 10000)
        mb = u.int_in(d["min_bps"], 1, 10000)
        if None in (ds, md, ab, mb) or md > ds:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(md * 10000, ds)
        gap = max(0, mb - ab)
        return {
            "task_id": tid,
            "status": "valid",
            "model_bps": mbps,
            "acc_gap": gap,
            "model_pass": md == ds and gap == 0,
        }

    def fn_render_cbr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bk = u.int_in(d["ben_k"], 0, 10**8)
        ck = u.int_in(d["cost_k"], 1, 10**8)
        yn = u.int_in(d["yrs_n"], 1, 30)
        mr = u.int_in(d["min_roi"], 0, 50000)
        if None in (bk, ck, yn, mr):
            return u.inv(tid, "bad_input")
        net = bk - ck
        rbps = u.div_he(net * 10000, ck)
        ann_net = u.div_he(net, yn)
        return {
            "task_id": tid,
            "status": "valid",
            "net_k": net,
            "roi_bps": rbps,
            "ann_net_k": ann_net,
            "viable": rbps >= mr,
        }

    def fn_render_mgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["probs"], 1, 5000)
        eo = u.int_in(d["eval_ok"], 0, 5000)
        ro = u.int_in(d["recs_ok"], 0, 5000)
        xo = u.int_in(d["exec_ok"], 0, 5000)
        if None in (pr, eo, ro, xo) or eo > pr or ro > pr or xo > pr:
            return u.inv(tid, "bad_input")
        score = u.div_he((eo + ro + xo) * 10000, 3 * pr)
        gaps = 3 * pr - eo - ro - xo
        return {
            "task_id": tid,
            "status": "valid",
            "comp_bps": score,
            "open_gaps": gaps,
            "exec_ready": gaps == 0,
        }

    RENDER_FNS = {
        "onet-3478-review-analyze-computer-printouts-performance": fn_render_plo,
        "onet-3480-read-manuals-periodicals-technical-reports": fn_render_rdg,
        "onet-3482-use-computer-analysis-solution-business": fn_render_biz,
        "onet-3483-prepare-cost-benefit-return-investment": fn_render_cbr,
        "onet-7384-prepare-management-reports-defining-evaluating": fn_render_mgt,
    }
    return RENDER_FNS


def _init_b2():
    import json

    ROUTES = {
        "acc_mth": "onet-7390-develop-business-methods-accounting-file",
        "oap_crl": "openapi-curl-examples",
        "oap_stb": "openapi-endpoint-stub",
        "pkg_scr": "package-scripts-audit",
        "prb_jsn": "protobuf-from-json",
    }

    def fn_render_acm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ld = u.int_in(d["ledgers"], 1, 5000)
        ro = u.int_in(d["recon_ok"], 0, 5000)
        rn = u.int_in(d["rules_n"], 1, 50000)
        ec = u.int_in(d["err_cnt"], 0, 50000)
        if None in (ld, ro, rn, ec) or ro > ld:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, ld)
        return {
            "task_id": tid,
            "status": "valid",
            "recon_bps": rbps,
            "unrecon": ld - ro,
            "books_ok": ro == ld and ec == 0,
        }

    def fn_render_ocl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["op_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_spec")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k:
                return u.inv(tid, "bad_spec")
            kv[k] = v
        meth = kv.get("method", "").upper()
        srv = kv.get("server", "").rstrip("/")
        path = kv.get("path", "")
        if meth not in ("GET", "POST", "PUT", "PATCH", "DELETE") or not srv.startswith(("https://", "http://")) or not path.startswith("/"):
            return u.inv(tid, "bad_spec")
        pp = {}
        if kv.get("path_params"):
            for item in kv["path_params"].split(","):
                if "=" not in item:
                    return u.inv(tid, "bad_spec")
                pk, pv = item.split("=", 1)
                pk, pv = pk.strip(), pv.strip()
                if not pk:
                    return u.inv(tid, "bad_spec")
                pp[pk] = pv
        resolved = path
        pos = 0
        while True:
            a = resolved.find("{", pos)
            if a == -1:
                break
            b = resolved.find("}", a)
            if b == -1:
                return u.inv(tid, "bad_spec")
            pname = resolved[a + 1:b]
            if pname not in pp or not pp[pname]:
                return u.inv(tid, "missing_param")
            resolved = resolved[:a] + pp[pname] + resolved[b + 1:]
            pos = a + len(pp[pname])
        url = srv + resolved
        if kv.get("query"):
            url += "?" + kv["query"].replace(",", "&")
        auth = kv.get("auth", "none").lower()
        if auth not in ("none", "bearer", "apikey"):
            return u.inv(tid, "bad_spec")
        body = {}
        if kv.get("body"):
            for f in kv["body"].split(","):
                if ":" not in f:
                    return u.inv(tid, "bad_spec")
                fn, ft = [x.strip() for x in f.split(":", 1)]
                if not fn:
                    return u.inv(tid, "bad_spec")
                if ft == "str":
                    body[fn] = "sample"
                elif ft == "int":
                    body[fn] = 1
                elif ft == "bool":
                    body[fn] = True
                else:
                    return u.inv(tid, "bad_type")
        def _sh_sq(val: str) -> str:
            return "'" + val.replace("'", "'\"'\"'") + "'"
        parts = [f"curl -sS -X {meth} {_sh_sq(url)}"]
        if auth == "bearer":
            parts.append("-H 'Authorization: Bearer <TOKEN>'")
        elif auth == "apikey":
            parts.append("-H 'X-API-Key: <KEY>'")
        if body:
            bjs = json.dumps(body, separators=(",", ":"), sort_keys=True)
            parts.append("-H 'Content-Type: application/json'")
            parts.append(f"-d {_sh_sq(bjs)}")
        return {
            "task_id": tid,
            "status": "valid",
            "method": meth,
            "resolved_url": url,
            "has_auth": auth != "none",
            "sample_body": body,
            "curl_cmd": " ".join(parts),
        }

    def fn_render_ost(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["route_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            s = seg.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_spec")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k:
                return u.inv(tid, "bad_spec")
            kv[k] = v
        meth = kv.get("method", "").lower()
        path = kv.get("path", "")
        op_id = kv.get("op_id", "")
        if meth not in ("get", "post", "put", "patch", "delete") or not path.startswith("/") or not op_id:
            return u.inv(tid, "bad_spec")
        path_vars = []
        pos = 0
        while True:
            a = path.find("{", pos)
            if a == -1:
                break
            b = path.find("}", a)
            if b == -1 or b == a + 1:
                return u.inv(tid, "bad_spec")
            path_vars.append(path[a + 1:b])
            pos = b + 1
        params = []
        declared_path = set()
        if kv.get("params"):
            for p in kv["params"].split(","):
                ps = [x.strip() for x in p.split(":")]
                if len(ps) != 3 or not ps[0] or ps[1] not in ("path", "query", "header") or ps[2] not in ("str", "int", "bool"):
                    return u.inv(tid, "bad_param")
                if ps[1] == "path":
                    declared_path.add(ps[0])
                params.append({"in": ps[1], "name": ps[0], "required": ps[1] == "path", "type": ps[2]})
        if any(v not in declared_path for v in path_vars):
            return u.inv(tid, "missing_path_param")
        resps = []
        if not kv.get("resp"):
            return u.inv(tid, "bad_spec")
        for r in kv["resp"].split(","):
            if ":" not in r:
                return u.inv(tid, "bad_spec")
            cs, sch = [x.strip() for x in r.split(":", 1)]
            if not cs or not sch:
                return u.inv(tid, "bad_spec")
            ci = u.csv_int(cs, 100, 599)
            if ci is None:
                return u.inv(tid, "bad_resp")
            resps.append(ci)
        resps = sorted(set(resps))
        has_err = any(c >= 400 for c in resps)
        return {
            "task_id": tid,
            "status": "valid",
            "path": path,
            "method": meth,
            "operation_id": op_id,
            "parameters": params,
            "response_codes": resps,
            "has_error_response": has_err,
            "oas31_ok": has_err and any(200 <= c < 300 for c in resps),
        }

    def fn_render_psc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["scripts_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        role_map = {
            "test": "test", "pytest": "test", "unit": "test",
            "lint": "lint", "check": "lint", "typecheck": "lint",
            "build": "build", "compile": "build", "dist": "build",
            "fmt": "format", "format": "format",
            "dev": "dev", "start": "dev", "serve": "dev",
        }
        table = []
        seen_names = set()
        cmd_to_names = {}
        roles_found = set()
        finds = set()
        recs = []
        for part in raw.split("|"):
            ps = part.strip()
            if not ps:
                return u.inv(tid, "bad_spec")
            eq = ps.find("=")
            if eq == 0:
                return u.inv(tid, "bad_spec")
            if eq > 0 and not any(ch.isspace() for ch in ps[:eq].strip()):
                recs.append(part)
            elif recs:
                recs[-1] = recs[-1] + "|" + part
            else:
                return u.inv(tid, "bad_spec")
        for rec in recs:
            if "=" not in rec:
                return u.inv(tid, "bad_spec")
            nm, cmd = rec.split("=", 1)
            nm, cmd = nm.strip(), cmd.strip()
            if not nm or not cmd or nm in seen_names:
                return u.inv(tid, "bad_spec")
            seen_names.add(nm)
            role = role_map.get(nm.lower(), "custom")
            roles_found.add(role)
            cmd_to_names.setdefault(cmd, []).append(nm)
            low = cmd.lower()
            if "sudo " in low or "rm -rf /" in low or _PIPE_SHELL_RE.search(low) is not None:
                finds.add("unsafe_cmd")
            table.append({"cmd": cmd, "name": nm, "role": role})
        dups = sorted(c for c, nms in cmd_to_names.items() if len(nms) > 1)
        if dups:
            finds.add("duplicate_cmd")
        miss_core = sorted(r for r in ("build", "lint", "test") if r not in roles_found)
        return {
            "task_id": tid,
            "status": "valid",
            "task_table": table,
            "script_count": len(table),
            "duplicate_cmds": dups,
            "missing_core": miss_core,
            "findings": sorted(finds),
            "scripts_ok": len(miss_core) == 0 and len(finds) == 0,
        }

    def fn_render_pbj(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["fields"], 1, 10000)
        to = u.int_in(d["typed_ok"], 0, 10000)
        tu = u.int_in(d["tag_uniq"], 0, 10000)
        mn = u.int_in(d["msgs_n"], 1, 2000)
        if None in (fl, to, tu, mn) or to > fl or tu > fl:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(to * 10000, fl)
        ubps = u.div_he(tu * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "typed_bps": tbps,
            "tag_bps": ubps,
            "proto3_ok": to == fl and tu == fl,
        }

    RENDER_FNS = {
        "onet-7390-develop-business-methods-accounting-file": fn_render_acm,
        "openapi-curl-examples": fn_render_ocl,
        "openapi-endpoint-stub": fn_render_ost,
        "package-scripts-audit": fn_render_psc,
        "protobuf-from-json": fn_render_pbj,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "pur_tst": "pure-unit-tests",
        "pyd_gen": "pydantic-model-gen",
        "pep_621": "pyproject-pep621-lint",
        "rgx_bld": "regex-builder",
        "rgx_mtx": "regex-test-matrix",
    }

    def fn_render_put(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["funcs"], 1, 5000)
        ec = u.int_in(d["edge_cnt"], 1, 50000)
        pc = u.int_in(d["pass_cnt"], 0, 50000)
        bb = u.int_in(d["br_bps"], 0, 10000)
        if None in (fn, ec, pc, bb) or pc > ec:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(pc * 10000, ec)
        avg = u.div_he(ec * 100, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "pass_bps": pbps,
            "edges_x100": avg,
            "tests_ok": pc == ec and bb >= 9000,
        }

    def fn_render_pyd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["fields"], 1, 10000)
        tf = u.int_in(d["typed_f"], 0, 10000)
        sf = u.int_in(d["strict_f"], 0, 10000)
        mn = u.int_in(d["models_n"], 1, 2000)
        if None in (fl, tf, sf, mn) or tf > fl or sf > tf:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(tf * 10000, fl)
        sbps = u.div_he(sf * 10000, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "typed_bps": tbps,
            "strict_bps": sbps,
            "pyd_v2_ok": sf == fl,
        }

    def fn_render_pep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        raw = u.str_id(d["pyproject_spec"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        secs = {}
        cur = None
        for ln in raw.split("|"):
            s = ln.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith("[") and s.endswith("]"):
                cur = s[1:-1].strip()
                if not cur:
                    return u.inv(tid, "bad_toml")
                secs.setdefault(cur, {})
            elif "=" in s and cur is not None:
                k, v = s.split("=", 1)
                k = k.strip()
                if not k:
                    return u.inv(tid, "bad_toml")
                secs[cur][k] = v.strip()
            else:
                return u.inv(tid, "bad_toml")
        if "project" not in secs:
            return u.inv(tid, "missing_project")
        proj = secs["project"]
        finds = []
        name = proj.get("name", "")
        ver = proj.get("version", "")
        req_py = proj.get("requires-python", "")
        lic = proj.get("license", "")
        if not name or not all(("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "-_." for c in name):
            finds.append("bad_name")
        vparts = ver.split(".")
        if len(vparts) != 3 or not all(u.digits(x) for x in vparts):
            finds.append("bad_version")
        if not req_py or not any(op in req_py for op in (">=", "<=", "==", "~=", ">", "<")):
            finds.append("missing_requires_python")
        if not lic:
            finds.append("missing_license")
        deps = [x.strip() for x in proj.get("deps", "").split(";") if x.strip()]
        unpinned = []
        for dep in deps:
            if not any(op in dep for op in (">=", "<=", "==", "~=", ">", "<")):
                unpinned.append(dep)
        if unpinned:
            finds.append("unpinned_dep")
        finds.sort()
        unpinned.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "project_name": name,
            "version": ver,
            "dep_count": len(deps),
            "unpinned_deps": unpinned,
            "findings": finds,
            "pep621_ok": len(finds) == 0,
        }

    def fn_render_rbl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pe = u.int_in(d["pos_ex"], 1, 5000)
        ph = u.int_in(d["pos_hit"], 0, 5000)
        ne = u.int_in(d["neg_ex"], 1, 5000)
        nh = u.int_in(d["neg_hit"], 0, 5000)
        if None in (pe, ph, ne, nh) or ph > pe or nh > ne:
            return u.inv(tid, "bad_input")
        rec_bps = u.div_he(ph * 10000, pe)
        fp_bps = u.div_he(nh * 10000, ne)
        return {
            "task_id": tid,
            "status": "valid",
            "recall_bps": rec_bps,
            "fp_bps": fp_bps,
            "regex_ok": ph == pe and nh == 0,
        }

    def fn_render_rmx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        if miss:
            return u.need(tid, miss)
        pat = u.str_id(d["pattern"], 120)
        samps_s = u.str_id(d["samples_spec"], 220)
        if None in (pat, samps_s):
            return u.inv(tid, "bad_input")
        samps = [x for x in samps_s.split("|") if x != ""]
        if not samps:
            return u.inv(tid, "bad_input")
        anc_s = pat.startswith("^")
        anc_e = False
        if pat.endswith("$"):
            bs = 0
            k = len(pat) - 2
            while k >= 0 and pat[k] == "\\":
                bs += 1
                k -= 1
            anc_e = (bs % 2 == 0)
        core = pat[1 if anc_s else 0:len(pat) - (1 if anc_e else 0)]
        if not core:
            return u.inv(tid, "bad_regex")
        atoms = []
        desc = []
        if anc_s:
            desc.append("start")
        i, n = 0, len(core)
        while i < n:
            c = core[i]
            if c in "*+?{":
                return u.inv(tid, "bad_regex")
            if c == "\\":
                if i + 1 >= n:
                    return u.inv(tid, "bad_regex")
                nc = core[i + 1]
                if nc == "d":
                    kind, val, lbl = "digit", "", "digit"
                elif nc == "w":
                    kind, val, lbl = "word", "", "word"
                elif nc == "s":
                    kind, val, lbl = "space", "", "space"
                else:
                    kind, val, lbl = "lit", nc, "lit(" + nc + ")"
                i += 2
            elif c == "[":
                en = core.find("]", i + 1)
                if en == -1 or en == i + 1:
                    return u.inv(tid, "bad_regex")
                cls = core[i + 1:en]
                ranges = []
                j = 0
                while j < len(cls):
                    if j + 2 < len(cls) and cls[j + 1] == "-":
                        lo, hi = ord(cls[j]), ord(cls[j + 2])
                        if lo > hi:
                            return u.inv(tid, "bad_regex")
                        ranges.append((lo, hi))
                        j += 3
                    else:
                        oc = ord(cls[j])
                        ranges.append((oc, oc))
                        j += 1
                kind, val, lbl = "set", tuple(ranges), "class(" + cls + ")"
                i = en + 1
            elif c == ".":
                kind, val, lbl = "any", "", "any"
                i += 1
            else:
                kind, val, lbl = "lit", c, "lit(" + c + ")"
                i += 1
            qmin, qmax = 1, 1
            qtxt = ""
            if i < n:
                qc = core[i]
                if qc == "*":
                    qmin, qmax, qtxt = 0, None, "*"
                    i += 1
                elif qc == "+":
                    qmin, qmax, qtxt = 1, None, "+"
                    i += 1
                elif qc == "?":
                    qmin, qmax, qtxt = 0, 1, "?"
                    i += 1
                elif qc == "{":
                    rb = core.find("}", i + 1)
                    if rb == -1:
                        return u.inv(tid, "bad_regex")
                    qbody = core[i + 1:rb]
                    if "," in qbody:
                        qa, qb = qbody.split(",", 1)
                        mi = u.csv_int(qa, 0, 50)
                        if qb:
                            ma = u.csv_int(qb, 0, 50)
                            if mi is None or ma is None or ma < mi:
                                return u.inv(tid, "bad_regex")
                        else:
                            if mi is None:
                                return u.inv(tid, "bad_regex")
                            ma = None
                        qmin, qmax = mi, ma
                    else:
                        mi = u.csv_int(qbody, 0, 50)
                        if mi is None:
                            return u.inv(tid, "bad_regex")
                        qmin, qmax = mi, mi
                    qtxt = "{" + qbody + "}"
                    i = rb + 1
            atoms.append((kind, val, qmin, qmax))
            desc.append(lbl + qtxt)
        if anc_e:
            desc.append("end")
        def _cm(kind, val, ch):
            if kind == "lit":
                return ch == val
            if kind == "any":
                return True
            if kind == "digit":
                return "0" <= ch <= "9"
            if kind == "word":
                return ch.isalnum() or ch == "_"
            if kind == "space":
                return ch == " "
            oc = ord(ch)
            return any(lo <= oc <= hi for lo, hi in val)
        def _match_sample(s):
            dead = set()
            def _match_from(pos, ai):
                if ai == len(atoms):
                    return (pos == len(s)) if anc_e else True
                st = (pos, ai)
                if st in dead:
                    return False
                kind, val, qmin, qmax = atoms[ai]
                lim = len(s) - pos if qmax is None else min(qmax, len(s) - pos)
                max_k = 0
                while max_k < lim and _cm(kind, val, s[pos + max_k]):
                    max_k += 1
                for k in range(max_k, qmin - 1, -1):
                    if _match_from(pos + k, ai + 1):
                        return True
                dead.add(st)
                return False
            if anc_s:
                return _match_from(0, 0)
            return any(_match_from(p0, 0) for p0 in range(len(s) + 1))
        passed = []
        failed = []
        for smp in samps:
            if _match_sample(smp):
                passed.append(smp)
            else:
                failed.append(smp)
        return {
            "task_id": tid,
            "status": "valid",
            "tokens": desc,
            "token_count": len(desc),
            "passing": passed,
            "failing": failed,
            "pass_count": len(passed),
            "fail_count": len(failed),
            "matrix_ok": len(passed) >= 1 and len(failed) >= 1,
        }

    RENDER_FNS = {
        "pure-unit-tests": fn_render_put,
        "pydantic-model-gen": fn_render_pyd,
        "pyproject-pep621-lint": fn_render_pep,
        "regex-builder": fn_render_rbl,
        "regex-test-matrix": fn_render_rmx,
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
