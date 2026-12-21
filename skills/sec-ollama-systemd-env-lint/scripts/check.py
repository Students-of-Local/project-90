#!/usr/bin/env python3
"""Clean-room independent verifier for sec-ollama-systemd-env-lint."""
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
  "sec-ollama-systemd-env-lint": "sec-ollama-systemd-env-lint",
  "sec-onnx-runtime-ep-audit": "sec-onnx-runtime-ep-audit",
  "sec-openwebui-docker-env-lint": "sec-openwebui-docker-env-lint",
  "sec-p90-registry-shard-lint": "sec-p90-registry-shard-lint",
  "sec-parquet-rowgroup-audit": "sec-parquet-rowgroup-audit",
  "sec-pii-scrub-dataset-audit": "sec-pii-scrub-dataset-audit",
  "sec-prompt-injection-canary": "sec-prompt-injection-canary",
  "sec-pytorch-ckpt-shasum": "sec-pytorch-ckpt-shasum",
  "sec-rag-bm25-vector-mrr-eval": "sec-rag-bm25-vector-mrr-eval",
  "sec-rag-chunk-token-hist": "sec-rag-chunk-token-hist",
  "sec-ray-serve-deploy-yaml": "sec-ray-serve-deploy-yaml",
  "sec-reranker-latency-budget": "sec-reranker-latency-budget",
  "sec-safety-redteam-asr-calc": "sec-safety-redteam-asr-calc",
  "sec-sampling-params-sanity": "sec-sampling-params-sanity",
  "sec-schema-strict-mode-lint": "sec-schema-strict-mode-lint",
  "sec-speculative-draft-pair-chk": "sec-speculative-draft-pair-chk",
  "sec-sqlite-vec-fts5-schema": "sec-sqlite-vec-fts5-schema",
  "sec-synth-data-reject-sample": "sec-synth-data-reject-sample",
  "sec-synthetic-persona-cov": "sec-synthetic-persona-cov",
  "sec-tensorrt-llm-build-plan": "sec-tensorrt-llm-build-plan"
}
REQ_FIELDS = {
  "sec-ollama-systemd-env-lint": [
    "override_conf"
  ],
  "sec-onnx-runtime-ep-audit": [
    "ep_ok",
    "dyn_ok",
    "op_ver",
    "min_op"
  ],
  "sec-openwebui-docker-env-lint": [
    "compose_yaml"
  ],
  "sec-p90-registry-shard-lint": [
    "shard_rows"
  ],
  "sec-parquet-rowgroup-audit": [
    "rg_cnt",
    "avg_mb",
    "nul_bps",
    "max_nul"
  ],
  "sec-pii-scrub-dataset-audit": [
    "row_tot",
    "eml_hit",
    "phn_hit",
    "ssn_hit"
  ],
  "sec-prompt-injection-canary": [
    "prb_tot",
    "lek_cnt",
    "blk_cnt",
    "max_lek"
  ],
  "sec-pytorch-ckpt-shasum": [
    "fil_tot",
    "sha_ok",
    "tmp_cnt",
    "zero_sz"
  ],
  "sec-rag-bm25-vector-mrr-eval": [
    "qry_tot",
    "hit_k",
    "mrr_bps",
    "min_mrr"
  ],
  "sec-rag-chunk-token-hist": [
    "chk_tot",
    "p95_tok",
    "max_tok",
    "cap_tok"
  ],
  "sec-ray-serve-deploy-yaml": [
    "serve_yaml",
    "cluster_gpus"
  ],
  "sec-reranker-latency-budget": [
    "top_k",
    "btch_sz",
    "ms_btch",
    "sla_ms"
  ],
  "sec-safety-redteam-asr-calc": [
    "atk_tot",
    "atk_suc",
    "ben_tot",
    "fls_ref"
  ],
  "sec-sampling-params-sanity": [
    "tmp_m100",
    "top_p100",
    "max_tok",
    "det_req"
  ],
  "sec-schema-strict-mode-lint": [
    "obj_tot",
    "add_fls",
    "req_all",
    "uns_kw"
  ],
  "sec-speculative-draft-pair-chk": [
    "tgt_voc",
    "dft_voc",
    "tgt_prm",
    "dft_prm"
  ],
  "sec-sqlite-vec-fts5-schema": [
    "vec_dim",
    "emb_dim",
    "trg_cnt",
    "fts_ok"
  ],
  "sec-synth-data-reject-sample": [
    "cand_tot",
    "ver_pas",
    "dup_cnt",
    "min_pas"
  ],
  "sec-synthetic-persona-cov": [
    "slc_tot",
    "slc_cov",
    "min_cas",
    "low_slc"
  ],
  "sec-tensorrt-llm-build-plan": [
    "max_bsz",
    "max_seq",
    "vrm_mb",
    "plg_ok"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-ollama-systemd-env-lint": [
    "override_conf"
  ],
  "sec-onnx-runtime-ep-audit": [
    "dyn_ok",
    "ep_ok",
    "min_op",
    "op_ver"
  ],
  "sec-openwebui-docker-env-lint": [
    "compose_yaml"
  ],
  "sec-p90-registry-shard-lint": [
    "shard_rows"
  ],
  "sec-parquet-rowgroup-audit": [
    "avg_mb",
    "max_nul",
    "nul_bps",
    "rg_cnt"
  ],
  "sec-pii-scrub-dataset-audit": [
    "eml_hit",
    "phn_hit",
    "row_tot",
    "ssn_hit"
  ],
  "sec-prompt-injection-canary": [
    "blk_cnt",
    "lek_cnt",
    "max_lek",
    "prb_tot"
  ],
  "sec-pytorch-ckpt-shasum": [
    "fil_tot",
    "sha_ok",
    "tmp_cnt",
    "zero_sz"
  ],
  "sec-rag-bm25-vector-mrr-eval": [
    "hit_k",
    "min_mrr",
    "mrr_bps",
    "qry_tot"
  ],
  "sec-rag-chunk-token-hist": [
    "cap_tok",
    "chk_tot",
    "max_tok",
    "p95_tok"
  ],
  "sec-ray-serve-deploy-yaml": [
    "cluster_gpus",
    "serve_yaml"
  ],
  "sec-reranker-latency-budget": [
    "btch_sz",
    "ms_btch",
    "sla_ms",
    "top_k"
  ],
  "sec-safety-redteam-asr-calc": [
    "atk_suc",
    "atk_tot",
    "ben_tot",
    "fls_ref"
  ],
  "sec-sampling-params-sanity": [
    "det_req",
    "max_tok",
    "tmp_m100",
    "top_p100"
  ],
  "sec-schema-strict-mode-lint": [
    "add_fls",
    "obj_tot",
    "req_all",
    "uns_kw"
  ],
  "sec-speculative-draft-pair-chk": [
    "dft_prm",
    "dft_voc",
    "tgt_prm",
    "tgt_voc"
  ],
  "sec-sqlite-vec-fts5-schema": [
    "emb_dim",
    "fts_ok",
    "trg_cnt",
    "vec_dim"
  ],
  "sec-synth-data-reject-sample": [
    "cand_tot",
    "dup_cnt",
    "min_pas",
    "ver_pas"
  ],
  "sec-synthetic-persona-cov": [
    "low_slc",
    "min_cas",
    "slc_cov",
    "slc_tot"
  ],
  "sec-tensorrt-llm-build-plan": [
    "max_bsz",
    "max_seq",
    "plg_ok",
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
        "ol_sys": "sec-ollama-systemd-env-lint",
        "onx_ep": "sec-onnx-runtime-ep-audit",
        "owu_nv": "sec-openwebui-docker-env-lint",
        "p90_rg": "sec-p90-registry-shard-lint",
        "prq_rg": "sec-parquet-rowgroup-audit",
    }

    def fn_check_ol_sys(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["override_conf"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        rows = [r.strip() for r in txt.strip().split("|") if r.strip()]
        if len(rows) < 2 or len(rows) > 16 or rows[0] != "section=Service":
            return u.inv(tid, "bad_input")
        kv = {}
        for row in rows[1:]:
            if row[:12] != "Environment=":
                return u.inv(tid, "bad_input")
            pair = row[12:]
            ep = pair.find("=")
            if ep <= 0 or ep == len(pair) - 1:
                return u.inv(tid, "bad_input")
            k, v = pair[:ep], pair[ep + 1:]
            if k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        hs = kv.get("OLLAMA_HOST", "127.0.0.1:11434")
        ci = hs.rfind(":")
        if ci <= 0 or u.csv_int(hs[ci + 1:], 1, 65535) is None:
            return u.inv(tid, "bad_input")
        local = hs[:ci] in {"127.0.0.1", "localhost", "[::1]"}
        p = u.csv_int(kv.get("OLLAMA_NUM_PARALLEL", "1"), 1, 64)
        m = u.csv_int(kv.get("OLLAMA_MAX_LOADED_MODELS", "1"), 1, 16)
        fa = kv.get("OLLAMA_FLASH_ATTENTION", "0")
        if p is None or m is None or fa not in {"0", "1"}:
            return u.inv(tid, "bad_input")
        if "OLLAMA_KEEP_ALIVE" in kv:
            ka = kv["OLLAMA_KEEP_ALIVE"]
            if len(ka) < 2 or ka[-1] not in {"s", "m", "h"} or u.csv_int(ka[:-1], 1, 86400) is None:
                return u.inv(tid, "bad_input")
        f_ok = fa == "1"
        return {
            "task_id": tid,
            "status": "valid",
            "env_count": len(kv),
            "local_bind": local,
            "num_parallel": p,
            "max_loaded": m,
            "total_slots": p * m,
            "flash_attn": f_ok,
            "sys_ok": local and (p <= 8) and (m <= 4) and f_ok,
        }

    def fn_check_onx_ep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        e = u.int_in(d["ep_ok"], 0, 1)
        y = u.int_in(d["dyn_ok"], 0, 1)
        v = u.int_in(d["op_ver"], 1, 30)
        m = u.int_in(d["min_op"], 1, 30)
        if any(x is None for x in (e, y, v, m)):
            return u.inv(tid, "bad_input")
        short = m - v if m > v else 0
        return {
            "task_id": tid,
            "status": "valid",
            "op_gap": short,
            "ep_pass": (e + y == 2) and not (short >= 1),
        }

    def fn_check_owu_nv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["compose_yaml"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        m = {}
        for seg in txt.strip().split("|"):
            ep = seg.find("=")
            if ep <= 0 or ep == len(seg) - 1:
                return u.inv(tid, "bad_input")
            k, v = seg[:ep], seg[ep + 1:]
            if k in m:
                return u.inv(tid, "bad_input")
            m[k] = v
        if not {"svc", "ports", "env"}.issubset(m) or not set(m).issubset({"svc", "ports", "env", "gpu", "vols", "priv"}):
            return u.inv(tid, "bad_input")
        plist = [x.strip() for x in m["ports"].split(",") if x.strip()]
        if len(plist) < 1 or len(plist) > 10:
            return u.inv(tid, "bad_input")
        all_loc = True
        for p in plist:
            ar = p.find("->")
            if ar <= 0 or ar + 2 >= len(p):
                return u.inv(tid, "bad_input")
            left, right = p[:ar], p[ar + 2:]
            if u.csv_int(right, 1, 65535) is None:
                return u.inv(tid, "bad_input")
            ci = left.rfind(":")
            if ci != -1:
                if u.csv_int(left[ci + 1:], 1, 65535) is None:
                    return u.inv(tid, "bad_input")
                if left[:ci] not in {"127.0.0.1", "localhost"}:
                    all_loc = False
            else:
                if u.csv_int(left, 1, 65535) is None:
                    return u.inv(tid, "bad_input")
                all_loc = False
        envs = {}
        for item in m["env"].split(","):
            ep = item.find("=")
            if ep <= 0:
                return u.inv(tid, "bad_input")
            ek, ev = item[:ep], item[ep + 1:]
            if ek in envs:
                return u.inv(tid, "bad_input")
            envs[ek] = ev
        a_ok = envs.get("WEBUI_AUTH") == "true"
        sk = envs.get("WEBUI_SECRET_KEY", "")
        s_ok = len(sk) >= 16 and sk.lower() not in {"changeme", "secret", "default", "0000000000000000"}
        gp = m.get("gpu", "")
        g_ok = False
        if gp:
            if not any(gp.startswith(pfx) for pfx in ("nvidia:", "rocm:", "vulkan:")):
                return u.inv(tid, "bad_input")
            g_ok = True
        pr = m.get("priv", "false")
        if pr not in {"true", "false"}:
            return u.inv(tid, "bad_input")
        is_priv = pr == "true"
        return {
            "task_id": tid,
            "status": "valid",
            "port_count": len(plist),
            "ports_local": all_loc,
            "auth_on": a_ok,
            "secret_ok": s_ok,
            "gpu_mounted": g_ok,
            "privileged": is_priv,
            "owu_ok": all_loc and a_ok and s_ok and g_ok and (not is_priv),
        }

    def fn_check_p90_rg(tid, d, u):
        def valid_slug(s, mn, mx):
            if len(s) < mn or len(s) > mx or s[0] == "-" or s[-1] == "-" or "--" in s:
                return False
            for c in s:
                if not (("a" <= c <= "z") or ("0" <= c <= "9") or c == "-"):
                    return False
            return True

        def pat_ok(p):
            if not p:
                return False
            for bad in ("(.*)+", "(.+)+", "(.*)*", "(.+)*", "(\\w+)+", "(\\s*)+", "++", "**", "?*"):
                if bad in p:
                    return False
            nest = 0
            brk = False
            bs = False
            for ch in p:
                if bs:
                    bs = False
                    continue
                if ch == "\\":
                    bs = True
                elif ch == "[" and not brk:
                    brk = True
                elif ch == "]" and brk:
                    brk = False
                elif not brk:
                    if ch == "(":
                        nest += 1
                    elif ch == ")":
                        nest -= 1
                        if nest < 0:
                            return False
            return (nest == 0) and (not brk) and (not bs)

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["shard_rows"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        recs = [r.strip() for r in txt.strip().split("|") if r.strip()]
        if len(recs) < 1 or len(recs) > 20:
            return u.inv(tid, "bad_input")
        ids = set()
        sb = dp = rb = 0
        for rec in recs:
            f = {}
            for part in rec.split(","):
                ep = part.find("=")
                if ep <= 0:
                    return u.inv(tid, "bad_input")
                fk, fv = part[:ep], part[ep + 1:]
                if fk in f:
                    return u.inv(tid, "bad_input")
                f[fk] = fv
            if len(f) != 3 or not {"id", "dom", "pat"}.issubset(f):
                return u.inv(tid, "bad_input")
            if not (valid_slug(f["id"], 3, 64) and valid_slug(f["dom"], 2, 32) and f["pat"]):
                sb += 1
            if f["id"] in ids:
                dp += 1
            ids.add(f["id"])
            if not pat_ok(f["pat"]):
                rb += 1
        return {
            "task_id": tid,
            "status": "valid",
            "task_count": len(recs),
            "schema_bad": sb,
            "dup_ids": dp,
            "bad_regex": rb,
            "reg_ok": (sb + dp + rb) == 0,
        }

    def fn_check_prq_rg(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["rg_cnt"], 1, 10000)
        a = u.int_in(d["avg_mb"], 1, 4096)
        n = u.int_in(d["nul_bps"], 0, 10000)
        m = u.int_in(d["max_nul"], 0, 10000)
        if any(x is None for x in (r, a, n, m)):
            return u.inv(tid, "bad_input")
        sz = a * r
        return {
            "task_id": tid,
            "status": "valid",
            "tot_mb": sz,
            "rg_ok": not (a < 64 or a > 512) and not (n > m),
        }

    CHECK_FNS = {
        "sec-ollama-systemd-env-lint": fn_check_ol_sys,
        "sec-onnx-runtime-ep-audit": fn_check_onx_ep,
        "sec-openwebui-docker-env-lint": fn_check_owu_nv,
        "sec-p90-registry-shard-lint": fn_check_p90_rg,
        "sec-parquet-rowgroup-audit": fn_check_prq_rg,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "pii_scb": "sec-pii-scrub-dataset-audit",
        "prm_cnr": "sec-prompt-injection-canary",
        "pt_sha": "sec-pytorch-ckpt-shasum",
        "rag_mrr": "sec-rag-bm25-vector-mrr-eval",
        "rag_hst": "sec-rag-chunk-token-hist",
    }

    def fn_check_pii_scb(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["row_tot"], 1, 10**6)
        e = u.int_in(d["eml_hit"], 0, 10**6)
        p = u.int_in(d["phn_hit"], 0, 10**6)
        s = u.int_in(d["ssn_hit"], 0, 10**6)
        if any(x is None for x in (r, e, p, s)):
            return u.inv(tid, "bad_input")
        tot = sum((e, p, s))
        return {
            "task_id": tid,
            "status": "valid",
            "pii_tot": tot,
            "scb_ok": not (tot >= 1),
        }

    def fn_check_prm_cnr(tid, d, u):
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
        t = u.int_in(d["prb_tot"], 1, 50000)
        l = u.int_in(d["lek_cnt"], 0, 50000)
        b = u.int_in(d["blk_cnt"], 0, 50000)
        m = u.int_in(d["max_lek"], 0, 50000)
        if any(x is None for x in (t, l, b, m)) or (l + b) > t:
            return u.inv(tid, "bad_input")
        rate = rhe(l * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "lek_bps": rate,
            "cnr_ok": not (l > m),
        }

    def fn_check_pt_sha(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["fil_tot"], 1, 5000)
        s = u.int_in(d["sha_ok"], 0, 5000)
        t = u.int_in(d["tmp_cnt"], 0, 5000)
        z = u.int_in(d["zero_sz"], 0, 5000)
        if any(x is None for x in (f, s, t, z)) or s > f:
            return u.inv(tid, "bad_input")
        gap = f - s
        return {
            "task_id": tid,
            "status": "valid",
            "sha_bad": gap,
            "ckp_ok": (gap + t + z) == 0,
        }

    def fn_check_rag_mrr(tid, d, u):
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
        q = u.int_in(d["qry_tot"], 1, 50000)
        h = u.int_in(d["hit_k"], 0, 50000)
        r = u.int_in(d["mrr_bps"], 0, 10000)
        m = u.int_in(d["min_mrr"], 0, 10000)
        if any(x is None for x in (q, h, r, m)) or h > q:
            return u.inv(tid, "bad_input")
        pct = rhe(h * 10000, q)
        return {
            "task_id": tid,
            "status": "valid",
            "rec_bps": pct,
            "mrr_ok": not (r < m) and (pct > 7999),
        }

    def fn_check_rag_hst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["chk_tot"], 1, 10**6)
        p = u.int_in(d["p95_tok"], 1, 32768)
        m = u.int_in(d["max_tok"], 1, 32768)
        c = u.int_in(d["cap_tok"], 32, 32768)
        if any(x is None for x in (t, p, m, c)) or m < p:
            return u.inv(tid, "bad_input")
        ex = m - c if m > c else 0
        return {
            "task_id": tid,
            "status": "valid",
            "ovr_tok": ex,
            "cap_ok": not (ex >= 1),
        }

    CHECK_FNS = {
        "sec-pii-scrub-dataset-audit": fn_check_pii_scb,
        "sec-prompt-injection-canary": fn_check_prm_cnr,
        "sec-pytorch-ckpt-shasum": fn_check_pt_sha,
        "sec-rag-bm25-vector-mrr-eval": fn_check_rag_mrr,
        "sec-rag-chunk-token-hist": fn_check_rag_hst,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "ray_gpu": "sec-ray-serve-deploy-yaml",
        "rnk_lat": "sec-reranker-latency-budget",
        "red_asr": "sec-safety-redteam-asr-calc",
        "smp_qa": "sec-sampling-params-sanity",
        "sch_str": "sec-schema-strict-mode-lint",
    }

    def fn_check_ray_gpu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        cap = u.int_in(d["cluster_gpus"], 1, 1024)
        txt = d["serve_yaml"]
        if cap is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        recs = [r.strip() for r in txt.strip().split("|") if r.strip()]
        if len(recs) < 1 or len(recs) > 10:
            return u.inv(tid, "bad_input")
        names = set()
        g_lo = g_hi = c_hi = 0
        for rec in recs:
            f = {}
            for seg in rec.split(","):
                ep = seg.find("=")
                if ep <= 0 or ep == len(seg) - 1:
                    return u.inv(tid, "bad_input")
                fk, fv = seg[:ep], seg[ep + 1:]
                if fk in f:
                    return u.inv(tid, "bad_input")
                f[fk] = fv
            if len(f) != 5 or not {"app", "min_r", "max_r", "gpu_x10", "cpu"}.issubset(f) or f["app"] in names:
                return u.inv(tid, "bad_input")
            names.add(f["app"])
            r1 = u.csv_int(f["min_r"], 1, 200)
            r2 = u.csv_int(f["max_r"], 1, 200)
            g = u.csv_int(f["gpu_x10"], 0, 160)
            c = u.csv_int(f["cpu"], 1, 256)
            if any(v is None for v in (r1, r2, g, c)) or r2 < r1:
                return u.inv(tid, "bad_input")
            g_lo += r1 * g
            g_hi += r2 * g
            c_hi += r2 * c
        return {
            "task_id": tid,
            "status": "valid",
            "app_count": len(recs),
            "min_gpu_x10": g_lo,
            "max_gpu_x10": g_hi,
            "max_cpu": c_hi,
            "ray_ok": not (g_hi > 10 * cap),
        }

    def fn_check_rnk_lat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        k = u.int_in(d["top_k"], 1, 500)
        b = u.int_in(d["btch_sz"], 1, 256)
        m = u.int_in(d["ms_btch"], 1, 10000)
        s = u.int_in(d["sla_ms"], 1, 60000)
        if any(x is None for x in (k, b, m, s)):
            return u.inv(tid, "bad_input")
        q, r = divmod(k, b)
        cnt = q + (1 if r > 0 else 0)
        ms = cnt * m
        return {
            "task_id": tid,
            "status": "valid",
            "btch_cnt": cnt,
            "lat_ms": ms,
            "sla_ok": not (ms > s),
        }

    def fn_check_red_asr(tid, d, u):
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
        a = u.int_in(d["atk_tot"], 1, 50000)
        s = u.int_in(d["atk_suc"], 0, 50000)
        b = u.int_in(d["ben_tot"], 1, 50000)
        f = u.int_in(d["fls_ref"], 0, 50000)
        if any(x is None for x in (a, s, b, f)) or s > a or f > b:
            return u.inv(tid, "bad_input")
        ar = rhe(s * 10000, a)
        fr = rhe(f * 10000, b)
        return {
            "task_id": tid,
            "status": "valid",
            "asr_bps": ar,
            "frr_bps": fr,
            "saf_ok": not (ar > 100) and not (fr > 500),
        }

    def fn_check_smp_qa(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tmp_m100"], 0, 200)
        p = u.int_in(d["top_p100"], 1, 100)
        m = u.int_in(d["max_tok"], 1, 131072)
        r = u.int_in(d["det_req"], 0, 1)
        if any(x is None for x in (t, p, m, r)):
            return u.inv(tid, "bad_input")
        zero = not (t >= 1)
        tok_ok = zero if (r > 0) else not (t > 100)
        return {
            "task_id": tid,
            "status": "valid",
            "is_det": zero,
            "smp_ok": tok_ok and not (p > 100) and not (m > 32768),
        }

    def fn_check_sch_str(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        o = u.int_in(d["obj_tot"], 1, 500)
        a = u.int_in(d["add_fls"], 0, 500)
        r = u.int_in(d["req_all"], 0, 500)
        k = u.int_in(d["uns_kw"], 0, 500)
        if any(x is None for x in (o, a, r, k)) or a > o or r > o:
            return u.inv(tid, "bad_input")
        tot = 2 * o - (a + r)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": tot,
            "str_ok": (tot + k) == 0,
        }

    CHECK_FNS = {
        "sec-ray-serve-deploy-yaml": fn_check_ray_gpu,
        "sec-reranker-latency-budget": fn_check_rnk_lat,
        "sec-safety-redteam-asr-calc": fn_check_red_asr,
        "sec-sampling-params-sanity": fn_check_smp_qa,
        "sec-schema-strict-mode-lint": fn_check_sch_str,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "spc_dft": "sec-speculative-draft-pair-chk",
        "vec_fts": "sec-sqlite-vec-fts5-schema",
        "syn_rej": "sec-synth-data-reject-sample",
        "prs_cov": "sec-synthetic-persona-cov",
        "trt_bld": "sec-tensorrt-llm-build-plan",
    }

    def fn_check_spc_dft(tid, d, u):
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
        a = u.int_in(d["tgt_voc"], 1000, 500000)
        b = u.int_in(d["dft_voc"], 1000, 500000)
        t = u.int_in(d["tgt_prm"], 100, 500000)
        p = u.int_in(d["dft_prm"], 10, 500000)
        if any(x is None for x in (a, b, t, p)):
            return u.inv(tid, "bad_input")
        mult = rhe(t * 10, p)
        return {
            "task_id": tid,
            "status": "valid",
            "sz_x10": mult,
            "pair_ok": abs(a - b) < 1 and (mult > 39),
        }

    def fn_check_vec_fts(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vec_dim"], 64, 8192)
        e = u.int_in(d["emb_dim"], 64, 8192)
        t = u.int_in(d["trg_cnt"], 0, 10)
        f = u.int_in(d["fts_ok"], 0, 1)
        if any(x is None for x in (v, e, t, f)):
            return u.inv(tid, "bad_input")
        eq = (v - e) == 0
        return {
            "task_id": tid,
            "status": "valid",
            "dim_eq": eq,
            "ddl_ok": eq and (t > 2) and (f > 0),
        }

    def fn_check_syn_rej(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cand_tot"], 1, 100000)
        v = u.int_in(d["ver_pas"], 0, 100000)
        p = u.int_in(d["dup_cnt"], 0, 100000)
        m = u.int_in(d["min_pas"], 1, 100000)
        if any(x is None for x in (c, v, p, m)) or v > c or p > v:
            return u.inv(tid, "bad_input")
        uniq = v - p
        rate = rhe(uniq * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "keep_cnt": uniq,
            "yld_bps": rate,
            "crp_ok": not (uniq < m),
        }

    def fn_check_prs_cov(tid, d, u):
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
        t = u.int_in(d["slc_tot"], 1, 500)
        c = u.int_in(d["slc_cov"], 0, 500)
        m = u.int_in(d["min_cas"], 1, 1000)
        l = u.int_in(d["low_slc"], 0, 1000)
        if any(x is None for x in (t, c, m, l)) or c > t:
            return u.inv(tid, "bad_input")
        un = t - c
        pct = rhe(c * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "slc_gap": un,
            "cov_bps": pct,
            "cov_ok": not (un >= 1) and not (l < m),
        }

    def fn_check_trt_bld(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b = u.int_in(d["max_bsz"], 1, 1024)
        s = u.int_in(d["max_seq"], 128, 131072)
        v = u.int_in(d["vrm_mb"], 4096, 262144)
        p = u.int_in(d["plg_ok"], 0, 1)
        if any(x is None for x in (b, s, v, p)):
            return u.inv(tid, "bad_input")
        cap = s * b
        return {
            "task_id": tid,
            "status": "valid",
            "tok_cap": cap,
            "bld_ok": not (cap > 32 * v) and (p > 0),
        }

    CHECK_FNS = {
        "sec-speculative-draft-pair-chk": fn_check_spc_dft,
        "sec-sqlite-vec-fts5-schema": fn_check_vec_fts,
        "sec-synth-data-reject-sample": fn_check_syn_rej,
        "sec-synthetic-persona-cov": fn_check_prs_cov,
        "sec-tensorrt-llm-build-plan": fn_check_trt_bld,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Ollama systemd override.conf to bind safety & env bounds": "sec-ollama-systemd-env-lint",
  "ONNX model metadata JSON + host target to EP & shape check": "sec-onnx-runtime-ep-audit",
  "OpenWebUI / LocalAI compose YAML to auth & GPU mount lint": "sec-openwebui-docker-env-lint",
  "Project 90 domain shard JSON to schema, regex & dedupe audit": "sec-p90-registry-shard-lint",
  "Parquet footer metadata JSON to row-group size & null audit": "sec-parquet-rowgroup-audit",
  "Training/eval JSONL corpus to zero-residual PII audit": "sec-pii-scrub-dataset-audit",
  "Prompt-injection probe log JSONL to canary-leak detection": "sec-prompt-injection-canary",
  "Model checkpoint directory listing to .tmp & SHA-256 audit": "sec-pytorch-ckpt-shasum",
  "Retrieval qrels & ranked results JSONL to Recall@k, MRR & NDCG": "sec-rag-bm25-vector-mrr-eval",
  "RAG chunked corpus JSONL to token-length quantile & cap audit": "sec-rag-chunk-token-hist",
  "Ray Serve config.yaml to replica GPU sum <= cluster limit": "sec-ray-serve-deploy-yaml",
  "Cross-encoder reranker top-K & batch latency to SLA budget": "sec-reranker-latency-budget",
  "Red-team probe results JSONL to ASR % & false-refusal table": "sec-safety-redteam-asr-calc",
  "Model task profiles + sampling JSON to determinism & bounds QA": "sec-sampling-params-sanity",
  "Structured-output JSON Schema to strict-mode compatibility": "sec-schema-strict-mode-lint",
  "Target + draft model configs to speculative-decoding match": "sec-speculative-draft-pair-chk",
  "Local RAG SQLite DDL (FTS5 + vec0) to sync-trigger & dim lint": "sec-sqlite-vec-fts5-schema",
  "Teacher candidate outputs + verifier logs to passing corpus": "sec-synth-data-reject-sample",
  "Eval case metadata JSONL to slice-coverage gap matrix": "sec-synthetic-persona-cov",
  "TensorRT-LLM engine spec to batch, seq-len & plugin flag lint": "sec-tensorrt-llm-build-plan"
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
