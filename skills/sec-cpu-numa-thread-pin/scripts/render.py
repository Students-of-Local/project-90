#!/usr/bin/env python3
"""Deterministic renderer for sec-cpu-numa-thread-pin."""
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

    def fn_render_cpu_pin(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["topo_raw"], 210)
        tr = u.int_in(d["thr_req"], 1, 512)
        if raw is None or tr is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if "smt" not in kv or kv["smt"] not in ("1", "2"):
            return u.inv(tid, "bad_input")
        smt = int(kv["smt"])
        nodes = {}
        used_cpus = set()
        for k, v in kv.items():
            if k == "smt":
                continue
            if not k.startswith("node") or len(k) != 5 or not ("0" <= k[4] <= "7"):
                return u.inv(tid, "bad_input")
            nid = int(k[4])
            ncpus = set()
            for tok in v.split(","):
                t = tok.strip()
                if not t:
                    return u.inv(tid, "bad_input")
                if "-" in t:
                    parts = t.split("-")
                    if len(parts) != 2:
                        return u.inv(tid, "bad_input")
                    a_s, b_s = parts[0].strip(), parts[1].strip()
                    if not u.digits(a_s) or not u.digits(b_s) or (len(a_s) > 1 and a_s[0] == "0") or (len(b_s) > 1 and b_s[0] == "0"):
                        return u.inv(tid, "bad_input")
                    a, b = int(a_s), int(b_s)
                    if a > b or b > 511:
                        return u.inv(tid, "bad_input")
                    for c in range(a, b + 1):
                        if c in used_cpus or c in ncpus:
                            return u.inv(tid, "bad_input")
                        ncpus.add(c)
                else:
                    if not u.digits(t) or (len(t) > 1 and t[0] == "0"):
                        return u.inv(tid, "bad_input")
                    c = int(t)
                    if c > 511 or c in used_cpus or c in ncpus:
                        return u.inv(tid, "bad_input")
                    ncpus.add(c)
            if not ncpus or (len(ncpus) % smt) != 0:
                return u.inv(tid, "bad_input")
            used_cpus |= ncpus
            nodes[nid] = len(ncpus) // smt
        if not nodes:
            return u.inv(tid, "bad_input")
        phys = sum(nodes.values())
        best_nid = min(nodes.keys(), key=lambda nid: (-nodes[nid], nid))
        max_nc = nodes[best_nid]
        min_nc = min(nodes.values())
        sfit = tr <= max_nc
        if sfit:
            argv = ["numactl", "--cpunodebind=" + str(best_nid), "--membind=" + str(best_nid), "llama-cli", "-t", str(tr)]
        else:
            argv = ["llama-cli", "-t", str(min(tr, phys)), "--numa", "distribute"]
        return {
            "task_id": tid,
            "status": "valid",
            "node_count": len(nodes),
            "phys_cores": phys,
            "min_node_cores": min_nc,
            "single_node_fit": sfit,
            "llama_argv": argv,
            "pin_ok": (tr <= phys) and (sfit or len(nodes) == 1),
        }

    def fn_render_cud_abi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dv = u.int_in(d["drv_ver"], 400, 999)
        md = u.int_in(d["min_drv"], 400, 999)
        cm = u.int_in(d["cud_maj"], 10, 20)
        pc = u.int_in(d["pt_cud"], 10, 20)
        if None in (dv, md, cm, pc):
            return u.inv(tid, "bad_input")
        head = dv - md
        return {
            "task_id": tid,
            "status": "valid",
            "drv_gap": max(0, md - dv),
            "abi_ok": head >= 0 and cm == pc,
        }

    def fn_render_dsp_zro(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["ds_raw"], 210)
        gc = u.int_in(d["gpu_cnt"], 1, 1024)
        if raw is None or gc is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        req_k = {"train_batch_size", "micro_batch", "grad_accum", "zero_stage", "dtype"}
        opt_k = req_k | {"offload"}
        if not req_k.issubset(kv) or not set(kv).issubset(opt_k):
            return u.inv(tid, "bad_input")
        def _pos(s, lo, hi):
            if not u.digits(s) or (len(s) > 1 and s[0] == "0"):
                return None
            val = int(s)
            return val if lo <= val <= hi else None
        tb = _pos(kv["train_batch_size"], 1, 100000)
        mb = _pos(kv["micro_batch"], 1, 4096)
        ga = _pos(kv["grad_accum"], 1, 1024)
        zs = _pos(kv["zero_stage"], 0, 3)
        dt = kv["dtype"]
        of = kv.get("offload", "none")
        if None in (tb, mb, ga, zs) or dt not in ("fp16", "bf16", "fp32") or of not in ("none", "cpu", "nvme"):
            return u.inv(tid, "bad_input")
        eff = mb * ga * gc
        bm = eff == tb
        ook = (of == "none") or (of == "cpu" and zs >= 2) or (of == "nvme" and zs == 3)
        return {
            "task_id": tid,
            "status": "valid",
            "eff_bsz": eff,
            "zero_stage": zs,
            "batch_match": bm,
            "offload_ok": ook,
            "ds_ok": bm and ook and (dt in ("fp16", "bf16")),
        }

    def fn_render_dst_bgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ti = u.int_in(d["tok_in"], 1, 10**8)
        to = u.int_in(d["tok_out"], 0, 10**8)
        cc = u.int_in(d["cts_cap"], 1, 10**8)
        rc = u.int_in(d["rate_ct"], 1, 100000)
        if None in (ti, to, cc, rc):
            return u.inv(tid, "bad_input")
        tot = ti + to
        cost = u.div_he(tot * rc, 1000000)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_tok": tot,
            "cst_cts": cost,
            "bgt_ok": cost <= cc,
        }

    def fn_render_dpo_lnt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["pairs_raw"], 210)
        if raw is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.split(";")]
        if not (1 <= len(rows) <= 10):
            return u.inv(tid, "bad_input")
        seen = set()
        ident = []
        ch_tot = 0
        rj_tot = 0
        for row in rows:
            parts = row.split("|")
            if len(parts) != 3:
                return u.inv(tid, "bad_input")
            pid, ch, rj = parts[0].strip(), parts[1].strip(), parts[2].strip()
            if not (1 <= len(pid) <= 16) or pid in seen or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in pid):
                return u.inv(tid, "bad_input")
            if not (1 <= len(ch) <= 80) or not (1 <= len(rj) <= 80):
                return u.inv(tid, "bad_input")
            seen.add(pid)
            ch_tot += len(ch)
            rj_tot += len(rj)
            if ch == rj:
                ident.append(pid)
        ident.sort()
        rat = u.div_he(ch_tot * 100, rj_tot)
        return {
            "task_id": tid,
            "status": "valid",
            "pair_count": len(rows),
            "identical_ids": ident,
            "chosen_chars": ch_tot,
            "rejected_chars": rj_tot,
            "len_ratio_x100": rat,
            "dpo_ok": (len(ident) == 0) and (70 <= rat <= 140),
        }

    RENDER_FNS = {
        "sec-cpu-numa-thread-pin": fn_render_cpu_pin,
        "sec-cuda-compat-matrix-check": fn_render_cud_abi,
        "sec-deepspeed-zero-json-lint": fn_render_dsp_zro,
        "sec-distill-budget-token-audit": fn_render_dst_bgt,
        "sec-dpo-preference-pair-lint": fn_render_dpo_lnt,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "dvc_dag": "sec-dvc-pipeline-yaml-lint",
        "fl_cls": "sec-eval-failure-cluster-map",
        "lat_rlp": "sec-eval-latency-toks-rollup",
        "reg_gat": "sec-eval-regression-gate",
    }

    def fn_render_dvc_dag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        def _clean(v):
            if type(v) is not str or not v.isascii() or "\n" in v or "\r" in v:
                return None
            s = v.strip()
            if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
                return None
            return s
        def _is_hex(h):
            return 4 <= len(h) <= 16 and all(c in "0123456789abcdef" for c in h)
        ys = _clean(d["dvc_yaml"])
        ls = _clean(d["dvc_lock"])
        if ys is None or ls is None:
            return u.inv(tid, "bad_input")
        stages = {}
        out_owner = {}
        y_segs = [x.strip() for x in ys.split(";")]
        if not (1 <= len(y_segs) <= 20):
            return u.inv(tid, "bad_input")
        for seg in y_segs:
            if not seg:
                return u.inv(tid, "bad_input")
            cols = seg.split("|")
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            kv = {}
            for col in cols:
                if "=" not in col:
                    return u.inv(tid, "bad_input")
                k, v = col.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"stage", "deps", "outs", "hash"}:
                return u.inv(tid, "bad_input")
            sn, hx = kv["stage"], kv["hash"]
            if len(sn) > 40 or sn in stages or any(not (c.isalnum() or c in "_-") for c in sn) or not _is_hex(hx):
                return u.inv(tid, "bad_input")
            deps = [] if kv["deps"] == "none" else [p.strip() for p in kv["deps"].split(",")]
            outs = [p.strip() for p in kv["outs"].split(",")]
            if any(not p or any(c.isspace() for c in p) for p in deps) or not outs or any(not p or any(c.isspace() for c in p) for p in outs):
                return u.inv(tid, "bad_input")
            for op in outs:
                if op in out_owner:
                    return u.inv(tid, "bad_input")
                out_owner[op] = sn
            stages[sn] = (deps, outs, hx)
        lock_map = {}
        for seg in ls.split(";"):
            ent = seg.strip()
            if not ent:
                return u.inv(tid, "bad_input")
            cols = ent.split("|")
            if len(cols) != 2:
                return u.inv(tid, "bad_input")
            kv = {}
            for col in cols:
                if "=" not in col:
                    return u.inv(tid, "bad_input")
                k, v = col.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"stage", "hash"}:
                return u.inv(tid, "bad_input")
            sn, hx = kv["stage"], kv["hash"]
            if len(sn) > 40 or sn in lock_map or any(not (c.isalnum() or c in "_-") for c in sn) or not _is_hex(hx):
                return u.inv(tid, "bad_input")
            lock_map[sn] = hx
        adj = {sn: set() for sn in stages}
        indeg = {sn: 0 for sn in stages}
        for sn, (deps, _, _) in stages.items():
            for dp in deps:
                prod = out_owner.get(dp)
                if prod is not None and sn not in adj[prod]:
                    adj[prod].add(sn)
                    indeg[sn] += 1
        q = [sn for sn, dg in indeg.items() if dg == 0]
        vis = 0
        while q:
            cur = q.pop()
            vis += 1
            for nxt in adj[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    q.append(nxt)
        has_cyc = vis < len(stages)
        drifted = sorted(sn for sn, (_, _, hx) in stages.items() if lock_map.get(sn) != hx)
        extra_l = sum(1 for sn in lock_map if sn not in stages)
        return {
            "task_id": tid,
            "status": "valid",
            "stage_count": len(stages),
            "has_cycle": has_cyc,
            "drifted_stages": drifted,
            "dag_ok": (not has_cyc) and (not drifted) and (extra_l == 0),
        }

    def fn_render_fl_cls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["fails_raw"], 210)
        if raw is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        rows = [x.strip() for x in raw.split(";")]
        if not (1 <= len(rows) <= 15):
            return u.inv(tid, "bad_input")
        seen = set()
        counts = {}
        fix_n = 0
        for row in rows:
            cols = [p.strip() for p in row.split("|")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            cid, tag, hf = cols
            if not (1 <= len(cid) <= 20) or cid in seen or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in cid):
                return u.inv(tid, "bad_input")
            if not (2 <= len(tag) <= 24) or not ("a" <= tag[0] <= "z") or any(not (("a" <= c <= "z") or ("0" <= c <= "9") or c in "_-") for c in tag):
                return u.inv(tid, "bad_input")
            if hf not in ("0", "1"):
                return u.inv(tid, "bad_input")
            seen.add(cid)
            counts[tag] = counts.get(tag, 0) + 1
            if hf == "1":
                fix_n += 1
        tot = len(rows)
        top_tag = min(counts.keys(), key=lambda t: (-counts[t], t))
        top_cnt = counts[top_tag]
        tbps = u.div_he(top_cnt * 10000, tot)
        fbps = u.div_he(fix_n * 10000, tot)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_total": tot,
            "cluster_count": len(counts),
            "top_tag": top_tag,
            "top_count": top_cnt,
            "top_bps": tbps,
            "fix_bps": fbps,
            "pareto_hit": tbps >= 5000,
        }

    def fn_render_lat_rlp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        p5 = u.int_in(d["p50_ms"], 1, 600000)
        p9 = u.int_in(d["p95_ms"], 1, 600000)
        sl = u.int_in(d["sla_ms"], 1, 600000)
        rc = u.int_in(d["ret_cnt"], 0, 10000)
        if None in (p5, p9, sl, rc) or p9 < p5:
            return u.inv(tid, "bad_input")
        tail = p9 - p5
        return {
            "task_id": tid,
            "status": "valid",
            "tail_ms": tail,
            "sla_ok": p9 <= sl and rc == 0,
        }

    def fn_render_reg_gat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        br = u.str_id(d["base_raw"], 210)
        pr = u.str_id(d["pr_raw"], 210)
        if br is None or pr is None or any(ord(c) > 126 for c in br) or any(ord(c) > 126 for c in pr):
            return u.inv(tid, "bad_input")
        def _parse(s):
            out = {}
            rows = [x.strip() for x in s.split(";")]
            if not (1 <= len(rows) <= 15):
                return None
            for row in rows:
                if "=" not in row:
                    return None
                k, v = row.split("=", 1)
                k, v = k.strip(), v.strip()
                if not (1 <= len(k) <= 20) or k in out or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "_-") for c in k):
                    return None
                if v not in ("pass", "fail", "flake"):
                    return None
                out[k] = v
            return out
        bm = _parse(br)
        pm = _parse(pr)
        if bm is None or pm is None or set(bm) != set(pm):
            return u.inv(tid, "bad_input")
        bp = sum(1 for v in bm.values() if v == "pass")
        pp = sum(1 for v in pm.values() if v == "pass")
        regs = sorted(k for k in bm if bm[k] == "pass" and pm[k] != "pass")
        fixes = sorted(k for k in bm if bm[k] != "pass" and pm[k] == "pass")
        flks = sorted(k for k in pm if pm[k] == "flake")
        return {
            "task_id": tid,
            "status": "valid",
            "total_cases": len(bm),
            "base_pass": bp,
            "pr_pass": pp,
            "regressions": regs,
            "fixes": fixes,
            "flake_ids": flks,
            "gate_ok": (not regs) and (not flks),
        }

    RENDER_FNS = {
        "sec-dvc-pipeline-yaml-lint": fn_render_dvc_dag,
        "sec-eval-failure-cluster-map": fn_render_fl_cls,
        "sec-eval-latency-toks-rollup": fn_render_lat_rlp,
        "sec-eval-regression-gate": fn_render_reg_gat,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "sed_var": "sec-eval-seed-variance-stats",
        "few_bgt": "sec-fewshot-example-budget",
        "fa_arch": "sec-flash-attn-arch-check",
        "guf_hdr": "sec-gguf-header-kv-inspect",
        "guf_shd": "sec-gguf-split-shard-verify",
    }

    def fn_render_sed_var(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        s1 = u.int_in(d["s1_pas"], 0, 10000)
        s2 = u.int_in(d["s2_pas"], 0, 10000)
        s3 = u.int_in(d["s3_pas"], 0, 10000)
        tc = u.int_in(d["tot_cas"], 1, 10000)
        if None in (s1, s2, s3, tc) or s1 > tc or s2 > tc or s3 > tc:
            return u.inv(tid, "bad_input")
        fl = (tc - s1) + (tc - s2) + (tc - s3)
        spr = max(s1, s2, s3) - min(s1, s2, s3)
        return {
            "task_id": tid,
            "status": "valid",
            "tot_fl": fl,
            "spr_cnt": spr,
            "zero_fl": fl == 0,
        }

    def fn_render_few_bgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sys_tok"], 1, 65536)
        ec = u.int_in(d["ex_cnt"], 0, 200)
        et = u.int_in(d["ex_tok"], 1, 16384)
        cl = u.int_in(d["ctx_lim"], 256, 262144)
        if None in (st, ec, et, cl):
            return u.inv(tid, "bad_input")
        tot = st + ec * et
        rem = cl - tot
        return {
            "task_id": tid,
            "status": "valid",
            "use_tok": tot,
            "rem_tok": rem,
            "fits": rem >= 0,
        }

    def fn_render_fa_arch(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sv = u.int_in(d["sm_ver"], 50, 150)
        fm = u.int_in(d["fa_min"], 50, 150)
        f8 = u.int_in(d["fp8_min"], 50, 150)
        bf = u.int_in(d["bf16_ok"], 0, 1)
        if None in (sv, fm, f8, bf):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "fa_ok": sv >= fm and bf == 1,
            "fp8_ok": sv >= f8,
        }

    def fn_render_guf_hdr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["kv_raw"], 210)
        mc = u.int_in(d["max_ctx"], 128, 262144)
        if raw is None or mc is None or any(ord(c) > 126 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.split(";"):
            p = seg.strip()
            if not p or "=" not in p:
                return u.inv(tid, "bad_input")
            k, v = p.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv) != {"arch", "ctx_len", "rope_base", "kv_heads", "attn_heads"}:
            return u.inv(tid, "bad_input")
        arch = kv["arch"]
        if arch not in ("llama", "qwen2", "lfm2", "gemma2", "mistral", "phi3"):
            return u.inv(tid, "bad_input")
        def _num(s, lo, hi):
            if not u.digits(s) or (len(s) > 1 and s[0] == "0"):
                return None
            val = int(s)
            return val if lo <= val <= hi else None
        cl = _num(kv["ctx_len"], 128, 262144)
        rb = _num(kv["rope_base"], 10000, 10000000)
        kh = _num(kv["kv_heads"], 1, 128)
        ah = _num(kv["attn_heads"], 1, 128)
        if None in (cl, rb, kh, ah):
            return u.inv(tid, "bad_input")
        rem = mc - cl
        gqa = (kh <= ah) and ((ah % kh) == 0)
        rop = (cl <= 8192) or (rb >= 100000)
        return {
            "task_id": tid,
            "status": "valid",
            "arch": arch,
            "ctx_rem": rem,
            "gqa_ok": gqa,
            "rope_ok": rop,
            "hdr_ok": (rem >= 0) and gqa and rop,
        }

    def fn_render_guf_shd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        fr = u.str_id(d["files_raw"], 210)
        sr = u.str_id(d["sums_raw"], 210)
        if fr is None or sr is None or any(ord(c) > 126 for c in fr) or any(ord(c) > 126 for c in sr):
            return u.inv(tid, "bad_input")
        hex_l = "0123456789abcdef"
        def _parse_fname(fn):
            if not fn.endswith(".gguf"):
                return None
            stem = fn[:-5]
            # expect <prefix>-<idx5>-of-<tot5>
            if len(stem) < 16 or stem[-9:-5] != "-of-":
                return None
            tot_s = stem[-5:]
            idx_s = stem[-14:-9]
            if stem[-15] != "-" or not u.digits(idx_s) or not u.digits(tot_s):
                return None
            pfx = stem[:-15]
            if not (1 <= len(pfx) <= 24) or pfx[0] == "-" or any(not (("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9") or c in "._-") for c in pfx):
                return None
            idx, tot = int(idx_s), int(tot_s)
            if not (1 <= tot <= 12) or not (1 <= idx <= tot):
                return None
            return pfx, idx, tot
        f_rows = [x.strip() for x in fr.split(";")]
        s_rows = [x.strip() for x in sr.split(";")]
        if not (1 <= len(f_rows) <= 12) or not (1 <= len(s_rows) <= 12):
            return u.inv(tid, "bad_input")
        f_map = {}
        idxs = []
        pfx_ref = None
        tot_ref = None
        for row in f_rows:
            if "=" not in row:
                return u.inv(tid, "bad_input")
            fn, hx = row.split("=", 1)
            fn, hx = fn.strip(), hx.strip()
            parsed = _parse_fname(fn)
            if parsed is None or len(hx) != 16 or any(c not in hex_l for c in hx) or fn in f_map:
                return u.inv(tid, "bad_input")
            pfx, idx, tot = parsed
            if pfx_ref is None:
                pfx_ref, tot_ref = pfx, tot
            elif pfx != pfx_ref or tot != tot_ref:
                return u.inv(tid, "bad_input")
            f_map[fn] = (idx, hx)
            idxs.append(idx)
        s_map = {}
        for row in s_rows:
            if "=" not in row:
                return u.inv(tid, "bad_input")
            fn, hx = row.split("=", 1)
            fn, hx = fn.strip(), hx.strip()
            if _parse_fname(fn) is None or len(hx) != 16 or any(c not in hex_l for c in hx) or fn in s_map:
                return u.inv(tid, "bad_input")
            s_map[fn] = hx
        miss_i = [i for i in range(1, tot_ref + 1) if i not in idxs]
        bad_i = sorted(idx for fn, (idx, hx) in f_map.items() if s_map.get(fn) != hx)
        in_ord = idxs == sorted(idxs)
        return {
            "task_id": tid,
            "status": "valid",
            "expected_shards": tot_ref,
            "present_shards": len(idxs),
            "missing_indices": miss_i,
            "bad_sha_indices": bad_i,
            "in_order": in_ord,
            "shd_ok": (not miss_i) and (not bad_i) and in_ord,
        }

    RENDER_FNS = {
        "sec-eval-seed-variance-stats": fn_render_sed_var,
        "sec-fewshot-example-budget": fn_render_few_bgt,
        "sec-flash-attn-arch-check": fn_render_fa_arch,
        "sec-gguf-header-kv-inspect": fn_render_guf_hdr,
        "sec-gguf-split-shard-verify": fn_render_guf_shd,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "qnt_bpw": "sec-gguf-tensor-quant-mix",
        "grd_pii": "sec-guardrail-regex-pii-rules",
        "hf_card": "sec-hf-dataset-card-readme",
        "sft_hdr": "sec-hf-safetensors-header-chk",
        "hf_cgc": "sec-huggingface-hub-cache-gc",
    }

    def fn_render_qnt_bpw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["tot_bit"], 1, 10**12)
        tp = u.int_in(d["tot_prm"], 1, 10**11)
        mb = u.int_in(d["max_bpw"], 100, 3200)
        eo = u.int_in(d["emb_ok"], 0, 1)
        if None in (tb, tp, mb, eo):
            return u.inv(tid, "bad_input")
        bpw = u.div_he(tb * 100, tp)
        return {
            "task_id": tid,
            "status": "valid",
            "bpw_x100": bpw,
            "mix_ok": bpw <= mb and eo == 1,
        }

    def fn_render_grd_pii(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mb = u.int_in(d["min_thr_bps"], 0, 10000)
        raw = d["policy_yaml"]
        if mb is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
            return u.inv(tid, "bad_input")
        def _pat_ok(pat):
            if not pat or len(pat) > 120:
                return False
            stack = []
            in_cls = False
            cls_len = 0
            grp_has_quant = []
            esc = False
            prev_q = False
            for i, ch in enumerate(pat):
                if esc:
                    esc = False
                    prev_q = False
                    if in_cls:
                        cls_len += 1
                    continue
                if ch == "\\":
                    esc = True
                    continue
                if in_cls:
                    if ch == "]":
                        if cls_len == 0:
                            return False
                        in_cls = False
                        prev_q = False
                    else:
                        cls_len += 1
                    continue
                if ch == "[":
                    in_cls = True
                    cls_len = 0
                    prev_q = False
                elif ch == "]":
                    return False
                elif ch == "(":
                    stack.append("(")
                    grp_has_quant.append(False)
                    prev_q = False
                elif ch == ")":
                    if not stack or stack[-1] != "(":
                        return False
                    if i > 0 and pat[i - 1] == "(":
                        return False
                    stack.pop()
                    had_q = grp_has_quant.pop()
                    if had_q and i + 1 < len(pat) and pat[i + 1] in "+*{":
                        return False
                    prev_q = False
                elif ch == "{":
                    end_b = pat.find("}", i + 1)
                    if end_b <= i + 1:
                        return False
                    inner = pat[i + 1:end_b]
                    parts = inner.split(",")
                    if len(parts) > 2 or not u.digits(parts[0]) or (len(parts) == 2 and parts[1] and not u.digits(parts[1])):
                        return False
                    if grp_has_quant:
                        grp_has_quant[-1] = True
                    prev_q = True
                elif ch == "}":
                    pass
                elif ch in "+*":
                    if i == 0 or prev_q:
                        return False
                    if grp_has_quant:
                        grp_has_quant[-1] = True
                    prev_q = True
                else:
                    prev_q = False
            if esc or in_cls or stack:
                return False
            # Verify brace balance outside char classes
            bd = 0
            ic = False
            es = False
            for ch in pat:
                if es:
                    es = False
                    continue
                if ch == "\\":
                    es = True
                    continue
                if ic:
                    if ch == "]":
                        ic = False
                    continue
                if ch == "[":
                    ic = True
                elif ch == "{":
                    bd += 1
                elif ch == "}":
                    bd -= 1
                    if bd < 0:
                        return False
            return bd == 0
        segs = [x.strip() for x in s.split(";")]
        if not (1 <= len(segs) <= 30):
            return u.inv(tid, "bad_input")
        seen = set()
        bad_p = []
        low_t = []
        for seg in segs:
            if not seg:
                return u.inv(tid, "bad_input")
            cols = seg.split("|")
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            kv = {}
            for col in cols:
                if "=" not in col:
                    return u.inv(tid, "bad_input")
                k, v = col.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or k in kv:
                    return u.inv(tid, "bad_input")
                kv[k] = v
            if set(kv.keys()) != {"id", "pat", "thr_bps", "action"}:
                return u.inv(tid, "bad_input")
            rid, pat, tb_s, act = kv["id"], kv["pat"], kv["thr_bps"], kv["action"]
            if len(rid) > 40 or rid in seen or any(not (c.isalnum() or c in "_-") for c in rid):
                return u.inv(tid, "bad_input")
            if act not in ("block", "redact", "warn") or not u.digits(tb_s):
                return u.inv(tid, "bad_input")
            tb = int(tb_s)
            if tb > 10000:
                return u.inv(tid, "bad_input")
            seen.add(rid)
            if not _pat_ok(pat):
                bad_p.append(rid)
            if tb < mb:
                low_t.append(rid)
        bad_p.sort()
        low_t.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "rule_count": len(seen),
            "bad_patterns": bad_p,
            "low_thr_rules": low_t,
            "grd_ok": (not bad_p) and (not low_t),
        }

    def fn_render_hf_card(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["stats_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in s.split(";"):
            ent = seg.strip()
            if not ent or "=" not in ent:
                return u.inv(tid, "bad_input")
            k, v = ent.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"dataset", "license", "lang", "splits"}:
            return u.inv(tid, "bad_input")
        ds, lic, lang = kv["dataset"], kv["license"], kv["lang"]
        if len(ds) > 64 or any(not (c.isalnum() or c in "_-/.") for c in ds):
            return u.inv(tid, "bad_input")
        if lic not in ("apache-2.0", "mit", "cc-by-4.0", "cc0-1.0", "bsd-3-clause"):
            return u.inv(tid, "bad_input")
        if not (2 <= len(lang) <= 3 and all("a" <= c <= "z" for c in lang)):
            return u.inv(tid, "bad_input")
        sp_map = {}
        for tok in kv["splits"].split(","):
            p = tok.strip()
            if "=" not in p:
                return u.inv(tid, "bad_input")
            sn, rc = p.split("=", 1)
            sn, rc = sn.strip(), rc.strip()
            if sn not in ("train", "validation", "test") or sn in sp_map or not u.digits(rc):
                return u.inv(tid, "bad_input")
            rv = int(rc)
            if rv > 10**8:
                return u.inv(tid, "bad_input")
            sp_map[sn] = rv
        tot = sum(sp_map.values())
        if not sp_map or tot < 1:
            return u.inv(tid, "bad_input")
        ts_r = sp_map.get("test", 0)
        tbps = u.div_he(ts_r * 10000, tot)
        sp_fmt = ",".join(f"{k}:{sp_map[k]}" for k in sorted(sp_map))
        return {
            "task_id": tid,
            "status": "valid",
            "split_count": len(sp_map),
            "total_rows": tot,
            "test_bps": tbps,
            "card_ok": sp_map.get("train", 0) >= 1 and ts_r >= 1,
            "readme_yaml": f"---;license={lic};language={lang};dataset={ds};splits={sp_fmt};---",
        }

    def fn_render_sft_hdr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["shd_tot"], 1, 200)
        so = u.int_in(d["shd_ok"], 0, 200)
        ps = u.int_in(d["prm_sum"], 1, 10**12)
        pe = u.int_in(d["prm_exp"], 1, 10**12)
        if None in (st, so, ps, pe) or so > st:
            return u.inv(tid, "bad_input")
        sg = st - so
        pd = ps - pe
        return {
            "task_id": tid,
            "status": "valid",
            "shd_gap": sg,
            "prm_dif": pd,
            "sft_ok": sg == 0 and pd == 0,
        }

    def fn_render_hf_cgc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tm = u.int_in(d["tot_mb"], 1, 10**7)
        sm = u.int_in(d["stl_mb"], 0, 10**7)
        pm = u.int_in(d["pin_mb"], 0, 10**7)
        ms = u.int_in(d["min_sav"], 1, 10**7)
        if None in (tm, sm, pm, ms) or sm + pm > tm:
            return u.inv(tid, "bad_input")
        aft = tm - sm
        return {
            "task_id": tid,
            "status": "valid",
            "aft_mb": aft,
            "rec_mb": sm,
            "gc_run": sm >= ms,
        }

    RENDER_FNS = {
        "sec-gguf-tensor-quant-mix": fn_render_qnt_bpw,
        "sec-guardrail-regex-pii-rules": fn_render_grd_pii,
        "sec-hf-dataset-card-readme": fn_render_hf_card,
        "sec-hf-safetensors-header-chk": fn_render_sft_hdr,
        "sec-huggingface-hub-cache-gc": fn_render_hf_cgc,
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
