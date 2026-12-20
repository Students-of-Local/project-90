#!/usr/bin/env python3
"""Clean-room independent verifier for onet-16209-develop-maintain-design-level-documentation."""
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
  "onet-16209-develop-maintain-design-level-documentation": "onet-16209-develop-maintain-design-level-documentation",
  "onet-16212-create-manage-documentation-production-schedules": "onet-16212-create-manage-documentation-production-schedules",
  "onet-16216-document-aspects-formal-game-design": "onet-16216-document-aspects-formal-game-design",
  "onet-16219-monitor-regulatory-activity-maintain-compliance": "onet-16219-monitor-regulatory-activity-maintain-compliance",
  "onet-16224-prepare-support-documentation-training-end": "onet-16224-prepare-support-documentation-training-end",
  "onet-16228-document-technical-functions-specifications-new": "onet-16228-document-technical-functions-specifications-new",
  "onet-16229-develop-document-maintain-standards-best": "onet-16229-develop-document-maintain-standards-best",
  "onet-16231-conduct-needs-assessments-identify-document": "onet-16231-conduct-needs-assessments-identify-document",
  "onet-16238-implement-electronic-document-processing-retrieva": "onet-16238-implement-electronic-document-processing-retrieva",
  "onet-20368-prepare-record-changes-official-documents": "onet-20368-prepare-record-changes-official-documents",
  "onet-21662-analyze-user-needs-software-requirements": "onet-21662-analyze-user-needs-software-requirements",
  "onet-21667-design-develop-modify-software-scientific": "onet-21667-design-develop-modify-software-scientific",
  "onet-21671-monitor-functioning-equipment-operates-conformanc": "onet-21671-monitor-functioning-equipment-operates-conformanc",
  "onet-21673-prepare-reports-correspondence-concerning-project": "onet-21673-prepare-reports-correspondence-concerning-project",
  "onet-21724-perform-integrated-computerized-geographic-gis": "onet-21724-perform-integrated-computerized-geographic-gis",
  "onet-21733-design-program-model-geographic-gis": "onet-21733-design-program-model-geographic-gis",
  "onet-21796-perform-file-signature-analysis-verify": "onet-21796-perform-file-signature-analysis-verify",
  "onet-21797-perform-forensic-investigations-operating-file": "onet-21797-perform-forensic-investigations-operating-file",
  "onet-21803-write-cyber-defense-recommendations-reports": "onet-21803-write-cyber-defense-recommendations-reports",
  "onet-21804-write-reports-sign-affidavits-give": "onet-21804-write-reports-sign-affidavits-give"
}
REQ_FIELDS = {
  "onet-16209-develop-maintain-design-level-documentation": [
    "levels",
    "doc_lvl",
    "mech_ok",
    "miss_out"
  ],
  "onet-16212-create-manage-documentation-production-schedules": [
    "sprints",
    "proto_ok",
    "doc_ok",
    "slip_d"
  ],
  "onet-16216-document-aspects-formal-game-design": [
    "pillars",
    "spec_ok",
    "art_ref",
    "rev_ok"
  ],
  "onet-16219-monitor-regulatory-activity-maintain-compliance": [
    "rules",
    "met_r",
    "audit_gap",
    "age_days"
  ],
  "onet-16224-prepare-support-documentation-training-end": [
    "modules",
    "guides_ok",
    "labs_ok",
    "pass_bps"
  ],
  "onet-16228-document-technical-functions-specifications-new": [
    "funcs",
    "spec_ok",
    "api_doc",
    "req_cov"
  ],
  "onet-16229-develop-document-maintain-standards-best": [
    "procs",
    "rev_ok",
    "stale_p",
    "adopt_bps"
  ],
  "onet-16231-conduct-needs-assessments-identify-document": [
    "depts",
    "surveyed",
    "reqs_doc",
    "sign_off"
  ],
  "onet-16238-implement-electronic-document-processing-retrieva": [
    "docs_idx",
    "ocr_ok",
    "qry_ms",
    "sla_ms"
  ],
  "onet-20368-prepare-record-changes-official-documents": [
    "changes",
    "logged_c",
    "legal_ok",
    "comp_ok"
  ],
  "onet-21662-analyze-user-needs-software-requirements": [
    "reqs",
    "feas_ok",
    "est_wk",
    "cap_wk"
  ],
  "onet-21667-design-develop-modify-software-scientific": [
    "algos",
    "ver_ok",
    "err_ppm",
    "max_ppm"
  ],
  "onet-21671-monitor-functioning-equipment-operates-conformanc": [
    "sensors",
    "in_spec",
    "drift_cnt",
    "max_drf"
  ],
  "onet-21673-prepare-reports-correspondence-concerning-project": [
    "briefs",
    "sent_ok",
    "late_cnt",
    "rev_ok"
  ],
  "onet-21724-perform-integrated-computerized-geographic-gis": [
    "layers",
    "aligned",
    "crs_ok",
    "cell_m"
  ],
  "onet-21733-design-program-model-geographic-gis": [
    "models",
    "valid_m",
    "rmse_cm",
    "max_cm"
  ],
  "onet-21796-perform-file-signature-analysis-verify": [
    "files",
    "sig_ok",
    "mismatch",
    "hidden_f"
  ],
  "onet-21797-perform-forensic-investigations-operating-file": [
    "images",
    "hash_ok",
    "chain_ok",
    "art_cnt"
  ],
  "onet-21803-write-cyber-defense-recommendations-reports": [
    "controls",
    "rec_cnt",
    "cites_ok",
    "peer_ok"
  ],
  "onet-21804-write-reports-sign-affidavits-give": [
    "exhibits",
    "signed_e",
    "notary_ok",
    "filed_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "onet-16209-develop-maintain-design-level-documentation": [
    "doc_lvl",
    "levels",
    "mech_ok",
    "miss_out"
  ],
  "onet-16212-create-manage-documentation-production-schedules": [
    "doc_ok",
    "proto_ok",
    "slip_d",
    "sprints"
  ],
  "onet-16216-document-aspects-formal-game-design": [
    "art_ref",
    "pillars",
    "rev_ok",
    "spec_ok"
  ],
  "onet-16219-monitor-regulatory-activity-maintain-compliance": [
    "age_days",
    "audit_gap",
    "met_r",
    "rules"
  ],
  "onet-16224-prepare-support-documentation-training-end": [
    "guides_ok",
    "labs_ok",
    "modules",
    "pass_bps"
  ],
  "onet-16228-document-technical-functions-specifications-new": [
    "api_doc",
    "funcs",
    "req_cov",
    "spec_ok"
  ],
  "onet-16229-develop-document-maintain-standards-best": [
    "adopt_bps",
    "procs",
    "rev_ok",
    "stale_p"
  ],
  "onet-16231-conduct-needs-assessments-identify-document": [
    "depts",
    "reqs_doc",
    "sign_off",
    "surveyed"
  ],
  "onet-16238-implement-electronic-document-processing-retrieva": [
    "docs_idx",
    "ocr_ok",
    "qry_ms",
    "sla_ms"
  ],
  "onet-20368-prepare-record-changes-official-documents": [
    "changes",
    "comp_ok",
    "legal_ok",
    "logged_c"
  ],
  "onet-21662-analyze-user-needs-software-requirements": [
    "cap_wk",
    "est_wk",
    "feas_ok",
    "reqs"
  ],
  "onet-21667-design-develop-modify-software-scientific": [
    "algos",
    "err_ppm",
    "max_ppm",
    "ver_ok"
  ],
  "onet-21671-monitor-functioning-equipment-operates-conformanc": [
    "drift_cnt",
    "in_spec",
    "max_drf",
    "sensors"
  ],
  "onet-21673-prepare-reports-correspondence-concerning-project": [
    "briefs",
    "late_cnt",
    "rev_ok",
    "sent_ok"
  ],
  "onet-21724-perform-integrated-computerized-geographic-gis": [
    "aligned",
    "cell_m",
    "crs_ok",
    "layers"
  ],
  "onet-21733-design-program-model-geographic-gis": [
    "max_cm",
    "models",
    "rmse_cm",
    "valid_m"
  ],
  "onet-21796-perform-file-signature-analysis-verify": [
    "files",
    "hidden_f",
    "mismatch",
    "sig_ok"
  ],
  "onet-21797-perform-forensic-investigations-operating-file": [
    "art_cnt",
    "chain_ok",
    "hash_ok",
    "images"
  ],
  "onet-21803-write-cyber-defense-recommendations-reports": [
    "cites_ok",
    "controls",
    "peer_ok",
    "rec_cnt"
  ],
  "onet-21804-write-reports-sign-affidavits-give": [
    "exhibits",
    "filed_ok",
    "notary_ok",
    "signed_e"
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

    def fn_check_lvl(tid, d, u):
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
        n = u.int_in(d["levels"], 1, 1000)
        dc = u.int_in(d["doc_lvl"], 0, 1000)
        m = u.int_in(d["mech_ok"], 0, 1000)
        x = u.int_in(d["miss_out"], 0, 1000)
        if any(v is None for v in (n, dc, m, x)) or max(dc, m, x) > n:
            return u.inv(tid, "bad_input")
        rd = rhe(dc * 10000, n)
        rm = rhe(m * 10000, n)
        res = {"task_id": tid, "status": "valid"}
        res["doc_bps"] = rd
        res["mech_bps"] = rm
        res["level_ready"] = (dc == n) and (m == n) and (x == 0)
        return res

    def fn_check_prd(tid, d, u):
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
        s = u.int_in(d["sprints"], 1, 500)
        p = u.int_in(d["proto_ok"], 0, 500)
        dc = u.int_in(d["doc_ok"], 0, 500)
        x = u.int_in(d["slip_d"], 0, 365)
        if any(v is None for v in (s, p, dc, x)) or p > s or dc > s:
            return u.inv(tid, "bad_input")
        rp = rhe(p * 10000, s)
        rd = rhe(dc * 10000, s)
        out = {"task_id": tid, "status": "valid"}
        out["proto_bps"] = rp
        out["doc_bps"] = rd
        out["sched_ok"] = (p == s) and (dc == s) and (x <= 3)
        return out

    def fn_check_gdd(tid, d, u):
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
        p = u.int_in(d["pillars"], 1, 500)
        s = u.int_in(d["spec_ok"], 0, 500)
        a = u.int_in(d["art_ref"], 0, 500)
        r = u.int_in(d["rev_ok"], 0, 500)
        if any(v is None for v in (p, s, a, r)) or max(s, a, r) > p:
            return u.inv(tid, "bad_input")
        sm = s + a + r
        rate = rhe(sm * 10000, 3 * p)
        miss_c = (p - s) + (p - a) + (p - r)
        res = {"task_id": tid, "status": "valid"}
        res["gdd_bps"] = rate
        res["gdd_gaps"] = miss_c
        res["gdd_complete"] = miss_c == 0
        return res

    def fn_check_reg(tid, d, u):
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
        r = u.int_in(d["rules"], 1, 5000)
        m = u.int_in(d["met_r"], 0, 5000)
        g = u.int_in(d["audit_gap"], 0, 5000)
        a = u.int_in(d["age_days"], 0, 3650)
        if any(v is None for v in (r, m, g, a)) or m > r:
            return u.inv(tid, "bad_input")
        rate = rhe(m * 10000, r)
        rem = r - m
        out = {"task_id": tid, "status": "valid"}
        out["met_bps"] = rate
        out["unmet_rules"] = rem
        out["compliant"] = (rem == 0) and (g == 0) and (a <= 180)
        return out

    def fn_check_trn(tid, d, u):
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
        m = u.int_in(d["modules"], 1, 5000)
        g = u.int_in(d["guides_ok"], 0, 5000)
        l = u.int_in(d["labs_ok"], 0, 5000)
        p = u.int_in(d["pass_bps"], 0, 10000)
        if any(v is None for v in (m, g, l, p)) or g > m or l > m:
            return u.inv(tid, "bad_input")
        rg = rhe(g * 10000, m)
        rl = rhe(l * 10000, m)
        res = {"task_id": tid, "status": "valid"}
        res["guide_bps"] = rg
        res["lab_bps"] = rl
        res["train_ready"] = (g == m) and (l == m) and (p >= 8000)
        return res

    CHECK_FNS = {
        "onet-16209-develop-maintain-design-level-documentation": fn_check_lvl,
        "onet-16212-create-manage-documentation-production-schedules": fn_check_prd,
        "onet-16216-document-aspects-formal-game-design": fn_check_gdd,
        "onet-16219-monitor-regulatory-activity-maintain-compliance": fn_check_reg,
        "onet-16224-prepare-support-documentation-training-end": fn_check_trn,
    }
    return CHECK_FNS


def _init_b1():

    def fn_check_cms(tid, d, u):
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
        s = u.int_in(d["spec_ok"], 0, 5000)
        a = u.int_in(d["api_doc"], 0, 5000)
        r = u.int_in(d["req_cov"], 0, 10000)
        if any(v is None for v in (f, s, a, r)) or s > f or a > f:
            return u.inv(tid, "bad_input")
        rs = rhe(s * 10000, f)
        ra = rhe(a * 10000, f)
        res = {"task_id": tid, "status": "valid"}
        res["spec_bps"] = rs
        res["api_bps"] = ra
        res["cms_ready"] = (s == f) and (a == f) and (r >= 9500)
        return res

    def fn_check_spr(tid, d, u):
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
        p = u.int_in(d["procs"], 1, 5000)
        r = u.int_in(d["rev_ok"], 0, 5000)
        s = u.int_in(d["stale_p"], 0, 5000)
        a = u.int_in(d["adopt_bps"], 0, 10000)
        if any(v is None for v in (p, r, s, a)) or r > p or s > p:
            return u.inv(tid, "bad_input")
        rate = rhe(r * 10000, p)
        cur = p - s
        out = {"task_id": tid, "status": "valid"}
        out["rev_bps"] = rate
        out["fresh_procs"] = cur
        out["std_healthy"] = (r == p) and (s == 0) and (a >= 8500)
        return out

    def fn_check_ned(tid, d, u):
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
        n = u.int_in(d["depts"], 1, 1000)
        s = u.int_in(d["surveyed"], 0, 1000)
        r = u.int_in(d["reqs_doc"], 0, 50000)
        o = u.int_in(d["sign_off"], 0, 1000)
        if any(v is None for v in (n, s, r, o)) or s > n or o > s:
            return u.inv(tid, "bad_input")
        rs = rhe(s * 10000, n)
        ro = rhe(o * 10000, n)
        res = {"task_id": tid, "status": "valid"}
        res["survey_bps"] = rs
        res["signoff_bps"] = ro
        res["assess_done"] = (s == n) and (o == n) and (r >= n)
        return res

    def fn_check_edp(tid, d, u):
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
        n = u.int_in(d["docs_idx"], 1, 10**7)
        o = u.int_in(d["ocr_ok"], 0, 10**7)
        q = u.int_in(d["qry_ms"], 1, 60000)
        s = u.int_in(d["sla_ms"], 1, 60000)
        if any(v is None for v in (n, o, q, s)) or o > n:
            return u.inv(tid, "bad_input")
        rate = rhe(o * 10000, n)
        ex = q - s if q > s else 0
        out = {"task_id": tid, "status": "valid"}
        out["ocr_bps"] = rate
        out["qry_excess"] = ex
        out["edp_pass"] = (rate >= 9800) and (q <= s)
        return out

    def fn_check_chg(tid, d, u):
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
        c = u.int_in(d["changes"], 1, 50000)
        g = u.int_in(d["logged_c"], 0, 50000)
        l = u.int_in(d["legal_ok"], 0, 50000)
        k = u.int_in(d["comp_ok"], 0, 50000)
        if any(v is None for v in (c, g, l, k)) or max(g, l, k) > c:
            return u.inv(tid, "bad_input")
        sm = g + l + k
        rate = rhe(sm * 10000, 3 * c)
        miss_c = (c - g) + (c - l) + (c - k)
        res = {"task_id": tid, "status": "valid"}
        res["ctrl_bps"] = rate
        res["ctrl_gaps"] = miss_c
        res["confirmed"] = miss_c == 0
        return res

    CHECK_FNS = {
        "onet-16228-document-technical-functions-specifications-new": fn_check_cms,
        "onet-16229-develop-document-maintain-standards-best": fn_check_spr,
        "onet-16231-conduct-needs-assessments-identify-document": fn_check_ned,
        "onet-16238-implement-electronic-document-processing-retrieva": fn_check_edp,
        "onet-20368-prepare-record-changes-official-documents": fn_check_chg,
    }
    return CHECK_FNS


def _init_b2():

    def fn_check_fsb(tid, d, u):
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
        r = u.int_in(d["reqs"], 1, 50000)
        f = u.int_in(d["feas_ok"], 0, 50000)
        e = u.int_in(d["est_wk"], 1, 520)
        c = u.int_in(d["cap_wk"], 1, 520)
        if any(v is None for v in (r, f, e, c)) or f > r:
            return u.inv(tid, "bad_input")
        rate = rhe(f * 10000, r)
        ex = e - c if e > c else 0
        res = {"task_id": tid, "status": "valid"}
        res["feas_bps"] = rate
        res["wk_excess"] = ex
        res["feasible"] = (f == r) and (e <= c)
        return res

    def fn_check_sci(tid, d, u):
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
        a = u.int_in(d["algos"], 1, 5000)
        v = u.int_in(d["ver_ok"], 0, 5000)
        e = u.int_in(d["err_ppm"], 0, 1000000)
        m = u.int_in(d["max_ppm"], 1, 1000000)
        if any(x is None for x in (a, v, e, m)) or v > a:
            return u.inv(tid, "bad_input")
        rate = rhe(v * 10000, a)
        ex = e - m if e > m else 0
        out = {"task_id": tid, "status": "valid"}
        out["ver_bps"] = rate
        out["ppm_excess"] = ex
        out["sci_pass"] = (v == a) and (e <= m)
        return out

    def fn_check_eqp(tid, d, u):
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
        s = u.int_in(d["sensors"], 1, 50000)
        i = u.int_in(d["in_spec"], 0, 50000)
        dr = u.int_in(d["drift_cnt"], 0, 50000)
        m = u.int_in(d["max_drf"], 0, 50000)
        if any(v is None for v in (s, i, dr, m)) or i > s or dr > s:
            return u.inv(tid, "bad_input")
        rate = rhe(i * 10000, s)
        ex = dr - m if dr > m else 0
        res = {"task_id": tid, "status": "valid"}
        res["spec_bps"] = rate
        res["drift_excess"] = ex
        res["in_conform"] = (i == s) and (dr <= m)
        return res

    def fn_check_cor(tid, d, u):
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
        b = u.int_in(d["briefs"], 1, 5000)
        s = u.int_in(d["sent_ok"], 0, 5000)
        l = u.int_in(d["late_cnt"], 0, 5000)
        r = u.int_in(d["rev_ok"], 0, 5000)
        if any(v is None for v in (b, s, l, r)) or s > b or l > s or r > b:
            return u.inv(tid, "bad_input")
        timely = s - l
        rate = rhe(timely * 10000, b)
        out = {"task_id": tid, "status": "valid"}
        out["on_time_cnt"] = timely
        out["on_time_bps"] = rate
        out["comms_ok"] = (timely == b) and (r == b)
        return out

    def fn_check_gis(tid, d, u):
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
        a = u.int_in(d["aligned"], 0, 5000)
        c = u.int_in(d["crs_ok"], 0, 5000)
        m = u.int_in(d["cell_m"], 1, 10000)
        if any(v is None for v in (l, a, c, m)) or a > l or c > l:
            return u.inv(tid, "bad_input")
        ra = rhe(a * 10000, l)
        rc = rhe(c * 10000, l)
        res = {"task_id": tid, "status": "valid"}
        res["align_bps"] = ra
        res["crs_bps"] = rc
        res["gis_ready"] = (a == l) and (c == l) and (m <= 30)
        return res

    CHECK_FNS = {
        "onet-21662-analyze-user-needs-software-requirements": fn_check_fsb,
        "onet-21667-design-develop-modify-software-scientific": fn_check_sci,
        "onet-21671-monitor-functioning-equipment-operates-conformanc": fn_check_eqp,
        "onet-21673-prepare-reports-correspondence-concerning-project": fn_check_cor,
        "onet-21724-perform-integrated-computerized-geographic-gis": fn_check_gis,
    }
    return CHECK_FNS


def _init_b3():

    def fn_check_gmd(tid, d, u):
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
        m = u.int_in(d["models"], 1, 5000)
        v = u.int_in(d["valid_m"], 0, 5000)
        r = u.int_in(d["rmse_cm"], 0, 100000)
        x = u.int_in(d["max_cm"], 1, 100000)
        if any(k is None for k in (m, v, r, x)) or v > m:
            return u.inv(tid, "bad_input")
        rate = rhe(v * 10000, m)
        ex = r - x if r > x else 0
        res = {"task_id": tid, "status": "valid"}
        res["valid_bps"] = rate
        res["rmse_excess"] = ex
        res["model_pass"] = (v == m) and (r <= x)
        return res

    def fn_check_sig(tid, d, u):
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
        f = u.int_in(d["files"], 1, 10**7)
        s = u.int_in(d["sig_ok"], 0, 10**7)
        m = u.int_in(d["mismatch"], 0, 10**7)
        h = u.int_in(d["hidden_f"], 0, 10**7)
        if any(v is None for v in (f, s, m, h)) or s + m > f or h > f:
            return u.inv(tid, "bad_input")
        rate = rhe(s * 10000, f)
        bad = m + h
        out = {"task_id": tid, "status": "valid"}
        out["sig_bps"] = rate
        out["suspect_cnt"] = bad
        out["media_clean"] = (bad == 0) and (s == f)
        return out

    def fn_check_for(tid, d, u):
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
        i = u.int_in(d["images"], 1, 5000)
        h = u.int_in(d["hash_ok"], 0, 5000)
        c = u.int_in(d["chain_ok"], 0, 5000)
        a = u.int_in(d["art_cnt"], 0, 500000)
        if any(v is None for v in (i, h, c, a)) or h > i or c > i:
            return u.inv(tid, "bad_input")
        rh = rhe(h * 10000, i)
        rc = rhe(c * 10000, i)
        res = {"task_id": tid, "status": "valid"}
        res["hash_bps"] = rh
        res["chain_bps"] = rc
        res["admissible"] = (h == i) and (c == i)
        return res

    def fn_check_cyb(tid, d, u):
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
        c = u.int_in(d["controls"], 1, 5000)
        r = u.int_in(d["rec_cnt"], 0, 5000)
        k = u.int_in(d["cites_ok"], 0, 5000)
        p = u.int_in(d["peer_ok"], 0, 5000)
        if any(v is None for v in (c, r, k, p)) or r > c or k > r or p > r:
            return u.inv(tid, "bad_input")
        rr = rhe(r * 10000, c)
        rp = rhe(p * 10000, r) if r else 0
        out = {"task_id": tid, "status": "valid"}
        out["rec_bps"] = rr
        out["peer_bps"] = rp
        out["pub_ready"] = (r == c) and (k == r) and (p == r)
        return out

    def fn_check_aff(tid, d, u):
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
        e = u.int_in(d["exhibits"], 1, 5000)
        s = u.int_in(d["signed_e"], 0, 5000)
        n = u.int_in(d["notary_ok"], 0, 5000)
        f = u.int_in(d["filed_ok"], 0, 5000)
        if any(v is None for v in (e, s, n, f)) or s > e or n > s or f > n:
            return u.inv(tid, "bad_input")
        rate = rhe(f * 10000, e)
        rem = e - f
        res = {"task_id": tid, "status": "valid"}
        res["filed_bps"] = rate
        res["pending_ex"] = rem
        res["court_ready"] = rem == 0
        return res

    CHECK_FNS = {
        "onet-21733-design-program-model-geographic-gis": fn_check_gmd,
        "onet-21796-perform-file-signature-analysis-verify": fn_check_sig,
        "onet-21797-perform-forensic-investigations-operating-file": fn_check_for,
        "onet-21803-write-cyber-defense-recommendations-reports": fn_check_cyb,
        "onet-21804-write-reports-sign-affidavits-give": fn_check_aff,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Develop and maintain design level documentation, including mechanics, guidelines, and mission outlines": "onet-16209-develop-maintain-design-level-documentation",
  "Create and manage documentation, production schedules, prototyping goals": "onet-16212-create-manage-documentation-production-schedules",
  "Document all aspects of formal game design": "onet-16216-document-aspects-formal-game-design",
  "Monitor regulatory activity to maintain compliance with records and document management laws": "onet-16219-monitor-regulatory-activity-maintain-compliance",
  "Prepare support documentation and training materials for end users of document management systems": "onet-16224-prepare-support-documentation-training-end",
  "Document technical functions and specifications for new or proposed content management systems": "onet-16228-document-technical-functions-specifications-new",
  "Develop, document, or maintain standards, best practices, or system usage procedures": "onet-16229-develop-document-maintain-standards-best",
  "Conduct needs assessments to identify document management requirements of departments or end users": "onet-16231-conduct-needs-assessments-identify-document",
  "Implement electronic document processing, retrieval": "onet-16238-implement-electronic-document-processing-retrieva",
  "Prepare and record changes to official documents and confirm changes with legal and compliance management staff": "onet-20368-prepare-record-changes-official-documents",
  "Analyze user needs and software requirements to determine feasibility of design within time and cost constraints": "onet-21662-analyze-user-needs-software-requirements",
  "Design, develop and modify software systems": "onet-21667-design-develop-modify-software-scientific",
  "Monitor functioning of equipment to ensure system operates in conformance with specifications": "onet-21671-monitor-functioning-equipment-operates-conformanc",
  "Prepare reports or correspondence concerning project specifications, activities, or status": "onet-21673-prepare-reports-correspondence-concerning-project",
  "Perform integrated or computerized Geographic Information Systems (GIS) analyses to address scientific problems": "onet-21724-perform-integrated-computerized-geographic-gis",
  "Design, program, or model Geographic Information Systems (GIS) applications or procedures": "onet-21733-design-program-model-geographic-gis",
  "Perform file signature analysis to verify files on storage media or discover potential hidden files": "onet-21796-perform-file-signature-analysis-verify",
  "Perform forensic investigations of operating or file systems": "onet-21797-perform-forensic-investigations-operating-file",
  "Write cyber defense recommendations, reports, or white papers using research or experience": "onet-21803-write-cyber-defense-recommendations-reports",
  "Write reports, sign affidavits, or give depositions for legal proceedings": "onet-21804-write-reports-sign-affidavits-give"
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
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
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
