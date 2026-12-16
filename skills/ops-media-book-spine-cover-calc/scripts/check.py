#!/usr/bin/env python3
"""Independent exact-rational verifier for ops-media-book-spine-cover-calc (10 media/maker QA standards)."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK = {
    "book_spine": "ops-media-book-spine-cover-calc",
    "cmyk_tac": "ops-media-print-cmyk-ink-cover",
    "smpte_tc": "ops-media-dropframe-timecode-conv",
    "bwf_sync": "ops-media-audio-stems-sync-offset",
    "vo_wpm": "ops-media-voiceover-script-wpm",
    "comic_bleed": "ops-media-comic-page-bleed-check",
    "thumb_safezone": "ops-media-thumbnail-safezone-qa",
    "heatset_boss": "ops-maker-heatset-insert-boss",
    "soap_lye": "ops-maker-soap-lye-saponify",
}

REQ_FIELDS: dict[str, tuple[str, ...]] = {
    "ops-media-book-spine-cover-calc": ("trim_width_in", "trim_height_in", "page_count", "caliper_in"),
    "ops-media-print-cmyk-ink-cover": ("tac_cap_pct", "samples"),
    "ops-media-dropframe-timecode-conv": ("frame_index", "fps_mode", "drop_frame"),
    "ops-media-audio-stems-sync-offset": ("stems",),
    "ops-media-voiceover-script-wpm": ("cues",),
    "ops-media-comic-page-bleed-check": ("trim_width_in", "trim_height_in", "bleed_in", "min_dpi", "pages"),
    "ops-media-thumbnail-safezone-qa": ("platform", "canvas_w", "canvas_h", "boxes"),
    "ops-maker-heatset-insert-boss": ("thread_size", "hole_type", "insert_length_mm", "min_wall_mm"),
    "ops-maker-soap-lye-saponify": ("lye_type", "superfat_pct", "water_g", "oils"),
}

OPT_FIELDS: dict[str, tuple[str, ...]] = {
    "ops-media-book-spine-cover-calc": ("bleed_in", "ppi"),
    "ops-media-voiceover-script-wpm": ("target_wpm",),
    "ops-media-comic-page-bleed-check": ("spine_in",),
}

TINY_F = Fraction(1, 10**9)
HEATSET_TABLE: dict[str, dict[str, Fraction]] = {
    "M2": {"straight": Fraction(16, 5), "tapered_bottom": Fraction(3), "tapered_top": Fraction(17, 5)},
    "M2.5": {"straight": Fraction(4), "tapered_bottom": Fraction(19, 5), "tapered_top": Fraction(21, 5)},
    "M3": {"straight": Fraction(4), "tapered_bottom": Fraction(19, 5), "tapered_top": Fraction(21, 5)},
    "M4": {"straight": Fraction(28, 5), "tapered_bottom": Fraction(27, 5), "tapered_top": Fraction(29, 5)},
    "M5": {"straight": Fraction(32, 5), "tapered_bottom": Fraction(31, 5), "tapered_top": Fraction(33, 5)},
    "M6": {"straight": Fraction(8), "tapered_bottom": Fraction(39, 5), "tapered_top": Fraction(41, 5)},
}
SAP_TABLE: dict[str, tuple[Fraction, Fraction]] = {
    "olive": (Fraction(135, 1000), Fraction(189, 1000)),
    "coconut": (Fraction(183, 1000), Fraction(257, 1000)),
    "palm": (Fraction(142, 1000), Fraction(199, 1000)),
    "shea_butter": (Fraction(128, 1000), Fraction(180, 1000)),
    "castor": (Fraction(128, 1000), Fraction(180, 1000)),
    "avocado": (Fraction(134, 1000), Fraction(188, 1000)),
    "sweet_almond": (Fraction(137, 1000), Fraction(192, 1000)),
    "cocoa_butter": (Fraction(137, 1000), Fraction(192, 1000)),
    "sunflower": (Fraction(135, 1000), Fraction(189, 1000)),
    "lard": (Fraction(141, 1000), Fraction(198, 1000)),
}


def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(f"bad constant {tok}")


def _parse_int(tok: str) -> Any:
    if len(tok) > 32:
        return float("inf")
    return int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dup, parse_constant=_no_const, parse_int=_parse_int)


def _strict_eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        if a.keys() != b.keys():
            return False
        return all(_strict_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_strict_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, float):
        if math.isnan(a) or math.isnan(b):
            return False
        return a == b
    return a == b


def _frac(val: Any, lo: Fraction, hi: Fraction) -> Fraction | None:
    if type(val) is int:
        if val < -10**12 or val > 10**12:
            return None
        s = str(val)
    elif type(val) is float:
        if not math.isfinite(val):
            return None
        s = str(val)
    else:
        return None
    if len(s) > 32:
        return None
    try:
        f = Fraction(s)
    except ValueError:
        return None
    if f < lo or f > hi:
        return None
    if f != 0 and abs(f) < TINY_F:
        return None
    return f


def _int_in(val: Any, lo: int, hi: int) -> int | None:
    if type(val) is not int:
        return None
    return val if lo <= val <= hi else None


def _rhu_int_scaled(val: Fraction, places: int) -> int:
    scale = 10**places
    scaled = val * scale
    neg = scaled < 0
    if neg:
        scaled = -scaled
    q, r = divmod(scaled.numerator, scaled.denominator)
    if 2 * r >= scaled.denominator:
        q += 1
    return -q if neg else q


def _rhu(val: Fraction, places: int) -> float:
    out = float(Fraction(_rhu_int_scaled(val, places), 10**places))
    return 0.0 if out == 0.0 else out


def _ceil_q(val: Fraction, places: int) -> float:
    scale = 10**places
    scaled = val * scale
    q, r = divmod(scaled.numerator, scaled.denominator)
    if r > 0:
        q += 1
    out = float(Fraction(q, scale))
    return 0.0 if out == 0.0 else out


def _invalid(tid: str, code: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": code}


def _check_missing(tid: str, payload: Any) -> dict[str, Any] | None:
    req = REQ_FIELDS[tid]
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(req)}
    if not isinstance(payload, dict):
        return _invalid(tid, "bad_shape")
    allowed = set(req) | set(OPT_FIELDS.get(tid, ()))
    if not set(payload.keys()).issubset(allowed):
        return _invalid(tid, "bad_keys")
    if tid == "ops-media-book-spine-cover-calc" and "ppi" in payload and payload["ppi"] is not None:
        eff_req = tuple(k for k in req if k != "caliper_in")
        missing = sorted(k for k in eff_req if k not in payload or payload[k] is None)
    else:
        missing = sorted(k for k in req if k not in payload or payload[k] is None)
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": missing}
    return None


def _eval_book_spine(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    tw = _frac(p["trim_width_in"], Fraction(3), Fraction(20))
    th = _frac(p["trim_height_in"], Fraction(3), Fraction(20))
    pages = _int_in(p["page_count"], 2, 2000)
    if None in (tw, th, pages) or pages % 2 != 0:
        return _invalid(tid, "bad_range")
    bleed = Fraction(1, 8)
    if "bleed_in" in p and p["bleed_in"] is not None:
        bleed = _frac(p["bleed_in"], Fraction(0), Fraction(1, 2))
        if bleed is None:
            return _invalid(tid, "bad_range")
    has_cal = "caliper_in" in p and p["caliper_in"] is not None
    has_ppi = "ppi" in p and p["ppi"] is not None
    if has_cal and has_ppi:
        return _invalid(tid, "bad_value")
    sheets = pages // 2
    if has_cal:
        cal = _frac(p["caliper_in"], Fraction(1, 1000), Fraction(1, 20))
        if cal is None:
            return _invalid(tid, "bad_range")
        spine = sheets * cal
    else:
        ppi = _frac(p["ppi"], Fraction(100), Fraction(1000))
        if ppi is None:
            return _invalid(tid, "bad_range")
        spine = Fraction(pages, 1) / ppi
    wrap_w = 2 * tw + spine + 2 * bleed
    wrap_h = th + 2 * bleed
    return {
        "task_id": tid,
        "status": "valid",
        "sheets": sheets,
        "spine_width_in": _rhu(spine, 4),
        "spine_width_pt": _rhu(spine * 72, 2),
        "wrap_width_in": _rhu(wrap_w, 4),
        "wrap_height_in": _rhu(wrap_h, 4),
        "wrap_width_pt": _rhu(wrap_w * 72, 2),
        "wrap_height_pt": _rhu(wrap_h * 72, 2),
    }


def _eval_cmyk_tac(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    cap = _int_in(p["tac_cap_pct"], 280, 320)
    if cap not in (280, 300, 320):
        return _invalid(tid, "bad_enum")
    samples = p["samples"]
    if not isinstance(samples, list) or not (1 <= len(samples) <= 64):
        return _invalid(tid, "bad_value")
    req_k = {"page", "x_mm", "y_mm", "c", "m", "y", "k"}
    overruns: list[dict[str, Any]] = []
    pages_bad: set[int] = set()
    max_tac = Fraction(0)
    for item in samples:
        if not isinstance(item, dict) or set(item.keys()) != req_k:
            return _invalid(tid, "bad_shape")
        pg = _int_in(item["page"], 1, 10000)
        xm = _frac(item["x_mm"], Fraction(0), Fraction(2000))
        ym = _frac(item["y_mm"], Fraction(0), Fraction(2000))
        c = _frac(item["c"], Fraction(0), Fraction(100))
        m = _frac(item["m"], Fraction(0), Fraction(100))
        y = _frac(item["y"], Fraction(0), Fraction(100))
        k = _frac(item["k"], Fraction(0), Fraction(100))
        if None in (pg, xm, ym, c, m, y, k):
            return _invalid(tid, "bad_range")
        tac = c + m + y + k
        if tac > max_tac:
            max_tac = tac
        if tac > cap:
            pages_bad.add(pg)
            overruns.append({"page": pg, "x_mm": _rhu(xm, 2), "y_mm": _rhu(ym, 2), "tac_pct": _rhu(tac, 2)})
    return {
        "task_id": tid,
        "status": "valid",
        "tac_cap_pct": cap,
        "sample_count": len(samples),
        "max_tac_pct": _rhu(max_tac, 2),
        "overrun_pages": sorted(pages_bad),
        "overruns": overruns,
        "pass_all": len(overruns) == 0,
    }


def _eval_smpte_tc(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    mode = p["fps_mode"]
    df = p["drop_frame"]
    if not isinstance(mode, str) or mode not in ("29.97", "59.94"):
        return _invalid(tid, "bad_enum")
    if type(df) is not bool:
        return _invalid(tid, "bad_shape")
    base_fps = 30 if mode == "29.97" else 60
    drop = 2 if mode == "29.97" else 4
    fp10m = base_fps * 600 - drop * 9
    max_frame = (fp10m * 144 - 1) if df else (24 * 3600 * base_fps - 1)
    idx = _int_in(p["frame_index"], 0, max_frame)
    if idx is None:
        return _invalid(tid, "bad_range")
    if not df:
        hh, rem = divmod(idx, 3600 * base_fps)
        mm, rem = divmod(rem, 60 * base_fps)
        ss, ff = divmod(rem, base_fps)
        tc = f"{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"
    else:
        # Independent monotonic binary search over valid drop-frame count + inverse bijection check
        def valid_below(val: int) -> int:
            tmins, rem = divmod(val, 60 * base_fps)
            prev_drops = drop * ((tmins - 1) - (tmins - 1) // 10) if tmins > 0 else 0
            cur_drops = min(rem, drop) if (tmins % 10 != 0) else 0
            return val - prev_drops - cur_drops

        lo, hi = idx, idx + drop * 24 * 54 + drop
        while lo < hi:
            mid = (lo + hi) // 2
            if valid_below(mid) < idx:
                lo = mid + 1
            else:
                hi = mid
        adj = lo
        while True:
            ff = adj % base_fps
            ts = adj // base_fps
            ss = ts % 60
            mm = (ts // 60) % 60
            hh = ts // 3600
            if ss == 0 and (mm % 10 != 0) and ff < drop:
                adj += drop - ff
            else:
                break
        tmins = hh * 60 + mm
        assert adj - drop * (tmins - tmins // 10) == idx
        tc = f"{hh:02d}:{mm:02d}:{ss:02d};{ff:02d}"
    return {
        "task_id": tid,
        "status": "valid",
        "frame_index": idx,
        "fps_mode": mode,
        "drop_frame": df,
        "hours": hh,
        "minutes": mm,
        "seconds": ss,
        "frames": ff,
        "timecode": tc,
    }


def _eval_bwf_sync(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    stems = p["stems"]
    if not isinstance(stems, list) or not (2 <= len(stems) <= 64):
        return _invalid(tid, "bad_value")
    req_k = {"id", "time_reference_samples", "sample_rate_hz"}
    seen: set[str] = set()
    parsed: list[tuple[str, int, int]] = []
    for item in stems:
        if not isinstance(item, dict) or set(item.keys()) != req_k:
            return _invalid(tid, "bad_shape")
        sid = item["id"]
        if not isinstance(sid, str) or not (1 <= len(sid.strip()) <= 32) or sid != sid.strip() or sid in seen:
            return _invalid(tid, "bad_value")
        tr = _int_in(item["time_reference_samples"], 0, 10**11)
        sr = _int_in(item["sample_rate_hz"], 8000, 384000)
        if None in (tr, sr):
            return _invalid(tid, "bad_range")
        seen.add(sid)
        parsed.append((sid, tr, sr))
    ref_id, ref_tr, ref_sr = parsed[0]
    ref_t = Fraction(ref_tr, ref_sr)
    offsets: list[dict[str, Any]] = []
    all_sr = True
    for sid, tr, sr in parsed:
        sr_ok = sr == ref_sr
        if not sr_ok:
            all_sr = False
        dt = Fraction(tr, sr) - ref_t
        d_samp = _rhu_int_scaled(dt * ref_sr, 0)
        d_ms = _rhu(dt * 1000, 3)
        offsets.append({"id": sid, "sample_rate_match": sr_ok, "delta_samples": d_samp, "delta_ms": d_ms})
    return {
        "task_id": tid,
        "status": "valid",
        "reference_stem_id": ref_id,
        "reference_sample_rate_hz": ref_sr,
        "all_sample_rates_match": all_sr,
        "offsets": offsets,
    }


def _eval_vo_wpm(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    wpm = 145
    if "target_wpm" in p and p["target_wpm"] is not None:
        v = _int_in(p["target_wpm"], 60, 260)
        if v is None:
            return _invalid(tid, "bad_range")
        wpm = v
    cues = p["cues"]
    if not isinstance(cues, list) or not (1 <= len(cues) <= 64):
        return _invalid(tid, "bad_value")
    req_k = {"id", "text", "slot_seconds"}
    seen: set[str] = set()
    out_cues: list[dict[str, Any]] = []
    overruns: list[str] = []
    tot_words = 0
    for item in cues:
        if not isinstance(item, dict) or set(item.keys()) != req_k:
            return _invalid(tid, "bad_shape")
        cid = item["id"]
        txt = item["text"]
        slot = _frac(item["slot_seconds"], Fraction(1, 2), Fraction(3600))
        if not isinstance(cid, str) or not (1 <= len(cid.strip()) <= 32) or cid != cid.strip() or cid in seen:
            return _invalid(tid, "bad_value")
        if not isinstance(txt, str) or len(txt) > 5000 or slot is None:
            return _invalid(tid, "bad_range")
        seen.add(cid)
        wc = len(txt.split())
        tot_words += wc
        needed_s = Fraction(wc * 60, wpm)
        eff_wpm = Fraction(wc * 60) / slot
        is_over = needed_s > slot
        if is_over:
            overruns.append(cid)
        out_cues.append({
            "id": cid, "word_count": wc, "needed_seconds": _rhu(needed_s, 2),
            "effective_wpm": _rhu(eff_wpm, 2), "overrun": is_over,
        })
    return {
        "task_id": tid,
        "status": "valid",
        "cue_count": len(out_cues),
        "target_wpm": wpm,
        "total_words": tot_words,
        "overrun_ids": overruns,
        "cues": out_cues,
        "pass_all": len(overruns) == 0,
    }


def _eval_comic_bleed(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    tw = _frac(p["trim_width_in"], Fraction(3), Fraction(20))
    th = _frac(p["trim_height_in"], Fraction(3), Fraction(20))
    bleed = _frac(p["bleed_in"], Fraction(0), Fraction(1))
    min_dpi = _int_in(p["min_dpi"], 300, 1200)
    if None in (tw, th, bleed, min_dpi):
        return _invalid(tid, "bad_range")
    spine = Fraction(0)
    if "spine_in" in p and p["spine_in"] is not None:
        spine = _frac(p["spine_in"], Fraction(0), Fraction(3))
        if spine is None:
            return _invalid(tid, "bad_range")
    pages = p["pages"]
    if not isinstance(pages, list) or not (1 <= len(pages) <= 64):
        return _invalid(tid, "bad_value")
    req_k = {"page_num", "kind", "width_px", "height_px"}
    pnums: list[int] = []
    failed: list[int] = []
    exp_h_in = th + 2 * bleed
    int_w_in = tw + 2 * bleed
    cov_w_in = 2 * tw + spine + 2 * bleed
    for item in pages:
        if not isinstance(item, dict) or set(item.keys()) != req_k:
            return _invalid(tid, "bad_shape")
        pn = _int_in(item["page_num"], 1, 500)
        kd = item["kind"]
        wp = _int_in(item["width_px"], 100, 50000)
        hp = _int_in(item["height_px"], 100, 50000)
        if None in (pn, wp, hp) or not isinstance(kd, str) or kd not in ("interior", "cover"):
            return _invalid(tid, "bad_range")
        pnums.append(pn)
        ew = int_w_in if kd == "interior" else cov_w_in
        if Fraction(wp) / ew < min_dpi or Fraction(hp) / exp_h_in < min_dpi or Fraction(wp, hp) != ew / exp_h_in:
            failed.append(pn)
    seq_ok = pnums == list(range(1, len(pnums) + 1))
    return {
        "task_id": tid,
        "status": "valid",
        "page_count": len(pnums),
        "sequence_ok": seq_ok,
        "failed_page_nums": failed,
        "pass_all": seq_ok and len(failed) == 0,
    }


def _eval_thumb_safezone(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    plat = p["platform"]
    cw = _int_in(p["canvas_w"], 360, 7680)
    ch = _int_in(p["canvas_h"], 360, 7680)
    if not isinstance(plat, str) or plat not in ("youtube", "reels_shorts"):
        return _invalid(tid, "bad_enum")
    if None in (cw, ch):
        return _invalid(tid, "bad_range")
    boxes = p["boxes"]
    if not isinstance(boxes, list) or not (1 <= len(boxes) <= 32):
        return _invalid(tid, "bad_value")
    if plat == "youtube":
        zones = [((cw * 82) // 100, (ch * 86) // 100, cw, ch)]
    else:
        zones = [
            (0, 0, cw, (ch * 14) // 100),
            (0, (ch * 78) // 100, cw, ch),
            ((cw * 82) // 100, (ch * 45) // 100, cw, ch),
        ]
    req_k = {"id", "x", "y", "w", "h"}
    seen: set[str] = set()
    oob: list[str] = []
    hud: list[str] = []
    failed: list[str] = []
    for item in boxes:
        if not isinstance(item, dict) or set(item.keys()) != req_k:
            return _invalid(tid, "bad_shape")
        bid = item["id"]
        x = _int_in(item["x"], -10000, 10000)
        y = _int_in(item["y"], -10000, 10000)
        w = _int_in(item["w"], 1, 10000)
        h = _int_in(item["h"], 1, 10000)
        if not isinstance(bid, str) or not (1 <= len(bid.strip()) <= 32) or bid != bid.strip() or bid in seen:
            return _invalid(tid, "bad_value")
        if None in (x, y, w, h):
            return _invalid(tid, "bad_range")
        seen.add(bid)
        in_b = x >= 0 and y >= 0 and x + w <= cw and y + h <= ch
        hits = any(x < zx1 and x + w > zx0 and y < zy1 and y + h > zy0 for zx0, zy0, zx1, zy1 in zones)
        if not in_b:
            oob.append(bid)
        if hits:
            hud.append(bid)
        if (not in_b) or hits:
            failed.append(bid)
    return {
        "task_id": tid,
        "status": "valid",
        "platform": plat,
        "box_count": len(boxes),
        "out_of_bounds_ids": oob,
        "hud_collision_ids": hud,
        "failed_ids": failed,
        "pass_all": len(failed) == 0,
    }


def _eval_heatset_boss(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    sz = p["thread_size"]
    ht = p["hole_type"]
    ilen = _frac(p["insert_length_mm"], Fraction(2), Fraction(20))
    wall = _frac(p["min_wall_mm"], Fraction(4, 5), Fraction(10))
    if not isinstance(sz, str) or sz not in HEATSET_TABLE:
        return _invalid(tid, "bad_enum")
    if not isinstance(ht, str) or ht not in ("tapered", "straight"):
        return _invalid(tid, "bad_enum")
    if None in (ilen, wall):
        return _invalid(tid, "bad_range")
    spec = HEATSET_TABLE[sz]
    top_d = spec["straight"] if ht == "straight" else spec["tapered_top"]
    bot_d = spec["straight"] if ht == "straight" else spec["tapered_bottom"]
    return {
        "task_id": tid,
        "status": "valid",
        "thread_size": sz,
        "hole_type": ht,
        "pilot_top_mm": _rhu(top_d, 2),
        "pilot_bottom_mm": _rhu(bot_d, 2),
        "min_hole_depth_mm": _ceil_q(ilen + 1, 2),
        "min_boss_od_mm": _ceil_q(top_d + 2 * wall, 2),
    }


def _eval_soap_lye(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ltype = p["lye_type"]
    sf = _frac(p["superfat_pct"], Fraction(0), Fraction(20))
    water = _frac(p["water_g"], Fraction(1), Fraction(100000))
    oils = p["oils"]
    if not isinstance(ltype, str) or ltype not in ("NaOH", "KOH"):
        return _invalid(tid, "bad_enum")
    if None in (sf, water) or not isinstance(oils, list) or not (1 <= len(oils) <= 20):
        return _invalid(tid, "bad_range")
    idx = 0 if ltype == "NaOH" else 1
    tot_oils = Fraction(0)
    raw_lye = Fraction(0)
    for item in oils:
        if not isinstance(item, dict) or set(item.keys()) != {"name", "weight_g"}:
            return _invalid(tid, "bad_shape")
        nm = item["name"]
        wg = _frac(item["weight_g"], Fraction(1), Fraction(100000))
        if not isinstance(nm, str) or nm not in SAP_TABLE or wg is None:
            return _invalid(tid, "bad_range")
        tot_oils += wg
        raw_lye += wg * SAP_TABLE[nm][idx]
    lye_g = raw_lye * (100 - sf) / 100
    lye_sol = lye_g + water
    conc = (lye_g * 100) / lye_sol
    conc_ok = Fraction(25) <= conc <= Fraction(40)
    return {
        "task_id": tid,
        "status": "valid",
        "lye_type": ltype,
        "total_oils_g": _rhu(tot_oils, 2),
        "lye_g": _rhu(lye_g, 2),
        "water_g": _rhu(water, 2),
        "lye_concentration_pct": _rhu(conc, 2),
        "lye_conc_ok": conc_ok,
        "total_batch_g": _rhu(tot_oils + lye_g + water, 2),
    }


EVALUATORS = {
    "ops-media-book-spine-cover-calc": _eval_book_spine,
    "ops-media-print-cmyk-ink-cover": _eval_cmyk_tac,
    "ops-media-dropframe-timecode-conv": _eval_smpte_tc,
    "ops-media-audio-stems-sync-offset": _eval_bwf_sync,
    "ops-media-voiceover-script-wpm": _eval_vo_wpm,
    "ops-media-comic-page-bleed-check": _eval_comic_bleed,
    "ops-media-thumbnail-safezone-qa": _eval_thumb_safezone,
    "ops-maker-heatset-insert-boss": _eval_heatset_boss,
    "ops-maker-soap-lye-saponify": _eval_soap_lye,
}


def recompute(case_input: str) -> tuple[str | None, dict[str, Any] | None]:
    try:
        doc = _loads(case_input.strip())
    except ValueError:
        return None, None
    if not isinstance(doc, dict) or len(doc) != 1:
        return None, None
    key = next(iter(doc))
    tid = KEY_TO_TASK.get(key)
    if tid is None:
        return None, None
    payload = doc[key]
    pre = _check_missing(tid, payload)
    if pre is not None:
        return tid, pre
    return tid, EVALUATORS[tid](tid, payload)


def check_runtime(case_input: str, output: str) -> list[str]:
    try:
        actual = _loads(output.strip())
    except ValueError:
        return ["FIX: output must be a single valid JSON object."]
    if not isinstance(actual, dict):
        return ["FIX: output must be a JSON object."]
    tid = actual.get("task_id")
    if not isinstance(tid, str) or tid not in EVALUATORS:
        return ["FIX: choose one exact task_id from the routing table."]
    if not isinstance(case_input, str):
        return ["FIX: input artifact must be a JSON string."]
    etid, comp = recompute(case_input)
    if etid is None or comp is None:
        return ["FIX: input JSON could not be routed."]
    if tid != etid:
        return ["FIX: task_id does not match the input top-level key; re-check the routing table."]
    if not _strict_eq(actual, comp):
        return ["FIX: copy the raw input JSON verbatim between BEGIN_DOC and END_DOC without modifying any key or value."]
    return []


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    issues = check_runtime(case.get("input", ""), output)
    if issues:
        return issues
    expected = case.get("expected")
    if not isinstance(expected, dict):
        return ["FAIL: expected payload missing or invalid."]
    try:
        actual = _loads(output.strip())
    except ValueError:
        return ["FAIL: output is not valid JSON."]
    if not _strict_eq(actual, expected):
        return ["FAIL: output disagrees with expected result."]
    return []


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    parser.add_argument("--mode", choices=("runtime", "grade"))
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    if not phase:
        sys.stdout.write("FIX: specify runtime or grade phase.\n")
        return 1
    case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    output = Path(args.output).read_text(encoding="utf-8")
    issues = check_runtime(case.get("input", ""), output) if phase == "runtime" else check_grade(case, output)
    if issues:
        for ln in issues:
            sys.stdout.write(ln + "\n")
        return 1
    sys.stdout.write("PASS\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
