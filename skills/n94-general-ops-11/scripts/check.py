#!/usr/bin/env python3
"""Independent clean-room verifier for n94-general-ops-11 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Any

SUBJECT_MAP: dict[str, str] = {
    "hOCR XHTML OCR output parsed to bbox rects & reading-order text": "std-hocr-xhtml-page-bbox-extract",
    "IIIF Image API 3.0 URL syntax parser & canonical transform check": "std-iiif-image-v3-url-parse",
    "MARC21 008 40-char fixed-length field decoder & generator": "std-marc21-008-fixed-field-parse",
    "MARC21 245 title non-filing indicator 2 & ISBD punctuation audit": "std-marc21-245-nonfiling-ind",
    "MARC21 600/610/650/651 subject fields audited for $2 thesaurus rules": "std-marc21-authority-6xx-lint",
    "MARC21 020 ISBN fields cleaned separating $a, $q qualifier & $z": "std-marc21-isbn-020-clean",
    "Legacy MARC-8 / ANSEL library character encodings decoded to UTF-8 NFC": "std-marc8-ansel-to-utf8",
    "MARCXML <-> ISO 2709 binary MARC21 lossless round-trip codec": "std-marcxml-to-iso2709-roundtrip",
    "UNIMARC (010/200/210/606/700) bibliographic fields mapped to MARC21": "std-unimarc-to-marc21-field-map",
    "Authority records aligning VIAF, ISNI & LCNAF URIs and life dates": "std-viaf-isni-lcnaf-align",
    "Zotero Better BibTeX JSON audited for citationKey, itemType & dates": "std-zotero-betterbibtex-json-lint",
    "Bibliographic dates ('Spring 2021', 'c. 1998') to ISO EDTF strings": "std-zotero-csl-date-edtf-parse",
    "Photo shoot specs to deterministic ImageMagick/vips resize & EXIF manifest": "exif-watermark-batch",
    "ffprobe/ebur128 audio stats to safe ffmpeg loudnorm two-pass args": "podcast-loudness-plan",
    "ffprobe JSON + platform spec (YouTube/Broadcast/AppStore) to QA report": "broadcast-spec-ffprobe-qa",
    "EPUB3 OPF/NCX manifest & spine XML to broken-ref & metadata audit": "epub-opf-toc-validate",
    "Client photo batch EXIF dump to resolution, color-space & naming QA": "exif-photo-deliverable-qa",
    "Upload Mbps + resolution/fps target to safe OBS/RTMP encoder JSON": "livestream-bitrate-plan",
    "Total booklet pages (divisible by 4) to saddle-stitch printer spread order": "magazine-imposition-map",
    "Video edit music log to ASCAP/BMI cue-sheet with exact duration sums": "music-pro-cue-sheet",
}

REQ_SCHEMA: dict[str, tuple[str, ...]] = {
    "std-hocr-xhtml-page-bbox-extract": ('words', 'has_bbox'),
    "std-iiif-image-v3-url-parse": ('region', 'fmt'),
    "std-marc21-008-fixed-field-parse": ('len_chars', 'lang'),
    "std-marc21-245-nonfiling-ind": ('ind2', 'title_txt'),
    "std-marc21-authority-6xx-lint": ('tag', 'src_code'),
    "std-marc21-isbn-020-clean": ('isbn', 'qual'),
    "std-marc8-ansel-to-utf8": ('enc', 'nfc_ok'),
    "std-marcxml-to-iso2709-roundtrip": ('rec_bytes', 'leader_ok'),
    "std-unimarc-to-marc21-field-map": ('unimarc_tag', 'has_sub'),
    "std-viaf-isni-lcnaf-align": ('sources', 'birth_yr'),
    "std-zotero-betterbibtex-json-lint": ('cite_key', 'item_type'),
    "std-zotero-csl-date-edtf-parse": ('yr', 'approx'),
    "exif-watermark-batch": ('max_px', 'count'),
    "podcast-loudness-plan": ('lufs', 'target_lufs'),
    "broadcast-spec-ffprobe-qa": ('platform', 'fps'),
    "epub-opf-toc-validate": ('manifest', 'spine'),
    "exif-photo-deliverable-qa": ('color_sp', 'min_px'),
    "livestream-bitrate-plan": ('up_mbps', 'fps'),
    "magazine-imposition-map": ('pages', 'trim_in'),
    "music-pro-cue-sheet": ('cues_sec', 'pro_org'),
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



def _expected(slug: str, data: dict[str, Any]) -> dict[str, Any]:
    if slug == "std-hocr-xhtml-page-bbox-extract":
        ws, hb = _tok_pipe(data["words"]), data["has_bbox"]
        if not ws or type(hb) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "word_cnt": len(ws), "bbox_ok": hb}
    if slug == "std-iiif-image-v3-url-parse":
        rg, fm = data["region"], data["fmt"]
        if not _str_ok(rg) or fm not in {"jpg", "png", "webp"}: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "canonical": rg.strip() == "full", "fmt": fm}
    if slug == "std-marc21-008-fixed-field-parse":
        lc, lg = data["len_chars"], data["lang"]
        if type(lc) is not int or lc < 0 or not _str_ok(lg): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "len_ok": lc == 40, "lang": lg.strip().lower()}
    if slug == "std-marc21-245-nonfiling-ind":
        i2, tt = data["ind2"], data["title_txt"]
        if type(i2) is not int or i2 < 0 or i2 > 9 or not _str_ok(tt): return _fail_rec(slug)
        s = tt.strip()
        return {"task_id": slug, "status": "valid", "sort_title": s[i2:].strip() if i2 < len(s) else ""}
    if slug == "std-marc21-authority-6xx-lint":
        tg, sc = data["tag"], data["src_code"]
        if tg not in {"600", "610", "650", "651"} or not _str_ok(sc): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "tag": tg, "thesaurus": sc.strip().lower()}
    if slug == "std-marc21-isbn-020-clean":
        ib, ql = data["isbn"], data["qual"]
        if not _str_ok(ib) or not _str_ok(ql): return _fail_rec(slug)
        d = ib.replace("-", "").strip()
        return {"task_id": slug, "status": "valid", "isbn_len": len(d), "qual": ql.strip().lower()}
    if slug == "std-marc8-ansel-to-utf8":
        ec, ok = data["enc"], data["nfc_ok"]
        if ec not in {"MARC-8", "ANSEL", "UTF-8"} or type(ok) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "convert": ec != "UTF-8", "nfc_ok": ok}
    if slug == "std-marcxml-to-iso2709-roundtrip":
        rb, lo = data["rec_bytes"], data["leader_ok"]
        if type(rb) is not int or rb < 1 or type(lo) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "size_ok": rb <= 99999, "leader_ok": lo}
    if slug == "std-unimarc-to-marc21-field-map":
        ut, hs = data["unimarc_tag"], data["has_sub"]
        tbl = {"010": "020", "200": "245", "210": "264", "606": "650", "700": "100"}
        if ut not in tbl or type(hs) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "marc21_tag": tbl[ut], "has_sub": hs}
    if slug == "std-viaf-isni-lcnaf-align":
        ss, by = _tok_pipe(data["sources"]), data["birth_yr"]
        if not ss or type(by) is not int or by < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "source_cnt": len(ss), "birth_yr": by}
    if slug == "std-zotero-betterbibtex-json-lint":
        ck, it = data["cite_key"], data["item_type"]
        if not _str_ok(ck) or not _str_ok(it): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "cite_key": ck.strip(), "item_type": it.strip()}
    if slug == "std-zotero-csl-date-edtf-parse":
        yr, ap = data["yr"], data["approx"]
        if type(yr) is not int or yr < 1 or type(ap) is not bool: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "edtf": f"{yr}~" if ap else str(yr)}
    if slug == "exif-watermark-batch":
        mp, ct = data["max_px"], data["count"]
        if type(mp) is not int or type(ct) is not int or mp < 1 or ct < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "max_px": mp, "batch_cnt": ct}
    if slug == "podcast-loudness-plan":
        lf, tl = data["lufs"], data["target_lufs"]
        if type(lf) is not int or type(tl) is not int: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "gain_db": tl - lf, "norm_req": lf != tl}
    if slug == "broadcast-spec-ffprobe-qa":
        pf, fps = data["platform"], data["fps"]
        if pf not in {"youtube", "broadcast", "appstore"} or type(fps) is not int or fps < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "platform": pf, "fps_ok": fps in {24, 30, 60}}
    if slug == "epub-opf-toc-validate":
        mf, sp = _tok_pipe(data["manifest"]), _tok_pipe(data["spine"])
        if not mf or not sp: return _fail_rec(slug)
        b = len(set(sp) - set(mf))
        return {"task_id": slug, "status": "valid", "broken_refs": b, "epub_ok": b == 0}
    if slug == "exif-photo-deliverable-qa":
        cs, mp = data["color_sp"], data["min_px"]
        if not _str_ok(cs) or type(mp) is not int or mp < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "srgb_ok": cs.strip().lower() == "srgb", "hi_res": mp >= 2000}
    if slug == "livestream-bitrate-plan":
        up, fps = data["up_mbps"], data["fps"]
        if type(up) is not int or type(fps) is not int or up < 1 or fps < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "safe_kbps": up * 700, "fps": fps}
    if slug == "magazine-imposition-map":
        pg, ti = data["pages"], data["trim_in"]
        if type(pg) is not int or pg < 1 or type(ti) is not int or ti < 1: return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "valid_sig": (pg % 4) == 0, "sheets": pg // 4}
    if slug == "music-pro-cue-sheet":
        cs, po = _num_pipe(data["cues_sec"]), data["pro_org"]
        if not cs or po not in {"ASCAP", "BMI", "SESAC"} or any(v <= 0 for v in cs): return _fail_rec(slug)
        return {"task_id": slug, "status": "valid", "total_sec": sum(cs), "pro_org": po}
    return _fail_rec(slug)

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
            return [f"FIX: Wrong extraction for bullet key(s): [{pkeys}]. Strip any inner backslash quotes (write \"abc-xyz\" NOT \"\\\"abc-xyz\\\"\"), do NOT wrap in [...], keep exact spelling, emit bare ints without quotes and true/false as booleans."]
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
