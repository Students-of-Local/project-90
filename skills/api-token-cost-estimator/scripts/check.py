#!/usr/bin/env python3
"""Clean-room independent verifier for api-token-cost-estimator."""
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
  "api-token-cost-estimator": "api-token-cost-estimator",
  "chat-jsonl-role-lint": "chat-jsonl-role-lint",
  "embedding-chunk-boundary": "embedding-chunk-boundary",
  "gguf-vram-kv-calculator": "gguf-vram-kv-calculator",
  "model-card-metadata-yaml": "model-card-metadata-yaml",
  "prompt-template-var-audit": "prompt-template-var-audit",
  "rag-citation-grounding-check": "rag-citation-grounding-check",
  "sec-a2a-agent-card-lint": "sec-a2a-agent-card-lint",
  "sec-agent-loop-budget-guard": "sec-agent-loop-budget-guard",
  "sec-agent-skill-md-budget": "sec-agent-skill-md-budget",
  "sec-agent-tool-allowlist-lint": "sec-agent-tool-allowlist-lint",
  "sec-amd-rocm-smi-health": "sec-amd-rocm-smi-health",
  "sec-asr-diarization-rttm-chk": "sec-asr-diarization-rttm-chk",
  "sec-axolotl-trl-yaml-lint": "sec-axolotl-trl-yaml-lint",
  "sec-bentoml-bentofile-lint": "sec-bentoml-bentofile-lint",
  "sec-bm25-stopwords-stem-audit": "sec-bm25-stopwords-stem-audit",
  "sec-checker-selftest-coverage": "sec-checker-selftest-coverage",
  "sec-comfyui-workflow-node-lint": "sec-comfyui-workflow-node-lint",
  "sec-context-window-pack-plan": "sec-context-window-pack-plan"
}
REQ_FIELDS = {
  "api-token-cost-estimator": [
    "in_ktok",
    "out_ktok",
    "in_cts",
    "loc_cts"
  ],
  "chat-jsonl-role-lint": [
    "row_tot",
    "alt_ok",
    "emp_cnt",
    "sys_bad"
  ],
  "embedding-chunk-boundary": [
    "doc_md",
    "max_words",
    "overlap_words"
  ],
  "gguf-vram-kv-calculator": [
    "wt_mb",
    "kv_mb",
    "ovh_mb",
    "vrm_mb"
  ],
  "model-card-metadata-yaml": [
    "eval_spec",
    "license_id"
  ],
  "prompt-template-var-audit": [
    "tpl_cnt",
    "sup_cnt",
    "un_cnt",
    "ext_cnt"
  ],
  "rag-citation-grounding-check": [
    "clm_tot",
    "grd_cnt",
    "bad_cit",
    "min_bps"
  ],
  "sec-a2a-agent-card-lint": [
    "fld_tot",
    "fld_ok",
    "cap_cnt",
    "url_tls"
  ],
  "sec-agent-loop-budget-guard": [
    "max_stp",
    "max_cts",
    "max_sec",
    "cap_ok"
  ],
  "sec-agent-skill-md-budget": [
    "ln_cnt",
    "ln_cap",
    "ref_tot",
    "ref_ok"
  ],
  "sec-agent-tool-allowlist-lint": [
    "tol_tot",
    "alw_cnt",
    "gat_cnt",
    "wld_cnt"
  ],
  "sec-amd-rocm-smi-health": [
    "vrm_use",
    "vrm_tot",
    "tmp_c",
    "gfx_ok"
  ],
  "sec-asr-diarization-rttm-chk": [
    "seg_tot",
    "ovl_cnt",
    "neg_dur",
    "bnd_bad"
  ],
  "sec-axolotl-trl-yaml-lint": [
    "cfg_yaml",
    "max_ctx"
  ],
  "sec-bentoml-bentofile-lint": [
    "bento_yaml"
  ],
  "sec-bm25-stopwords-stem-audit": [
    "idx_sw",
    "qry_sw",
    "stm_eq",
    "tok_eq"
  ],
  "sec-checker-selftest-coverage": [
    "pos_cnt",
    "neg_cnt",
    "neg_fl",
    "min_neg"
  ],
  "sec-comfyui-workflow-node-lint": [
    "nod_tot",
    "brk_lnk",
    "img_w",
    "img_h"
  ],
  "sec-context-window-pack-plan": [
    "sys_tok",
    "doc_tok",
    "out_tok",
    "max_ctx"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "api-token-cost-estimator": [
    "in_cts",
    "in_ktok",
    "loc_cts",
    "out_ktok"
  ],
  "chat-jsonl-role-lint": [
    "alt_ok",
    "emp_cnt",
    "row_tot",
    "sys_bad"
  ],
  "embedding-chunk-boundary": [
    "doc_md",
    "max_words",
    "overlap_words"
  ],
  "gguf-vram-kv-calculator": [
    "kv_mb",
    "ovh_mb",
    "vrm_mb",
    "wt_mb"
  ],
  "model-card-metadata-yaml": [
    "eval_spec",
    "license_id"
  ],
  "prompt-template-var-audit": [
    "ext_cnt",
    "sup_cnt",
    "tpl_cnt",
    "un_cnt"
  ],
  "rag-citation-grounding-check": [
    "bad_cit",
    "clm_tot",
    "grd_cnt",
    "min_bps"
  ],
  "sec-a2a-agent-card-lint": [
    "cap_cnt",
    "fld_ok",
    "fld_tot",
    "url_tls"
  ],
  "sec-agent-loop-budget-guard": [
    "cap_ok",
    "max_cts",
    "max_sec",
    "max_stp"
  ],
  "sec-agent-skill-md-budget": [
    "ln_cap",
    "ln_cnt",
    "ref_ok",
    "ref_tot"
  ],
  "sec-agent-tool-allowlist-lint": [
    "alw_cnt",
    "gat_cnt",
    "tol_tot",
    "wld_cnt"
  ],
  "sec-amd-rocm-smi-health": [
    "gfx_ok",
    "tmp_c",
    "vrm_tot",
    "vrm_use"
  ],
  "sec-asr-diarization-rttm-chk": [
    "bnd_bad",
    "neg_dur",
    "ovl_cnt",
    "seg_tot"
  ],
  "sec-axolotl-trl-yaml-lint": [
    "cfg_yaml",
    "max_ctx"
  ],
  "sec-bentoml-bentofile-lint": [
    "bento_yaml"
  ],
  "sec-bm25-stopwords-stem-audit": [
    "idx_sw",
    "qry_sw",
    "stm_eq",
    "tok_eq"
  ],
  "sec-checker-selftest-coverage": [
    "min_neg",
    "neg_cnt",
    "neg_fl",
    "pos_cnt"
  ],
  "sec-comfyui-workflow-node-lint": [
    "brk_lnk",
    "img_h",
    "img_w",
    "nod_tot"
  ],
  "sec-context-window-pack-plan": [
    "doc_tok",
    "max_ctx",
    "out_tok",
    "sys_tok"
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
        "tok_roi": "api-token-cost-estimator",
        "cht_rol": "chat-jsonl-role-lint",
        "emb_chk": "embedding-chunk-boundary",
        "guf_vrm": "gguf-vram-kv-calculator",
    }

    def fn_check_tok_roi(tid, d, u):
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
        a = u.int_in(d["in_ktok"], 1, 10**7)
        b = u.int_in(d["out_ktok"], 0, 10**7)
        p = u.int_in(d["in_cts"], 1, 100000)
        l = u.int_in(d["loc_cts"], 1, 10**9)
        if any(x is None for x in (a, b, p, l)):
            return u.inv(tid, "bad_input")
        api = rhe((a + b * 3) * p, 1000)
        net = api - l
        return {
            "task_id": tid,
            "status": "valid",
            "cld_cts": api,
            "sav_cts": net,
            "loc_win": net >= 1,
        }

    def fn_check_cht_rol(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        r = u.int_in(d["row_tot"], 1, 100000)
        a = u.int_in(d["alt_ok"], 0, 100000)
        e = u.int_in(d["emp_cnt"], 0, 100000)
        s = u.int_in(d["sys_bad"], 0, 100000)
        if any(x is None for x in (r, a, e, s)) or a > r:
            return u.inv(tid, "bad_input")
        gap = r - a
        return {
            "task_id": tid,
            "status": "valid",
            "alt_bad": gap,
            "lnt_ok": (gap + e + s) == 0,
        }

    def fn_check_emb_chk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        cap = u.int_in(d["max_words"], 4, 500)
        ov = u.int_in(d["overlap_words"], 0, 250)
        txt = d["doc_md"]
        if cap is None or ov is None or ov >= cap or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        body = txt.strip()
        if len(body) < 1 or len(body) > 800:
            return u.inv(tid, "bad_input")
        fenced = False
        cb = 0
        hc = 0
        bf = 0
        items = []
        buf = []
        for raw_ln in body.split("|"):
            ln = raw_ln.strip()
            if ln[:3] == "```":
                if fenced:
                    fenced = False
                    cb += 1
                    ws = " ".join(buf).split()
                    if ws:
                        items.append((2, ws))
                    buf = []
                else:
                    fenced = True
                    buf = []
                continue
            if fenced:
                buf.append(ln)
            elif ln[:1] == "#":
                h = ln.lstrip("#").strip()
                if not h:
                    return u.inv(tid, "bad_input")
                hc += 1
                items.append((1, h.split()))
            elif ln:
                items.append((0, ln.split()))
        if fenced or not items:
            return u.inv(tid, "bad_input")
        out_chunks = []
        acc = []
        w_tot = 0
        for tag, toks in items:
            w_tot += len(toks)
            if tag == 1:
                if acc:
                    out_chunks.append(acc)
                acc = list(toks)
            elif tag == 2:
                if len(toks) > cap:
                    bf += 1
                    if acc:
                        out_chunks.append(acc)
                        acc = []
                    p = 0
                    while p < len(toks):
                        out_chunks.append(toks[p:p + cap])
                        p += cap
                else:
                    if acc and len(acc) + len(toks) > cap:
                        out_chunks.append(acc)
                        acc = list(toks)
                    else:
                        acc.extend(toks)
            else:
                for tk in toks:
                    if len(acc) >= cap:
                        out_chunks.append(acc)
                        acc = acc[len(acc) - ov:] if ov else []
                    acc.append(tk)
        if acc:
            out_chunks.append(acc)
        peak = 0
        for ch in out_chunks:
            if len(ch) > peak:
                peak = len(ch)
        return {
            "task_id": tid,
            "status": "valid",
            "heading_count": hc,
            "code_block_count": cb,
            "total_words": w_tot,
            "chunk_count": len(out_chunks),
            "max_chunk_words": peak,
            "broken_fences": bf,
            "overlap_ok": (bf == 0) and (4 * ov <= cap),
        }

    def fn_check_guf_vrm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        w = u.int_in(d["wt_mb"], 100, 200000)
        k = u.int_in(d["kv_mb"], 1, 100000)
        o = u.int_in(d["ovh_mb"], 0, 20000)
        v = u.int_in(d["vrm_mb"], 512, 262144)
        if any(x is None for x in (w, k, o, v)):
            return u.inv(tid, "bad_input")
        tot = sum((w, k, o))
        head = v - tot
        return {
            "task_id": tid,
            "status": "valid",
            "req_mb": tot,
            "free_mb": head,
            "fits": not (head < 0),
        }

    CHECK_FNS = {
        "api-token-cost-estimator": fn_check_tok_roi,
        "chat-jsonl-role-lint": fn_check_cht_rol,
        "embedding-chunk-boundary": fn_check_emb_chk,
        "gguf-vram-kv-calculator": fn_check_guf_vrm,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "crd_yml": "model-card-metadata-yaml",
        "tpl_var": "prompt-template-var-audit",
        "rag_cit": "rag-citation-grounding-check",
        "a2a_crd": "sec-a2a-agent-card-lint",
        "agt_bgt": "sec-agent-loop-budget-guard",
    }

    def fn_check_crd_yml(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        spec = d["eval_spec"]
        lc = d["license_id"]
        if type(spec) is not str or type(lc) is not str:
            return u.inv(tid, "bad_input")
        for ch in spec + lc:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        lic = lc.strip()
        if len(lic) == 0 or len(lic) > 32 or " " in lic:
            return u.inv(tid, "bad_input")
        parts = [p.strip() for p in spec.strip().split("|")]
        if len(parts) < 2 or len(parts) > 11:
            return u.inv(tid, "bad_input")
        meta = {}
        for seg in parts[0].split(","):
            ep = seg.find("=")
            if ep <= 0 or ep == len(seg) - 1:
                return u.inv(tid, "bad_input")
            k, v = seg[:ep], seg[ep + 1:]
            if k in meta:
                return u.inv(tid, "bad_input")
            meta[k] = v
        if len(meta) != 3 or not {"model", "lang", "base"}.issubset(meta):
            return u.inv(tid, "bad_input")
        lg = meta["lang"]
        if len(lg) != 2 or not ("a" <= lg[0] <= "z" and "a" <= lg[1] <= "z"):
            return u.inv(tid, "bad_input")
        if len(meta["model"]) > 40 or len(meta["base"]) > 40:
            return u.inv(tid, "bad_input")
        keys_seen = set()
        ds_set = set()
        tot = 0
        cnt = 0
        for row in parts[1:]:
            f = {}
            for seg in row.split(","):
                ep = seg.find("=")
                if ep <= 0 or ep == len(seg) - 1:
                    return u.inv(tid, "bad_input")
                k, v = seg[:ep], seg[ep + 1:]
                if k in f:
                    return u.inv(tid, "bad_input")
                f[k] = v
            if len(f) != 4 or not {"task", "ds", "metric", "val_x100"}.issubset(f):
                return u.inv(tid, "bad_input")
            sc = u.csv_int(f["val_x100"], 0, 10000)
            if sc is None:
                return u.inv(tid, "bad_input")
            dm = (f["ds"], f["metric"])
            if dm in keys_seen:
                return u.inv(tid, "bad_input")
            keys_seen.add(dm)
            ds_set.add(f["ds"])
            tot += sc
            cnt += 1
        known = lic in {"apache-2.0", "mit", "bsd-3-clause", "cc-by-4.0", "gpl-3.0"}
        return {
            "task_id": tid,
            "status": "valid",
            "model_name": meta["model"],
            "license_id": lic,
            "spdx_known": known,
            "eval_count": cnt,
            "dataset_count": len(ds_set),
            "avg_score_x100": rhe(tot, cnt),
            "frontmatter_lines": 7 + cnt * 4,
            "card_ready": known and cnt > 0,
        }

    def fn_check_tpl_var(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tpl_cnt"], 1, 500)
        s = u.int_in(d["sup_cnt"], 0, 500)
        p = u.int_in(d["un_cnt"], 0, 500)
        e = u.int_in(d["ext_cnt"], 0, 500)
        if any(x is None for x in (t, s, p, e)) or s > t or p > t:
            return u.inv(tid, "bad_input")
        rem = t - s
        return {
            "task_id": tid,
            "status": "valid",
            "var_gap": rem,
            "tpl_ok": (rem + p + e) == 0,
        }

    def fn_check_rag_cit(tid, d, u):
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
        t = u.int_in(d["clm_tot"], 1, 1000)
        g = u.int_in(d["grd_cnt"], 0, 1000)
        b = u.int_in(d["bad_cit"], 0, 1000)
        m = u.int_in(d["min_bps"], 0, 10000)
        if any(x is None for x in (t, g, b, m)) or g > t:
            return u.inv(tid, "bad_input")
        rate = rhe(g * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "ungrd": t - g,
            "grd_bps": rate,
            "rag_ok": not (rate < m) and not (b >= 1),
        }

    def fn_check_a2a_crd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["fld_tot"], 1, 50)
        o = u.int_in(d["fld_ok"], 0, 50)
        c = u.int_in(d["cap_cnt"], 0, 100)
        s = u.int_in(d["url_tls"], 0, 1)
        if any(x is None for x in (t, o, c, s)) or o > t:
            return u.inv(tid, "bad_input")
        rem = t - o
        return {
            "task_id": tid,
            "status": "valid",
            "fld_gap": rem,
            "a2a_ok": not (rem >= 1) and (c > 0) and (s > 0),
        }

    def fn_check_agt_bgt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["max_stp"], 0, 5000)
        c = u.int_in(d["max_cts"], 0, 10**7)
        t = u.int_in(d["max_sec"], 0, 86400)
        k = u.int_in(d["cap_ok"], 0, 1)
        if any(x is None for x in (s, c, t, k)):
            return u.inv(tid, "bad_input")
        bnd = (s > 0) and (c > 0) and (t > 0)
        return {
            "task_id": tid,
            "status": "valid",
            "finite": bnd,
            "grd_ok": bnd and not (s > 200) and not (t > 3600) and (k > 0),
        }

    CHECK_FNS = {
        "model-card-metadata-yaml": fn_check_crd_yml,
        "prompt-template-var-audit": fn_check_tpl_var,
        "rag-citation-grounding-check": fn_check_rag_cit,
        "sec-a2a-agent-card-lint": fn_check_a2a_crd,
        "sec-agent-loop-budget-guard": fn_check_agt_bgt,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "skl_bgt": "sec-agent-skill-md-budget",
        "tol_alw": "sec-agent-tool-allowlist-lint",
        "rcm_hlt": "sec-amd-rocm-smi-health",
        "asr_rtm": "sec-asr-diarization-rttm-chk",
        "axo_yml": "sec-axolotl-trl-yaml-lint",
    }

    def fn_check_skl_bgt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        l = u.int_in(d["ln_cnt"], 1, 5000)
        c = u.int_in(d["ln_cap"], 10, 1000)
        t = u.int_in(d["ref_tot"], 0, 500)
        o = u.int_in(d["ref_ok"], 0, 500)
        if any(x is None for x in (l, c, t, o)) or o > t:
            return u.inv(tid, "bad_input")
        ex = l - c if l > c else 0
        brk = t - o
        return {
            "task_id": tid,
            "status": "valid",
            "ln_over": ex,
            "ref_bad": brk,
            "skl_ok": (ex + brk) == 0,
        }

    def fn_check_tol_alw(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tol_tot"], 1, 500)
        a = u.int_in(d["alw_cnt"], 0, 500)
        g = u.int_in(d["gat_cnt"], 0, 500)
        w = u.int_in(d["wld_cnt"], 0, 500)
        if any(x is None for x in (t, a, g, w)) or a > t or g > a:
            return u.inv(tid, "bad_input")
        opn = a - g
        return {
            "task_id": tid,
            "status": "valid",
            "ungat": opn,
            "pol_ok": (w + opn) == 0,
        }

    def fn_check_rcm_hlt(tid, d, u):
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
        v = u.int_in(d["vrm_use"], 0, 262144)
        t = u.int_in(d["vrm_tot"], 512, 262144)
        c = u.int_in(d["tmp_c"], 0, 120)
        g = u.int_in(d["gfx_ok"], 0, 1)
        if any(x is None for x in (v, t, c, g)) or v > t:
            return u.inv(tid, "bad_input")
        pct = rhe(v * 10000, t)
        return {
            "task_id": tid,
            "status": "valid",
            "free_mb": t - v,
            "use_bps": pct,
            "hlt_ok": (g > 0) and not (c > 85) and not (pct > 9000),
        }

    def fn_check_asr_rtm(tid, d, u):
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
        s = u.int_in(d["seg_tot"], 1, 100000)
        o = u.int_in(d["ovl_cnt"], 0, 100000)
        n = u.int_in(d["neg_dur"], 0, 100000)
        b = u.int_in(d["bnd_bad"], 0, 100000)
        if any(x is None for x in (s, o, n, b)) or o > s:
            return u.inv(tid, "bad_input")
        rate = rhe(o * 10000, s)
        return {
            "task_id": tid,
            "status": "valid",
            "ovl_bps": rate,
            "rtm_ok": (n + b) == 0 and not (rate > 500),
        }

    def fn_check_axo_yml(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        lim = u.int_in(d["max_ctx"], 128, 131072)
        txt = d["cfg_yaml"]
        if lim is None or type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        cfg = {}
        for item in txt.strip().split("|"):
            ep = item.find("=")
            if ep <= 0 or ep == len(item) - 1:
                return u.inv(tid, "bad_input")
            k, v = item[:ep].strip(), item[ep + 1:].strip()
            if not k or not v or k in cfg:
                return u.inv(tid, "bad_input")
            cfg[k] = v
        must = {"base_model", "sequence_len", "adapter", "lora_r", "lora_alpha", "micro_batch", "grad_accum"}
        all_k = must | {"lora_dropout_x100", "bf16", "sample_packing"}
        if not must.issubset(cfg) or not set(cfg).issubset(all_k):
            return u.inv(tid, "bad_input")
        if cfg["adapter"] not in {"lora", "qlora", "full"}:
            return u.inv(tid, "bad_input")
        sl = u.csv_int(cfg["sequence_len"], 128, 131072)
        r = u.csv_int(cfg["lora_r"], 1, 512)
        a = u.csv_int(cfg["lora_alpha"], 1, 1024)
        mb = u.csv_int(cfg["micro_batch"], 1, 256)
        ga = u.csv_int(cfg["grad_accum"], 1, 512)
        dr = u.csv_int(cfg.get("lora_dropout_x100", "0"), 0, 50)
        if any(x is None for x in (sl, r, a, mb, ga, dr)):
            return u.inv(tid, "bad_input")
        if cfg.get("bf16", "false") not in {"true", "false"} or cfg.get("sample_packing", "false") not in {"true", "false"}:
            return u.inv(tid, "bad_input")
        rat = rhe(a * 100, r)
        s_ok = not (sl > lim)
        l_ok = (cfg["adapter"] == "full") or (r <= a and rat <= 400 and dr <= 20)
        return {
            "task_id": tid,
            "status": "valid",
            "seq_len": sl,
            "eff_batch": mb * ga,
            "lora_scale_x100": rat,
            "seq_ok": s_ok,
            "lora_ok": l_ok,
            "cfg_ok": s_ok and l_ok,
        }

    CHECK_FNS = {
        "sec-agent-skill-md-budget": fn_check_skl_bgt,
        "sec-agent-tool-allowlist-lint": fn_check_tol_alw,
        "sec-amd-rocm-smi-health": fn_check_rcm_hlt,
        "sec-asr-diarization-rttm-chk": fn_check_asr_rtm,
        "sec-axolotl-trl-yaml-lint": fn_check_axo_yml,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "bnt_yml": "sec-bentoml-bentofile-lint",
        "bm25_st": "sec-bm25-stopwords-stem-audit",
        "chk_cov": "sec-checker-selftest-coverage",
        "cmf_nod": "sec-comfyui-workflow-node-lint",
        "ctx_pck": "sec-context-window-pack-plan",
    }

    def fn_check_bnt_yml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        if set(d) - set(req):
            return u.inv(tid, "bad_shape")
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        txt = d["bento_yaml"]
        if type(txt) is not str:
            return u.inv(tid, "bad_input")
        for ch in txt:
            oc = ord(ch)
            if oc < 32 or oc >= 127:
                return u.inv(tid, "bad_input")
        sec = {}
        for part in txt.strip().split("|"):
            ep = part.find("=")
            if ep <= 0 or ep == len(part) - 1:
                return u.inv(tid, "bad_input")
            k, v = part[:ep].strip(), part[ep + 1:].strip()
            if not k or not v or k in sec:
                return u.inv(tid, "bad_input")
            sec[k] = v
        if not {"service", "include", "pkgs"}.issubset(sec) or not set(sec).issubset({"service", "include", "exclude", "pkgs"}):
            return u.inv(tid, "bad_input")
        sv = sec["service"]
        cp = sv.find(":")
        if cp <= 0 or cp == len(sv) - 1:
            return u.inv(tid, "bad_input")
        inc_l = [i.strip() for i in sec["include"].split(",") if i.strip()]
        exc_l = [i.strip() for i in sec.get("exclude", "").split(",") if i.strip()]
        pkg_l = [i.strip() for i in sec["pkgs"].split(",") if i.strip()]
        if len(inc_l) < 1 or len(inc_l) > 20 or len(pkg_l) < 1 or len(pkg_l) > 20 or len(exc_l) > 20:
            return u.inv(tid, "bad_input")
        pin_n = 0
        for pk in pkg_l:
            idx = pk.find("==")
            if idx > 0 and idx + 2 < len(pk):
                vv = pk[idx + 2:]
                if "<" not in vv and ">" not in vv and "*" not in vv:
                    pin_n += 1
        b_cnt = 0
        for pat in inc_l:
            if pat in {"*", "**", "**/*", ".", "./"}:
                b_cnt += 1
        s_risk = 0
        bad_toks = (".env", ".pem", ".key", "id_rsa", "secret")
        exc_set = set(exc_l)
        for pat in inc_l:
            low = pat.lower()
            if any(bt in low for bt in bad_toks) and pat not in exc_set:
                s_risk += 1
        if b_cnt > 0 and not any(".env" in e.lower() for e in exc_l):
            s_risk += 1
        unp = len(pkg_l) - pin_n
        return {
            "task_id": tid,
            "status": "valid",
            "pkg_count": len(pkg_l),
            "pinned_count": pin_n,
            "unpinned_count": unp,
            "include_count": len(inc_l),
            "broad_includes": b_cnt,
            "secret_risks": s_risk,
            "bento_ok": (unp + b_cnt + s_risk) == 0,
        }

    def fn_check_bm25_st(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        i = u.int_in(d["idx_sw"], 0, 5000)
        q = u.int_in(d["qry_sw"], 0, 5000)
        s = u.int_in(d["stm_eq"], 0, 1)
        t = u.int_in(d["tok_eq"], 0, 1)
        if any(x is None for x in (i, q, s, t)):
            return u.inv(tid, "bad_input")
        gap = i - q if i >= q else q - i
        return {
            "task_id": tid,
            "status": "valid",
            "sw_dif": gap,
            "par_ok": not (gap >= 1) and (s + t == 2),
        }

    def fn_check_chk_cov(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["pos_cnt"], 1, 500)
        k = u.int_in(d["neg_cnt"], 0, 500)
        f = u.int_in(d["neg_fl"], 0, 500)
        m = u.int_in(d["min_neg"], 1, 500)
        if any(x is None for x in (p, k, f, m)) or f > k:
            return u.inv(tid, "bad_input")
        leak = k - f
        return {
            "task_id": tid,
            "status": "valid",
            "neg_esc": leak,
            "tst_ok": not (k < m) and not (leak >= 1),
        }

    def fn_check_cmf_nod(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["nod_tot"], 1, 1000)
        b = u.int_in(d["brk_lnk"], 0, 1000)
        w = u.int_in(d["img_w"], 64, 4096)
        h = u.int_in(d["img_h"], 64, 4096)
        if any(x is None for x in (n, b, w, h)):
            return u.inv(tid, "bad_input")
        al = ((w & 7) + (h & 7)) == 0
        area = w * h
        return {
            "task_id": tid,
            "status": "valid",
            "px_cnt": area,
            "mul8_ok": al,
            "wf_ok": not (b >= 1) and al,
        }

    def fn_check_ctx_pck(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["sys_tok"], 1, 65536)
        k = u.int_in(d["doc_tok"], 0, 10**6)
        o = u.int_in(d["out_tok"], 1, 65536)
        m = u.int_in(d["max_ctx"], 256, 10**6)
        if any(x is None for x in (s, k, o, m)):
            return u.inv(tid, "bad_input")
        used = sum((s, k, o))
        free = m - used
        return {
            "task_id": tid,
            "status": "valid",
            "use_tok": used,
            "rem_tok": free,
            "pck_ok": not (free < 0),
        }

    CHECK_FNS = {
        "sec-bentoml-bentofile-lint": fn_check_bnt_yml,
        "sec-bm25-stopwords-stem-audit": fn_check_bm25_st,
        "sec-checker-selftest-coverage": fn_check_chk_cov,
        "sec-comfyui-workflow-node-lint": fn_check_cmf_nod,
        "sec-context-window-pack-plan": fn_check_ctx_pck,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Workload token logs + provider price table to exact cloud-vs-local ROI": "api-token-cost-estimator",
  "Fine-tuning chat JSONL to role-alternation & empty-turn validator": "chat-jsonl-role-lint",
  "Markdown/code docs to overlap-verified, heading-preserving chunk JSONL": "embedding-chunk-boundary",
  "Model arch JSON (layers/KV heads/quant) to exact RAM/VRAM budget table": "gguf-vram-kv-calculator",
  "Model eval JSONs + license to HuggingFace README YAML frontmatter": "model-card-metadata-yaml",
  "Prompt template files + caller payloads to missing/unused var diff": "prompt-template-var-audit",
  "RAG answer + retrieved chunks to exact citation & claim-support audit": "rag-citation-grounding-check",
  "Agent2Agent /.well-known/agent.json card to spec lint": "sec-a2a-agent-card-lint",
  "Agent harness run config JSON to finite step/cost/time guard": "sec-agent-loop-budget-guard",
  "Agent skill folder to SKILL.md line-cap & ref-link audit": "sec-agent-skill-md-budget",
  "Autonomous agent tool policy JSON to approval-gate audit": "sec-agent-tool-allowlist-lint",
  "ROCm rocm-smi JSON / macmon stats to GFX arch & VRAM card": "sec-amd-rocm-smi-health",
  "Speaker diarization RTTM file to overlap & duration bounds": "sec-asr-diarization-rttm-chk",
  "Axolotl / LLaMA-Factory training YAML to seq_len & LoRA lint": "sec-axolotl-trl-yaml-lint",
  "BentoML bentofile.yaml to pinned deps & include/exclude lint": "sec-bentoml-bentofile-lint",
  "Hybrid search index/query config JSON to analyzer parity check": "sec-bm25-stopwords-stem-audit",
  "Deterministic checker + unit tests to negative-case audit": "sec-checker-selftest-coverage",
  "ComfyUI workflow_api.json to broken link & resolution lint": "sec-comfyui-workflow-node-lint",
  "Ranked doc chunks + max_ctx to deterministic greedy pack plan": "sec-context-window-pack-plan"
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
