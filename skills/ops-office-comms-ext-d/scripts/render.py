#!/usr/bin/env python3
"""Deterministic renderer for ops-office-comms-ext-d."""
from __future__ import annotations

import argparse
import json
import math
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

def _eq(a: Any, b: Any) -> bool:
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(_eq(x, y) for x, y in zip(a, b))
    return a == b

def _is_digits(s: str) -> bool:
    return bool(s) and all("0" <= ch <= "9" for ch in s)

def _is_int_str(s: str) -> bool:
    if type(s) is not str or not s:
        return False
    if s[0] == "-":
        return len(s) > 1 and _is_digits(s[1:])
    return _is_digits(s)

def _to_int(v: Any, lo: int, hi: int) -> int | None:
    if type(v) is int:
        return v if lo <= v <= hi else None
    if type(v) is str and _is_int_str(v):
        n = int(v)
        return n if lo <= n <= hi else None
    return None

def _to_decimal(v: Any) -> Decimal | None:
    if type(v) is str and v:
        try:
            d = Decimal(v)
        except Exception:
            return None
        if d.is_finite():
            return d
    if type(v) is int:
        return Decimal(v)
    if type(v) is float and math.isfinite(v):
        return Decimal(str(v))
    return None

def _str_id(v: Any, cap: int = 120) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _split_pipe(s: str) -> list[str] | None:
    if type(s) is not str or not s or len(s) > 5000:
        return None
    parts = s.split("|")
    if any(p == "" for p in parts):
        return None
    return parts

def _q2(x: Decimal) -> str:
    return str(x.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))

def _q4(x: Decimal) -> str:
    return str(x.quantize(Decimal("0.0001"), rounding=ROUND_HALF_EVEN))

def _q6(x: Decimal) -> str:
    return str(x.quantize(Decimal("0.000001"), rounding=ROUND_HALF_EVEN))

def _parse_date(s: str) -> tuple[int, int, int] | None:
    if type(s) is not str or len(s) != 10 or s[4] != "-" or s[7] != "-":
        return None
    y, m, d = s[0:4], s[5:7], s[8:10]
    if not (_is_digits(y) and _is_digits(m) and _is_digits(d)):
        return None
    yi, mi, di = int(y), int(m), int(d)
    if yi < 1900 or yi > 2100 or mi < 1 or mi > 12 or di < 1 or di > 31:
        return None
    # basic month/day validation
    if mi in (4, 6, 9, 11) and di > 30:
        return None
    if mi == 2:
        leap = (yi % 4 == 0 and (yi % 100 != 0 or yi % 400 == 0))
        if di > (29 if leap else 28):
            return None
    return (yi, mi, di)

def _days(d: tuple[int,int,int]) -> int:
    # Rata Die
    y, m, day = d
    if m < 3:
        y -= 1
        m += 12
    return 365*y + y//4 - y//100 + y//400 + (153*m - 457)//5 + day - 306

def _need(wf: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}

def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}

# ---------------- workflow implementations ----------------

def r_transit_gtfs(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["route_id", "stop_rows", "trip_count"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    route = _str_id(f["route_id"], 40)
    trip_count = _to_int(f["trip_count"], 0, 100000)
    rows = _split_pipe(f["stop_rows"]) if type(f.get("stop_rows")) is str else None
    if route is None or trip_count is None or rows is None:
        return _bad(wf)
    parsed = []
    seen_seq = set()
    for r in rows:
        parts = r.split(":")
        if len(parts) != 4:
            return _bad(wf)
        sid, seq_s, lat_s, lon_s = parts
        sid = _str_id(sid, 40)
        seq = _to_int(seq_s, 1, 100000)
        lat = _to_decimal(lat_s)
        lon = _to_decimal(lon_s)
        if sid is None or seq is None or lat is None or lon is None:
            return _bad(wf)
        if seq in seen_seq or lat < Decimal("-90") or lat > Decimal("90") or lon < Decimal("-180") or lon > Decimal("180"):
            return _bad(wf)
        seen_seq.add(seq)
        parsed.append({"stop_id": sid, "seq": seq, "lat": lat, "lon": lon})
    parsed.sort(key=lambda x: x["seq"])
    seq_ok = [p["seq"] for p in parsed] == list(range(1, len(parsed) + 1))
    min_lat = min(p["lat"] for p in parsed)
    max_lat = max(p["lat"] for p in parsed)
    min_lon = min(p["lon"] for p in parsed)
    max_lon = max(p["lon"] for p in parsed)
    return {
        "task_id": wf, "status": "valid", "route_id": route, "trip_count": trip_count,
        "stop_count": len(parsed), "sequence_ok": seq_ok,
        "min_lat": _q6(min_lat), "max_lat": _q6(max_lat),
        "min_lon": _q6(min_lon), "max_lon": _q6(max_lon),
        "first_stop": parsed[0]["stop_id"], "last_stop": parsed[-1]["stop_id"],
    }

def r_youtube_playlist(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["playlist_id", "videos"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    pid = _str_id(f["playlist_id"], 60)
    rows = _split_pipe(f["videos"]) if type(f.get("videos")) is str else None
    if pid is None or rows is None:
        return _bad(wf)
    total = 0
    unavailable = []
    available = 0
    for r in rows:
        parts = r.split(":")
        if len(parts) != 3:
            return _bad(wf)
        vid, dur_s, flag = parts
        vid = _str_id(vid, 40)
        dur = _to_int(dur_s, 0, 1000000)
        if vid is None or dur is None or flag not in ("A", "U"):
            return _bad(wf)
        if flag == "U":
            unavailable.append(vid)
        else:
            available += 1
            total += dur
    unavailable.sort()
    return {
        "task_id": wf, "status": "valid", "playlist_id": pid,
        "video_count": len(rows), "available_count": available,
        "unavailable_count": len(unavailable), "unavailable_ids": unavailable,
        "total_duration_sec": total,
    }

def r_patent_citations(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["patent_id", "citations"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    pid = _str_id(f["patent_id"], 40)
    rows = _split_pipe(f["citations"]) if type(f.get("citations")) is str else None
    if pid is None or rows is None:
        return _bad(wf)
    parsed = []
    seen = set()
    for r in rows:
        parts = r.split(":")
        if len(parts) != 3:
            return _bad(wf)
        cid, kind, pdate = parts
        cid = _str_id(cid, 40)
        if cid is None or kind not in ("X", "Y", "A") or _parse_date(pdate) is None:
            return _bad(wf)
        if cid in seen:
            return _bad(wf)
        seen.add(cid)
        parsed.append((cid, kind, pdate))
    parsed.sort(key=lambda x: (x[2], x[0]))
    oldest = parsed[0][2] if parsed else ""
    newest = parsed[-1][2] if parsed else ""
    kind_counts = {"A": 0, "X": 0, "Y": 0}
    for _, k, _ in parsed:
        kind_counts[k] += 1
    return {
        "task_id": wf, "status": "valid", "patent_id": pid,
        "citation_count": len(parsed), "oldest_priority_date": oldest,
        "newest_priority_date": newest, "kind_counts": kind_counts,
        "ordered_citation_ids": [p[0] for p in parsed],
    }

def r_fx_align(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["quarter", "rows"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    quarter = _str_id(f["quarter"], 10)
    rows = _split_pipe(f["rows"]) if type(f.get("rows")) is str else None
    if quarter is None or rows is None:
        return _bad(wf)
    out_rows = []
    seen = set()
    for r in rows:
        parts = r.split(":")
        if len(parts) != 3:
            return _bad(wf)
        country, local_s, rate_s = parts
        country = _str_id(country, 40)
        local = _to_decimal(local_s)
        rate = _to_decimal(rate_s)
        if country is None or local is None or rate is None or rate <= 0:
            return _bad(wf)
        if country in seen:
            return _bad(wf)
        seen.add(country)
        usd = local / rate
        out_rows.append({"country": country, "local": _q2(local), "usd": _q2(usd)})
    out_rows.sort(key=lambda x: x["country"])
    total = sum(Decimal(r["usd"]) for r in out_rows)
    return {
        "task_id": wf, "status": "valid", "quarter": quarter,
        "country_count": len(out_rows), "total_usd": _q2(total),
        "rows": out_rows,
    }

def r_appstore_changelog(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["app_id", "versions"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    app = _str_id(f["app_id"], 60)
    rows = _split_pipe(f["versions"]) if type(f.get("versions")) is str else None
    if app is None or rows is None:
        return _bad(wf)
    parsed = []
    seen = set()
    for r in rows:
        parts = r.split(":")
        # version:date:major  (version may contain dots, so split from right)
        if len(parts) < 3:
            return _bad(wf)
        ver = ":".join(parts[:-2])
        date_s = parts[-2]
        major_s = parts[-1]
        ver = _str_id(ver, 30)
        dt = _parse_date(date_s)
        major = _to_int(major_s, 0, 999999)
        if ver is None or dt is None or major is None or ver in seen:
            return _bad(wf)
        seen.add(ver)
        parsed.append({"version": ver, "date": date_s, "major": major, "d": dt})
    parsed.sort(key=lambda x: (x["date"], x["version"]))
    jumps = []
    for i in range(1, len(parsed)):
        delta = parsed[i]["major"] - parsed[i-1]["major"]
        jumps.append({"from": parsed[i-1]["version"], "to": parsed[i]["version"], "delta": delta})
    max_jump = 0
    if jumps:
        max_jump = max(j["delta"] for j in jumps)
    # cadence in days
    cadences = []
    for i in range(1, len(parsed)):
        cadences.append(_days(parsed[i]["d"]) - _days(parsed[i-1]["d"]))
    avg_cadence = 0
    if cadences:
        avg_cadence = sum(cadences) // len(cadences)
    return {
        "task_id": wf, "status": "valid", "app_id": app,
        "release_count": len(parsed), "max_major_jump": max_jump,
        "avg_cadence_days": avg_cadence,
        "jumps": jumps,
    }

def r_dns_spf(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["domain", "txt_records", "vendor_map"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    domain = _str_id(f["domain"], 80)
    txt = _split_pipe(f["txt_records"]) if type(f.get("txt_records")) is str else None
    vmap = _split_pipe(f["vendor_map"]) if type(f.get("vendor_map")) is str else None
    if domain is None or txt is None or vmap is None:
        return _bad(wf)
    vendors = {}
    for vm in vmap:
        parts = vm.split("=")
        if len(parts) != 2:
            return _bad(wf)
        token, vendor = parts[0], parts[1]
        token = _str_id(token, 80)
        vendor = _str_id(vendor, 80)
        if token is None or vendor is None:
            return _bad(wf)
        vendors[token] = vendor
    matched = []
    seen = set()
    for rec in txt:
        rec = rec.strip()
        if not rec:
            return _bad(wf)
        for token in sorted(vendors.keys()):
            if token in rec and vendors[token] not in seen:
                seen.add(vendors[token])
                matched.append(vendors[token])
    matched.sort()
    return {
        "task_id": wf, "status": "valid", "domain": domain,
        "record_count": len(txt), "vendor_count": len(matched),
        "vendors": matched,
    }

def r_axe_rollup(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["site_id", "violations"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    site = _str_id(f["site_id"], 60)
    rows = _split_pipe(f["violations"]) if type(f.get("violations")) is str else None
    if site is None or rows is None:
        return _bad(wf)
    crit_counts: dict[str, int] = {}
    selectors = set()
    total = 0
    for r in rows:
        parts = r.split(":")
        if len(parts) != 4:
            return _bad(wf)
        page, criterion, selector, impact = parts
        page = _str_id(page, 80)
        criterion = _str_id(criterion, 40)
        selector = _str_id(selector, 120)
        if page is None or criterion is None or selector is None or impact not in ("minor", "moderate", "serious", "critical"):
            return _bad(wf)
        total += 1
        crit_counts[criterion] = crit_counts.get(criterion, 0) + 1
        selectors.add(f"{page}::{selector}")
    crit_rows = [{"criterion": k, "count": crit_counts[k]} for k in sorted(crit_counts.keys())]
    return {
        "task_id": wf, "status": "valid", "site_id": site,
        "violation_count": total, "unique_selector_count": len(selectors),
        "criteria": crit_rows,
    }

def r_broken_anchor(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["crawl_id", "checks"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    cid = _str_id(f["crawl_id"], 60)
    rows = _split_pipe(f["checks"]) if type(f.get("checks")) is str else None
    if cid is None or rows is None:
        return _bad(wf)
    dead_pages = []
    bad_anchors = []
    ok = 0
    for r in rows:
        parts = r.split(":")
        if len(parts) < 4:
            return _bad(wf)
        url = ":".join(parts[:-2])
        status_s = parts[-2]
        anchor = parts[-1]
        url = _str_id(url, 120)
        status = _to_int(status_s, 100, 599)
        anchor = _str_id(anchor, 80)
        if url is None or status is None or anchor is None:
            return _bad(wf)
        if status >= 400:
            dead_pages.append(url)
        elif anchor == "missing":
            bad_anchors.append(url)
        else:
            ok += 1
    dead_pages = sorted(set(dead_pages))
    bad_anchors = sorted(set(bad_anchors))
    return {
        "task_id": wf, "status": "valid", "crawl_id": cid,
        "check_count": len(rows), "ok_count": ok,
        "dead_page_count": len(dead_pages), "bad_anchor_count": len(bad_anchors),
        "dead_pages": dead_pages, "bad_anchors": bad_anchors,
    }

def r_hindex(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["author_id", "citations"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    aid = _str_id(f["author_id"], 60)
    rows = _split_pipe(f["citations"]) if type(f.get("citations")) is str else None
    if aid is None or rows is None:
        return _bad(wf)
    cites = []
    for r in rows:
        parts = r.split(":")
        if len(parts) != 2:
            return _bad(wf)
        paper, c_s = parts
        paper = _str_id(paper, 60)
        c = _to_int(c_s, 0, 1000000)
        if paper is None or c is None:
            return _bad(wf)
        cites.append(c)
    cites.sort(reverse=True)
    h = 0
    for i, c in enumerate(cites, start=1):
        if c >= i:
            h = i
        else:
            break
    g = 0
    cum = 0
    for i, c in enumerate(cites, start=1):
        cum += c
        if cum >= i * i:
            g = i
    i10 = sum(1 for c in cites if c >= 10)
    return {
        "task_id": wf, "status": "valid", "author_id": aid,
        "paper_count": len(cites), "h_index": h, "g_index": g,
        "i10_index": i10, "total_citations": sum(cites),
    }

def r_price_history(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["product_id", "prices"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    pid = _str_id(f["product_id"], 60)
    rows = _split_pipe(f["prices"]) if type(f.get("prices")) is str else None
    if pid is None or rows is None:
        return _bad(wf)
    parsed = []
    for r in rows:
        parts = r.split(":")
        if len(parts) != 2:
            return _bad(wf)
        ds, ps = parts
        if _parse_date(ds) is None:
            return _bad(wf)
        p = _to_decimal(ps)
        if p is None or p < 0:
            return _bad(wf)
        parsed.append((ds, p))
    parsed.sort(key=lambda x: x[0])
    prices = [p for _, p in parsed]
    all_time_low = min(prices)
    last_30 = prices[-30:] if len(prices) >= 30 else prices[:]
    mean_30 = sum(last_30) / Decimal(len(last_30))
    current = prices[-1]
    deal_pct = Decimal("0")
    if mean_30 > 0:
        deal_pct = ((mean_30 - current) / mean_30) * Decimal("100")
    is_deal = current <= all_time_low
    return {
        "task_id": wf, "status": "valid", "product_id": pid,
        "point_count": len(parsed), "all_time_low": _q2(all_time_low),
        "mean_30d": _q2(mean_30), "current_price": _q2(current),
        "deal_pct": _q2(deal_pct), "is_all_time_low": is_deal,
    }

def r_vinyl_sides(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["album_id", "side_cap_sec", "tracks"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    album = _str_id(f["album_id"], 60)
    cap = _to_int(f["side_cap_sec"], 60, 3600)
    rows = _split_pipe(f["tracks"]) if type(f.get("tracks")) is str else None
    if album is None or cap is None or rows is None:
        return _bad(wf)
    tracks = []
    for r in rows:
        parts = r.split(":")
        if len(parts) != 2:
            return _bad(wf)
        name, dur_s = parts
        name = _str_id(name, 60)
        dur = _to_int(dur_s, 1, 3600)
        if name is None or dur is None:
            return _bad(wf)
        tracks.append({"track": name, "sec": dur})
    side_a = []
    side_b = []
    a_total = 0
    b_total = 0
    for t in tracks:
        if a_total + t["sec"] <= cap:
            side_a.append(t["track"])
            a_total += t["sec"]
        else:
            side_b.append(t["track"])
            b_total += t["sec"]
    fits = b_total <= cap
    return {
        "task_id": wf, "status": "valid", "album_id": album,
        "side_cap_sec": cap, "side_a": side_a, "side_b": side_b,
        "side_a_sec": a_total, "side_b_sec": b_total,
        "fits_cap": fits, "gap_sec": cap - b_total if fits else b_total - cap,
    }

def r_dj_camelot(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["crate_id", "tracks"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    cid = _str_id(f["crate_id"], 60)
    rows = _split_pipe(f["tracks"]) if type(f.get("tracks")) is str else None
    if cid is None or rows is None:
        return _bad(wf)
    parsed = []
    seen = set()
    for r in rows:
        parts = r.split(":")
        if len(parts) != 3:
            return _bad(wf)
        tid, bpm_s, camelot = parts
        tid = _str_id(tid, 60)
        bpm = _to_int(bpm_s, 40, 300)
        camelot = _str_id(camelot, 4)
        if tid is None or bpm is None or camelot is None or tid in seen:
            return _bad(wf)
        # validate camelot like 8A
        if len(camelot) < 2:
            return _bad(wf)
        num_part = camelot[:-1]
        letter = camelot[-1]
        num = _to_int(num_part, 1, 12)
        if num is None or letter not in ("A", "B"):
            return _bad(wf)
        seen.add(tid)
        parsed.append({"track": tid, "bpm": bpm, "camelot": camelot, "num": num, "letter": letter})
    # transitions: smooth if same, adjacent number same letter, or same number different letter
    transitions = []
    smooth_count = 0
    for i in range(1, len(parsed)):
        a = parsed[i-1]
        b = parsed[i]
        same = a["camelot"] == b["camelot"]
        adj = (a["letter"] == b["letter"] and (abs(a["num"] - b["num"]) in (1, 11)))
        rel = (a["num"] == b["num"] and a["letter"] != b["letter"])
        smooth = same or adj or rel
        if smooth:
            smooth_count += 1
        transitions.append({"from": a["track"], "to": b["track"], "smooth": smooth})
    return {
        "task_id": wf, "status": "valid", "crate_id": cid,
        "track_count": len(parsed), "smooth_count": smooth_count,
        "rough_count": len(transitions) - smooth_count,
        "transitions": transitions,
    }

NOTE_ORDER = {"C":0,"D":2,"E":4,"F":5,"G":7,"A":9,"B":11}

def _note_midi(name: str) -> int | None:
    # format like C4, F#3, Bb4
    if type(name) is not str or len(name) < 2 or len(name) > 4:
        return None
    letter = name[0]
    if letter not in NOTE_ORDER:
        return None
    rest = name[1:]
    accidental = 0
    if rest and rest[0] in ("#", "b"):
        accidental = 1 if rest[0] == "#" else -1
        rest = rest[1:]
    if not rest or not _is_int_str(rest):
        return None
    octave = int(rest)
    if octave < 0 or octave > 9:
        return None
    midi = (octave + 1) * 12 + NOTE_ORDER[letter] + accidental
    if midi < 0 or midi > 127:
        return None
    return midi

VOICE_RANGES = {
    "S": (60, 81),  # C4-A5
    "A": (55, 76),  # G3-E5
    "T": (48, 69),  # C3-A4
    "B": (40, 64),  # E2-E4
}

def r_choir_range(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["piece_id", "notes"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    pid = _str_id(f["piece_id"], 60)
    rows = _split_pipe(f["notes"]) if type(f.get("notes")) is str else None
    if pid is None or rows is None:
        return _bad(wf)
    per_voice: dict[str, list[int]] = {"S":[], "A":[], "T":[], "B":[]}
    for r in rows:
        parts = r.split(":")
        if len(parts) != 2:
            return _bad(wf)
        voice, note = parts
        if voice not in per_voice:
            return _bad(wf)
        midi = _note_midi(note)
        if midi is None:
            return _bad(wf)
        per_voice[voice].append(midi)
    summary = []
    out_of_range = 0
    max_leap = 0
    for v in ["S", "A", "T", "B"]:
        mids = per_voice[v]
        lo, hi = VOICE_RANGES[v]
        oor = sum(1 for m in mids if m < lo or m > hi)
        out_of_range += oor
        leap = 0
        for i in range(1, len(mids)):
            d = abs(mids[i] - mids[i-1])
            if d > leap:
                leap = d
        if leap > max_leap:
            max_leap = leap
        summary.append({
            "voice": v, "count": len(mids),
            "min_midi": min(mids) if mids else None,
            "max_midi": max(mids) if mids else None,
            "out_of_range": oor, "max_leap": leap,
        })
    return {
        "task_id": wf, "status": "valid", "piece_id": pid,
        "note_count": len(rows), "out_of_range_count": out_of_range,
        "max_leap_semitones": max_leap, "voices": summary,
    }

def r_temperament(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["root_hz", "ratios"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    root = _to_decimal(f["root_hz"])
    rows = _split_pipe(f["ratios"]) if type(f.get("ratios")) is str else None
    if root is None or root <= 0 or rows is None:
        return _bad(wf)
    out = []
    for r in rows:
        parts = r.split(":")
        if len(parts) != 3:
            return _bad(wf)
        name, num_s, den_s = parts
        name = _str_id(name, 30)
        num = _to_int(num_s, 1, 1000)
        den = _to_int(den_s, 1, 1000)
        if name is None or num is None or den is None:
            return _bad(wf)
        ji = root * Decimal(num) / Decimal(den)
        # nearest 12-TET semitone above root: k = round(12*log2(ji/root))
        ratio = Decimal(num) / Decimal(den)
        # cents for ji
        ji_cents = Decimal(str(1200 * math.log2(float(ratio))))
        k = int(Decimal(str(round(float(ji_cents / 100)))) )  # semitone index
        tet = root * (Decimal(2) ** (Decimal(k) / Decimal(12)))
        # more precise tet cents
        tet_cents = Decimal(k) * Decimal(100)
        error_cents = ji_cents - tet_cents
        out.append({
            "interval": name, "ji_hz": _q4(ji), "tet_hz": _q4(tet),
            "tet_semitone": k, "error_cents": _q4(error_cents),
        })
    return {
        "task_id": wf, "status": "valid", "root_hz": _q4(root),
        "row_count": len(out), "rows": out,
    }

def r_royalty_split(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["song_id", "writers"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    song = _str_id(f["song_id"], 60)
    rows = _split_pipe(f["writers"]) if type(f.get("writers")) is str else None
    if song is None or rows is None:
        return _bad(wf)
    parsed = []
    lyric_sum = Decimal("0")
    music_sum = Decimal("0")
    seen = set()
    for r in rows:
        parts = r.split(":")
        if len(parts) != 3:
            return _bad(wf)
        name, l_s, m_s = parts
        name = _str_id(name, 60)
        l = _to_decimal(l_s)
        m = _to_decimal(m_s)
        if name is None or l is None or m is None or l < 0 or m < 0 or name in seen:
            return _bad(wf)
        seen.add(name)
        lyric_sum += l
        music_sum += m
        parsed.append({"writer": name, "lyrics_pct": _q2(l), "music_pct": _q2(m)})
    parsed.sort(key=lambda x: x["writer"])
    ok = (lyric_sum == Decimal("100") and music_sum == Decimal("100"))
    return {
        "task_id": wf, "status": "valid", "song_id": song,
        "writer_count": len(parsed), "lyrics_total": _q2(lyric_sum),
        "music_total": _q2(music_sum), "ties_out": ok,
        "writers": parsed,
    }

def r_rehearsal_split(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["session_id", "room_cents", "gear_cents", "attendees"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    sid = _str_id(f["session_id"], 60)
    room = _to_int(f["room_cents"], 0, 100000000)
    gear = _to_int(f["gear_cents"], 0, 100000000)
    rows = _split_pipe(f["attendees"]) if type(f.get("attendees")) is str else None
    if sid is None or room is None or gear is None or rows is None:
        return _bad(wf)
    names = []
    seen = set()
    for r in rows:
        name = _str_id(r, 60)
        if name is None or name in seen:
            return _bad(wf)
        seen.add(name)
        names.append(name)
    names.sort()
    n = len(names)
    total = room + gear
    base = total // n
    rem = total % n
    shares = []
    for i, name in enumerate(names):
        share = base + (1 if i < rem else 0)
        shares.append({"member": name, "cents": share})
    return {
        "task_id": wf, "status": "valid", "session_id": sid,
        "total_cents": total, "member_count": n,
        "base_cents": base, "remainder_cents": rem,
        "shares": shares,
    }

def r_camera_panorama(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["sensor_w_mm", "sensor_h_mm", "focal_mm", "fov_h_deg", "fov_v_deg", "overlap_pct"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    sw = _to_decimal(f["sensor_w_mm"])
    sh = _to_decimal(f["sensor_h_mm"])
    fl = _to_decimal(f["focal_mm"])
    fov_h = _to_decimal(f["fov_h_deg"])
    fov_v = _to_decimal(f["fov_v_deg"])
    overlap = _to_decimal(f["overlap_pct"])
    if None in (sw, sh, fl, fov_h, fov_v, overlap):
        return _bad(wf)
    assert sw is not None and sh is not None and fl is not None and fov_h is not None and fov_v is not None and overlap is not None
    if sw <= 0 or sh <= 0 or fl <= 0 or fov_h <= 0 or fov_v <= 0 or overlap < 0 or overlap >= 100:
        return _bad(wf)
    # frame FOV from sensor and focal length: 2*atan(sensor/(2*focal)) in degrees
    frame_h = Decimal(str(math.degrees(2 * math.atan(float(sw / (2 * fl))))))
    frame_v = Decimal(str(math.degrees(2 * math.atan(float(sh / (2 * fl))))))
    step_h = frame_h * (Decimal(1) - overlap / Decimal(100))
    step_v = frame_v * (Decimal(1) - overlap / Decimal(100))
    if step_h <= 0 or step_v <= 0:
        return _bad(wf)
    cols = 1 if fov_h <= frame_h else int(math.ceil(float((fov_h - frame_h) / step_h))) + 1
    rows = 1 if fov_v <= frame_v else int(math.ceil(float((fov_v - frame_v) / step_v))) + 1
    return {
        "task_id": wf, "status": "valid",
        "frame_h_deg": _q4(frame_h), "frame_v_deg": _q4(frame_v),
        "step_h_deg": _q4(step_h), "step_v_deg": _q4(step_v),
        "cols": cols, "rows": rows, "total_shots": cols * rows,
    }

def r_astro_mosaic(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["sensor_px_w", "sensor_px_h", "pixel_um", "focal_mm", "target_w_deg", "target_h_deg", "overlap_pct"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    pxw = _to_int(f["sensor_px_w"], 1, 100000)
    pxh = _to_int(f["sensor_px_h"], 1, 100000)
    pix = _to_decimal(f["pixel_um"])
    fl = _to_decimal(f["focal_mm"])
    tw = _to_decimal(f["target_w_deg"])
    th = _to_decimal(f["target_h_deg"])
    ov = _to_decimal(f["overlap_pct"])
    if None in (pxw, pxh, pix, fl, tw, th, ov):
        return _bad(wf)
    assert pxw is not None and pxh is not None and pix is not None and fl is not None and tw is not None and th is not None and ov is not None
    if pix <= 0 or fl <= 0 or tw <= 0 or th <= 0 or ov < 0 or ov >= 100:
        return _bad(wf)
    # FOV degrees = 2*atan((px*pixel_um/1000)/2 / focal_mm) in degrees
    sensor_w_mm = Decimal(pxw) * pix / Decimal(1000)
    sensor_h_mm = Decimal(pxh) * pix / Decimal(1000)
    fov_w = Decimal(str(math.degrees(2 * math.atan(float(sensor_w_mm / (2 * fl))))))
    fov_h = Decimal(str(math.degrees(2 * math.atan(float(sensor_h_mm / (2 * fl))))))
    step_w = fov_w * (Decimal(1) - ov / Decimal(100))
    step_h = fov_h * (Decimal(1) - ov / Decimal(100))
    if step_w <= 0 or step_h <= 0:
        return _bad(wf)
    cols = 1 if tw <= fov_w else int(math.ceil(float((tw - fov_w) / step_w))) + 1
    rows = 1 if th <= fov_h else int(math.ceil(float((th - fov_h) / step_h))) + 1
    return {
        "task_id": wf, "status": "valid",
        "fov_w_deg": _q4(fov_w), "fov_h_deg": _q4(fov_h),
        "cols": cols, "rows": rows, "panels": cols * rows,
    }

def r_chess_tpr(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["player_id", "results"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    pid = _str_id(f["player_id"], 60)
    rows = _split_pipe(f["results"]) if type(f.get("results")) is str else None
    if pid is None or rows is None:
        return _bad(wf)
    total_score = Decimal("0")
    opp_sum = 0
    games = 0
    w = d = l = 0
    for r in rows:
        parts = r.split(":")
        if len(parts) != 2:
            return _bad(wf)
        opp_s, res = parts
        opp = _to_int(opp_s, 100, 4000)
        if opp is None or res not in ("W", "D", "L"):
            return _bad(wf)
        games += 1
        opp_sum += opp
        if res == "W":
            total_score += Decimal("1")
            w += 1
        elif res == "D":
            total_score += Decimal("0.5")
            d += 1
        else:
            l += 1
    if games == 0:
        return _bad(wf)
    avg_opp = Decimal(opp_sum) / Decimal(games)
    score_pct = total_score / Decimal(games)
    # FIDE performance rating approximation
    # if 100% or 0%, clamp
    if score_pct >= Decimal("1"):
        tpr = avg_opp + Decimal("400")
    elif score_pct <= Decimal("0"):
        tpr = avg_opp - Decimal("400")
    else:
        # dp = -400 * log10(1/p - 1)
        p = float(score_pct)
        dp = -400.0 * math.log10(1.0/p - 1.0)
        tpr = avg_opp + Decimal(str(dp))
    return {
        "task_id": wf, "status": "valid", "player_id": pid,
        "games": games, "wins": w, "draws": d, "losses": l,
        "score": _q2(total_score), "avg_opp": _q2(avg_opp),
        "performance_rating": _q2(tpr),
    }

def r_mtg_mana(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    req = ["deck_id", "deck_size", "lands", "pip_cards", "draw_by_turn"]
    miss = [k for k in req if k not in f]
    if miss:
        return _need(wf, miss)
    did = _str_id(f["deck_id"], 60)
    deck = _to_int(f["deck_size"], 40, 120)
    lands = _to_int(f["lands"], 0, 120)
    pip_cards = _to_int(f["pip_cards"], 0, 120)
    turn = _to_int(f["draw_by_turn"], 1, 20)
    if None in (did, deck, lands, pip_cards, turn):
        return _bad(wf)
    assert did is not None and deck is not None and lands is not None and pip_cards is not None and turn is not None
    if lands > deck or pip_cards > deck:
        return _bad(wf)
    # probability of drawing at least 1 land by turn N: draw 7 + (turn-1) cards
    draw = 7 + (turn - 1)
    if draw > deck:
        draw = deck
    # hypergeometric P(X>=1) = 1 - C(deck-lands, draw)/C(deck, draw)
    def comb(n: int, k: int) -> Decimal:
        if k < 0 or k > n:
            return Decimal(0)
        k = min(k, n - k)
        num = 1
        den = 1
        for i in range(1, k + 1):
            num *= (n - (k - i))
            den *= i
        return Decimal(num) / Decimal(den)
    nonlands = deck - lands
    p_no_land = comb(nonlands, draw) / comb(deck, draw) if comb(deck, draw) != 0 else Decimal(0)
    p_at_least_one = Decimal(1) - p_no_land
    # odds of drawing at least 1 pip card in opening 7
    nonpip = deck - pip_cards
    p_no_pip7 = comb(nonpip, 7) / comb(deck, 7) if comb(deck, 7) != 0 else Decimal(0)
    p_pip7 = Decimal(1) - p_no_pip7
    return {
        "task_id": wf, "status": "valid", "deck_id": did,
        "deck_size": deck, "lands": lands, "pip_cards": pip_cards,
        "draw_by_turn": turn, "cards_seen": draw,
        "p_at_least_one_land": _q6(p_at_least_one),
        "p_at_least_one_pip_opening7": _q6(p_pip7),
    }


HANDLERS = {
    "ops-web-transit-gtfs-stop-audit": r_transit_gtfs,
    "ops-web-youtube-playlist-meta-csv": r_youtube_playlist,
    "ops-web-patent-citation-backward": r_patent_citations,
    "ops-web-currency-ecb-csv-align": r_fx_align,
    "ops-web-appstore-changelog-diff": r_appstore_changelog,
    "ops-web-dns-txt-spf-vendor-map": r_dns_spf,
    "ops-web-accessibility-axe-rollup": r_axe_rollup,
    "ops-web-broken-anchor-external": r_broken_anchor,
    "ops-web-academic-hindex-calc": r_hindex,
    "ops-web-price-history-drop-alert": r_price_history,
    "ops-hobby-vinyl-record-side-fit": r_vinyl_sides,
    "ops-hobby-dj-harmonic-camelot": r_dj_camelot,
    "ops-hobby-choir-part-range-check": r_choir_range,
    "ops-hobby-equal-vs-just-cents": r_temperament,
    "ops-hobby-song-royalty-split-sheet": r_royalty_split,
    "ops-hobby-rehearsal-room-split": r_rehearsal_split,
    "ops-hobby-camera-dof-panorama": r_camera_panorama,
    "ops-hobby-astro-mosaic-framing": r_astro_mosaic,
    "ops-hobby-chess-elo-perf-rating": r_chess_tpr,
    "ops-hobby-mtg-commander-mana": r_mtg_mana,
}

def _check_envelope(wf: str, payload: Any) -> dict[str, Any] | None:
    if type(payload) is not dict:
        return _bad(wf, "bad_shape")
    return None

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload)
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
