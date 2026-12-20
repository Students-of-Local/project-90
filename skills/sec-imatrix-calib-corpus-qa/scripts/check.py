#!/usr/bin/env python3
"""Clean-room independent verifier for sec-imatrix-calib-corpus-qa."""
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

    def fn_check_imx_qa(tid, d, u):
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
        c = u.int_in(d["dom_cnt"], 1, 500)
        t = u.int_in(d["tok_cnt"], 100, 10**8)
        b = u.int_in(d["utf_bad"], 0, 100000)
        p = u.int_in(d["dup_bps"], 0, 10000)
        if any(x is None for x in (c, t, b, p)):
            return u.inv(tid, "bad_input")
        mu = rhe(t, c)
        return {
            "task_id": tid,
            "status": "valid",
            "tok_dom": mu,
            "qa_ok": (c > 4) and (t > 49999) and not (b >= 1) and not (p > 500),
        }

    def fn_check_jsn_rep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tot_cas"], 1, 50000)
        c = u.int_in(d["trc_cnt"], 0, 50000)
        r = u.int_in(d["rep_ok"], 0, 50000)
        k = u.int_in(d["key_drp"], 0, 50000)
        if any(x is None for x in (t, c, r, k)) or c > t or r > c:
            return u.inv(tid, "bad_input")
        gap = c - r
        return {
            "task_id": tid,
            "status": "valid",
            "unrep": gap,
            "rep_pass": (gap + k) == 0,
        }

    def fn_check_jnl_utf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["lin_tot"], 1, 500000)
        j = u.int_in(d["bad_jsn"], 0, 500000)
        c = u.int_in(d["ctl_cnt"], 0, 500000)
        b = u.int_in(d["utf_bad"], 0, 500000)
        if any(x is None for x in (l, j, c, b)) or j > l:
            return u.inv(tid, "bad_input")
        tot = sum((j, c, b))
        return {
            "task_id": tid,
            "status": "valid",
            "def_tot": tot,
            "cln_ok": not (tot >= 1),
        }

    def fn_check_ksv_lnt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["isvc_spec"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in body.split(";"):
            sg = seg.strip()
            pos = sg.find("=")
            if pos <= 0:
                return u.inv(tid, "bad_input")
            fk, fv = sg[:pos].strip(), sg[pos + 1 :].strip()
            if not fk or not fv or fk in mp:
                return u.inv(tid, "bad_input")
            mp[fk] = fv
        if len(mp) != 6 or not all(k in mp for k in ("name", "gpu_req", "gpu_lim", "replicas", "storage_uri", "runtime")):
            return u.inv(tid, "bad_input")
        rq = u.csv_int(mp["gpu_req"], 0, 64)
        lm = u.csv_int(mp["gpu_lim"], 0, 64)
        rp = u.csv_int(mp["replicas"], 1, 100)
        n_s, r_s, u_s = mp["name"], mp["runtime"], mp["storage_uri"]
        if any(x is None for x in (rq, lm, rp)) or len(n_s) > 40 or len(r_s) > 40 or len(u_s) > 120 or " " in n_s or " " in r_s or " " in u_s:
            return u.inv(tid, "bad_input")
        errs = []
        if rq == 0 or lm == 0:
            errs.append("gpu_zero")
        if rq != lm:
            errs.append("gpu_drift")
        ok_pfx = u_s.startswith("s3://") or u_s.startswith("gs://") or u_s.startswith("pvc://") or u_s.startswith("oci://")
        if (not ok_pfx) or (".." in u_s):
            errs.append("bad_uri")
        if u_s.endswith(":latest") or u_s.endswith("/latest"):
            errs.append("unpinned")
        errs.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "total_gpus": rp * lm,
            "findings": errs,
            "svc_ok": len(errs) == 0,
        }

    def fn_check_lnc_idx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["frg_cnt"], 1, 100000)
        m = u.int_in(d["max_frg"], 1, 100000)
        b = u.int_in(d["del_bps"], 0, 10000)
        k = u.int_in(d["max_del"], 1, 10000)
        if any(x is None for x in (f, m, b, k)):
            return u.inv(tid, "bad_input")
        ex = f - m if f > m else 0
        need = (ex >= 1) or (b > k)
        return {
            "task_id": tid,
            "status": "valid",
            "frg_ovr": ex,
            "cmp_req": need,
            "idx_ok": not need,
        }

    CHECK_FNS = {
        "sec-imatrix-calib-corpus-qa": fn_check_imx_qa,
        "sec-json-repair-diff-audit": fn_check_jsn_rep,
        "sec-jsonl-utf8-control-clean": fn_check_jnl_utf,
        "sec-kserve-inferencesvc-lint": fn_check_ksv_lnt,
        "sec-lance-duckdb-index-audit": fn_check_lnc_idx,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "ot_trc": "sec-langfuse-otel-trace-eval",
        "ltl_rt": "sec-litellm-router-yaml-lint",
        "gbn_ln": "sec-llamacpp-grammar-gbnf-lint",
        "rpc_cl": "sec-llamacpp-rpc-cluster-plan",
        "slt_cn": "sec-llamacpp-slot-concurrency",
    }

    def fn_check_ot_trc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["spn_ms"], 1, 10**7)
        b = u.int_in(d["root_ms"], 1, 10**7)
        s = u.int_in(d["spn_tok"], 1, 10**8)
        r = u.int_in(d["rpt_tok"], 1, 10**8)
        if any(x is None for x in (a, b, s, r)):
            return u.inv(tid, "bad_input")
        gap = b - a
        df = r - s
        return {
            "task_id": tid,
            "status": "valid",
            "ovh_ms": gap,
            "tok_dif": df,
            "tie_ok": not (gap < 0) and abs(df) < 1,
        }

    def fn_check_ltl_rt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        txt = d["router_spec"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in txt):
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        chunks = body.split("|")
        if len(chunks) > 64:
            return u.inv(tid, "bad_input")
        cfg = {}
        for ch in chunks:
            c = ch.strip()
            if not c:
                return u.inv(tid, "bad_input")
            mp = {}
            for tok in c.split(";"):
                t = tok.strip()
                pos = t.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = t[:pos].strip(), t[pos + 1 :].strip()
                if not fk or not fv or fk in mp:
                    return u.inv(tid, "bad_input")
                mp[fk] = fv
            if len(mp) != 4 or not all(k in mp for k in ("model", "rpm", "tpm", "fb")):
                return u.inv(tid, "bad_input")
            md, nxt = mp["model"], mp["fb"]
            rv = u.csv_int(mp["rpm"], 0, 100000)
            tv = u.csv_int(mp["tpm"], 0, 100000000)
            if rv is None or tv is None or len(md) > 32 or len(nxt) > 32 or " " in md or " " in nxt or md in cfg:
                return u.inv(tid, "bad_input")
            cfg[md] = (rv, tv, nxt)
        no_lim = []
        bad_fb = []
        in_cyc = []
        for k in sorted(cfg):
            r0, t0, fb0 = cfg[k]
            if r0 == 0 or t0 == 0:
                no_lim.append(k)
            if fb0 != "none" and fb0 not in cfg:
                bad_fb.append(k)
            seen = set()
            node = fb0
            while node != "none" and node in cfg:
                if node == k:
                    in_cyc.append(k)
                    break
                if node in seen:
                    break
                seen.add(node)
                node = cfg[node][2]
        return {
            "task_id": tid,
            "status": "valid",
            "model_count": len(cfg),
            "missing_limits": no_lim,
            "dangling_fb": bad_fb,
            "cycle_models": in_cyc,
            "rt_ok": (len(no_lim) == 0) and (len(bad_fb) == 0) and (len(in_cyc) == 0),
        }

    def fn_check_gbn_ln(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["rul_tot"], 1, 1000)
        p = u.int_in(d["und_cnt"], 0, 1000)
        c = u.int_in(d["cyc_cnt"], 0, 1000)
        r = u.int_in(d["root_ok"], 0, 1)
        if any(x is None for x in (t, p, c, r)):
            return u.inv(tid, "bad_input")
        bad = p + c
        return {
            "task_id": tid,
            "status": "valid",
            "iss_cnt": bad,
            "gbn_ok": not (bad >= 1) and (r > 0),
        }

    def fn_check_rpc_cl(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["mdl_mb"], 100, 500000)
        a = u.int_in(d["nod1_mb"], 512, 500000)
        b = u.int_in(d["nod2_mb"], 512, 500000)
        o = u.int_in(d["ovh_mb"], 0, 50000)
        if any(x is None for x in (m, a, b, o)):
            return u.inv(tid, "bad_input")
        tot = a + b
        need = m + o
        sh = rhe(a * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "cap_mb": tot,
            "n1_bps": sh,
            "fits": not (tot < need),
        }

    def fn_check_slt_cn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vrm_mb"], 512, 262144)
        w = u.int_in(d["wt_mb"], 100, 200000)
        k = u.int_in(d["kv_slot"], 16, 32768)
        s = u.int_in(d["slt_cnt"], 1, 128)
        if any(x is None for x in (v, w, k, s)):
            return u.inv(tid, "bad_input")
        need = w + (s * k)
        head = v - need
        return {
            "task_id": tid,
            "status": "valid",
            "use_mb": need,
            "rem_mb": head,
            "slt_ok": not (head < 0),
        }

    CHECK_FNS = {
        "sec-langfuse-otel-trace-eval": fn_check_ot_trc,
        "sec-litellm-router-yaml-lint": fn_check_ltl_rt,
        "sec-llamacpp-grammar-gbnf-lint": fn_check_gbn_ln,
        "sec-llamacpp-rpc-cluster-plan": fn_check_rpc_cl,
        "sec-llamacpp-slot-concurrency": fn_check_slt_cn,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "pwr_roi": "sec-local-ai-electricity-roi",
        "lor_cmp": "sec-lora-adapter-compat-audit",
        "mcp_cfg": "sec-mcp-server-config-audit",
        "mcp_tok": "sec-mcp-tool-token-overhead",
        "mlx_mem": "sec-mlx-lm-unified-mem-calc",
    }

    def fn_check_pwr_roi(tid, d, u):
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
        w = u.int_in(d["gpu_wat"], 10, 2000)
        t = u.int_in(d["tok_sec"], 1, 10000)
        k = u.int_in(d["kwh_cts"], 1, 200)
        c = u.int_in(d["cap_cts"], 1, 100000)
        if any(x is None for x in (w, t, k, c)):
            return u.inv(tid, "bad_input")
        val = rhe(w * k * 100, 360 * t)
        return {
            "task_id": tid,
            "status": "valid",
            "cts_m10": val,
            "roi_ok": not (val > c),
        }

    def fn_check_lor_cmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["bas_dim"], 128, 32768)
        b = u.int_in(d["lor_dim"], 128, 32768)
        l = u.int_in(d["bas_lyr"], 1, 256)
        r = u.int_in(d["lor_lyr"], 1, 256)
        if any(x is None for x in (a, b, l, r)):
            return u.inv(tid, "bad_input")
        eq = abs(a - b) < 1
        le = not (r > l)
        return {
            "task_id": tid,
            "status": "valid",
            "dim_eq": eq,
            "lyr_ok": le,
            "cmp_ok": eq and le,
        }

    def fn_check_mcp_cfg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["srv_tot"], 1, 200)
        k = u.int_in(d["key_raw"], 0, 200)
        p = u.int_in(d["pth_bad"], 0, 200)
        t = u.int_in(d["tls_ok"], 0, 200)
        if any(x is None for x in (s, k, p, t)) or t > s:
            return u.inv(tid, "bad_input")
        gap = s - t
        return {
            "task_id": tid,
            "status": "valid",
            "no_tls": gap,
            "cfg_ok": (k + p + gap) == 0,
        }

    def fn_check_mcp_tok(tid, d, u):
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
        t = u.int_in(d["tol_cnt"], 1, 500)
        a = u.int_in(d["tok_avg"], 10, 4096)
        l = u.int_in(d["ctx_lim"], 1024, 262144)
        m = u.int_in(d["max_bps"], 100, 5000)
        if any(x is None for x in (t, a, l, m)):
            return u.inv(tid, "bad_input")
        tot = a * t
        pct = rhe(tot * 10000, l)
        return {
            "task_id": tid,
            "status": "valid",
            "ovh_tok": tot,
            "ovh_bps": pct,
            "blt_ok": not (pct > m),
        }

    def fn_check_mlx_mem(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["uni_mb"], 4096, 524288)
        w = u.int_in(d["mdl_mb"], 512, 400000)
        o = u.int_in(d["os_mb"], 1024, 65536)
        k = u.int_in(d["kv_ktok"], 1, 2048)
        if any(x is None for x in (m, w, o, k)):
            return u.inv(tid, "bad_input")
        rem = m - (w + o)
        avl = rem if rem > 0 else 0
        kt, _ = divmod(avl, k)
        return {
            "task_id": tid,
            "status": "valid",
            "kv_mb": avl,
            "max_ktok": kt,
            "ctx_ok": kt > 7,
        }

    CHECK_FNS = {
        "sec-local-ai-electricity-roi": fn_check_pwr_roi,
        "sec-lora-adapter-compat-audit": fn_check_lor_cmp,
        "sec-mcp-server-config-audit": fn_check_mcp_cfg,
        "sec-mcp-tool-token-overhead": fn_check_mcp_tok,
        "sec-mlx-lm-unified-mem-calc": fn_check_mlx_mem,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "lic_cmp": "sec-model-license-compat",
        "ner_bio": "sec-ner-bio-tag-sequence-chk",
        "ol_orp": "sec-ollama-blob-orphan-audit",
        "ol_mdl": "sec-ollama-modelfile-lint",
        "ol_shw": "sec-ollama-show-manifest-audit",
    }

    def fn_check_lic_cmp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["bas_com"], 0, 1)
        l = u.int_in(d["lor_com"], 0, 1)
        k = u.int_in(d["dat_com"], 0, 1)
        a = u.int_in(d["att_ok"], 0, 1)
        if any(x is None for x in (b, l, k, a)):
            return u.inv(tid, "bad_input")
        biz = (b + l + k) == 3
        return {
            "task_id": tid,
            "status": "valid",
            "com_ok": biz,
            "rel_ok": biz and (a > 0),
        }

    def fn_check_ner_bio(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["seq_tot"], 1, 200000)
        b = u.int_in(d["bio_bad"], 0, 200000)
        l = u.int_in(d["len_bad"], 0, 200000)
        e = u.int_in(d["emp_cnt"], 0, 200000)
        if any(x is None for x in (s, b, l, e)) or b > s or l > s or e > s:
            return u.inv(tid, "bad_input")
        iss = sum((b, l, e))
        return {
            "task_id": tid,
            "status": "valid",
            "bad_sum": iss,
            "bio_ok": not (iss >= 1),
        }

    def fn_check_ol_orp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["blb_tot"], 1, 5000)
        r = u.int_in(d["ref_cnt"], 0, 5000)
        o = u.int_in(d["orp_mb"], 0, 10**7)
        m = u.int_in(d["max_orp"], 0, 10**7)
        if any(x is None for x in (t, r, o, m)) or r > t:
            return u.inv(tid, "bad_input")
        un = t - r
        return {
            "task_id": tid,
            "status": "valid",
            "orp_cnt": un,
            "cln_ok": not (un >= 1) and not (o > m),
        }

    def fn_check_ol_mdl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["frm_cnt"], 0, 20)
        p = u.int_in(d["prm_bad"], 0, 100)
        t = u.int_in(d["tpl_ok"], 0, 1)
        s = u.int_in(d["stp_cnt"], 0, 50)
        if any(x is None for x in (f, p, t, s)):
            return u.inv(tid, "bad_input")
        one = (f - 1) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "frm_ok": one,
            "mdl_ok": one and not (p >= 1) and (t > 0) and (s > 0),
        }

    def fn_check_ol_shw(tid, d, u):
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
        v = u.int_in(d["vrm_mb"], 0, 262144)
        c = u.int_in(d["cpu_mb"], 0, 524288)
        g = u.int_in(d["dig_ok"], 0, 1)
        m = u.int_in(d["min_gpu"], 0, 10000)
        if any(x is None for x in (v, c, g, m)) or (v + c) < 1:
            return u.inv(tid, "bad_input")
        mem = v + c
        pct = rhe(v * 10000, mem)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_mb": mem,
            "gpu_bps": pct,
            "shw_ok": not (pct < m) and (g > 0),
        }

    CHECK_FNS = {
        "sec-model-license-compat": fn_check_lic_cmp,
        "sec-ner-bio-tag-sequence-chk": fn_check_ner_bio,
        "sec-ollama-blob-orphan-audit": fn_check_ol_orp,
        "sec-ollama-modelfile-lint": fn_check_ol_mdl,
        "sec-ollama-show-manifest-audit": fn_check_ol_shw,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "GGUF imatrix calibration text corpus to diversity & UTF-8 QA": "sec-imatrix-calib-corpus-qa",
  "Truncated/malformed LLM JSON output to strict repair triage": "sec-json-repair-diff-audit",
  "Raw dataset JSONL file to malformed-line & control-char audit": "sec-jsonl-utf8-control-clean",
  "KServe InferenceService YAML to GPU limits & storageUri lint": "sec-kserve-inferencesvc-lint",
  "Local LanceDB/DuckDB table stats JSON to compaction trigger": "sec-lance-duckdb-index-audit",
  "LLM observability trace span JSONL to latency & token tie-out": "sec-langfuse-otel-trace-eval",
  "LiteLLM proxy config.yaml to fallback cycle & rate-limit lint": "sec-litellm-router-yaml-lint",
  "llama.cpp GBNF grammar file to undefined rule & cycle lint": "sec-llamacpp-grammar-gbnf-lint",
  "LAN RPC worker RAM/VRAM/NIC table + large GGUF to node split": "sec-llamacpp-rpc-cluster-plan",
  "llama-server VRAM budget + slot count to -c & -ctk/-ctv plan": "sec-llamacpp-slot-concurrency",
  "GPU Watts, tok/s & utility $/kWh to cost per 1M local tokens": "sec-local-ai-electricity-roi",
  "LoRA adapter_config.json + base config.json to compat audit": "sec-lora-adapter-compat-audit",
  "MCP client config (.mcp.json/claude_desktop) to key & path audit": "sec-mcp-server-config-audit",
  "MCP tool schemas JSON to prompt token overhead & bloat audit": "sec-mcp-tool-token-overhead",
  "Apple Silicon Unified Memory + MLX quant model to max-ctx plan": "sec-mlx-lm-unified-mem-calc",
  "Base model, LoRA & dataset SPDX/terms table to compat check": "sec-model-license-compat",
  "NER CoNLL / JSONL dataset to BIO transition & length audit": "sec-ner-bio-tag-sequence-chk",
  "Ollama manifests vs blobs directory tree to orphan blob report": "sec-ollama-blob-orphan-audit",
  "Ollama Modelfile to FROM, PARAMETER & TEMPLATE directive lint": "sec-ollama-modelfile-lint",
  "Ollama ps & show JSON output to VRAM split & digest audit": "sec-ollama-show-manifest-audit"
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
