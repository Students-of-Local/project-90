#!/usr/bin/env python3
"""Deterministic pure-Python renderer for n90-office-ops-05 (20 workflows)."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from typing import Any


def _txt(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def _pos(v: Any) -> bool:
    return type(v) is int and v > 0


def _nn(v: Any) -> bool:
    return type(v) is int and v >= 0


def _pipe(v: Any) -> list[str] | None:
    if not _txt(v): return None
    ps = [x.strip() for x in v.split("|") if x.strip()]
    return ps if ps else None


def _ints(v: Any) -> list[int] | None:
    ps = _pipe(v)
    if ps is None: return None
    out = []
    for p in ps:
        if not re.fullmatch(r"-?[0-9]+", p): return None
        out.append(int(p))
    return out


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, miss: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(miss)}


def _r_ttml(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    tc = f.get("time_tc")
    if not _txt(tc): return _bad(wf)
    m = re.fullmatch(r"([0-9]{2}):([0-9]{2}):([0-9]{2})\.([0-9]{3})", tc.strip())
    if not m: return _bad(wf)
    hh, mm, ss, ms = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
    if mm >= 60 or ss >= 60: return _bad(wf)
    return {"task_id": wf, "status": "valid", "srt_tc": f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"}


def _r_midroll(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sl, tg = _ints(f.get("silences")), f.get("target_sec")
    if sl is None or not _nn(tg): return _bad(wf)
    best = min(sl, key=lambda x: (abs(x - tg), x))
    return {"task_id": wf, "status": "valid", "cue_sec": best}


def _r_isbn13(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ib = f.get("isbn13")
    if not _txt(ib): return _bad(wf)
    d = ib.strip().replace("-", "")
    if not re.fullmatch(r"[0-9]{13}", d): return _bad(wf)
    tot = sum((ord(d[i]) - 48) * (1 if i % 2 == 0 else 3) for i in range(12))
    chk = (10 - (tot % 10)) % 10
    return {"task_id": wf, "status": "valid", "isbn13": d, "check_ok": chk == (ord(d[12]) - 48)}


def _r_vfr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pts = _ints(f.get("pts_ms"))
    if pts is None or len(pts) < 2: return _bad(wf)
    deltas = [pts[i + 1] - pts[i] for i in range(len(pts) - 1)]
    if any(d <= 0 for d in deltas): return _bad(wf)
    return {"task_id": wf, "status": "valid", "is_cfr": len(set(deltas)) == 1, "max_gap_ms": max(deltas)}


def _r_stereo(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cp = f.get("corr_pct")
    if type(cp) is not int or not (-100 <= cp <= 100): return _bad(wf)
    return {"task_id": wf, "status": "valid", "phase_risk": cp < 0}


def _r_sdh(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    cs = _pipe(f.get("cues"))
    if cs is None: return _bad(wf)
    bad = sum(1 for c in cs if c != c.upper())
    return {"task_id": wf, "status": "valid", "cue_count": len(cs), "lowercase_flags": bad}


def _r_gpx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    es = _ints(f.get("elev_m"))
    if es is None or len(es) < 2: return _bad(wf)
    gain = sum(max(0, es[i + 1] - es[i]) for i in range(len(es) - 1))
    loss = sum(max(0, es[i] - es[i + 1]) for i in range(len(es) - 1))
    return {"task_id": wf, "status": "valid", "gain_m": gain, "loss_m": loss}


def _r_tire(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wk, tm, tb = f.get("weight_kg"), f.get("tire_mm"), f.get("tubeless")
    if not _pos(wk) or not _pos(tm) or type(tb) is not bool: return _bad(wf)
    base = (wk * 30) // tm
    rear = base - (5 if tb else 0)
    return {"task_id": wf, "status": "valid", "rear_psi": rear, "front_psi": max(15, rear - 4)}


def _r_gear(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ft, rt = f.get("front_t"), f.get("rear_t")
    if not _pos(ft) or not _pos(rt): return _bad(wf)
    return {"task_id": wf, "status": "valid", "ratio_x100": ft * 100 // rt}


def _r_wod(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sc = _ints(f.get("scores"))
    if sc is None: return _bad(wf)
    return {"task_id": wf, "status": "valid", "best": max(sc), "athlete_count": len(sc)}


def _r_tdee(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ak, wd = f.get("avg_kcal"), f.get("weight_delta_g")
    if not _pos(ak) or type(wd) is not int: return _bad(wf)
    return {"task_id": wf, "status": "valid", "est_tdee": ak - (wd * 77 // 10)}


def _r_plates(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    at = _ints(f.get("attempts"))
    if at is None: return _bad(wf)
    return {"task_id": wf, "status": "valid", "monotonic": all(at[i] <= at[i + 1] for i in range(len(at) - 1)), "max_kg": max(at)}


def _r_disc(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pr, st = _ints(f.get("pars")), _ints(f.get("strokes"))
    if pr is None or st is None or len(pr) != len(st): return _bad(wf)
    return {"task_id": wf, "status": "valid", "par_total": sum(pr), "score_diff": sum(st) - sum(pr)}


def _r_fence(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    w, b, hs, hr = f.get("wins"), f.get("bouts"), f.get("hs"), f.get("hr")
    if not _nn(w) or not _pos(b) or w > b or not _nn(hs) or not _nn(hr): return _bad(wf)
    return {"task_id": wf, "status": "valid", "vm_bps": w * 10000 // b, "indicator": hs - hr}


def _r_erg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    wt, sc = f.get("watts"), f.get("seconds")
    if not _nn(wt) or not _nn(sc): return _bad(wf)
    return {"task_id": wf, "status": "valid", "joules": wt * sc}


def _r_pr_log(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    lf = _ints(f.get("lifts"))
    if lf is None: return _bad(wf)
    best = -1
    prs = 0
    for x in lf:
        if x > best:
            best = x
            prs += 1
    return {"task_id": wf, "status": "valid", "pr_count": prs, "all_time_max": best}


def _r_awg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    am, ft = f.get("amps"), f.get("wire_ft")
    if not _pos(am) or not _pos(ft): return _bad(wf)
    load = am * ft
    awg = 14 if load <= 300 else (12 if load <= 600 else (10 if load <= 1000 else 8))
    return {"task_id": wf, "status": "valid", "min_awg": awg}


def _r_vinyl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    ls = _pipe(f.get("layers"))
    if ls is None: return _bad(wf)
    uniq = sorted(set(ls))
    return {"task_id": wf, "status": "valid", "layer_count": len(uniq), "layers": uniq}


def _r_eurorack(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    hl, mh = _ints(f.get("hp_list")), f.get("max_hp")
    if hl is None or not _pos(mh) or any(x <= 0 for x in hl): return _bad(wf)
    tot = sum(hl)
    return {"task_id": wf, "status": "valid", "used_hp": tot, "fits": tot <= mh}


def _r_usb_pd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    sw, pd = f.get("sink_w"), _ints(f.get("charger_pdos"))
    if not _pos(sw) or pd is None or any(x <= 0 for x in pd): return _bad(wf)
    hits = [x for x in pd if x <= sw]
    return {"task_id": wf, "status": "valid", "negotiated_w": max(hits) if hits else 0}


REQUIRED: dict[str, list[str]] = {
    "ops-media-ttml-dfxp-to-srt-conv": ["time_tc"],
    "ops-media-podcast-dynamic-ad-markers": ["silences", "target_sec"],
    "ops-media-print-barcode-ean13-svg": ["isbn13"],
    "ops-media-vfr-to-cfr-audit": ["pts_ms"],
    "ops-media-stereo-to-mono-fold-qa": ["corr_pct"],
    "ops-media-subtitle-sdh-tag-lint": ["cues"],
    "ops-fit-gpx-elevation-grade-csv": ["elev_m"],
    "ops-fit-cycling-tire-pressure": ["weight_kg", "tire_mm", "tubeless"],
    "ops-fit-cycling-gear-ratio-table": ["front_t", "rear_t"],
    "ops-fit-crossfit-wod-score-rank": ["scores"],
    "ops-fit-cut-bulk-tdee-recalc": ["avg_kcal", "weight_delta_g"],
    "ops-fit-gym-plate-change-order": ["attempts"],
    "ops-fit-disc-golf-par-round": ["pars", "strokes"],
    "ops-fit-fencing-pool-bout-seed": ["wins", "bouts", "hs", "hr"],
    "ops-fit-erg-power-pace-conv": ["watts", "seconds"],
    "ops-fit-fitness-pr-milestone-log": ["lifts"],
    "ops-maker-wire-gauge-ampacity": ["amps", "wire_ft"],
    "ops-maker-vinyl-plotter-weed-box": ["layers"],
    "ops-maker-synth-eurorack-power": ["hp_list", "max_hp"],
    "ops-maker-usb-pd-power-budget": ["sink_w", "charger_pdos"],
}

HANDLERS = {
    "ops-media-ttml-dfxp-to-srt-conv": _r_ttml,
    "ops-media-podcast-dynamic-ad-markers": _r_midroll,
    "ops-media-print-barcode-ean13-svg": _r_isbn13,
    "ops-media-vfr-to-cfr-audit": _r_vfr,
    "ops-media-stereo-to-mono-fold-qa": _r_stereo,
    "ops-media-subtitle-sdh-tag-lint": _r_sdh,
    "ops-fit-gpx-elevation-grade-csv": _r_gpx,
    "ops-fit-cycling-tire-pressure": _r_tire,
    "ops-fit-cycling-gear-ratio-table": _r_gear,
    "ops-fit-crossfit-wod-score-rank": _r_wod,
    "ops-fit-cut-bulk-tdee-recalc": _r_tdee,
    "ops-fit-gym-plate-change-order": _r_plates,
    "ops-fit-disc-golf-par-round": _r_disc,
    "ops-fit-fencing-pool-bout-seed": _r_fence,
    "ops-fit-erg-power-pace-conv": _r_erg,
    "ops-fit-fitness-pr-milestone-log": _r_pr_log,
    "ops-maker-wire-gauge-ampacity": _r_awg,
    "ops-maker-vinyl-plotter-weed-box": _r_vinyl,
    "ops-maker-synth-eurorack-power": _r_eurorack,
    "ops-maker-usb-pd-power-budget": _r_usb_pd,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _bad(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _bad(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None or fields[k] == ""]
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
        print("FIX: empty input"); return 1
    try: obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON"); return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object"); return 1
    out = render_payload(obj)
    print(json.dumps(out, separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
