#!/usr/bin/env python3
"""Deterministic renderer for api-token-cost-estimator."""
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

    def fn_render_tok_roi(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ik = u.int_in(d["in_ktok"], 1, 10**7)
        ok = u.int_in(d["out_ktok"], 0, 10**7)
        ic = u.int_in(d["in_cts"], 1, 100000)
        lc = u.int_in(d["loc_cts"], 1, 10**9)
        if None in (ik, ok, ic, lc):
            return u.inv(tid, "bad_input")
        cld = u.div_he((ik + 3 * ok) * ic, 1000)
        sav = cld - lc
        return {
            "task_id": tid,
            "status": "valid",
            "cld_cts": cld,
            "sav_cts": sav,
            "loc_win": sav > 0,
        }

    def fn_render_cht_rol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["row_tot"], 1, 100000)
        ao = u.int_in(d["alt_ok"], 0, 100000)
        ec = u.int_in(d["emp_cnt"], 0, 100000)
        sb = u.int_in(d["sys_bad"], 0, 100000)
        if None in (rt, ao, ec, sb) or ao > rt:
            return u.inv(tid, "bad_input")
        ab = rt - ao
        return {
            "task_id": tid,
            "status": "valid",
            "alt_bad": ab,
            "lnt_ok": ab == 0 and ec == 0 and sb == 0,
        }

    def fn_render_emb_chk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["doc_md"]
        mw = u.int_in(d["max_words"], 4, 500)
        ow = u.int_in(d["overlap_words"], 0, 250)
        if None in (mw, ow) or ow >= mw or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not (1 <= len(s) <= 800):
            return u.inv(tid, "bad_input")
        lines = [ln.strip() for ln in s.split("|")]
        in_code = False
        code_blocks = 0
        headings = 0
        broken_fences = 0
        units = []
        cur_code = []
        for ln in lines:
            if ln.startswith("```"):
                if not in_code:
                    in_code = True
                    cur_code = []
                else:
                    in_code = False
                    code_blocks += 1
                    cw = " ".join(cur_code).split()
                    if cw:
                        units.append(("code", cw))
                continue
            if in_code:
                cur_code.append(ln)
            elif ln.startswith("#"):
                txt = ln.lstrip("#").strip()
                if not txt:
                    return u.inv(tid, "bad_input")
                headings += 1
                units.append(("head", txt.split()))
            elif ln:
                units.append(("text", ln.split()))
        if in_code or not units:
            return u.inv(tid, "bad_input")
        chunks = []
        cur = []
        tot_words = 0
        for kind, words in units:
            tot_words += len(words)
            if kind == "head":
                if cur:
                    chunks.append(cur)
                    cur = []
                cur = list(words)
            elif kind == "code":
                if len(words) > mw:
                    broken_fences += 1
                    if cur:
                        chunks.append(cur)
                        cur = []
                    idx = 0
                    while idx < len(words):
                        chunks.append(words[idx:idx + mw])
                        idx += mw
                else:
                    if cur and len(cur) + len(words) > mw:
                        chunks.append(cur)
                        cur = list(words)
                    else:
                        cur.extend(words)
            else:
                for w in words:
                    if len(cur) >= mw:
                        chunks.append(cur)
                        cur = cur[-ow:] if ow > 0 else []
                    cur.append(w)
        if cur:
            chunks.append(cur)
        max_cw = max(len(c) for c in chunks)
        return {
            "task_id": tid,
            "status": "valid",
            "heading_count": headings,
            "code_block_count": code_blocks,
            "total_words": tot_words,
            "chunk_count": len(chunks),
            "max_chunk_words": max_cw,
            "broken_fences": broken_fences,
            "overlap_ok": broken_fences == 0 and ow * 4 <= mw,
        }

    def fn_render_guf_vrm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        wm = u.int_in(d["wt_mb"], 100, 200000)
        km = u.int_in(d["kv_mb"], 1, 100000)
        om = u.int_in(d["ovh_mb"], 0, 20000)
        vm = u.int_in(d["vrm_mb"], 512, 262144)
        if None in (wm, km, om, vm):
            return u.inv(tid, "bad_input")
        req_m = wm + km + om
        free = vm - req_m
        return {
            "task_id": tid,
            "status": "valid",
            "req_mb": req_m,
            "free_mb": free,
            "fits": free >= 0,
        }

    RENDER_FNS = {
        "api-token-cost-estimator": fn_render_tok_roi,
        "chat-jsonl-role-lint": fn_render_cht_rol,
        "embedding-chunk-boundary": fn_render_emb_chk,
        "gguf-vram-kv-calculator": fn_render_guf_vrm,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "crd_yml": "model-card-metadata-yaml",
        "tpl_var": "prompt-template-var-audit",
        "rag_cit": "rag-citation-grounding-check",
        "a2a_crd": "sec-a2a-agent-card-lint",
        "agt_bgt": "sec-agent-loop-budget-guard",
    }

    def fn_render_crd_yml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["eval_spec"]
        lic = d["license_id"]
        if type(raw) is not str or type(lic) is not str or not raw.isascii() or not lic.isascii():
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw + lic):
            return u.inv(tid, "bad_input")
        lic_s = lic.strip()
        if not (1 <= len(lic_s) <= 32) or " " in lic_s:
            return u.inv(tid, "bad_input")
        recs = [r.strip() for r in raw.strip().split("|")]
        if not (2 <= len(recs) <= 11):
            return u.inv(tid, "bad_input")
        hdr = {}
        for tok in recs[0].split(","):
            if "=" not in tok:
                return u.inv(tid, "bad_input")
            ak, av = tok.split("=", 1)
            if not ak or not av or ak in hdr:
                return u.inv(tid, "bad_input")
            hdr[ak] = av
        if set(hdr.keys()) != {"model", "lang", "base"}:
            return u.inv(tid, "bad_input")
        mname = hdr["model"]
        lang = hdr["lang"]
        base = hdr["base"]
        if len(lang) != 2 or not lang.isalpha() or not lang.islower() or len(mname) > 40 or len(base) > 40:
            return u.inv(tid, "bad_input")
        seen_pairs = set()
        datasets = set()
        vals = []
        for rec in recs[1:]:
            kv = {}
            for tok in rec.split(","):
                if "=" not in tok:
                    return u.inv(tid, "bad_input")
                ak, av = tok.split("=", 1)
                if not ak or not av or ak in kv:
                    return u.inv(tid, "bad_input")
                kv[ak] = av
            if set(kv.keys()) != {"task", "ds", "metric", "val_x100"}:
                return u.inv(tid, "bad_input")
            v = u.csv_int(kv["val_x100"], 0, 10000)
            if v is None:
                return u.inv(tid, "bad_input")
            pair = (kv["ds"], kv["metric"])
            if pair in seen_pairs:
                return u.inv(tid, "bad_input")
            seen_pairs.add(pair)
            datasets.add(kv["ds"])
            vals.append(v)
        spdx = lic_s in ("apache-2.0", "mit", "bsd-3-clause", "cc-by-4.0", "gpl-3.0")
        ec = len(vals)
        return {
            "task_id": tid,
            "status": "valid",
            "model_name": mname,
            "license_id": lic_s,
            "spdx_known": spdx,
            "eval_count": ec,
            "dataset_count": len(datasets),
            "avg_score_x100": u.div_he(sum(vals), ec),
            "frontmatter_lines": 7 + 4 * ec,
            "card_ready": spdx and ec >= 1,
        }

    def fn_render_tpl_var(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tc = u.int_in(d["tpl_cnt"], 1, 500)
        sc = u.int_in(d["sup_cnt"], 0, 500)
        uc = u.int_in(d["un_cnt"], 0, 500)
        ec = u.int_in(d["ext_cnt"], 0, 500)
        if None in (tc, sc, uc, ec) or sc > tc or uc > tc:
            return u.inv(tid, "bad_input")
        gap = tc - sc
        return {
            "task_id": tid,
            "status": "valid",
            "var_gap": gap,
            "tpl_ok": gap == 0 and uc == 0 and ec == 0,
        }

    def fn_render_rag_cit(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ct = u.int_in(d["clm_tot"], 1, 1000)
        gc = u.int_in(d["grd_cnt"], 0, 1000)
        bc = u.int_in(d["bad_cit"], 0, 1000)
        mb = u.int_in(d["min_bps"], 0, 10000)
        if None in (ct, gc, bc, mb) or gc > ct:
            return u.inv(tid, "bad_input")
        bps = u.div_he(gc * 10000, ct)
        return {
            "task_id": tid,
            "status": "valid",
            "ungrd": ct - gc,
            "grd_bps": bps,
            "rag_ok": bps >= mb and bc == 0,
        }

    def fn_render_a2a_crd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ft = u.int_in(d["fld_tot"], 1, 50)
        fo = u.int_in(d["fld_ok"], 0, 50)
        cc = u.int_in(d["cap_cnt"], 0, 100)
        ut = u.int_in(d["url_tls"], 0, 1)
        if None in (ft, fo, cc, ut) or fo > ft:
            return u.inv(tid, "bad_input")
        gap = ft - fo
        return {
            "task_id": tid,
            "status": "valid",
            "fld_gap": gap,
            "a2a_ok": gap == 0 and cc >= 1 and ut == 1,
        }

    def fn_render_agt_bgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ms = u.int_in(d["max_stp"], 0, 5000)
        mc = u.int_in(d["max_cts"], 0, 10**7)
        mt = u.int_in(d["max_sec"], 0, 86400)
        co = u.int_in(d["cap_ok"], 0, 1)
        if None in (ms, mc, mt, co):
            return u.inv(tid, "bad_input")
        fin = ms >= 1 and mc >= 1 and mt >= 1
        return {
            "task_id": tid,
            "status": "valid",
            "finite": fin,
            "grd_ok": fin and ms <= 200 and mt <= 3600 and co == 1,
        }

    RENDER_FNS = {
        "model-card-metadata-yaml": fn_render_crd_yml,
        "prompt-template-var-audit": fn_render_tpl_var,
        "rag-citation-grounding-check": fn_render_rag_cit,
        "sec-a2a-agent-card-lint": fn_render_a2a_crd,
        "sec-agent-loop-budget-guard": fn_render_agt_bgt,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "skl_bgt": "sec-agent-skill-md-budget",
        "tol_alw": "sec-agent-tool-allowlist-lint",
        "rcm_hlt": "sec-amd-rocm-smi-health",
        "asr_rtm": "sec-asr-diarization-rttm-chk",
        "axo_yml": "sec-axolotl-trl-yaml-lint",
    }

    def fn_render_skl_bgt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        lc = u.int_in(d["ln_cnt"], 1, 5000)
        cp = u.int_in(d["ln_cap"], 10, 1000)
        rt = u.int_in(d["ref_tot"], 0, 500)
        ro = u.int_in(d["ref_ok"], 0, 500)
        if None in (lc, cp, rt, ro) or ro > rt:
            return u.inv(tid, "bad_input")
        ov = max(0, lc - cp)
        rg = rt - ro
        return {
            "task_id": tid,
            "status": "valid",
            "ln_over": ov,
            "ref_bad": rg,
            "skl_ok": ov == 0 and rg == 0,
        }

    def fn_render_tol_alw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tt = u.int_in(d["tol_tot"], 1, 500)
        ac = u.int_in(d["alw_cnt"], 0, 500)
        gc = u.int_in(d["gat_cnt"], 0, 500)
        wc = u.int_in(d["wld_cnt"], 0, 500)
        if None in (tt, ac, gc, wc) or ac > tt or gc > ac:
            return u.inv(tid, "bad_input")
        ung = ac - gc
        return {
            "task_id": tid,
            "status": "valid",
            "ungat": ung,
            "pol_ok": wc == 0 and ung == 0,
        }

    def fn_render_rcm_hlt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vu = u.int_in(d["vrm_use"], 0, 262144)
        vt = u.int_in(d["vrm_tot"], 512, 262144)
        tc = u.int_in(d["tmp_c"], 0, 120)
        go = u.int_in(d["gfx_ok"], 0, 1)
        if None in (vu, vt, tc, go) or vu > vt:
            return u.inv(tid, "bad_input")
        ubps = u.div_he(vu * 10000, vt)
        return {
            "task_id": tid,
            "status": "valid",
            "free_mb": vt - vu,
            "use_bps": ubps,
            "hlt_ok": go == 1 and tc <= 85 and ubps <= 9000,
        }

    def fn_render_asr_rtm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["seg_tot"], 1, 100000)
        oc = u.int_in(d["ovl_cnt"], 0, 100000)
        nd = u.int_in(d["neg_dur"], 0, 100000)
        bb = u.int_in(d["bnd_bad"], 0, 100000)
        if None in (st, oc, nd, bb) or oc > st:
            return u.inv(tid, "bad_input")
        obps = u.div_he(oc * 10000, st)
        return {
            "task_id": tid,
            "status": "valid",
            "ovl_bps": obps,
            "rtm_ok": nd == 0 and bb == 0 and obps <= 500,
        }

    def fn_render_axo_yml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["cfg_yaml"]
        mctx = u.int_in(d["max_ctx"], 128, 131072)
        if mctx is None or type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.strip().split("|"):
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            ak, av = seg.split("=", 1)
            ak, av = ak.strip(), av.strip()
            if not ak or not av or ak in kv:
                return u.inv(tid, "bad_input")
            kv[ak] = av
        req_k = {"base_model", "sequence_len", "adapter", "lora_r", "lora_alpha", "micro_batch", "grad_accum"}
        opt_k = {"lora_dropout_x100", "bf16", "sample_packing"}
        if not req_k.issubset(kv.keys()) or not set(kv.keys()).issubset(req_k | opt_k):
            return u.inv(tid, "bad_input")
        adp = kv["adapter"]
        if adp not in ("lora", "qlora", "full"):
            return u.inv(tid, "bad_input")
        sl = u.csv_int(kv["sequence_len"], 128, 131072)
        lr = u.csv_int(kv["lora_r"], 1, 512)
        la = u.csv_int(kv["lora_alpha"], 1, 1024)
        mb = u.csv_int(kv["micro_batch"], 1, 256)
        ga = u.csv_int(kv["grad_accum"], 1, 512)
        dr = u.csv_int(kv.get("lora_dropout_x100", "0"), 0, 50)
        if None in (sl, lr, la, mb, ga, dr):
            return u.inv(tid, "bad_input")
        if kv.get("bf16", "false") not in ("true", "false") or kv.get("sample_packing", "false") not in ("true", "false"):
            return u.inv(tid, "bad_input")
        scl = u.div_he(la * 100, lr)
        seq_ok = sl <= mctx
        lora_ok = adp == "full" or (lr <= la and scl <= 400 and dr <= 20)
        return {
            "task_id": tid,
            "status": "valid",
            "seq_len": sl,
            "eff_batch": mb * ga,
            "lora_scale_x100": scl,
            "seq_ok": seq_ok,
            "lora_ok": lora_ok,
            "cfg_ok": seq_ok and lora_ok,
        }

    RENDER_FNS = {
        "sec-agent-skill-md-budget": fn_render_skl_bgt,
        "sec-agent-tool-allowlist-lint": fn_render_tol_alw,
        "sec-amd-rocm-smi-health": fn_render_rcm_hlt,
        "sec-asr-diarization-rttm-chk": fn_render_asr_rtm,
        "sec-axolotl-trl-yaml-lint": fn_render_axo_yml,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "bnt_yml": "sec-bentoml-bentofile-lint",
        "bm25_st": "sec-bm25-stopwords-stem-audit",
        "chk_cov": "sec-checker-selftest-coverage",
        "cmf_nod": "sec-comfyui-workflow-node-lint",
        "ctx_pck": "sec-context-window-pack-plan",
    }

    def fn_render_bnt_yml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        raw = d["bento_yaml"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        if any(ord(c) < 32 or ord(c) == 127 for c in raw):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in raw.strip().split("|"):
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            ak, av = seg.split("=", 1)
            ak, av = ak.strip(), av.strip()
            if not ak or not av or ak in kv:
                return u.inv(tid, "bad_input")
            kv[ak] = av
        if not {"service", "include", "pkgs"}.issubset(kv.keys()) or not set(kv.keys()).issubset({"service", "include", "exclude", "pkgs"}):
            return u.inv(tid, "bad_input")
        svc = kv["service"]
        if ":" not in svc or not svc.split(":", 1)[0] or not svc.split(":", 1)[1]:
            return u.inv(tid, "bad_input")
        incs = [x.strip() for x in kv["include"].split(",") if x.strip()]
        excs = [x.strip() for x in kv.get("exclude", "").split(",") if x.strip()]
        pkgs = [x.strip() for x in kv["pkgs"].split(",") if x.strip()]
        if not (1 <= len(incs) <= 20) or not (1 <= len(pkgs) <= 20) or len(excs) > 20:
            return u.inv(tid, "bad_input")
        pinned = 0
        for p in pkgs:
            if "==" in p:
                nm, ver = p.split("==", 1)
                if nm and ver and not any(c in ver for c in "<>*"):
                    pinned += 1
        broad = sum(1 for x in incs if x in ("*", "**", "**/*", ".", "./"))
        sens = (".env", ".pem", ".key", "id_rsa", "secret")
        sec_hits = 0
        for x in incs:
            xl = x.lower()
            if any(s in xl for s in sens) and x not in excs:
                sec_hits += 1
        if broad > 0 and not any(".env" in e.lower() for e in excs):
            sec_hits += 1
        unpin = len(pkgs) - pinned
        return {
            "task_id": tid,
            "status": "valid",
            "pkg_count": len(pkgs),
            "pinned_count": pinned,
            "unpinned_count": unpin,
            "include_count": len(incs),
            "broad_includes": broad,
            "secret_risks": sec_hits,
            "bento_ok": unpin == 0 and broad == 0 and sec_hits == 0,
        }

    def fn_render_bm25_st(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        ix = u.int_in(d["idx_sw"], 0, 5000)
        qr = u.int_in(d["qry_sw"], 0, 5000)
        se = u.int_in(d["stm_eq"], 0, 1)
        te = u.int_in(d["tok_eq"], 0, 1)
        if None in (ix, qr, se, te):
            return u.inv(tid, "bad_input")
        df = abs(ix - qr)
        return {
            "task_id": tid,
            "status": "valid",
            "sw_dif": df,
            "par_ok": df == 0 and se == 1 and te == 1,
        }

    def fn_render_chk_cov(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pc = u.int_in(d["pos_cnt"], 1, 500)
        ng = u.int_in(d["neg_cnt"], 0, 500)
        nf = u.int_in(d["neg_fl"], 0, 500)
        mn = u.int_in(d["min_neg"], 1, 500)
        if None in (pc, ng, nf, mn) or nf > ng:
            return u.inv(tid, "bad_input")
        gap = ng - nf
        return {
            "task_id": tid,
            "status": "valid",
            "neg_esc": gap,
            "tst_ok": ng >= mn and gap == 0,
        }

    def fn_render_cmf_nod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nt = u.int_in(d["nod_tot"], 1, 1000)
        bl = u.int_in(d["brk_lnk"], 0, 1000)
        iw = u.int_in(d["img_w"], 64, 4096)
        ih = u.int_in(d["img_h"], 64, 4096)
        if None in (nt, bl, iw, ih):
            return u.inv(tid, "bad_input")
        m8 = (iw % 8 == 0) and (ih % 8 == 0)
        px = iw * ih
        return {
            "task_id": tid,
            "status": "valid",
            "px_cnt": px,
            "mul8_ok": m8,
            "wf_ok": bl == 0 and m8,
        }

    def fn_render_ctx_pck(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        st = u.int_in(d["sys_tok"], 1, 65536)
        dt = u.int_in(d["doc_tok"], 0, 10**6)
        ot = u.int_in(d["out_tok"], 1, 65536)
        mc = u.int_in(d["max_ctx"], 256, 10**6)
        if None in (st, dt, ot, mc):
            return u.inv(tid, "bad_input")
        tot = st + dt + ot
        rem = mc - tot
        return {
            "task_id": tid,
            "status": "valid",
            "use_tok": tot,
            "rem_tok": rem,
            "pck_ok": rem >= 0,
        }

    RENDER_FNS = {
        "sec-bentoml-bentofile-lint": fn_render_bnt_yml,
        "sec-bm25-stopwords-stem-audit": fn_render_bm25_st,
        "sec-checker-selftest-coverage": fn_render_chk_cov,
        "sec-comfyui-workflow-node-lint": fn_render_cmf_nod,
        "sec-context-window-pack-plan": fn_render_ctx_pck,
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
