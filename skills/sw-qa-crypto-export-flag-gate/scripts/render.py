#!/usr/bin/env python3
"""Deterministic renderer for sw-qa-crypto-export-flag-gate."""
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
  "sw-qa-crypto-export-flag-gate": "sw-qa-crypto-export-flag-gate",
  "sw-qa-cve-reachability-triage": "sw-qa-cve-reachability-triage",
  "sw-qa-db-query-plan-regression-gate": "sw-qa-db-query-plan-regression-gate",
  "sw-qa-db-rollback-roundtrip-test": "sw-qa-db-rollback-roundtrip-test",
  "sw-qa-deser-nminus1-compat-suite": "sw-qa-deser-nminus1-compat-suite",
  "sw-qa-docs-code-snippet-compile": "sw-qa-docs-code-snippet-compile",
  "sw-qa-dst-leapday-date-vectors": "sw-qa-dst-leapday-date-vectors",
  "sw-qa-expand-contract-migration-qa": "sw-qa-expand-contract-migration-qa",
  "sw-qa-feature-flag-combo-matrix": "sw-qa-feature-flag-combo-matrix",
  "sw-qa-float-ulp-boundary-vectors": "sw-qa-float-ulp-boundary-vectors",
  "sw-qa-fsm-transition-coverage": "sw-qa-fsm-transition-coverage",
  "sw-qa-orphan-test-fixture-prune": "sw-qa-orphan-test-fixture-prune",
  "sw-qa-path-traversal-fuzz-vectors": "sw-qa-path-traversal-fuzz-vectors",
  "sw-qa-perf-flame-diff-hotspot": "sw-qa-perf-flame-diff-hotspot",
  "sw-qa-playwright-trace-flaky-diff": "sw-qa-playwright-trace-flaky-diff",
  "sw-qa-release-checksum-gpg-verify": "sw-qa-release-checksum-gpg-verify",
  "sw-qa-release-cherrypick-parity": "sw-qa-release-cherrypick-parity",
  "sw-qa-release-notes-breaking-audit": "sw-qa-release-notes-breaking-audit",
  "sw-qa-rollback-runbook-verify": "sw-qa-rollback-runbook-verify",
  "sw-qa-schema-fuzz-corrupt-corpus": "sw-qa-schema-fuzz-corrupt-corpus"
}
REQ_FIELDS = {
  "sw-qa-crypto-export-flag-gate": [
    "deps_n",
    "enc_cnt",
    "exm_cnt",
    "max_enc"
  ],
  "sw-qa-cve-reachability-triage": [
    "cves_n",
    "reach_n",
    "crit_n",
    "max_crit"
  ],
  "sw-qa-db-query-plan-regression-gate": [
    "base_ms",
    "pr_ms",
    "scans_n",
    "lim_bps"
  ],
  "sw-qa-db-rollback-roundtrip-test": [
    "migrations"
  ],
  "sw-qa-deser-nminus1-compat-suite": [
    "cases_n",
    "fwd_ok",
    "bwd_ok",
    "min_bps"
  ],
  "sw-qa-docs-code-snippet-compile": [
    "snips_n",
    "pass_n",
    "skip_n",
    "min_bps"
  ],
  "sw-qa-dst-leapday-date-vectors": [
    "dst_n",
    "leap_n",
    "epch_n",
    "min_tot"
  ],
  "sw-qa-expand-contract-migration-qa": [
    "exp_n",
    "bf_n",
    "sw_n",
    "ctr_n"
  ],
  "sw-qa-feature-flag-combo-matrix": [
    "flags_n",
    "mux_n",
    "dep_n",
    "max_cmb"
  ],
  "sw-qa-float-ulp-boundary-vectors": [
    "vecs_n",
    "nan_n",
    "inf_n",
    "ulp_max"
  ],
  "sw-qa-fsm-transition-coverage": [
    "edges_n",
    "hit_n",
    "grds_n",
    "min_bps"
  ],
  "sw-qa-orphan-test-fixture-prune": [
    "fixture_tree",
    "test_refs"
  ],
  "sw-qa-path-traversal-fuzz-vectors": [
    "dot_n",
    "sym_n",
    "blk_n",
    "tot_n"
  ],
  "sw-qa-perf-flame-diff-hotspot": [
    "base_stacks",
    "pr_stacks",
    "cap_bps"
  ],
  "sw-qa-playwright-trace-flaky-diff": [
    "pass_trace",
    "fail_trace"
  ],
  "sw-qa-release-checksum-gpg-verify": [
    "sha_log",
    "gpg_log"
  ],
  "sw-qa-release-cherrypick-parity": [
    "blk_n",
    "mrg_n",
    "cfl_n",
    "max_gap"
  ],
  "sw-qa-release-notes-breaking-audit": [
    "prs_n",
    "doc_n",
    "maj_n",
    "min_bps"
  ],
  "sw-qa-rollback-runbook-verify": [
    "steps_n",
    "ver_n",
    "rto_min",
    "sla_min"
  ],
  "sw-qa-schema-fuzz-corrupt-corpus": [
    "schema_spec"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sw-qa-crypto-export-flag-gate": [
    "deps_n",
    "enc_cnt",
    "exm_cnt",
    "max_enc"
  ],
  "sw-qa-cve-reachability-triage": [
    "crit_n",
    "cves_n",
    "max_crit",
    "reach_n"
  ],
  "sw-qa-db-query-plan-regression-gate": [
    "base_ms",
    "lim_bps",
    "pr_ms",
    "scans_n"
  ],
  "sw-qa-db-rollback-roundtrip-test": [
    "migrations"
  ],
  "sw-qa-deser-nminus1-compat-suite": [
    "bwd_ok",
    "cases_n",
    "fwd_ok",
    "min_bps"
  ],
  "sw-qa-docs-code-snippet-compile": [
    "min_bps",
    "pass_n",
    "skip_n",
    "snips_n"
  ],
  "sw-qa-dst-leapday-date-vectors": [
    "dst_n",
    "epch_n",
    "leap_n",
    "min_tot"
  ],
  "sw-qa-expand-contract-migration-qa": [
    "bf_n",
    "ctr_n",
    "exp_n",
    "sw_n"
  ],
  "sw-qa-feature-flag-combo-matrix": [
    "dep_n",
    "flags_n",
    "max_cmb",
    "mux_n"
  ],
  "sw-qa-float-ulp-boundary-vectors": [
    "inf_n",
    "nan_n",
    "ulp_max",
    "vecs_n"
  ],
  "sw-qa-fsm-transition-coverage": [
    "edges_n",
    "grds_n",
    "hit_n",
    "min_bps"
  ],
  "sw-qa-orphan-test-fixture-prune": [
    "fixture_tree",
    "test_refs"
  ],
  "sw-qa-path-traversal-fuzz-vectors": [
    "blk_n",
    "dot_n",
    "sym_n",
    "tot_n"
  ],
  "sw-qa-perf-flame-diff-hotspot": [
    "base_stacks",
    "cap_bps",
    "pr_stacks"
  ],
  "sw-qa-playwright-trace-flaky-diff": [
    "fail_trace",
    "pass_trace"
  ],
  "sw-qa-release-checksum-gpg-verify": [
    "gpg_log",
    "sha_log"
  ],
  "sw-qa-release-cherrypick-parity": [
    "blk_n",
    "cfl_n",
    "max_gap",
    "mrg_n"
  ],
  "sw-qa-release-notes-breaking-audit": [
    "doc_n",
    "maj_n",
    "min_bps",
    "prs_n"
  ],
  "sw-qa-rollback-runbook-verify": [
    "rto_min",
    "sla_min",
    "steps_n",
    "ver_n"
  ],
  "sw-qa-schema-fuzz-corrupt-corpus": [
    "schema_spec"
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
        "cry_exp": "sw-qa-crypto-export-flag-gate",
        "cve_tri": "sw-qa-cve-reachability-triage",
        "qpl_reg": "sw-qa-db-query-plan-regression-gate",
        "rbt_mig": "sw-qa-db-rollback-roundtrip-test",
        "dsk_cmp": "sw-qa-deser-nminus1-compat-suite",
    }

    def fn_render_cry(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dp = u.int_in(d["deps_n"], 1, 50000)
        ec = u.int_in(d["enc_cnt"], 0, 50000)
        ex = u.int_in(d["exm_cnt"], 0, 50000)
        mx = u.int_in(d["max_enc"], 0, 50000)
        if None in (dp, ec, ex, mx) or ec > dp or ex > ec:
            return u.inv(tid, "bad_input")
        net = ec - ex
        ebps = u.div_he(net * 10000, dp)
        return {
            "task_id": tid,
            "status": "valid",
            "net_enc": net,
            "enc_bps": ebps,
            "gate_pass": net <= mx,
        }

    def fn_render_cve(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cv = u.int_in(d["cves_n"], 1, 10000)
        rc = u.int_in(d["reach_n"], 0, 10000)
        cr = u.int_in(d["crit_n"], 0, 10000)
        mc = u.int_in(d["max_crit"], 0, 10000)
        if None in (cv, rc, cr, mc) or rc > cv or cr > rc:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rc * 10000, cv)
        unr = cv - rc
        return {
            "task_id": tid,
            "status": "valid",
            "reach_bps": rbps,
            "unreach_n": unr,
            "block_rel": cr > mc,
        }

    def fn_render_qpl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bm = u.int_in(d["base_ms"], 1, 10**6)
        pm = u.int_in(d["pr_ms"], 1, 10**6)
        sc = u.int_in(d["scans_n"], 0, 5000)
        lb = u.int_in(d["lim_bps"], 100, 50000)
        if None in (bm, pm, sc, lb):
            return u.inv(tid, "bad_input")
        dl = pm - bm
        dbps = u.div_he(dl * 10000, bm)
        return {
            "task_id": tid,
            "status": "valid",
            "delta_ms": dl,
            "delta_bps": dbps,
            "plan_alert": dbps > lb or sc > 0,
        }

    def fn_render_rbt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["migrations"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
            return u.inv(tid, "bad_input")
        def _parse_stmt(sql):
            ws = sql.split()
            up = [w.upper() for w in ws]
            if len(ws) == 3 and up[0] == "CREATE" and up[1] == "TABLE":
                return ("create_tbl", ws[2].lower())
            if len(ws) == 3 and up[0] == "DROP" and up[1] == "TABLE":
                return ("drop_tbl", ws[2].lower())
            if len(ws) == 5 and up[0] == "DROP" and up[1] == "TABLE" and up[2] == "IF" and up[3] == "EXISTS":
                return ("drop_tbl", ws[4].lower())
            if len(ws) == 3 and up[0] == "ADD" and up[1] == "COLUMN" and "." in ws[2]:
                return ("add_col", ws[2].lower())
            if len(ws) == 3 and up[0] == "DROP" and up[1] == "COLUMN" and "." in ws[2]:
                return ("drop_col", ws[2].lower())
            return None
        by_ver = {}
        segs = [x.strip() for x in s.split(";")]
        if not (1 <= len(segs) <= 40):
            return u.inv(tid, "bad_input")
        for seg in segs:
            if not seg:
                return u.inv(tid, "bad_input")
            cols = seg.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            ver, dr, sql = cols[0].strip(), cols[1].strip(), cols[2].strip()
            if not u.digits(ver) or len(ver) > 8 or dr not in ("up", "down"):
                return u.inv(tid, "bad_input")
            st = _parse_stmt(sql)
            if st is None:
                return u.inv(tid, "bad_input")
            bucket = by_ver.setdefault(ver, {})
            if dr in bucket:
                return u.inv(tid, "bad_input")
            bucket[dr] = st
        unpaired = []
        non_idem = []
        for ver in sorted(by_ver):
            mp = by_ver[ver]
            if "up" not in mp or "down" not in mp:
                unpaired.append(ver)
                continue
            uk, uo = mp["up"]
            dk, do = mp["down"]
            ok_pair = (uk == "create_tbl" and dk == "drop_tbl" and uo == do) or (uk == "add_col" and dk == "drop_col" and uo == do)
            if not ok_pair:
                non_idem.append(ver)
        return {
            "task_id": tid,
            "status": "valid",
            "version_count": len(by_ver),
            "unpaired_vers": unpaired,
            "non_idempotent_vers": non_idem,
            "idempotent": (not unpaired) and (not non_idem),
        }

    def fn_render_dsk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cs = u.int_in(d["cases_n"], 1, 20000)
        fw = u.int_in(d["fwd_ok"], 0, 20000)
        bw = u.int_in(d["bwd_ok"], 0, 20000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (cs, fw, bw, mb) or fw > cs or bw > cs:
            return u.inv(tid, "bad_input")
        both = min(fw, bw)
        cbps = u.div_he(both * 10000, cs)
        return {
            "task_id": tid,
            "status": "valid",
            "min_ok": both,
            "compat_bps": cbps,
            "skew_pass": cbps >= mb,
        }

    RENDER_FNS = {
        "sw-qa-crypto-export-flag-gate": fn_render_cry,
        "sw-qa-cve-reachability-triage": fn_render_cve,
        "sw-qa-db-query-plan-regression-gate": fn_render_qpl,
        "sw-qa-db-rollback-roundtrip-test": fn_render_rbt,
        "sw-qa-deser-nminus1-compat-suite": fn_render_dsk,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "doc_snp": "sw-qa-docs-code-snippet-compile",
        "dst_vec": "sw-qa-dst-leapday-date-vectors",
        "exp_mig": "sw-qa-expand-contract-migration-qa",
        "flg_mat": "sw-qa-feature-flag-combo-matrix",
        "ulp_vec": "sw-qa-float-ulp-boundary-vectors",
    }

    def fn_render_doc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["snips_n"], 1, 50000)
        ps = u.int_in(d["pass_n"], 0, 50000)
        sk = u.int_in(d["skip_n"], 0, 50000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (sn, ps, sk, mb) or ps + sk > sn or sn == sk:
            return u.inv(tid, "bad_input")
        run = sn - sk
        pbps = u.div_he(ps * 10000, run)
        return {
            "task_id": tid,
            "status": "valid",
            "run_n": run,
            "pass_bps": pbps,
            "docs_ok": pbps >= mb,
        }

    def fn_render_dst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ds = u.int_in(d["dst_n"], 0, 5000)
        lp = u.int_in(d["leap_n"], 0, 5000)
        ep = u.int_in(d["epch_n"], 0, 5000)
        mt = u.int_in(d["min_tot"], 1, 15000)
        if None in (ds, lp, ep, mt):
            return u.inv(tid, "bad_input")
        tot = ds + lp + ep
        gap = max(0, mt - tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_vec": tot,
            "short_n": gap,
            "cov_ok": gap == 0 and ds > 0 and lp > 0 and ep > 0,
        }

    def fn_render_exm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ex = u.int_in(d["exp_n"], 1, 5000)
        bf = u.int_in(d["bf_n"], 0, 5000)
        sw = u.int_in(d["sw_n"], 0, 5000)
        ct = u.int_in(d["ctr_n"], 0, 5000)
        if None in (ex, bf, sw, ct):
            return u.inv(tid, "bad_input")
        ord_ok = ex >= bf >= sw >= ct
        tot = ex + bf + sw + ct
        return {
            "task_id": tid,
            "status": "valid",
            "steps_n": tot,
            "rem_ctr": max(0, sw - ct),
            "order_ok": ord_ok,
        }

    def fn_render_flg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["flags_n"], 1, 16)
        mx = u.int_in(d["mux_n"], 0, 500)
        dp = u.int_in(d["dep_n"], 0, 500)
        mc = u.int_in(d["max_cmb"], 1, 100000)
        if None in (fl, mx, dp, mc):
            return u.inv(tid, "bad_input")
        raw = 1 << fl
        pruned = max(1, raw - mx - dp)
        return {
            "task_id": tid,
            "status": "valid",
            "raw_cmb": raw,
            "net_cmb": pruned,
            "within_cap": pruned <= mc,
        }

    def fn_render_ulp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vc = u.int_in(d["vecs_n"], 1, 50000)
        nn = u.int_in(d["nan_n"], 0, 50000)
        nf = u.int_in(d["inf_n"], 0, 50000)
        um = u.int_in(d["ulp_max"], 0, 1000)
        if None in (vc, nn, nf, um) or nn + nf > vc:
            return u.inv(tid, "bad_input")
        sp = nn + nf
        sbps = u.div_he(sp * 10000, vc)
        return {
            "task_id": tid,
            "status": "valid",
            "spec_n": sp,
            "spec_bps": sbps,
            "ulp_ok": um <= 2 and sp >= 4,
        }

    RENDER_FNS = {
        "sw-qa-docs-code-snippet-compile": fn_render_doc,
        "sw-qa-dst-leapday-date-vectors": fn_render_dst,
        "sw-qa-expand-contract-migration-qa": fn_render_exm,
        "sw-qa-feature-flag-combo-matrix": fn_render_flg,
        "sw-qa-float-ulp-boundary-vectors": fn_render_ulp,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "fsm_cov": "sw-qa-fsm-transition-coverage",
        "orp_fix": "sw-qa-orphan-test-fixture-prune",
        "pth_fuz": "sw-qa-path-traversal-fuzz-vectors",
        "flm_hot": "sw-qa-perf-flame-diff-hotspot",
        "pw_flk": "sw-qa-playwright-trace-flaky-diff",
    }

    def fn_render_fsm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ed = u.int_in(d["edges_n"], 1, 50000)
        ht = u.int_in(d["hit_n"], 0, 50000)
        gr = u.int_in(d["grds_n"], 0, 10000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (ed, ht, gr, mb) or ht > ed:
            return u.inv(tid, "bad_input")
        cbps = u.div_he(ht * 10000, ed)
        unc = ed - ht
        return {
            "task_id": tid,
            "status": "valid",
            "cov_bps": cbps,
            "uncov_n": unc,
            "full_cov": cbps >= mb,
        }

    def fn_render_orp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        def _clean(v):
            if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
                return None
            s = v.strip()
            if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return None
            return s
        def _safe_path(p):
            if not p or len(p) > 80 or p.startswith("/") or ".." in p or any(c.isspace() for c in p):
                return False
            return all(c.isalnum() or c in "_-./" for c in p)
        ft = _clean(d["fixture_tree"])
        tr = _clean(d["test_refs"])
        if ft is None or tr is None:
            return u.inv(tid, "bad_input")
        fix_kb = {}
        f_segs = [x.strip() for x in ft.split(";")]
        if not (1 <= len(f_segs) <= 40):
            return u.inv(tid, "bad_input")
        for seg in f_segs:
            if not seg:
                return u.inv(tid, "bad_input")
            cols = seg.split("|")
            if len(cols) != 2 or not cols[0].strip().startswith("path=") or not cols[1].strip().startswith("kb="):
                return u.inv(tid, "bad_input")
            fp = cols[0].strip()[5:].strip()
            kb_s = cols[1].strip()[3:].strip()
            if not _safe_path(fp) or fp in fix_kb or not u.digits(kb_s):
                return u.inv(tid, "bad_input")
            kb = int(kb_s)
            if not (1 <= kb <= 100000):
                return u.inv(tid, "bad_input")
            fix_kb[fp] = kb
        refs = set()
        t_seen = set()
        t_segs = [x.strip() for x in tr.split(";")]
        if not (1 <= len(t_segs) <= 40):
            return u.inv(tid, "bad_input")
        for seg in t_segs:
            if not seg:
                return u.inv(tid, "bad_input")
            cols = seg.split("|")
            if len(cols) != 2 or not cols[0].strip().startswith("test=") or not cols[1].strip().startswith("refs="):
                return u.inv(tid, "bad_input")
            tf = cols[0].strip()[5:].strip()
            rf = cols[1].strip()[5:].strip()
            if not _safe_path(tf) or tf in t_seen or not rf:
                return u.inv(tid, "bad_input")
            t_seen.add(tf)
            if rf != "none":
                for rp in rf.split(","):
                    p = rp.strip()
                    if not _safe_path(p):
                        return u.inv(tid, "bad_input")
                    refs.add(p)
        orphs = sorted(p for p in fix_kb if p not in refs)
        dangs = sorted(p for p in refs if p not in fix_kb)
        okb = sum(fix_kb[p] for p in orphs)
        tkb = sum(fix_kb.values())
        return {
            "task_id": tid,
            "status": "valid",
            "fixture_count": len(fix_kb),
            "orphan_files": orphs,
            "dangling_refs": dangs,
            "orphan_kb": okb,
            "save_bps": u.div_he(okb * 10000, tkb),
            "prune_req": len(orphs) > 0,
        }

    def fn_render_pth(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dt = u.int_in(d["dot_n"], 0, 10000)
        sy = u.int_in(d["sym_n"], 0, 10000)
        bk = u.int_in(d["blk_n"], 0, 20000)
        tt = u.int_in(d["tot_n"], 1, 20000)
        if None in (dt, sy, bk, tt) or dt + sy > tt or bk > tt:
            return u.inv(tid, "bad_input")
        esc = tt - bk
        bbps = u.div_he(bk * 10000, tt)
        return {
            "task_id": tid,
            "status": "valid",
            "escape_n": esc,
            "block_bps": bbps,
            "safe_all": esc == 0,
        }

    def fn_render_flm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        b_raw = u.str_id(d["base_stacks"], 360)
        p_raw = u.str_id(d["pr_stacks"], 360)
        cap = u.int_in(d["cap_bps"], 100, 50000)
        if b_raw is None or p_raw is None or cap is None:
            return u.inv(tid, "bad_input")
        def _parse_folded(raw_s):
            rows = [x.strip() for x in raw_s.split("|")]
            if not (1 <= len(rows) <= 20):
                return None, 0
            leaves = {}
            tot = 0
            for r in rows:
                if " " not in r:
                    return None, 0
                stk, cnt_s = r.rsplit(" ", 1)
                cnt = u.csv_int(cnt_s, 1, 10000000)
                if cnt is None or not stk:
                    return None, 0
                frames = stk.split(";")
                if not (1 <= len(frames) <= 12):
                    return None, 0
                for fr in frames:
                    if not fr or not all(c.isascii() and (c.isalnum() or c in "_.:/-") for c in fr):
                        return None, 0
                leaf = frames[-1]
                leaves[leaf] = leaves.get(leaf, 0) + cnt
                tot += cnt
            return leaves, tot
        b_leaf, b_tot = _parse_folded(b_raw)
        p_leaf, p_tot = _parse_folded(p_raw)
        if b_leaf is None or p_leaf is None:
            return u.inv(tid, "bad_input")
        dl = p_tot - b_tot
        dbps = u.div_he(dl * 10000, b_tot)
        best_fr = "none"
        best_dl = 0
        for fr in sorted(set(b_leaf) | set(p_leaf)):
            fd = p_leaf.get(fr, 0) - b_leaf.get(fr, 0)
            if fd > best_dl:
                best_dl = fd
                best_fr = fr
        return {
            "task_id": tid,
            "status": "valid",
            "base_total": b_tot,
            "pr_total": p_tot,
            "delta_samples": dl,
            "delta_bps": dbps,
            "top_hotspot": best_fr,
            "hotspot_delta": best_dl,
            "regressed": dbps > cap,
        }

    def fn_render_pwf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        p_raw = u.str_id(d["pass_trace"], 360)
        f_raw = u.str_id(d["fail_trace"], 360)
        if p_raw is None or f_raw is None:
            return u.inv(tid, "bad_input")
        def _parse_trace(raw_s):
            rows = [x.strip() for x in raw_s.split("|")]
            if not (1 <= len(rows) <= 20):
                return None
            evs = []
            for r in rows:
                cols = [c.strip() for c in r.split(";")]
                if len(cols) != 3:
                    return None
                kind, tgt, outc = cols
                if kind not in ("net", "console", "action"):
                    return None
                if not (1 <= len(tgt) <= 80) or not all(c.isascii() and (c.isalnum() or c in "_.:/#=?&+-") for c in tgt):
                    return None
                if not (1 <= len(outc) <= 40) or not all(c.isascii() and (c.isalnum() or c in "_.:/-") for c in outc):
                    return None
                evs.append((kind, tgt, outc))
            return evs
        p_ev = _parse_trace(p_raw)
        f_ev = _parse_trace(f_raw)
        if p_ev is None or f_ev is None:
            return u.inv(tid, "bad_input")
        div_idx = -1
        div_tgt = "none"
        f_outc = "none"
        lim = min(len(p_ev), len(f_ev))
        for idx in range(lim):
            if p_ev[idx] != f_ev[idx]:
                div_idx = idx
                div_tgt = f_ev[idx][1]
                f_outc = f_ev[idx][2]
                break
        if div_idx == -1 and len(p_ev) != len(f_ev):
            div_idx = lim
            if len(f_ev) > len(p_ev):
                div_tgt = f_ev[lim][1]
                f_outc = f_ev[lim][2]
            else:
                div_tgt = p_ev[lim][1]
                f_outc = "missing"
        net_err = 0
        con_err = 0
        for kind, _tgt, outc in f_ev:
            if kind == "net":
                if outc == "timeout" or (u.digits(outc) and len(outc) <= 4 and int(outc) >= 400):
                    net_err += 1
            elif kind == "console" and outc == "err":
                con_err += 1
        return {
            "task_id": tid,
            "status": "valid",
            "pass_events": len(p_ev),
            "fail_events": len(f_ev),
            "first_div_idx": div_idx,
            "diverged_target": div_tgt,
            "fail_outcome": f_outc,
            "fail_net_errors": net_err,
            "fail_console_errors": con_err,
            "diverged": div_idx != -1,
        }

    RENDER_FNS = {
        "sw-qa-fsm-transition-coverage": fn_render_fsm,
        "sw-qa-orphan-test-fixture-prune": fn_render_orp,
        "sw-qa-path-traversal-fuzz-vectors": fn_render_pth,
        "sw-qa-perf-flame-diff-hotspot": fn_render_flm,
        "sw-qa-playwright-trace-flaky-diff": fn_render_pwf,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "gpg_chk": "sw-qa-release-checksum-gpg-verify",
        "chp_par": "sw-qa-release-cherrypick-parity",
        "brk_aud": "sw-qa-release-notes-breaking-audit",
        "rbk_vfy": "sw-qa-rollback-runbook-verify",
        "sfz_crp": "sw-qa-schema-fuzz-corrupt-corpus",
    }

    def fn_render_gpg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        s_raw = u.str_id(d["sha_log"], 360)
        g_raw = u.str_id(d["gpg_log"], 360)
        if s_raw is None or g_raw is None:
            return u.inv(tid, "bad_input")
        def _safe_art(nm):
            return (
                1 <= len(nm) <= 80
                and ".." not in nm
                and all(c.isascii() and (c.isalnum() or c in "._-") for c in nm)
            )
        sha_rows = [x.strip() for x in s_raw.split("|")]
        gpg_rows = [x.strip() for x in g_raw.split("|")]
        if not (1 <= len(sha_rows) <= 20) or not (1 <= len(gpg_rows) <= 20):
            return u.inv(tid, "bad_input")
        sha_map = {}
        for r in sha_rows:
            if ": " not in r:
                return u.inv(tid, "bad_input")
            art, st = r.split(": ", 1)
            art, st = art.strip(), st.strip()
            if not _safe_art(art) or art in sha_map or st not in ("OK", "FAILED", "MISSING"):
                return u.inv(tid, "bad_input")
            sha_map[art] = st
        gpg_map = {}
        for r in gpg_rows:
            cols = [c.strip() for c in r.split(";")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            art, sig_st, key_st = cols
            if not _safe_art(art) or art in gpg_map:
                return u.inv(tid, "bad_input")
            if sig_st not in ("GOODSIG", "BADSIG", "ERRSIG") or key_st not in ("VALID", "EXPIRED", "REVOKED"):
                return u.inv(tid, "bad_input")
            gpg_map[art] = (sig_st, key_st)
        sha_fail = sorted(a for a, st in sha_map.items() if st != "OK")
        gpg_fail = sorted(a for a in sha_map if a not in gpg_map or gpg_map[a][0] != "GOODSIG" or gpg_map[a][1] != "VALID")
        ext_sigs = sorted(a for a in gpg_map if a not in sha_map)
        rev_cnt = sum(1 for _, ks in gpg_map.values() if ks == "REVOKED")
        return {
            "task_id": tid,
            "status": "valid",
            "artifact_count": len(sha_map),
            "sha_failed": sha_fail,
            "gpg_failed": gpg_fail,
            "extra_sigs": ext_sigs,
            "revoked_count": rev_cnt,
            "pub_ok": not sha_fail and not gpg_fail and not ext_sigs and rev_cnt == 0,
        }

    def fn_render_chp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bk = u.int_in(d["blk_n"], 1, 5000)
        mg = u.int_in(d["mrg_n"], 0, 5000)
        cf = u.int_in(d["cfl_n"], 0, 5000)
        mx = u.int_in(d["max_gap"], 0, 5000)
        if None in (bk, mg, cf, mx) or mg > bk or cf > bk:
            return u.inv(tid, "bad_input")
        gap = bk - mg
        pbps = u.div_he(mg * 10000, bk)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_n": gap,
            "parity_bps": pbps,
            "cut_ok": gap <= mx and cf == 0,
        }

    def fn_render_brk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["prs_n"], 1, 5000)
        dc = u.int_in(d["doc_n"], 0, 5000)
        mj = u.int_in(d["maj_n"], 1, 5000)
        mb = u.int_in(d["min_bps"], 100, 10000)
        if None in (pr, dc, mj, mb) or dc > pr or mj > pr:
            return u.inv(tid, "bad_input")
        undoc = pr - dc
        dbps = u.div_he(dc * 10000, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "undoc_n": undoc,
            "doc_bps": dbps,
            "notes_ok": dbps >= mb,
        }

    def fn_render_rbk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["steps_n"], 1, 500)
        vr = u.int_in(d["ver_n"], 0, 500)
        rt = u.int_in(d["rto_min"], 1, 1440)
        sl = u.int_in(d["sla_min"], 1, 1440)
        if None in (st, vr, rt, sl) or vr > st:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vr * 10000, st)
        buf = sl - rt
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "sla_buf": buf,
            "ready_ok": vr == st and buf >= 0,
        }

    def fn_render_sfz(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["schema_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
            return u.inv(tid, "bad_input")
        segs = [x.strip() for x in s.split(";")]
        if not (1 <= len(segs) <= 15):
            return u.inv(tid, "bad_input")
        fields = {}
        for seg in segs:
            if not seg:
                return u.inv(tid, "bad_input")
            cols = seg.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            kv = {}
            for col in cols:
                if "=" not in col:
                    return u.inv(tid, "bad_input")
                k, v = col.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"field", "type", "req"}:
                return u.inv(tid, "bad_input")
            fn, ft, fr = kv["field"], kv["type"], kv["req"]
            if len(fn) > 40 or fn in fields or not (fn[0].isalpha() or fn[0] == "_") or any(not (c.isalnum() or c == "_") for c in fn):
                return u.inv(tid, "bad_input")
            if ft not in ("int", "str", "bool") or fr not in ("true", "false"):
                return u.inv(tid, "bad_input")
            fields[fn] = (ft, fr == "true")
        vecs = ["empty_obj", "truncated_eof"]
        req_n = 0
        for fn in sorted(fields):
            ft, is_r = fields[fn]
            vecs.append(f"wrong_type:{fn}")
            if is_r:
                req_n += 1
                vecs.append(f"missing_req:{fn}")
            if ft == "int":
                vecs.append(f"int_overflow:{fn}")
            elif ft == "str":
                vecs.append(f"oversize_str:{fn}")
        vecs.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "field_count": len(fields),
            "required_count": req_n,
            "vector_count": len(vecs),
            "vectors": vecs,
        }

    RENDER_FNS = {
        "sw-qa-release-checksum-gpg-verify": fn_render_gpg,
        "sw-qa-release-cherrypick-parity": fn_render_chp,
        "sw-qa-release-notes-breaking-audit": fn_render_brk,
        "sw-qa-rollback-runbook-verify": fn_render_rbk,
        "sw-qa-schema-fuzz-corrupt-corpus": fn_render_sfz,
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
