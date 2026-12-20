#!/usr/bin/env python3
"""Clean-room independent verifier for sec-cpu-numa-thread-pin."""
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
  "sec-cpu-numa-thread-pin": "sec-cpu-numa-thread-pin",
  "sec-cuda-compat-matrix-check": "sec-cuda-compat-matrix-check",
  "sec-deepspeed-zero-json-lint": "sec-deepspeed-zero-json-lint",
  "sec-distill-budget-token-audit": "sec-distill-budget-token-audit",
  "sec-dpo-preference-pair-lint": "sec-dpo-preference-pair-lint",
  "sec-dvc-pipeline-yaml-lint": "sec-dvc-pipeline-yaml-lint",
  "sec-eval-failure-cluster-map": "sec-eval-failure-cluster-map",
  "sec-eval-latency-toks-rollup": "sec-eval-latency-toks-rollup",
  "sec-eval-regression-gate": "sec-eval-regression-gate",
  "sec-eval-seed-variance-stats": "sec-eval-seed-variance-stats",
  "sec-fewshot-example-budget": "sec-fewshot-example-budget",
  "sec-flash-attn-arch-check": "sec-flash-attn-arch-check",
  "sec-gguf-header-kv-inspect": "sec-gguf-header-kv-inspect",
  "sec-gguf-split-shard-verify": "sec-gguf-split-shard-verify",
  "sec-gguf-tensor-quant-mix": "sec-gguf-tensor-quant-mix",
  "sec-guardrail-regex-pii-rules": "sec-guardrail-regex-pii-rules",
  "sec-hf-dataset-card-readme": "sec-hf-dataset-card-readme",
  "sec-hf-safetensors-header-chk": "sec-hf-safetensors-header-chk",
  "sec-huggingface-hub-cache-gc": "sec-huggingface-hub-cache-gc"
}
REQ_FIELDS = {
  "sec-cpu-numa-thread-pin": [
    "topo_raw",
    "thr_req"
  ],
  "sec-cuda-compat-matrix-check": [
    "drv_ver",
    "min_drv",
    "cud_maj",
    "pt_cud"
  ],
  "sec-deepspeed-zero-json-lint": [
    "ds_raw",
    "gpu_cnt"
  ],
  "sec-distill-budget-token-audit": [
    "tok_in",
    "tok_out",
    "cts_cap",
    "rate_ct"
  ],
  "sec-dpo-preference-pair-lint": [
    "pairs_raw"
  ],
  "sec-dvc-pipeline-yaml-lint": [
    "dvc_yaml",
    "dvc_lock"
  ],
  "sec-eval-failure-cluster-map": [
    "fails_raw"
  ],
  "sec-eval-latency-toks-rollup": [
    "p50_ms",
    "p95_ms",
    "sla_ms",
    "ret_cnt"
  ],
  "sec-eval-regression-gate": [
    "base_raw",
    "pr_raw"
  ],
  "sec-eval-seed-variance-stats": [
    "s1_pas",
    "s2_pas",
    "s3_pas",
    "tot_cas"
  ],
  "sec-fewshot-example-budget": [
    "sys_tok",
    "ex_cnt",
    "ex_tok",
    "ctx_lim"
  ],
  "sec-flash-attn-arch-check": [
    "sm_ver",
    "fa_min",
    "fp8_min",
    "bf16_ok"
  ],
  "sec-gguf-header-kv-inspect": [
    "kv_raw",
    "max_ctx"
  ],
  "sec-gguf-split-shard-verify": [
    "files_raw",
    "sums_raw"
  ],
  "sec-gguf-tensor-quant-mix": [
    "tot_bit",
    "tot_prm",
    "max_bpw",
    "emb_ok"
  ],
  "sec-guardrail-regex-pii-rules": [
    "policy_yaml",
    "min_thr_bps"
  ],
  "sec-hf-dataset-card-readme": [
    "stats_spec"
  ],
  "sec-hf-safetensors-header-chk": [
    "shd_tot",
    "shd_ok",
    "prm_sum",
    "prm_exp"
  ],
  "sec-huggingface-hub-cache-gc": [
    "tot_mb",
    "stl_mb",
    "pin_mb",
    "min_sav"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-cpu-numa-thread-pin": [
    "thr_req",
    "topo_raw"
  ],
  "sec-cuda-compat-matrix-check": [
    "cud_maj",
    "drv_ver",
    "min_drv",
    "pt_cud"
  ],
  "sec-deepspeed-zero-json-lint": [
    "ds_raw",
    "gpu_cnt"
  ],
  "sec-distill-budget-token-audit": [
    "cts_cap",
    "rate_ct",
    "tok_in",
    "tok_out"
  ],
  "sec-dpo-preference-pair-lint": [
    "pairs_raw"
  ],
  "sec-dvc-pipeline-yaml-lint": [
    "dvc_lock",
    "dvc_yaml"
  ],
  "sec-eval-failure-cluster-map": [
    "fails_raw"
  ],
  "sec-eval-latency-toks-rollup": [
    "p50_ms",
    "p95_ms",
    "ret_cnt",
    "sla_ms"
  ],
  "sec-eval-regression-gate": [
    "base_raw",
    "pr_raw"
  ],
  "sec-eval-seed-variance-stats": [
    "s1_pas",
    "s2_pas",
    "s3_pas",
    "tot_cas"
  ],
  "sec-fewshot-example-budget": [
    "ctx_lim",
    "ex_cnt",
    "ex_tok",
    "sys_tok"
  ],
  "sec-flash-attn-arch-check": [
    "bf16_ok",
    "fa_min",
    "fp8_min",
    "sm_ver"
  ],
  "sec-gguf-header-kv-inspect": [
    "kv_raw",
    "max_ctx"
  ],
  "sec-gguf-split-shard-verify": [
    "files_raw",
    "sums_raw"
  ],
  "sec-gguf-tensor-quant-mix": [
    "emb_ok",
    "max_bpw",
    "tot_bit",
    "tot_prm"
  ],
  "sec-guardrail-regex-pii-rules": [
    "min_thr_bps",
    "policy_yaml"
  ],
  "sec-hf-dataset-card-readme": [
    "stats_spec"
  ],
  "sec-hf-safetensors-header-chk": [
    "prm_exp",
    "prm_sum",
    "shd_ok",
    "shd_tot"
  ],
  "sec-huggingface-hub-cache-gc": [
    "min_sav",
    "pin_mb",
    "stl_mb",
    "tot_mb"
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
        "cpu_pin": "sec-cpu-numa-thread-pin",
        "cud_abi": "sec-cuda-compat-matrix-check",
        "dsp_zro": "sec-deepspeed-zero-json-lint",
        "dst_bgt": "sec-distill-budget-token-audit",
        "dpo_lnt": "sec-dpo-preference-pair-lint",
    }

    def fn_check_cpu_pin(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["topo_raw"], 210)
        treq = u.int_in(d["thr_req"], 1, 512)
        if txt is None or treq is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        mp = {}
        for item in txt.split(";"):
            s = item.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if mp.get("smt") not in ("1", "2"):
            return u.inv(tid, "bad_input")
        s_fac = int(mp["smt"])
        seen = set()
        ncores = {}
        for k, v in mp.items():
            if k == "smt":
                continue
            if len(k) != 5 or k[:4] != "node" or k[4] not in "01234567":
                return u.inv(tid, "bad_input")
            nid = int(k[4])
            loc = set()
            for rng in v.split(","):
                r = rng.strip()
                if not r:
                    return u.inv(tid, "bad_input")
                dash = r.find("-")
                if dash != -1:
                    lo_s, hi_s = r[:dash].strip(), r[dash + 1:].strip()
                    if "-" in hi_s or not u.digits(lo_s) or not u.digits(hi_s):
                        return u.inv(tid, "bad_input")
                    if (len(lo_s) > 1 and lo_s[0] == "0") or (len(hi_s) > 1 and hi_s[0] == "0"):
                        return u.inv(tid, "bad_input")
                    lo, hi = int(lo_s), int(hi_s)
                    if lo > hi or hi > 511:
                        return u.inv(tid, "bad_input")
                    for cpu in range(lo, hi + 1):
                        if cpu in seen or cpu in loc:
                            return u.inv(tid, "bad_input")
                        loc.add(cpu)
                else:
                    if not u.digits(r) or (len(r) > 1 and r[0] == "0"):
                        return u.inv(tid, "bad_input")
                    cpu = int(r)
                    if cpu > 511 or cpu in seen or cpu in loc:
                        return u.inv(tid, "bad_input")
                    loc.add(cpu)
            if len(loc) == 0 or (len(loc) % s_fac) != 0:
                return u.inv(tid, "bad_input")
            seen.update(loc)
            ncores[nid] = len(loc) // s_fac
        if not ncores:
            return u.inv(tid, "bad_input")
        tot_p = sum(ncores.values())
        top_n = sorted(ncores.keys(), key=lambda x: (-ncores[x], x))[0]
        fits = treq <= ncores[top_n]
        cmd = (
            ["numactl", f"--cpunodebind={top_n}", f"--membind={top_n}", "llama-cli", "-t", str(treq)]
            if fits
            else ["llama-cli", "-t", str(treq if treq < tot_p else tot_p), "--numa", "distribute"]
        )
        return {
            "task_id": tid,
            "status": "valid",
            "node_count": len(ncores),
            "phys_cores": tot_p,
            "min_node_cores": min(ncores.values()),
            "single_node_fit": fits,
            "llama_argv": cmd,
            "pin_ok": treq <= tot_p and (fits or len(ncores) == 1),
        }

    def fn_check_cud_abi(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["drv_ver"], 400, 999)
        m = u.int_in(d["min_drv"], 400, 999)
        c = u.int_in(d["cud_maj"], 10, 20)
        p = u.int_in(d["pt_cud"], 10, 20)
        if any(x is None for x in (v, m, c, p)):
            return u.inv(tid, "bad_input")
        short = m - v if m > v else 0
        return {
            "task_id": tid,
            "status": "valid",
            "drv_gap": short,
            "abi_ok": not (short >= 1) and (c - p == 0),
        }

    def fn_check_dsp_zro(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["ds_raw"], 210)
        gpus = u.int_in(d["gpu_cnt"], 1, 1024)
        if txt is None or gpus is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        need_k = {"train_batch_size", "micro_batch", "grad_accum", "zero_stage", "dtype"}
        if not need_k.issubset(mp) or (set(mp) - (need_k | {"offload"})):
            return u.inv(tid, "bad_input")
        def _num(tok, a, b):
            if not u.digits(tok) or (len(tok) > 1 and tok[0] == "0"):
                return None
            x = int(tok)
            return x if a <= x <= b else None
        gbs = _num(mp["train_batch_size"], 1, 100000)
        mbs = _num(mp["micro_batch"], 1, 4096)
        acc = _num(mp["grad_accum"], 1, 1024)
        stg = _num(mp["zero_stage"], 0, 3)
        dtp = mp["dtype"]
        ofl = mp.get("offload", "none")
        if any(x is None for x in (gbs, mbs, acc, stg)) or dtp not in ("fp16", "bf16", "fp32") or ofl not in ("none", "cpu", "nvme"):
            return u.inv(tid, "bad_input")
        prod = mbs * acc * gpus
        eq_b = prod == gbs
        ok_o = True if ofl == "none" else (stg >= 2 if ofl == "cpu" else stg == 3)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bsz": prod,
            "zero_stage": stg,
            "batch_match": eq_b,
            "offload_ok": ok_o,
            "ds_ok": eq_b and ok_o and dtp != "fp32",
        }

    def fn_check_dst_bgt(tid, d, u):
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
        a = u.int_in(d["tok_in"], 1, 10**8)
        b = u.int_in(d["tok_out"], 0, 10**8)
        c = u.int_in(d["cts_cap"], 1, 10**8)
        r = u.int_in(d["rate_ct"], 1, 100000)
        if any(x is None for x in (a, b, c, r)):
            return u.inv(tid, "bad_input")
        tk = a + b
        sp = rhe(tk * r, 1000000)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_tok": tk,
            "cst_cts": sp,
            "bgt_ok": not (sp > c),
        }

    def fn_check_dpo_lnt(tid, d, u):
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
        txt = u.str_id(d["pairs_raw"], 210)
        if txt is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        items = [r.strip() for r in txt.split(";")]
        if len(items) < 1 or len(items) > 10:
            return u.inv(tid, "bad_input")
        id_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        ids = set()
        same = []
        c_len = 0
        r_len = 0
        for it in items:
            cols = it.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            k, a, b = cols[0].strip(), cols[1].strip(), cols[2].strip()
            if len(k) < 1 or len(k) > 16 or k in ids or not set(k).issubset(id_ch):
                return u.inv(tid, "bad_input")
            if len(a) < 1 or len(a) > 80 or len(b) < 1 or len(b) > 80:
                return u.inv(tid, "bad_input")
            ids.add(k)
            c_len += len(a)
            r_len += len(b)
            if a == b:
                same.append(k)
        same.sort()
        rx = rhe(c_len * 100, r_len)
        return {
            "task_id": tid,
            "status": "valid",
            "pair_count": len(items),
            "identical_ids": same,
            "chosen_chars": c_len,
            "rejected_chars": r_len,
            "len_ratio_x100": rx,
            "dpo_ok": len(same) == 0 and 70 <= rx <= 140,
        }

    CHECK_FNS = {
        "sec-cpu-numa-thread-pin": fn_check_cpu_pin,
        "sec-cuda-compat-matrix-check": fn_check_cud_abi,
        "sec-deepspeed-zero-json-lint": fn_check_dsp_zro,
        "sec-distill-budget-token-audit": fn_check_dst_bgt,
        "sec-dpo-preference-pair-lint": fn_check_dpo_lnt,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "dvc_dag": "sec-dvc-pipeline-yaml-lint",
        "fl_cls": "sec-eval-failure-cluster-map",
        "lat_rlp": "sec-eval-latency-toks-rollup",
        "reg_gat": "sec-eval-regression-gate",
    }

    def fn_check_dvc_dag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        def _ok_s(x):
            if type(x) is not str or not x.isascii() or "\n" in x or "\r" in x:
                return None
            t = x.strip()
            if len(t) < 1 or len(t) > 2000:
                return None
            for ch in t:
                if ord(ch) < 32 or ord(ch) == 127:
                    return None
            return t
        def _hex_ok(tok):
            return 4 <= len(tok) <= 16 and all(ch in "0123456789abcdef" for ch in tok)
        y_txt = _ok_s(d["dvc_yaml"])
        l_txt = _ok_s(d["dvc_lock"])
        if y_txt is None or l_txt is None:
            return u.inv(tid, "bad_input")
        y_rows = [p.strip() for p in y_txt.split(";")]
        if len(y_rows) < 1 or len(y_rows) > 20:
            return u.inv(tid, "bad_input")
        st_deps = {}
        st_hash = {}
        producers = {}
        for row in y_rows:
            if not row:
                return u.inv(tid, "bad_input")
            bits = row.split("|")
            if len(bits) != 4:
                return u.inv(tid, "bad_input")
            rd = {}
            for b in bits:
                idx = b.find("=")
                if idx <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = b[:idx].strip(), b[idx + 1:].strip()
                if not kk or not vv or kk in rd:
                    return u.inv(tid, "bad_input")
                rd[kk] = vv
            if set(rd) != {"stage", "deps", "outs", "hash"}:
                return u.inv(tid, "bad_input")
            nm, h = rd["stage"], rd["hash"]
            if len(nm) > 40 or nm in st_hash or any(not (c.isalnum() or c in "_-") for c in nm) or not _hex_ok(h):
                return u.inv(tid, "bad_input")
            d_list = [] if rd["deps"] == "none" else [t.strip() for t in rd["deps"].split(",")]
            o_list = [t.strip() for t in rd["outs"].split(",")]
            if any(not t or any(c.isspace() for c in t) for t in d_list):
                return u.inv(tid, "bad_input")
            if not o_list or any(not t or any(c.isspace() for c in t) for t in o_list):
                return u.inv(tid, "bad_input")
            for o in o_list:
                if o in producers:
                    return u.inv(tid, "bad_input")
                producers[o] = nm
            st_deps[nm] = d_list
            st_hash[nm] = h
        lk = {}
        for part in l_txt.split(";"):
            rec = part.strip()
            if not rec:
                return u.inv(tid, "bad_input")
            bits = rec.split("|")
            if len(bits) != 2:
                return u.inv(tid, "bad_input")
            rd = {}
            for b in bits:
                idx = b.find("=")
                if idx <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = b[:idx].strip(), b[idx + 1:].strip()
                if not kk or not vv or kk in rd:
                    return u.inv(tid, "bad_input")
                rd[kk] = vv
            if set(rd) != {"stage", "hash"}:
                return u.inv(tid, "bad_input")
            nm, h = rd["stage"], rd["hash"]
            if len(nm) > 40 or nm in lk or any(not (c.isalnum() or c in "_-") for c in nm) or not _hex_ok(h):
                return u.inv(tid, "bad_input")
            lk[nm] = h
        graph = {nm: set() for nm in st_hash}
        for nm, d_list in st_deps.items():
            for dep in d_list:
                if dep in producers:
                    graph[producers[dep]].add(nm)
        color = {nm: 0 for nm in st_hash}
        cyc = False
        for start in st_hash:
            if color[start] != 0:
                continue
            stack = [(start, iter(sorted(graph[start])))]
            color[start] = 1
            while stack:
                u_n, it = stack[-1]
                nxt = next(it, None)
                if nxt is None:
                    color[u_n] = 2
                    stack.pop()
                elif color[nxt] == 1:
                    cyc = True
                    break
                elif color[nxt] == 0:
                    color[nxt] = 1
                    stack.append((nxt, iter(sorted(graph[nxt]))))
            if cyc:
                break
        drift = sorted(nm for nm, h in st_hash.items() if lk.get(nm) != h)
        extras = len(set(lk) - set(st_hash))
        return {
            "task_id": tid,
            "status": "valid",
            "stage_count": len(st_hash),
            "has_cycle": cyc,
            "drifted_stages": drift,
            "dag_ok": (not cyc) and len(drift) == 0 and extras == 0,
        }

    def fn_check_fl_cls(tid, d, u):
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
        txt = u.str_id(d["fails_raw"], 210)
        if txt is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        items = [r.strip() for r in txt.split(";")]
        if len(items) < 1 or len(items) > 15:
            return u.inv(tid, "bad_input")
        id_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        tg_ch = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        cids = set()
        freq = {}
        f_ok = 0
        for it in items:
            bits = [b.strip() for b in it.split("|")]
            if len(bits) != 3:
                return u.inv(tid, "bad_input")
            c_id, tg, fx = bits
            if len(c_id) < 1 or len(c_id) > 20 or c_id in cids or not set(c_id).issubset(id_ch):
                return u.inv(tid, "bad_input")
            if len(tg) < 2 or len(tg) > 24 or tg[0] < "a" or tg[0] > "z" or not set(tg).issubset(tg_ch):
                return u.inv(tid, "bad_input")
            if fx not in ("0", "1"):
                return u.inv(tid, "bad_input")
            cids.add(c_id)
            freq[tg] = freq.get(tg, 0) + 1
            if fx == "1":
                f_ok += 1
        n = len(items)
        best = sorted(freq.keys(), key=lambda x: (-freq[x], x))[0]
        bc = freq[best]
        tb = rhe(bc * 10000, n)
        fb = rhe(f_ok * 10000, n)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_total": n,
            "cluster_count": len(freq),
            "top_tag": best,
            "top_count": bc,
            "top_bps": tb,
            "fix_bps": fb,
            "pareto_hit": tb >= 5000,
        }

    def fn_check_lat_rlp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["p50_ms"], 1, 600000)
        b = u.int_in(d["p95_ms"], 1, 600000)
        s = u.int_in(d["sla_ms"], 1, 600000)
        r = u.int_in(d["ret_cnt"], 0, 10000)
        if any(x is None for x in (a, b, s, r)) or b < a:
            return u.inv(tid, "bad_input")
        spr = b - a
        return {
            "task_id": tid,
            "status": "valid",
            "tail_ms": spr,
            "sla_ok": not (b > s) and not (r >= 1),
        }

    def fn_check_reg_gat(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        b_s = u.str_id(d["base_raw"], 210)
        p_s = u.str_id(d["pr_raw"], 210)
        if b_s is None or p_s is None or any(ord(c) > 126 for c in b_s) or any(ord(c) > 126 for c in p_s):
            return u.inv(tid, "bad_input")
        ok_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-")
        def _rd(txt):
            mp = {}
            parts = [x.strip() for x in txt.split(";")]
            if len(parts) < 1 or len(parts) > 15:
                return None
            for p in parts:
                eq = p.find("=")
                if eq <= 0:
                    return None
                k, v = p[:eq].strip(), p[eq + 1:].strip()
                if len(k) < 1 or len(k) > 20 or k in mp or not set(k).issubset(ok_ch) or v not in ("pass", "fail", "flake"):
                    return None
                mp[k] = v
            return mp
        bmap = _rd(b_s)
        pmap = _rd(p_s)
        if bmap is None or pmap is None or bmap.keys() != pmap.keys():
            return u.inv(tid, "bad_input")
        rg = sorted(k for k, bv in bmap.items() if bv == "pass" and pmap[k] != "pass")
        fx = sorted(k for k, bv in bmap.items() if bv != "pass" and pmap[k] == "pass")
        fl = sorted(k for k, pv in pmap.items() if pv == "flake")
        return {
            "task_id": tid,
            "status": "valid",
            "total_cases": len(bmap),
            "base_pass": list(bmap.values()).count("pass"),
            "pr_pass": list(pmap.values()).count("pass"),
            "regressions": rg,
            "fixes": fx,
            "flake_ids": fl,
            "gate_ok": len(rg) == 0 and len(fl) == 0,
        }

    CHECK_FNS = {
        "sec-dvc-pipeline-yaml-lint": fn_check_dvc_dag,
        "sec-eval-failure-cluster-map": fn_check_fl_cls,
        "sec-eval-latency-toks-rollup": fn_check_lat_rlp,
        "sec-eval-regression-gate": fn_check_reg_gat,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "sed_var": "sec-eval-seed-variance-stats",
        "few_bgt": "sec-fewshot-example-budget",
        "fa_arch": "sec-flash-attn-arch-check",
        "guf_hdr": "sec-gguf-header-kv-inspect",
        "guf_shd": "sec-gguf-split-shard-verify",
    }

    def fn_check_sed_var(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["s1_pas"], 0, 10000)
        b = u.int_in(d["s2_pas"], 0, 10000)
        c = u.int_in(d["s3_pas"], 0, 10000)
        t = u.int_in(d["tot_cas"], 1, 10000)
        if any(x is None for x in (a, b, c, t)) or a > t or b > t or c > t:
            return u.inv(tid, "bad_input")
        bad = 3 * t - (a + b + c)
        srt = sorted((a, b, c))
        return {
            "task_id": tid,
            "status": "valid",
            "tot_fl": bad,
            "spr_cnt": srt[2] - srt[0],
            "zero_fl": not (bad >= 1),
        }

    def fn_check_few_bgt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sys_tok"], 1, 65536)
        c = u.int_in(d["ex_cnt"], 0, 200)
        e = u.int_in(d["ex_tok"], 1, 16384)
        l = u.int_in(d["ctx_lim"], 256, 262144)
        if any(x is None for x in (s, c, e, l)):
            return u.inv(tid, "bad_input")
        req_t = s + (e * c)
        left = l - req_t
        return {
            "task_id": tid,
            "status": "valid",
            "use_tok": req_t,
            "rem_tok": left,
            "fits": not (left < 0),
        }

    def fn_check_fa_arch(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["sm_ver"], 50, 150)
        m = u.int_in(d["fa_min"], 50, 150)
        p = u.int_in(d["fp8_min"], 50, 150)
        b = u.int_in(d["bf16_ok"], 0, 1)
        if any(x is None for x in (v, m, p, b)):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "fa_ok": not (v < m) and (b > 0),
            "fp8_ok": not (v < p),
        }

    def fn_check_guf_hdr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["kv_raw"], 210)
        lim = u.int_in(d["max_ctx"], 128, 262144)
        if txt is None or lim is None or any(ord(c) > 126 for c in txt):
            return u.inv(tid, "bad_input")
        mp = {}
        for seg in txt.split(";"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if not k or not v or k in mp:
                return u.inv(tid, "bad_input")
            mp[k] = v
        if set(mp) != {"arch", "ctx_len", "rope_base", "kv_heads", "attn_heads"}:
            return u.inv(tid, "bad_input")
        ar = mp["arch"]
        if ar not in {"llama", "qwen2", "lfm2", "gemma2", "mistral", "phi3"}:
            return u.inv(tid, "bad_input")
        def _pi(tok, a, b):
            if not u.digits(tok) or (len(tok) > 1 and tok[0] == "0"):
                return None
            x = int(tok)
            return x if a <= x <= b else None
        c = _pi(mp["ctx_len"], 128, 262144)
        r = _pi(mp["rope_base"], 10000, 10000000)
        k_h = _pi(mp["kv_heads"], 1, 128)
        a_h = _pi(mp["attn_heads"], 1, 128)
        if any(x is None for x in (c, r, k_h, a_h)):
            return u.inv(tid, "bad_input")
        room = lim - c
        g_ok = k_h <= a_h and a_h % k_h == 0
        r_ok = c <= 8192 or r >= 100000
        return {
            "task_id": tid,
            "status": "valid",
            "arch": ar,
            "ctx_rem": room,
            "gqa_ok": g_ok,
            "rope_ok": r_ok,
            "hdr_ok": room >= 0 and g_ok and r_ok,
        }

    def fn_check_guf_shd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f_txt = u.str_id(d["files_raw"], 210)
        s_txt = u.str_id(d["sums_raw"], 210)
        if f_txt is None or s_txt is None or any(ord(c) > 126 for c in f_txt) or any(ord(c) > 126 for c in s_txt):
            return u.inv(tid, "bad_input")
        h_ch = set("0123456789abcdef")
        p_ch = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-")
        def _chk_fn(nm):
            if not nm.endswith(".gguf") or len(nm) < 21:
                return None
            base = nm[:-5]
            if base[-9:-5] != "-of-" or base[-15] != "-":
                return None
            a_s, b_s, pre = base[-14:-9], base[-5:], base[:-15]
            if not u.digits(a_s) or not u.digits(b_s) or len(pre) < 1 or len(pre) > 24 or pre[0] == "-" or not set(pre).issubset(p_ch):
                return None
            a, b = int(a_s), int(b_s)
            if b < 1 or b > 12 or a < 1 or a > b:
                return None
            return pre, a, b
        fl = [r.strip() for r in f_txt.split(";")]
        sl = [r.strip() for r in s_txt.split(";")]
        if len(fl) < 1 or len(fl) > 12 or len(sl) < 1 or len(sl) > 12:
            return u.inv(tid, "bad_input")
        fdict = {}
        order = []
        p0, t0 = None, None
        for row in fl:
            eq = row.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            fn, h = row[:eq].strip(), row[eq + 1:].strip()
            info = _chk_fn(fn)
            if info is None or len(h) != 16 or not set(h).issubset(h_ch) or fn in fdict:
                return u.inv(tid, "bad_input")
            if p0 is None:
                p0, t0 = info[0], info[2]
            elif info[0] != p0 or info[2] != t0:
                return u.inv(tid, "bad_input")
            fdict[fn] = (info[1], h)
            order.append(info[1])
        sdict = {}
        for row in sl:
            eq = row.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            fn, h = row[:eq].strip(), row[eq + 1:].strip()
            if _chk_fn(fn) is None or len(h) != 16 or not set(h).issubset(h_ch) or fn in sdict:
                return u.inv(tid, "bad_input")
            sdict[fn] = h
        present_s = set(order)
        miss_idx = [i for i in range(1, t0 + 1) if i not in present_s]
        bad_idx = sorted(i for fn, (i, h) in fdict.items() if sdict.get(fn) != h)
        ord_ok = all(order[j] < order[j + 1] for j in range(len(order) - 1))
        return {
            "task_id": tid,
            "status": "valid",
            "expected_shards": t0,
            "present_shards": len(order),
            "missing_indices": miss_idx,
            "bad_sha_indices": bad_idx,
            "in_order": ord_ok,
            "shd_ok": len(miss_idx) == 0 and len(bad_idx) == 0 and ord_ok,
        }

    CHECK_FNS = {
        "sec-eval-seed-variance-stats": fn_check_sed_var,
        "sec-fewshot-example-budget": fn_check_few_bgt,
        "sec-flash-attn-arch-check": fn_check_fa_arch,
        "sec-gguf-header-kv-inspect": fn_check_guf_hdr,
        "sec-gguf-split-shard-verify": fn_check_guf_shd,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "qnt_bpw": "sec-gguf-tensor-quant-mix",
        "grd_pii": "sec-guardrail-regex-pii-rules",
        "hf_card": "sec-hf-dataset-card-readme",
        "sft_hdr": "sec-hf-safetensors-header-chk",
        "hf_cgc": "sec-huggingface-hub-cache-gc",
    }

    def fn_check_qnt_bpw(tid, d, u):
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
        b = u.int_in(d["tot_bit"], 1, 10**12)
        p = u.int_in(d["tot_prm"], 1, 10**11)
        m = u.int_in(d["max_bpw"], 100, 3200)
        e = u.int_in(d["emb_ok"], 0, 1)
        if any(x is None for x in (b, p, m, e)):
            return u.inv(tid, "bad_input")
        val = rhe(b * 100, p)
        return {
            "task_id": tid,
            "status": "valid",
            "bpw_x100": val,
            "mix_ok": not (val > m) and (e > 0),
        }

    def fn_check_grd_pii(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        floor_t = u.int_in(d["min_thr_bps"], 0, 10000)
        txt = d["policy_yaml"]
        if floor_t is None or type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        for ch in body:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        def _chk_rx(rx):
            if len(rx) < 1 or len(rx) > 120:
                return False
            p_depth = 0
            q_stack = []
            in_brk = False
            brk_cnt = 0
            b_depth = 0
            esc = False
            last_q = False
            n = len(rx)
            for idx in range(n):
                c = rx[idx]
                if esc:
                    esc = False
                    last_q = False
                    if in_brk:
                        brk_cnt += 1
                    continue
                if c == "\\":
                    esc = True
                    continue
                if in_brk:
                    if c == "]":
                        if brk_cnt < 1:
                            return False
                        in_brk = False
                        last_q = False
                    else:
                        brk_cnt += 1
                    continue
                if c == "[":
                    in_brk = True
                    brk_cnt = 0
                    last_q = False
                elif c == "]":
                    return False
                elif c == "(":
                    p_depth += 1
                    q_stack.append(False)
                    last_q = False
                elif c == ")":
                    if p_depth < 1 or (idx > 0 and rx[idx - 1] == "("):
                        return False
                    p_depth -= 1
                    nested = q_stack.pop()
                    if nested and idx + 1 < n and rx[idx + 1] in "+*{":
                        return False
                    last_q = False
                elif c == "{":
                    b_depth += 1
                    cl = rx.find("}", idx + 1)
                    if cl <= idx + 1:
                        return False
                    seg = rx[idx + 1:cl]
                    ps = seg.split(",")
                    if len(ps) > 2 or not u.digits(ps[0]) or (len(ps) == 2 and ps[1] and not u.digits(ps[1])):
                        return False
                    if q_stack:
                        q_stack[-1] = True
                    last_q = True
                elif c == "}":
                    b_depth -= 1
                    if b_depth < 0:
                        return False
                elif c in "+*":
                    if idx == 0 or last_q:
                        return False
                    if q_stack:
                        q_stack[-1] = True
                    last_q = True
                else:
                    last_q = False
            return (not esc) and (not in_brk) and p_depth == 0 and b_depth == 0
        items = [p.strip() for p in body.split(";")]
        if len(items) < 1 or len(items) > 30:
            return u.inv(tid, "bad_input")
        r_seen = set()
        bad_l, low_l = [], []
        for it in items:
            if not it:
                return u.inv(tid, "bad_input")
            bits = it.split("|")
            if len(bits) != 4:
                return u.inv(tid, "bad_input")
            rd = {}
            for b in bits:
                pos = b.find("=")
                if pos <= 0:
                    return u.inv(tid, "bad_input")
                kk, vv = b[:pos].strip(), b[pos + 1:].strip()
                if not kk or not vv or kk in rd:
                    return u.inv(tid, "bad_input")
                rd[kk] = vv
            if set(rd) != {"id", "pat", "thr_bps", "action"}:
                return u.inv(tid, "bad_input")
            r_id, rx, thr_s, act = rd["id"], rd["pat"], rd["thr_bps"], rd["action"]
            if len(r_id) > 40 or r_id in r_seen or any(not (c.isalnum() or c in "_-") for c in r_id):
                return u.inv(tid, "bad_input")
            if act not in ("block", "redact", "warn") or not u.digits(thr_s):
                return u.inv(tid, "bad_input")
            thr = int(thr_s)
            if thr > 10000:
                return u.inv(tid, "bad_input")
            r_seen.add(r_id)
            if not _chk_rx(rx):
                bad_l.append(r_id)
            if thr < floor_t:
                low_l.append(r_id)
        bad_l.sort()
        low_l.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(r_seen),
            "bad_patterns": bad_l,
            "low_thr_rules": low_l,
            "grd_ok": len(bad_l) == 0 and len(low_l) == 0,
        }

    def fn_check_hf_card(tid, d, u):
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
        txt = d["stats_spec"]
        if type(txt) is not str or not txt.isascii() or "\n" in txt or "\r" in txt:
            return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        for ch in body:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        cfg = {}
        for seg in body.split(";"):
            ent = seg.strip()
            idx = ent.find("=")
            if not ent or idx <= 0:
                return u.inv(tid, "bad_input")
            kk, vv = ent[:idx].strip(), ent[idx + 1:].strip()
            if not kk or not vv or kk in cfg:
                return u.inv(tid, "bad_input")
            cfg[kk] = vv
        if set(cfg) != {"dataset", "license", "lang", "splits"}:
            return u.inv(tid, "bad_input")
        dsn, lc, lg = cfg["dataset"], cfg["license"], cfg["lang"]
        if len(dsn) > 64 or any(not (c.isalnum() or c in "_-/.") for c in dsn):
            return u.inv(tid, "bad_input")
        if lc not in ("apache-2.0", "mit", "cc-by-4.0", "cc0-1.0", "bsd-3-clause"):
            return u.inv(tid, "bad_input")
        if len(lg) < 2 or len(lg) > 3 or any(not ("a" <= c <= "z") for c in lg):
            return u.inv(tid, "bad_input")
        splits = {}
        for item in cfg["splits"].split(","):
            it = item.strip()
            pos = it.find("=")
            if pos <= 0:
                return u.inv(tid, "bad_input")
            nm, cnt_s = it[:pos].strip(), it[pos + 1:].strip()
            if nm not in ("train", "validation", "test") or nm in splits or not u.digits(cnt_s):
                return u.inv(tid, "bad_input")
            cnt = int(cnt_s)
            if cnt > 10**8:
                return u.inv(tid, "bad_input")
            splits[nm] = cnt
        total = sum(splits.values())
        if not splits or total < 1:
            return u.inv(tid, "bad_input")
        t_cnt = splits.get("test", 0)
        pct = rhe(t_cnt * 10000, total)
        sp_str = ",".join(f"{k}:{splits[k]}" for k in sorted(splits))
        return {
            "task_id": tid,
            "status": "valid",
            "split_count": len(splits),
            "total_rows": total,
            "test_bps": pct,
            "card_ok": (splits.get("train", 0) > 0) and (t_cnt > 0),
            "readme_yaml": f"---;license={lc};language={lg};dataset={dsn};splits={sp_str};---",
        }

    def fn_check_sft_hdr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["shd_tot"], 1, 200)
        o = u.int_in(d["shd_ok"], 0, 200)
        s = u.int_in(d["prm_sum"], 1, 10**12)
        e = u.int_in(d["prm_exp"], 1, 10**12)
        if any(x is None for x in (t, o, s, e)) or o > t:
            return u.inv(tid, "bad_input")
        rem = t - o
        df = s - e
        return {
            "task_id": tid,
            "status": "valid",
            "shd_gap": rem,
            "prm_dif": df,
            "sft_ok": not (rem >= 1) and abs(df) < 1,
        }

    def fn_check_hf_cgc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tot_mb"], 1, 10**7)
        s = u.int_in(d["stl_mb"], 0, 10**7)
        p = u.int_in(d["pin_mb"], 0, 10**7)
        m = u.int_in(d["min_sav"], 1, 10**7)
        if any(x is None for x in (t, s, p, m)) or (s + p) > t:
            return u.inv(tid, "bad_input")
        keep = t - s
        return {
            "task_id": tid,
            "status": "valid",
            "aft_mb": keep,
            "rec_mb": s,
            "gc_run": not (s < m),
        }

    CHECK_FNS = {
        "sec-gguf-tensor-quant-mix": fn_check_qnt_bpw,
        "sec-guardrail-regex-pii-rules": fn_check_grd_pii,
        "sec-hf-dataset-card-readme": fn_check_hf_card,
        "sec-hf-safetensors-header-chk": fn_check_sft_hdr,
        "sec-huggingface-hub-cache-gc": fn_check_hf_cgc,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "lscpu & numactl topology dump to optimal llama-cli thread plan": "sec-cpu-numa-thread-pin",
  "Driver, CUDA, PyTorch & llama.cpp versions to ABI verdict": "sec-cuda-compat-matrix-check",
  "DeepSpeed ds_config.json to batch-math & ZeRO stage lint": "sec-deepspeed-zero-json-lint",
  "Teacher distillation session JSONL to token & cent rollup": "sec-distill-budget-token-audit",
  "DPO preference JSONL to identical-pair & length-bias audit": "sec-dpo-preference-pair-lint",
  "DVC dvc.yaml + dvc.lock to acyclic stage DAG & hash drift": "sec-dvc-pipeline-yaml-lint",
  "Failed eval cases JSONL + checker FIX diagnostics to Pareto map": "sec-eval-failure-cluster-map",
  "Per-case eval trace JSONL to p50/p95/p99 latency & retry stats": "sec-eval-latency-toks-rollup",
  "Main baseline eval JSON vs PR eval JSON to zero-regression gate": "sec-eval-regression-gate",
  "Multi-seed eval JSONs to per-seed pass/fail & zero-fail gate": "sec-eval-seed-variance-stats",
  "System prompt + few-shot examples + ctx limit to token budget": "sec-fewshot-example-budget",
  "GPU SM compute-capability table to FlashAttention & FP8 check": "sec-flash-attn-arch-check",
  "GGUF header metadata JSON to arch, context & rope check": "sec-gguf-header-kv-inspect",
  "Split GGUF file list (00001-of-N) + SHA256SUMS to shard audit": "sec-gguf-split-shard-verify",
  "llama-quantize layer tensor summary to bits-per-weight math": "sec-gguf-tensor-quant-mix",
  "LLM guardrail policy YAML to regex compile & threshold bounds": "sec-guardrail-regex-pii-rules",
  "Dataset split stats JSON to valid HuggingFace README YAML": "sec-hf-dataset-card-readme",
  "model.safetensors.index.json to shard & param-sum audit": "sec-hf-safetensors-header-chk",
  "~/.cache/huggingface/hub tree dump to stale-rev reclaim plan": "sec-huggingface-hub-cache-gc"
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
