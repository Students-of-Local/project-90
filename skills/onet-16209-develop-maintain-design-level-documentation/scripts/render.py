#!/usr/bin/env python3
"""Deterministic renderer for onet-16209-develop-maintain-design-level-documentation."""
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

    def fn_render_lvl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lv = u.int_in(d["levels"], 1, 1000)
        dl = u.int_in(d["doc_lvl"], 0, 1000)
        mo = u.int_in(d["mech_ok"], 0, 1000)
        ms = u.int_in(d["miss_out"], 0, 1000)
        if None in (lv, dl, mo, ms) or dl > lv or mo > lv or ms > lv:
            return u.inv(tid, "bad_input")
        dbps = u.div_he(dl * 10000, lv)
        mbps = u.div_he(mo * 10000, lv)
        return {
            "task_id": tid,
            "status": "valid",
            "doc_bps": dbps,
            "mech_bps": mbps,
            "level_ready": dl == lv and mo == lv and ms == 0,
        }

    def fn_render_prd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sp = u.int_in(d["sprints"], 1, 500)
        po = u.int_in(d["proto_ok"], 0, 500)
        do = u.int_in(d["doc_ok"], 0, 500)
        sl = u.int_in(d["slip_d"], 0, 365)
        if None in (sp, po, do, sl) or po > sp or do > sp:
            return u.inv(tid, "bad_input")
        pbps = u.div_he(po * 10000, sp)
        dbps = u.div_he(do * 10000, sp)
        return {
            "task_id": tid,
            "status": "valid",
            "proto_bps": pbps,
            "doc_bps": dbps,
            "sched_ok": po == sp and do == sp and sl <= 3,
        }

    def fn_render_gdd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pl = u.int_in(d["pillars"], 1, 500)
        so = u.int_in(d["spec_ok"], 0, 500)
        ar = u.int_in(d["art_ref"], 0, 500)
        ro = u.int_in(d["rev_ok"], 0, 500)
        if None in (pl, so, ar, ro) or so > pl or ar > pl or ro > pl:
            return u.inv(tid, "bad_input")
        score = u.div_he((so + ar + ro) * 10000, 3 * pl)
        gaps = 3 * pl - so - ar - ro
        return {
            "task_id": tid,
            "status": "valid",
            "gdd_bps": score,
            "gdd_gaps": gaps,
            "gdd_complete": gaps == 0,
        }

    def fn_render_reg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rl = u.int_in(d["rules"], 1, 5000)
        mr = u.int_in(d["met_r"], 0, 5000)
        ag = u.int_in(d["audit_gap"], 0, 5000)
        ad = u.int_in(d["age_days"], 0, 3650)
        if None in (rl, mr, ag, ad) or mr > rl:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mr * 10000, rl)
        return {
            "task_id": tid,
            "status": "valid",
            "met_bps": mbps,
            "unmet_rules": rl - mr,
            "compliant": mr == rl and ag == 0 and ad <= 180,
        }

    def fn_render_trn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        md = u.int_in(d["modules"], 1, 5000)
        go = u.int_in(d["guides_ok"], 0, 5000)
        lo = u.int_in(d["labs_ok"], 0, 5000)
        pb = u.int_in(d["pass_bps"], 0, 10000)
        if None in (md, go, lo, pb) or go > md or lo > md:
            return u.inv(tid, "bad_input")
        gbps = u.div_he(go * 10000, md)
        lbps = u.div_he(lo * 10000, md)
        return {
            "task_id": tid,
            "status": "valid",
            "guide_bps": gbps,
            "lab_bps": lbps,
            "train_ready": go == md and lo == md and pb >= 8000,
        }

    RENDER_FNS = {
        "onet-16209-develop-maintain-design-level-documentation": fn_render_lvl,
        "onet-16212-create-manage-documentation-production-schedules": fn_render_prd,
        "onet-16216-document-aspects-formal-game-design": fn_render_gdd,
        "onet-16219-monitor-regulatory-activity-maintain-compliance": fn_render_reg,
        "onet-16224-prepare-support-documentation-training-end": fn_render_trn,
    }
    return RENDER_FNS


def _init_b1():

    def fn_render_cms(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fn = u.int_in(d["funcs"], 1, 5000)
        so = u.int_in(d["spec_ok"], 0, 5000)
        ad = u.int_in(d["api_doc"], 0, 5000)
        rc = u.int_in(d["req_cov"], 0, 10000)
        if None in (fn, so, ad, rc) or so > fn or ad > fn:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(so * 10000, fn)
        abps = u.div_he(ad * 10000, fn)
        return {
            "task_id": tid,
            "status": "valid",
            "spec_bps": sbps,
            "api_bps": abps,
            "cms_ready": so == fn and ad == fn and rc >= 9500,
        }

    def fn_render_spr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pr = u.int_in(d["procs"], 1, 5000)
        ro = u.int_in(d["rev_ok"], 0, 5000)
        sp = u.int_in(d["stale_p"], 0, 5000)
        ab = u.int_in(d["adopt_bps"], 0, 10000)
        if None in (pr, ro, sp, ab) or ro > pr or sp > pr:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(ro * 10000, pr)
        return {
            "task_id": tid,
            "status": "valid",
            "rev_bps": rbps,
            "fresh_procs": pr - sp,
            "std_healthy": ro == pr and sp == 0 and ab >= 8500,
        }

    def fn_render_ned(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dp = u.int_in(d["depts"], 1, 1000)
        sv = u.int_in(d["surveyed"], 0, 1000)
        rd = u.int_in(d["reqs_doc"], 0, 50000)
        so = u.int_in(d["sign_off"], 0, 1000)
        if None in (dp, sv, rd, so) or sv > dp or so > sv:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sv * 10000, dp)
        obps = u.div_he(so * 10000, dp)
        return {
            "task_id": tid,
            "status": "valid",
            "survey_bps": sbps,
            "signoff_bps": obps,
            "assess_done": sv == dp and so == dp and rd >= dp,
        }

    def fn_render_edp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        di = u.int_in(d["docs_idx"], 1, 10**7)
        oc = u.int_in(d["ocr_ok"], 0, 10**7)
        qm = u.int_in(d["qry_ms"], 1, 60000)
        sm = u.int_in(d["sla_ms"], 1, 60000)
        if None in (di, oc, qm, sm) or oc > di:
            return u.inv(tid, "bad_input")
        obps = u.div_he(oc * 10000, di)
        ov = max(0, qm - sm)
        return {
            "task_id": tid,
            "status": "valid",
            "ocr_bps": obps,
            "qry_excess": ov,
            "edp_pass": obps >= 9800 and ov == 0,
        }

    def fn_render_chg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ch = u.int_in(d["changes"], 1, 50000)
        lg = u.int_in(d["logged_c"], 0, 50000)
        lo = u.int_in(d["legal_ok"], 0, 50000)
        co = u.int_in(d["comp_ok"], 0, 50000)
        if None in (ch, lg, lo, co) or lg > ch or lo > ch or co > ch:
            return u.inv(tid, "bad_input")
        score = u.div_he((lg + lo + co) * 10000, 3 * ch)
        gaps = 3 * ch - lg - lo - co
        return {
            "task_id": tid,
            "status": "valid",
            "ctrl_bps": score,
            "ctrl_gaps": gaps,
            "confirmed": gaps == 0,
        }

    RENDER_FNS = {
        "onet-16228-document-technical-functions-specifications-new": fn_render_cms,
        "onet-16229-develop-document-maintain-standards-best": fn_render_spr,
        "onet-16231-conduct-needs-assessments-identify-document": fn_render_ned,
        "onet-16238-implement-electronic-document-processing-retrieva": fn_render_edp,
        "onet-20368-prepare-record-changes-official-documents": fn_render_chg,
    }
    return RENDER_FNS


def _init_b2():

    def fn_render_fsb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["reqs"], 1, 50000)
        fo = u.int_in(d["feas_ok"], 0, 50000)
        ew = u.int_in(d["est_wk"], 1, 520)
        cw = u.int_in(d["cap_wk"], 1, 520)
        if None in (rq, fo, ew, cw) or fo > rq:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(fo * 10000, rq)
        ov = max(0, ew - cw)
        return {
            "task_id": tid,
            "status": "valid",
            "feas_bps": fbps,
            "wk_excess": ov,
            "feasible": fo == rq and ov == 0,
        }

    def fn_render_sci(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        al = u.int_in(d["algos"], 1, 5000)
        vo = u.int_in(d["ver_ok"], 0, 5000)
        ep = u.int_in(d["err_ppm"], 0, 1000000)
        mp = u.int_in(d["max_ppm"], 1, 1000000)
        if None in (al, vo, ep, mp) or vo > al:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vo * 10000, al)
        ov = max(0, ep - mp)
        return {
            "task_id": tid,
            "status": "valid",
            "ver_bps": vbps,
            "ppm_excess": ov,
            "sci_pass": vo == al and ov == 0,
        }

    def fn_render_eqp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["sensors"], 1, 50000)
        is_c = u.int_in(d["in_spec"], 0, 50000)
        dc = u.int_in(d["drift_cnt"], 0, 50000)
        md = u.int_in(d["max_drf"], 0, 50000)
        if None in (sn, is_c, dc, md) or is_c > sn or dc > sn:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(is_c * 10000, sn)
        ov = max(0, dc - md)
        return {
            "task_id": tid,
            "status": "valid",
            "spec_bps": sbps,
            "drift_excess": ov,
            "in_conform": is_c == sn and ov == 0,
        }

    def fn_render_cor(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        br = u.int_in(d["briefs"], 1, 5000)
        so = u.int_in(d["sent_ok"], 0, 5000)
        lc = u.int_in(d["late_cnt"], 0, 5000)
        ro = u.int_in(d["rev_ok"], 0, 5000)
        if None in (br, so, lc, ro) or so > br or lc > so or ro > br:
            return u.inv(tid, "bad_input")
        on_time = so - lc
        obps = u.div_he(on_time * 10000, br)
        return {
            "task_id": tid,
            "status": "valid",
            "on_time_cnt": on_time,
            "on_time_bps": obps,
            "comms_ok": on_time == br and ro == br,
        }

    def fn_render_gis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ly = u.int_in(d["layers"], 1, 5000)
        al = u.int_in(d["aligned"], 0, 5000)
        co = u.int_in(d["crs_ok"], 0, 5000)
        cm = u.int_in(d["cell_m"], 1, 10000)
        if None in (ly, al, co, cm) or al > ly or co > ly:
            return u.inv(tid, "bad_input")
        abps = u.div_he(al * 10000, ly)
        cbps = u.div_he(co * 10000, ly)
        return {
            "task_id": tid,
            "status": "valid",
            "align_bps": abps,
            "crs_bps": cbps,
            "gis_ready": al == ly and co == ly and cm <= 30,
        }

    RENDER_FNS = {
        "onet-21662-analyze-user-needs-software-requirements": fn_render_fsb,
        "onet-21667-design-develop-modify-software-scientific": fn_render_sci,
        "onet-21671-monitor-functioning-equipment-operates-conformanc": fn_render_eqp,
        "onet-21673-prepare-reports-correspondence-concerning-project": fn_render_cor,
        "onet-21724-perform-integrated-computerized-geographic-gis": fn_render_gis,
    }
    return RENDER_FNS


def _init_b3():

    def fn_render_gmd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        md = u.int_in(d["models"], 1, 5000)
        vm = u.int_in(d["valid_m"], 0, 5000)
        rc = u.int_in(d["rmse_cm"], 0, 100000)
        mc = u.int_in(d["max_cm"], 1, 100000)
        if None in (md, vm, rc, mc) or vm > md:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vm * 10000, md)
        ov = max(0, rc - mc)
        return {
            "task_id": tid,
            "status": "valid",
            "valid_bps": vbps,
            "rmse_excess": ov,
            "model_pass": vm == md and ov == 0,
        }

    def fn_render_sig(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fl = u.int_in(d["files"], 1, 10**7)
        so = u.int_in(d["sig_ok"], 0, 10**7)
        mm = u.int_in(d["mismatch"], 0, 10**7)
        hf = u.int_in(d["hidden_f"], 0, 10**7)
        if None in (fl, so, mm, hf) or so + mm > fl or hf > fl:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(so * 10000, fl)
        suspect = mm + hf
        return {
            "task_id": tid,
            "status": "valid",
            "sig_bps": sbps,
            "suspect_cnt": suspect,
            "media_clean": suspect == 0 and so == fl,
        }

    def fn_render_for(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        im = u.int_in(d["images"], 1, 5000)
        ho = u.int_in(d["hash_ok"], 0, 5000)
        co = u.int_in(d["chain_ok"], 0, 5000)
        ac = u.int_in(d["art_cnt"], 0, 500000)
        if None in (im, ho, co, ac) or ho > im or co > im:
            return u.inv(tid, "bad_input")
        hbps = u.div_he(ho * 10000, im)
        cbps = u.div_he(co * 10000, im)
        return {
            "task_id": tid,
            "status": "valid",
            "hash_bps": hbps,
            "chain_bps": cbps,
            "admissible": ho == im and co == im,
        }

    def fn_render_cyb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["controls"], 1, 5000)
        rc = u.int_in(d["rec_cnt"], 0, 5000)
        co = u.int_in(d["cites_ok"], 0, 5000)
        po = u.int_in(d["peer_ok"], 0, 5000)
        if None in (ct, rc, co, po) or rc > ct or co > rc or po > rc:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(rc * 10000, ct)
        pbps = u.div_he(po * 10000, rc) if rc > 0 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "rec_bps": rbps,
            "peer_bps": pbps,
            "pub_ready": rc == ct and co == rc and po == rc,
        }

    def fn_render_aff(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ex = u.int_in(d["exhibits"], 1, 5000)
        se = u.int_in(d["signed_e"], 0, 5000)
        no = u.int_in(d["notary_ok"], 0, 5000)
        fo = u.int_in(d["filed_ok"], 0, 5000)
        if None in (ex, se, no, fo) or se > ex or no > se or fo > no:
            return u.inv(tid, "bad_input")
        fbps = u.div_he(fo * 10000, ex)
        pend = ex - fo
        return {
            "task_id": tid,
            "status": "valid",
            "filed_bps": fbps,
            "pending_ex": pend,
            "court_ready": pend == 0,
        }

    RENDER_FNS = {
        "onet-21733-design-program-model-geographic-gis": fn_render_gmd,
        "onet-21796-perform-file-signature-analysis-verify": fn_render_sig,
        "onet-21797-perform-forensic-investigations-operating-file": fn_render_for,
        "onet-21803-write-cyber-defense-recommendations-reports": fn_render_cyb,
        "onet-21804-write-reports-sign-affidavits-give": fn_render_aff,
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
