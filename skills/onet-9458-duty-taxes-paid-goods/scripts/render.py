#!/usr/bin/env python3
"""Deterministic renderer for onet-9458-duty-taxes-paid-goods."""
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

    def fn_render_dt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vl = u.int_in(d["val_usd"], 1, 10000000)
        db = u.int_in(d["duty_bps"], 0, 10000)
        vb = u.int_in(d["vat_bps"], 0, 5000)
        if None in (vl, db, vb):
            return u.inv(tid, "bad_input")
        du = u.div_he(vl * db, 10000)
        vu = u.div_he((vl + du) * vb, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "duty_usd": du,
            "total_tax": du + vu,
            "high_tariff": db >= 1000,
        }

    def fn_render_sv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        old_s = u.str_id(d["old_api"], 200)
        new_s = u.str_id(d["new_api"], 200)
        if old_s is None or new_s is None:
            return u.inv(tid, "bad_input")

        def _parse_api(raw):
            syms = {}
            for entry in raw.split("|"):
                s = entry.strip()
                if not s or " " not in s:
                    return None
                kind, rest = s.split(" ", 1)
                rest = rest.strip()
                if kind == "const":
                    if "=" not in rest:
                        return None
                    nm, ty = rest.split("=", 1)
                    nm, ty = nm.strip(), ty.strip()
                    if not nm or not ty or nm in syms:
                        return None
                    syms[nm] = ("const", (), (), ty)
                elif kind in ("fn", "cls"):
                    lp = rest.find("(")
                    rp = rest.find(")")
                    if lp <= 0 or rp <= lp:
                        return None
                    nm = rest[:lp].strip()
                    pstr = rest[lp + 1:rp].strip()
                    tail = rest[rp + 1:].strip()
                    ret = ""
                    if tail:
                        if not tail.startswith("->"):
                            return None
                        ret = tail[2:].strip()
                    reqs, opts = [], []
                    if pstr:
                        seen_opt = False
                        for prm in pstr.split(","):
                            p = prm.strip()
                            if not p:
                                return None
                            if "=" in p:
                                pn = p.split("=", 1)[0].strip()
                                if not pn:
                                    return None
                                opts.append(pn)
                                seen_opt = True
                            else:
                                if seen_opt:
                                    return None
                                reqs.append(p)
                    if not nm or nm in syms:
                        return None
                    syms[nm] = (kind, tuple(reqs), tuple(opts), ret)
                else:
                    return None
            return syms if syms else None

        om = _parse_api(old_s)
        nm = _parse_api(new_s)
        if om is None or nm is None:
            return u.inv(tid, "bad_input")
        removed = sorted(k for k in om if k not in nm)
        added = sorted(k for k in nm if k not in om)
        breaking = list(removed)
        minor_mods = list(added)
        for k in sorted(set(om) & set(nm)):
            ok, oreq, oopt, oret = om[k]
            nk, nreq, nopt, nret = nm[k]
            if ok != nk or (oret and nret != oret):
                breaking.append(k)
            elif nreq != oreq or len(nopt) < len(oopt) or nopt[:len(oopt)] != oopt:
                breaking.append(k)
            elif len(nopt) > len(oopt) or (not oret and nret):
                minor_mods.append(k)
        breaking = sorted(set(breaking))
        minor_mods = sorted(set(minor_mods))
        bump = "major" if breaking else ("minor" if minor_mods else "patch")
        out = {
            "task_id": tid,
            "status": "valid",
            "bump": bump,
            "breaking_syms": breaking,
            "added_syms": minor_mods,
            "removed_count": len(removed),
            "added_count": len(added),
            "major_req": len(breaking) > 0,
            "minor_req": len(breaking) == 0 and len(minor_mods) > 0,
        }
        return out

    def fn_render_sm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        traw = u.str_id(d["timings"], 180)
        sraw = u.str_id(d["src_spec"], 200)
        thr = u.int_in(d["slow_ms"], 50, 60000)
        if None in (traw, sraw, thr):
            return u.inv(tid, "bad_input")
        tmap = {}
        for seg in traw.split("|"):
            p = seg.strip()
            if "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not u.digits(v) or k in tmap:
                return u.inv(tid, "bad_input")
            tmap[k] = int(v)
        if not tmap:
            return u.inv(tid, "bad_input")
        calls = {}
        for seg in sraw.split("|"):
            p = seg.strip()
            if ">" not in p:
                return u.inv(tid, "bad_input")
            k, body = p.split(">", 1)
            k = k.strip()
            if not k or k in calls:
                return u.inv(tid, "bad_input")
            calls[k] = [c.strip() for c in body.split(";") if c.strip()]
        net_toks = ("requests.", "urllib.", "httpx.", "http.get", "fetch(")
        mock_toks = ("mock.patch", "monkeypatch", "responses.", "vcr.", "msw.")
        sleep_ts = []
        unmock_ts = []
        slow_ts = sorted(k for k, ms in tmap.items() if ms >= thr)
        for tn in sorted(tmap):
            cs = calls.get(tn, [])
            has_sleep = any("sleep(" in c for c in cs)
            has_net = any(any(nt in c for nt in net_toks) for c in cs)
            has_mock = any(any(mt in c for mt in mock_toks) for c in cs)
            if has_sleep:
                sleep_ts.append(tn)
            if has_net and not has_mock:
                unmock_ts.append(tn)
        offenders = sorted(set(sleep_ts) | set(unmock_ts))
        out = {
            "task_id": tid,
            "status": "valid",
            "test_count": len(tmap),
            "sleep_tests": sleep_ts,
            "unmocked_net_tests": unmock_ts,
            "slow_tests": slow_ts,
            "offender_count": len(offenders),
            "offend_bps": u.div_he(len(offenders) * 10000, len(tmap)),
            "suite_clean": len(offenders) == 0,
        }
        return out

    def fn_render_sp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ar = u.int_in(d["arts_n"], 1, 5000)
        sh = u.int_in(d["sha_ok"], 0, 5000)
        sg = u.int_in(d["sig_ok"], 0, 5000)
        if None in (ar, sh, sg) or sh > ar or sg > ar:
            return u.inv(tid, "bad_input")
        uv = ar - sh
        return {
            "task_id": tid,
            "status": "valid",
            "unver_n": uv,
            "gate_pass": uv == 0 and sg == ar,
        }

    def fn_render_sd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hk = u.int_in(d["hunks_n"], 1, 10000)
        ep = u.int_in(d["ephem_n"], 0, 10000)
        rl = u.int_in(d["real_n"], 0, 10000)
        if None in (hk, ep, rl) or (ep + rl) > hk:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "known_n": ep + rl,
            "noise_bps": u.div_he(ep * 10000, hk),
            "has_reg": rl > 0,
        }

    RENDER_FNS = {
        "onet-9458-duty-taxes-paid-goods": fn_render_dt,
        "sw-qa-semver-public-api-diff": fn_render_sv,
        "sw-qa-slow-test-mock-offenders": fn_render_sm,
        "sw-qa-slsa-provenance-verify": fn_render_sp,
        "sw-qa-snapshot-drift-triage": fn_render_sd,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "sql_eq": "sw-qa-sql-equivalence-fixture",
        "cfg_pr": "sw-qa-stage-prod-config-parity",
        "sed_dt": "sw-qa-synthetic-seed-determinism",
        "smk_ck": "sw-qa-synthetic-smoke-checklist",
        "shd_dp": "sw-qa-test-sharding-spec-deps",
    }

    def fn_render_sq(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sch = u.str_id(d["schema_spec"], 100)
        seed = u.str_id(d["seed_rows"], 160)
        q1 = u.str_id(d["orig_sql"], 120)
        q2 = u.str_id(d["ref_sql"], 120)
        if None in (sch, seed, q1, q2):
            return u.inv(tid, "bad_input")

        if "(" not in sch or not sch.endswith(")"):
            return u.inv(tid, "bad_input")
        tname = sch[:sch.find("(")].strip()
        col_defs = [c.strip() for c in sch[sch.find("(") + 1:-1].split(",")]
        if not tname or not col_defs:
            return u.inv(tid, "bad_input")
        cols = []
        col_types = {}
        for cd in col_defs:
            parts = cd.split()
            if len(parts) != 2 or parts[1].upper() not in ("INT", "TEXT") or parts[0] in col_types:
                return u.inv(tid, "bad_input")
            cols.append(parts[0])
            col_types[parts[0]] = parts[1].upper()

        rows = []
        for rstr in seed.split("|"):
            vals = [v.strip() for v in rstr.split(",")]
            if len(vals) != len(cols):
                return u.inv(tid, "bad_input")
            rec = {}
            for cn, rv in zip(cols, vals):
                if col_types[cn] == "INT":
                    neg = rv.startswith("-")
                    bd = rv[1:] if neg else rv
                    if not u.digits(bd):
                        return u.inv(tid, "bad_input")
                    rec[cn] = -int(bd) if neg else int(bd)
                else:
                    rec[cn] = rv
            rows.append(rec)

        def _run_sql(sql):
            s = sql.strip().rstrip(";")
            up = s.upper()
            if not up.startswith("SELECT ") or " FROM " not in up:
                return None
            fi = up.index(" FROM ")
            sel_s = s[7:fi].strip()
            rest = s[fi + 6:].strip()
            rest_up = rest.upper()
            lim = None
            if " LIMIT " in rest_up:
                li = rest_up.index(" LIMIT ")
                ls = rest[li + 7:].strip()
                if not u.digits(ls):
                    return None
                lim = int(ls)
                rest = rest[:li].strip()
                rest_up = rest.upper()
            order_col = None
            order_desc = False
            if " ORDER BY " in rest_up:
                oi = rest_up.index(" ORDER BY ")
                ospec = rest[oi + 10:].strip().split()
                if len(ospec) not in (1, 2):
                    return None
                order_col = ospec[0]
                if len(ospec) == 2:
                    if ospec[1].upper() not in ("ASC", "DESC"):
                        return None
                    order_desc = ospec[1].upper() == "DESC"
                rest = rest[:oi].strip()
                rest_up = rest.upper()
            where_s = None
            if " WHERE " in rest_up:
                wi = rest_up.index(" WHERE ")
                where_s = rest[wi + 7:].strip()
                tbl = rest[:wi].strip()
            else:
                tbl = rest.strip()
            if tbl != tname:
                return None

            cur = list(rows)
            if where_s is not None:
                conds = [c.strip() for c in where_s.split(" AND ")]
                for cond in conds:
                    op = None
                    for cand in ("!=", "<=", ">=", "=", "<", ">"):
                        if cand in cond:
                            op = cand
                            break
                    if op is None:
                        return None
                    lhs, rhs = cond.split(op, 1)
                    lhs, rhs = lhs.strip(), rhs.strip()
                    if lhs not in col_types:
                        return None
                    if col_types[lhs] == "INT":
                        neg = rhs.startswith("-")
                        bd = rhs[1:] if neg else rhs
                        if not u.digits(bd):
                            return None
                        rv = -int(bd) if neg else int(bd)
                    else:
                        rv = rhs.strip("'")
                    nxt = []
                    for r in cur:
                        lv = r[lhs]
                        ok = (
                            (lv == rv) if op == "=" else
                            (lv != rv) if op == "!=" else
                            (lv < rv) if op == "<" else
                            (lv <= rv) if op == "<=" else
                            (lv > rv) if op == ">" else
                            (lv >= rv)
                        )
                        if ok:
                            nxt.append(r)
                    cur = nxt

            if order_col is not None:
                if order_col not in col_types:
                    return None
                cur.sort(key=lambda r: r[order_col], reverse=order_desc)
            if lim is not None:
                cur = cur[:lim]

            sel_up = sel_s.upper()
            if sel_up == "COUNT(*)":
                return [[len(cur)]]
            if sel_up.startswith("SUM(") and sel_up.endswith(")"):
                sc = sel_s[4:-1].strip()
                if sc not in col_types or col_types[sc] != "INT":
                    return None
                return [[sum(r[sc] for r in cur)]]
            distinct = False
            if sel_up.startswith("DISTINCT "):
                distinct = True
                sel_s = sel_s[9:].strip()
            if sel_s == "*":
                scols = list(cols)
            else:
                scols = [c.strip() for c in sel_s.split(",")]
                if any(c not in col_types for c in scols):
                    return None
            res_rows = [[r[c] for c in scols] for r in cur]
            if distinct:
                dedup = []
                for rr in res_rows:
                    if rr not in dedup:
                        dedup.append(rr)
                res_rows = dedup
            return res_rows

        r1 = _run_sql(q1)
        r2 = _run_sql(q2)
        if r1 is None or r2 is None:
            return u.inv(tid, "bad_input")
        m1 = min(len(r1), len(r2))
        diff = abs(len(r1) - len(r2)) + sum(1 for i in range(m1) if r1[i] != r2[i])
        out = {
            "task_id": tid,
            "status": "valid",
            "table": tname,
            "seed_count": len(rows),
            "orig_count": len(r1),
            "ref_count": len(r2),
            "rows_diff": diff,
            "parity_ok": r1 == r2,
        }
        return out

    def fn_render_cp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pk = u.int_in(d["prod_keys"], 1, 5000)
        sk = u.int_in(d["stg_keys"], 0, 5000)
        dn = u.int_in(d["drift_n"], 0, 5000)
        if None in (pk, sk, dn):
            return u.inv(tid, "bad_input")
        gp = pk - sk if pk >= sk else sk - pk
        return {
            "task_id": tid,
            "status": "valid",
            "key_gap": gp,
            "parity_ok": gp == 0 and dn == 0,
        }

    def fn_render_st(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["runs_n"], 1, 10000)
        sh = u.int_in(d["same_hash"], 0, 10000)
        wk = u.int_in(d["workers_n"], 1, 256)
        if None in (rn, sh, wk) or sh > rn:
            return u.inv(tid, "bad_input")
        fl = rn - sh
        return {
            "task_id": tid,
            "status": "valid",
            "flaky_n": fl,
            "det_bps": u.div_he(sh * 10000, rn),
            "det_ok": fl == 0,
        }

    def fn_render_sk(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["routes_n"], 1, 5000)
        pr = u.int_in(d["probed_n"], 0, 5000)
        ok = u.int_in(d["ok200_n"], 0, 5000)
        if None in (rt, pr, ok) or pr > rt or ok > pr:
            return u.inv(tid, "bad_input")
        up = rt - pr
        return {
            "task_id": tid,
            "status": "valid",
            "unprobed": up,
            "smoke_pass": up == 0 and ok == pr,
        }

    def fn_render_sh(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["specs_n"], 1, 50000)
        sk = u.int_in(d["shards_k"], 1, 256)
        lc = u.int_in(d["lock_clsh"], 0, 10000)
        if None in (sp, sk, lc):
            return u.inv(tid, "bad_input")
        ps = (sp + sk - 1) // sk
        return {
            "task_id": tid,
            "status": "valid",
            "per_shard": ps,
            "lock_safe": lc == 0,
        }

    RENDER_FNS = {
        "sw-qa-sql-equivalence-fixture": fn_render_sq,
        "sw-qa-stage-prod-config-parity": fn_render_cp,
        "sw-qa-synthetic-seed-determinism": fn_render_st,
        "sw-qa-synthetic-smoke-checklist": fn_render_sk,
        "sw-qa-test-sharding-spec-deps": fn_render_sh,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "uni_fz": "sw-qa-unicode-fuzz-vectors",
        "vcr_sc": "sw-qa-vcr-cassette-scrub",
        "vis_df": "sw-qa-visual-diff-mask-lint",
        "srv_en": "gov-re-survey-encroach-checklist",
        "tax_pr": "gov-re-tax-proration-365-vs-360",
    }

    def fn_render_uf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vn = u.int_in(d["vecs_n"], 1, 50000)
        pn = u.int_in(d["pass_n"], 0, 50000)
        rt = u.int_in(d["rtl_n"], 0, 50000)
        if None in (vn, pn, rt) or pn > vn or rt > vn:
            return u.inv(tid, "bad_input")
        fn = vn - pn
        return {
            "task_id": tid,
            "status": "valid",
            "fail_n": fn,
            "pass_bps": u.div_he(pn * 10000, vn),
            "fuzz_ok": fn == 0 and rt >= 1,
        }

    def fn_render_vs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["cassette_raw"], 210)
        if raw is None:
            return u.inv(tid, "bad_input")
        sec_q = {"api_key", "token", "key", "secret", "sig", "auth"}
        sec_h = {"authorization", "cookie", "set-cookie", "x-api-key", "x-auth-token"}
        vol_h = {"date", "x-request-id", "etag", "x-amz-request-id"}
        sec_b = {"token", "secret", "password", "api_key", "access_token"}
        vol_b = {"timestamp", "created_at", "nonce"}
        scrubbed = []
        red_cnt = 0
        vol_cnt = 0
        for rec in raw.split("|"):
            kv = {}
            for part in rec.split(";"):
                p = part.strip()
                if not p or "=" not in p:
                    return u.inv(tid, "bad_input")
                k, v = p.split("=", 1)
                k, v = k.strip(), v.strip()
                if k in kv or not v:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if not {"m", "u", "s"}.issubset(kv) or not set(kv).issubset({"m", "u", "h", "s", "b"}):
                return u.inv(tid, "bad_input")
            meth = kv["m"].upper()
            if meth not in ("GET", "POST", "PUT", "PATCH", "DELETE") or not u.digits(kv["s"]):
                return u.inv(tid, "bad_input")
            st_code = int(kv["s"])
            if not (100 <= st_code <= 599):
                return u.inv(tid, "bad_input")
            url = kv["u"]
            if "?" in url:
                base, qs = url.split("?", 1)
                qout = []
                for qp in qs.split("&"):
                    if "=" in qp:
                        qk, qv = qp.split("=", 1)
                        if qk.lower() in sec_q:
                            qout.append(f"{qk}=REDACTED")
                            red_cnt += 1
                        else:
                            qout.append(f"{qk}={qv}")
                    elif qp:
                        qout.append(qp)
                url = base + "?" + "&".join(qout)
            hdrs = {}
            if "h" in kv:
                for hp in kv["h"].split(","):
                    if "=" not in hp:
                        return u.inv(tid, "bad_input")
                    hk, hv = hp.split("=", 1)
                    hkl = hk.strip().lower()
                    if hkl in sec_h:
                        hdrs[hkl] = "REDACTED"
                        red_cnt += 1
                    elif hkl in vol_h:
                        hdrs[hkl] = "FIXED"
                        vol_cnt += 1
                    else:
                        hdrs[hkl] = hv.strip()
            body = {}
            if "b" in kv:
                for bp in kv["b"].split(","):
                    if "=" not in bp:
                        return u.inv(tid, "bad_input")
                    bk, bv = bp.split("=", 1)
                    bkl = bk.strip().lower()
                    if bkl in sec_b:
                        body[bkl] = "REDACTED"
                        red_cnt += 1
                    elif bkl in vol_b:
                        body[bkl] = "FIXED"
                        vol_cnt += 1
                    else:
                        body[bkl] = bv.strip()
            scrubbed.append({"method": meth, "url": url, "status": st_code, "headers": hdrs, "body": body})
        if not scrubbed:
            return u.inv(tid, "bad_input")
        out = {
            "task_id": tid,
            "status": "valid",
            "interaction_count": len(scrubbed),
            "redacted_secrets": red_cnt,
            "normalized_volatile": vol_cnt,
            "scrubbed": scrubbed,
            "cassette_clean": True,
        }
        return out

    def fn_render_vd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vw = u.int_in(d["views_n"], 1, 2000)
        mk = u.int_in(d["masked_n"], 0, 2000)
        tb = u.int_in(d["thresh_bps"], 1, 2000)
        if None in (vw, mk, tb) or mk > vw:
            return u.inv(tid, "bad_input")
        um = vw - mk
        st = tb <= 100
        return {
            "task_id": tid,
            "status": "valid",
            "unmasked": um,
            "strict_tol": st,
            "config_ok": um == 0 and st,
        }

    def fn_render_se(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bn = u.int_in(d["bounds_n"], 3, 200)
        en = u.int_in(d["encroach_n"], 0, 200)
        ea = u.int_in(d["easem_n"], 0, 50)
        if None in (bn, en, ea) or en > bn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "clean_b": bn - en,
            "title_clear": en == 0 and ea <= 2,
        }

    def fn_render_tp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        an = u.int_in(d["ann_usd"], 100, 1000000)
        dh = u.int_in(d["days_held"], 0, 366)
        bd = u.int_in(d["basis_d"], 350, 366)
        if None in (an, dh, bd) or dh > bd:
            return u.inv(tid, "bad_input")
        cr = u.div_he(an * dh, bd)
        return {
            "task_id": tid,
            "status": "valid",
            "credit_usd": cr,
            "seller_rem": an - cr,
            "is_360": bd == 360,
        }

    RENDER_FNS = {
        "sw-qa-unicode-fuzz-vectors": fn_render_uf,
        "sw-qa-vcr-cassette-scrub": fn_render_vs,
        "sw-qa-visual-diff-mask-lint": fn_render_vd,
        "gov-re-survey-encroach-checklist": fn_render_se,
        "gov-re-tax-proration-365-vs-360": fn_render_tp,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "est_pr": "gov-re-tenant-estoppel-parity",
        "ti_drw": "gov-re-ti-allowance-drawdown",
        "yoc_va": "gov-re-valueadd-yield-on-cost",
        "wel_gp": "gov-re-well-gpm-coliform-check",
        "ls_esc": "office-lease-escalation",
    }

    def fn_render_ep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["leases_n"], 1, 1000)
        sn = u.int_in(d["signed_n"], 0, 1000)
        vn = u.int_in(d["var_n"], 0, 1000)
        if None in (ln, sn, vn) or sn > ln or vn > ln:
            return u.inv(tid, "bad_input")
        pn = ln - sn
        return {
            "task_id": tid,
            "status": "valid",
            "pending_n": pn,
            "signed_bps": u.div_he(sn * 10000, ln),
            "parity_ok": pn == 0 and vn == 0,
        }

    def fn_render_td(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sf = u.int_in(d["sqft_n"], 100, 500000)
        al = u.int_in(d["allow_psf"], 1, 500)
        dr = u.int_in(d["drawn_usd"], 0, 50000000)
        if None in (sf, al, dr):
            return u.inv(tid, "bad_input")
        bg = sf * al
        return {
            "task_id": tid,
            "status": "valid",
            "budget_usd": bg,
            "rem_usd": bg - dr,
            "over_allow": dr > bg,
        }

    def fn_render_yc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        aq = u.int_in(d["acq_kusd"], 100, 500000)
        cx = u.int_in(d["capex_kusd"], 0, 200000)
        ni = u.int_in(d["noi_kusd"], 1, 100000)
        if None in (aq, cx, ni):
            return u.inv(tid, "bad_input")
        bs = aq + cx
        yb = u.div_he(ni * 10000, bs)
        return {
            "task_id": tid,
            "status": "valid",
            "basis_kusd": bs,
            "yoc_bps": yb,
            "meets_hurdle": yb >= 700,
        }

    def fn_render_wg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gp = u.int_in(d["gpm_x10"], 1, 1000)
        cl = u.int_in(d["coliform_n"], 0, 500)
        nt = u.int_in(d["nitrate_x10"], 0, 500)
        if None in (gp, cl, nt):
            return u.inv(tid, "bad_input")
        fl = gp >= 50
        return {
            "task_id": tid,
            "status": "valid",
            "flow_ok": fl,
            "water_pass": fl and cl == 0 and nt <= 100,
        }

    def fn_render_le(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bs = u.int_in(d["base_usd"], 500, 10000000)
        bm = u.int_in(d["bump_bps"], 0, 2000)
        yr = u.int_in(d["years_n"], 1, 30)
        if None in (bs, bm, yr):
            return u.inv(tid, "bad_input")
        dl = u.div_he(bs * bm, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "yr2_delta": dl,
            "yr2_usd": bs + dl,
            "high_bump": bm > 350,
        }

    RENDER_FNS = {
        "gov-re-tenant-estoppel-parity": fn_render_ep,
        "gov-re-ti-allowance-drawdown": fn_render_td,
        "gov-re-valueadd-yield-on-cost": fn_render_yc,
        "gov-re-well-gpm-coliform-check": fn_render_wg,
        "office-lease-escalation": fn_render_le,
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
