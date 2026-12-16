#!/usr/bin/env python3
"""Deterministic renderer for ops-media-book-spine-cover-calc (10 media/maker QA standards)."""
from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP, localcontext
import json
import math
from pathlib import Path
import sys
from typing import Any

ROUTE_MAP = {
    "ops-media-book-spine-cover-calc": "book_spine",
    "ops-media-print-cmyk-ink-cover": "cmyk_tac",
    "ops-media-dropframe-timecode-conv": "smpte_tc",
    "ops-media-audio-stems-sync-offset": "bwf_sync",
    "ops-media-voiceover-script-wpm": "vo_wpm",
    "ops-media-comic-page-bleed-check": "comic_bleed",
    "ops-media-thumbnail-safezone-qa": "thumb_safezone",
    "ops-maker-heatset-insert-boss": "heatset_boss",
    "ops-maker-soap-lye-saponify": "soap_lye",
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

HEATSET_TABLE: dict[str, dict[str, Any]] = {
    "M2": {"straight": Decimal("3.2"), "tapered_bottom": Decimal("3.0"), "tapered_top": Decimal("3.4")},
    "M2.5": {"straight": Decimal("4.0"), "tapered_bottom": Decimal("3.8"), "tapered_top": Decimal("4.2")},
    "M3": {"straight": Decimal("4.0"), "tapered_bottom": Decimal("3.8"), "tapered_top": Decimal("4.2")},
    "M4": {"straight": Decimal("5.6"), "tapered_bottom": Decimal("5.4"), "tapered_top": Decimal("5.8")},
    "M5": {"straight": Decimal("6.4"), "tapered_bottom": Decimal("6.2"), "tapered_top": Decimal("6.6")},
    "M6": {"straight": Decimal("8.0"), "tapered_bottom": Decimal("7.8"), "tapered_top": Decimal("8.2")},
}
SAP_TABLE: dict[str, tuple[Decimal, Decimal]] = {
    "olive": (Decimal("0.135"), Decimal("0.189")),
    "coconut": (Decimal("0.183"), Decimal("0.257")),
    "palm": (Decimal("0.142"), Decimal("0.199")),
    "shea_butter": (Decimal("0.128"), Decimal("0.180")),
    "castor": (Decimal("0.128"), Decimal("0.180")),
    "avocado": (Decimal("0.134"), Decimal("0.188")),
    "sweet_almond": (Decimal("0.137"), Decimal("0.192")),
    "cocoa_butter": (Decimal("0.137"), Decimal("0.192")),
    "sunflower": (Decimal("0.135"), Decimal("0.189")),
    "lard": (Decimal("0.141"), Decimal("0.198")),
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


def _dec(val: Any, lo: Decimal, hi: Decimal) -> Decimal | None:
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
        d = Decimal(s)
    except InvalidOperation:
        return None
    if not d.is_finite() or d < lo or d > hi:
        return None
    if d != 0 and abs(d) < Decimal("1e-9"):
        return None
    return d


def _int_in(val: Any, lo: int, hi: int) -> int | None:
    if type(val) is not int:
        return None
    return val if lo <= val <= hi else None


def _q(val: Decimal, places: int) -> float:
    q = Decimal(10) ** (-places)
    out = float(val.quantize(q, rounding=ROUND_HALF_UP))
    return 0.0 if out == 0.0 else out


def _q_ceil(val: Decimal, places: int) -> float:
    q = Decimal(10) ** (-places)
    out = float(val.quantize(q, rounding=ROUND_CEILING))
    return 0.0 if out == 0.0 else out


def _round_int(val: Decimal) -> int:
    return int(val.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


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


def _book_spine(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    tw = _dec(p["trim_width_in"], Decimal("3"), Decimal("20"))
    th = _dec(p["trim_height_in"], Decimal("3"), Decimal("20"))
    pages = _int_in(p["page_count"], 2, 2000)
    if None in (tw, th, pages) or pages % 2 != 0:
        return _invalid(tid, "bad_range")
    bleed = Decimal("0.125")
    if "bleed_in" in p and p["bleed_in"] is not None:
        bleed = _dec(p["bleed_in"], Decimal("0"), Decimal("0.5"))
        if bleed is None:
            return _invalid(tid, "bad_range")
    has_cal = "caliper_in" in p and p["caliper_in"] is not None
    has_ppi = "ppi" in p and p["ppi"] is not None
    if has_cal and has_ppi:
        return _invalid(tid, "bad_value")
    sheets = Decimal(pages // 2)
    with localcontext() as ctx:
        ctx.prec = 60
        if has_cal:
            cal = _dec(p["caliper_in"], Decimal("0.001"), Decimal("0.05"))
            if cal is None:
                return _invalid(tid, "bad_range")
            spine_in = sheets * cal
            wrap_w_in = Decimal(2) * tw + spine_in + Decimal(2) * bleed
            wrap_h_in = th + Decimal(2) * bleed
            return {
                "task_id": tid,
                "status": "valid",
                "sheets": pages // 2,
                "spine_width_in": _q(spine_in, 4),
                "spine_width_pt": _q(spine_in * Decimal(72), 2),
                "wrap_width_in": _q(wrap_w_in, 4),
                "wrap_height_in": _q(wrap_h_in, 4),
                "wrap_width_pt": _q(wrap_w_in * Decimal(72), 2),
                "wrap_height_pt": _q(wrap_h_in * Decimal(72), 2),
            }
        ppi = _dec(p["ppi"], Decimal("100"), Decimal("1000"))
        if ppi is None:
            return _invalid(tid, "bad_range")
        base_w = Decimal(2) * tw + Decimal(2) * bleed
        wrap_h_in = th + Decimal(2) * bleed
        page_count = Decimal(pages)
        wrap_w_num = base_w * ppi + page_count
        return {
            "task_id": tid,
            "status": "valid",
            "sheets": pages // 2,
            "spine_width_in": _q(page_count / ppi, 4),
            "spine_width_pt": _q((page_count * Decimal(72)) / ppi, 2),
            "wrap_width_in": _q(wrap_w_num / ppi, 4),
            "wrap_height_in": _q(wrap_h_in, 4),
            "wrap_width_pt": _q((wrap_w_num * Decimal(72)) / ppi, 2),
            "wrap_height_pt": _q(wrap_h_in * Decimal(72), 2),
        }


def _cmyk_tac(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    cap = _int_in(p["tac_cap_pct"], 280, 320)
    if cap not in (280, 300, 320):
        return _invalid(tid, "bad_enum")
    samples = p["samples"]
    if not isinstance(samples, list) or not (1 <= len(samples) <= 64):
        return _invalid(tid, "bad_value")
    req_k = {"page", "x_mm", "y_mm", "c", "m", "y", "k"}
    overruns: list[dict[str, Any]] = []
    pages_bad: set[int] = set()
    max_tac = Decimal(0)
    with localcontext() as ctx:
        ctx.prec = 60
        for item in samples:
            if not isinstance(item, dict) or set(item.keys()) != req_k:
                return _invalid(tid, "bad_shape")
            pg = _int_in(item["page"], 1, 10000)
            xm = _dec(item["x_mm"], Decimal("0"), Decimal("2000"))
            ym = _dec(item["y_mm"], Decimal("0"), Decimal("2000"))
            c = _dec(item["c"], Decimal("0"), Decimal("100"))
            m = _dec(item["m"], Decimal("0"), Decimal("100"))
            y = _dec(item["y"], Decimal("0"), Decimal("100"))
            k = _dec(item["k"], Decimal("0"), Decimal("100"))
            if None in (pg, xm, ym, c, m, y, k):
                return _invalid(tid, "bad_range")
            tac = c + m + y + k
            if tac > max_tac:
                max_tac = tac
            if tac > Decimal(cap):
                pages_bad.add(pg)
                overruns.append({
                    "page": pg,
                    "x_mm": _q(xm, 2),
                    "y_mm": _q(ym, 2),
                    "tac_pct": _q(tac, 2),
                })
        return {
            "task_id": tid,
            "status": "valid",
            "tac_cap_pct": cap,
            "sample_count": len(samples),
            "max_tac_pct": _q(max_tac, 2),
            "overrun_pages": sorted(pages_bad),
            "overruns": overruns,
            "pass_all": len(overruns) == 0,
        }


def _smpte_tc(tid: str, p: dict[str, Any]) -> dict[str, Any]:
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
        ff = idx % base_fps
        tot_s = idx // base_fps
        ss = tot_s % 60
        mm = (tot_s // 60) % 60
        hh = tot_s // 3600
        tc = f"{hh:02d}:{mm:02d}:{ss:02d}:{ff:02d}"
    else:
        fpm = base_fps * 60 - drop
        d, m = divmod(idx, fp10m)
        extra = drop * 9 * d + (drop * ((m - drop) // fpm) if m >= drop else 0)
        adj = idx + extra
        ff = adj % base_fps
        tot_s = adj // base_fps
        ss = tot_s % 60
        mm = (tot_s // 60) % 60
        hh = tot_s // 3600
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


def _bwf_sync(tid: str, p: dict[str, Any]) -> dict[str, Any]:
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
    offsets: list[dict[str, Any]] = []
    all_sr_match = True
    with localcontext() as ctx:
        ctx.prec = 60
        for sid, tr, sr in parsed:
            sr_ok = sr == ref_sr
            if not sr_ok:
                all_sr_match = False
            if sr_ok:
                d_samp = tr - ref_tr
                d_ms = _q((Decimal(d_samp) * Decimal(1000)) / Decimal(ref_sr), 3)
            else:
                num_samp = Decimal(tr * ref_sr - ref_tr * sr)
                d_samp = _round_int(num_samp / Decimal(sr))
                d_ms = _q((num_samp * Decimal(1000)) / Decimal(sr * ref_sr), 3)
            offsets.append({
                "id": sid,
                "sample_rate_match": sr_ok,
                "delta_samples": d_samp,
                "delta_ms": d_ms,
            })
        return {
            "task_id": tid,
            "status": "valid",
            "reference_stem_id": ref_id,
            "reference_sample_rate_hz": ref_sr,
            "all_sample_rates_match": all_sr_match,
            "offsets": offsets,
        }


def _vo_wpm(tid: str, p: dict[str, Any]) -> dict[str, Any]:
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
    with localcontext() as ctx:
        ctx.prec = 60
        for item in cues:
            if not isinstance(item, dict) or set(item.keys()) != req_k:
                return _invalid(tid, "bad_shape")
            cid = item["id"]
            txt = item["text"]
            slot = _dec(item["slot_seconds"], Decimal("0.5"), Decimal("3600"))
            if not isinstance(cid, str) or not (1 <= len(cid.strip()) <= 32) or cid != cid.strip() or cid in seen:
                return _invalid(tid, "bad_value")
            if not isinstance(txt, str) or len(txt) > 5000 or slot is None:
                return _invalid(tid, "bad_range")
            seen.add(cid)
            wc = len(txt.split())
            tot_words += wc
            needed_s = (Decimal(wc) * Decimal(60)) / Decimal(wpm)
            eff_wpm = (Decimal(wc) * Decimal(60)) / slot
            is_over = Decimal(wc * 60) > Decimal(wpm) * slot
            if is_over:
                overruns.append(cid)
            out_cues.append({
                "id": cid,
                "word_count": wc,
                "needed_seconds": _q(needed_s, 2),
                "effective_wpm": _q(eff_wpm, 2),
                "overrun": is_over,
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


def _comic_bleed(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    tw = _dec(p["trim_width_in"], Decimal("3"), Decimal("20"))
    th = _dec(p["trim_height_in"], Decimal("3"), Decimal("20"))
    bleed = _dec(p["bleed_in"], Decimal("0"), Decimal("1"))
    min_dpi = _int_in(p["min_dpi"], 300, 1200)
    if None in (tw, th, bleed, min_dpi):
        return _invalid(tid, "bad_range")
    spine = Decimal("0")
    if "spine_in" in p and p["spine_in"] is not None:
        spine = _dec(p["spine_in"], Decimal("0"), Decimal("3"))
        if spine is None:
            return _invalid(tid, "bad_range")
    pages = p["pages"]
    if not isinstance(pages, list) or not (1 <= len(pages) <= 64):
        return _invalid(tid, "bad_value")
    req_k = {"page_num", "kind", "width_px", "height_px"}
    pnums: list[int] = []
    failed_pages: list[int] = []
    with localcontext() as ctx:
        ctx.prec = 60
        exp_h_in = th + Decimal(2) * bleed
        int_w_in = tw + Decimal(2) * bleed
        cov_w_in = Decimal(2) * tw + spine + Decimal(2) * bleed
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
            dpi_ok = Decimal(wp) >= Decimal(min_dpi) * ew and Decimal(hp) >= Decimal(min_dpi) * exp_h_in
            aspect_ok = Decimal(wp) * exp_h_in == Decimal(hp) * ew
            if not (dpi_ok and aspect_ok):
                failed_pages.append(pn)
        seq_ok = pnums == list(range(1, len(pnums) + 1))
        return {
            "task_id": tid,
            "status": "valid",
            "page_count": len(pnums),
            "sequence_ok": seq_ok,
            "failed_page_nums": failed_pages,
            "pass_all": seq_ok and len(failed_pages) == 0,
        }


def _thumb_safezone(tid: str, p: dict[str, Any]) -> dict[str, Any]:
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
        hits_hud = any(x < zx1 and x + w > zx0 and y < zy1 and y + h > zy0 for zx0, zy0, zx1, zy1 in zones)
        if not in_b:
            oob.append(bid)
        if hits_hud:
            hud.append(bid)
        if (not in_b) or hits_hud:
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


def _heatset_boss(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    sz = p["thread_size"]
    ht = p["hole_type"]
    ilen = _dec(p["insert_length_mm"], Decimal("2"), Decimal("20"))
    wall = _dec(p["min_wall_mm"], Decimal("0.8"), Decimal("10"))
    if not isinstance(sz, str) or sz not in HEATSET_TABLE:
        return _invalid(tid, "bad_enum")
    if not isinstance(ht, str) or ht not in ("tapered", "straight"):
        return _invalid(tid, "bad_enum")
    if None in (ilen, wall):
        return _invalid(tid, "bad_range")
    spec = HEATSET_TABLE[sz]
    with localcontext() as ctx:
        ctx.prec = 60
        min_depth = ilen + Decimal("1")
        if ht == "straight":
            top_d = bot_d = spec["straight"]
        else:
            top_d = spec["tapered_top"]
            bot_d = spec["tapered_bottom"]
        boss_od = top_d + Decimal(2) * wall
        return {
            "task_id": tid,
            "status": "valid",
            "thread_size": sz,
            "hole_type": ht,
            "pilot_top_mm": _q(top_d, 2),
            "pilot_bottom_mm": _q(bot_d, 2),
            "min_hole_depth_mm": _q_ceil(min_depth, 2),
            "min_boss_od_mm": _q_ceil(boss_od, 2),
        }


def _soap_lye(tid: str, p: dict[str, Any]) -> dict[str, Any]:
    ltype = p["lye_type"]
    sf = _dec(p["superfat_pct"], Decimal("0"), Decimal("20"))
    water = _dec(p["water_g"], Decimal("1"), Decimal("100000"))
    oils = p["oils"]
    if not isinstance(ltype, str) or ltype not in ("NaOH", "KOH"):
        return _invalid(tid, "bad_enum")
    if None in (sf, water) or not isinstance(oils, list) or not (1 <= len(oils) <= 20):
        return _invalid(tid, "bad_range")
    idx = 0 if ltype == "NaOH" else 1
    tot_oils = Decimal(0)
    raw_lye = Decimal(0)
    with localcontext() as ctx:
        ctx.prec = 60
        for item in oils:
            if not isinstance(item, dict) or set(item.keys()) != {"name", "weight_g"}:
                return _invalid(tid, "bad_shape")
            nm = item["name"]
            wg = _dec(item["weight_g"], Decimal("1"), Decimal("100000"))
            if not isinstance(nm, str) or nm not in SAP_TABLE or wg is None:
                return _invalid(tid, "bad_range")
            tot_oils += wg
            raw_lye += wg * SAP_TABLE[nm][idx]
        lye_g = (raw_lye * (Decimal(100) - sf)) / Decimal(100)
        lye_sol = lye_g + water
        conc = (lye_g * Decimal(100)) / lye_sol
        conc_ok = (lye_g * Decimal(4) >= lye_sol) and (lye_g * Decimal(5) <= lye_sol * Decimal(2))
        tot_batch = tot_oils + lye_g + water
        return {
            "task_id": tid,
            "status": "valid",
            "lye_type": ltype,
            "total_oils_g": _q(tot_oils, 2),
            "lye_g": _q(lye_g, 2),
            "water_g": _q(water, 2),
            "lye_concentration_pct": _q(conc, 2),
            "lye_conc_ok": conc_ok,
            "total_batch_g": _q(tot_batch, 2),
        }


HANDLERS = {
    "ops-media-book-spine-cover-calc": _book_spine,
    "ops-media-print-cmyk-ink-cover": _cmyk_tac,
    "ops-media-dropframe-timecode-conv": _smpte_tc,
    "ops-media-audio-stems-sync-offset": _bwf_sync,
    "ops-media-voiceover-script-wpm": _vo_wpm,
    "ops-media-comic-page-bleed-check": _comic_bleed,
    "ops-media-thumbnail-safezone-qa": _thumb_safezone,
    "ops-maker-heatset-insert-boss": _heatset_boss,
    "ops-maker-soap-lye-saponify": _soap_lye,
}


def parse_envelope(text: str) -> tuple[str, dict[str, Any]]:
    raw = _loads(text.strip())
    if not isinstance(raw, dict) or set(raw.keys()) != {"input", "task_id"}:
        raise ValueError("INVALID_ENVELOPE")
    tid = raw["task_id"]
    if not isinstance(tid, str) or tid not in ROUTE_MAP:
        raise ValueError("UNKNOWN_TASK")
    doc = raw["input"]
    if not isinstance(doc, dict) or len(doc) != 1:
        raise ValueError("INVALID_JSON_WRAPPER")
    key = ROUTE_MAP[tid]
    if key not in doc:
        raise ValueError("ROUTE_MISMATCH")
    return tid, doc


def render(text: str) -> str:
    tid, doc = parse_envelope(text)
    payload = doc[ROUTE_MAP[tid]]
    pre = _check_missing(tid, payload)
    if pre is not None:
        return json.dumps(pre, sort_keys=True, separators=(",", ":"))
    res = HANDLERS[tid](tid, payload)
    return json.dumps(res, sort_keys=True, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic renderer for ops-media-book-spine-cover-calc")
    ap.add_argument("--input", dest="input_path", default=None, help="Path to envelope input file")
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        out = render(raw)
    except Exception as exc:
        sys.stdout.write(f"FIX: RENDER_ERROR: {exc}\n")
        return 1
    sys.stdout.write(out + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
