#!/usr/bin/env python3
"""Deterministic renderer for onet-7393-test-verify-hardware-support-peripherals."""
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
  "onet-7393-test-verify-hardware-support-peripherals": "onet-7393-test-verify-hardware-support-peripherals",
  "onet-7394-monitor-functioning-equipment-make-modifications": "onet-7394-monitor-functioning-equipment-make-modifications",
  "onet-7402-write-detailed-functional-specifications-document": "onet-7402-write-detailed-functional-specifications-document",
  "onet-7406-evaluate-factors-reporting-formats-required": "onet-7406-evaluate-factors-reporting-formats-required",
  "onet-7488-evaluate-food-processing-storage-operations": "onet-7488-evaluate-food-processing-storage-operations",
  "onet-7492-develop-food-standards-production-specifications": "onet-7492-develop-food-standards-production-specifications",
  "onet-7525-analyze-research-data-its-significance": "onet-7525-analyze-research-data-its-significance",
  "onet-7531-develop-instrumentation-software-astronomical-obse": "onet-7531-develop-instrumentation-software-astronomical-obse",
  "onet-7548-review-classify-record-survey-data": "onet-7548-review-classify-record-survey-data",
  "onet-7550-conduct-surveys-collect-data-methods": "onet-7550-conduct-surveys-collect-data-methods",
  "onet-7553-monitor-evaluate-survey-progress-performance": "onet-7553-monitor-evaluate-survey-progress-performance",
  "onet-7554-produce-documentation-questionnaire-development-pr": "onet-7554-produce-documentation-questionnaire-development-pr",
  "onet-7555-specify-details-survey-projects-sources": "onet-7555-specify-details-survey-projects-sources",
  "onet-7559-write-training-manuals-used-survey": "onet-7559-write-training-manuals-used-survey",
  "onet-7560-develop-implement-employee-selection-placement": "onet-7560-develop-implement-employee-selection-placement",
  "onet-7563-write-reports-research-findings-implications": "onet-7563-write-reports-research-findings-implications",
  "onet-7572-analyze-data-statistical-methods-applications": "onet-7572-analyze-data-statistical-methods-applications",
  "onet-7579-record-compile-test-results-prepare": "onet-7579-record-compile-test-results-prepare",
  "onet-8980-analyze-new-medical-forecast-likely": "onet-8980-analyze-new-medical-forecast-likely",
  "onet-9001-analyze-product-failure-data-laboratory": "onet-9001-analyze-product-failure-data-laboratory"
}
REQ_FIELDS = {
  "onet-7393-test-verify-hardware-support-peripherals": [
    "units",
    "passed",
    "min_bps"
  ],
  "onet-7394-monitor-functioning-equipment-make-modifications": [
    "val",
    "target",
    "tol"
  ],
  "onet-7402-write-detailed-functional-specifications-document": [
    "reqs",
    "traced",
    "signed_off"
  ],
  "onet-7406-evaluate-factors-reporting-formats-required": [
    "dev_cents",
    "ops_cents",
    "cap_cents"
  ],
  "onet-7488-evaluate-food-processing-storage-operations": [
    "temp_c_x10",
    "max_c_x10",
    "hum_pct",
    "max_hum"
  ],
  "onet-7492-develop-food-standards-production-specifications": [
    "ph_x10",
    "max_ph",
    "aw_x100",
    "max_aw"
  ],
  "onet-7525-analyze-research-data-its-significance": [
    "diff_x10",
    "se_x10",
    "crit_x10"
  ],
  "onet-7531-develop-instrumentation-software-astronomical-obse": [
    "frames",
    "exp_sec",
    "read_sec",
    "win_sec"
  ],
  "onet-7548-review-classify-record-survey-data": [
    "forms",
    "valid_cnt",
    "dup_cnt"
  ],
  "onet-7550-conduct-surveys-collect-data-methods": [
    "invited",
    "responded",
    "min_bps"
  ],
  "onet-7553-monitor-evaluate-survey-progress-performance": [
    "quota",
    "done",
    "days_left",
    "daily_rate"
  ],
  "onet-7554-produce-documentation-questionnaire-development-pr": [
    "items",
    "piloted",
    "rev_cnt"
  ],
  "onet-7555-specify-details-survey-projects-sources": [
    "pop_size",
    "sample_n",
    "cost_per_n",
    "budget"
  ],
  "onet-7559-write-training-manuals-used-survey": [
    "modules",
    "staff",
    "min_mod"
  ],
  "onet-7560-develop-implement-employee-selection-placement": [
    "applicants",
    "screened",
    "hired",
    "openings"
  ],
  "onet-7563-write-reports-research-findings-implications": [
    "claims",
    "backed",
    "peers_ok"
  ],
  "onet-7572-analyze-data-statistical-methods-applications": [
    "vals"
  ],
  "onet-7579-record-compile-test-results-prepare": [
    "runs",
    "passed",
    "charts"
  ],
  "onet-8980-analyze-new-medical-forecast-likely": [
    "cohort",
    "base_bps",
    "imp_bps"
  ],
  "onet-9001-analyze-product-failure-data-laboratory": [
    "units",
    "failures",
    "hrs_each"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-7393-test-verify-hardware-support-peripherals": [
    "min_bps",
    "passed",
    "units"
  ],
  "onet-7394-monitor-functioning-equipment-make-modifications": [
    "target",
    "tol",
    "val"
  ],
  "onet-7402-write-detailed-functional-specifications-document": [
    "reqs",
    "signed_off",
    "traced"
  ],
  "onet-7406-evaluate-factors-reporting-formats-required": [
    "cap_cents",
    "dev_cents",
    "ops_cents"
  ],
  "onet-7488-evaluate-food-processing-storage-operations": [
    "hum_pct",
    "max_c_x10",
    "max_hum",
    "temp_c_x10"
  ],
  "onet-7492-develop-food-standards-production-specifications": [
    "aw_x100",
    "max_aw",
    "max_ph",
    "ph_x10"
  ],
  "onet-7525-analyze-research-data-its-significance": [
    "crit_x10",
    "diff_x10",
    "se_x10"
  ],
  "onet-7531-develop-instrumentation-software-astronomical-obse": [
    "exp_sec",
    "frames",
    "read_sec",
    "win_sec"
  ],
  "onet-7548-review-classify-record-survey-data": [
    "dup_cnt",
    "forms",
    "valid_cnt"
  ],
  "onet-7550-conduct-surveys-collect-data-methods": [
    "invited",
    "min_bps",
    "responded"
  ],
  "onet-7553-monitor-evaluate-survey-progress-performance": [
    "daily_rate",
    "days_left",
    "done",
    "quota"
  ],
  "onet-7554-produce-documentation-questionnaire-development-pr": [
    "items",
    "piloted",
    "rev_cnt"
  ],
  "onet-7555-specify-details-survey-projects-sources": [
    "budget",
    "cost_per_n",
    "pop_size",
    "sample_n"
  ],
  "onet-7559-write-training-manuals-used-survey": [
    "min_mod",
    "modules",
    "staff"
  ],
  "onet-7560-develop-implement-employee-selection-placement": [
    "applicants",
    "hired",
    "openings",
    "screened"
  ],
  "onet-7563-write-reports-research-findings-implications": [
    "backed",
    "claims",
    "peers_ok"
  ],
  "onet-7572-analyze-data-statistical-methods-applications": [
    "vals"
  ],
  "onet-7579-record-compile-test-results-prepare": [
    "charts",
    "passed",
    "runs"
  ],
  "onet-8980-analyze-new-medical-forecast-likely": [
    "base_bps",
    "cohort",
    "imp_bps"
  ],
  "onet-9001-analyze-product-failure-data-laboratory": [
    "failures",
    "hrs_each",
    "units"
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

    def fn_render_hwv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 1, 100000)
        ps = u.int_in(d["passed"], 0, 100000)
        mb = u.int_in(d["min_bps"], 0, 10000)
        if None in (un, ps, mb) or ps > un:
            return u.inv(tid, "bad_input")
        rate = u.div_he(ps * 10000, un)
        return {
            "task_id": tid,
            "status": "valid",
            "failed": un - ps,
            "pass_bps": rate,
            "qualified": rate >= mb,
        }

    def fn_render_eqm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vl = u.int_in(d["val"], -10**6, 10**6)
        tg = u.int_in(d["target"], -10**6, 10**6)
        tl = u.int_in(d["tol"], 0, 10**6)
        if None in (vl, tg, tl):
            return u.inv(tid, "bad_input")
        drift = vl - tg
        return {
            "task_id": tid,
            "status": "valid",
            "drift": drift,
            "abs_drift": abs(drift),
            "needs_mod": abs(drift) > tl,
        }

    def fn_render_fspc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs"], 1, 10000)
        tr = u.int_in(d["traced"], 0, 10000)
        so = d["signed_off"]
        if rq is None or tr is None or tr > rq or not isinstance(so, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "untraced": rq - tr,
            "trace_bps": u.div_he(tr * 10000, rq),
            "baseline_ok": tr == rq and so,
        }

    def fn_render_rev(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["dev_cents"], 0, 10**11)
        oc = u.int_in(d["ops_cents"], 0, 10**11)
        cc = u.int_in(d["cap_cents"], 1, 10**12)
        if None in (dc, oc, cc):
            return u.inv(tid, "bad_input")
        tot = dc + oc
        return {
            "task_id": tid,
            "status": "valid",
            "total_cents": tot,
            "headroom": cc - tot,
            "feasible": tot <= cc,
        }

    def fn_render_fops(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["temp_c_x10"], -400, 1000)
        mc = u.int_in(d["max_c_x10"], -400, 1000)
        hp = u.int_in(d["hum_pct"], 0, 100)
        mh = u.int_in(d["max_hum"], 1, 100)
        if None in (tc, mc, hp, mh):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "temp_ok": tc <= mc,
            "hum_ok": hp <= mh,
            "storage_safe": tc <= mc and hp <= mh,
        }

    RENDER_FNS = {
        "onet-7393-test-verify-hardware-support-peripherals": fn_render_hwv,
        "onet-7394-monitor-functioning-equipment-make-modifications": fn_render_eqm,
        "onet-7402-write-detailed-functional-specifications-document": fn_render_fspc,
        "onet-7406-evaluate-factors-reporting-formats-required": fn_render_rev,
        "onet-7488-evaluate-food-processing-storage-operations": fn_render_fops,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_fstd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ph = u.int_in(d["ph_x10"], 10, 140)
        mp = u.int_in(d["max_ph"], 10, 140)
        aw = u.int_in(d["aw_x100"], 10, 100)
        ma = u.int_in(d["max_aw"], 10, 100)
        if None in (ph, mp, aw, ma):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "ph_ok": ph <= mp,
            "aw_ok": aw <= ma,
            "shelf_stable": ph <= mp and aw <= ma,
        }

    def fn_render_rsg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        df = u.int_in(d["diff_x10"], -10**6, 10**6)
        se = u.int_in(d["se_x10"], 1, 10**5)
        cr = u.int_in(d["crit_x10"], 10, 100)
        if None in (df, se, cr):
            return u.inv(tid, "bad_input")
        t_x10 = u.div_he(abs(df) * 10, se)
        return {
            "task_id": tid,
            "status": "valid",
            "t_stat_x10": t_x10,
            "significant": t_x10 >= cr,
        }

    def fn_render_asw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fr = u.int_in(d["frames"], 1, 10000)
        ex = u.int_in(d["exp_sec"], 1, 3600)
        rd = u.int_in(d["read_sec"], 0, 600)
        wn = u.int_in(d["win_sec"], 60, 86400)
        if None in (fr, ex, rd, wn):
            return u.inv(tid, "bad_input")
        tot = fr * (ex + rd)
        eff_bps = u.div_he(fr * ex * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_sec": tot,
            "duty_bps": eff_bps,
            "fits_window": tot <= wn,
        }

    def fn_render_scl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fm = u.int_in(d["forms"], 1, 10**6)
        vc = u.int_in(d["valid_cnt"], 0, 10**6)
        dc = u.int_in(d["dup_cnt"], 0, 10**6)
        if None in (fm, vc, dc) or vc > fm or dc > vc:
            return u.inv(tid, "bad_input")
        net_v = vc - dc
        return {
            "task_id": tid,
            "status": "valid",
            "net_valid": net_v,
            "usable_bps": u.div_he(net_v * 10000, fm),
        }

    def fn_render_sct(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        iv = u.int_in(d["invited"], 1, 10**7)
        rs = u.int_in(d["responded"], 0, 10**7)
        mb = u.int_in(d["min_bps"], 0, 10000)
        if None in (iv, rs, mb) or rs > iv:
            return u.inv(tid, "bad_input")
        rate = u.div_he(rs * 10000, iv)
        return {
            "task_id": tid,
            "status": "valid",
            "non_resp": iv - rs,
            "resp_bps": rate,
            "target_met": rate >= mb,
        }

    RENDER_FNS = {
        "onet-7492-develop-food-standards-production-specifications": fn_render_fstd,
        "onet-7525-analyze-research-data-its-significance": fn_render_rsg,
        "onet-7531-develop-instrumentation-software-astronomical-obse": fn_render_asw,
        "onet-7548-review-classify-record-survey-data": fn_render_scl,
        "onet-7550-conduct-surveys-collect-data-methods": fn_render_sct,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_smon(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qt = u.int_in(d["quota"], 1, 10**6)
        dn = u.int_in(d["done"], 0, 10**6)
        dl = u.int_in(d["days_left"], 0, 365)
        dr = u.int_in(d["daily_rate"], 0, 10**5)
        if None in (qt, dn, dl, dr):
            return u.inv(tid, "bad_input")
        rem = max(0, qt - dn)
        proj = dn + dl * dr
        return {
            "task_id": tid,
            "status": "valid",
            "remaining": rem,
            "proj_total": proj,
            "on_pace": proj >= qt,
        }

    def fn_render_qdoc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items"], 1, 5000)
        pl = u.int_in(d["piloted"], 0, 5000)
        rc = u.int_in(d["rev_cnt"], 0, 5000)
        if None in (it, pl, rc) or pl > it or rc > it:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unpiloted": it - pl,
            "pilot_bps": u.div_he(pl * 10000, it),
            "field_ready": pl == it,
        }

    def fn_render_sspc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ps = u.int_in(d["pop_size"], 1, 10**9)
        sn = u.int_in(d["sample_n"], 1, 10**7)
        cp = u.int_in(d["cost_per_n"], 1, 10**7)
        bg = u.int_in(d["budget"], 1, 10**12)
        if None in (ps, sn, cp, bg) or sn > ps:
            return u.inv(tid, "bad_input")
        cost = sn * cp
        return {
            "task_id": tid,
            "status": "valid",
            "samp_bps": u.div_he(sn * 10000, ps),
            "total_cost": cost,
            "in_budget": cost <= bg,
        }

    def fn_render_tman(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        md = u.int_in(d["modules"], 1, 100)
        st = u.int_in(d["staff"], 1, 10000)
        mm = u.int_in(d["min_mod"], 5, 240)
        if None in (md, st, mm):
            return u.inv(tid, "bad_input")
        per_staff = md * mm
        tot_min = per_staff * st
        return {
            "task_id": tid,
            "status": "valid",
            "min_per_staff": per_staff,
            "total_train_hrs": (tot_min + 59) // 60,
        }

    def fn_render_esel(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ap = u.int_in(d["applicants"], 1, 10**6)
        sc = u.int_in(d["screened"], 0, 10**6)
        hr = u.int_in(d["hired"], 0, 10**6)
        op = u.int_in(d["openings"], 1, 10**5)
        if None in (ap, sc, hr, op) or sc > ap or hr > sc:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "fill_bps": u.div_he(min(hr, op) * 10000, op),
            "hire_bps": u.div_he(hr * 10000, ap),
            "fully_filled": hr >= op,
        }

    RENDER_FNS = {
        "onet-7553-monitor-evaluate-survey-progress-performance": fn_render_smon,
        "onet-7554-produce-documentation-questionnaire-development-pr": fn_render_qdoc,
        "onet-7555-specify-details-survey-projects-sources": fn_render_sspc,
        "onet-7559-write-training-manuals-used-survey": fn_render_tman,
        "onet-7560-develop-implement-employee-selection-placement": fn_render_esel,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_rrpt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["claims"], 1, 1000)
        sp = u.int_in(d["backed"], 0, 1000)
        po = d["peers_ok"]
        if cl is None or sp is None or sp > cl or not isinstance(po, bool):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "unsupported": cl - sp,
            "supp_bps": u.div_he(sp * 10000, cl),
            "accepted": sp == cl and po,
        }

    def fn_render_sanl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vs = d["vals"]
        if not isinstance(vs, list) or not (1 <= len(vs) <= 200):
            return u.inv(tid, "bad_input")
        nums = []
        for x in vs:
            xi = u.int_in(x, -10**6, 10**6)
            if xi is None:
                return u.inv(tid, "bad_input")
            nums.append(xi)
        s = sorted(nums)
        n = len(s)
        med = s[n // 2] if n % 2 == 1 else u.div_he(s[n // 2 - 1] + s[n // 2], 2)
        return {
            "task_id": tid,
            "status": "valid",
            "n": n,
            "mean": u.div_he(sum(s), n),
            "median": med,
            "range": s[-1] - s[0],
        }

    def fn_render_tcmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rn = u.int_in(d["runs"], 1, 100000)
        ps = u.int_in(d["passed"], 0, 100000)
        ch = u.int_in(d["charts"], 0, 1000)
        if None in (rn, ps, ch) or ps > rn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "failed": rn - ps,
            "pass_bps": u.div_he(ps * 10000, rn),
            "report_ready": ch >= 1 and ps == rn,
        }

    def fn_render_mfrc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        co = u.int_in(d["cohort"], 1, 10**6)
        bb = u.int_in(d["base_bps"], 0, 10000)
        ib = u.int_in(d["imp_bps"], -5000, 5000)
        if None in (co, bb, ib):
            return u.inv(tid, "bad_input")
        new_bps = max(0, min(10000, bb + ib))
        base_ok = u.div_he(co * bb, 10000)
        new_ok = u.div_he(co * new_bps, 10000)
        return {
            "task_id": tid,
            "status": "valid",
            "new_bps": new_bps,
            "base_success": base_ok,
            "proj_success": new_ok,
            "net_saved": new_ok - base_ok,
        }

    def fn_render_pfai(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        un = u.int_in(d["units"], 1, 10**6)
        fl = u.int_in(d["failures"], 1, 10**6)
        hr = u.int_in(d["hrs_each"], 1, 100000)
        if None in (un, fl, hr) or fl > un:
            return u.inv(tid, "bad_input")
        tot_h = un * hr
        mtbf = u.div_he(tot_h, fl)
        return {
            "task_id": tid,
            "status": "valid",
            "total_hrs": tot_h,
            "mtbf_hrs": mtbf,
            "fail_bps": u.div_he(fl * 10000, un),
        }

    RENDER_FNS = {
        "onet-7563-write-reports-research-findings-implications": fn_render_rrpt,
        "onet-7572-analyze-data-statistical-methods-applications": fn_render_sanl,
        "onet-7579-record-compile-test-results-prepare": fn_render_tcmp,
        "onet-8980-analyze-new-medical-forecast-likely": fn_render_mfrc,
        "onet-9001-analyze-product-failure-data-laboratory": fn_render_pfai,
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
