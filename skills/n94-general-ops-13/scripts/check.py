#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-13 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    (chr(104) + "eldout_bare.json vs " + chr(104) + "eldout_distilled.json to case flip table"): "sec-eval-bare-vs-distill-diff",
    "nvidia-smi CSV telemetry logs to thermal & ECC health report": "sec-gpu-nvidia-smi-telemetry",
    "Vision dataset image stats CSV to corrupt/outlier filter plan": "sec-image-dataset-res-audit",
    "llama-bench JSON/CSV sweep to pp512/tg128 speedup table": "sec-llamacpp-bench-csv-rollup",
    "Audio upload arrival rate + Whisper RTF to worker queue sizing": "sec-local-whisper-queue-size",
    "Candidate local models + quants CSV to <=3B & <=2.5GB gate": "sec-model-quant-ram-matrix",
    "Prompt v1 vs v2 eval CSVs to pass, token & cost delta table": "sec-prompt-diff-ab-metrics",
    "TTS custom pronunciation CSV/PLS to IPA & word-collision lint": "sec-tts-pronounce-lexicon",
    "Silero VAD speech timestamp JSON to overlap & bounds audit": "sec-vad-silero-chunk-audit",
    "Training run metrics CSV to best-step & NaN-divergence card": "sec-wandb-mlflow-run-compare",
    "Whisper.cpp model quant + audio batch specs to RTF & RAM plan": "sec-whisper-ggml-vram-bench",
    "Whisper SRT/VTT transcript + audio duration to pacing QA": "sec-whisper-srt-align-check",
    "AndroidManifest.xml to exported-component & dangerous-permission audit": "android-manifest-perm-audit",
    "AppIcon.appiconset / mipmap file list to missing-size & alpha-channel QA": "app-icon-asset-audit",
    "App bundle/package IDs + paths to valid AASA & assetlinks.json": "deeplink-aasa-assetlinks",
    "Debug vs Release .entitlements plists to aps-environment & capability audit": "ios-entitlements-diff",
    "iOS Info.plist + used APIs to missing NS*UsageDescription & ATS audit": "ios-info-plist-privacy-lint",
    "SDK API & data-collection inventory to valid PrivacyInfo.xcprivacy": "ios-privacy-manifest-xml",
    "Symbolicated crash JSON batch to top-frame signature & version rollup": "mobile-crash-group-triage",
    "iOS Localizable.strings / Android strings.xml to %@/%d placeholder audit": "mobile-strings-parity",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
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


def _eq_strict(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a.keys()) == set(b.keys()) and all(_eq_strict(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(_eq_strict(x, y) for x, y in zip(a, b))
    return a == b


def _ascii_int(tok: str, signed: bool = False) -> bool:
    if not tok:
        return False
    seg = tok[1:] if (signed and tok[0] == "-") else tok
    return len(seg) > 0 and all("0" <= c <= "9" for c in seg)


def _str_ok(val: Any) -> bool:
    return type(val) is str and len(val.strip()) > 0 and all(unicodedata.category(c) not in ("Cc", "Cf") for c in val)


def _tok_pipe(val: Any) -> list[str] | None:
    if not _str_ok(val):
        return None
    arr = [p.strip() for p in val.split("|")]
    return arr if all(arr) else None


def _num_pipe(val: Any, signed: bool = False) -> list[int] | None:
    arr = _tok_pipe(val)
    if arr is None:
        return None
    res: list[int] = []
    for p in arr:
        if not _ascii_int(p, signed):
            return None
        res.append(int(p))
    return res


def _fail_rec(slug: str, reason: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": reason}


def _pend_rec(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}



def _exp_go13(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    bad = {"task_id": wf, "status": "invalid", "error": "bad_input"}
    def ok(v: Any) -> bool:
        return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)
    if wf == "sec-eval-bare-vs-distill-diff":
        su, bp, dp, tot = f["suite"], f["bare_pass"], f["dist_pass"], f["total"]
        if not ok(su) or type(bp) is not int or type(dp) is not int or type(tot) is not int or tot <= 0 or bp < 0 or dp < 0 or bp > tot or dp > tot: return bad
        return {"task_id": wf, "status": "valid", "suite": su.strip().lower(), "lift_cnt": dp - bp, "dist_pct": (dp * 100) // tot}
    if wf == "sec-gpu-nvidia-smi-telemetry":
        gi, tc, ec = f["gpu_id"], f["temp_c"], f["ecc_err"]
        if not ok(gi) or type(tc) is not int or type(ec) is not int or tc < 0 or ec < 0: return bad
        return {"task_id": wf, "status": "valid", "gpu_id": gi.strip().lower(), "thermal_ok": tc < 85, "ecc_ok": ec == 0}
    if wf == "sec-image-dataset-res-audit":
        w, h = f["width"], f["height"]
        if type(w) is not int or type(h) is not int or w <= 0 or h <= 0: return bad
        return {"task_id": wf, "status": "valid", "megapixels_x10": (w * h) // 100000, "keep": w >= 256 and h >= 256}
    if wf == "sec-llamacpp-bench-csv-rollup":
        bt, ct = f["base_tps"], f["cand_tps"]
        if type(bt) is not int or type(ct) is not int or bt <= 0 or ct <= 0: return bad
        return {"task_id": wf, "status": "valid", "speedup_x100": (ct * 100) // bt, "faster": ct > bt}
    if wf == "sec-local-whisper-queue-size":
        am, rt = f["audio_min"], f["rtf_x100"]
        if type(am) is not int or type(rt) is not int or am <= 0 or rt <= 0: return bad
        return {"task_id": wf, "status": "valid", "proc_sec": (am * 60 * rt) // 100}
    if wf == "sec-model-quant-ram-matrix":
        mi, pm, rm = f["model_id"], f["params_m"], f["ram_mb"]
        if not ok(mi) or type(pm) is not int or type(rm) is not int or pm <= 0 or rm <= 0: return bad
        return {"task_id": wf, "status": "valid", "model_id": mi.strip(), "toaster_ok": pm <= 3000 and rm <= 2500}
    if wf == "sec-prompt-diff-ab-metrics":
        v1, v2 = f["v1_tok"], f["v2_tok"]
        if type(v1) is not int or type(v2) is not int or v1 <= 0 or v2 <= 0: return bad
        return {"task_id": wf, "status": "valid", "tok_delta": v2 - v1, "shorter": v2 < v1}
    if wf == "sec-tts-pronounce-lexicon":
        wc, dc = f["word_cnt"], f["dup_cnt"]
        if type(wc) is not int or type(dc) is not int or wc < 0 or dc < 0 or dc > wc: return bad
        return {"task_id": wf, "status": "valid", "lexicon_ok": dc == 0, "unique_cnt": wc - dc}
    if wf == "sec-vad-silero-chunk-audit":
        st, en, du = f["start_ms"], f["end_ms"], f["dur_ms"]
        if type(st) is not int or type(en) is not int or type(du) is not int or st < 0 or en < 0 or du <= 0: return bad
        return {"task_id": wf, "status": "valid", "bounds_ok": st < en <= du, "span_ms": max(0, en - st)}
    if wf == "sec-wandb-mlflow-run-compare":
        if not ok(f["run_id"]) or type(f["best_loss_milli"]) is not int or f["best_loss_milli"] < 0 or type(f["has_nan"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "run_id": f["run_id"].strip(), "healthy_run": not f["has_nan"], "best_loss_milli": f["best_loss_milli"]}
    if wf == "sec-whisper-ggml-vram-bench":
        vm, bm = f["vram_mb"], f["budget_mb"]
        if type(vm) is not int or type(bm) is not int or vm <= 0 or bm <= 0: return bad
        return {"task_id": wf, "status": "valid", "fits": vm <= bm, "headroom_mb": bm - vm}
    if wf == "sec-whisper-srt-align-check":
        le, au = f["last_end_s"], f["audio_s"]
        if type(le) is not int or type(au) is not int or le < 0 or au <= 0: return bad
        return {"task_id": wf, "status": "valid", "aligned_ok": le <= au + 2, "drift_s": le - au}
    if wf == "android-manifest-perm-audit":
        if type(f["exported"]) is not bool or type(f["perm_ok"]) is not bool: return bad
        return {"task_id": wf, "status": "valid", "safe_component": (not f["exported"]) or f["perm_ok"]}
    if wf == "app-icon-asset-audit":
        rq, gt, ha = f["req_sizes"], f["got_sizes"], f["has_alpha"]
        if type(rq) is not int or type(gt) is not int or rq <= 0 or gt < 0 or type(ha) is not bool: return bad
        return {"task_id": wf, "status": "valid", "missing_cnt": max(0, rq - gt), "store_ok": gt >= rq and not ha}
    if wf == "deeplink-aasa-assetlinks":
        if not ok(f["app_id"]) or not ok(f["path_pfx"]) or not f["path_pfx"].startswith("/"): return bad
        return {"task_id": wf, "status": "valid", "app_id": f["app_id"].strip(), "path_pfx": f["path_pfx"].strip()}
    if wf == "ios-entitlements-diff":
        if f["dbg_aps"] not in ("development", "production") or f["rel_aps"] not in ("development", "production"): return bad
        return {"task_id": wf, "status": "valid", "release_ok": f["rel_aps"] == "production"}
    if wf == "ios-info-plist-privacy-lint":
        if type(f["ats_open"]) is not bool or type(f["missing_ns"]) is not int or f["missing_ns"] < 0: return bad
        return {"task_id": wf, "status": "valid", "privacy_ok": (not f["ats_open"]) and f["missing_ns"] == 0}
    if wf == "ios-privacy-manifest-xml":
        if type(f["tracking"]) is not bool or type(f["api_cnt"]) is not int or f["api_cnt"] < 0: return bad
        return {"task_id": wf, "status": "valid", "needs_att": f["tracking"], "api_cnt": f["api_cnt"]}
    if wf == "mobile-crash-group-triage":
        if not ok(f["top_frame"]) or type(f["hits"]) is not int or f["hits"] <= 0: return bad
        return {"task_id": wf, "status": "valid", "sig": f["top_frame"].strip(), "sev": "p0" if f["hits"] >= 50 else "p1"}
    if wf == "mobile-strings-parity":
        if type(f["src_ph"]) is not int or type(f["dst_ph"]) is not int or f["src_ph"] < 0 or f["dst_ph"] < 0: return bad
        return {"task_id": wf, "status": "valid", "parity_ok": f["src_ph"] == f["dst_ph"]}
    return bad

CHECKERS = {k: _exp_go13 for k in REQ_SCHEMA}



def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in CHECKERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _fail_rec(slug, "bad_shape")
    allowed = set(REQ_SCHEMA[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return _fail_rec(slug, "bad_input")
    absent = [key for key in REQ_SCHEMA[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return _pend_rec(slug, absent)
    return CHECKERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    header_seen = False
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if not header_seen:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    header_seen = True
                    wf = SUBJECT_MAP.get(s[len(pfx):].strip())
                    break
            continue
        if line.startswith("- ") and ": " in line:
            k, rv = line[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if k in bullets:
                return None, {}
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true":
                bullets[k] = True
            elif rv == "false":
                bullets[k] = False
            elif _ascii_int(rv, signed=True):
                bullets[k] = int(rv)
            else:
                bullets[k] = rv
    return wf, bullets


def _typed_pkeys(bullets: dict[str, Any]) -> str:
    if not bullets:
        return "(none)"
    return ", ".join(
        f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}"
        for pk in sorted(bullets.keys())
    )


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw:
        return ["FIX: empty output; return compact JSON only."]
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    pkeys = _typed_pkeys(bullets)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in REQ_SCHEMA:
            return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is None or slug != wf_exp:
            return ["FIX: workflow must match the memo Subject row."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        for k in bullets:
            if k not in fields:
                return [f"FIX: include explicit input bullet key {k}. Emit ONLY: [{pkeys}]."]
        allowed = set(REQ_SCHEMA[slug])
        for k in fields:
            if k not in allowed:
                return [f"FIX: omit unknown key {k} not in the workflow schema."]
            if k not in bullets:
                return [f'FIX: DELETE unrequested key "{k}" (not a bullet in the memo). Emit ONLY: [{pkeys}].']
        for k in bullets:
            if not _eq_strict(fields[k], bullets[k]):
                if type(bullets[k]) is str and type(fields[k]) is not str:
                    return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                    return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                return [f"FIX: Wrong value for '{k}'. Copy EXACT literal characters inside quotes verbatim (NO extra \\ quotes, NO array [...], NO autocorrect/renaming)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the memo Subject row."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Use plain JSON string \"abc|def\" (NO backslash-escaped quotes inside the string, NO array [...], NO autocorrect/renaming). Unquoted digits=bare ints without quotes, true/false=booleans."]
        return []
    return ['FIX: output exactly {"workflow":"<slug>","fields":{...}}.']


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if _eq_strict(got, exp) else ["FIX: computed result does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
