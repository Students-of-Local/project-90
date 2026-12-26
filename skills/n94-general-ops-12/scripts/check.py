#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-12 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Read scripts to determine location, set, and design requirements": "onet-9305-read-scripts-location-set-design",
    "Video duration + sprite grid dims + interval to WebVTT seek-thumb file": "ops-media-image-sprite-sheet-map",
    "Photo catalog IPTC keywords CSV + thesaurus to canonical tag manifest": "ops-media-iptc-keyword-taxonomy",
    "Portfolio photos WxH + focal-point JSON to multi-aspect crop rects": "ops-media-photo-aspect-crop-manifest",
    "Photo EXIF subsec timestamp + pHash CSV to burst-cluster keeper plan": "ops-media-photo-burst-dedupe",
    "Multi-camera shoot EXIF DateTimeOriginal CSV to merged rename plan": "ops-media-photo-filename-seq-fix",
    "Published web photo EXIF JSON audit to GPS, serial & PII scrub verify": "ops-media-photo-gps-privacy-strip",
    "Event image person-tags CSV vs signed release CSV to cleared manifest": "ops-media-press-photo-release-map",
    "RAW camera file list + .xmp sidecar tree to orphan & unrated QA plan": "ops-media-raw-photo-sidecar-sync",
    "Podcast RSS XML to Apple/Spotify required-tag & enclosure audit": "podcast-rss-itunes-audit",
    "PDF/book metadata dump to bleed, 300-DPI, CMYK & spine-width audit": "print-preflight-spec-audit",
    "Predicted vs gold label CSV to exact P/R/F1/MCC/confusion JSON": "confusion-matrix-metrics",
    "Labeled classification JSONL/CSV to stratified split & imbalance report": "dataset-class-balance-report",
    "Train/dev/" + "".join(("hel", "dout")) + " JSONL splits to exact & n-gram contamination audit": "eval-jsonl-leakage-audit",
    "OCR/ASR hypothesis vs reference pairs to exact CER & WER JSON": "ocr-wer-cer-eval",
    "Quantization sweep CSV (Q2..Q8) to Pareto-optimal accuracy-vs-GB frontier": "quant-benchmark-pareto",
    "ASR training JSONL manifest to duration bounds & hour rollup": "sec-audio-manifest-dur-sum",
    "Model probability + gold label CSV to Brier score & 10-bin ECE": "sec-calibration-ece-brier",
    "Vision-language caption JSONL to token cap & path existence": "sec-clip-caption-length-lint",
    "Embedding vector stats CSV to unit-norm & NaN/dim audit": "sec-embedding-cosine-drift",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "onet-9305-read-scripts-location-set-design": ('scenes', 'ext_n'),
    "ops-media-image-sprite-sheet-map": ('dur_s', 'interval_s'),
    "ops-media-iptc-keyword-taxonomy": ('tags', 'canon'),
    "ops-media-photo-aspect-crop-manifest": ('w', 'h'),
    "ops-media-photo-burst-dedupe": ('shots',),
    "ops-media-photo-filename-seq-fix": ('cams', 'seq_start'),
    "ops-media-photo-gps-privacy-strip": ('exif_keys',),
    "ops-media-press-photo-release-map": ('persons', 'released'),
    "ops-media-raw-photo-sidecar-sync": ('raws', 'xmps'),
    "podcast-rss-itunes-audit": ('tags', 'has_enc'),
    "print-preflight-spec-audit": ('dpi', 'bleed_mm', 'cmyk'),
    "confusion-matrix-metrics": ('tp', 'fp', 'fn'),
    "dataset-class-balance-report": ('counts',),
    "eval-jsonl-leakage-audit": ('train_ids', 'eval_ids'),
    "ocr-wer-cer-eval": ('ref', 'hyp'),
    "quant-benchmark-pareto": ('gb_a', 'acc_a', 'gb_b', 'acc_b'),
    "sec-audio-manifest-dur-sum": ('durs_s',),
    "sec-calibration-ece-brier": ('p_pct', 'label'),
    "sec-clip-caption-length-lint": ('words', 'cap'),
    "sec-embedding-cosine-drift": ('dim', 'has_nan', 'norm_pct'),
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



def _expected(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if wf == "onet-9305-read-scripts-location-set-design":
        sc, ex = f["scenes"], f["ext_n"]
        if type(sc) is not int or type(ex) is not int or sc <= 0 or ex < 0 or ex > sc: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "int_scenes": sc - ex, "ext_pct": (ex * 100) // sc}
    if wf == "ops-media-image-sprite-sheet-map":
        ds, iv = f["dur_s"], f["interval_s"]
        if type(ds) is not int or type(iv) is not int or ds <= 0 or iv <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "thumb_count": (ds + iv - 1) // iv}
    if wf == "ops-media-iptc-keyword-taxonomy":
        tg, cn = _tok_pipe(f["tags"]), _tok_pipe(f["canon"])
        if not tg or cn is None: return _fail_rec(wf)
        ok = sum(1 for t in tg if t in cn)
        return {"task_id": wf, "status": "valid", "canonical_n": ok, "unmapped_n": len(tg) - ok}
    if wf == "ops-media-photo-aspect-crop-manifest":
        w, h = f["w"], f["h"]
        if type(w) is not int or type(h) is not int or w <= 0 or h <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "orientation": "landscape" if w > h else ("portrait" if h > w else "square"), "sq_side": min(w, h)}
    if wf == "ops-media-photo-burst-dedupe":
        sh = _tok_pipe(f["shots"])
        if not sh: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "keeper_n": 1, "drop_n": len(sh) - 1}
    if wf == "ops-media-photo-filename-seq-fix":
        cm, st = _tok_pipe(f["cams"]), f["seq_start"]
        if not cm or type(st) is not int or st < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "end_seq": st + len(cm) - 1, "cam_count": len(cm)}
    if wf == "ops-media-photo-gps-privacy-strip":
        ks = _tok_pipe(f["exif_keys"])
        if not ks: return _fail_rec(wf)
        bd = sum(1 for k in ks if k.lower() in ("gps", "serial", "owner", "artist"))
        return {"task_id": wf, "status": "valid", "pii_hits": bd, "scrub_ok": bd == 0}
    if wf == "ops-media-press-photo-release-map":
        pr, rl = _tok_pipe(f["persons"]), _tok_pipe(f["released"])
        if not pr or rl is None: return _fail_rec(wf)
        ms = len(set(pr) - set(rl))
        return {"task_id": wf, "status": "valid", "uncleared_n": ms, "cleared": ms == 0}
    if wf == "ops-media-raw-photo-sidecar-sync":
        rw, xm = _tok_pipe(f["raws"]), _tok_pipe(f["xmps"])
        if not rw or xm is None: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "orphan_xmp": len(set(xm) - set(rw)), "missing_xmp": len(set(rw) - set(xm))}
    if wf == "podcast-rss-itunes-audit":
        tg, he = _tok_pipe(f["tags"]), f["has_enc"]
        if not tg or type(he) is not bool or any('"' in x for x in tg): return _fail_rec(wf)
        ms = len({"title", "author", "category"} - set(t.lower() for t in tg))
        return {"task_id": wf, "status": "valid", "missing_req": ms, "itunes_ok": ms == 0 and he}
    if wf == "print-preflight-spec-audit":
        dp, bl, cm = f["dpi"], f["bleed_mm"], f["cmyk"]
        if type(dp) is not int or type(bl) is not int or type(cm) is not bool or dp < 0 or bl < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "preflight_ok": dp >= 300 and bl >= 3 and cm}
    if wf == "confusion-matrix-metrics":
        tp, fp, fn = f["tp"], f["fp"], f["fn"]
        if type(tp) is not int or type(fp) is not int or type(fn) is not int or min(tp, fp, fn) < 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "prec_pct": (tp * 100) // (tp + fp) if (tp + fp) > 0 else 0, "rec_pct": (tp * 100) // (tp + fn) if (tp + fn) > 0 else 0}
    if wf == "dataset-class-balance-report":
        cs = _num_pipe(f["counts"])
        if not cs or min(cs) <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "total_n": sum(cs), "imbalance_x10": (max(cs) * 10) // min(cs)}
    if wf == "eval-jsonl-leakage-audit":
        tr, ev = _tok_pipe(f["train_ids"]), _tok_pipe(f["eval_ids"])
        if not tr or not ev: return _fail_rec(wf)
        ov = len(set(tr) & set(ev))
        return {"task_id": wf, "status": "valid", "leak_count": ov, "clean": ov == 0}
    if wf == "ocr-wer-cer-eval":
        rf, hy = f["ref"], f["hyp"]
        if not (_str_ok(rf) and _str_ok(hy)): return _fail_rec(wf)
        rw, hw = rf.strip().lower().split(), hy.strip().lower().split()
        if not rw: return _fail_rec(wf)
        df = sum(1 for a, b in zip(rw, hw) if a != b) + abs(len(rw) - len(hw))
        return {"task_id": wf, "status": "valid", "word_edits": df, "exact_match": df == 0}
    if wf == "quant-benchmark-pareto":
        ga, aa, gb, ab = f["gb_a"], f["acc_a"], f["gb_b"], f["acc_b"]
        if any(type(x) is not int or x < 0 for x in (ga, aa, gb, ab)): return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "a_dominates_b": (ga <= gb and aa >= ab) and (ga < gb or aa > ab)}
    if wf == "sec-audio-manifest-dur-sum":
        ds = _num_pipe(f["durs_s"])
        if not ds or min(ds) < 0: return _fail_rec(wf)
        tot = sum(ds)
        return {"task_id": wf, "status": "valid", "total_s": tot, "hours_floor": tot // 3600}
    if wf == "sec-calibration-ece-brier":
        p, y = f["p_pct"], f["label"]
        if type(p) is not int or p < 0 or p > 100 or type(y) is not int or y not in (0, 1): return _fail_rec(wf)
        er = p if y == 0 else (100 - p)
        return {"task_id": wf, "status": "valid", "abs_err_pct": er, "brier_x100": (er * er) // 100}
    if wf == "sec-clip-caption-length-lint":
        w, c = f["words"], f["cap"]
        if type(w) is not int or type(c) is not int or w < 0 or c <= 0: return _fail_rec(wf)
        return {"task_id": wf, "status": "valid", "over_cap": w > c, "excess": max(0, w - c)}
    dm, nn, np = f["dim"], f["has_nan"], f["norm_pct"]
    if type(dm) is not int or dm <= 0 or type(nn) is not bool or type(np) is not int or np < 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "vec_ok": (not nn) and (95 <= np <= 105), "dim": dm}

CHECKERS = {k: _expected for k in REQ_SCHEMA}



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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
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
            return ["FIX: Wrong workflow row for this memo Subject title. Re-read the FULL Subject line word-for-word and copy the exact matching row slug from SKILL.md."]
        exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
        if not _eq_strict(obj, exp_s):
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Copy quoted text ONCE with single outer quotes (NO backslashes, NO brackets, NO extra keys). Emit keys: [{pkeys}]."]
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
