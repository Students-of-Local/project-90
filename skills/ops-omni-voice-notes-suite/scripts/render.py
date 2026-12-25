#!/usr/bin/env python3
"""Deterministic renderer for ops-omni-voice-notes-suite."""
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path
from typing import Any


def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(f"const:{tok}")


def _loads(raw: str) -> Any:
    return json.loads(raw, object_pairs_hook=_no_dups, parse_constant=_no_const)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_num_str(text: str) -> bool:
    return bool(text) and all("0" <= ch <= "9" for ch in text)


def _is_iso_date(text: str) -> bool:
    if not isinstance(text, str) or len(text) != 10:
        return False
    if text[4] != "-" or text[7] != "-":
        return False
    y, m, d = text[0:4], text[5:7], text[8:10]
    if not (_is_num_str(y) and _is_num_str(m) and _is_num_str(d)):
        return False
    yi, mi, di = int(y), int(m), int(d)
    if yi < 1900 or yi > 2100 or mi < 1 or mi > 12 or di < 1 or di > 31:
        return False
    if mi in (4, 6, 9, 11) and di > 30:
        return False
    if mi == 2:
        leap = (yi % 4 == 0 and yi % 100 != 0) or (yi % 400 == 0)
        if di > (29 if leap else 28):
            return False
    return True


def _date_ord(text: str) -> int:
    y = int(text[0:4])
    m = int(text[5:7])
    d = int(text[8:10])
    # days from 0000-03-01 proleptic-ish for difference
    if m <= 2:
        y -= 1
        m += 12
    return 365 * y + y // 4 - y // 100 + y // 400 + (153 * (m - 3) + 2) // 5 + d


def _is_ym(text: str) -> bool:
    if not isinstance(text, str) or len(text) != 7 or text[4] != "-":
        return False
    y, m = text[0:4], text[5:7]
    if not (_is_num_str(y) and _is_num_str(m)):
        return False
    mi = int(m)
    return 1900 <= int(y) <= 2100 and 1 <= mi <= 12


def _ym_index(text: str) -> int:
    return int(text[0:4]) * 12 + int(text[5:7])


def _is_hhmm(text: str) -> bool:
    if not isinstance(text, str) or len(text) != 5 or text[2] != ":":
        return False
    hh, mm = text[0:2], text[3:5]
    if not (_is_num_str(hh) and _is_num_str(mm)):
        return False
    return 0 <= int(hh) <= 23 and 0 <= int(mm) <= 59


def _hhmm_to_sec(text: str) -> int:
    return int(text[0:2]) * 3600 + int(text[3:5]) * 60


def _mmss_to_sec(text: str) -> int:
    if not isinstance(text, str) or len(text) != 5 or text[2] != ":":
        return None  # type: ignore[return-value]
    mm, ss = text[0:2], text[3:5]
    if not (_is_num_str(mm) and _is_num_str(ss)):
        return None  # type: ignore[return-value]
    mi, si = int(mm), int(ss)
    if mi < 0 or mi > 99 or si < 0 or si > 59:
        return None  # type: ignore[return-value]
    return mi * 60 + si


def _is_mmss(text: str) -> bool:
    return _mmss_to_sec(text) is not None


def _money_str_to_cents(text: str) -> int | None:
    if not isinstance(text, str) or not text:
        return None
    if "." not in text:
        if not _is_num_str(text):
            return None
        return int(text) * 100
    parts = text.split(".")
    if len(parts) != 2:
        return None
    whole, frac = parts
    if not _is_num_str(whole) or len(frac) != 2 or not _is_num_str(frac):
        return None
    return int(whole) * 100 + int(frac)


def _cents_to_money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    a = abs(cents)
    return f"{sign}{a // 100}.{a % 100:02d}"


def _split_pipe(text: str) -> list[str]:
    if text == "":
        return []
    return text.split("|")


def _err(task_id: str, code: str) -> dict[str, Any]:
    return {"task_id": task_id, "status": "invalid", "error": code}


def _need(task_id: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": task_id, "status": "needs_more_data", "missing": sorted(missing)}


def _ensure_dict(task_id: str, fields: Any, required: list[str]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if not isinstance(fields, dict):
        return None, _err(task_id, "bad_shape")
    missing = [k for k in required if k not in fields]
    if missing:
        return None, _need(task_id, missing)
    return fields, None


def _clean_str(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    s = value.strip()
    if not s:
        return None
    return s


def wf_isbn_audit(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["isbn13", "bisac_code", "title"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    isbn13 = fields["isbn13"]
    bisac = fields["bisac_code"]
    title = fields["title"]
    if not isinstance(isbn13, str) or not isinstance(bisac, str) or not isinstance(title, str):
        return _err(task_id, "bad_input")
    if not title.strip():
        return _err(task_id, "bad_input")
    digits = []
    for ch in isbn13:
        if ch in ("-", " "):
            continue
        if "0" <= ch <= "9":
            digits.append(ch)
        else:
            return _err(task_id, "bad_input")
    norm = "".join(digits)
    checksum_ok = False
    if len(norm) == 13:
        total = 0
        for i, ch in enumerate(norm):
            d = ord(ch) - 48
            weight = 1 if (i % 2 == 0) else 3
            total += d * weight
        checksum_ok = (total % 10 == 0)
    bisac_ok = False
    if len(bisac) == 9:
        letters = bisac[0:3]
        nums = bisac[3:9]
        if letters == letters.upper() and letters.isalpha() and _is_num_str(nums):
            bisac_ok = True
    audit_ok = (len(norm) == 13 and checksum_ok and bisac_ok)
    return {
        "task_id": task_id,
        "status": "valid",
        "normalized_isbn13": norm,
        "checksum_ok": checksum_ok,
        "bisac_ok": bisac_ok,
        "audit_ok": audit_ok,
    }


def wf_broll_budget(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["cap_cents", "clips"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    cap = fields["cap_cents"]
    clips = fields["clips"]
    if not _is_int(cap) or cap < 0 or not isinstance(clips, str):
        return _err(task_id, "bad_input")
    parts = _split_pipe(clips)
    if not parts:
        return _err(task_id, "bad_input")
    seen = set()
    total = 0
    ids = []
    for part in parts:
        pieces = part.split(":")
        if len(pieces) != 2:
            return _err(task_id, "bad_input")
        cid, cents_s = pieces
        if not cid or not _is_num_str(cents_s):
            return _err(task_id, "bad_input")
        if cid in seen:
            return _err(task_id, "bad_input")
        seen.add(cid)
        c = int(cents_s)
        if c < 0:
            return _err(task_id, "bad_input")
        total += c
        ids.append(cid)
    ids_sorted = sorted(ids)
    return {
        "task_id": task_id,
        "status": "valid",
        "clip_count": len(ids_sorted),
        "total_cents": total,
        "cap_cents": cap,
        "over_cap": total > cap,
        "remaining_cents": cap - total,
        "clip_ids": ids_sorted,
    }


def wf_social_captions(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["max_words", "words"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    max_words = fields["max_words"]
    words = fields["words"]
    if not _is_int(max_words) or max_words < 1 or max_words > 3 or not isinstance(words, str):
        return _err(task_id, "bad_input")
    parts = _split_pipe(words)
    if not parts:
        return _err(task_id, "bad_input")
    parsed = []
    for part in parts:
        pieces = part.split(":")
        if len(pieces) != 3:
            return _err(task_id, "bad_input")
        token, start_s, end_s = pieces
        if not token or not _is_num_str(start_s) or not _is_num_str(end_s):
            return _err(task_id, "bad_input")
        start_ms = int(start_s)
        end_ms = int(end_s)
        if start_ms < 0 or end_ms < start_ms:
            return _err(task_id, "bad_input")
        parsed.append((token, start_ms, end_ms))
    # ensure chronological non-decreasing starts
    for i in range(1, len(parsed)):
        if parsed[i][1] < parsed[i - 1][1]:
            return _err(task_id, "bad_input")
    cues = []
    idx = 1
    i = 0
    while i < len(parsed):
        chunk = parsed[i:i + max_words]
        text = " ".join(t for t, _, _ in chunk)
        start_ms = chunk[0][1]
        end_ms = chunk[-1][2]
        cues.append({"index": idx, "start_ms": start_ms, "end_ms": end_ms, "text": text})
        idx += 1
        i += max_words
    return {
        "task_id": task_id,
        "status": "valid",
        "cue_count": len(cues),
        "cues": cues,
    }


def wf_music_cue_split(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["cue_id", "writers", "publishers"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    cue_id = fields["cue_id"]
    writers = fields["writers"]
    publishers = fields["publishers"]
    if not isinstance(cue_id, str) or not cue_id.strip() or not isinstance(writers, str) or not isinstance(publishers, str):
        return _err(task_id, "bad_input")
    def parse_roles(text: str, label: str) -> list[dict[str, Any]]:
        items = _split_pipe(text)
        if not items:
            raise ValueError("bad_input")
        out = []
        seen = set()
        for it in items:
            parts = it.split(":")
            if len(parts) != 2:
                raise ValueError("bad_input")
            name, pct_s = parts
            if not name or not _is_num_str(pct_s):
                raise ValueError("bad_input")
            if name in seen:
                raise ValueError("bad_input")
            seen.add(name)
            pct = int(pct_s)
            if pct < 0 or pct > 100:
                raise ValueError("bad_input")
            out.append({"name": name, "share_pct": pct})
        out.sort(key=lambda x: x["name"])
        return out

    try:
        w_rows = parse_roles(writers, "writer")
        p_rows = parse_roles(publishers, "publisher")
    except ValueError:
        return _err(task_id, "bad_input")
    writer_total = sum(r["share_pct"] for r in w_rows)
    publisher_total = sum(r["share_pct"] for r in p_rows)
    tie_ok = (writer_total == 100 and publisher_total == 100)
    return {
        "task_id": task_id,
        "status": "valid",
        "cue_id": cue_id.strip(),
        "writer_total_pct": writer_total,
        "publisher_total_pct": publisher_total,
        "writers": w_rows,
        "publishers": p_rows,
        "split_tie_ok": tie_ok,
    }


def wf_magazine_bleed(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["trim_w_mm", "trim_h_mm", "bleed_mm", "ads"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    tw = fields["trim_w_mm"]
    th = fields["trim_h_mm"]
    bleed = fields["bleed_mm"]
    ads = fields["ads"]
    if not all(_is_int(v) and v > 0 for v in (tw, th, bleed)) or not isinstance(ads, str):
        return _err(task_id, "bad_input")
    parts = _split_pipe(ads)
    if not parts:
        return _err(task_id, "bad_input")
    required_w = tw + 2 * bleed
    required_h = th + 2 * bleed
    results = []
    seen = set()
    pass_count = 0
    for part in parts:
        pieces = part.split(":")
        if len(pieces) != 3:
            return _err(task_id, "bad_input")
        ad_id, w_s, h_s = pieces
        if not ad_id or not _is_num_str(w_s) or not _is_num_str(h_s):
            return _err(task_id, "bad_input")
        if ad_id in seen:
            return _err(task_id, "bad_input")
        seen.add(ad_id)
        w_mm = int(w_s)
        h_mm = int(h_s)
        if w_mm <= 0 or h_mm <= 0:
            return _err(task_id, "bad_input")
        ok = (w_mm >= required_w and h_mm >= required_h)
        if ok:
            pass_count += 1
        results.append({"ad_id": ad_id, "w_mm": w_mm, "h_mm": h_mm, "bleed_ok": ok})
    results.sort(key=lambda x: x["ad_id"])
    return {
        "task_id": task_id,
        "status": "valid",
        "required_w_mm": required_w,
        "required_h_mm": required_h,
        "ad_count": len(results),
        "pass_count": pass_count,
        "fail_count": len(results) - pass_count,
        "ads": results,
    }


def wf_audio_fade_plan(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["fade_ms", "segments"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    fade_ms = fields["fade_ms"]
    segments = fields["segments"]
    if not _is_int(fade_ms) or fade_ms < 0 or fade_ms > 60000 or not isinstance(segments, str):
        return _err(task_id, "bad_input")
    parts = _split_pipe(segments)
    if not parts:
        return _err(task_id, "bad_input")
    rows = []
    seen = set()
    for part in parts:
        pieces = part.split(":")
        if len(pieces) != 3:
            return _err(task_id, "bad_input")
        seg_id, start_s, end_s = pieces
        if not seg_id or not _is_num_str(start_s) or not _is_num_str(end_s):
            return _err(task_id, "bad_input")
        if seg_id in seen:
            return _err(task_id, "bad_input")
        seen.add(seg_id)
        start_ms = int(start_s)
        end_ms = int(end_s)
        if start_ms < 0 or end_ms <= start_ms:
            return _err(task_id, "bad_input")
        rows.append({"seg_id": seg_id, "start_ms": start_ms, "end_ms": end_ms})
    rows.sort(key=lambda x: (x["start_ms"], x["seg_id"]))
    for i in range(1, len(rows)):
        if rows[i]["start_ms"] < rows[i - 1]["end_ms"]:
            return _err(task_id, "bad_input")
    out = []
    for i, row in enumerate(rows):
        fade_in = fade_ms if i > 0 else 0
        fade_out = fade_ms if i < len(rows) - 1 else 0
        dur = row["end_ms"] - row["start_ms"]
        if fade_in + fade_out > dur:
            return _err(task_id, "bad_input")
        out.append({
            "seg_id": row["seg_id"],
            "start_ms": row["start_ms"],
            "end_ms": row["end_ms"],
            "fade_in_ms": fade_in,
            "fade_out_ms": fade_out,
        })
    return {"task_id": task_id, "status": "valid", "segment_count": len(out), "segments": out}


def wf_battery_rotation(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["as_of", "smoke_alarms", "sensors", "inventory"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    as_of = fields["as_of"]
    smoke = fields["smoke_alarms"]
    sensors = fields["sensors"]
    inventory = fields["inventory"]
    if not _is_iso_date(as_of) or not _is_int(smoke) or not _is_int(sensors) or smoke < 0 or sensors < 0 or not isinstance(inventory, str):
        return _err(task_id, "bad_input")
    required_9v = smoke
    required_aa = sensors * 2
    parts = _split_pipe(inventory)
    if not parts:
        return _err(task_id, "bad_input")
    have = {"9V": 0, "AA": 0}
    expired = {"9V": 0, "AA": 0}
    seen = set()
    for part in parts:
        pieces = part.split(":")
        if len(pieces) != 3:
            return _err(task_id, "bad_input")
        sku, kind, exp = pieces
        if not sku or kind not in ("9V", "AA") or not _is_ym(exp):
            return _err(task_id, "bad_input")
        if sku in seen:
            return _err(task_id, "bad_input")
        seen.add(sku)
        if _ym_index(exp) < _ym_index(as_of[0:7]):
            expired[kind] += 1
        else:
            have[kind] += 1
    reorder_9v = max(0, required_9v - have["9V"])
    reorder_aa = max(0, required_aa - have["AA"])
    return {
        "task_id": task_id,
        "status": "valid",
        "required_9v": required_9v,
        "required_aa": required_aa,
        "usable_9v": have["9V"],
        "usable_aa": have["AA"],
        "expired_9v": expired["9V"],
        "expired_aa": expired["AA"],
        "reorder_9v": reorder_9v,
        "reorder_aa": reorder_aa,
    }


def wf_passport_schengen(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["reference_date", "trips"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    ref = fields["reference_date"]
    trips = fields["trips"]
    if not _is_iso_date(ref) or not isinstance(trips, str):
        return _err(task_id, "bad_input")
    parts = _split_pipe(trips)
    if not parts:
        return _err(task_id, "bad_input")
    ref_ord = _date_ord(ref)
    window_start = ref_ord - 179
    used_days_set: set[int] = set()
    rows = []
    seen = set()
    for part in parts:
        pieces = part.split(":")
        if len(pieces) != 3:
            return _err(task_id, "bad_input")
        tid, entry, exitd = pieces
        if not tid or not _is_iso_date(entry) or not _is_iso_date(exitd):
            return _err(task_id, "bad_input")
        if tid in seen:
            return _err(task_id, "bad_input")
        seen.add(tid)
        e_ord = _date_ord(entry)
        x_ord = _date_ord(exitd)
        if x_ord < e_ord or x_ord > ref_ord:
            return _err(task_id, "bad_input")
        start = max(e_ord, window_start)
        days_in_window = 0
        if x_ord >= window_start:
            days_in_window = x_ord - start + 1
            if days_in_window < 0:
                days_in_window = 0
            used_days_set.update(range(start, x_ord + 1))
        rows.append({"trip_id": tid, "entry": entry, "exit": exitd, "days_in_window": days_in_window})
    used = len(used_days_set)
    rows.sort(key=lambda x: (x["entry"], x["trip_id"]))
    remaining = 90 - used
    return {
        "task_id": task_id,
        "status": "valid",
        "reference_date": ref,
        "used_days": used,
        "remaining_days": remaining,
        "over_limit": used > 90,
        "trips": rows,
    }


def wf_mileage_drift(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["policy_annual_miles", "tolerance_pct", "odometer_start", "odometer_end", "days_elapsed"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    policy = fields["policy_annual_miles"]
    tol = fields["tolerance_pct"]
    ostart = fields["odometer_start"]
    oend = fields["odometer_end"]
    days = fields["days_elapsed"]
    if not all(_is_int(v) for v in (policy, tol, ostart, oend, days)):
        return _err(task_id, "bad_input")
    if policy <= 0 or tol < 0 or tol > 100 or ostart < 0 or oend < ostart or days <= 0 or days > 3660:
        return _err(task_id, "bad_input")
    actual = oend - ostart
    projected = (actual * 365 + (days // 2)) // days  # half-up integer
    lower = (policy * (100 - tol) + 50) // 100
    upper = (policy * (100 + tol) + 50) // 100
    if projected < lower:
        band = "under"
    elif projected > upper:
        band = "over"
    else:
        band = "within"
    return {
        "task_id": task_id,
        "status": "valid",
        "actual_miles": actual,
        "projected_annual_miles": projected,
        "policy_annual_miles": policy,
        "lower_bound": lower,
        "upper_bound": upper,
        "band": band,
        "drift_alert": band != "within",
    }


def wf_library_hold(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["budget_cents", "wishlist"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    budget = fields["budget_cents"]
    wishlist = fields["wishlist"]
    if not _is_int(budget) or budget < 0 or not isinstance(wishlist, str):
        return _err(task_id, "bad_input")
    parts = _split_pipe(wishlist)
    if not parts:
        return _err(task_id, "bad_input")
    rows = []
    seen = set()
    buy_cents = 0
    for part in parts:
        pieces = part.split(":")
        if len(pieces) != 3:
            return _err(task_id, "bad_input")
        bid, avail, price_s = pieces
        if not bid or avail not in ("library", "buy") or not _is_num_str(price_s):
            return _err(task_id, "bad_input")
        if bid in seen:
            return _err(task_id, "bad_input")
        seen.add(bid)
        price = int(price_s)
        if price < 0:
            return _err(task_id, "bad_input")
        action = "hold" if avail == "library" else "buy"
        if action == "buy":
            buy_cents += price
        rows.append({"book_id": bid, "action": action, "price_cents": price})
    rows.sort(key=lambda x: x["book_id"])
    return {
        "task_id": task_id,
        "status": "valid",
        "item_count": len(rows),
        "hold_count": sum(1 for r in rows if r["action"] == "hold"),
        "buy_count": sum(1 for r in rows if r["action"] == "buy"),
        "buy_total_cents": buy_cents,
        "budget_cents": budget,
        "within_budget": buy_cents <= budget,
        "plan": rows,
    }


def wf_garage_maintenance(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["equipment_id", "hours", "oil_interval_hours", "air_filter_interval_hours", "spark_plug_interval_hours"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    eid = fields["equipment_id"]
    hours = fields["hours"]
    oil_i = fields["oil_interval_hours"]
    air_i = fields["air_filter_interval_hours"]
    plug_i = fields["spark_plug_interval_hours"]
    if not isinstance(eid, str) or not eid.strip():
        return _err(task_id, "bad_input")
    if not all(_is_int(v) for v in (hours, oil_i, air_i, plug_i)):
        return _err(task_id, "bad_input")
    if hours < 0 or oil_i <= 0 or air_i <= 0 or plug_i <= 0:
        return _err(task_id, "bad_input")
    oil_due_in = oil_i - (hours % oil_i)
    air_due_in = air_i - (hours % air_i)
    plug_due_in = plug_i - (hours % plug_i)
    if oil_due_in == oil_i and hours != 0:
        oil_due_in = 0
    if air_due_in == air_i and hours != 0:
        air_due_in = 0
    if plug_due_in == plug_i and hours != 0:
        plug_due_in = 0
    # when exactly on interval and >0, due now => 0
    if hours > 0 and hours % oil_i == 0:
        oil_due_in = 0
    if hours > 0 and hours % air_i == 0:
        air_due_in = 0
    if hours > 0 and hours % plug_i == 0:
        plug_due_in = 0
    return {
        "task_id": task_id,
        "status": "valid",
        "equipment_id": eid.strip(),
        "hours": hours,
        "oil_due_in_hours": oil_due_in,
        "air_filter_due_in_hours": air_due_in,
        "spark_plug_due_in_hours": plug_due_in,
        "oil_due_now": oil_due_in == 0,
        "air_filter_due_now": air_due_in == 0,
        "spark_plug_due_now": plug_due_in == 0,
    }


def wf_daycare_fsa(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["annual_limit_cents", "invoices"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    limit = fields["annual_limit_cents"]
    invoices = fields["invoices"]
    if not _is_int(limit) or limit < 0 or not isinstance(invoices, str):
        return _err(task_id, "bad_input")
    parts = _split_pipe(invoices)
    if not parts:
        return _err(task_id, "bad_input")
    seen = set()
    rows = []
    total = 0
    for part in parts:
        pieces = part.split(":")
        if len(pieces) != 3:
            return _err(task_id, "bad_input")
        inv_id, ein, amt_s = pieces
        if not inv_id or not _is_num_str(amt_s):
            return _err(task_id, "bad_input")
        if inv_id in seen:
            return _err(task_id, "bad_input")
        seen.add(inv_id)
        # EIN format NN-NNNNNNN
        ein_ok = False
        if isinstance(ein, str) and len(ein) == 10 and ein[2] == "-" and _is_num_str(ein[0:2]) and _is_num_str(ein[3:10]):
            ein_ok = True
        amt = int(amt_s)
        if amt < 0:
            return _err(task_id, "bad_input")
        total += amt
        rows.append({"invoice_id": inv_id, "ein": ein, "ein_ok": ein_ok, "amount_cents": amt})
    rows.sort(key=lambda x: x["invoice_id"])
    return {
        "task_id": task_id,
        "status": "valid",
        "invoice_count": len(rows),
        "total_cents": total,
        "annual_limit_cents": limit,
        "over_limit": total > limit,
        "remaining_cents": limit - total,
        "all_eins_ok": all(r["ein_ok"] for r in rows),
        "invoices": rows,
    }


def wf_meeting_chapters(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["duration_sec", "markers"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    duration = fields["duration_sec"]
    markers = fields["markers"]
    if not _is_int(duration) or duration <= 0 or duration > 86400 or not isinstance(markers, str):
        return _err(task_id, "bad_input")
    parts = _split_pipe(markers)
    if not parts:
        return _err(task_id, "bad_input")
    rows = []
    seen_titles = set()
    for part in parts:
        pieces = part.split(":")
        if len(pieces) < 3:
            return _err(task_id, "bad_input")
        ts = pieces[0] + ":" + pieces[1]
        title = ":".join(pieces[2:])
        if not _is_mmss(ts) or not title:
            return _err(task_id, "bad_input")
        sec = _mmss_to_sec(ts)
        if sec < 0 or sec > duration:
            return _err(task_id, "bad_input")
        key = title.lower()
        if key in seen_titles:
            return _err(task_id, "bad_input")
        seen_titles.add(key)
        rows.append({"start_sec": sec, "timestamp": ts, "title": title})
    rows.sort(key=lambda x: (x["start_sec"], x["title"].lower()))
    if not rows or rows[0]["start_sec"] != 0:
        return _err(task_id, "bad_input")
    for i in range(1, len(rows)):
        if rows[i]["start_sec"] == rows[i - 1]["start_sec"]:
            return _err(task_id, "bad_input")
    chapters = [{"timestamp": r["timestamp"], "title": r["title"]} for r in rows]
    return {
        "task_id": task_id,
        "status": "valid",
        "chapter_count": len(chapters),
        "chapters": chapters,
    }


def wf_voicememo_obsidian(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["note_date", "allowlist", "memo"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    note_date = fields["note_date"]
    allowlist = fields["allowlist"]
    memo = fields["memo"]
    if not _is_iso_date(note_date) or not isinstance(allowlist, str) or not isinstance(memo, str):
        return _err(task_id, "bad_input")
    allowed = []
    seen = set()
    for t in _split_pipe(allowlist):
        if not t:
            return _err(task_id, "bad_input")
        tl = t.lower()
        if tl in seen:
            return _err(task_id, "bad_input")
        seen.add(tl)
        allowed.append(tl)
    if not allowed:
        return _err(task_id, "bad_input")
    # tasks are segments separated by ';'
    segments = [s.strip() for s in memo.split(";")]
    tasks = []
    for seg in segments:
        if not seg:
            continue
        # find tags like #word
        words = seg.replace(",", " ").replace(".", " ").split()
        tags = []
        for w in words:
            if w.startswith("#") and len(w) > 1:
                tag = w[1:].lower()
                # keep alnum/_/-
                clean = "".join(ch for ch in tag if ("a" <= ch <= "z" or "0" <= ch <= "9" or ch in ("_", "-")))
                if clean:
                    tags.append(clean)
        matched = sorted(set([t for t in tags if t in set(allowed)]))
        if matched:
            # remove tag tokens from text lightly
            text = seg
            for w in words:
                if w.startswith("#"):
                    text = text.replace(w, "")
            text = " ".join(text.split()).strip()
            if not text:
                text = seg.strip()
            tasks.append({"text": text, "tags": matched})
    tasks.sort(key=lambda x: (x["text"].lower(), ",".join(x["tags"])))
    return {
        "task_id": task_id,
        "status": "valid",
        "note_date": note_date,
        "task_count": len(tasks),
        "tasks": tasks,
    }


def wf_voicememo_split_topics(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["topics"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    topics = fields["topics"]
    if not isinstance(topics, str):
        return _err(task_id, "bad_input")
    parts = _split_pipe(topics)
    if not parts:
        return _err(task_id, "bad_input")
    cards = []
    seen = set()
    for part in parts:
        pieces = part.split(":")
        if len(pieces) != 3:
            return _err(task_id, "bad_input")
        tid, tag, text = pieces
        if not tid or not tag or not text:
            return _err(task_id, "bad_input")
        if tid in seen:
            return _err(task_id, "bad_input")
        seen.add(tid)
        # normalize tag to lowercase slug-ish
        tag_norm = tag.strip().lower()
        if not tag_norm:
            return _err(task_id, "bad_input")
        cards.append({"topic_id": tid, "tag": tag_norm, "text": text.strip()})
    cards.sort(key=lambda x: x["topic_id"])
    return {"task_id": task_id, "status": "valid", "card_count": len(cards), "cards": cards}


def wf_standup_blockers(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["updates"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    updates = fields["updates"]
    if not isinstance(updates, str):
        return _err(task_id, "bad_input")
    parts = _split_pipe(updates)
    if not parts:
        return _err(task_id, "bad_input")
    rows = []
    seen = set()
    blocker_count = 0
    for part in parts:
        pieces = part.split(":")
        if len(pieces) != 3:
            return _err(task_id, "bad_input")
        speaker, status, note = pieces
        if not speaker or status not in ("blocked", "ok") or not note:
            return _err(task_id, "bad_input")
        key = speaker.lower()
        if key in seen:
            return _err(task_id, "bad_input")
        seen.add(key)
        is_blocked = status == "blocked"
        if is_blocked:
            blocker_count += 1
        rows.append({"speaker": speaker, "status": status, "blocked": is_blocked, "note": note})
    rows.sort(key=lambda x: x["speaker"].lower())
    return {
        "task_id": task_id,
        "status": "valid",
        "update_count": len(rows),
        "blocker_count": blocker_count,
        "updates": rows,
    }


def wf_dictated_email(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["to_name", "contacts", "subject", "body", "closing"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    to_name = fields["to_name"]
    contacts = fields["contacts"]
    subject = fields["subject"]
    body = fields["body"]
    closing = fields["closing"]
    if not all(isinstance(v, str) and v.strip() for v in (to_name, contacts, subject, body, closing)):
        return _err(task_id, "bad_input")
    contact_rows = _split_pipe(contacts)
    if not contact_rows:
        return _err(task_id, "bad_input")
    resolved = None
    seen = set()
    for row in contact_rows:
        pieces = row.split(":")
        if len(pieces) != 2:
            return _err(task_id, "bad_input")
        name, email = pieces
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in (name + email + subject + closing)):
            return _err(task_id, "bad_input")
        if (
            not name or not email or email.count("@") != 1
            or any(ch.isspace() or ch in ",;" for ch in email)
            or "." not in email.split("@", 1)[1]
            or not email.split("@", 1)[0]
            or email.endswith(".")
        ):
            return _err(task_id, "bad_input")
        name_key = name.lower()
        if name_key in seen:
            return _err(task_id, "bad_input")
        seen.add(name_key)
        if name_key == to_name.strip().lower():
            resolved = {"name": name, "email": email}
    if resolved is None:
        return _err(task_id, "bad_input")
    return {
        "task_id": task_id,
        "status": "valid",
        "to_name": resolved["name"],
        "to_email": resolved["email"],
        "subject": subject.strip(),
        "body": body.strip(),
        "closing": closing.strip(),
        "draft_ready": True,
    }


def wf_shopping_aisles(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["pantry", "requested"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    pantry = fields["pantry"]
    requested = fields["requested"]
    if not isinstance(pantry, str) or not isinstance(requested, str):
        return _err(task_id, "bad_input")
    pantry_set = set()
    for item in _split_pipe(pantry) if pantry else []:
        name = item.strip().lower()
        if not name:
            return _err(task_id, "bad_input")
        pantry_set.add(name)
    parts = _split_pipe(requested)
    if not parts:
        return _err(task_id, "bad_input")
    rows = []
    seen = set()
    for part in parts:
        pieces = part.split(":")
        if len(pieces) != 3:
            return _err(task_id, "bad_input")
        item, aisle, qty_s = pieces
        if not item or not aisle or not _is_num_str(qty_s):
            return _err(task_id, "bad_input")
        key = item.lower()
        if key in seen:
            return _err(task_id, "bad_input")
        seen.add(key)
        qty = int(qty_s)
        if qty <= 0:
            return _err(task_id, "bad_input")
        if key in pantry_set:
            continue
        rows.append({"item": item, "aisle": aisle.lower(), "qty": qty})
    rows.sort(key=lambda x: (x["aisle"], x["item"].lower()))
    return {
        "task_id": task_id,
        "status": "valid",
        "item_count": len(rows),
        "items": rows,
    }


def wf_home_maint_log(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["contractor", "total_cents", "part_number", "warranty_months", "service_date"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    contractor = fields["contractor"]
    total_cents = fields["total_cents"]
    part_number = fields["part_number"]
    warranty_months = fields["warranty_months"]
    service_date = fields["service_date"]
    if not isinstance(contractor, str) or not contractor.strip():
        return _err(task_id, "bad_input")
    if not _is_int(total_cents) or total_cents < 0:
        return _err(task_id, "bad_input")
    if not isinstance(part_number, str) or not part_number.strip():
        return _err(task_id, "bad_input")
    if not _is_int(warranty_months) or warranty_months < 0 or warranty_months > 1200:
        return _err(task_id, "bad_input")
    if not _is_iso_date(service_date):
        return _err(task_id, "bad_input")
    # warranty expiry month calc
    y = int(service_date[0:4])
    m = int(service_date[5:7])
    total_months = y * 12 + (m - 1) + warranty_months
    ey = total_months // 12
    em = (total_months % 12) + 1
    expiry = f"{ey:04d}-{em:02d}"
    return {
        "task_id": task_id,
        "status": "valid",
        "contractor": contractor.strip(),
        "total_cents": total_cents,
        "part_number": part_number.strip(),
        "warranty_months": warranty_months,
        "service_date": service_date,
        "warranty_expiry_month": expiry,
    }


def wf_garden_journal(task_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    req = ["entries"]
    missing = [k for k in req if k not in fields]
    if missing:
        return _need(task_id, missing)
    entries = fields["entries"]
    if not isinstance(entries, str):
        return _err(task_id, "bad_input")
    parts = _split_pipe(entries)
    if not parts:
        return _err(task_id, "bad_input")
    rows = []
    seen = set()
    for part in parts:
        pieces = part.split(":")
        if len(pieces) != 4:
            return _err(task_id, "bad_input")
        bed_id, plant, action, qty_s = pieces
        if not bed_id or not plant or not action or not _is_num_str(qty_s):
            return _err(task_id, "bad_input")
        action_norm = action.lower().strip()
        if action_norm not in ("water", "weed", "plant", "harvest", "prune", "fertilize"):
            return _err(task_id, "bad_input")
        key = (bed_id.lower(), plant.lower(), action_norm)
        if key in seen:
            return _err(task_id, "bad_input")
        seen.add(key)
        qty = int(qty_s)
        if qty < 0:
            return _err(task_id, "bad_input")
        rows.append({"bed_id": bed_id, "plant": plant, "action": action_norm, "qty": qty})
    rows.sort(key=lambda x: (x["bed_id"].lower(), x["plant"].lower(), x["action"]))
    return {"task_id": task_id, "status": "valid", "entry_count": len(rows), "entries": rows}


HANDLERS = {
    "ops-docs-book-isbn-onix-audit": wf_isbn_audit,
    "ops-media-stock-broll-cue-budget": wf_broll_budget,
    "ops-media-social-video-captions": wf_social_captions,
    "ops-media-music-cue-royalty-split": wf_music_cue_split,
    "ops-media-magazine-ad-bleed-log": wf_magazine_bleed,
    "ops-media-audio-fade-ramp-plan": wf_audio_fade_plan,
    "ops-home-battery-stock-rotation": wf_battery_rotation,
    "ops-home-passport-visa-days-calc": wf_passport_schengen,
    "ops-home-car-insurance-mileage": wf_mileage_drift,
    "ops-home-library-hold-budget-sync": wf_library_hold,
    "ops-home-garage-tool-maintenance": wf_garage_maintenance,
    "ops-home-daycare-fsa-claim-tieout": wf_daycare_fsa,
    "ops-omni-meeting-chapter-markers": wf_meeting_chapters,
    "ops-omni-voicememo-obsidian-task": wf_voicememo_obsidian,
    "ops-omni-voicememo-split-topics": wf_voicememo_split_topics,
    "ops-omni-standup-blocker-extract": wf_standup_blockers,
    "ops-omni-dictated-email-draft": wf_dictated_email,
    "ops-omni-dictated-shopping-aisles": wf_shopping_aisles,
    "ops-omni-spoken-home-maint-log": wf_home_maint_log,
    "ops-omni-spoken-garden-journal": wf_garden_journal,
}


def render(raw: str) -> str:
    obj = _loads(raw.strip())
    if not isinstance(obj, dict) or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("bad_shape")
    wf = obj["workflow"]
    if not isinstance(wf, str) or wf not in HANDLERS:
        raise ValueError("unknown_workflow")
    fields = obj["fields"]
    if not isinstance(fields, dict):
        return json.dumps(_err(wf, "bad_shape"), separators=(",", ":"), sort_keys=True)
    out = HANDLERS[wf](wf, fields)
    return json.dumps(out, separators=(",", ":"), sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", dest="input_path", default=None)
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        sys.stdout.write(render(raw) + "\n")
        return 0
    except Exception as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
