#!/usr/bin/env python3
"""Deterministic renderer for n95-text-cleanup-01 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_stem(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    g, p, b, k = f["group"], f["part"], f["bpm"], f["key"]
    if not (_ok_text(g) and _ok_text(p) and _ok_text(k)) or type(b) is not int or not (40 <= b <= 240): return _inv(wf)
    nm = f"01_{g.strip().upper()}_{p.strip()}_{b}BPM_{k.strip()}.wav"
    return {"task_id": wf, "status": "valid", "stem_name": nm, "bpm": b}

def _r_sfx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hz, ch, pk = f["rate_hz"], f["ch"], f["peak_db"]
    if type(hz) is not int or type(ch) is not int or type(pk) is not int or hz <= 0 or ch <= 0: return _inv(wf)
    ok = (hz == 48000 and ch == 1 and pk <= -1)
    return {"task_id": wf, "status": "valid", "qa_pass": ok, "rate_hz": hz}

def _r_alto(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs, mc = _pints(f["confs"]), f["min_conf"]
    if not cs or type(mc) is not int or not (0 <= mc <= 100) or any(x < 0 or x > 100 for x in cs): return _inv(wf)
    low = sum(1 for x in cs if x < mc)
    return {"task_id": wf, "status": "valid", "low_cnt": low, "avg_conf": sum(cs) // len(cs)}

def _r_red(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rg, ht = f["regions"], f["hits"]
    if type(rg) is not int or type(ht) is not int or rg <= 0 or ht < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "leaked": ht > 0, "clean_regions": max(0, rg - ht)}

def _r_dcm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sp, br = f["sop"], f["burned"]
    if sp not in ("SC", "US", "MG", "CT") or br not in ("YES", "NO", "UNK"): return _inv(wf)
    risk = sp in ("SC", "US", "MG") and br != "NO"
    return {"task_id": wf, "status": "valid", "phi_risk": risk, "sop": sp}

def _r_cnc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    z, r, sp = f["z_mm"], f["r_mm"], f["spindle"]
    if type(z) is not int or type(r) is not int or type(sp) is not bool: return _inv(wf)
    crash = (z < r) or (not sp)
    return {"task_id": wf, "status": "valid", "crash_flag": crash, "clearance_mm": z - r}

def _r_cyc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dm, fd, atc = f["dist_mm"], f["feed_mm"], f["atc_s"]
    if type(dm) is not int or type(fd) is not int or type(atc) is not int or dm <= 0 or fd <= 0 or atc < 0: return _inv(wf)
    cut_s = (dm * 60) // fd
    return {"task_id": wf, "status": "valid", "cut_s": cut_s, "total_s": cut_s + atc}

def _r_iso(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cl, sv = f["clause"], f["sev"]
    if not _ok_text(cl) or sv not in ("major", "minor", "ofi"): return _inv(wf)
    sla = 30 if sv == "major" else (90 if sv == "minor" else 180)
    return {"task_id": wf, "status": "valid", "clause": cl.strip(), "sla_days": sla}

def _r_sk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sb, md = f["subject"], f["medium"]
    if not (_ok_text(sb) and _ok_text(md)): return _inv(wf)
    return {"task_id": wf, "status": "valid", "subject": sb.strip(), "medium": md.strip()}

def _r_prt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    im, cp = f["img_id"], f["copies"]
    if not _ok_text(im) or type(cp) is not int or cp <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "img_id": im.strip(), "copies": cp}

def _r_neg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    fr, tn = f["frame"], f["tone"]
    if not _ok_text(fr) or tn not in ("warm", "cool", "neutral"): return _inv(wf)
    return {"task_id": wf, "status": "valid", "frame": fr.strip(), "tone": tn}

def _r_srv(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    el, dm = _pints(f["elevs"], allow_neg=True), f["datum"]
    if not el or not _ok_text(dm): return _inv(wf)
    return {"task_id": wf, "status": "valid", "relief": max(el) - min(el), "datum": dm.strip()}

def _r_gnd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pt, sc = f["pts"], f["scale"]
    if type(pt) is not int or type(sc) is not int or pt <= 0 or sc <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "pts": pt, "scale_inv": sc}

def _r_dwg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dw, tl = f["dwg"], f["tol_um"]
    if not _ok_text(dw) or type(tl) is not int or tl <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "dwg": dw.strip(), "precision": tl <= 50}

def _r_log(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dy, ph = f["day_id"], f["photos"]
    if not _ok_text(dy) or type(ph) is not int or ph < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "day_id": dy.strip(), "photos": ph}

def _r_alt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ta, co = f["tag_alt"], f["cap_ok"]
    if type(ta) is not str or type(co) is not bool: return _inv(wf)
    clean = ta.strip()
    bad = (not clean) or clean.lower().endswith((".png", ".jpg")) or (not co)
    return {"task_id": wf, "status": "valid", "alt_issue": bad, "alt_len": len(clean)}

def _r_webp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    nm, kb, ex = f["name"], f["kb"], f["ext"]
    if not _ok_text(nm) or type(kb) is not int or kb <= 0 or ex not in ("png", "jpg", "webp"): return _inv(wf)
    conv = (kb > 200) or (ex != "webp")
    return {"task_id": wf, "status": "valid", "convert_webp": conv, "target": f"{nm.strip()}.webp"}

HANDLERS = {
    "audio-stem-rename-plan": _r_stem,
    "game-sfx-bank-naming-qa": _r_sfx,
    "leg-ocr-alto-lowconf-triage": _r_alto,
    "leg-redaction-ocr-leak-verify": _r_red,
    "med-dicom-burnin-ocr-phi-check": _r_dcm,
    "mfg-cnc-gcode-crash-safety-lint": _r_cnc,
    "mfg-cnc-toolpath-cycletime": _r_cyc,
    "mfg-iso9001-iatf-clause-map": _r_iso,
    "onet-10999-create-sketches-profiles-likenesses-posed": _r_sk,
    "onet-19484-select-digital-images-printing-specify": _r_prt,
    "onet-19491-examine-drawings-negatives-photographic-prints": _r_neg,
    "onet-20492-analyze-survey-reports-maps-drawings": _r_srv,
    "onet-3520-examine-analyze-data-ground-surveys": _r_gnd,
    "onet-8443-read-interpret-engineering-drawings-diagrams": _r_dwg,
    "onet-870-maintain-daily-logs-supplement-inspection": _r_log,
    "ops-docs-technical-diagram-alt": _r_alt,
    "ops-media-newsletter-hero-webp": _r_webp,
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
