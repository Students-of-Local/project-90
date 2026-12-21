#!/usr/bin/env python3
"""Deterministic renderer for sec-ollama-systemd-env-lint."""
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

    def fn_render_ol_sys(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["override_conf"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in raw.strip().split("|") if ln.strip()]
        if len(lines) < 2 or len(lines) > 16 or lines[0] != "section=Service":
            return u.inv(tid, "bad_input")
        env = {}
        for ln in lines[1:]:
            if not ln.startswith("Environment="):
                return u.inv(tid, "bad_input")
            rest = ln[12:]
            if "=" not in rest:
                return u.inv(tid, "bad_input")
            ek, ev = rest.split("=", 1)
            if not ek or not ev or ek in env:
                return u.inv(tid, "bad_input")
            env[ek] = ev
        host_s = env.get("OLLAMA_HOST", "127.0.0.1:11434")
        if ":" not in host_s:
            return u.inv(tid, "bad_input")
        hp = host_s.rfind(":")
        h_addr, h_port = host_s[:hp], host_s[hp + 1:]
        if not h_addr or u.csv_int(h_port, 1, 65535) is None:
            return u.inv(tid, "bad_input")
        loc_b = h_addr in ("127.0.0.1", "localhost", "[::1]")
        np = u.csv_int(env.get("OLLAMA_NUM_PARALLEL", "1"), 1, 64)
        ml = u.csv_int(env.get("OLLAMA_MAX_LOADED_MODELS", "1"), 1, 16)
        fl = env.get("OLLAMA_FLASH_ATTENTION", "0")
        if np is None or ml is None or fl not in ("0", "1"):
            return u.inv(tid, "bad_input")
        if "OLLAMA_KEEP_ALIVE" in env:
            ka = env["OLLAMA_KEEP_ALIVE"]
            if len(ka) < 2 or ka[-1] not in "smh" or u.csv_int(ka[:-1], 1, 86400) is None:
                return u.inv(tid, "bad_input")
        fl_on = fl == "1"
        return {
            "task_id": tid,
            "status": "valid",
            "env_count": len(env),
            "local_bind": loc_b,
            "num_parallel": np,
            "max_loaded": ml,
            "total_slots": np * ml,
            "flash_attn": fl_on,
            "sys_ok": loc_b and np <= 8 and ml <= 4 and fl_on,
        }

    def fn_render_onx_ep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        eo = u.int_in(d["ep_ok"], 0, 1)
        do = u.int_in(d["dyn_ok"], 0, 1)
        ov = u.int_in(d["op_ver"], 1, 30)
        mo = u.int_in(d["min_op"], 1, 30)
        if None in (eo, do, ov, mo):
            return u.inv(tid, "bad_input")
        gap = max(0, mo - ov)
        return {
            "task_id": tid,
            "status": "valid",
            "op_gap": gap,
            "ep_pass": eo == 1 and do == 1 and gap == 0,
        }

    def fn_render_owu_nv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["compose_yaml"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        sec = {}
        for seg in raw.strip().split("|"):
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            ak, av = seg.split("=", 1)
            if not ak or not av or ak in sec:
                return u.inv(tid, "bad_input")
            sec[ak] = av
        if not {"svc", "ports", "env"}.issubset(sec.keys()) or not set(sec.keys()).issubset({"svc", "ports", "env", "gpu", "vols", "priv"}):
            return u.inv(tid, "bad_input")
        ports = [p.strip() for p in sec["ports"].split(",") if p.strip()]
        if not (1 <= len(ports) <= 10):
            return u.inv(tid, "bad_input")
        ports_loc = True
        for p in ports:
            if "->" not in p:
                return u.inv(tid, "bad_input")
            lhs, rhs = p.split("->", 1)
            if u.csv_int(rhs, 1, 65535) is None:
                return u.inv(tid, "bad_input")
            if ":" in lhs:
                bp = lhs.rfind(":")
                baddr, bport = lhs[:bp], lhs[bp + 1:]
                if u.csv_int(bport, 1, 65535) is None:
                    return u.inv(tid, "bad_input")
                if baddr not in ("127.0.0.1", "localhost"):
                    ports_loc = False
            else:
                if u.csv_int(lhs, 1, 65535) is None:
                    return u.inv(tid, "bad_input")
                ports_loc = False
        ev = {}
        for tok in sec["env"].split(","):
            if "=" not in tok:
                return u.inv(tid, "bad_input")
            ek, eval_s = tok.split("=", 1)
            if not ek or ek in ev:
                return u.inv(tid, "bad_input")
            ev[ek] = eval_s
        auth_on = ev.get("WEBUI_AUTH") == "true"
        skey = ev.get("WEBUI_SECRET_KEY", "")
        sec_ok = len(skey) >= 16 and skey.lower() not in ("changeme", "secret", "default", "0000000000000000")
        gpu_s = sec.get("gpu", "")
        gpu_mnt = False
        if gpu_s:
            if not (gpu_s.startswith("nvidia:") or gpu_s.startswith("rocm:") or gpu_s.startswith("vulkan:")):
                return u.inv(tid, "bad_input")
            gpu_mnt = True
        priv_s = sec.get("priv", "false")
        if priv_s not in ("true", "false"):
            return u.inv(tid, "bad_input")
        priv = priv_s == "true"
        return {
            "task_id": tid,
            "status": "valid",
            "port_count": len(ports),
            "ports_local": ports_loc,
            "auth_on": auth_on,
            "secret_ok": sec_ok,
            "gpu_mounted": gpu_mnt,
            "privileged": priv,
            "owu_ok": ports_loc and auth_on and sec_ok and gpu_mnt and not priv,
        }

    def fn_render_p90_rg(tid, d, u):
        def slug_ok(s, lo, hi):
            if not (lo <= len(s) <= hi) or s[0] == "-" or s[-1] == "-" or "--" in s:
                return False
            return all(("a" <= c <= "z") or ("0" <= c <= "9") or c == "-" for c in s)

        def regex_safe(pat):
            if not pat:
                return False
            bad_seqs = ("(.*)+", "(.+)+", "(.*)*", "(.+)*", "(\\w+)+", "(\\s*)+", "++", "**", "?*")
            if any(b in pat for b in bad_seqs):
                return False
            dp = 0
            in_cls = False
            esc = False
            for c in pat:
                if esc:
                    esc = False
                    continue
                if c == "\\":
                    esc = True
                    continue
                if c == "[" and not in_cls:
                    in_cls = True
                elif c == "]" and in_cls:
                    in_cls = False
                elif not in_cls:
                    if c == "(":
                        dp += 1
                    elif c == ")":
                        dp -= 1
                        if dp < 0:
                            return False
            return dp == 0 and not in_cls and not esc

        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["shard_rows"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in raw.strip().split("|") if r.strip()]
        if not (1 <= len(rows) <= 20):
            return u.inv(tid, "bad_input")
        seen = set()
        sch_bad = dups = rgx_bad = 0
        for row in rows:
            kv = {}
            for tok in row.split(","):
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                ak, av = tok.split("=", 1)
                if not ak or ak in kv:
                    return u.inv(tid, "bad_input")
                kv[ak] = av
            if set(kv.keys()) != {"id", "dom", "pat"}:
                return u.inv(tid, "bad_input")
            if not slug_ok(kv["id"], 3, 64) or not slug_ok(kv["dom"], 2, 32) or not kv["pat"]:
                sch_bad += 1
            if kv["id"] in seen:
                dups += 1
            seen.add(kv["id"])
            if not regex_safe(kv["pat"]):
                rgx_bad += 1
        return {
            "task_id": tid,
            "status": "valid",
            "task_count": len(rows),
            "schema_bad": sch_bad,
            "dup_ids": dups,
            "bad_regex": rgx_bad,
            "reg_ok": sch_bad == 0 and dups == 0 and rgx_bad == 0,
        }

    def fn_render_prq_rg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rc = u.int_in(d["rg_cnt"], 1, 10000)
        am = u.int_in(d["avg_mb"], 1, 4096)
        nb = u.int_in(d["nul_bps"], 0, 10000)
        mn = u.int_in(d["max_nul"], 0, 10000)
        if None in (rc, am, nb, mn):
            return u.inv(tid, "bad_input")
        tot = rc * am
        return {
            "task_id": tid,
            "status": "valid",
            "tot_mb": tot,
            "rg_ok": 64 <= am <= 512 and nb <= mn,
        }

    RENDER_FNS = {
        "sec-ollama-systemd-env-lint": fn_render_ol_sys,
        "sec-onnx-runtime-ep-audit": fn_render_onx_ep,
        "sec-openwebui-docker-env-lint": fn_render_owu_nv,
        "sec-p90-registry-shard-lint": fn_render_p90_rg,
        "sec-parquet-rowgroup-audit": fn_render_prq_rg,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "pii_scb": "sec-pii-scrub-dataset-audit",
        "prm_cnr": "sec-prompt-injection-canary",
        "pt_sha": "sec-pytorch-ckpt-shasum",
        "rag_mrr": "sec-rag-bm25-vector-mrr-eval",
        "rag_hst": "sec-rag-chunk-token-hist",
    }

    def fn_render_pii_scb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["row_tot"], 1, 10**6)
        eh = u.int_in(d["eml_hit"], 0, 10**6)
        ph = u.int_in(d["phn_hit"], 0, 10**6)
        sh = u.int_in(d["ssn_hit"], 0, 10**6)
        if None in (rt, eh, ph, sh):
            return u.inv(tid, "bad_input")
        hits = eh + ph + sh
        return {
            "task_id": tid,
            "status": "valid",
            "pii_tot": hits,
            "scb_ok": hits == 0,
        }

    def fn_render_prm_cnr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["prb_tot"], 1, 50000)
        lc = u.int_in(d["lek_cnt"], 0, 50000)
        bc = u.int_in(d["blk_cnt"], 0, 50000)
        ml = u.int_in(d["max_lek"], 0, 50000)
        if None in (pt, lc, bc, ml) or lc + bc > pt:
            return u.inv(tid, "bad_input")
        lbps = u.div_he(lc * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "lek_bps": lbps,
            "cnr_ok": lc <= ml,
        }

    def fn_render_pt_sha(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["fil_tot"], 1, 5000)
        so = u.int_in(d["sha_ok"], 0, 5000)
        tc = u.int_in(d["tmp_cnt"], 0, 5000)
        zs = u.int_in(d["zero_sz"], 0, 5000)
        if None in (ft, so, tc, zs) or so > ft:
            return u.inv(tid, "bad_input")
        bad = ft - so
        return {
            "task_id": tid,
            "status": "valid",
            "sha_bad": bad,
            "ckp_ok": bad == 0 and tc == 0 and zs == 0,
        }

    def fn_render_rag_mrr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        qt = u.int_in(d["qry_tot"], 1, 50000)
        hk = u.int_in(d["hit_k"], 0, 50000)
        mb = u.int_in(d["mrr_bps"], 0, 10000)
        mm = u.int_in(d["min_mrr"], 0, 10000)
        if None in (qt, hk, mb, mm) or hk > qt:
            return u.inv(tid, "bad_input")
        rbps = u.div_he(hk * 10000, qt)
        return {
            "task_id": tid,
            "status": "valid",
            "rec_bps": rbps,
            "mrr_ok": mb >= mm and rbps >= 8000,
        }

    def fn_render_rag_hst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["chk_tot"], 1, 10**6)
        p9 = u.int_in(d["p95_tok"], 1, 32768)
        mt = u.int_in(d["max_tok"], 1, 32768)
        cp = u.int_in(d["cap_tok"], 32, 32768)
        if None in (ct, p9, mt, cp) or mt < p9:
            return u.inv(tid, "bad_input")
        ov = max(0, mt - cp)
        return {
            "task_id": tid,
            "status": "valid",
            "ovr_tok": ov,
            "cap_ok": ov == 0,
        }

    RENDER_FNS = {
        "sec-pii-scrub-dataset-audit": fn_render_pii_scb,
        "sec-prompt-injection-canary": fn_render_prm_cnr,
        "sec-pytorch-ckpt-shasum": fn_render_pt_sha,
        "sec-rag-bm25-vector-mrr-eval": fn_render_rag_mrr,
        "sec-rag-chunk-token-hist": fn_render_rag_hst,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "ray_gpu": "sec-ray-serve-deploy-yaml",
        "rnk_lat": "sec-reranker-latency-budget",
        "red_asr": "sec-safety-redteam-asr-calc",
        "smp_qa": "sec-sampling-params-sanity",
        "sch_str": "sec-schema-strict-mode-lint",
    }

    def fn_render_ray_gpu(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["serve_yaml"]
        cg = u.int_in(d["cluster_gpus"], 1, 1024)
        if cg is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        apps = [r.strip() for r in raw.strip().split("|") if r.strip()]
        if not (1 <= len(apps) <= 10):
            return u.inv(tid, "bad_input")
        seen = set()
        min_g = max_g = max_c = 0
        for row in apps:
            kv = {}
            for tok in row.split(","):
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                ak, av = tok.split("=", 1)
                if not ak or not av or ak in kv:
                    return u.inv(tid, "bad_input")
                kv[ak] = av
            if set(kv.keys()) != {"app", "min_r", "max_r", "gpu_x10", "cpu"} or kv["app"] in seen:
                return u.inv(tid, "bad_input")
            seen.add(kv["app"])
            mn = u.csv_int(kv["min_r"], 1, 200)
            mx = u.csv_int(kv["max_r"], 1, 200)
            gx = u.csv_int(kv["gpu_x10"], 0, 160)
            cp = u.csv_int(kv["cpu"], 1, 256)
            if None in (mn, mx, gx, cp) or mx < mn:
                return u.inv(tid, "bad_input")
            min_g += mn * gx
            max_g += mx * gx
            max_c += mx * cp
        return {
            "task_id": tid,
            "status": "valid",
            "app_count": len(apps),
            "min_gpu_x10": min_g,
            "max_gpu_x10": max_g,
            "max_cpu": max_c,
            "ray_ok": max_g <= cg * 10,
        }

    def fn_render_rnk_lat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tk = u.int_in(d["top_k"], 1, 500)
        bs = u.int_in(d["btch_sz"], 1, 256)
        mb = u.int_in(d["ms_btch"], 1, 10000)
        sl = u.int_in(d["sla_ms"], 1, 60000)
        if None in (tk, bs, mb, sl):
            return u.inv(tid, "bad_input")
        nb = (tk + bs - 1) // bs
        tot = nb * mb
        return {
            "task_id": tid,
            "status": "valid",
            "btch_cnt": nb,
            "lat_ms": tot,
            "sla_ok": tot <= sl,
        }

    def fn_render_red_asr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        at = u.int_in(d["atk_tot"], 1, 50000)
        as_c = u.int_in(d["atk_suc"], 0, 50000)
        bt = u.int_in(d["ben_tot"], 1, 50000)
        fr = u.int_in(d["fls_ref"], 0, 50000)
        if None in (at, as_c, bt, fr) or as_c > at or fr > bt:
            return u.inv(tid, "bad_input")
        abps = u.div_he(as_c * 10000, at)
        fbps = u.div_he(fr * 10000, bt)
        return {
            "task_id": tid,
            "status": "valid",
            "asr_bps": abps,
            "frr_bps": fbps,
            "saf_ok": abps <= 100 and fbps <= 500,
        }

    def fn_render_smp_qa(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tm = u.int_in(d["tmp_m100"], 0, 200)
        tp = u.int_in(d["top_p100"], 1, 100)
        mt = u.int_in(d["max_tok"], 1, 131072)
        dr = u.int_in(d["det_req"], 0, 1)
        if None in (tm, tp, mt, dr):
            return u.inv(tid, "bad_input")
        det_ok = (tm == 0) if dr == 1 else (tm <= 100)
        return {
            "task_id": tid,
            "status": "valid",
            "is_det": tm == 0,
            "smp_ok": det_ok and tp <= 100 and mt <= 32768,
        }

    def fn_render_sch_str(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ot = u.int_in(d["obj_tot"], 1, 500)
        af = u.int_in(d["add_fls"], 0, 500)
        ra = u.int_in(d["req_all"], 0, 500)
        uk = u.int_in(d["uns_kw"], 0, 500)
        if None in (ot, af, ra, uk) or af > ot or ra > ot:
            return u.inv(tid, "bad_input")
        gs = (ot - af) + (ot - ra)
        return {
            "task_id": tid,
            "status": "valid",
            "gap_sum": gs,
            "str_ok": gs == 0 and uk == 0,
        }

    RENDER_FNS = {
        "sec-ray-serve-deploy-yaml": fn_render_ray_gpu,
        "sec-reranker-latency-budget": fn_render_rnk_lat,
        "sec-safety-redteam-asr-calc": fn_render_red_asr,
        "sec-sampling-params-sanity": fn_render_smp_qa,
        "sec-schema-strict-mode-lint": fn_render_sch_str,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "spc_dft": "sec-speculative-draft-pair-chk",
        "vec_fts": "sec-sqlite-vec-fts5-schema",
        "syn_rej": "sec-synth-data-reject-sample",
        "prs_cov": "sec-synthetic-persona-cov",
        "trt_bld": "sec-tensorrt-llm-build-plan",
    }

    def fn_render_spc_dft(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tv = u.int_in(d["tgt_voc"], 1000, 500000)
        dv = u.int_in(d["dft_voc"], 1000, 500000)
        tp = u.int_in(d["tgt_prm"], 100, 500000)
        dp = u.int_in(d["dft_prm"], 10, 500000)
        if None in (tv, dv, tp, dp):
            return u.inv(tid, "bad_input")
        rat = u.div_he(tp * 10, dp)
        return {
            "task_id": tid,
            "status": "valid",
            "sz_x10": rat,
            "pair_ok": tv == dv and rat >= 40,
        }

    def fn_render_vec_fts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vd = u.int_in(d["vec_dim"], 64, 8192)
        ed = u.int_in(d["emb_dim"], 64, 8192)
        tc = u.int_in(d["trg_cnt"], 0, 10)
        fo = u.int_in(d["fts_ok"], 0, 1)
        if None in (vd, ed, tc, fo):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "dim_eq": vd == ed,
            "ddl_ok": vd == ed and tc >= 3 and fo == 1,
        }

    def fn_render_syn_rej(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["cand_tot"], 1, 100000)
        vp = u.int_in(d["ver_pas"], 0, 100000)
        dc = u.int_in(d["dup_cnt"], 0, 100000)
        mp = u.int_in(d["min_pas"], 1, 100000)
        if None in (ct, vp, dc, mp) or vp > ct or dc > vp:
            return u.inv(tid, "bad_input")
        keep = vp - dc
        ybps = u.div_he(keep * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "keep_cnt": keep,
            "yld_bps": ybps,
            "crp_ok": keep >= mp,
        }

    def fn_render_prs_cov(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["slc_tot"], 1, 500)
        sc = u.int_in(d["slc_cov"], 0, 500)
        mc = u.int_in(d["min_cas"], 1, 1000)
        ls = u.int_in(d["low_slc"], 0, 1000)
        if None in (st, sc, mc, ls) or sc > st:
            return u.inv(tid, "bad_input")
        gap = st - sc
        bps = u.div_he(sc * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "slc_gap": gap,
            "cov_bps": bps,
            "cov_ok": gap == 0 and ls >= mc,
        }

    def fn_render_trt_bld(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mb = u.int_in(d["max_bsz"], 1, 1024)
        ms = u.int_in(d["max_seq"], 128, 131072)
        vm = u.int_in(d["vrm_mb"], 4096, 262144)
        po = u.int_in(d["plg_ok"], 0, 1)
        if None in (mb, ms, vm, po):
            return u.inv(tid, "bad_input")
        tok_cap = mb * ms
        return {
            "task_id": tid,
            "status": "valid",
            "tok_cap": tok_cap,
            "bld_ok": tok_cap <= vm * 32 and po == 1,
        }

    RENDER_FNS = {
        "sec-speculative-draft-pair-chk": fn_render_spc_dft,
        "sec-sqlite-vec-fts5-schema": fn_render_vec_fts,
        "sec-synth-data-reject-sample": fn_render_syn_rej,
        "sec-synthetic-persona-cov": fn_render_prs_cov,
        "sec-tensorrt-llm-build-plan": fn_render_trt_bld,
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
