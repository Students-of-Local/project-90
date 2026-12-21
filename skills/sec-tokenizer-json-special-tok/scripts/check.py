#!/usr/bin/env python3
"""Clean-room independent verifier for sec-tokenizer-json-special-tok."""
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
  "gov-np-church-facility-rental-tie": "gov-np-church-facility-rental-tie",
  "gov-np-civic-orchestra-rehearsal": "gov-np-civic-orchestra-rehearsal",
  "gov-np-rent-utility-assist-gate": "gov-np-rent-utility-assist-gate",
  "gov-np-roberts-rules-agenda-plan": "gov-np-roberts-rules-agenda-plan",
  "gov-np-vita-legal-clinic-matcher": "gov-np-vita-legal-clinic-matcher",
  "gov-np-vol-fire-ems-losap-points": "gov-np-vol-fire-ems-losap-points",
  "grant-budget-indirect-tie": "grant-budget-indirect-tie",
  "grant-reporting-milestone": "grant-reporting-milestone",
  "sec-tokenizer-json-special-tok": "sec-tokenizer-json-special-tok",
  "sec-tool-trace-sft-validate": "sec-tool-trace-sft-validate",
  "sec-triton-model-config-pbtxt": "sec-triton-model-config-pbtxt",
  "sec-tts-kokoro-piper-bench": "sec-tts-kokoro-piper-bench",
  "sec-vector-db-qdrant-schema": "sec-vector-db-qdrant-schema",
  "sec-vllm-kv-block-budget": "sec-vllm-kv-block-budget",
  "sec-vllm-prometheus-slo": "sec-vllm-prometheus-slo",
  "sec-vram-multi-gpu-split": "sec-vram-multi-gpu-split",
  "sec-yolo-coco-bbox-validate": "sec-yolo-coco-bbox-validate",
  "skill-frontmatter-lint": "skill-frontmatter-lint",
  "synthetic-seed-dedupe": "synthetic-seed-dedupe",
  "tool-call-schema-validate": "tool-call-schema-validate"
}
REQ_FIELDS = {
  "gov-np-church-facility-rental-tie": [
    "hours_n",
    "rate_usd",
    "cust_usd"
  ],
  "gov-np-civic-orchestra-rehearsal": [
    "seats_n",
    "present_n",
    "parts_ok"
  ],
  "gov-np-rent-utility-assist-gate": [
    "req_usd",
    "cap_usd",
    "docs_ok"
  ],
  "gov-np-roberts-rules-agenda-plan": [
    "items_n",
    "alloc_min",
    "limit_min"
  ],
  "gov-np-vita-legal-clinic-matcher": [
    "clients_n",
    "vol_slots",
    "cert_vols"
  ],
  "gov-np-vol-fire-ems-losap-points": [
    "call_pts",
    "drill_pts",
    "duty_pts"
  ],
  "grant-budget-indirect-tie": [
    "direct_usd",
    "ind_bps",
    "match_usd"
  ],
  "grant-reporting-milestone": [
    "grant_id",
    "award_date",
    "milestones"
  ],
  "sec-tokenizer-json-special-tok": [
    "vocab_sz",
    "special_n",
    "dup_ids"
  ],
  "sec-tool-trace-sft-validate": [
    "turns_n",
    "calls_n",
    "matched_n"
  ],
  "sec-triton-model-config-pbtxt": [
    "max_batch",
    "pref_batch",
    "delay_us"
  ],
  "sec-tts-kokoro-piper-bench": [
    "audio_ms",
    "synth_ms",
    "clip_cnt"
  ],
  "sec-vector-db-qdrant-schema": [
    "vec_dim",
    "hnsw_m",
    "ef_cons"
  ],
  "sec-vllm-kv-block-budget": [
    "kv_mb",
    "blk_kb",
    "seq_blks"
  ],
  "sec-vllm-prometheus-slo": [
    "ttft_ms",
    "tpot_ms",
    "kv_pct"
  ],
  "sec-vram-multi-gpu-split": [
    "gpu_cnt",
    "vram_mb",
    "model_mb"
  ],
  "sec-yolo-coco-bbox-validate": [
    "boxes_n",
    "in_bounds",
    "cat_ok"
  ],
  "skill-frontmatter-lint": [
    "lines_n",
    "desc_chr",
    "keys_ok"
  ],
  "synthetic-seed-dedupe": [
    "cases_n",
    "near_dups",
    "tpl_hits"
  ],
  "tool-call-schema-validate": [
    "tools_n",
    "strict_n",
    "bad_props"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "gov-np-church-facility-rental-tie": [
    "cust_usd",
    "hours_n",
    "rate_usd"
  ],
  "gov-np-civic-orchestra-rehearsal": [
    "parts_ok",
    "present_n",
    "seats_n"
  ],
  "gov-np-rent-utility-assist-gate": [
    "cap_usd",
    "docs_ok",
    "req_usd"
  ],
  "gov-np-roberts-rules-agenda-plan": [
    "alloc_min",
    "items_n",
    "limit_min"
  ],
  "gov-np-vita-legal-clinic-matcher": [
    "cert_vols",
    "clients_n",
    "vol_slots"
  ],
  "gov-np-vol-fire-ems-losap-points": [
    "call_pts",
    "drill_pts",
    "duty_pts"
  ],
  "grant-budget-indirect-tie": [
    "direct_usd",
    "ind_bps",
    "match_usd"
  ],
  "grant-reporting-milestone": [
    "award_date",
    "grant_id",
    "milestones"
  ],
  "sec-tokenizer-json-special-tok": [
    "dup_ids",
    "special_n",
    "vocab_sz"
  ],
  "sec-tool-trace-sft-validate": [
    "calls_n",
    "matched_n",
    "turns_n"
  ],
  "sec-triton-model-config-pbtxt": [
    "delay_us",
    "max_batch",
    "pref_batch"
  ],
  "sec-tts-kokoro-piper-bench": [
    "audio_ms",
    "clip_cnt",
    "synth_ms"
  ],
  "sec-vector-db-qdrant-schema": [
    "ef_cons",
    "hnsw_m",
    "vec_dim"
  ],
  "sec-vllm-kv-block-budget": [
    "blk_kb",
    "kv_mb",
    "seq_blks"
  ],
  "sec-vllm-prometheus-slo": [
    "kv_pct",
    "tpot_ms",
    "ttft_ms"
  ],
  "sec-vram-multi-gpu-split": [
    "gpu_cnt",
    "model_mb",
    "vram_mb"
  ],
  "sec-yolo-coco-bbox-validate": [
    "boxes_n",
    "cat_ok",
    "in_bounds"
  ],
  "skill-frontmatter-lint": [
    "desc_chr",
    "keys_ok",
    "lines_n"
  ],
  "synthetic-seed-dedupe": [
    "cases_n",
    "near_dups",
    "tpl_hits"
  ],
  "tool-call-schema-validate": [
    "bad_props",
    "strict_n",
    "tools_n"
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
        "tok_sp": "sec-tokenizer-json-special-tok",
        "sft_tr": "sec-tool-trace-sft-validate",
        "trt_cf": "sec-triton-model-config-pbtxt",
        "tts_bn": "sec-tts-kokoro-piper-bench",
        "vdb_sc": "sec-vector-db-qdrant-schema",
    }

    def fn_check_ts(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v = u.int_in(d["vocab_sz"], 100, 500000)
        s = u.int_in(d["special_n"], 0, 5000)
        p = u.int_in(d["dup_ids"], 0, 5000)
        if any(x is None for x in (v, s, p)) or s >= v or p > s:
            return u.inv(tid, "bad_input")
        ok = False
        if p == 0 and s > 1:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "base_vocab": v - s,
            "tok_clean": ok,
        }

    def fn_check_st(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["turns_n"], 1, 500)
        c = u.int_in(d["calls_n"], 1, 2000)
        m = u.int_in(d["matched_n"], 0, 2000)
        if any(x is None for x in (t, c, m)) or m > c:
            return u.inv(tid, "bad_input")
        gap = c - m
        bps = rhe(m * 10000, c)
        return {
            "task_id": tid,
            "status": "valid",
            "orphan_calls": gap,
            "match_bps": bps,
            "trace_valid": not (gap > 0),
        }

    def fn_check_tc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["max_batch"], 1, 1024)
        p = u.int_in(d["pref_batch"], 1, 1024)
        w = u.int_in(d["delay_us"], 0, 1000000)
        if any(x is None for x in (m, p, w)):
            return u.inv(tid, "bad_input")
        b1 = not (p > m)
        b2 = not (w > 5000)
        both = False
        if b1 and b2:
            both = True
        return {
            "task_id": tid,
            "status": "valid",
            "batch_ok": b1,
            "low_lat": b2,
            "config_ok": both,
        }

    def fn_check_tb(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["audio_ms"], 100, 600000)
        s = u.int_in(d["synth_ms"], 1, 600000)
        c = u.int_in(d["clip_cnt"], 0, 10000)
        if any(x is None for x in (a, s, c)):
            return u.inv(tid, "bad_input")
        rtf = rhe(s * 1000, a)
        ok = False
        if rtf <= 999 and c == 0:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "rtf_milli": rtf,
            "realtime_ok": ok,
        }

    def fn_check_vd(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dim = u.int_in(d["vec_dim"], 16, 8192)
        m = u.int_in(d["hnsw_m"], 4, 128)
        e = u.int_in(d["ef_cons"], 16, 2048)
        if any(x is None for x in (dim, m, e)):
            return u.inv(tid, "bad_input")
        rat = rhe(e, m)
        ok = False
        if (dim & 7) == 0 and e >= 4 * m:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "ef_ratio": rat,
            "schema_ok": ok,
        }

    CHECK_FNS = {
        "sec-tokenizer-json-special-tok": fn_check_ts,
        "sec-tool-trace-sft-validate": fn_check_st,
        "sec-triton-model-config-pbtxt": fn_check_tc,
        "sec-tts-kokoro-piper-bench": fn_check_tb,
        "sec-vector-db-qdrant-schema": fn_check_vd,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "vlm_kv": "sec-vllm-kv-block-budget",
        "vlm_sl": "sec-vllm-prometheus-slo",
        "vrm_sp": "sec-vram-multi-gpu-split",
        "ylo_bb": "sec-yolo-coco-bbox-validate",
        "skl_fm": "skill-frontmatter-lint",
    }

    def fn_check_kv(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        k = u.int_in(d["kv_mb"], 64, 524288)
        b = u.int_in(d["blk_kb"], 16, 16384)
        s = u.int_in(d["seq_blks"], 1, 8192)
        if any(x is None for x in (k, b, s)):
            return u.inv(tid, "bad_input")
        blks, _ = divmod(k * 1024, b)
        seqs, _ = divmod(blks, s)
        return {
            "task_id": tid,
            "status": "valid",
            "total_blks": blks,
            "max_seqs": seqs,
            "fits_batch": not (seqs < 8),
        }

    def fn_check_vs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        f = u.int_in(d["ttft_ms"], 1, 60000)
        p = u.int_in(d["tpot_ms"], 1, 5000)
        k = u.int_in(d["kv_pct"], 0, 100)
        if any(x is None for x in (f, p, k)):
            return u.inv(tid, "bad_input")
        ok = False
        if f < 501 and p < 51 and k < 86:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "kv_headroom": 100 - k,
            "slo_ok": ok,
        }

    def fn_check_vr(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g = u.int_in(d["gpu_cnt"], 1, 64)
        v = u.int_in(d["vram_mb"], 1024, 196608)
        m = u.int_in(d["model_mb"], 256, 4000000)
        if any(x is None for x in (g, v, m)):
            return u.inv(tid, "bad_input")
        cap = g * v
        each = rhe(m, g)
        return {
            "task_id": tid,
            "status": "valid",
            "margin_mb": cap - m,
            "per_gpu_mb": each,
            "fits_vram": not (m > cap),
        }

    def fn_check_yb(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["boxes_n"], 1, 100000)
        b = u.int_in(d["in_bounds"], 0, 100000)
        c = u.int_in(d["cat_ok"], 0, 100000)
        if any(x is None for x in (n, b, c)) or b > n or c > n:
            return u.inv(tid, "bad_input")
        bad = n - b
        bps = rhe(b * 10000, n)
        ok = False
        if bad == 0 and c == n:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "oob_cnt": bad,
            "valid_bps": bps,
            "labels_ok": ok,
        }

    def fn_check_sf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["lines_n"], 1, 2000)
        c = u.int_in(d["desc_chr"], 1, 2000)
        k = u.int_in(d["keys_ok"], 0, 20)
        if any(x is None for x in (l, c, k)):
            return u.inv(tid, "bad_input")
        cap_ok = not (l > 250)
        ok = False
        if cap_ok and c < 301 and k > 1:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "within_cap": cap_ok,
            "compact": not (l > 150),
            "lint_pass": ok,
        }

    CHECK_FNS = {
        "sec-vllm-kv-block-budget": fn_check_kv,
        "sec-vllm-prometheus-slo": fn_check_vs,
        "sec-vram-multi-gpu-split": fn_check_vr,
        "sec-yolo-coco-bbox-validate": fn_check_yb,
        "skill-frontmatter-lint": fn_check_sf,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "syn_dd": "synthetic-seed-dedupe",
        "tls_vl": "tool-call-schema-validate",
        "fac_rn": "gov-np-church-facility-rental-tie",
        "orc_rh": "gov-np-civic-orchestra-rehearsal",
        "aid_gt": "gov-np-rent-utility-assist-gate",
    }

    def fn_check_sd(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["cases_n"], 1, 100000)
        n = u.int_in(d["near_dups"], 0, 100000)
        t = u.int_in(d["tpl_hits"], 0, 100000)
        if any(x is None for x in (c, n, t)) or n >= c or t > c:
            return u.inv(tid, "bad_input")
        bps = rhe(n * 10000, c)
        ok = False
        if bps < 501 and t == 0:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "unique_n": c - n,
            "dup_bps": bps,
            "diverse_ok": ok,
        }

    def fn_check_tv(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tools_n"], 1, 5000)
        s = u.int_in(d["strict_n"], 0, 5000)
        b = u.int_in(d["bad_props"], 0, 50000)
        if any(x is None for x in (t, s, b)) or s > t:
            return u.inv(tid, "bad_input")
        gap = t - s
        bps = rhe(s * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "non_strict": gap,
            "strict_bps": bps,
            "all_strict": not (gap > 0 or b > 0),
        }

    def fn_check_fr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        h = u.int_in(d["hours_n"], 1, 48)
        r = u.int_in(d["rate_usd"], 10, 5000)
        c = u.int_in(d["cust_usd"], 0, 5000)
        if any(x is None for x in (h, r, c)):
            return u.inv(tid, "bad_input")
        sub = h * r
        amt = sub + c
        return {
            "task_id": tid,
            "status": "valid",
            "rent_usd": sub,
            "total_usd": amt,
            "coi_req": not (amt < 500),
        }

    def fn_check_or(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["seats_n"], 1, 200)
        p = u.int_in(d["present_n"], 0, 200)
        o = u.int_in(d["parts_ok"], 0, 200)
        if any(x is None for x in (s, p, o)) or p > s or o > p:
            return u.inv(tid, "bad_input")
        bps = rhe(p * 10000, s)
        ok = False
        if bps >= 8000 and o == p:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "empty_seats": s - p,
            "att_bps": bps,
            "quorum_met": ok,
        }

    def fn_check_ag(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["req_usd"], 1, 50000)
        c = u.int_in(d["cap_usd"], 100, 50000)
        k = u.int_in(d["docs_ok"], 0, 20)
        if any(x is None for x in (r, c, k)):
            return u.inv(tid, "bad_input")
        pay = min(r, c)
        ok = False
        if k > 2 and r <= c:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "payout_usd": pay,
            "over_cap": r > c,
            "gate_pass": ok,
        }

    CHECK_FNS = {
        "synthetic-seed-dedupe": fn_check_sd,
        "tool-call-schema-validate": fn_check_tv,
        "gov-np-church-facility-rental-tie": fn_check_fr,
        "gov-np-civic-orchestra-rehearsal": fn_check_or,
        "gov-np-rent-utility-assist-gate": fn_check_ag,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "rob_ag": "gov-np-roberts-rules-agenda-plan",
        "vit_mt": "gov-np-vita-legal-clinic-matcher",
        "los_pt": "gov-np-vol-fire-ems-losap-points",
        "grt_bg": "grant-budget-indirect-tie",
        "grt_ms": "grant-reporting-milestone",
    }

    def fn_check_ra(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["items_n"], 1, 100)
        a = u.int_in(d["alloc_min"], 5, 1440)
        l = u.int_in(d["limit_min"], 15, 1440)
        if any(x is None for x in (n, a, l)):
            return u.inv(tid, "bad_input")
        av = rhe(a, n)
        return {
            "task_id": tid,
            "status": "valid",
            "slack_min": l - a,
            "avg_min": av,
            "fits_time": not (a > l),
        }

    def fn_check_vm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c = u.int_in(d["clients_n"], 1, 5000)
        s = u.int_in(d["vol_slots"], 0, 5000)
        v = u.int_in(d["cert_vols"], 0, 500)
        if any(x is None for x in (c, s, v)):
            return u.inv(tid, "bad_input")
        gap = max(0, c - s)
        ok = False
        if gap == 0 and v > 0:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "unmatched_n": gap,
            "all_served": ok,
        }

    def fn_check_lp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        a = u.int_in(d["call_pts"], 0, 100)
        b = u.int_in(d["drill_pts"], 0, 100)
        c = u.int_in(d["duty_pts"], 0, 100)
        if any(x is None for x in (a, b, c)):
            return u.inv(tid, "bad_input")
        tot = a + b + c
        need = max(0, 50 - tot)
        return {
            "task_id": tid,
            "status": "valid",
            "total_pts": tot,
            "short_pts": need,
            "losap_met": not (tot < 50),
        }

    def fn_check_gb(tid, d, u):
        def rhe(a, b):
            q, r = divmod(a, b)
            return q + 1 if 2 * r > b or (2 * r == b and (q & 1)) else q
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        dr = u.int_in(d["direct_usd"], 100, 10000000)
        r = u.int_in(d["ind_bps"], 0, 5000)
        m = u.int_in(d["match_usd"], 0, 10000000)
        if any(x is None for x in (dr, r, m)):
            return u.inv(tid, "bad_input")
        ind = rhe(dr * r, 10000)
        tot = dr + ind
        min_m = rhe(tot, 10)
        ok = False
        if r <= 1500 and m >= min_m:
            ok = True
        return {
            "task_id": tid,
            "status": "valid",
            "ind_usd": ind,
            "total_usd": tot,
            "cap_ok": ok,
        }

    def fn_check_gm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        g_id = u.str_id(d["grant_id"], 40)
        if g_id is None or not g_id.isascii():
            return u.inv(tid, "bad_input")
        for ch in g_id:
            if not (ch.isalnum() or ch in "-_"):
                return u.inv(tid, "bad_input")
        dt0 = u.parse_date(d["award_date"])
        if dt0 is None:
            return u.inv(tid, "bad_input")
        ms = d["milestones"]
        if type(ms) is not str or not ms.isascii() or "\n" in ms or "\r" in ms:
            return u.inv(tid, "bad_input")
        body = ms.strip()
        if len(body) < 1 or len(body) > 2000:
            return u.inv(tid, "bad_input")
        for ch in body:
            if ord(ch) < 32 or ord(ch) == 127:
                return u.inv(tid, "bad_input")
        parsed = []
        used_codes = set()
        for seg in body.split(";"):
            ent = seg.strip()
            if not ent:
                return u.inv(tid, "bad_input")
            flds = ent.split("|")
            if len(flds) != 3:
                return u.inv(tid, "bad_input")
            cd, kind, days_s = flds[0].strip(), flds[1].strip(), flds[2].strip()
            if not cd or len(cd) > 32 or cd in used_codes:
                return u.inv(tid, "bad_input")
            if any(not (ch.isalnum() or ch in "-_") for ch in cd):
                return u.inv(tid, "bad_input")
            if kind not in ("narrative", "financial", "compliance"):
                return u.inv(tid, "bad_input")
            if not u.digits(days_s):
                return u.inv(tid, "bad_input")
            delta = int(days_s)
            if delta < 1 or delta > 1825:
                return u.inv(tid, "bad_input")
            used_codes.add(cd)
            d_ord = dt0.toordinal() + delta
            d_iso = type(dt0).fromordinal(d_ord).isoformat()
            parsed.append((d_ord, cd, kind, d_iso))
        if len(parsed) < 1 or len(parsed) > 20:
            return u.inv(tid, "bad_input")
        parsed.sort(key=lambda x: (x[0], x[1]))
        chunks = ["BEGIN:VCALENDAR", "VERSION:2.0"]
        c_cnt = 0
        for _, cd, kind, d_iso in parsed:
            if kind == "compliance":
                c_cnt += 1
            chunks.append(f"VEVENT/{g_id}-{cd}/{d_iso[0:4]}{d_iso[5:7]}{d_iso[8:10]}/{kind}")
        chunks.append("END:VCALENDAR")
        return {
            "task_id": tid,
            "status": "valid",
            "event_count": len(parsed),
            "first_due": parsed[0][3],
            "last_due": parsed[-1][3],
            "compliance_cnt": c_cnt,
            "ics_pack": ";".join(chunks),
        }

    CHECK_FNS = {
        "gov-np-roberts-rules-agenda-plan": fn_check_ra,
        "gov-np-vita-legal-clinic-matcher": fn_check_vm,
        "gov-np-vol-fire-ems-losap-points": fn_check_lp,
        "grant-budget-indirect-tie": fn_check_gb,
        "grant-reporting-milestone": fn_check_gm,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Parish hall / wedding rental calendar + fee schedule to custodial & COI check": "gov-np-church-facility-rental-tie",
  "Community ensemble rehearsal attendance & instrument roster to seating/part audit": "gov-np-civic-orchestra-rehearsal",
  "Client emergency rent/utility aid request + landlord W-9/ledger to payout gate": "gov-np-rent-utility-assist-gate",
  "Civic board agenda items & committee time-allotments to Robert's Rules run-sheet": "gov-np-roberts-rules-agenda-plan",
  "Free VITA tax / legal-aid client bookings + certified volunteer slots to grid": "gov-np-vita-legal-clinic-matcher",
  "Volunteer fire/EMS call-response, drill & duty logs to annual LOSAP points": "gov-np-vol-fire-ems-losap-points",
  "Grant line-item budget to direct/indirect cap & match-ratio tie-out": "grant-budget-indirect-tie",
  "Grant award deliverable dates to compliance & narrative-report .ics pack": "grant-reporting-milestone",
  "tokenizer.json & tokenizer_config.json to special-token audit": "sec-tokenizer-json-special-tok",
  "Multi-turn tool-calling SFT JSONL to tool_call_id & JSON lint": "sec-tool-trace-sft-validate",
  "NVIDIA Triton config.pbtxt to batch, tensor & dynamic batcher": "sec-triton-model-config-pbtxt",
  "Local TTS benchmark logs (Kokoro/Piper/Qwen3) to RTF & clip QA": "sec-tts-kokoro-piper-bench",
  "Vector DB collection spec (Qdrant/pgvector) to dim & HNSW lint": "sec-vector-db-qdrant-schema",
  "vLLM GPU specs + model config to KV block & max-seqs budget": "sec-vllm-kv-block-budget",
  "vLLM /metrics Prometheus dump to TTFT, TPOT & KV sat card": "sec-vllm-prometheus-slo",
  "Multi-GPU VRAM array + GGUF layer sizes to --tensor-split": "sec-vram-multi-gpu-split",
  "YOLO TXT / COCO JSON labels to bbox bounds & category audit": "sec-yolo-coco-bbox-validate",
  "Agent SKILL.md directory to line-cap, frontmatter & trigger-budget audit": "skill-frontmatter-lint",
  "Generated eval cases JSONL to near-duplicate & template-collapse audit": "synthetic-seed-dedupe",
  "MCP/OpenAI function-calling JSON tool defs to strict schema lint": "tool-call-schema-validate"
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
