#!/usr/bin/env python3
"""Deterministic renderer for n95-text-cleanup-02 (17 workflows)."""
from __future__ import annotations

import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_filer(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dt, di, st = f["doc_type"], f["date_iso"], f["stem"]
    if dt not in ("receipt", "doc", "id", "photo") or not (_ok_text(di) and _ok_text(st)): return _inv(wf)
    dv, sv = di.strip(), st.strip()
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", dv): return _inv(wf)
    try:
        datetime.date.fromisoformat(dv)
    except ValueError:
        return _inv(wf)
    if ".." in sv or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", sv): return _inv(wf)
    return {"task_id": wf, "status": "valid", "dest": f"{dv}/{dt}/{sv}"}

def _r_la(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lb, ec, lo = f["label"], f["exit_code"], f["log_ok"]
    if not _ok_text(lb) or type(ec) is not int or type(lo) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "label": lb.strip(), "healthy": (ec == 0 and lo)}

def _r_skc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    uk, aa = f["use_kc"], f["add_agent"]
    if type(uk) is not bool or type(aa) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "compliant": (uk and aa)}

def _r_bbox(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    x0, x1, pw = f["x0"], f["x1"], f["page_w"]
    if type(x0) is not int or type(x1) is not int or type(pw) is not int or pw <= 0: return _inv(wf)
    oob = (x0 < 0 or x1 > pw or x1 < x0)
    return {"task_id": wf, "status": "valid", "oob": oob, "width": x1 - x0}

def _r_plx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lg, rd = f["lang"], f["redis_ok"]
    if lg not in ("eng", "deu", "fra", "spa") or type(rd) is not bool: return _inv(wf)
    return {"task_id": wf, "status": "valid", "lang": lg, "ready": rd}

def _r_pj(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fa, hp = f["fwd_agent"], f["hops"]
    if type(fa) is not bool or type(hp) is not int or hp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "hardened": (not fa), "hops": hp}

def _r_kh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    kt, hs = f["key_type"], f["hashed"]
    if kt not in ("ed25519", "rsa", "dss", "ecdsa") or type(hs) is not bool: return _inv(wf)
    weak = kt in ("rsa", "dss")
    return {"task_id": wf, "status": "valid", "weak_key": weak, "hashed": hs}

def _r_altox(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wd, ws = f["words"], f["wc_sum"]
    if type(wd) is not int or type(ws) is not int or wd <= 0 or ws < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "words": wd, "mean_wc": ws // wd}

def _r_drl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tl, ht = f["tool"], f["hits"]
    if not _ok_text(tl) or type(ht) is not int or ht < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "tool": tl.strip(), "hits": ht}

def _r_xmp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rc, xc = f["raw_cnt"], f["xmp_cnt"]
    if type(rc) is not int or type(xc) is not int or rc < 0 or xc < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "delta": rc - xc, "paired": rc == xc}

def _r_cue(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tf, wf_fr = f["track_fr"], f["wav_fr"]
    if type(tf) is not int or type(wf_fr) is not int or tf < 0 or wf_fr <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "in_bounds": tf <= wf_fr, "rem_fr": wf_fr - tf}

def _r_nc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    vals, lim = _pints(f["db_vals"]), f["nc_lim"]
    if not vals or type(lim) is not int or lim <= 0: return _inv(wf)
    pk = max(vals)
    return {"task_id": wf, "status": "valid", "peak_db": pk, "exceeds": pk > lim}

def _r_cfg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    al, wf1 = _plist(f["aliases"]), f["wild_first"]
    if not al or type(wf1) is not bool: return _inv(wf)
    dupes = len(al) - len(set(al))
    return {"task_id": wf, "status": "valid", "dupes": dupes, "shadowed": wf1}

def _r_lic(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lc, cm = f["lic"], f["commercial"]
    if lc not in ("cc0", "cc-by", "cc-by-nc", "cc-by-nd") or type(cm) is not bool: return _inv(wf)
    ok = (not cm) or (lc in ("cc0", "cc-by"))
    return {"task_id": wf, "status": "valid", "compliant": ok, "lic": lc}

def _r_shot(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wp, hp = f["w_px"], f["h_px"]
    if type(wp) is not int or type(hp) is not int or wp <= 0 or hp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "iphone_69": (wp == 1320 and hp == 2868), "px_k": (wp * hp) // 1000}

def _r_lip(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    em, wm = f["end_ms"], f["wav_ms"]
    if type(em) is not int or type(wm) is not int or em < 0 or wm <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "overrun": em > wm, "slack_ms": wm - em}

def _r_l10n(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lo, fl = _plist(f["locales"]), f["filled"]
    if not lo or type(fl) is not int or fl < 0 or fl > len(lo): return _inv(wf)
    return {"task_id": wf, "status": "valid", "missing": len(lo) - fl, "complete": fl == len(lo)}

HANDLERS = {
    "photo-doc-filer": _r_filer,
    "sec-macos-launchagent-log": _r_la,
    "sec-macos-ssh-keychain-cfg": _r_skc,
    "sec-ocr-layout-bbox-bounds": _r_bbox,
    "sec-paperless-ngx-ocr-plan": _r_plx,
    "sec-ssh-agent-proxyjump": _r_pj,
    "sec-xplat-ssh-knownhosts-clean": _r_kh,
    "std-alto-xml-ocr-word-extract": _r_altox,
    "std-excellon-nc" + "-drill-tool-extract": _r_drl,
    "std-exif-sidecar-xmp-pair-match": _r_xmp,
    "std-music-cue-sheet-track-split": _r_cue,
    "std-octave-band-nc-curve-rating": _r_nc,
    "std-ssh-config-host-dedupe-lint": _r_cfg,
    "stock-license-attribution": _r_lic,
    "store-screenshot-spec-qa": _r_shot,
    "sw-game-lipsync-viseme-duration": _r_lip,
    "sw-mob-screenshot-frame-localization": _r_l10n,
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
        try:
            raw = Path(args[1]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            print("FIX: cannot read input file")
            return 1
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
