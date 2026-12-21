#!/usr/bin/env python3
"""Deterministic renderer for sec-tokenizer-json-special-tok."""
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

    def fn_render_ts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vs = u.int_in(d["vocab_sz"], 100, 500000)
        sn = u.int_in(d["special_n"], 0, 5000)
        dp = u.int_in(d["dup_ids"], 0, 5000)
        if None in (vs, sn, dp) or sn >= vs or dp > sn:
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "base_vocab": vs - sn,
            "tok_clean": dp == 0 and sn >= 2,
        }

    def fn_render_st(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["turns_n"], 1, 500)
        cn = u.int_in(d["calls_n"], 1, 2000)
        mn = u.int_in(d["matched_n"], 0, 2000)
        if None in (tn, cn, mn) or mn > cn:
            return u.inv(tid, "bad_input")
        oc = cn - mn
        return {
            "task_id": tid,
            "status": "valid",
            "orphan_calls": oc,
            "match_bps": u.div_he(mn * 10000, cn),
            "trace_valid": oc == 0,
        }

    def fn_render_tc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mb = u.int_in(d["max_batch"], 1, 1024)
        pb = u.int_in(d["pref_batch"], 1, 1024)
        du = u.int_in(d["delay_us"], 0, 1000000)
        if None in (mb, pb, du):
            return u.inv(tid, "bad_input")
        bok = pb <= mb
        low = du <= 5000
        return {
            "task_id": tid,
            "status": "valid",
            "batch_ok": bok,
            "low_lat": low,
            "config_ok": bok and low,
        }

    def fn_render_tb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        am = u.int_in(d["audio_ms"], 100, 600000)
        sm = u.int_in(d["synth_ms"], 1, 600000)
        cc = u.int_in(d["clip_cnt"], 0, 10000)
        if None in (am, sm, cc):
            return u.inv(tid, "bad_input")
        rm = u.div_he(sm * 1000, am)
        return {
            "task_id": tid,
            "status": "valid",
            "rtf_milli": rm,
            "realtime_ok": rm < 1000 and cc == 0,
        }

    def fn_render_vd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dm = u.int_in(d["vec_dim"], 16, 8192)
        hm = u.int_in(d["hnsw_m"], 4, 128)
        ef = u.int_in(d["ef_cons"], 16, 2048)
        if None in (dm, hm, ef):
            return u.inv(tid, "bad_input")
        er = u.div_he(ef, hm)
        return {
            "task_id": tid,
            "status": "valid",
            "ef_ratio": er,
            "schema_ok": (dm % 8 == 0) and ef >= hm * 4,
        }

    RENDER_FNS = {
        "sec-tokenizer-json-special-tok": fn_render_ts,
        "sec-tool-trace-sft-validate": fn_render_st,
        "sec-triton-model-config-pbtxt": fn_render_tc,
        "sec-tts-kokoro-piper-bench": fn_render_tb,
        "sec-vector-db-qdrant-schema": fn_render_vd,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "vlm_kv": "sec-vllm-kv-block-budget",
        "vlm_sl": "sec-vllm-prometheus-slo",
        "vrm_sp": "sec-vram-multi-gpu-split",
        "ylo_bb": "sec-yolo-coco-bbox-validate",
        "skl_fm": "skill-frontmatter-lint",
    }

    def fn_render_kv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        km = u.int_in(d["kv_mb"], 64, 524288)
        bk = u.int_in(d["blk_kb"], 16, 16384)
        sb = u.int_in(d["seq_blks"], 1, 8192)
        if None in (km, bk, sb):
            return u.inv(tid, "bad_input")
        tb = (km * 1024) // bk
        ms = tb // sb
        return {
            "task_id": tid,
            "status": "valid",
            "total_blks": tb,
            "max_seqs": ms,
            "fits_batch": ms >= 8,
        }

    def fn_render_vs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tf = u.int_in(d["ttft_ms"], 1, 60000)
        tp = u.int_in(d["tpot_ms"], 1, 5000)
        kp = u.int_in(d["kv_pct"], 0, 100)
        if None in (tf, tp, kp):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "kv_headroom": 100 - kp,
            "slo_ok": tf <= 500 and tp <= 50 and kp <= 85,
        }

    def fn_render_vr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gc = u.int_in(d["gpu_cnt"], 1, 64)
        vm = u.int_in(d["vram_mb"], 1024, 196608)
        mm = u.int_in(d["model_mb"], 256, 4000000)
        if None in (gc, vm, mm):
            return u.inv(tid, "bad_input")
        tv = gc * vm
        return {
            "task_id": tid,
            "status": "valid",
            "margin_mb": tv - mm,
            "per_gpu_mb": u.div_he(mm, gc),
            "fits_vram": tv >= mm,
        }

    def fn_render_yb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        bx = u.int_in(d["boxes_n"], 1, 100000)
        ib = u.int_in(d["in_bounds"], 0, 100000)
        co = u.int_in(d["cat_ok"], 0, 100000)
        if None in (bx, ib, co) or ib > bx or co > bx:
            return u.inv(tid, "bad_input")
        ob = bx - ib
        return {
            "task_id": tid,
            "status": "valid",
            "oob_cnt": ob,
            "valid_bps": u.div_he(ib * 10000, bx),
            "labels_ok": ob == 0 and co == bx,
        }

    def fn_render_sf(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ln = u.int_in(d["lines_n"], 1, 2000)
        dc = u.int_in(d["desc_chr"], 1, 2000)
        ko = u.int_in(d["keys_ok"], 0, 20)
        if None in (ln, dc, ko):
            return u.inv(tid, "bad_input")
        wc = ln <= 250
        return {
            "task_id": tid,
            "status": "valid",
            "within_cap": wc,
            "compact": ln <= 150,
            "lint_pass": wc and dc <= 300 and ko >= 2,
        }

    RENDER_FNS = {
        "sec-vllm-kv-block-budget": fn_render_kv,
        "sec-vllm-prometheus-slo": fn_render_vs,
        "sec-vram-multi-gpu-split": fn_render_vr,
        "sec-yolo-coco-bbox-validate": fn_render_yb,
        "skill-frontmatter-lint": fn_render_sf,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "syn_dd": "synthetic-seed-dedupe",
        "tls_vl": "tool-call-schema-validate",
        "fac_rn": "gov-np-church-facility-rental-tie",
        "orc_rh": "gov-np-civic-orchestra-rehearsal",
        "aid_gt": "gov-np-rent-utility-assist-gate",
    }

    def fn_render_sd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cn = u.int_in(d["cases_n"], 1, 100000)
        nd = u.int_in(d["near_dups"], 0, 100000)
        th = u.int_in(d["tpl_hits"], 0, 100000)
        if None in (cn, nd, th) or nd >= cn or th > cn:
            return u.inv(tid, "bad_input")
        db = u.div_he(nd * 10000, cn)
        return {
            "task_id": tid,
            "status": "valid",
            "unique_n": cn - nd,
            "dup_bps": db,
            "diverse_ok": db <= 500 and th == 0,
        }

    def fn_render_tv(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tools_n"], 1, 5000)
        sn = u.int_in(d["strict_n"], 0, 5000)
        bp = u.int_in(d["bad_props"], 0, 50000)
        if None in (tn, sn, bp) or sn > tn:
            return u.inv(tid, "bad_input")
        ns = tn - sn
        return {
            "task_id": tid,
            "status": "valid",
            "non_strict": ns,
            "strict_bps": u.div_he(sn * 10000, tn),
            "all_strict": ns == 0 and bp == 0,
        }

    def fn_render_fr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hn = u.int_in(d["hours_n"], 1, 48)
        rt = u.int_in(d["rate_usd"], 10, 5000)
        cu = u.int_in(d["cust_usd"], 0, 5000)
        if None in (hn, rt, cu):
            return u.inv(tid, "bad_input")
        rn = hn * rt
        tot = rn + cu
        return {
            "task_id": tid,
            "status": "valid",
            "rent_usd": rn,
            "total_usd": tot,
            "coi_req": tot >= 500,
        }

    def fn_render_or(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["seats_n"], 1, 200)
        pr = u.int_in(d["present_n"], 0, 200)
        po = u.int_in(d["parts_ok"], 0, 200)
        if None in (st, pr, po) or pr > st or po > pr:
            return u.inv(tid, "bad_input")
        ab = u.div_he(pr * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "empty_seats": st - pr,
            "att_bps": ab,
            "quorum_met": ab >= 8000 and po == pr,
        }

    def fn_render_ag(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rq = u.int_in(d["req_usd"], 1, 50000)
        cp = u.int_in(d["cap_usd"], 100, 50000)
        dk = u.int_in(d["docs_ok"], 0, 20)
        if None in (rq, cp, dk):
            return u.inv(tid, "bad_input")
        py = rq if rq <= cp else cp
        return {
            "task_id": tid,
            "status": "valid",
            "payout_usd": py,
            "over_cap": rq > cp,
            "gate_pass": dk >= 3 and rq <= cp,
        }

    RENDER_FNS = {
        "synthetic-seed-dedupe": fn_render_sd,
        "tool-call-schema-validate": fn_render_tv,
        "gov-np-church-facility-rental-tie": fn_render_fr,
        "gov-np-civic-orchestra-rehearsal": fn_render_or,
        "gov-np-rent-utility-assist-gate": fn_render_ag,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "rob_ag": "gov-np-roberts-rules-agenda-plan",
        "vit_mt": "gov-np-vita-legal-clinic-matcher",
        "los_pt": "gov-np-vol-fire-ems-losap-points",
        "grt_bg": "grant-budget-indirect-tie",
        "grt_ms": "grant-reporting-milestone",
    }

    def fn_render_ra(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        it = u.int_in(d["items_n"], 1, 100)
        al = u.int_in(d["alloc_min"], 5, 1440)
        lm = u.int_in(d["limit_min"], 15, 1440)
        if None in (it, al, lm):
            return u.inv(tid, "bad_input")
        return {
            "task_id": tid,
            "status": "valid",
            "slack_min": lm - al,
            "avg_min": u.div_he(al, it),
            "fits_time": al <= lm,
        }

    def fn_render_vm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cl = u.int_in(d["clients_n"], 1, 5000)
        vs = u.int_in(d["vol_slots"], 0, 5000)
        cv = u.int_in(d["cert_vols"], 0, 500)
        if None in (cl, vs, cv):
            return u.inv(tid, "bad_input")
        un = cl - vs if cl > vs else 0
        return {
            "task_id": tid,
            "status": "valid",
            "unmatched_n": un,
            "all_served": un == 0 and cv >= 1,
        }

    def fn_render_lp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cp = u.int_in(d["call_pts"], 0, 100)
        dp = u.int_in(d["drill_pts"], 0, 100)
        up = u.int_in(d["duty_pts"], 0, 100)
        if None in (cp, dp, up):
            return u.inv(tid, "bad_input")
        tp = cp + dp + up
        sh = 50 - tp if tp < 50 else 0
        return {
            "task_id": tid,
            "status": "valid",
            "total_pts": tp,
            "short_pts": sh,
            "losap_met": tp >= 50,
        }

    def fn_render_gb(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        du = u.int_in(d["direct_usd"], 100, 10000000)
        ib = u.int_in(d["ind_bps"], 0, 5000)
        mu = u.int_in(d["match_usd"], 0, 10000000)
        if None in (du, ib, mu):
            return u.inv(tid, "bad_input")
        iu = u.div_he(du * ib, 10000)
        tu = du + iu
        return {
            "task_id": tid,
            "status": "valid",
            "ind_usd": iu,
            "total_usd": tu,
            "cap_ok": ib <= 1500 and mu >= u.div_he(tu, 10),
        }

    def fn_render_gm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        gid = u.str_id(d["grant_id"], 40)
        if gid is None or not gid.isascii() or any(not (c.isalnum() or c in "-_") for c in gid):
            return u.inv(tid, "bad_input")
        base = u.parse_date(d["award_date"])
        if base is None:
            return u.inv(tid, "bad_input")
        raw = d["milestones"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000 or any(ord(c) < 32 or ord(c) == 127 for c in s):
            return u.inv(tid, "bad_input")
        items = []
        seen = set()
        for part in s.split(";"):
            rec = part.strip()
            if not rec:
                return u.inv(tid, "bad_input")
            cols = rec.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            code, mtype, off_s = cols[0].strip(), cols[1].strip(), cols[2].strip()
            if not code or len(code) > 32 or code in seen or any(not (c.isalnum() or c in "-_") for c in code):
                return u.inv(tid, "bad_input")
            if mtype not in ("narrative", "financial", "compliance"):
                return u.inv(tid, "bad_input")
            if not u.digits(off_s):
                return u.inv(tid, "bad_input")
            off = int(off_s)
            if not (1 <= off <= 1825):
                return u.inv(tid, "bad_input")
            seen.add(code)
            due = type(base).fromordinal(base.toordinal() + off)
            items.append((due.toordinal(), code, mtype, due.isoformat()))
        if not (1 <= len(items) <= 20):
            return u.inv(tid, "bad_input")
        items.sort()
        ev_parts = [f"VEVENT/{gid}-{c}/{iso.replace('-', '')}/{t}" for _, c, t, iso in items]
        comp_n = sum(1 for _, _, t, _ in items if t == "compliance")
        return {
            "task_id": tid,
            "status": "valid",
            "event_count": len(items),
            "first_due": items[0][3],
            "last_due": items[-1][3],
            "compliance_cnt": comp_n,
            "ics_pack": "BEGIN:VCALENDAR;VERSION:2.0;" + ";".join(ev_parts) + ";END:VCALENDAR",
        }

    RENDER_FNS = {
        "gov-np-roberts-rules-agenda-plan": fn_render_ra,
        "gov-np-vita-legal-clinic-matcher": fn_render_vm,
        "gov-np-vol-fire-ems-losap-points": fn_render_lp,
        "grant-budget-indirect-tie": fn_render_gb,
        "grant-reporting-milestone": fn_render_gm,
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
