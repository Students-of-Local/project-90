#!/usr/bin/env python3
"""Deterministic renderer for n94-general-ops-12 (20 workflows)."""
from __future__ import annotations

import json
import sys
import unicodedata
from typing import Any

WF_FIELDS: dict[str, tuple[str, ...]] = {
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



def _r_scr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc, ex = f["scenes"], f["ext_n"]
    if type(sc) is not int or type(ex) is not int or sc <= 0 or ex < 0 or ex > sc: return _inv(wf)
    return {"task_id": wf, "status": "valid", "int_scenes": sc - ex, "ext_pct": (ex * 100) // sc}

def _r_spr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds, iv = f["dur_s"], f["interval_s"]
    if type(ds) is not int or type(iv) is not int or ds <= 0 or iv <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "thumb_count": (ds + iv - 1) // iv}

def _r_ipt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, cn = _plist(f["tags"]), _plist(f["canon"])
    if not tg or cn is None: return _inv(wf)
    ok = sum(1 for t in tg if t in cn)
    return {"task_id": wf, "status": "valid", "canonical_n": ok, "unmapped_n": len(tg) - ok}

def _r_crp(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w, h = f["w"], f["h"]
    if type(w) is not int or type(h) is not int or w <= 0 or h <= 0: return _inv(wf)
    ori = "landscape" if w > h else ("portrait" if h > w else "square")
    return {"task_id": wf, "status": "valid", "orientation": ori, "sq_side": min(w, h)}

def _r_brs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sh = _plist(f["shots"])
    if not sh: return _inv(wf)
    return {"task_id": wf, "status": "valid", "keeper_n": 1, "drop_n": len(sh) - 1}

def _r_seq(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cm, st = _plist(f["cams"]), f["seq_start"]
    if not cm or type(st) is not int or st < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "end_seq": st + len(cm) - 1, "cam_count": len(cm)}

def _r_gps(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ks = _plist(f["exif_keys"])
    if not ks: return _inv(wf)
    bad = [k for k in ks if k.lower() in ("gps", "serial", "owner", "artist")]
    return {"task_id": wf, "status": "valid", "pii_hits": len(bad), "scrub_ok": not bad}

def _r_rel(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, rl = _plist(f["persons"]), _plist(f["released"])
    if not pr or rl is None: return _inv(wf)
    miss = len(set(pr) - set(rl))
    return {"task_id": wf, "status": "valid", "uncleared_n": miss, "cleared": miss == 0}

def _r_raw(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rw, xm = _plist(f["raws"]), _plist(f["xmps"])
    if not rw or xm is None: return _inv(wf)
    return {"task_id": wf, "status": "valid", "orphan_xmp": len(set(xm) - set(rw)), "missing_xmp": len(set(rw) - set(xm))}

def _r_rss(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tg, he = _plist(f["tags"]), f["has_enc"]
    if not tg or type(he) is not bool or any('"' in x for x in tg): return _inv(wf)
    req = {"title", "author", "category"}
    miss = len(req - set(t.lower() for t in tg))
    return {"task_id": wf, "status": "valid", "missing_req": miss, "itunes_ok": miss == 0 and he}

def _r_pf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dp, bl, cm = f["dpi"], f["bleed_mm"], f["cmyk"]
    if type(dp) is not int or type(bl) is not int or type(cm) is not bool or dp < 0 or bl < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "preflight_ok": dp >= 300 and bl >= 3 and cm}

def _r_cm(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tp, fp, fn = f["tp"], f["fp"], f["fn"]
    if type(tp) is not int or type(fp) is not int or type(fn) is not int or min(tp, fp, fn) < 0: return _inv(wf)
    p = (tp * 100) // (tp + fp) if (tp + fp) > 0 else 0
    r = (tp * 100) // (tp + fn) if (tp + fn) > 0 else 0
    return {"task_id": wf, "status": "valid", "prec_pct": p, "rec_pct": r}

def _r_cb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs = _pints(f["counts"])
    if not cs or min(cs) <= 0: return _inv(wf)
    ratio = (max(cs) * 10) // min(cs)
    return {"task_id": wf, "status": "valid", "total_n": sum(cs), "imbalance_x10": ratio}

def _r_lk(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tr, ev = _plist(f["train_ids"]), _plist(f["eval_ids"])
    if not tr or not ev: return _inv(wf)
    ov = len(set(tr) & set(ev))
    return {"task_id": wf, "status": "valid", "leak_count": ov, "clean": ov == 0}

def _r_wer(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rf, hy = f["ref"], f["hyp"]
    if not (_ok_text(rf) and _ok_text(hy)): return _inv(wf)
    rw, hw = rf.strip().lower().split(), hy.strip().lower().split()
    if not rw: return _inv(wf)
    diff = sum(1 for a, b in zip(rw, hw) if a != b) + abs(len(rw) - len(hw))
    return {"task_id": wf, "status": "valid", "word_edits": diff, "exact_match": diff == 0}

def _r_par(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ga, aa, gb, ab = f["gb_a"], f["acc_a"], f["gb_b"], f["acc_b"]
    if any(type(x) is not int or x < 0 for x in (ga, aa, gb, ab)): return _inv(wf)
    a_dom = (ga <= gb and aa >= ab) and (ga < gb or aa > ab)
    return {"task_id": wf, "status": "valid", "a_dominates_b": a_dom}

def _r_aud(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ds = _pints(f["durs_s"])
    if not ds or min(ds) < 0: return _inv(wf)
    tot = sum(ds)
    return {"task_id": wf, "status": "valid", "total_s": tot, "hours_floor": tot // 3600}

def _r_ece(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    p, y = f["p_pct"], f["label"]
    if type(p) is not int or p < 0 or p > 100 or type(y) is not int or y not in (0, 1): return _inv(wf)
    err = p if y == 0 else (100 - p)
    return {"task_id": wf, "status": "valid", "abs_err_pct": err, "brier_x100": (err * err) // 100}

def _r_cap(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w, c = f["words"], f["cap"]
    if type(w) is not int or type(c) is not int or w < 0 or c <= 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "over_cap": w > c, "excess": max(0, w - c)}

def _r_emb(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    dm, nn, np = f["dim"], f["has_nan"], f["norm_pct"]
    if type(dm) is not int or dm <= 0 or type(nn) is not bool or type(np) is not int or np < 0: return _inv(wf)
    return {"task_id": wf, "status": "valid", "vec_ok": (not nn) and (95 <= np <= 105), "dim": dm}

HANDLERS = {
    "onet-9305-read-scripts-location-set-design": _r_scr,
    "ops-media-image-sprite-sheet-map": _r_spr,
    "ops-media-iptc-keyword-taxonomy": _r_ipt,
    "ops-media-photo-aspect-crop-manifest": _r_crp,
    "ops-media-photo-burst-dedupe": _r_brs,
    "ops-media-photo-filename-seq-fix": _r_seq,
    "ops-media-photo-gps-privacy-strip": _r_gps,
    "ops-media-press-photo-release-map": _r_rel,
    "ops-media-raw-photo-sidecar-sync": _r_raw,
    "podcast-rss-itunes-audit": _r_rss,
    "print-preflight-spec-audit": _r_pf,
    "confusion-matrix-metrics": _r_cm,
    "dataset-class-balance-report": _r_cb,
    "eval-jsonl-leakage-audit": _r_lk,
    "ocr-wer-cer-eval": _r_wer,
    "quant-benchmark-pareto": _r_par,
    "sec-audio-manifest-dur-sum": _r_aud,
    "sec-calibration-ece-brier": _r_ece,
    "sec-clip-caption-length-lint": _r_cap,
    "sec-embedding-cosine-drift": _r_emb,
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
