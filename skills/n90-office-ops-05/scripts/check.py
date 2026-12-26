#!/usr/bin/env python3
"""Independent clean-room verifier for n90-office-ops-05 (20 workflows)."""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

TITLE_TO_SLUG: dict[str, str] = {
    "SMPTE TTML/DFXP XML captions to millisecond-exact SubRip .srt file": "ops-media-ttml-dfxp-to-srt-conv",
    "Episode silence intervals + target midroll windows to DAI cue-point CSV": "ops-media-podcast-dynamic-ad-markers",
    "ISBN-13 + 5-digit USD price add-on to Bookland EAN-13 + EAN-5 check JSON": "ops-media-print-barcode-ean13-svg",
    "Screen recording ffprobe frame PTS dump to VFR jitter & freeze-frame QA": "ops-media-vfr-to-cfr-audit",
    "Stereo track L/R correlation & phase stats to mono-fold risk audit": "ops-media-stereo-to-mono-fold-qa",
    "SDH hearing-impaired SRT file to sound-cue casing & dash-dialogue lint": "ops-media-subtitle-sdh-tag-lint",
    "Strava/Garmin GPX trackpoints XML to gain/loss, grade % & km splits CSV": "ops-fit-gpx-elevation-grade-csv",
    "Rider+bike kg, tire mm, surface & tubeless spec to front/rear PSI table": "ops-fit-cycling-tire-pressure",
    "Chainrings, cassette cogs & tire circumference mm to gear-inch & kph CSV": "ops-fit-cycling-gear-ratio-table",
    "Competition heat results CSV (Time/AMRAP/Load) to tie-aware event pts": "ops-fit-crossfit-wod-score-rank",
    "Daily scale weights & calorie intake CSV to empirical TDEE & delta": "ops-fit-cut-bulk-tdee-recalc",
    "Powerlifting flight attempt weights CSV to minimal-swap loader sequence": "ops-fit-gym-plate-change-order",
    "Course hole pars CSV + player scorecard CSV to +/- par & rating tie-out": "ops-fit-disc-golf-par-round",
    "Fencing pool bout matrix CSV to V/M, HS-HR indicator & DE seed table": "ops-fit-fencing-pool-bout-seed",
    "Mixed ergometer pace (MM:SS.t) & watt logs CSV to unified watt & cal CSV": "ops-fit-erg-power-pace-conv",
    "Multi-year workout CSV to chronological all-time PR progression ledger": "ops-fit-fitness-pr-milestone-log",
    "DC/AC load amps, round-trip wire ft & V-drop % limit to minimum AWG table": "ops-maker-wire-gauge-ampacity",
    "Multi-color craft SVG rects + roll width to cut length & layer manifest": "ops-maker-vinyl-plotter-weed-box",
    "Eurorack modules CSV (+12V/-12V/+5V mA & HP) to PSU rail & case fit QA": "ops-maker-synth-eurorack-power",
    "USB-C PD sink profiles vs charger PDO table to power-negotiation QA": "ops-maker-usb-pd-power-budget",
}

SPEC_KEYS: dict[str, tuple[str, ...]] = {
    "ops-media-ttml-dfxp-to-srt-conv": ("time_tc",),
    "ops-media-podcast-dynamic-ad-markers": ("silences", "target_sec"),
    "ops-media-print-barcode-ean13-svg": ("isbn13",),
    "ops-media-vfr-to-cfr-audit": ("pts_ms",),
    "ops-media-stereo-to-mono-fold-qa": ("corr_pct",),
    "ops-media-subtitle-sdh-tag-lint": ("cues",),
    "ops-fit-gpx-elevation-grade-csv": ("elev_m",),
    "ops-fit-cycling-tire-pressure": ("weight_kg", "tire_mm", "tubeless"),
    "ops-fit-cycling-gear-ratio-table": ("front_t", "rear_t"),
    "ops-fit-crossfit-wod-score-rank": ("scores",),
    "ops-fit-cut-bulk-tdee-recalc": ("avg_kcal", "weight_delta_g"),
    "ops-fit-gym-plate-change-order": ("attempts",),
    "ops-fit-disc-golf-par-round": ("pars", "strokes"),
    "ops-fit-fencing-pool-bout-seed": ("wins", "bouts", "hs", "hr"),
    "ops-fit-erg-power-pace-conv": ("watts", "seconds"),
    "ops-fit-fitness-pr-milestone-log": ("lifts",),
    "ops-maker-wire-gauge-ampacity": ("amps", "wire_ft"),
    "ops-maker-vinyl-plotter-weed-box": ("layers",),
    "ops-maker-synth-eurorack-power": ("hp_list", "max_hp"),
    "ops-maker-usb-pd-power-budget": ("sink_w", "charger_pdos"),
}


def clean_str(v: Any) -> bool:
    return type(v) is str and bool(v.strip()) and not any(unicodedata.category(c) in ("Cc", "Cf") for c in v)


def split_items(v: Any) -> list[str] | None:
    if not clean_str(v): return None
    out = [x.strip() for x in v.split("|") if x.strip()]
    return out if out else None


def parse_int_seq(v: Any) -> list[int] | None:
    raw = split_items(v)
    if raw is None: return None
    nums: list[int] = []
    for tok in raw:
        if re.fullmatch(r"-?[0-9]+", tok) is None:
            return None
        nums.append(int(tok))
    return nums


def err_out(slug: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": slug, "status": "invalid", "error": code}


def miss_out(slug: str, keys: list[str]) -> dict[str, Any]:
    return {"task_id": slug, "status": "needs_more_data", "missing": sorted(keys)}


def v_ttml(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    tc = d.get("time_tc")
    if not clean_str(tc): return err_out(slug)
    m = re.fullmatch(r"([0-9]{2}):([0-9]{2}):([0-9]{2})\.([0-9]{3})", tc.strip())
    if m is None: return err_out(slug)
    hh, mm, ss, ms = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
    if mm >= 60 or ss >= 60: return err_out(slug)
    return {"task_id": slug, "status": "valid", "srt_tc": f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"}


def v_midroll(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    sl, tg = parse_int_seq(d.get("silences")), d.get("target_sec")
    if sl is None or type(tg) is not int or tg < 0: return err_out(slug)
    pick = sl[0]
    best_dist = pick - tg if pick >= tg else tg - pick
    for x in sl[1:]:
        dist = x - tg if x >= tg else tg - x
        if dist < best_dist or (dist == best_dist and x < pick):
            pick = x
            best_dist = dist
    return {"task_id": slug, "status": "valid", "cue_sec": pick}


def v_isbn13(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ib = d.get("isbn13")
    if not clean_str(ib): return err_out(slug)
    s = ib.strip().replace("-", "")
    if re.fullmatch(r"[0-9]{13}", s) is None: return err_out(slug)
    acc = 0
    for i in range(12):
        acc += (ord(s[i]) - 48) * (1 if (i & 1) == 0 else 3)
    return {"task_id": slug, "status": "valid", "isbn13": s, "check_ok": ((10 - (acc % 10)) % 10) == (ord(s[12]) - 48)}


def v_vfr(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    pts = parse_int_seq(d.get("pts_ms"))
    if pts is None or len(pts) < 2: return err_out(slug)
    gaps = []
    for i in range(len(pts) - 1):
        g = pts[i + 1] - pts[i]
        if g <= 0: return err_out(slug)
        gaps.append(g)
    return {"task_id": slug, "status": "valid", "is_cfr": len(set(gaps)) == 1, "max_gap_ms": max(gaps)}


def v_stereo(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    cp = d.get("corr_pct")
    if type(cp) is not int or cp < -100 or cp > 100: return err_out(slug)
    return {"task_id": slug, "status": "valid", "phase_risk": cp < 0}


def v_sdh(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    cs = split_items(d.get("cues"))
    if cs is None: return err_out(slug)
    n = 0
    for c in cs:
        if c != c.upper(): n += 1
    return {"task_id": slug, "status": "valid", "cue_count": len(cs), "lowercase_flags": n}


def v_gpx(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    es = parse_int_seq(d.get("elev_m"))
    if es is None or len(es) < 2: return err_out(slug)
    up = dn = 0
    for i in range(len(es) - 1):
        df = es[i + 1] - es[i]
        if df > 0: up += df
        else: dn -= df
    return {"task_id": slug, "status": "valid", "gain_m": up, "loss_m": dn}


def v_tire(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    wk, tm, tb = d.get("weight_kg"), d.get("tire_mm"), d.get("tubeless")
    if type(wk) is not int or wk <= 0 or type(tm) is not int or tm <= 0 or type(tb) is not bool:
        return err_out(slug)
    rear = ((wk * 30) // tm) - (5 if tb else 0)
    front = rear - 4 if (rear - 4) > 15 else 15
    return {"task_id": slug, "status": "valid", "rear_psi": rear, "front_psi": front}


def v_gear(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ft, rt = d.get("front_t"), d.get("rear_t")
    if type(ft) is not int or ft <= 0 or type(rt) is not int or rt <= 0: return err_out(slug)
    return {"task_id": slug, "status": "valid", "ratio_x100": (ft * 100) // rt}


def v_wod(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    sc = parse_int_seq(d.get("scores"))
    if sc is None: return err_out(slug)
    return {"task_id": slug, "status": "valid", "best": max(sc), "athlete_count": len(sc)}


def v_tdee(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ak, wd = d.get("avg_kcal"), d.get("weight_delta_g")
    if type(ak) is not int or ak <= 0 or type(wd) is not int: return err_out(slug)
    return {"task_id": slug, "status": "valid", "est_tdee": ak - ((wd * 77) // 10)}


def v_plates(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    at = parse_int_seq(d.get("attempts"))
    if at is None: return err_out(slug)
    ok = True
    for i in range(len(at) - 1):
        if at[i] > at[i + 1]:
            ok = False
            break
    return {"task_id": slug, "status": "valid", "monotonic": ok, "max_kg": max(at)}


def v_disc(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    pr, st = parse_int_seq(d.get("pars")), parse_int_seq(d.get("strokes"))
    if pr is None or st is None or len(pr) != len(st): return err_out(slug)
    pt = sum(pr)
    return {"task_id": slug, "status": "valid", "par_total": pt, "score_diff": sum(st) - pt}


def v_fence(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    w, b, hs, hr = d.get("wins"), d.get("bouts"), d.get("hs"), d.get("hr")
    if not (type(w) is int and w >= 0 and type(b) is int and b > 0 and w <= b and type(hs) is int and hs >= 0 and type(hr) is int and hr >= 0):
        return err_out(slug)
    return {"task_id": slug, "status": "valid", "vm_bps": (w * 10000) // b, "indicator": hs - hr}


def v_erg(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    wt, sc = d.get("watts"), d.get("seconds")
    if type(wt) is not int or wt < 0 or type(sc) is not int or sc < 0: return err_out(slug)
    return {"task_id": slug, "status": "valid", "joules": wt * sc}


def v_pr_log(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    lf = parse_int_seq(d.get("lifts"))
    if lf is None: return err_out(slug)
    cur = lf[0]
    cnt = 1
    for x in lf[1:]:
        if x > cur:
            cur = x
            cnt += 1
    return {"task_id": slug, "status": "valid", "pr_count": cnt, "all_time_max": cur}


def v_awg(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    am, ft = d.get("amps"), d.get("wire_ft")
    if type(am) is not int or am <= 0 or type(ft) is not int or ft <= 0: return err_out(slug)
    prod = am * ft
    if prod <= 300: g = 14
    elif prod <= 600: g = 12
    elif prod <= 1000: g = 10
    else: g = 8
    return {"task_id": slug, "status": "valid", "min_awg": g}


def v_vinyl(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    ls = split_items(d.get("layers"))
    if ls is None: return err_out(slug)
    u = sorted(set(ls))
    return {"task_id": slug, "status": "valid", "layer_count": len(u), "layers": u}


def v_eurorack(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    hl, mh = parse_int_seq(d.get("hp_list")), d.get("max_hp")
    if hl is None or type(mh) is not int or mh <= 0 or any(x <= 0 for x in hl): return err_out(slug)
    sm = sum(hl)
    return {"task_id": slug, "status": "valid", "used_hp": sm, "fits": sm <= mh}


def v_usb_pd(slug: str, d: dict[str, Any]) -> dict[str, Any]:
    sw, pd = d.get("sink_w"), parse_int_seq(d.get("charger_pdos"))
    if type(sw) is not int or sw <= 0 or pd is None or any(x <= 0 for x in pd): return err_out(slug)
    ok = [x for x in pd if x <= sw]
    return {"task_id": slug, "status": "valid", "negotiated_w": max(ok) if ok else 0}


VERIFIERS = {
    "ops-media-ttml-dfxp-to-srt-conv": v_ttml,
    "ops-media-podcast-dynamic-ad-markers": v_midroll,
    "ops-media-print-barcode-ean13-svg": v_isbn13,
    "ops-media-vfr-to-cfr-audit": v_vfr,
    "ops-media-stereo-to-mono-fold-qa": v_stereo,
    "ops-media-subtitle-sdh-tag-lint": v_sdh,
    "ops-fit-gpx-elevation-grade-csv": v_gpx,
    "ops-fit-cycling-tire-pressure": v_tire,
    "ops-fit-cycling-gear-ratio-table": v_gear,
    "ops-fit-crossfit-wod-score-rank": v_wod,
    "ops-fit-cut-bulk-tdee-recalc": v_tdee,
    "ops-fit-gym-plate-change-order": v_plates,
    "ops-fit-disc-golf-par-round": v_disc,
    "ops-fit-fencing-pool-bout-seed": v_fence,
    "ops-fit-erg-power-pace-conv": v_erg,
    "ops-fit-fitness-pr-milestone-log": v_pr_log,
    "ops-maker-wire-gauge-ampacity": v_awg,
    "ops-maker-vinyl-plotter-weed-box": v_vinyl,
    "ops-maker-synth-eurorack-power": v_eurorack,
    "ops-maker-usb-pd-power-budget": v_usb_pd,
}


def compute_expected(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    slug = payload.get("workflow")
    fields = payload.get("fields")
    if type(slug) is not str or slug not in VERIFIERS:
        return {"task_id": slug if type(slug) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return err_out(slug, "bad_shape")
    allowed = set(SPEC_KEYS[slug])
    for key in fields:
        if type(key) is not str or key not in allowed:
            return err_out(slug, "bad_input")
    absent = [key for key in SPEC_KEYS[slug] if key not in fields or fields[key] is None or fields[key] == ""]
    if absent:
        return miss_out(slug, absent)
    return VERIFIERS[slug](slug, fields)


def parse_memo_lines(memo: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    bullets: dict[str, Any] = {}
    for line in memo.splitlines():
        s = line.strip()
        if wf is None:
            for pfx in ("Subject: ", "Ticket: ", "Memo - ", "Work Request: "):
                if s.startswith(pfx):
                    wf = TITLE_TO_SLUG.get(s[len(pfx):].strip())
                    break
        elif s.startswith("- ") and ": " in s:
            k, rv = s[2:].split(": ", 1)
            k, rv = k.strip(), rv.strip()
            if len(rv) >= 2 and rv[0] == '"' and rv[-1] == '"':
                bullets[k] = rv[1:-1]
            elif rv == "true": bullets[k] = True
            elif rv == "false": bullets[k] = False
            elif re.fullmatch(r"-?[0-9]+", rv): bullets[k] = int(rv)
            else: bullets[k] = rv
    return wf, bullets


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str): memo = ""
    raw = output_text.strip()
    if not raw: return ["FIX: empty output; return compact JSON only."]
    try: obj = json.loads(raw)
    except Exception: return ["FIX: output valid JSON only, with no markdown fences."]
    if type(obj) is not dict: return ["FIX: output must be a JSON object."]
    wf_exp, bullets = parse_memo_lines(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        slug, fields = obj.get("workflow"), obj.get("fields")
        if type(slug) is not str or slug not in SPEC_KEYS: return ["FIX: workflow must match one exact row in SKILL.md."]
        if wf_exp is not None and slug != wf_exp: return [f"FIX: workflow must match the memo Subject row ({wf_exp})."]
        if type(fields) is not dict: return ["FIX: fields must be a JSON object."]
        for k, v in fields.items():
            if type(v) is str and any(unicodedata.category(c) in ("Cc", "Cf") for c in v):
                return [f"FIX: field {k} contains control characters."]
            if type(v) not in (str, int, float, bool, type(None)):
                if type(v) is list:
                    return [f'FIX: field "{k}" must be ONE single quoted JSON string preserving "|" verbatim, NOT a JSON array [...].']
                return [f"FIX: field {k} must be a flat scalar value."]
        if wf_exp is not None:
            for k in bullets:
                if k not in fields: return [f"FIX: include explicit input bullet key {k}."]
            allowed = set(SPEC_KEYS[slug])
            for k in fields:
                if k not in allowed:
                    return [f"FIX: omit unknown key {k} not in the workflow schema."]
                if k not in bullets and not (fields[k] is None or fields[k] == ""):
                    pkeys = ", ".join(f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}" for pk in sorted(bullets.keys())) if bullets else "(none)"
                    return [f"FIX: DELETE unrequested key \"{k}\" (not a bullet in the memo). Emit ONLY these keys: [{pkeys}]."]
            for k in bullets:
                if type(fields[k]) is not type(bullets[k]) or fields[k] != bullets[k]:
                    if type(bullets[k]) is str and type(fields[k]) is not str:
                        return [f"FIX: field '{k}' is quoted text and must be a JSON string (not a number/bool/array)."]
                    if type(bullets[k]) in (int, bool) and type(fields[k]) is str:
                        return [f"FIX: field '{k}' is an unquoted {'boolean' if type(bullets[k]) is bool else 'integer'} and must be emitted without quotes."]
                    return ["FIX: a field value disagrees with the input bullet (copy the exact characters inside the quotes verbatim, keeping one pair of quotes and all delimiters)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"): return ["FIX: unrecognized status value."]
        if wf_exp is not None and obj.get("task_id") != wf_exp: return ["FIX: task_id must match the memo Subject row."]
        if wf_exp is not None and obj != compute_expected({"workflow": wf_exp, "fields": bullets}):
            pkeys = ", ".join(f"{pk}:{'bool' if type(bullets[pk]) is bool else ('int' if type(bullets[pk]) is int else 'str')}" for pk in sorted(bullets.keys())) if bullets else "(none)"
            exp_s = compute_expected({"workflow": wf_exp, "fields": bullets})
            if exp_s.get("status") == "needs_more_data" and obj.get("status") in ("valid", "invalid"):
                return [f"FIX: EXTRA HALLUCINATED KEY! The memo does NOT contain bullet(s) {exp_s['missing']}. Delete them completely and emit ONLY: [{pkeys}]."]
            if obj.get("status") == "needs_more_data":
                return [f"FIX: fields omitted one or more input bullets. Emit ONLY these exact key(s) with exact JSON types: [{pkeys}]."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input memo has ZERO bullet lines, so return fields as an empty object {}."]
            return [f"FIX: Wrong extraction. Emit ONLY bullet key(s): [{pkeys}]. Copy quoted text as ONE string keeping '|' (never [...]), unquoted digits as bare numbers, true/false as booleans."]
        return []
    return ["FIX: output exactly {\"workflow\":\"<slug>\",\"fields\":{...}}."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt: return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict: return ["FIX: case expected object is malformed."]
    got = compute_expected(obj) if set(obj.keys()) == {"workflow", "fields"} else obj
    return [] if got == exp else ["FIX: computed result does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade"); return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs: print(e)
        return 1
    print("PASS"); return 0


if __name__ == "__main__":
    raise SystemExit(main())
