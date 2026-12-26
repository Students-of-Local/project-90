#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-11 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_hocr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ws, hb = _plist(f["words"]), f["has_bbox"]
    if not ws or type(hb) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "word_cnt": len(ws), "bbox_ok": hb}

def _r_iiif(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rg, fm = f["region"], f["fmt"]
    if not _ok_text(rg) or fm not in ("jpg", "png", "webp"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "canonical": rg.strip() == "full", "fmt": fm}

def _r_m008(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lc, lg = f["len_chars"], f["lang"]
    if type(lc) is not int or lc < 0 or not _ok_text(lg): return _inv(wf)
    return {"task_id": wf, "status": "valid", "len_ok": lc == 40, "lang": lg.strip().lower()}

def _r_m245(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    i2, tt = f["ind2"], f["title_txt"]
    if type(i2) is not int or not (0 <= i2 <= 9) or not _ok_text(tt): return _inv(wf)
    t = tt.strip()
    return {"task_id": wf, "status": "valid", "sort_title": t[i2:].strip() if i2 < len(t) else ""}

def _r_m6xx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, sc = f["tag"], f["src_code"]
    if tg not in ("600", "610", "650", "651") or not _ok_text(sc): return _inv(wf)
    return {"task_id": wf, "status": "valid", "tag": tg, "thesaurus": sc.strip().lower()}

def _r_m020(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ib, ql = f["isbn"], f["qual"]
    if not _ok_text(ib) or not _ok_text(ql): return _inv(wf)
    digits = ib.replace("-", "").strip()
    return {"task_id": wf, "status": "valid", "isbn_len": len(digits), "qual": ql.strip().lower()}

def _r_m8(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ec, ok = f["enc"], f["nfc_ok"]
    if ec not in ("MARC-8", "ANSEL", "UTF-8") or type(ok) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "convert": ec != "UTF-8", "nfc_ok": ok}

def _r_mxml(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rb, lo = f["rec_bytes"], f["leader_ok"]
    if type(rb) is not int or rb <= 0 or type(lo) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "size_ok": rb <= 99999, "leader_ok": lo}

def _r_uni(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ut, hs = f["unimarc_tag"], f["has_sub"]
    m = {"010": "020", "200": "245", "210": "264", "606": "650", "700": "100"}
    if ut not in m or type(hs) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "marc21_tag": m[ut], "has_sub": hs}

def _r_viaf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ss, by = _plist(f["sources"]), f["birth_yr"]
    if not ss or type(by) is not int or by <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "source_cnt": len(ss), "birth_yr": by}

def _r_bbt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ck, it = f["cite_key"], f["item_type"]
    if not _ok_text(ck) or not _ok_text(it): return _inv(wf)
    return {"task_id": wf, "status": "valid", "cite_key": ck.strip(), "item_type": it.strip()}

def _r_edtf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    yr, ap = f["yr"], f["approx"]
    if type(yr) is not int or yr <= 0 or type(ap) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "edtf": f"{yr}~" if ap else f"{yr}"}

def _r_wm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mp, ct = f["max_px"], f["count"]
    if type(mp) is not int or type(ct) is not int or mp <= 0 or ct <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "max_px": mp, "batch_cnt": ct}

def _r_lufs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lf, tl = f["lufs"], f["target_lufs"]
    if type(lf) is not int or type(tl) is not int: return _inv(wf)
    return {"task_id": wf, "status": "valid", "gain_db": tl - lf, "norm_req": lf != tl}

def _r_bc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pf, fps = f["platform"], f["fps"]
    if pf not in ("youtube", "broadcast", "appstore") or type(fps) is not int or fps <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "platform": pf, "fps_ok": fps in (24, 30, 60)}

def _r_epub(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    mf, sp = _plist(f["manifest"]), _plist(f["spine"])
    if not mf or not sp: return _inv(wf)
    broken = len(set(sp) - set(mf))
    return {"task_id": wf, "status": "valid", "broken_refs": broken, "epub_ok": broken == 0}

def _r_exif(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, mp = f["color_sp"], f["min_px"]
    if not _ok_text(cs) or type(mp) is not int or mp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "srgb_ok": cs.strip().lower() == "srgb", "hi_res": mp >= 2000}

def _r_live(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    up, fps = f["up_mbps"], f["fps"]
    if type(up) is not int or type(fps) is not int or up <= 0 or fps <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "safe_kbps": (up * 700), "fps": fps}

def _r_mag(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pg, ti = f["pages"], f["trim_in"]
    if type(pg) is not int or pg <= 0 or type(ti) is not int or ti <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "valid_sig": pg % 4 == 0, "sheets": pg // 4}

def _r_cue(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, po = _pints(f["cues_sec"]), f["pro_org"]
    if not cs or po not in ("ASCAP", "BMI", "SESAC") or any(x <= 0 for x in cs): return _inv(wf)
    return {"task_id": wf, "status": "valid", "total_sec": sum(cs), "pro_org": po}

HANDLERS = {
    "std-hocr-xhtml-page-bbox-extract": _r_hocr,
    "std-iiif-image-v3-url-parse": _r_iiif,
    "std-marc21-008-fixed-field-parse": _r_m008,
    "std-marc21-245-nonfiling-ind": _r_m245,
    "std-marc21-authority-6xx-lint": _r_m6xx,
    "std-marc21-isbn-020-clean": _r_m020,
    "std-marc8-ansel-to-utf8": _r_m8,
    "std-marcxml-to-iso2709-roundtrip": _r_mxml,
    "std-unimarc-to-marc21-field-map": _r_uni,
    "std-viaf-isni-lcnaf-align": _r_viaf,
    "std-zotero-betterbibtex-json-lint": _r_bbt,
    "std-zotero-csl-date-edtf-parse": _r_edtf,
    "exif-watermark-batch": _r_wm,
    "podcast-loudness-plan": _r_lufs,
    "broadcast-spec-ffprobe-qa": _r_bc,
    "epub-opf-toc-validate": _r_epub,
    "exif-photo-deliverable-qa": _r_exif,
    "livestream-bitrate-plan": _r_live,
    "magazine-imposition-map": _r_mag,
    "music-pro-cue-sheet": _r_cue,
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
