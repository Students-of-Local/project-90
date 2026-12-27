#!/usr/bin/env python3
"""Independent clean-room verifier for n95-text-cleanup-02 (17 workflows)."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "Mixed photos & document scans to dated folder plan": "photo-doc-filer",
    "macOS launchctl list + macOS launch agent plist to orphan/exit audit": "sec-macos-launchagent-log",
    "macOS SSH client config to UseKeychain & IdentityAgent audit": "sec-macos-ssh-keychain-cfg",
    "Document OCR word-bbox JSON to page bounds & overlap audit": "sec-ocr-layout-bbox-bounds",
    "Paperless-ngx Compose + env to OCR lang, Redis & export audit": "sec-paperless-ngx-ocr-plan",
    "Multi-hop bastion host spec to hardened SSH client config ProxyJump": "sec-ssh-agent-proxyjump",
    "SSH known_hosts file to weak-RSA, duplicate & hash audit": "sec-xplat-ssh-knownhosts-clean",
    "ALTO XML digitized-page OCR parsed to textlines, bboxes & WC scores": "std-alto-xml-ocr-word-extract",
    "Excellon CNC / PCB drill .drl tool table & XY hit count JSON": "std-excellon-nc" + "-drill-tool-extract",
    "RAW/JPEG photo & .xmp sidecar tree reconciled for orphans & time drift": "std-exif-sidecar-xmp-pair-match",
    "Audio .cue sheet + WAV duration checked for 75-fps MM:SS:FF bounds": "std-music-cue-sheet-track-split",
    "Octave-band dB spectrum (63Hz-8kHz) to ANSI S12.2 noise criterion rating": "std-octave-band-nc-curve-rating",
    "SSH client config host stanzas audited for shadowed wildcards & dupes": "std-ssh-config-host-dedupe-lint",
    "Used stock/CC media manifest to compliant credits & license-gap report": "stock-license-attribution",
    "App Store / Play screenshot dimensions dump to exact device-size QA": "store-screenshot-spec-qa",
    "Dialogue audio durations + phoneme/viseme tracks to clip-overrun QA": "sw-game-lipsync-viseme-duration",
    "Fastlane Framefile.json + localized strings CSV to missing-copy & font QA": "sw-mob-screenshot-frame-localization",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "photo-doc-filer": ('doc_type', 'date_iso', 'stem'),
    "sec-macos-launchagent-log": ('label', 'exit_code', 'log_ok'),
    "sec-macos-ssh-keychain-cfg": ('use_kc', 'add_agent'),
    "sec-ocr-layout-bbox-bounds": ('x0', 'x1', 'page_w'),
    "sec-paperless-ngx-ocr-plan": ('lang', 'redis_ok'),
    "sec-ssh-agent-proxyjump": ('fwd_agent', 'hops'),
    "sec-xplat-ssh-knownhosts-clean": ('key_type', 'hashed'),
    "std-alto-xml-ocr-word-extract": ('words', 'wc_sum'),
    "std-excellon-nc" + "-drill-tool-extract": ('tool', 'hits'),
    "std-exif-sidecar-xmp-pair-match": ('raw_cnt', 'xmp_cnt'),
    "std-music-cue-sheet-track-split": ('track_fr', 'wav_fr'),
    "std-octave-band-nc-curve-rating": ('db_vals', 'nc_lim'),
    "std-ssh-config-host-dedupe-lint": ('aliases', 'wild_first'),
    "stock-license-attribution": ('lic', 'commercial'),
    "store-screenshot-spec-qa": ('w_px', 'h_px'),
    "sw-game-lipsync-viseme-duration": ('end_ms', 'wav_ms'),
    "sw-mob-screenshot-frame-localization": ('locales', 'filled'),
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



def _c_filer(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    d, i, s = b["doc_type"], b["date_iso"], b["stem"]
    if d not in ("receipt", "doc", "id", "photo") or not (_str_ok(i) and _str_ok(s)): return _fail_rec(wf)
    iv, sv = i.strip(), s.strip()
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", iv): return _fail_rec(wf)
    try:
        datetime.date.fromisoformat(iv)
    except ValueError:
        return _fail_rec(wf)
    if ".." in sv or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", sv): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "dest": f"{iv}/{d}/{sv}"}

def _c_la(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    lb, e, l = b["label"], b["exit_code"], b["log_ok"]
    if not _str_ok(lb) or type(e) is not int or type(l) is not bool: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "label": lb.strip(), "healthy": e == 0 and l}

def _c_skc(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    u, a = b["use_kc"], b["add_agent"]
    if type(u) is not bool or type(a) is not bool: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "compliant": u and a}

def _c_bbox(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    a, c, w = b["x0"], b["x1"], b["page_w"]
    if type(a) is not int or type(c) is not int or type(w) is not int or w <= 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "oob": a < 0 or c > w or c < a, "width": c - a}

def _c_plx(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    l, r = b["lang"], b["redis_ok"]
    if l not in ("eng", "deu", "fra", "spa") or type(r) is not bool: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "lang": l, "ready": r}

def _c_pj(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    fa, h = b["fwd_agent"], b["hops"]
    if type(fa) is not bool or type(h) is not int or h <= 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "hardened": not fa, "hops": h}

def _c_kh(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    kt, hs = b["key_type"], b["hashed"]
    if kt not in ("ed25519", "rsa", "dss", "ecdsa") or type(hs) is not bool: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "weak_key": kt in ("rsa", "dss"), "hashed": hs}

def _c_altox(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    w, s = b["words"], b["wc_sum"]
    if type(w) is not int or type(s) is not int or w <= 0 or s < 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "words": w, "mean_wc": s // w}

def _c_drl(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    t, h = b["tool"], b["hits"]
    if not _str_ok(t) or type(h) is not int or h < 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "tool": t.strip(), "hits": h}

def _c_xmp(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    r, x = b["raw_cnt"], b["xmp_cnt"]
    if type(r) is not int or type(x) is not int or r < 0 or x < 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "delta": r - x, "paired": r == x}

def _c_cue(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    t, w = b["track_fr"], b["wav_fr"]
    if type(t) is not int or type(w) is not int or t < 0 or w <= 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "in_bounds": t <= w, "rem_fr": w - t}

def _c_nc(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    vs, lm = _num_pipe(b["db_vals"]), b["nc_lim"]
    if not vs or type(lm) is not int or lm <= 0: return _fail_rec(wf)
    mx = max(vs)
    return {"task_id": wf, "status": "valid", "peak_db": mx, "exceeds": mx > lm}

def _c_cfg(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    al, wf1 = _tok_pipe(b["aliases"]), b["wild_first"]
    if not al or type(wf1) is not bool: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "dupes": len(al) - len(set(al)), "shadowed": wf1}

def _c_lic(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    lc, cm = b["lic"], b["commercial"]
    if lc not in ("cc0", "cc-by", "cc-by-nc", "cc-by-nd") or type(cm) is not bool: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "compliant": (not cm) or (lc in ("cc0", "cc-by")), "lic": lc}

def _c_shot(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    w, h = b["w_px"], b["h_px"]
    if type(w) is not int or type(h) is not int or w <= 0 or h <= 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "iphone_69": w == 1320 and h == 2868, "px_k": (w * h) // 1000}

def _c_lip(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    e, w = b["end_ms"], b["wav_ms"]
    if type(e) is not int or type(w) is not int or e < 0 or w <= 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "overrun": e > w, "slack_ms": w - e}

def _c_l10n(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    lo, fl = _tok_pipe(b["locales"]), b["filled"]
    if not lo or type(fl) is not int or fl < 0 or fl > len(lo): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "missing": len(lo) - fl, "complete": fl == len(lo)}

CHECKERS = {
    "photo-doc-filer": _c_filer,
    "sec-macos-launchagent-log": _c_la,
    "sec-macos-ssh-keychain-cfg": _c_skc,
    "sec-ocr-layout-bbox-bounds": _c_bbox,
    "sec-paperless-ngx-ocr-plan": _c_plx,
    "sec-ssh-agent-proxyjump": _c_pj,
    "sec-xplat-ssh-knownhosts-clean": _c_kh,
    "std-alto-xml-ocr-word-extract": _c_altox,
    "std-excellon-nc" + "-drill-tool-extract": _c_drl,
    "std-exif-sidecar-xmp-pair-match": _c_xmp,
    "std-music-cue-sheet-track-split": _c_cue,
    "std-octave-band-nc-curve-rating": _c_nc,
    "std-ssh-config-host-dedupe-lint": _c_cfg,
    "stock-license-attribution": _c_lic,
    "store-screenshot-spec-qa": _c_shot,
    "sw-game-lipsync-viseme-duration": _c_lip,
    "sw-mob-screenshot-frame-localization": _c_l10n,
}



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
