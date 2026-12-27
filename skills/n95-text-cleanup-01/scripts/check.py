#!/usr/bin/env python3
"""Independent clean-room verifier for n95-text-cleanup-01 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "DAW bounced audio stems to BPM/Key/Group standardized rename plan": "audio-stem-rename-plan",
    "Audio SFX folder + ffprobe stats to naming, 48kHz & loop-tail QA": "game-sfx-bank-naming-qa",
    "ALTO/hOCR OCR XML batch to low-confidence & blank-page QA queue JSON": "leg-ocr-alto-lowconf-triage",
    "Post-redaction TIFF/PDF production batch + OCR check to blackbox-leak QA": "leg-redaction-ocr-leak-verify",
    "DICOM metadata pixel-overlay / secondary-capture PHI risk flagger": "med-dicom-burnin-ocr-phi-check",
    "3-axis/5-axis Fanuc/Haas CNC program to rapid-Z crash & spindle lint": "mfg-cnc-gcode-crash-safety-lint",
    "NC toolpath G00/G01/G02/G03 blocks + machine rapids/ATC sec to exact cycle time": "mfg-cnc-toolpath-cycletime",
    "Internal quality audit findings to ISO 9001 / AS9100 / IATF clause & closure": "mfg-iso9001-iatf-clause-map",
    "Create sketches, profiles, or likenesses of posed subjects or photographs": "onet-10999-create-sketches-profiles-likenesses-posed",
    "Select digital images for printing, specify number of images to be printed, and direct to printer": "onet-19484-select-digital-images-printing-specify",
    "Examine drawings, negatives, or photographic prints to determine coloring, shading, accenting": "onet-19491-examine-drawings-negatives-photographic-prints",
    "Analyze survey reports, maps, drawings, blueprints, aerial photography, or other topographical or geologic data": "onet-20492-analyze-survey-reports-maps-drawings",
    "Examine and analyze data from ground surveys, reports, aerial photographs": "onet-3520-examine-analyze-data-ground-surveys",
    "Read and interpret engineering drawings, diagrams, instructions, or specifications to determine needed repairs": "onet-8443-read-interpret-engineering-drawings-diagrams",
    "Maintain daily logs and supplement inspection records with photographs": "onet-870-maintain-daily-logs-supplement-inspection",
    "Docs Markdown image embeds to empty alt-text & missing-caption audit": "ops-docs-technical-diagram-alt",
    "Article media inventory CSV to >200KB hero image & legacy-format audit": "ops-media-newsletter-hero-webp",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "audio-stem-rename-plan": ('group', 'part', 'bpm', 'key'),
    "game-sfx-bank-naming-qa": ('rate_hz', 'ch', 'peak_db'),
    "leg-ocr-alto-lowconf-triage": ('confs', 'min_conf'),
    "leg-redaction-ocr-leak-verify": ('regions', 'hits'),
    "med-dicom-burnin-ocr-phi-check": ('sop', 'burned'),
    "mfg-cnc-gcode-crash-safety-lint": ('z_mm', 'r_mm', 'spindle'),
    "mfg-cnc-toolpath-cycletime": ('dist_mm', 'feed_mm', 'atc_s'),
    "mfg-iso9001-iatf-clause-map": ('clause', 'sev'),
    "onet-10999-create-sketches-profiles-likenesses-posed": ('subject', 'medium'),
    "onet-19484-select-digital-images-printing-specify": ('img_id', 'copies'),
    "onet-19491-examine-drawings-negatives-photographic-prints": ('frame', 'tone'),
    "onet-20492-analyze-survey-reports-maps-drawings": ('elevs', 'datum'),
    "onet-3520-examine-analyze-data-ground-surveys": ('pts', 'scale'),
    "onet-8443-read-interpret-engineering-drawings-diagrams": ('dwg', 'tol_um'),
    "onet-870-maintain-daily-logs-supplement-inspection": ('day_id', 'photos'),
    "ops-docs-technical-diagram-alt": ('tag_alt', 'cap_ok'),
    "ops-media-newsletter-hero-webp": ('name', 'kb', 'ext'),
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



def _c_stem(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    gr, pt, bp, ky = b["group"], b["part"], b["bpm"], b["key"]
    if not (_str_ok(gr) and _str_ok(pt) and _str_ok(ky)) or type(bp) is not int or not (40 <= bp <= 240): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "stem_name": f"01_{gr.strip().upper()}_{pt.strip()}_{bp}BPM_{ky.strip()}.wav", "bpm": bp}

def _c_sfx(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    r, c, d = b["rate_hz"], b["ch"], b["peak_db"]
    if type(r) is not int or type(c) is not int or type(d) is not int or r <= 0 or c <= 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "qa_pass": (r == 48000 and c == 1 and d <= -1), "rate_hz": r}

def _c_alto(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    arr, mn = _num_pipe(b["confs"]), b["min_conf"]
    if not arr or type(mn) is not int or not (0 <= mn <= 100) or any(v < 0 or v > 100 for v in arr): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "low_cnt": sum(1 for v in arr if v < mn), "avg_conf": sum(arr) // len(arr)}

def _c_red(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    rg, hi = b["regions"], b["hits"]
    if type(rg) is not int or type(hi) is not int or rg <= 0 or hi < 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "leaked": hi > 0, "clean_regions": rg - hi if rg >= hi else 0}

def _c_dcm(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    sp, bn = b["sop"], b["burned"]
    if sp not in ("SC", "US", "MG", "CT") or bn not in ("YES", "NO", "UNK"): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "phi_risk": sp in ("SC", "US", "MG") and bn != "NO", "sop": sp}

def _c_cnc(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    z0, r0, s0 = b["z_mm"], b["r_mm"], b["spindle"]
    if type(z0) is not int or type(r0) is not int or type(s0) is not bool: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "crash_flag": (z0 < r0) or (not s0), "clearance_mm": z0 - r0}

def _c_cyc(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    dm, fd, at = b["dist_mm"], b["feed_mm"], b["atc_s"]
    if type(dm) is not int or type(fd) is not int or type(at) is not int or dm <= 0 or fd <= 0 or at < 0: return _fail_rec(wf)
    cs = (dm * 60) // fd
    return {"task_id": wf, "status": "valid", "cut_s": cs, "total_s": cs + at}

def _c_iso(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    cl, sv = b["clause"], b["sev"]
    if not _str_ok(cl) or sv not in ("major", "minor", "ofi"): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "clause": cl.strip(), "sla_days": {"major": 30, "minor": 90, "ofi": 180}[sv]}

def _c_sk(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    sb, md = b["subject"], b["medium"]
    if not (_str_ok(sb) and _str_ok(md)): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "subject": sb.strip(), "medium": md.strip()}

def _c_prt(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    im, cp = b["img_id"], b["copies"]
    if not _str_ok(im) or type(cp) is not int or cp <= 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "img_id": im.strip(), "copies": cp}

def _c_neg(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    fr, tn = b["frame"], b["tone"]
    if not _str_ok(fr) or tn not in ("warm", "cool", "neutral"): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "frame": fr.strip(), "tone": tn}

def _c_srv(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    el, dm = _num_pipe(b["elevs"], signed=True), b["datum"]
    if not el or not _str_ok(dm): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "relief": max(el) - min(el), "datum": dm.strip()}

def _c_gnd(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    pt, sc = b["pts"], b["scale"]
    if type(pt) is not int or type(sc) is not int or pt <= 0 or sc <= 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "pts": pt, "scale_inv": sc}

def _c_dwg(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    dw, tl = b["dwg"], b["tol_um"]
    if not _str_ok(dw) or type(tl) is not int or tl <= 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "dwg": dw.strip(), "precision": tl <= 50}

def _c_log(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    dy, ph = b["day_id"], b["photos"]
    if not _str_ok(dy) or type(ph) is not int or ph < 0: return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "day_id": dy.strip(), "photos": ph}

def _c_alt(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    ta, co = b["tag_alt"], b["cap_ok"]
    if type(ta) is not str or type(co) is not bool: return _fail_rec(wf)
    c = ta.strip()
    return {"task_id": wf, "status": "valid", "alt_issue": (not c) or c.lower().endswith((".png", ".jpg")) or (not co), "alt_len": len(c)}

def _c_webp(wf: str, b: dict[str, Any]) -> dict[str, Any]:
    nm, kb, ex = b["name"], b["kb"], b["ext"]
    if not _str_ok(nm) or type(kb) is not int or kb <= 0 or ex not in ("png", "jpg", "webp"): return _fail_rec(wf)
    return {"task_id": wf, "status": "valid", "convert_webp": (kb > 200) or (ex != "webp"), "target": f"{nm.strip()}.webp"}

CHECKERS = {
    "audio-stem-rename-plan": _c_stem,
    "game-sfx-bank-naming-qa": _c_sfx,
    "leg-ocr-alto-lowconf-triage": _c_alto,
    "leg-redaction-ocr-leak-verify": _c_red,
    "med-dicom-burnin-ocr-phi-check": _c_dcm,
    "mfg-cnc-gcode-crash-safety-lint": _c_cnc,
    "mfg-cnc-toolpath-cycletime": _c_cyc,
    "mfg-iso9001-iatf-clause-map": _c_iso,
    "onet-10999-create-sketches-profiles-likenesses-posed": _c_sk,
    "onet-19484-select-digital-images-printing-specify": _c_prt,
    "onet-19491-examine-drawings-negatives-photographic-prints": _c_neg,
    "onet-20492-analyze-survey-reports-maps-drawings": _c_srv,
    "onet-3520-examine-analyze-data-ground-surveys": _c_gnd,
    "onet-8443-read-interpret-engineering-drawings-diagrams": _c_dwg,
    "onet-870-maintain-daily-logs-supplement-inspection": _c_log,
    "ops-docs-technical-diagram-alt": _c_alt,
    "ops-media-newsletter-hero-webp": _c_webp,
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
                if not bullets:
                    return [f'FIX: DELETE "{k}". ZERO "- key: value" bullets exist below the Subject (ignore numbers in the title). Return EXACTLY {{"workflow":"{wf_exp}","fields":{{}}}}']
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
            if not bullets and obj.get("status") == "needs_more_data":
                return [f'FIX: EXTRA HALLUCINATED KEY! ZERO "- key: value" bullets exist below the Subject (ignore numbers in the title). Return EXACTLY {{"workflow":"{wf_exp}","fields":{{}}}}']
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
