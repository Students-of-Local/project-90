#!/usr/bin/env python3
"""Independent checker for ops-omni-voice-notes-suite."""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path
from typing import Any

# --- JSON helpers (distinct style from render.py) ---

def _dup_guard(items: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: set[str] = set()
    result: dict[str, Any] = {}
    for key, val in items:
        if key in seen:
            raise ValueError("duplicate key: " + key)
        seen.add(key)
        result[key] = val
    return result


def _reject_const(token: str) -> Any:
    raise ValueError("bad_const:" + token)


def _parse_json(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_dup_guard, parse_constant=_reject_const)


def _deep_eq(left: Any, right: Any) -> bool:
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        if set(left.keys()) != set(right.keys()):
            return False
        return all(_deep_eq(left[k], right[k]) for k in left)
    if isinstance(left, list):
        if len(left) != len(right):
            return False
        return all(_deep_eq(a, b) for a, b in zip(left, right))
    return left == right


# --- memo parsing ---

TITLE_TO_WF = {
    "Publisher ONIX XML / catalog CSV to ISBN-13 checksum & BISAC audit": "ops-docs-book-isbn-onix-audit",
    "Video cutlist + stock footage license CSV to clip-cost & cap rollup": "ops-media-stock-broll-cue-budget",
    "Word-level ASR JSON to <=3-word punchy short-form SRT cue cards": "ops-media-social-video-captions",
    "Music cue sheet writer/publisher CSV to exact 100%/100% PRO split tie": "ops-media-music-cue-royalty-split",
    "Magazine issue ad-bookings CSV + PDF dimensions to size & bleed QA": "ops-media-magazine-ad-bleed-log",
    "Music & speech splice segments CSV to non-overlapping fade filter graph": "ops-media-audio-fade-ramp-plan",
    "Household battery stash CSV + smoke/sensor counts to expiry reorder CSV": "ops-home-battery-stock-rotation",
    "Travel entry/exit dates CSV to Schengen 90/180 rolling presence audit": "ops-home-passport-visa-days-calc",
    "Odometer log CSV vs auto-policy annual mileage bracket to drift alert": "ops-home-car-insurance-mileage",
    "Book wishlist CSV vs library catalog + store prices to zero-cost queue": "ops-home-library-hold-budget-sync",
    "Small-engine mower/saw hours CSV to oil, air-filter & spark-plug log": "ops-home-garage-tool-maintenance",
    "Childcare invoices CSV + provider EINs to $5,000 DCFSA claim ledger": "ops-home-daycare-fsa-claim-tieout",
    "Timestamped meeting ASR transcript + audio duration to YouTube chapters": "ops-omni-meeting-chapter-markers",
    "Voice memo ASR transcript + tag allowlist to Obsidian daily note & tasks": "ops-omni-voicememo-obsidian-task",
    "Multi-topic voice memo transcript to tagged independent note cards JSON": "ops-omni-voicememo-split-topics",
    "Team standup call ASR transcript to speaker-grounded blocker & task CSV": "ops-omni-standup-blocker-extract",
    "Spoken email dictation ASR + contacts CSV to structured draft JSON": "ops-omni-dictated-email-draft",
    "Voice shopping dictation + pantry CSV to net-new aisle grocery CSV": "ops-omni-dictated-shopping-aisles",
    "Voice note after home repair to contractor, cents, part # & warranty JSON": "ops-omni-spoken-home-maint-log",
    "Garden walk voice memo transcript to bed ID, plant species & action CSV": "ops-omni-spoken-garden-journal",
}

HEADER_RE = re.compile(r"^(?:(?:Subject|Ticket|Work Request|Example Intake):|Memo -)\s*(.+)$")


def _parse_bullet_value(raw: str) -> Any:
    s = raw.strip()
    if s == "(no details provided)":
        return None
    if s == "(empty submission)":
        return {}
    # try JSON literal/object/array/number/bool/null/string
    try:
        return _parse_json(s)
    except Exception:
        pass
    # fallback: treat as raw string
    return s


def _extract_memo(memo_text: str) -> tuple[str | None, dict[str, Any] | None, list[str]]:
    lines = memo_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    title = None
    for line in lines:
        m = HEADER_RE.match(line.strip())
        if m:
            title = m.group(1).strip()
            break
    if title is None:
        return None, None, ["FIX: could not find Subject/Ticket/Memo/Work Request/Example Intake header line."]
    workflow = TITLE_TO_WF.get(title)
    if workflow is None:
        return None, None, [f"FIX: unknown input title '{title}'."]
    fields: dict[str, Any] = {}
    order: list[str] = []
    for line in lines:
        if not line.startswith("- "):
            continue
        body = line[2:]
        # split on first ': '
        idx = body.find(": ")
        if idx < 0:
            # maybe "- key:" with empty? skip
            continue
        key = body[:idx]
        val_text = body[idx + 2:]
        # keep key exactly
        if key in fields:
            return workflow, None, [f"FIX: duplicate bullet key '{key}' in input."]
        try:
            val = _parse_bullet_value(val_text)
        except Exception as exc:
            return workflow, None, [f"FIX: could not parse value for '{key}': {exc}"]
        fields[key] = val
        order.append(key)
    return workflow, fields, []


# --- deterministic reference compute (independent implementation) ---

def _i(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _digits_only(s: str) -> bool:
    if not s:
        return False
    for ch in s:
        if ch < "0" or ch > "9":
            return False
    return True


def _iso_ok(s: str) -> bool:
    if not isinstance(s, str) or len(s) != 10:
        return False
    if s[4] != "-" or s[7] != "-":
        return False
    y, mo, d = s[:4], s[5:7], s[8:]
    if not (_digits_only(y) and _digits_only(mo) and _digits_only(d)):
        return False
    yi, mi, di = int(y), int(mo), int(d)
    if yi < 1900 or yi > 2100 or mi < 1 or mi > 12 or di < 1 or di > 31:
        return False
    if mi in (4, 6, 9, 11) and di > 30:
        return False
    if mi == 2:
        leap = (yi % 4 == 0 and (yi % 100 != 0 or yi % 400 == 0))
        maxd = 29 if leap else 28
        if di > maxd:
            return False
    return True


def _ord_day(s: str) -> int:
    y, m, d = int(s[:4]), int(s[5:7]), int(s[8:10])
    if m <= 2:
        y -= 1
        m += 12
    return 365 * y + y // 4 - y // 100 + y // 400 + (153 * (m - 3) + 2) // 5 + d


def _ym_ok(s: str) -> bool:
    if not isinstance(s, str) or len(s) != 7 or s[4] != "-":
        return False
    if not (_digits_only(s[:4]) and _digits_only(s[5:7])):
        return False
    m = int(s[5:7])
    return 1 <= m <= 12 and 1900 <= int(s[:4]) <= 2100


def _ym_idx(s: str) -> int:
    return int(s[:4]) * 12 + int(s[5:7])


def _mmss_ok(s: str) -> bool:
    if not isinstance(s, str) or len(s) != 5 or s[2] != ":":
        return False
    a, b = s[:2], s[3:]
    if not (_digits_only(a) and _digits_only(b)):
        return False
    mm, ss = int(a), int(b)
    return 0 <= mm <= 99 and 0 <= ss <= 59


def _mmss_sec(s: str) -> int:
    return int(s[:2]) * 60 + int(s[3:])


def _split(s: str) -> list[str]:
    return [] if s == "" else s.split("|")


def _bad(tid: str, code: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": code}


def _miss(tid: str, names: list[str]) -> dict[str, Any]:
    return {"task_id": tid, "status": "needs_more_data", "missing": sorted(names)}


def ref_ops_docs_book_isbn_onix_audit(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("isbn13", "bisac_code", "title") if k not in f]
    if need:
        return _miss(tid, need)
    isbn13, bisac, title = f["isbn13"], f["bisac_code"], f["title"]
    if not isinstance(isbn13, str) or not isinstance(bisac, str) or not isinstance(title, str):
        return _bad(tid, "bad_input")
    if not title.strip():
        return _bad(tid, "bad_input")
    norm_chars: list[str] = []
    for c in isbn13:
        if c == "-" or c == " ":
            continue
        if c < "0" or c > "9":
            return _bad(tid, "bad_input")
        norm_chars.append(c)
    norm = "".join(norm_chars)
    checksum_ok = False
    if len(norm) == 13:
        s = 0
        pos = 0
        for c in norm:
            val = ord(c) - 48
            s += val * (1 if pos % 2 == 0 else 3)
            pos += 1
        checksum_ok = (s % 10 == 0)
    bisac_ok = False
    if len(bisac) == 9:
        a, b = bisac[:3], bisac[3:]
        bisac_ok = a.isalpha() and a.upper() == a and _digits_only(b)
    return {
        "task_id": tid,
        "status": "valid",
        "normalized_isbn13": norm,
        "checksum_ok": checksum_ok,
        "bisac_ok": bisac_ok,
        "audit_ok": (len(norm) == 13 and checksum_ok and bisac_ok),
    }


def ref_ops_media_stock_broll_cue_budget(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("cap_cents", "clips") if k not in f]
    if need:
        return _miss(tid, need)
    cap, clips = f["cap_cents"], f["clips"]
    if not _i(cap) or cap < 0 or not isinstance(clips, str):
        return _bad(tid, "bad_input")
    parts = _split(clips)
    if not parts:
        return _bad(tid, "bad_input")
    seen: set[str] = set()
    total = 0
    ids: list[str] = []
    for p in parts:
        bits = p.split(":")
        if len(bits) != 2:
            return _bad(tid, "bad_input")
        cid, cs = bits
        if not cid or not _digits_only(cs) or cid in seen:
            return _bad(tid, "bad_input")
        seen.add(cid)
        cv = int(cs)
        if cv < 0:
            return _bad(tid, "bad_input")
        total += cv
        ids.append(cid)
    ids.sort()
    return {
        "task_id": tid,
        "status": "valid",
        "clip_count": len(ids),
        "total_cents": total,
        "cap_cents": cap,
        "over_cap": total > cap,
        "remaining_cents": cap - total,
        "clip_ids": ids,
    }


def ref_ops_media_social_video_captions(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("max_words", "words") if k not in f]
    if need:
        return _miss(tid, need)
    mw, words = f["max_words"], f["words"]
    if not _i(mw) or mw < 1 or mw > 3 or not isinstance(words, str):
        return _bad(tid, "bad_input")
    parts = _split(words)
    if not parts:
        return _bad(tid, "bad_input")
    parsed: list[tuple[str, int, int]] = []
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _bad(tid, "bad_input")
        tok, ss, es = bits
        if not tok or not _digits_only(ss) or not _digits_only(es):
            return _bad(tid, "bad_input")
        sm, em = int(ss), int(es)
        if sm < 0 or em < sm:
            return _bad(tid, "bad_input")
        parsed.append((tok, sm, em))
    i = 1
    while i < len(parsed):
        if parsed[i][1] < parsed[i - 1][1]:
            return _bad(tid, "bad_input")
        i += 1
    cues: list[dict[str, Any]] = []
    idx = 1
    j = 0
    while j < len(parsed):
        chunk = parsed[j:j + mw]
        txt = " ".join(x[0] for x in chunk)
        cues.append({"index": idx, "start_ms": chunk[0][1], "end_ms": chunk[-1][2], "text": txt})
        idx += 1
        j += mw
    return {"task_id": tid, "status": "valid", "cue_count": len(cues), "cues": cues}


def ref_ops_media_music_cue_royalty_split(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("cue_id", "writers", "publishers") if k not in f]
    if need:
        return _miss(tid, need)
    cue_id, writers, publishers = f["cue_id"], f["writers"], f["publishers"]
    if not isinstance(cue_id, str) or not cue_id.strip() or not isinstance(writers, str) or not isinstance(publishers, str):
        return _bad(tid, "bad_input")

    def parse_side(text: str) -> list[dict[str, Any]]:
        items = _split(text)
        if not items:
            raise ValueError("bad")
        out: list[dict[str, Any]] = []
        names: set[str] = set()
        for it in items:
            bits = it.split(":")
            if len(bits) != 2:
                raise ValueError("bad")
            name, ps = bits
            if not name or not _digits_only(ps) or name in names:
                raise ValueError("bad")
            names.add(name)
            pv = int(ps)
            if pv < 0 or pv > 100:
                raise ValueError("bad")
            out.append({"name": name, "share_pct": pv})
        out.sort(key=lambda r: r["name"])
        return out

    try:
        w_rows = parse_side(writers)
        p_rows = parse_side(publishers)
    except ValueError:
        return _bad(tid, "bad_input")
    wt = sum(r["share_pct"] for r in w_rows)
    pt = sum(r["share_pct"] for r in p_rows)
    return {
        "task_id": tid,
        "status": "valid",
        "cue_id": cue_id.strip(),
        "writer_total_pct": wt,
        "publisher_total_pct": pt,
        "writers": w_rows,
        "publishers": p_rows,
        "split_tie_ok": (wt == 100 and pt == 100),
    }


def ref_ops_media_magazine_ad_bleed_log(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("trim_w_mm", "trim_h_mm", "bleed_mm", "ads") if k not in f]
    if need:
        return _miss(tid, need)
    tw, th, bleed, ads = f["trim_w_mm"], f["trim_h_mm"], f["bleed_mm"], f["ads"]
    if not (_i(tw) and _i(th) and _i(bleed)) or tw <= 0 or th <= 0 or bleed <= 0 or not isinstance(ads, str):
        return _bad(tid, "bad_input")
    parts = _split(ads)
    if not parts:
        return _bad(tid, "bad_input")
    req_w = tw + 2 * bleed
    req_h = th + 2 * bleed
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    passes = 0
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _bad(tid, "bad_input")
        aid, ws, hs = bits
        if not aid or not _digits_only(ws) or not _digits_only(hs) or aid in seen:
            return _bad(tid, "bad_input")
        seen.add(aid)
        wv, hv = int(ws), int(hs)
        if wv <= 0 or hv <= 0:
            return _bad(tid, "bad_input")
        ok = (wv >= req_w and hv >= req_h)
        if ok:
            passes += 1
        rows.append({"ad_id": aid, "w_mm": wv, "h_mm": hv, "bleed_ok": ok})
    rows.sort(key=lambda r: r["ad_id"])
    return {
        "task_id": tid,
        "status": "valid",
        "required_w_mm": req_w,
        "required_h_mm": req_h,
        "ad_count": len(rows),
        "pass_count": passes,
        "fail_count": len(rows) - passes,
        "ads": rows,
    }


def ref_ops_media_audio_fade_ramp_plan(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("fade_ms", "segments") if k not in f]
    if need:
        return _miss(tid, need)
    fade_ms, segs = f["fade_ms"], f["segments"]
    if not _i(fade_ms) or fade_ms < 0 or fade_ms > 60000 or not isinstance(segs, str):
        return _bad(tid, "bad_input")
    parts = _split(segs)
    if not parts:
        return _bad(tid, "bad_input")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _bad(tid, "bad_input")
        sid, ss, es = bits
        if not sid or not _digits_only(ss) or not _digits_only(es) or sid in seen:
            return _bad(tid, "bad_input")
        seen.add(sid)
        sm, em = int(ss), int(es)
        if sm < 0 or em <= sm:
            return _bad(tid, "bad_input")
        rows.append({"seg_id": sid, "start_ms": sm, "end_ms": em})
    rows.sort(key=lambda r: (r["start_ms"], r["seg_id"]))
    i = 1
    while i < len(rows):
        if rows[i]["start_ms"] < rows[i - 1]["end_ms"]:
            return _bad(tid, "bad_input")
        i += 1
    out: list[dict[str, Any]] = []
    for i, row in enumerate(rows):
        fi = fade_ms if i > 0 else 0
        fo = fade_ms if i < len(rows) - 1 else 0
        if fi + fo > (row["end_ms"] - row["start_ms"]):
            return _bad(tid, "bad_input")
        out.append({"seg_id": row["seg_id"], "start_ms": row["start_ms"], "end_ms": row["end_ms"], "fade_in_ms": fi, "fade_out_ms": fo})
    return {"task_id": tid, "status": "valid", "segment_count": len(out), "segments": out}


def ref_ops_home_battery_stock_rotation(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("as_of", "smoke_alarms", "sensors", "inventory") if k not in f]
    if need:
        return _miss(tid, need)
    as_of, smoke, sensors, inv = f["as_of"], f["smoke_alarms"], f["sensors"], f["inventory"]
    if not _iso_ok(as_of) or not _i(smoke) or not _i(sensors) or smoke < 0 or sensors < 0 or not isinstance(inv, str):
        return _bad(tid, "bad_input")
    req9, reqaa = smoke, sensors * 2
    parts = _split(inv)
    if not parts:
        return _bad(tid, "bad_input")
    have = {"9V": 0, "AA": 0}
    expired = {"9V": 0, "AA": 0}
    seen: set[str] = set()
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _bad(tid, "bad_input")
        sku, kind, exp = bits
        if not sku or kind not in ("9V", "AA") or not _ym_ok(exp) or sku in seen:
            return _bad(tid, "bad_input")
        seen.add(sku)
        if _ym_idx(exp) < _ym_idx(as_of[:7]):
            expired[kind] += 1
        else:
            have[kind] += 1
    return {
        "task_id": tid,
        "status": "valid",
        "required_9v": req9,
        "required_aa": reqaa,
        "usable_9v": have["9V"],
        "usable_aa": have["AA"],
        "expired_9v": expired["9V"],
        "expired_aa": expired["AA"],
        "reorder_9v": max(0, req9 - have["9V"]),
        "reorder_aa": max(0, reqaa - have["AA"]),
    }


def ref_ops_home_passport_visa_days_calc(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("reference_date", "trips") if k not in f]
    if need:
        return _miss(tid, need)
    ref, trips = f["reference_date"], f["trips"]
    if not _iso_ok(ref) or not isinstance(trips, str):
        return _bad(tid, "bad_input")
    parts = _split(trips)
    if not parts:
        return _bad(tid, "bad_input")
    ref_ord = _ord_day(ref)
    window_start = ref_ord - 179
    used = 0
    rows: list[dict[str, Any]] = []
    used_days_set: set[int] = set()
    rows = []
    seen: set[str] = set()
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _bad(tid, "bad_input")
        trip_id, entry, exitd = bits
        if not trip_id or not _iso_ok(entry) or not _iso_ok(exitd) or trip_id in seen:
            return _bad(tid, "bad_input")
        seen.add(trip_id)
        eo, xo = _ord_day(entry), _ord_day(exitd)
        if xo < eo or xo > ref_ord:
            return _bad(tid, "bad_input")
        start = eo if eo >= window_start else window_start
        days_in_window = 0
        if xo >= window_start:
            days_in_window = xo - start + 1
            if days_in_window < 0:
                days_in_window = 0
            used_days_set.update(range(start, xo + 1))
        rows.append({"trip_id": trip_id, "entry": entry, "exit": exitd, "days_in_window": days_in_window})
    used = len(used_days_set)
    rows.sort(key=lambda r: (r["entry"], r["trip_id"]))
    return {
        "task_id": tid,
        "status": "valid",
        "reference_date": ref,
        "used_days": used,
        "remaining_days": 90 - used,
        "over_limit": used > 90,
        "trips": rows,
    }


def ref_ops_home_car_insurance_mileage(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("policy_annual_miles", "tolerance_pct", "odometer_start", "odometer_end", "days_elapsed") if k not in f]
    if need:
        return _miss(tid, need)
    policy, tol, ostart, oend, days = f["policy_annual_miles"], f["tolerance_pct"], f["odometer_start"], f["odometer_end"], f["days_elapsed"]
    vals = (policy, tol, ostart, oend, days)
    if not all(_i(v) for v in vals):
        return _bad(tid, "bad_input")
    if policy <= 0 or tol < 0 or tol > 100 or ostart < 0 or oend < ostart or days <= 0 or days > 3660:
        return _bad(tid, "bad_input")
    actual = oend - ostart
    projected = (actual * 365 + (days // 2)) // days
    lower = (policy * (100 - tol) + 50) // 100
    upper = (policy * (100 + tol) + 50) // 100
    if projected < lower:
        band = "under"
    elif projected > upper:
        band = "over"
    else:
        band = "within"
    return {
        "task_id": tid,
        "status": "valid",
        "actual_miles": actual,
        "projected_annual_miles": projected,
        "policy_annual_miles": policy,
        "lower_bound": lower,
        "upper_bound": upper,
        "band": band,
        "drift_alert": band != "within",
    }


def ref_ops_home_library_hold_budget_sync(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("budget_cents", "wishlist") if k not in f]
    if need:
        return _miss(tid, need)
    budget, wishlist = f["budget_cents"], f["wishlist"]
    if not _i(budget) or budget < 0 or not isinstance(wishlist, str):
        return _bad(tid, "bad_input")
    parts = _split(wishlist)
    if not parts:
        return _bad(tid, "bad_input")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    buy_cents = 0
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _bad(tid, "bad_input")
        bid, avail, ps = bits
        if not bid or avail not in ("library", "buy") or not _digits_only(ps) or bid in seen:
            return _bad(tid, "bad_input")
        seen.add(bid)
        price = int(ps)
        if price < 0:
            return _bad(tid, "bad_input")
        action = "hold" if avail == "library" else "buy"
        if action == "buy":
            buy_cents += price
        rows.append({"book_id": bid, "action": action, "price_cents": price})
    rows.sort(key=lambda r: r["book_id"])
    return {
        "task_id": tid,
        "status": "valid",
        "item_count": len(rows),
        "hold_count": sum(1 for r in rows if r["action"] == "hold"),
        "buy_count": sum(1 for r in rows if r["action"] == "buy"),
        "buy_total_cents": buy_cents,
        "budget_cents": budget,
        "within_budget": buy_cents <= budget,
        "plan": rows,
    }


def ref_ops_home_garage_tool_maintenance(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("equipment_id", "hours", "oil_interval_hours", "air_filter_interval_hours", "spark_plug_interval_hours") if k not in f]
    if need:
        return _miss(tid, need)
    eid = f["equipment_id"]
    hours = f["hours"]
    oil_i = f["oil_interval_hours"]
    air_i = f["air_filter_interval_hours"]
    plug_i = f["spark_plug_interval_hours"]
    if not isinstance(eid, str) or not eid.strip():
        return _bad(tid, "bad_input")
    for v in (hours, oil_i, air_i, plug_i):
        if not _i(v):
            return _bad(tid, "bad_input")
    if hours < 0 or oil_i <= 0 or air_i <= 0 or plug_i <= 0:
        return _bad(tid, "bad_input")

    def due_in(h: int, interval: int) -> int:
        if h > 0 and h % interval == 0:
            return 0
        rem = h % interval
        d = interval - rem
        if h != 0 and d == interval:
            return 0
        return d

    oil_due = due_in(hours, oil_i)
    air_due = due_in(hours, air_i)
    plug_due = due_in(hours, plug_i)
    return {
        "task_id": tid,
        "status": "valid",
        "equipment_id": eid.strip(),
        "hours": hours,
        "oil_due_in_hours": oil_due,
        "air_filter_due_in_hours": air_due,
        "spark_plug_due_in_hours": plug_due,
        "oil_due_now": oil_due == 0,
        "air_filter_due_now": air_due == 0,
        "spark_plug_due_now": plug_due == 0,
    }


def ref_ops_home_daycare_fsa_claim_tieout(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("annual_limit_cents", "invoices") if k not in f]
    if need:
        return _miss(tid, need)
    limit, invoices = f["annual_limit_cents"], f["invoices"]
    if not _i(limit) or limit < 0 or not isinstance(invoices, str):
        return _bad(tid, "bad_input")
    parts = _split(invoices)
    if not parts:
        return _bad(tid, "bad_input")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    total = 0
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _bad(tid, "bad_input")
        inv_id, ein, amt_s = bits
        if not inv_id or not _digits_only(amt_s) or inv_id in seen:
            return _bad(tid, "bad_input")
        seen.add(inv_id)
        ein_ok = isinstance(ein, str) and len(ein) == 10 and ein[2] == "-" and _digits_only(ein[:2]) and _digits_only(ein[3:])
        amt = int(amt_s)
        if amt < 0:
            return _bad(tid, "bad_input")
        total += amt
        rows.append({"invoice_id": inv_id, "ein": ein, "ein_ok": ein_ok, "amount_cents": amt})
    rows.sort(key=lambda r: r["invoice_id"])
    return {
        "task_id": tid,
        "status": "valid",
        "invoice_count": len(rows),
        "total_cents": total,
        "annual_limit_cents": limit,
        "over_limit": total > limit,
        "remaining_cents": limit - total,
        "all_eins_ok": all(r["ein_ok"] for r in rows),
        "invoices": rows,
    }


def ref_ops_omni_meeting_chapter_markers(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("duration_sec", "markers") if k not in f]
    if need:
        return _miss(tid, need)
    duration, markers = f["duration_sec"], f["markers"]
    if not _i(duration) or duration <= 0 or duration > 86400 or not isinstance(markers, str):
        return _bad(tid, "bad_input")
    parts = _split(markers)
    if not parts:
        return _bad(tid, "bad_input")
    rows: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    for p in parts:
        bits = p.split(":")
        if len(bits) < 3:
            return _bad(tid, "bad_input")
        ts = bits[0] + ":" + bits[1]
        title = ":".join(bits[2:])
        if not _mmss_ok(ts) or not title:
            return _bad(tid, "bad_input")
        sec = _mmss_sec(ts)
        if sec < 0 or sec > duration:
            return _bad(tid, "bad_input")
        k = title.lower()
        if k in seen_titles:
            return _bad(tid, "bad_input")
        seen_titles.add(k)
        rows.append({"start_sec": sec, "timestamp": ts, "title": title})
    rows.sort(key=lambda r: (r["start_sec"], r["title"].lower()))
    if not rows or rows[0]["start_sec"] != 0:
        return _bad(tid, "bad_input")
    for i in range(1, len(rows)):
        if rows[i]["start_sec"] == rows[i - 1]["start_sec"]:
            return _bad(tid, "bad_input")
    chapters = [{"timestamp": r["timestamp"], "title": r["title"]} for r in rows]
    return {"task_id": tid, "status": "valid", "chapter_count": len(chapters), "chapters": chapters}


def ref_ops_omni_voicememo_obsidian_task(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("note_date", "allowlist", "memo") if k not in f]
    if need:
        return _miss(tid, need)
    note_date, allowlist, memo = f["note_date"], f["allowlist"], f["memo"]
    if not _iso_ok(note_date) or not isinstance(allowlist, str) or not isinstance(memo, str):
        return _bad(tid, "bad_input")
    allowed: list[str] = []
    seen: set[str] = set()
    for t in _split(allowlist):
        if not t:
            return _bad(tid, "bad_input")
        tl = t.lower()
        if tl in seen:
            return _bad(tid, "bad_input")
        seen.add(tl)
        allowed.append(tl)
    if not allowed:
        return _bad(tid, "bad_input")
    allowed_set = set(allowed)
    segments = [s.strip() for s in memo.split(";")]
    tasks: list[dict[str, Any]] = []
    for seg in segments:
        if not seg:
            continue
        words = seg.replace(",", " ").replace(".", " ").split()
        tags: list[str] = []
        for w in words:
            if w.startswith("#") and len(w) > 1:
                tag = w[1:].lower()
                clean = "".join(ch for ch in tag if (("a" <= ch <= "z") or ("0" <= ch <= "9") or ch == "_" or ch == "-"))
                if clean:
                    tags.append(clean)
        matched = sorted(set([t for t in tags if t in allowed_set]))
        if matched:
            text = seg
            for w in words:
                if w.startswith("#"):
                    text = text.replace(w, "")
            text = " ".join(text.split()).strip()
            if not text:
                text = seg.strip()
            tasks.append({"text": text, "tags": matched})
    tasks.sort(key=lambda x: (x["text"].lower(), ",".join(x["tags"])))
    return {"task_id": tid, "status": "valid", "note_date": note_date, "task_count": len(tasks), "tasks": tasks}


def ref_ops_omni_voicememo_split_topics(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("topics",) if k not in f]
    if need:
        return _miss(tid, need)
    topics = f["topics"]
    if not isinstance(topics, str):
        return _bad(tid, "bad_input")
    parts = _split(topics)
    if not parts:
        return _bad(tid, "bad_input")
    cards: list[dict[str, Any]] = []
    seen: set[str] = set()
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _bad(tid, "bad_input")
        topic_id, tag, text = bits
        if not topic_id or not tag or not text or topic_id in seen:
            return _bad(tid, "bad_input")
        seen.add(topic_id)
        tag_norm = tag.strip().lower()
        if not tag_norm:
            return _bad(tid, "bad_input")
        cards.append({"topic_id": topic_id, "tag": tag_norm, "text": text.strip()})
    cards.sort(key=lambda r: r["topic_id"])
    return {"task_id": tid, "status": "valid", "card_count": len(cards), "cards": cards}


def ref_ops_omni_standup_blocker_extract(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("updates",) if k not in f]
    if need:
        return _miss(tid, need)
    updates = f["updates"]
    if not isinstance(updates, str):
        return _bad(tid, "bad_input")
    parts = _split(updates)
    if not parts:
        return _bad(tid, "bad_input")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    blockers = 0
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _bad(tid, "bad_input")
        speaker, status, note = bits
        if not speaker or status not in ("blocked", "ok") or not note:
            return _bad(tid, "bad_input")
        k = speaker.lower()
        if k in seen:
            return _bad(tid, "bad_input")
        seen.add(k)
        is_blocked = status == "blocked"
        if is_blocked:
            blockers += 1
        rows.append({"speaker": speaker, "status": status, "blocked": is_blocked, "note": note})
    rows.sort(key=lambda r: r["speaker"].lower())
    return {"task_id": tid, "status": "valid", "update_count": len(rows), "blocker_count": blockers, "updates": rows}


def ref_ops_omni_dictated_email_draft(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("to_name", "contacts", "subject", "body", "closing") if k not in f]
    if need:
        return _miss(tid, need)
    to_name, contacts, subject, body, closing = f["to_name"], f["contacts"], f["subject"], f["body"], f["closing"]
    for v in (to_name, contacts, subject, body, closing):
        if not isinstance(v, str) or not v.strip():
            return _bad(tid, "bad_input")
    rows = _split(contacts)
    if not rows:
        return _bad(tid, "bad_input")
    resolved = None
    seen: set[str] = set()
    for row in rows:
        bits = row.split(":")
        if len(bits) != 2:
            return _bad(tid, "bad_input")
        name, email = bits
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in (name + email + subject + closing)):
            return _bad(tid, "bad_input")
        if (
            not name or not email or email.count("@") != 1
            or any(ch.isspace() or ch in ",;" for ch in email)
            or "." not in email.split("@", 1)[1]
            or not email.split("@", 1)[0]
            or email.endswith(".")
        ):
            return _bad(tid, "bad_input")
        nk = name.lower()
        if nk in seen:
            return _bad(tid, "bad_input")
        seen.add(nk)
        if nk == to_name.strip().lower():
            resolved = {"name": name, "email": email}
    if resolved is None:
        return _bad(tid, "bad_input")
    return {
        "task_id": tid,
        "status": "valid",
        "to_name": resolved["name"],
        "to_email": resolved["email"],
        "subject": subject.strip(),
        "body": body.strip(),
        "closing": closing.strip(),
        "draft_ready": True,
    }


def ref_ops_omni_dictated_shopping_aisles(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("pantry", "requested") if k not in f]
    if need:
        return _miss(tid, need)
    pantry, requested = f["pantry"], f["requested"]
    if not isinstance(pantry, str) or not isinstance(requested, str):
        return _bad(tid, "bad_input")
    pantry_set: set[str] = set()
    for item in (_split(pantry) if pantry else []):
        nm = item.strip().lower()
        if not nm:
            return _bad(tid, "bad_input")
        pantry_set.add(nm)
    parts = _split(requested)
    if not parts:
        return _bad(tid, "bad_input")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for p in parts:
        bits = p.split(":")
        if len(bits) != 3:
            return _bad(tid, "bad_input")
        item, aisle, qs = bits
        if not item or not aisle or not _digits_only(qs):
            return _bad(tid, "bad_input")
        k = item.lower()
        if k in seen:
            return _bad(tid, "bad_input")
        seen.add(k)
        qty = int(qs)
        if qty <= 0:
            return _bad(tid, "bad_input")
        if k in pantry_set:
            continue
        rows.append({"item": item, "aisle": aisle.lower(), "qty": qty})
    rows.sort(key=lambda r: (r["aisle"], r["item"].lower()))
    return {"task_id": tid, "status": "valid", "item_count": len(rows), "items": rows}


def ref_ops_omni_spoken_home_maint_log(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("contractor", "total_cents", "part_number", "warranty_months", "service_date") if k not in f]
    if need:
        return _miss(tid, need)
    contractor = f["contractor"]
    total_cents = f["total_cents"]
    part_number = f["part_number"]
    warranty_months = f["warranty_months"]
    service_date = f["service_date"]
    if not isinstance(contractor, str) or not contractor.strip():
        return _bad(tid, "bad_input")
    if not _i(total_cents) or total_cents < 0:
        return _bad(tid, "bad_input")
    if not isinstance(part_number, str) or not part_number.strip():
        return _bad(tid, "bad_input")
    if not _i(warranty_months) or warranty_months < 0 or warranty_months > 1200:
        return _bad(tid, "bad_input")
    if not _iso_ok(service_date):
        return _bad(tid, "bad_input")
    y = int(service_date[:4])
    m = int(service_date[5:7])
    total_months = y * 12 + (m - 1) + warranty_months
    ey = total_months // 12
    em = (total_months % 12) + 1
    expiry = f"{ey:04d}-{em:02d}"
    return {
        "task_id": tid,
        "status": "valid",
        "contractor": contractor.strip(),
        "total_cents": total_cents,
        "part_number": part_number.strip(),
        "warranty_months": warranty_months,
        "service_date": service_date,
        "warranty_expiry_month": expiry,
    }


def ref_ops_omni_spoken_garden_journal(tid: str, f: dict[str, Any]) -> dict[str, Any]:
    need = [k for k in ("entries",) if k not in f]
    if need:
        return _miss(tid, need)
    entries = f["entries"]
    if not isinstance(entries, str):
        return _bad(tid, "bad_input")
    parts = _split(entries)
    if not parts:
        return _bad(tid, "bad_input")
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str]] = set()
    for p in parts:
        bits = p.split(":")
        if len(bits) != 4:
            return _bad(tid, "bad_input")
        bed_id, plant, action, qs = bits
        if not bed_id or not plant or not action or not _digits_only(qs):
            return _bad(tid, "bad_input")
        action_norm = action.lower().strip()
        if action_norm not in ("water", "weed", "plant", "harvest", "prune", "fertilize"):
            return _bad(tid, "bad_input")
        key = (bed_id.lower(), plant.lower(), action_norm)
        if key in seen:
            return _bad(tid, "bad_input")
        seen.add(key)
        qty = int(qs)
        if qty < 0:
            return _bad(tid, "bad_input")
        rows.append({"bed_id": bed_id, "plant": plant, "action": action_norm, "qty": qty})
    rows.sort(key=lambda r: (r["bed_id"].lower(), r["plant"].lower(), r["action"]))
    return {"task_id": tid, "status": "valid", "entry_count": len(rows), "entries": rows}


REF = {
    "ops-docs-book-isbn-onix-audit": ref_ops_docs_book_isbn_onix_audit,
    "ops-media-stock-broll-cue-budget": ref_ops_media_stock_broll_cue_budget,
    "ops-media-social-video-captions": ref_ops_media_social_video_captions,
    "ops-media-music-cue-royalty-split": ref_ops_media_music_cue_royalty_split,
    "ops-media-magazine-ad-bleed-log": ref_ops_media_magazine_ad_bleed_log,
    "ops-media-audio-fade-ramp-plan": ref_ops_media_audio_fade_ramp_plan,
    "ops-home-battery-stock-rotation": ref_ops_home_battery_stock_rotation,
    "ops-home-passport-visa-days-calc": ref_ops_home_passport_visa_days_calc,
    "ops-home-car-insurance-mileage": ref_ops_home_car_insurance_mileage,
    "ops-home-library-hold-budget-sync": ref_ops_home_library_hold_budget_sync,
    "ops-home-garage-tool-maintenance": ref_ops_home_garage_tool_maintenance,
    "ops-home-daycare-fsa-claim-tieout": ref_ops_home_daycare_fsa_claim_tieout,
    "ops-omni-meeting-chapter-markers": ref_ops_omni_meeting_chapter_markers,
    "ops-omni-voicememo-obsidian-task": ref_ops_omni_voicememo_obsidian_task,
    "ops-omni-voicememo-split-topics": ref_ops_omni_voicememo_split_topics,
    "ops-omni-standup-blocker-extract": ref_ops_omni_standup_blocker_extract,
    "ops-omni-dictated-email-draft": ref_ops_omni_dictated_email_draft,
    "ops-omni-dictated-shopping-aisles": ref_ops_omni_dictated_shopping_aisles,
    "ops-omni-spoken-home-maint-log": ref_ops_omni_spoken_home_maint_log,
    "ops-omni-spoken-garden-journal": ref_ops_omni_spoken_garden_journal,
}


def _compute_expected(case_input: str) -> dict[str, Any] | None:
    memo_wf, memo_fields, memo_errs = _extract_memo(case_input)
    if memo_errs or memo_wf is None or memo_fields is None:
        return None
    fn = REF.get(memo_wf)
    if fn is None:
        return None
    return fn(memo_wf, memo_fields)


def _runtime_check(case_input: str, output_text: str) -> list[str]:
    try:
        out = _parse_json(output_text.strip())
    except Exception as exc:
        return [f"FIX: output is not valid strict JSON: {exc}"]
    if not isinstance(out, dict):
        return ["FIX: output must be a JSON object."]

    # Accept final rendered answer shape (task_id/status/...) as positive reference.
    if "workflow" not in out and "fields" not in out:
        if "task_id" not in out or "status" not in out:
            return ["FIX: output must be extraction JSON {workflow,fields} or a final answer with task_id and status."]
        expected = _compute_expected(case_input)
        if expected is None:
            return ["FIX: could not compute expected answer from input."]
        if not _deep_eq(out, expected):
            return ["FIX: final answer does not match deterministic expected output for this input. Ensure unquoted integers are bare JSON numbers (never quoted strings), and quoted strings containing '|' or ':' remain ONE single JSON string verbatim."]
        return []

    if set(out.keys()) != {"workflow", "fields"}:
        return ["FIX: extraction output must contain only keys 'workflow' and 'fields'."]
    wf = out["workflow"]
    fields = out["fields"]
    if not isinstance(wf, str) or wf not in REF:
        return ["FIX: workflow is missing or unknown."]
    if not isinstance(fields, dict):
        return ["FIX: fields must be an object."]

    memo_wf, memo_fields, memo_errs = _extract_memo(case_input)
    if memo_errs:
        return memo_errs
    if memo_wf != wf:
        return ["FIX: workflow slug does not match the input title row in SKILL.md."]
    if memo_fields is None:
        return ["FIX: could not parse input bullets."]
    if set(fields.keys()) != set(memo_fields.keys()):
        return ["FIX: fields keys must match every explicit '- key: value' bullet in the input with no missing or extra keys."]
    memo_keys = list(memo_fields.keys())
    out_keys = list(fields.keys())
    if memo_keys != out_keys:
        return ["FIX: fields key order must match input bullet order."]
    for k in memo_keys:
        if not _deep_eq(fields.get(k), memo_fields.get(k)):
            return ["FIX: a field value does not match the input bullet verbatim. Keep quoted strings containing '|' or ':' as ONE single JSON string (do NOT split into an array or object). Keep unquoted integers/booleans as bare JSON literals."]
    return []


def _grade_check(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = _runtime_check(case_obj["input"], output_text)
    if errs:
        return errs
    out = _parse_json(output_text.strip())
    expected = case_obj.get("expected")
    if not isinstance(expected, dict):
        return ["FIX: case expected is not an object."]
    if "workflow" not in out:
        if _deep_eq(out, expected):
            return []
        return [f"FIX: rendered output mismatch for {case_obj.get('id', '<unknown>')}."]
    wf = out["workflow"]
    fields = out["fields"]
    computed = REF[wf](wf, fields)
    if not _deep_eq(computed, expected):
        return [f"FIX: expected output mismatch for {case_obj.get('id', '<unknown>')}."]
    # also ensure render-like canonicalization would match by checking equality already done
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade phase.")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = _runtime_check(case_obj["input"], out_text) if phase == "runtime" else _grade_check(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

check_grade = _grade_check

check_runtime = _runtime_check
