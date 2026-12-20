#!/usr/bin/env python3
"""Deterministic renderer for sec-imatrix-calib-corpus-qa."""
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
  "sec-imatrix-calib-corpus-qa": "sec-imatrix-calib-corpus-qa",
  "sec-json-repair-diff-audit": "sec-json-repair-diff-audit",
  "sec-jsonl-utf8-control-clean": "sec-jsonl-utf8-control-clean",
  "sec-kserve-inferencesvc-lint": "sec-kserve-inferencesvc-lint",
  "sec-lance-duckdb-index-audit": "sec-lance-duckdb-index-audit",
  "sec-langfuse-otel-trace-eval": "sec-langfuse-otel-trace-eval",
  "sec-litellm-router-yaml-lint": "sec-litellm-router-yaml-lint",
  "sec-llamacpp-grammar-gbnf-lint": "sec-llamacpp-grammar-gbnf-lint",
  "sec-llamacpp-rpc-cluster-plan": "sec-llamacpp-rpc-cluster-plan",
  "sec-llamacpp-slot-concurrency": "sec-llamacpp-slot-concurrency",
  "sec-local-ai-electricity-roi": "sec-local-ai-electricity-roi",
  "sec-lora-adapter-compat-audit": "sec-lora-adapter-compat-audit",
  "sec-mcp-server-config-audit": "sec-mcp-server-config-audit",
  "sec-mcp-tool-token-overhead": "sec-mcp-tool-token-overhead",
  "sec-mlx-lm-unified-mem-calc": "sec-mlx-lm-unified-mem-calc",
  "sec-model-license-compat": "sec-model-license-compat",
  "sec-ner-bio-tag-sequence-chk": "sec-ner-bio-tag-sequence-chk",
  "sec-ollama-blob-orphan-audit": "sec-ollama-blob-orphan-audit",
  "sec-ollama-modelfile-lint": "sec-ollama-modelfile-lint",
  "sec-ollama-show-manifest-audit": "sec-ollama-show-manifest-audit"
}
REQ_FIELDS = {
  "sec-imatrix-calib-corpus-qa": [
    "dom_cnt",
    "tok_cnt",
    "utf_bad",
    "dup_bps"
  ],
  "sec-json-repair-diff-audit": [
    "tot_cas",
    "trc_cnt",
    "rep_ok",
    "key_drp"
  ],
  "sec-jsonl-utf8-control-clean": [
    "lin_tot",
    "bad_jsn",
    "ctl_cnt",
    "utf_bad"
  ],
  "sec-kserve-inferencesvc-lint": [
    "isvc_spec"
  ],
  "sec-lance-duckdb-index-audit": [
    "frg_cnt",
    "max_frg",
    "del_bps",
    "max_del"
  ],
  "sec-langfuse-otel-trace-eval": [
    "spn_ms",
    "root_ms",
    "spn_tok",
    "rpt_tok"
  ],
  "sec-litellm-router-yaml-lint": [
    "router_spec"
  ],
  "sec-llamacpp-grammar-gbnf-lint": [
    "rul_tot",
    "und_cnt",
    "cyc_cnt",
    "root_ok"
  ],
  "sec-llamacpp-rpc-cluster-plan": [
    "mdl_mb",
    "nod1_mb",
    "nod2_mb",
    "ovh_mb"
  ],
  "sec-llamacpp-slot-concurrency": [
    "vrm_mb",
    "wt_mb",
    "kv_slot",
    "slt_cnt"
  ],
  "sec-local-ai-electricity-roi": [
    "gpu_wat",
    "tok_sec",
    "kwh_cts",
    "cap_cts"
  ],
  "sec-lora-adapter-compat-audit": [
    "bas_dim",
    "lor_dim",
    "bas_lyr",
    "lor_lyr"
  ],
  "sec-mcp-server-config-audit": [
    "srv_tot",
    "key_raw",
    "pth_bad",
    "tls_ok"
  ],
  "sec-mcp-tool-token-overhead": [
    "tol_cnt",
    "tok_avg",
    "ctx_lim",
    "max_bps"
  ],
  "sec-mlx-lm-unified-mem-calc": [
    "uni_mb",
    "mdl_mb",
    "os_mb",
    "kv_ktok"
  ],
  "sec-model-license-compat": [
    "bas_com",
    "lor_com",
    "dat_com",
    "att_ok"
  ],
  "sec-ner-bio-tag-sequence-chk": [
    "seq_tot",
    "bio_bad",
    "len_bad",
    "emp_cnt"
  ],
  "sec-ollama-blob-orphan-audit": [
    "blb_tot",
    "ref_cnt",
    "orp_mb",
    "max_orp"
  ],
  "sec-ollama-modelfile-lint": [
    "frm_cnt",
    "prm_bad",
    "tpl_ok",
    "stp_cnt"
  ],
  "sec-ollama-show-manifest-audit": [
    "vrm_mb",
    "cpu_mb",
    "dig_ok",
    "min_gpu"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-imatrix-calib-corpus-qa": [
    "dom_cnt",
    "dup_bps",
    "tok_cnt",
    "utf_bad"
  ],
  "sec-json-repair-diff-audit": [
    "key_drp",
    "rep_ok",
    "tot_cas",
    "trc_cnt"
  ],
  "sec-jsonl-utf8-control-clean": [
    "bad_jsn",
    "ctl_cnt",
    "lin_tot",
    "utf_bad"
  ],
  "sec-kserve-inferencesvc-lint": [
    "isvc_spec"
  ],
  "sec-lance-duckdb-index-audit": [
    "del_bps",
    "frg_cnt",
    "max_del",
    "max_frg"
  ],
  "sec-langfuse-otel-trace-eval": [
    "root_ms",
    "rpt_tok",
    "spn_ms",
    "spn_tok"
  ],
  "sec-litellm-router-yaml-lint": [
    "router_spec"
  ],
  "sec-llamacpp-grammar-gbnf-lint": [
    "cyc_cnt",
    "root_ok",
    "rul_tot",
    "und_cnt"
  ],
  "sec-llamacpp-rpc-cluster-plan": [
    "mdl_mb",
    "nod1_mb",
    "nod2_mb",
    "ovh_mb"
  ],
  "sec-llamacpp-slot-concurrency": [
    "kv_slot",
    "slt_cnt",
    "vrm_mb",
    "wt_mb"
  ],
  "sec-local-ai-electricity-roi": [
    "cap_cts",
    "gpu_wat",
    "kwh_cts",
    "tok_sec"
  ],
  "sec-lora-adapter-compat-audit": [
    "bas_dim",
    "bas_lyr",
    "lor_dim",
    "lor_lyr"
  ],
  "sec-mcp-server-config-audit": [
    "key_raw",
    "pth_bad",
    "srv_tot",
    "tls_ok"
  ],
  "sec-mcp-tool-token-overhead": [
    "ctx_lim",
    "max_bps",
    "tok_avg",
    "tol_cnt"
  ],
  "sec-mlx-lm-unified-mem-calc": [
    "kv_ktok",
    "mdl_mb",
    "os_mb",
    "uni_mb"
  ],
  "sec-model-license-compat": [
    "att_ok",
    "bas_com",
    "dat_com",
    "lor_com"
  ],
  "sec-ner-bio-tag-sequence-chk": [
    "bio_bad",
    "emp_cnt",
    "len_bad",
    "seq_tot"
  ],
  "sec-ollama-blob-orphan-audit": [
    "blb_tot",
    "max_orp",
    "orp_mb",
    "ref_cnt"
  ],
  "sec-ollama-modelfile-lint": [
    "frm_cnt",
    "prm_bad",
    "stp_cnt",
    "tpl_ok"
  ],
  "sec-ollama-show-manifest-audit": [
    "cpu_mb",
    "dig_ok",
    "min_gpu",
    "vrm_mb"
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
        "imx_qa": "sec-imatrix-calib-corpus-qa",
        "jsn_rep": "sec-json-repair-diff-audit",
        "jnl_utf": "sec-jsonl-utf8-control-clean",
        "ksv_lnt": "sec-kserve-inferencesvc-lint",
        "lnc_idx": "sec-lance-duckdb-index-audit",
    }

    def fn_render_imx_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dc = u.int_in(d["dom_cnt"], 1, 500)
        tc = u.int_in(d["tok_cnt"], 100, 10**8)
        ub = u.int_in(d["utf_bad"], 0, 100000)
        db = u.int_in(d["dup_bps"], 0, 10000)
        if None in (dc, tc, ub, db):
            return u.inv(tid, "bad_input")
        avg = u.div_he(tc, dc)
        return {
            "task_id": tid,
            "status": "valid",
            "tok_dom": avg,
            "qa_ok": dc >= 5 and tc >= 50000 and ub == 0 and db <= 500,
        }

    def fn_render_jsn_rep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["tot_cas"], 1, 50000)
        tr = u.int_in(d["trc_cnt"], 0, 50000)
        ro = u.int_in(d["rep_ok"], 0, 50000)
        kd = u.int_in(d["key_drp"], 0, 50000)
        if None in (tc, tr, ro, kd) or tr > tc or ro > tr:
            return u.inv(tid, "bad_input")
        unr = tr - ro
        return {
            "task_id": tid,
            "status": "valid",
            "unrep": unr,
            "rep_pass": unr == 0 and kd == 0,
        }

    def fn_render_jnl_utf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lt = u.int_in(d["lin_tot"], 1, 500000)
        bj = u.int_in(d["bad_jsn"], 0, 500000)
        cc = u.int_in(d["ctl_cnt"], 0, 500000)
        ub = u.int_in(d["utf_bad"], 0, 500000)
        if None in (lt, bj, cc, ub) or bj > lt:
            return u.inv(tid, "bad_input")
        def_sum = bj + cc + ub
        return {
            "task_id": tid,
            "status": "valid",
            "def_tot": def_sum,
            "cln_ok": def_sum == 0,
        }

    def fn_render_ksv_lnt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["isvc_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
            return u.inv(tid, "bad_input")
        kv = {}
        for part in raw.strip().split(";"):
            part = part.strip()
            if "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"name", "gpu_req", "gpu_lim", "replicas", "storage_uri", "runtime"}:
            return u.inv(tid, "bad_input")
        gr = u.csv_int(kv["gpu_req"], 0, 64)
        gl = u.csv_int(kv["gpu_lim"], 0, 64)
        rc = u.csv_int(kv["replicas"], 1, 100)
        nm, rt, uri = kv["name"], kv["runtime"], kv["storage_uri"]
        if None in (gr, gl, rc) or len(nm) > 40 or len(rt) > 40 or len(uri) > 120 or " " in nm or " " in rt or " " in uri:
            return u.inv(tid, "bad_input")
        findings = []
        if gr == 0 or gl == 0:
            findings.append("gpu_zero")
        if gr != gl:
            findings.append("gpu_drift")
        if not any(uri.startswith(p) for p in ("s3://", "gs://", "pvc://", "oci://")) or ".." in uri:
            findings.append("bad_uri")
        if uri.endswith(":latest") or uri.endswith("/latest"):
            findings.append("unpinned")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "total_gpus": gl * rc,
            "findings": findings,
            "svc_ok": len(findings) == 0,
        }

    def fn_render_lnc_idx(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["frg_cnt"], 1, 100000)
        mf = u.int_in(d["max_frg"], 1, 100000)
        db = u.int_in(d["del_bps"], 0, 10000)
        md = u.int_in(d["max_del"], 1, 10000)
        if None in (fc, mf, db, md):
            return u.inv(tid, "bad_input")
        cmp_req = fc > mf or db > md
        return {
            "task_id": tid,
            "status": "valid",
            "frg_ovr": max(0, fc - mf),
            "cmp_req": cmp_req,
            "idx_ok": not cmp_req,
        }

    RENDER_FNS = {
        "sec-imatrix-calib-corpus-qa": fn_render_imx_qa,
        "sec-json-repair-diff-audit": fn_render_jsn_rep,
        "sec-jsonl-utf8-control-clean": fn_render_jnl_utf,
        "sec-kserve-inferencesvc-lint": fn_render_ksv_lnt,
        "sec-lance-duckdb-index-audit": fn_render_lnc_idx,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "ot_trc": "sec-langfuse-otel-trace-eval",
        "ltl_rt": "sec-litellm-router-yaml-lint",
        "gbn_ln": "sec-llamacpp-grammar-gbnf-lint",
        "rpc_cl": "sec-llamacpp-rpc-cluster-plan",
        "slt_cn": "sec-llamacpp-slot-concurrency",
    }

    def fn_render_ot_trc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sm = u.int_in(d["spn_ms"], 1, 10**7)
        rm = u.int_in(d["root_ms"], 1, 10**7)
        st = u.int_in(d["spn_tok"], 1, 10**8)
        rt = u.int_in(d["rpt_tok"], 1, 10**8)
        if None in (sm, rm, st, rt):
            return u.inv(tid, "bad_input")
        ovh = rm - sm
        td = rt - st
        return {
            "task_id": tid,
            "status": "valid",
            "ovh_ms": ovh,
            "tok_dif": td,
            "tie_ok": ovh >= 0 and td == 0,
        }

    def fn_render_ltl_rt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["router_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw) or not (1 <= len(raw.strip()) <= 2000):
            return u.inv(tid, "bad_input")
        recs = [p.strip() for p in raw.strip().split("|")]
        if not recs or len(recs) > 64 or any(not p for p in recs):
            return u.inv(tid, "bad_input")
        models = {}
        for rec in recs:
            kv = {}
            for part in rec.split(";"):
                part = part.strip()
                if "=" not in part:
                    return u.inv(tid, "bad_input")
                k, v = part.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"model", "rpm", "tpm", "fb"}:
                return u.inv(tid, "bad_input")
            nm, fb = kv["model"], kv["fb"]
            rpm = u.csv_int(kv["rpm"], 0, 100000)
            tpm = u.csv_int(kv["tpm"], 0, 100000000)
            if rpm is None or tpm is None or len(nm) > 32 or len(fb) > 32 or " " in nm or " " in fb or nm in models:
                return u.inv(tid, "bad_input")
            models[nm] = (rpm, tpm, fb)
        miss_lim = sorted(m for m, (r, t, _) in models.items() if r == 0 or t == 0)
        dangling = sorted(m for m, (_, _, fb) in models.items() if fb != "none" and fb not in models)
        cyc = []
        lim_steps = len(models) + 1
        for m in models:
            cur = models[m][2]
            for _ in range(lim_steps):
                if cur == "none" or cur not in models:
                    break
                if cur == m:
                    cyc.append(m)
                    break
                cur = models[cur][2]
        cyc.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "model_count": len(models),
            "missing_limits": miss_lim,
            "dangling_fb": dangling,
            "cycle_models": cyc,
            "rt_ok": (not miss_lim) and (not dangling) and (not cyc),
        }

    def fn_render_gbn_ln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["rul_tot"], 1, 1000)
        uc = u.int_in(d["und_cnt"], 0, 1000)
        cc = u.int_in(d["cyc_cnt"], 0, 1000)
        ro = u.int_in(d["root_ok"], 0, 1)
        if None in (rt, uc, cc, ro):
            return u.inv(tid, "bad_input")
        iss = uc + cc
        return {
            "task_id": tid,
            "status": "valid",
            "iss_cnt": iss,
            "gbn_ok": iss == 0 and ro == 1,
        }

    def fn_render_rpc_cl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mm = u.int_in(d["mdl_mb"], 100, 500000)
        n1 = u.int_in(d["nod1_mb"], 512, 500000)
        n2 = u.int_in(d["nod2_mb"], 512, 500000)
        om = u.int_in(d["ovh_mb"], 0, 50000)
        if None in (mm, n1, n2, om):
            return u.inv(tid, "bad_input")
        cap = n1 + n2
        req_m = mm + om
        s1_bps = u.div_he(n1 * 10000, cap)
        return {
            "task_id": tid,
            "status": "valid",
            "cap_mb": cap,
            "n1_bps": s1_bps,
            "fits": cap >= req_m,
        }

    def fn_render_slt_cn(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vm = u.int_in(d["vrm_mb"], 512, 262144)
        wm = u.int_in(d["wt_mb"], 100, 200000)
        ks = u.int_in(d["kv_slot"], 16, 32768)
        sc = u.int_in(d["slt_cnt"], 1, 128)
        if None in (vm, wm, ks, sc):
            return u.inv(tid, "bad_input")
        tot = wm + ks * sc
        rem = vm - tot
        return {
            "task_id": tid,
            "status": "valid",
            "use_mb": tot,
            "rem_mb": rem,
            "slt_ok": rem >= 0,
        }

    RENDER_FNS = {
        "sec-langfuse-otel-trace-eval": fn_render_ot_trc,
        "sec-litellm-router-yaml-lint": fn_render_ltl_rt,
        "sec-llamacpp-grammar-gbnf-lint": fn_render_gbn_ln,
        "sec-llamacpp-rpc-cluster-plan": fn_render_rpc_cl,
        "sec-llamacpp-slot-concurrency": fn_render_slt_cn,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "pwr_roi": "sec-local-ai-electricity-roi",
        "lor_cmp": "sec-lora-adapter-compat-audit",
        "mcp_cfg": "sec-mcp-server-config-audit",
        "mcp_tok": "sec-mcp-tool-token-overhead",
        "mlx_mem": "sec-mlx-lm-unified-mem-calc",
    }

    def fn_render_pwr_roi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gw = u.int_in(d["gpu_wat"], 10, 2000)
        ts = u.int_in(d["tok_sec"], 1, 10000)
        kc = u.int_in(d["kwh_cts"], 1, 200)
        cc = u.int_in(d["cap_cts"], 1, 100000)
        if None in (gw, ts, kc, cc):
            return u.inv(tid, "bad_input")
        # 1M tokens takes 1000000/ts seconds; kWh = (gw * sec) / 3600000; cost_100th_cent = gw * kc * 1000000 / (ts * 3600000)
        c_m = u.div_he(gw * kc * 100, ts * 360)
        return {
            "task_id": tid,
            "status": "valid",
            "cts_m10": c_m,
            "roi_ok": c_m <= cc,
        }

    def fn_render_lor_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bd = u.int_in(d["bas_dim"], 128, 32768)
        ld = u.int_in(d["lor_dim"], 128, 32768)
        bl = u.int_in(d["bas_lyr"], 1, 256)
        ll = u.int_in(d["lor_lyr"], 1, 256)
        if None in (bd, ld, bl, ll):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "dim_eq": bd == ld,
            "lyr_ok": ll <= bl,
            "cmp_ok": bd == ld and ll <= bl,
        }

    def fn_render_mcp_cfg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["srv_tot"], 1, 200)
        kr = u.int_in(d["key_raw"], 0, 200)
        pb = u.int_in(d["pth_bad"], 0, 200)
        to = u.int_in(d["tls_ok"], 0, 200)
        if None in (st, kr, pb, to) or to > st:
            return u.inv(tid, "bad_input")
        nt = st - to
        return {
            "task_id": tid,
            "status": "valid",
            "no_tls": nt,
            "cfg_ok": kr == 0 and pb == 0 and nt == 0,
        }

    def fn_render_mcp_tok(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["tol_cnt"], 1, 500)
        ta = u.int_in(d["tok_avg"], 10, 4096)
        cl = u.int_in(d["ctx_lim"], 1024, 262144)
        mb = u.int_in(d["max_bps"], 100, 5000)
        if None in (tc, ta, cl, mb):
            return u.inv(tid, "bad_input")
        ovh = tc * ta
        bps = u.div_he(ovh * 10000, cl)
        return {
            "task_id": tid,
            "status": "valid",
            "ovh_tok": ovh,
            "ovh_bps": bps,
            "blt_ok": bps <= mb,
        }

    def fn_render_mlx_mem(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        um = u.int_in(d["uni_mb"], 4096, 524288)
        mm = u.int_in(d["mdl_mb"], 512, 400000)
        om = u.int_in(d["os_mb"], 1024, 65536)
        kk = u.int_in(d["kv_ktok"], 1, 2048)
        if None in (um, mm, om, kk):
            return u.inv(tid, "bad_input")
        free = max(0, um - mm - om)
        max_k = free // kk
        return {
            "task_id": tid,
            "status": "valid",
            "kv_mb": free,
            "max_ktok": max_k,
            "ctx_ok": max_k >= 8,
        }

    RENDER_FNS = {
        "sec-local-ai-electricity-roi": fn_render_pwr_roi,
        "sec-lora-adapter-compat-audit": fn_render_lor_cmp,
        "sec-mcp-server-config-audit": fn_render_mcp_cfg,
        "sec-mcp-tool-token-overhead": fn_render_mcp_tok,
        "sec-mlx-lm-unified-mem-calc": fn_render_mlx_mem,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "lic_cmp": "sec-model-license-compat",
        "ner_bio": "sec-ner-bio-tag-sequence-chk",
        "ol_orp": "sec-ollama-blob-orphan-audit",
        "ol_mdl": "sec-ollama-modelfile-lint",
        "ol_shw": "sec-ollama-show-manifest-audit",
    }

    def fn_render_lic_cmp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bc = u.int_in(d["bas_com"], 0, 1)
        lc = u.int_in(d["lor_com"], 0, 1)
        dc = u.int_in(d["dat_com"], 0, 1)
        ao = u.int_in(d["att_ok"], 0, 1)
        if None in (bc, lc, dc, ao):
            return u.inv(tid, "bad_input")
        com_ok = bc == 1 and lc == 1 and dc == 1
        return {
            "task_id": tid,
            "status": "valid",
            "com_ok": com_ok,
            "rel_ok": com_ok and ao == 1,
        }

    def fn_render_ner_bio(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["seq_tot"], 1, 200000)
        bb = u.int_in(d["bio_bad"], 0, 200000)
        lb = u.int_in(d["len_bad"], 0, 200000)
        ec = u.int_in(d["emp_cnt"], 0, 200000)
        if None in (st, bb, lb, ec) or bb > st or lb > st or ec > st:
            return u.inv(tid, "bad_input")
        tot = bb + lb + ec
        return {
            "task_id": tid,
            "status": "valid",
            "bad_sum": tot,
            "bio_ok": tot == 0,
        }

    def fn_render_ol_orp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bt = u.int_in(d["blb_tot"], 1, 5000)
        rc = u.int_in(d["ref_cnt"], 0, 5000)
        om = u.int_in(d["orp_mb"], 0, 10**7)
        mo = u.int_in(d["max_orp"], 0, 10**7)
        if None in (bt, rc, om, mo) or rc > bt:
            return u.inv(tid, "bad_input")
        oc = bt - rc
        return {
            "task_id": tid,
            "status": "valid",
            "orp_cnt": oc,
            "cln_ok": oc == 0 and om <= mo,
        }

    def fn_render_ol_mdl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fc = u.int_in(d["frm_cnt"], 0, 20)
        pb = u.int_in(d["prm_bad"], 0, 100)
        to = u.int_in(d["tpl_ok"], 0, 1)
        sc = u.int_in(d["stp_cnt"], 0, 50)
        if None in (fc, pb, to, sc):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "frm_ok": fc == 1,
            "mdl_ok": fc == 1 and pb == 0 and to == 1 and sc >= 1,
        }

    def fn_render_ol_shw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vm = u.int_in(d["vrm_mb"], 0, 262144)
        cm = u.int_in(d["cpu_mb"], 0, 524288)
        do = u.int_in(d["dig_ok"], 0, 1)
        mg = u.int_in(d["min_gpu"], 0, 10000)
        if None in (vm, cm, do, mg) or vm + cm == 0:
            return u.inv(tid, "bad_input")
        tot = vm + cm
        gbps = u.div_he(vm * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_mb": tot,
            "gpu_bps": gbps,
            "shw_ok": gbps >= mg and do == 1,
        }

    RENDER_FNS = {
        "sec-model-license-compat": fn_render_lic_cmp,
        "sec-ner-bio-tag-sequence-chk": fn_render_ner_bio,
        "sec-ollama-blob-orphan-audit": fn_render_ol_orp,
        "sec-ollama-modelfile-lint": fn_render_ol_mdl,
        "sec-ollama-show-manifest-audit": fn_render_ol_shw,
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
