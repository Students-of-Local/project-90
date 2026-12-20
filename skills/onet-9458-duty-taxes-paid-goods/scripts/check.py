#!/usr/bin/env python3
"""Clean-room independent verifier for onet-9458-duty-taxes-paid-goods."""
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
  "gov-re-survey-encroach-checklist": "gov-re-survey-encroach-checklist",
  "gov-re-tax-proration-365-vs-360": "gov-re-tax-proration-365-vs-360",
  "gov-re-tenant-estoppel-parity": "gov-re-tenant-estoppel-parity",
  "gov-re-ti-allowance-drawdown": "gov-re-ti-allowance-drawdown",
  "gov-re-valueadd-yield-on-cost": "gov-re-valueadd-yield-on-cost",
  "gov-re-well-gpm-coliform-check": "gov-re-well-gpm-coliform-check",
  "office-lease-escalation": "office-lease-escalation",
  "onet-9458-duty-taxes-paid-goods": "onet-9458-duty-taxes-paid-goods",
  "sw-qa-semver-public-api-diff": "sw-qa-semver-public-api-diff",
  "sw-qa-slow-test-mock-offenders": "sw-qa-slow-test-mock-offenders",
  "sw-qa-slsa-provenance-verify": "sw-qa-slsa-provenance-verify",
  "sw-qa-snapshot-drift-triage": "sw-qa-snapshot-drift-triage",
  "sw-qa-sql-equivalence-fixture": "sw-qa-sql-equivalence-fixture",
  "sw-qa-stage-prod-config-parity": "sw-qa-stage-prod-config-parity",
  "sw-qa-synthetic-seed-determinism": "sw-qa-synthetic-seed-determinism",
  "sw-qa-synthetic-smoke-checklist": "sw-qa-synthetic-smoke-checklist",
  "sw-qa-test-sharding-spec-deps": "sw-qa-test-sharding-spec-deps",
  "sw-qa-unicode-fuzz-vectors": "sw-qa-unicode-fuzz-vectors",
  "sw-qa-vcr-cassette-scrub": "sw-qa-vcr-cassette-scrub",
  "sw-qa-visual-diff-mask-lint": "sw-qa-visual-diff-mask-lint"
}
REQ_FIELDS = {
  "gov-re-survey-encroach-checklist": [
    "bounds_n",
    "encroach_n",
    "easem_n"
  ],
  "gov-re-tax-proration-365-vs-360": [
    "ann_usd",
    "days_held",
    "basis_d"
  ],
  "gov-re-tenant-estoppel-parity": [
    "leases_n",
    "signed_n",
    "var_n"
  ],
  "gov-re-ti-allowance-drawdown": [
    "sqft_n",
    "allow_psf",
    "drawn_usd"
  ],
  "gov-re-valueadd-yield-on-cost": [
    "acq_kusd",
    "capex_kusd",
    "noi_kusd"
  ],
  "gov-re-well-gpm-coliform-check": [
    "gpm_x10",
    "coliform_n",
    "nitrate_x10"
  ],
  "office-lease-escalation": [
    "base_usd",
    "bump_bps",
    "years_n"
  ],
  "onet-9458-duty-taxes-paid-goods": [
    "val_usd",
    "duty_bps",
    "vat_bps"
  ],
  "sw-qa-semver-public-api-diff": [
    "old_api",
    "new_api"
  ],
  "sw-qa-slow-test-mock-offenders": [
    "timings",
    "src_spec",
    "slow_ms"
  ],
  "sw-qa-slsa-provenance-verify": [
    "arts_n",
    "sha_ok",
    "sig_ok"
  ],
  "sw-qa-snapshot-drift-triage": [
    "hunks_n",
    "ephem_n",
    "real_n"
  ],
  "sw-qa-sql-equivalence-fixture": [
    "schema_spec",
    "seed_rows",
    "orig_sql",
    "ref_sql"
  ],
  "sw-qa-stage-prod-config-parity": [
    "prod_keys",
    "stg_keys",
    "drift_n"
  ],
  "sw-qa-synthetic-seed-determinism": [
    "runs_n",
    "same_hash",
    "workers_n"
  ],
  "sw-qa-synthetic-smoke-checklist": [
    "routes_n",
    "probed_n",
    "ok200_n"
  ],
  "sw-qa-test-sharding-spec-deps": [
    "specs_n",
    "shards_k",
    "lock_clsh"
  ],
  "sw-qa-unicode-fuzz-vectors": [
    "vecs_n",
    "pass_n",
    "rtl_n"
  ],
  "sw-qa-vcr-cassette-scrub": [
    "cassette_raw"
  ],
  "sw-qa-visual-diff-mask-lint": [
    "views_n",
    "masked_n",
    "thresh_bps"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "gov-re-survey-encroach-checklist": [
    "bounds_n",
    "easem_n",
    "encroach_n"
  ],
  "gov-re-tax-proration-365-vs-360": [
    "ann_usd",
    "basis_d",
    "days_held"
  ],
  "gov-re-tenant-estoppel-parity": [
    "leases_n",
    "signed_n",
    "var_n"
  ],
  "gov-re-ti-allowance-drawdown": [
    "allow_psf",
    "drawn_usd",
    "sqft_n"
  ],
  "gov-re-valueadd-yield-on-cost": [
    "acq_kusd",
    "capex_kusd",
    "noi_kusd"
  ],
  "gov-re-well-gpm-coliform-check": [
    "coliform_n",
    "gpm_x10",
    "nitrate_x10"
  ],
  "office-lease-escalation": [
    "base_usd",
    "bump_bps",
    "years_n"
  ],
  "onet-9458-duty-taxes-paid-goods": [
    "duty_bps",
    "val_usd",
    "vat_bps"
  ],
  "sw-qa-semver-public-api-diff": [
    "new_api",
    "old_api"
  ],
  "sw-qa-slow-test-mock-offenders": [
    "slow_ms",
    "src_spec",
    "timings"
  ],
  "sw-qa-slsa-provenance-verify": [
    "arts_n",
    "sha_ok",
    "sig_ok"
  ],
  "sw-qa-snapshot-drift-triage": [
    "ephem_n",
    "hunks_n",
    "real_n"
  ],
  "sw-qa-sql-equivalence-fixture": [
    "orig_sql",
    "ref_sql",
    "schema_spec",
    "seed_rows"
  ],
  "sw-qa-stage-prod-config-parity": [
    "drift_n",
    "prod_keys",
    "stg_keys"
  ],
  "sw-qa-synthetic-seed-determinism": [
    "runs_n",
    "same_hash",
    "workers_n"
  ],
  "sw-qa-synthetic-smoke-checklist": [
    "ok200_n",
    "probed_n",
    "routes_n"
  ],
  "sw-qa-test-sharding-spec-deps": [
    "lock_clsh",
    "shards_k",
    "specs_n"
  ],
  "sw-qa-unicode-fuzz-vectors": [
    "pass_n",
    "rtl_n",
    "vecs_n"
  ],
  "sw-qa-vcr-cassette-scrub": [
    "cassette_raw"
  ],
  "sw-qa-visual-diff-mask-lint": [
    "masked_n",
    "thresh_bps",
    "views_n"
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
        "dty_tx": "onet-9458-duty-taxes-paid-goods",
        "smv_df": "sw-qa-semver-public-api-diff",
        "slw_mk": "sw-qa-slow-test-mock-offenders",
        "sls_pr": "sw-qa-slsa-provenance-verify",
        "snp_dr": "sw-qa-snapshot-drift-triage",
    }

    def fn_check_dt(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["val_usd"], 1, 10000000)
        r1 = u.int_in(d["duty_bps"], 0, 10000)
        r2 = u.int_in(d["vat_bps"], 0, 5000)
        if any(x is None for x in (v, r1, r2)):
            return u.inv(tid, "bad_input")
        dty = rhe(v * r1, 10000)
        vat = rhe((v + dty) * r2, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "duty_usd": dty,
            "total_tax": dty + vat,
            "high_tariff": not (r1 < 1000),
        }

    def fn_check_sv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o_raw = u.str_id(d["old_api"], 200)
        n_raw = u.str_id(d["new_api"], 200)
        if o_raw is None or n_raw is None:
            return u.inv(tid, "bad_input")

        def parse_tbl(s):
            tbl = {}
            for row in s.split("|"):
                t = row.strip()
                sp = t.find(" ")
                if sp <= 0:
                    return None
                kd, body = t[:sp], t[sp + 1:].strip()
                if kd == "const":
                    eq = body.find("=")
                    if eq <= 0:
                        return None
                    k, ty = body[:eq].strip(), body[eq + 1:].strip()
                    if not k or not ty or k in tbl:
                        return None
                    tbl[k] = ("const", (), (), ty)
                elif kd in ("fn", "cls"):
                    i1, i2 = body.find("("), body.find(")")
                    if i1 <= 0 or i2 <= i1:
                        return None
                    k = body[:i1].strip()
                    args = body[i1 + 1:i2].strip()
                    after = body[i2 + 1:].strip()
                    rt = ""
                    if after:
                        if not after.startswith("->"):
                            return None
                        rt = after[2:].strip()
                    rq, op = [], []
                    if args:
                        in_opt = False
                        for a in args.split(","):
                            a = a.strip()
                            if not a:
                                return None
                            if "=" in a:
                                nm = a[:a.find("=")].strip()
                                if not nm:
                                    return None
                                op.append(nm)
                                in_opt = True
                            else:
                                if in_opt:
                                    return None
                                rq.append(a)
                    if not k or k in tbl:
                        return None
                    tbl[k] = (kd, tuple(rq), tuple(op), rt)
                else:
                    return None
            return tbl if tbl else None

        ot, nt = parse_tbl(o_raw), parse_tbl(n_raw)
        if ot is None or nt is None:
            return u.inv(tid, "bad_input")
        rem = sorted(set(ot) - set(nt))
        add = sorted(set(nt) - set(ot))
        brk = set(rem)
        mnr = set(add)
        for k in set(ot) & set(nt):
            a, b = ot[k], nt[k]
            if a[0] != b[0] or (a[3] and a[3] != b[3]) or a[1] != b[1] or len(b[2]) < len(a[2]) or b[2][:len(a[2])] != a[2]:
                brk.add(k)
            elif len(b[2]) > len(a[2]) or (not a[3] and b[3]):
                mnr.add(k)
        bl = sorted(brk)
        ml = sorted(mnr)
        bmp = "major" if bl else ("minor" if ml else "patch")
        return {
            "task_id": tid,
            "status": "valid",
            "bump": bmp,
            "breaking_syms": bl,
            "added_syms": ml,
            "removed_count": len(rem),
            "added_count": len(add),
            "major_req": bool(bl),
            "minor_req": (not bl) and bool(ml),
        }

    def fn_check_sm(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        tm = u.str_id(d["timings"], 180)
        sc = u.str_id(d["src_spec"], 200)
        ms_lim = u.int_in(d["slow_ms"], 50, 60000)
        if any(x is None for x in (tm, sc, ms_lim)):
            return u.inv(tid, "bad_input")
        times = {}
        for item in tm.split("|"):
            eq = item.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = item[:eq].strip(), item[eq + 1:].strip()
            if not k or not u.digits(v) or k in times:
                return u.inv(tid, "bad_input")
            times[k] = int(v)
        if not times:
            return u.inv(tid, "bad_input")
        ast_map = {}
        for item in sc.split("|"):
            gt = item.find(">")
            if gt <= 0:
                return u.inv(tid, "bad_input")
            k = item[:gt].strip()
            if not k or k in ast_map:
                return u.inv(tid, "bad_input")
            ast_map[k] = [x.strip() for x in item[gt + 1:].split(";") if x.strip()]
        slp, unm, slw = [], [], []
        for k in sorted(times):
            if times[k] >= ms_lim:
                slw.append(k)
            ops = ast_map.get(k, [])
            if any("sleep(" in o for o in ops):
                slp.append(k)
            net = any(any(p in o for p in ("requests.", "urllib.", "httpx.", "http.get", "fetch(")) for o in ops)
            mk = any(any(p in o for p in ("mock.patch", "monkeypatch", "responses.", "vcr.", "msw.")) for o in ops)
            if net and not mk:
                unm.append(k)
        bad = len(set(slp) | set(unm))
        return {
            "task_id": tid,
            "status": "valid",
            "test_count": len(times),
            "sleep_tests": slp,
            "unmocked_net_tests": unm,
            "slow_tests": slw,
            "offender_count": bad,
            "offend_bps": rhe(bad * 10000, len(times)),
            "suite_clean": bad == 0,
        }

    def fn_check_sp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["arts_n"], 1, 5000)
        h = u.int_in(d["sha_ok"], 0, 5000)
        g = u.int_in(d["sig_ok"], 0, 5000)
        if any(x is None for x in (a, h, g)) or h > a or g > a:
            return u.inv(tid, "bad_input")
        gap = a - h
        ok = False
        if gap == 0 and g == a:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "unver_n": gap,
            "gate_pass": ok,
        }

    def fn_check_sd(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["hunks_n"], 1, 10000)
        e = u.int_in(d["ephem_n"], 0, 10000)
        r = u.int_in(d["real_n"], 0, 10000)
        if any(x is None for x in (h, e, r)) or (e + r) > h:
            return u.inv(tid, "bad_input")
        bps = rhe(e * 10000, h)
        return {
            "task_id": tid,
            "status": "valid",
            "known_n": e + r,
            "noise_bps": bps,
            "has_reg": r != 0,
        }

    CHECK_FNS = {
        "onet-9458-duty-taxes-paid-goods": fn_check_dt,
        "sw-qa-semver-public-api-diff": fn_check_sv,
        "sw-qa-slow-test-mock-offenders": fn_check_sm,
        "sw-qa-slsa-provenance-verify": fn_check_sp,
        "sw-qa-snapshot-drift-triage": fn_check_sd,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "sql_eq": "sw-qa-sql-equivalence-fixture",
        "cfg_pr": "sw-qa-stage-prod-config-parity",
        "sed_dt": "sw-qa-synthetic-seed-determinism",
        "smk_ck": "sw-qa-synthetic-smoke-checklist",
        "shd_dp": "sw-qa-test-sharding-spec-deps",
    }

    def fn_check_sq(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ss = u.str_id(d["schema_spec"], 100)
        sd = u.str_id(d["seed_rows"], 160)
        qa = u.str_id(d["orig_sql"], 120)
        qb = u.str_id(d["ref_sql"], 120)
        if any(x is None for x in (ss, sd, qa, qb)):
            return u.inv(tid, "bad_input")
        lp = ss.find("(")
        if lp <= 0 or not ss.endswith(")"):
            return u.inv(tid, "bad_input")
        tn = ss[:lp].strip()
        schema = []
        tmap = {}
        for seg in ss[lp + 1:-1].split(","):
            ps = seg.strip().split()
            if len(ps) != 2 or ps[1].upper() not in ("INT", "TEXT") or ps[0] in tmap:
                return u.inv(tid, "bad_input")
            schema.append(ps[0])
            tmap[ps[0]] = ps[1].upper()
        if not tn or not schema:
            return u.inv(tid, "bad_input")
        data = []
        for ln in sd.split("|"):
            cells = [x.strip() for x in ln.split(",")]
            if len(cells) != len(schema):
                return u.inv(tid, "bad_input")
            row = {}
            for col, cell in zip(schema, cells):
                if tmap[col] == "INT":
                    sgn = -1 if cell.startswith("-") else 1
                    num = cell[1:] if cell.startswith("-") else cell
                    if not u.digits(num):
                        return u.inv(tid, "bad_input")
                    row[col] = sgn * int(num)
                else:
                    row[col] = cell
            data.append(row)

        def eval_q(q):
            s = q.strip()
            if s.endswith(";"):
                s = s[:-1].strip()
            u_s = s.upper()
            if not u_s.startswith("SELECT "):
                return None
            f_pos = u_s.find(" FROM ")
            if f_pos < 0:
                return None
            proj = s[7:f_pos].strip()
            tail = s[f_pos + 6:].strip()
            t_up = tail.upper()
            lim = None
            l_pos = t_up.find(" LIMIT ")
            if l_pos >= 0:
                lv = tail[l_pos + 7:].strip()
                if not u.digits(lv):
                    return None
                lim = int(lv)
                tail = tail[:l_pos].strip()
                t_up = tail.upper()
            ocol, desc = None, False
            o_pos = t_up.find(" ORDER BY ")
            if o_pos >= 0:
                oparts = tail[o_pos + 10:].strip().split()
                if len(oparts) not in (1, 2):
                    return None
                ocol = oparts[0]
                if len(oparts) == 2:
                    if oparts[1].upper() not in ("ASC", "DESC"):
                        return None
                    desc = oparts[1].upper() == "DESC"
                tail = tail[:o_pos].strip()
                t_up = tail.upper()
            w_pos = t_up.find(" WHERE ")
            w_txt = None
            if w_pos >= 0:
                w_txt = tail[w_pos + 7:].strip()
                src_tbl = tail[:w_pos].strip()
            else:
                src_tbl = tail.strip()
            if src_tbl != tn:
                return None
            out_r = list(data)
            if w_txt is not None:
                for cl in w_txt.split(" AND "):
                    cl = cl.strip()
                    op = None
                    for o in ("!=", "<=", ">=", "=", "<", ">"):
                        if o in cl:
                            op = o
                            break
                    if op is None:
                        return None
                    idx = cl.find(op)
                    lhs, rhs = cl[:idx].strip(), cl[idx + len(op):].strip()
                    if lhs not in tmap:
                        return None
                    if tmap[lhs] == "INT":
                        sgn = -1 if rhs.startswith("-") else 1
                        num = rhs[1:] if rhs.startswith("-") else rhs
                        if not u.digits(num):
                            return None
                        val = sgn * int(num)
                    else:
                        val = rhs.strip("'")
                    flt = []
                    for rw in out_r:
                        x = rw[lhs]
                        if (op == "=" and x == val) or (op == "!=" and x != val) or (op == "<" and x < val) or (op == "<=" and x <= val) or (op == ">" and x > val) or (op == ">=" and x >= val):
                            flt.append(rw)
                    out_r = flt
            if ocol is not None:
                if ocol not in tmap:
                    return None
                out_r.sort(key=lambda r: r[ocol], reverse=desc)
            if lim is not None:
                out_r = out_r[:lim]
            pu = proj.upper()
            if pu == "COUNT(*)":
                return [[len(out_r)]]
            if pu.startswith("SUM(") and pu.endswith(")"):
                sc = proj[4:-1].strip()
                if sc not in tmap or tmap[sc] != "INT":
                    return None
                return [[sum(r[sc] for r in out_r)]]
            dist = False
            if pu.startswith("DISTINCT "):
                dist = True
                proj = proj[9:].strip()
            cols_sel = list(schema) if proj == "*" else [c.strip() for c in proj.split(",")]
            if any(c not in tmap for c in cols_sel):
                return None
            res = [[r[c] for c in cols_sel] for r in out_r]
            if dist:
                uniq = []
                for r in res:
                    if r not in uniq:
                        uniq.append(r)
                res = uniq
            return res

        ra, rb = eval_q(qa), eval_q(qb)
        if ra is None or rb is None:
            return u.inv(tid, "bad_input")
        k = min(len(ra), len(rb))
        df = abs(len(ra) - len(rb)) + sum(1 for i in range(k) if ra[i] != rb[i])
        return {
            "task_id": tid,
            "status": "valid",
            "table": tn,
            "seed_count": len(data),
            "orig_count": len(ra),
            "ref_count": len(rb),
            "rows_diff": df,
            "parity_ok": ra == rb,
        }

    def fn_check_cp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["prod_keys"], 1, 5000)
        s = u.int_in(d["stg_keys"], 0, 5000)
        r = u.int_in(d["drift_n"], 0, 5000)
        if any(x is None for x in (p, s, r)):
            return u.inv(tid, "bad_input")
        diff = abs(p - s)
        return {
            "task_id": tid,
            "status": "valid",
            "key_gap": diff,
            "parity_ok": not (diff > 0 or r > 0),
        }

    def fn_check_st(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["runs_n"], 1, 10000)
        h = u.int_in(d["same_hash"], 0, 10000)
        w = u.int_in(d["workers_n"], 1, 256)
        if any(x is None for x in (r, h, w)) or h > r:
            return u.inv(tid, "bad_input")
        bad = r - h
        bps = rhe(h * 10000, r)
        return {
            "task_id": tid,
            "status": "valid",
            "flaky_n": bad,
            "det_bps": bps,
            "det_ok": not (bad > 0),
        }

    def fn_check_sk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["routes_n"], 1, 5000)
        p = u.int_in(d["probed_n"], 0, 5000)
        k = u.int_in(d["ok200_n"], 0, 5000)
        if any(x is None for x in (r, p, k)) or p > r or k > p:
            return u.inv(tid, "bad_input")
        gap = r - p
        good = False
        if gap == 0 and k == p:
            good = True
        return {
            "task_id": tid,
            "status": "valid",
            "unprobed": gap,
            "smoke_pass": good,
        }

    def fn_check_sh(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["specs_n"], 1, 50000)
        k = u.int_in(d["shards_k"], 1, 256)
        c = u.int_in(d["lock_clsh"], 0, 10000)
        if any(x is None for x in (s, k, c)):
            return u.inv(tid, "bad_input")
        q, r = divmod(s, k)
        each = q + (1 if r else 0)
        return {
            "task_id": tid,
            "status": "valid",
            "per_shard": each,
            "lock_safe": not (c > 0),
        }

    CHECK_FNS = {
        "sw-qa-sql-equivalence-fixture": fn_check_sq,
        "sw-qa-stage-prod-config-parity": fn_check_cp,
        "sw-qa-synthetic-seed-determinism": fn_check_st,
        "sw-qa-synthetic-smoke-checklist": fn_check_sk,
        "sw-qa-test-sharding-spec-deps": fn_check_sh,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "uni_fz": "sw-qa-unicode-fuzz-vectors",
        "vcr_sc": "sw-qa-vcr-cassette-scrub",
        "vis_df": "sw-qa-visual-diff-mask-lint",
        "srv_en": "gov-re-survey-encroach-checklist",
        "tax_pr": "gov-re-tax-proration-365-vs-360",
    }

    def fn_check_uf(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vecs_n"], 1, 50000)
        p = u.int_in(d["pass_n"], 0, 50000)
        r = u.int_in(d["rtl_n"], 0, 50000)
        if any(x is None for x in (v, p, r)) or p > v or r > v:
            return u.inv(tid, "bad_input")
        bad = v - p
        bps = rhe(p * 10000, v)
        ok = False
        if bad == 0 and r > 0:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "fail_n": bad,
            "pass_bps": bps,
            "fuzz_ok": ok,
        }

    def fn_check_vs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["cassette_raw"], 210)
        if txt is None:
            return u.inv(tid, "bad_input")
        sq = ("api_key", "token", "key", "secret", "sig", "auth")
        sh = ("authorization", "cookie", "set-cookie", "x-api-key", "x-auth-token")
        vh = ("date", "x-request-id", "etag", "x-amz-request-id")
        sb = ("token", "secret", "password", "api_key", "access_token")
        vb = ("timestamp", "created_at", "nonce")
        items = []
        rc = vc = 0
        for blk in txt.split("|"):
            mp = {}
            for seg in blk.split(";"):
                s = seg.strip()
                eq = s.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = s[:eq].strip(), s[eq + 1:].strip()
                if not v or k in mp:
                    return u.inv(tid, "bad_input")
                mp[k] = v
            if not {"m", "u", "s"}.issubset(mp) or set(mp) - {"m", "u", "h", "s", "b"}:
                return u.inv(tid, "bad_input")
            m = mp["m"].upper()
            if m not in ("GET", "POST", "PUT", "PATCH", "DELETE") or not u.digits(mp["s"]):
                return u.inv(tid, "bad_input")
            code = int(mp["s"])
            if code < 100 or code > 599:
                return u.inv(tid, "bad_input")
            url = mp["u"]
            qm = url.find("?")
            if qm >= 0:
                path, qstr = url[:qm], url[qm + 1:]
                qps = []
                for tok in qstr.split("&"):
                    eq = tok.find("=")
                    if eq >= 0:
                        qk, qv = tok[:eq], tok[eq + 1:]
                        if qk.lower() in sq:
                            qps.append(qk + "=REDACTED")
                            rc += 1
                        else:
                            qps.append(tok)
                    elif tok:
                        qps.append(tok)
                url = path + "?" + "&".join(qps)
            hd = {}
            if "h" in mp:
                for tok in mp["h"].split(","):
                    eq = tok.find("=")
                    if eq <= 0:
                        return u.inv(tid, "bad_input")
                    k, v = tok[:eq].strip().lower(), tok[eq + 1:].strip()
                    if k in sh:
                        hd[k] = "REDACTED"
                        rc += 1
                    elif k in vh:
                        hd[k] = "FIXED"
                        vc += 1
                    else:
                        hd[k] = v
            bd = {}
            if "b" in mp:
                for tok in mp["b"].split(","):
                    eq = tok.find("=")
                    if eq <= 0:
                        return u.inv(tid, "bad_input")
                    k, v = tok[:eq].strip().lower(), tok[eq + 1:].strip()
                    if k in sb:
                        bd[k] = "REDACTED"
                        rc += 1
                    elif k in vb:
                        bd[k] = "FIXED"
                        vc += 1
                    else:
                        bd[k] = v
            items.append({"method": m, "url": url, "status": code, "headers": hd, "body": bd})
        if not items:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "interaction_count": len(items),
            "redacted_secrets": rc,
            "normalized_volatile": vc,
            "scrubbed": items,
            "cassette_clean": True,
        }

    def fn_check_vd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["views_n"], 1, 2000)
        m = u.int_in(d["masked_n"], 0, 2000)
        t = u.int_in(d["thresh_bps"], 1, 2000)
        if any(x is None for x in (v, m, t)) or m > v:
            return u.inv(tid, "bad_input")
        gap = v - m
        tol_ok = not (t > 100)
        ok = False
        if gap == 0 and tol_ok:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "unmasked": gap,
            "strict_tol": tol_ok,
            "config_ok": ok,
        }

    def fn_check_se(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bounds_n"], 3, 200)
        e = u.int_in(d["encroach_n"], 0, 200)
        s = u.int_in(d["easem_n"], 0, 50)
        if any(x is None for x in (b, e, s)) or e > b:
            return u.inv(tid, "bad_input")
        ok = False
        if e == 0 and s < 3:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "clean_b": b - e,
            "title_clear": ok,
        }

    def fn_check_tp(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["ann_usd"], 100, 1000000)
        h = u.int_in(d["days_held"], 0, 366)
        b = u.int_in(d["basis_d"], 350, 366)
        if any(x is None for x in (a, h, b)) or h > b:
            return u.inv(tid, "bad_input")
        crd = rhe(a * h, b)
        return {
            "task_id": tid,
            "status": "valid",
            "credit_usd": crd,
            "seller_rem": a - crd,
            "is_360": b == 360,
        }

    CHECK_FNS = {
        "sw-qa-unicode-fuzz-vectors": fn_check_uf,
        "sw-qa-vcr-cassette-scrub": fn_check_vs,
        "sw-qa-visual-diff-mask-lint": fn_check_vd,
        "gov-re-survey-encroach-checklist": fn_check_se,
        "gov-re-tax-proration-365-vs-360": fn_check_tp,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "est_pr": "gov-re-tenant-estoppel-parity",
        "ti_drw": "gov-re-ti-allowance-drawdown",
        "yoc_va": "gov-re-valueadd-yield-on-cost",
        "wel_gp": "gov-re-well-gpm-coliform-check",
        "ls_esc": "office-lease-escalation",
    }

    def fn_check_ep(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["leases_n"], 1, 1000)
        s = u.int_in(d["signed_n"], 0, 1000)
        v = u.int_in(d["var_n"], 0, 1000)
        if any(x is None for x in (l, s, v)) or s > l or v > l:
            return u.inv(tid, "bad_input")
        rem = l - s
        bps = rhe(s * 10000, l)
        return {
            "task_id": tid,
            "status": "valid",
            "pending_n": rem,
            "signed_bps": bps,
            "parity_ok": not (rem > 0 or v > 0),
        }

    def fn_check_td(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sqft_n"], 100, 500000)
        a = u.int_in(d["allow_psf"], 1, 500)
        w = u.int_in(d["drawn_usd"], 0, 50000000)
        if any(x is None for x in (s, a, w)):
            return u.inv(tid, "bad_input")
        cap = a * s
        return {
            "task_id": tid,
            "status": "valid",
            "budget_usd": cap,
            "rem_usd": cap - w,
            "over_allow": cap < w,
        }

    def fn_check_yc(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["acq_kusd"], 100, 500000)
        c = u.int_in(d["capex_kusd"], 0, 200000)
        n = u.int_in(d["noi_kusd"], 1, 100000)
        if any(x is None for x in (a, c, n)):
            return u.inv(tid, "bad_input")
        tot = a + c
        bps = rhe(n * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "basis_kusd": tot,
            "yoc_bps": bps,
            "meets_hurdle": not (bps < 700),
        }

    def fn_check_wg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["gpm_x10"], 1, 1000)
        c = u.int_in(d["coliform_n"], 0, 500)
        n = u.int_in(d["nitrate_x10"], 0, 500)
        if any(x is None for x in (g, c, n)):
            return u.inv(tid, "bad_input")
        f_ok = not (g < 50)
        ok = False
        if f_ok and c == 0 and n < 101:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "flow_ok": f_ok,
            "water_pass": ok,
        }

    def fn_check_le(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["base_usd"], 500, 10000000)
        r = u.int_in(d["bump_bps"], 0, 2000)
        y = u.int_in(d["years_n"], 1, 30)
        if any(x is None for x in (b, r, y)):
            return u.inv(tid, "bad_input")
        inc = rhe(b * r, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "yr2_delta": inc,
            "yr2_usd": b + inc,
            "high_bump": r >= 351,
        }

    CHECK_FNS = {
        "gov-re-tenant-estoppel-parity": fn_check_ep,
        "gov-re-ti-allowance-drawdown": fn_check_td,
        "gov-re-valueadd-yield-on-cost": fn_check_yc,
        "gov-re-well-gpm-coliform-check": fn_check_wg,
        "office-lease-escalation": fn_check_le,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "ALTA/boundary land survey notes to encroachment, setback & easement exception JSON": "gov-re-survey-encroach-checklist",
  "County property-tax bill + closing date to actual/365 vs 30/360 proration credit": "gov-re-tax-proration-365-vs-360",
  "Signed tenant estoppel certificates vs rent-roll & lease abstract variance JSON": "gov-re-tenant-estoppel-parity",
  "Tenant improvement allowance $/sqft + contractor draws to balance & overage JSON": "gov-re-ti-allowance-drawdown",
  "Multifamily acquisition + unit-renovation capex plan to stabilized yield-on-cost": "gov-re-valueadd-yield-on-cost",
  "Well-water flow test & lab chemistry report to FHA/VA GPM & MCL pass/fail JSON": "gov-re-well-gpm-coliform-check",
  "Commercial NNN lease terms + annual % bump to 5/10-yr rent schedule": "office-lease-escalation",
  "Determine duty and taxes to be paid on goods": "onet-9458-duty-taxes-paid-goods",
  "Old vs new public symbol export AST tables to SemVer bump requirement": "sw-qa-semver-public-api-diff",
  "Test timing report + test AST to sleep() & unmocked-network offender list": "sw-qa-slow-test-mock-offenders",
  "Artifact SHA-256 + SLSA/in-toto provenance JSON to attestation gate": "sw-qa-slsa-provenance-verify",
  "Snapshot test diff hunks to ephemeral timestamp/UUID vs real regression": "sw-qa-snapshot-drift-triage",
  "Original vs refactored SQL queries + schema to seeded SQLite parity test": "sw-qa-sql-equivalence-fixture",
  "Staging vs production config manifests to missing-key & drift diff": "sw-qa-stage-prod-config-parity",
  "Test seed RNG & parallel worker logs to non-deterministic seed audit": "sw-qa-synthetic-seed-determinism",
  "Release diff modified endpoints & routes to targeted post-deploy probes": "sw-qa-synthetic-smoke-checklist",
  "Test timings + shared-resource lock tags to lock-safe parallel shards": "sw-qa-test-sharding-spec-deps",
  "Text/slug/parser input rules to Unicode NFC/NFD, RTL & emoji vectors": "sw-qa-unicode-fuzz-vectors",
  "Recorded HTTP VCR/MSW fixture JSON/YAML to scrubbed deterministic mock": "sw-qa-vcr-cassette-scrub",
  "Playwright/Percy visual snapshot config to mask, threshold & viewport QA": "sw-qa-visual-diff-mask-lint"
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
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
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
