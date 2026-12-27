#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-13 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
    "sec-eval-bare-vs-distill-diff": ('suite', 'bare_pass', 'dist_pass', 'total'),
    "sec-gpu-nvidia-smi-telemetry": ('gpu_id', 'temp_c', 'ecc_err'),
    "sec-image-dataset-res-audit": ('width', 'height'),
    "sec-llamacpp-bench-csv-rollup": ('base_tps', 'cand_tps'),
    "sec-local-whisper-queue-size": ('audio_min', 'rtf_x100'),
    "sec-model-quant-ram-matrix": ('model_id', 'params_m', 'ram_mb'),
    "sec-prompt-diff-ab-metrics": ('v1_tok', 'v2_tok'),
    "sec-tts-pronounce-lexicon": ('word_cnt', 'dup_cnt'),
    "sec-vad-silero-chunk-audit": ('start_ms', 'end_ms', 'dur_ms'),
    "sec-wandb-mlflow-run-compare": ('run_id', 'best_loss_milli', 'has_nan'),
    "sec-whisper-ggml-vram-bench": ('vram_mb', 'budget_mb'),
    "sec-whisper-srt-align-check": ('last_end_s', 'audio_s'),
    "android-manifest-perm-audit": ('exported', 'perm_ok'),
    "app-icon-asset-audit": ('req_sizes', 'got_sizes', 'has_alpha'),
    "deeplink-aasa-assetlinks": ('app_id', 'path_pfx'),
    "ios-entitlements-diff": ('dbg_aps', 'rel_aps'),
    "ios-info-plist-privacy-lint": ('ats_open', 'missing_ns'),
    "ios-privacy-manifest-xml": ('tracking', 'api_cnt'),
    "mobile-crash-group-triage": ('top_frame', 'hits'),
    "mobile-strings-parity": ('src_ph', 'dst_ph'),
}


def _is_digits(tok: str, allow_neg: bool = False) -> bool:
    if not tok:
        return False
    body = tok[1:] if (allow_neg and tok[0] == "-") else tok
    return bool(body) and all("0" <= ch <= "9" for ch in body)


def _ok_text(val: Any) -> bool:
    return type(val) is str and bool(val.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in val)


def _plist(val: Any) -> list[str] | None:
    if not _ok_text(val):
        return None
    parts = [x.strip() for x in val.split("|")]
    return parts if all(parts) else None


def _pints(val: Any, allow_neg: bool = False) -> list[int] | None:
    parts = _plist(val)
    if parts is None:
        return None
    out: list[int] = []
    for p in parts:
        if not _is_digits(p, allow_neg):
            return None
        out.append(int(p))
    return out


def _inv(wf: str, err: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": err}


def _need(wf: str, ks: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(ks)}



def _r_ev(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    su, bp, dp, tot = f["suite"], f["bare_pass"], f["dist_pass"], f["total"]
    if not _ok_text(su) or type(bp) is not int or type(dp) is not int or type(tot) is not int or tot <= 0 or bp < 0 or dp < 0 or bp > tot or dp > tot: return _inv(wf)
    return {"task_id": wf, "status": "valid", "suite": su.strip().lower(), "lift_cnt": dp - bp, "dist_pct": (dp * 100) // tot}

def _r_gpu(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    gi, tc, ec = f["gpu_id"], f["temp_c"], f["ecc_err"]
    if not _ok_text(gi) or type(tc) is not int or type(ec) is not int or tc < 0 or ec < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "gpu_id": gi.strip().lower(), "thermal_ok": tc < 85, "ecc_ok": ec == 0}

def _r_img(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w, h = f["width"], f["height"]
    if type(w) is not int or type(h) is not int or w <= 0 or h <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "megapixels_x10": (w * h) // 100000, "keep": w >= 256 and h >= 256}

def _r_lbm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bt, ct = f["base_tps"], f["cand_tps"]
    if type(bt) is not int or type(ct) is not int or bt <= 0 or ct <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "speedup_x100": (ct * 100) // bt, "faster": ct > bt}

def _r_wq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    am, rt = f["audio_min"], f["rtf_x100"]
    if type(am) is not int or type(rt) is not int or am <= 0 or rt <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "proc_sec": (am * 60 * rt) // 100}

def _r_qram(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mi, pm, rm = f["model_id"], f["params_m"], f["ram_mb"]
    if not _ok_text(mi) or type(pm) is not int or type(rm) is not int or pm <= 0 or rm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "model_id": mi.strip(), "toaster_ok": pm <= 3000 and rm <= 2500}

def _r_pab(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    v1, v2 = f["v1_tok"], f["v2_tok"]
    if type(v1) is not int or type(v2) is not int or v1 <= 0 or v2 <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "tok_delta": v2 - v1, "shorter": v2 < v1}

def _r_tts(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wc, dc = f["word_cnt"], f["dup_cnt"]
    if type(wc) is not int or type(dc) is not int or wc < 0 or dc < 0 or dc > wc: return _inv(wf)
    return {"task_id": wf, "status": "valid", "lexicon_ok": dc == 0, "unique_cnt": wc - dc}

def _r_vad(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    st, en, du = f["start_ms"], f["end_ms"], f["dur_ms"]
    if type(st) is not int or type(en) is not int or type(du) is not int or st < 0 or en < 0 or du <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "bounds_ok": st < en <= du, "span_ms": max(0, en - st)}

def _r_wdb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ri, bl, hn = f["run_id"], f["best_loss_milli"], f["has_nan"]
    if not _ok_text(ri) or type(bl) is not int or bl < 0 or type(hn) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "run_id": ri.strip(), "healthy_run": not hn, "best_loss_milli": bl}

def _r_wvrm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vm, bm = f["vram_mb"], f["budget_mb"]
    if type(vm) is not int or type(bm) is not int or vm <= 0 or bm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "fits": vm <= bm, "headroom_mb": bm - vm}

def _r_wsrt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    le, au = f["last_end_s"], f["audio_s"]
    if type(le) is not int or type(au) is not int or le < 0 or au <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "aligned_ok": le <= au + 2, "drift_s": le - au}

def _r_and(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ex, po = f["exported"], f["perm_ok"]
    if type(ex) is not bool or type(po) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_component": (not ex) or po}

def _r_icon(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rq, gt, ha = f["req_sizes"], f["got_sizes"], f["has_alpha"]
    if type(rq) is not int or type(gt) is not int or rq <= 0 or gt < 0 or type(ha) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing_cnt": max(0, rq - gt), "store_ok": gt >= rq and not ha}

def _r_dlnk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ai, pp = f["app_id"], f["path_pfx"]
    if not _ok_text(ai) or not _ok_text(pp) or not pp.startswith("/"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "app_id": ai.strip(), "path_pfx": pp.strip()}

def _r_ient(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    da, ra = f["dbg_aps"], f["rel_aps"]
    if da not in ("development", "production") or ra not in ("development", "production"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "release_ok": ra == "production"}

def _r_ipls(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ao, mn = f["ats_open"], f["missing_ns"]
    if type(ao) is not bool or type(mn) is not int or mn < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "privacy_ok": (not ao) and mn == 0}

def _r_iprv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tr, ac = f["tracking"], f["api_cnt"]
    if type(tr) is not bool or type(ac) is not int or ac < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "needs_att": tr, "api_cnt": ac}

def _r_crsh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tf, ht = f["top_frame"], f["hits"]
    if not _ok_text(tf) or type(ht) is not int or ht <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "sig": tf.strip(), "sev": "p0" if ht >= 50 else "p1"}

def _r_mstr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, dp = f["src_ph"], f["dst_ph"]
    if type(sp) is not int or type(dp) is not int or sp < 0 or dp < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "parity_ok": sp == dp}

HANDLERS = {
    "sec-eval-bare-vs-distill-diff": _r_ev, "sec-gpu-nvidia-smi-telemetry": _r_gpu,
    "sec-image-dataset-res-audit": _r_img, "sec-llamacpp-bench-csv-rollup": _r_lbm,
    "sec-local-whisper-queue-size": _r_wq, "sec-model-quant-ram-matrix": _r_qram,
    "sec-prompt-diff-ab-metrics": _r_pab, "sec-tts-pronounce-lexicon": _r_tts,
    "sec-vad-silero-chunk-audit": _r_vad, "sec-wandb-mlflow-run-compare": _r_wdb,
    "sec-whisper-ggml-vram-bench": _r_wvrm, "sec-whisper-srt-align-check": _r_wsrt,
    "android-manifest-perm-audit": _r_and, "app-icon-asset-audit": _r_icon,
    "deeplink-aasa-assetlinks": _r_dlnk, "ios-entitlements-diff": _r_ient,
    "ios-info-plist-privacy-lint": _r_ipls, "ios-privacy-manifest-xml": _r_iprv,
    "mobile-crash-group-triage": _r_crsh, "mobile-strings-parity": _r_mstr,
}



def render(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _inv(wf, "bad_shape")
    allowed = set(WF_FIELDS[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _inv(wf)
    missing = [k for k in WF_FIELDS[wf] if k not in fields or fields[k] is None or fields[k] == ""]
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    print(json.dumps(render(obj), separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
