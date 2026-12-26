#!/usr/bin/env python3
"""Clean-room independent verifier for ops-office-comms-ext-d."""
from __future__ import annotations

import argparse
import json
import math
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path
from typing import Any

TITLE_TO_WF = {
    "Transit GTFS stops/trips/stop_times CSVs to sequence & coordinate QA": "ops-web-transit-gtfs-stop-audit",
    "Saved YouTube playlist metadata JSON to unavailable IDs & duration CSV": "ops-web-youtube-playlist-meta-csv",
    "Granted patent metadata JSON list to citation DAG & priority-date CSV": "ops-web-patent-citation-backward",
    "Multi-country economic CSV + daily ECB FX rates to USD/EUR quarterly CSV": "ops-web-currency-ecb-csv-align",
    "App Store / Play version history JSON to release cadence & jump CSV": "ops-web-appstore-changelog-diff",
    "Company domain TXT SPF records JSON + ESP lookup table to SaaS stack CSV": "ops-web-dns-txt-spf-vendor-map",
    "Multi-page axe-core JSON dumps to WCAG criterion & unique-selector CSV": "ops-web-accessibility-axe-rollup",
    "Crawled external URL#fragment check JSON to dead-page vs bad-anchor CSV": "ops-web-broken-anchor-external",
    "Author publication citation-count CSV to exact h-index, g-index & i10": "ops-web-academic-hindex-calc",
    "Product daily price history CSV to all-time low, 30d mean & true deal %": "ops-web-price-history-drop-alert",
    "Album track durations CSV + 22-min LP side cap to Side A/B order & gap": "ops-hobby-vinyl-record-side-fit",
    "DJ crate CSV (BPM, musical key) to Camelot codes & smooth set transitions": "ops-hobby-dj-harmonic-camelot",
    "SATB vocal MusicXML note pitch dump to voice-part range & leap audit": "ops-hobby-choir-part-range-check",
    "Root Hz + Just Intonation ratio table to 12-TET vs JI cent-error CSV": "ops-hobby-equal-vs-just-cents",
    "Co-writer song split sheet CSV to exact 100.00% lyrics/music tie-out": "ops-hobby-song-royalty-split-sheet",
    "Band studio rental, PA gear & attendance CSV to per-member cent settle": "ops-hobby-rehearsal-room-split",
    "Sensor WxH mm, lens focal mm, target FOV & 30% overlap to pano shot grid": "ops-hobby-camera-dof-panorama",
    "Camera sensor pixels, telescope mm & target deg box to RA/Dec mosaic": "ops-hobby-astro-mosaic-framing",
    "Tournament opponent ratings + W/D/L results CSV to FIDE TPR & delta": "ops-hobby-chess-elo-perf-rating",
    "TCG 60/99-card decklist CSV (pip counts, lands) to turn-N mana odds JSON": "ops-hobby-mtg-commander-mana",
}

WF_REQ = {
    "ops-web-transit-gtfs-stop-audit": ["route_id","stop_rows","trip_count"],
    "ops-web-youtube-playlist-meta-csv": ["playlist_id","videos"],
    "ops-web-patent-citation-backward": ["patent_id","citations"],
    "ops-web-currency-ecb-csv-align": ["quarter","rows"],
    "ops-web-appstore-changelog-diff": ["app_id","versions"],
    "ops-web-dns-txt-spf-vendor-map": ["domain","txt_records","vendor_map"],
    "ops-web-accessibility-axe-rollup": ["site_id","violations"],
    "ops-web-broken-anchor-external": ["crawl_id","checks"],
    "ops-web-academic-hindex-calc": ["author_id","citations"],
    "ops-web-price-history-drop-alert": ["product_id","prices"],
    "ops-hobby-vinyl-record-side-fit": ["album_id","side_cap_sec","tracks"],
    "ops-hobby-dj-harmonic-camelot": ["crate_id","tracks"],
    "ops-hobby-choir-part-range-check": ["piece_id","notes"],
    "ops-hobby-equal-vs-just-cents": ["root_hz","ratios"],
    "ops-hobby-song-royalty-split-sheet": ["song_id","writers"],
    "ops-hobby-rehearsal-room-split": ["session_id","room_cents","gear_cents","attendees"],
    "ops-hobby-camera-dof-panorama": ["sensor_w_mm","sensor_h_mm","focal_mm","fov_h_deg","fov_v_deg","overlap_pct"],
    "ops-hobby-astro-mosaic-framing": ["sensor_px_w","sensor_px_h","pixel_um","focal_mm","target_w_deg","target_h_deg","overlap_pct"],
    "ops-hobby-chess-elo-perf-rating": ["player_id","results"],
    "ops-hobby-mtg-commander-mana": ["deck_id","deck_size","lands","pip_cards","draw_by_turn"],
}

def _dup_guard(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    d: dict[str, Any] = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate key")
        d[k] = v
    return d

def _const_guard(tok: str) -> Any:
    raise ValueError("bad const")

def _jload(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_dup_guard, parse_constant=_const_guard)

def _deep_eq(x: Any, y: Any) -> bool:
    if type(x) is not type(y):
        return False
    if isinstance(x, dict):
        if x.keys() != y.keys():
            return False
        return all(_deep_eq(x[k], y[k]) for k in x)
    if isinstance(x, list):
        if len(x) != len(y):
            return False
        return all(_deep_eq(a, b) for a, b in zip(x, y))
    return x == y

def _only_digits(s: str) -> bool:
    return len(s) > 0 and all(ch >= "0" and ch <= "9" for ch in s)

def _is_int_text(s: str) -> bool:
    if type(s) is not str or s == "":
        return False
    if s.startswith("-"):
        return len(s) > 1 and _only_digits(s[1:])
    return _only_digits(s)

def _to_dec(v: Any) -> Decimal | None:
    if type(v) is int:
        return Decimal(v)
    if type(v) is str and v:
        try:
            d = Decimal(v)
        except Exception:
            return None
        if d.is_finite():
            return d
    if type(v) is float and math.isfinite(v):
        return Decimal(str(v))
    return None

def _q(v: Decimal, places: str) -> str:
    return str(v.quantize(Decimal(places), rounding=ROUND_HALF_EVEN))

def _d2(v: Decimal) -> str:
    return _q(v, "0.01")
def _d4(v: Decimal) -> str:
    return _q(v, "0.0001")
def _d6(v: Decimal) -> str:
    return _q(v, "0.000001")

def _clean_str(v: Any, cap: int = 120) -> str | None:
    if type(v) is not str:
        return None
    if not v or len(v) > cap or v.strip() != v:
        return None
    for ch in v:
        o = ord(ch)
        if o < 32 or o == 127:
            return None
    return v

def _to_int(v: Any, lo: int, hi: int) -> int | None:
    if type(v) is int:
        n = v
    elif type(v) is str and _is_int_text(v):
        n = int(v)
    else:
        return None
    return n if lo <= n <= hi else None

def _bar_split(s: str) -> list[str] | None:
    if not isinstance(s, str):
        return None
    if s == "" or len(s) > 5000:
        return None
    out = s.split("|")
    for piece in out:
        if piece == "":
            return None
    return out

def _parse_iso_date(s: str) -> tuple[int,int,int] | None:
    if type(s) is not str or len(s) != 10:
        return None
    if s[4] != "-" or s[7] != "-":
        return None
    y, m, d = s[:4], s[5:7], s[8:]
    if not (_only_digits(y) and _only_digits(m) and _only_digits(d)):
        return None
    yi, mi, di = int(y), int(m), int(d)
    if yi < 1900 or yi > 2100 or mi < 1 or mi > 12 or di < 1 or di > 31:
        return None
    if mi in (4,6,9,11) and di > 30:
        return None
    if mi == 2:
        leap = (yi % 4 == 0 and (yi % 100 != 0 or yi % 400 == 0))
        if di > (29 if leap else 28):
            return None
    return (yi, mi, di)

def _rata_die(d: tuple[int,int,int]) -> int:
    y, m, day = d
    yy = y
    mm = m
    if mm < 3:
        yy = yy - 1
        mm = mm + 12
    return 365*yy + yy//4 - yy//100 + yy//400 + (153*mm - 457)//5 + day - 306

def _need(wf: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}

def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}

# ---- independent renderers (distinct structure from render.py) ----

def v_transit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed = ["route_id","stop_rows","trip_count"]
    miss = [k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    route = _clean_str(f["route_id"], 40)
    trip_count = _to_int(f["trip_count"], 0, 100000)
    rows = _bar_split(f["stop_rows"]) if isinstance(f.get("stop_rows"), str) else None
    if route is None or trip_count is None or rows is None:
        return _bad(wf)
    items = []
    seqs = set()
    for row in rows:
        bits = row.split(":")
        if len(bits) != 4: return _bad(wf)
        sid = _clean_str(bits[0], 40)
        seq = _to_int(bits[1], 1, 100000)
        lat = _to_dec(bits[2]); lon = _to_dec(bits[3])
        if sid is None or seq is None or lat is None or lon is None: return _bad(wf)
        if seq in seqs: return _bad(wf)
        if lat < Decimal("-90") or lat > Decimal("90") or lon < Decimal("-180") or lon > Decimal("180"):
            return _bad(wf)
        seqs.add(seq)
        items.append((seq, sid, lat, lon))
    items.sort(key=lambda x: x[0])
    seq_ok = [x[0] for x in items] == list(range(1, len(items)+1))
    lats = [x[2] for x in items]
    lons = [x[3] for x in items]
    return {"task_id":wf,"status":"valid","route_id":route,"trip_count":trip_count,
            "stop_count":len(items),"sequence_ok":seq_ok,
            "min_lat":_d6(min(lats)),"max_lat":_d6(max(lats)),
            "min_lon":_d6(min(lons)),"max_lon":_d6(max(lons)),
            "first_stop":items[0][1],"last_stop":items[-1][1]}

def v_youtube(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["playlist_id","videos"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    pid=_clean_str(f["playlist_id"],60)
    rows=_bar_split(f["videos"]) if isinstance(f.get("videos"), str) else None
    if pid is None or rows is None: return _bad(wf)
    total=0; unavail=[]; avail=0
    for row in rows:
        bits=row.split(":")
        if len(bits)!=3: return _bad(wf)
        vid=_clean_str(bits[0],40); dur=_to_int(bits[1],0,1000000); flag=bits[2]
        if vid is None or dur is None or flag not in ("A","U"): return _bad(wf)
        if flag=="U": unavail.append(vid)
        else: avail+=1; total+=dur
    unavail.sort()
    return {"task_id":wf,"status":"valid","playlist_id":pid,"video_count":len(rows),
            "available_count":avail,"unavailable_count":len(unavail),
            "unavailable_ids":unavail,"total_duration_sec":total}

def v_patent(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["patent_id","citations"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    pid=_clean_str(f["patent_id"],40)
    rows=_bar_split(f["citations"]) if isinstance(f.get("citations"), str) else None
    if pid is None or rows is None: return _bad(wf)
    items=[]; seen=set()
    for row in rows:
        bits=row.split(":")
        if len(bits)!=3: return _bad(wf)
        cid=_clean_str(bits[0],40); kind=bits[1]; pdate=bits[2]
        if cid is None or kind not in ("X","Y","A") or _parse_iso_date(pdate) is None: return _bad(wf)
        if cid in seen: return _bad(wf)
        seen.add(cid); items.append((pdate,cid,kind))
    items.sort(key=lambda x:(x[0],x[1]))
    counts={"A":0,"X":0,"Y":0}
    for _,_,k in items: counts[k]+=1
    return {"task_id":wf,"status":"valid","patent_id":pid,"citation_count":len(items),
            "oldest_priority_date":items[0][0] if items else "",
            "newest_priority_date":items[-1][0] if items else "",
            "kind_counts":counts,"ordered_citation_ids":[x[1] for x in items]}

def v_fx(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["quarter","rows"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    quarter=_clean_str(f["quarter"],10)
    rows=_bar_split(f["rows"]) if isinstance(f.get("rows"), str) else None
    if quarter is None or rows is None: return _bad(wf)
    out=[]; seen=set()
    for row in rows:
        bits=row.split(":")
        if len(bits)!=3: return _bad(wf)
        country=_clean_str(bits[0],40); local=_to_dec(bits[1]); rate=_to_dec(bits[2])
        if country is None or local is None or rate is None or rate <= 0: return _bad(wf)
        if country in seen: return _bad(wf)
        seen.add(country)
        usd = local / rate
        out.append((country, _d2(local), _d2(usd)))
    out.sort(key=lambda x:x[0])
    total = sum(Decimal(x[2]) for x in out)
    return {"task_id":wf,"status":"valid","quarter":quarter,"country_count":len(out),
            "total_usd":_d2(total),"rows":[{"country":c,"local":l,"usd":u} for c,l,u in out]}

def v_appstore(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["app_id","versions"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    app=_clean_str(f["app_id"],60)
    rows=_bar_split(f["versions"]) if isinstance(f.get("versions"), str) else None
    if app is None or rows is None: return _bad(wf)
    parsed=[]; seen=set()
    for row in rows:
        bits=row.split(":")
        if len(bits) < 3: return _bad(wf)
        ver=":".join(bits[:-2]); date_s=bits[-2]; major_s=bits[-1]
        ver=_clean_str(ver,30); dt=_parse_iso_date(date_s); major=_to_int(major_s,0,999999)
        if ver is None or dt is None or major is None or ver in seen: return _bad(wf)
        seen.add(ver); parsed.append({"version":ver,"date":date_s,"major":major,"d":dt})
    parsed.sort(key=lambda x:(x["date"],x["version"]))
    jumps=[]
    for i in range(1,len(parsed)):
        jumps.append({"from":parsed[i-1]["version"],"to":parsed[i]["version"],"delta":parsed[i]["major"]-parsed[i-1]["major"]})
    max_jump = max((j["delta"] for j in jumps), default=0)
    cads=[]
    for i in range(1,len(parsed)):
        cads.append(_rata_die(parsed[i]["d"]) - _rata_die(parsed[i-1]["d"]))
    avg = (sum(cads)//len(cads)) if cads else 0
    return {"task_id":wf,"status":"valid","app_id":app,"release_count":len(parsed),
            "max_major_jump":max_jump,"avg_cadence_days":avg,"jumps":jumps}

def v_dns(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["domain","txt_records","vendor_map"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    domain=_clean_str(f["domain"],80)
    txt=_bar_split(f["txt_records"]) if isinstance(f.get("txt_records"), str) else None
    vmap=_bar_split(f["vendor_map"]) if isinstance(f.get("vendor_map"), str) else None
    if domain is None or txt is None or vmap is None: return _bad(wf)
    vendors={}
    for vm in vmap:
        bits=vm.split("=")
        if len(bits)!=2: return _bad(wf)
        token=_clean_str(bits[0],80); vendor=_clean_str(bits[1],80)
        if token is None or vendor is None: return _bad(wf)
        vendors[token]=vendor
    matched=[]; seen=set()
    for rec in txt:
        rec = rec.strip()
        if not rec: return _bad(wf)
        for token in sorted(vendors.keys()):
            vname=vendors[token]
            if token in rec and vname not in seen:
                seen.add(vname); matched.append(vname)
    matched.sort()
    return {"task_id":wf,"status":"valid","domain":domain,"record_count":len(txt),
            "vendor_count":len(matched),"vendors":matched}

def v_axe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["site_id","violations"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    site=_clean_str(f["site_id"],60)
    rows=_bar_split(f["violations"]) if isinstance(f.get("violations"), str) else None
    if site is None or rows is None: return _bad(wf)
    crit_counts: dict[str,int]={}; selectors=set(); total=0
    for row in rows:
        bits=row.split(":")
        if len(bits)!=4: return _bad(wf)
        page=_clean_str(bits[0],80); criterion=_clean_str(bits[1],40); selector=_clean_str(bits[2],120); impact=bits[3]
        if page is None or criterion is None or selector is None: return _bad(wf)
        if impact not in ("minor","moderate","serious","critical"): return _bad(wf)
        total+=1
        crit_counts[criterion]=crit_counts.get(criterion,0)+1
        selectors.add(page+"::"+selector)
    crit_rows=[{"criterion":k,"count":crit_counts[k]} for k in sorted(crit_counts.keys())]
    return {"task_id":wf,"status":"valid","site_id":site,"violation_count":total,
            "unique_selector_count":len(selectors),"criteria":crit_rows}

def v_broken(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["crawl_id","checks"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    cid=_clean_str(f["crawl_id"],60)
    rows=_bar_split(f["checks"]) if isinstance(f.get("checks"), str) else None
    if cid is None or rows is None: return _bad(wf)
    dead=[]; bad_anchor=[]; ok=0
    for row in rows:
        bits=row.split(":")
        if len(bits) < 4: return _bad(wf)
        url=_clean_str(":".join(bits[:-2]),120); status=_to_int(bits[-2],100,599); anchor=_clean_str(bits[-1],80)
        if url is None or status is None or anchor is None: return _bad(wf)
        if status >= 400: dead.append(url)
        elif anchor == "missing": bad_anchor.append(url)
        else: ok+=1
    dead=sorted(set(dead)); bad_anchor=sorted(set(bad_anchor))
    return {"task_id":wf,"status":"valid","crawl_id":cid,"check_count":len(rows),"ok_count":ok,
            "dead_page_count":len(dead),"bad_anchor_count":len(bad_anchor),
            "dead_pages":dead,"bad_anchors":bad_anchor}

def v_hindex(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["author_id","citations"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    aid=_clean_str(f["author_id"],60)
    rows=_bar_split(f["citations"]) if isinstance(f.get("citations"), str) else None
    if aid is None or rows is None: return _bad(wf)
    cites=[]
    for row in rows:
        bits=row.split(":")
        if len(bits)!=2: return _bad(wf)
        paper=_clean_str(bits[0],60); c=_to_int(bits[1],0,1000000)
        if paper is None or c is None: return _bad(wf)
        cites.append(c)
    cites.sort(reverse=True)
    h=0
    for i,c in enumerate(cites,start=1):
        if c >= i: h=i
        else: break
    g=0; cum=0
    for i,c in enumerate(cites,start=1):
        cum += c
        if cum >= i*i: g=i
    i10=sum(1 for c in cites if c >= 10)
    return {"task_id":wf,"status":"valid","author_id":aid,"paper_count":len(cites),
            "h_index":h,"g_index":g,"i10_index":i10,"total_citations":sum(cites)}

def v_price(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["product_id","prices"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    pid=_clean_str(f["product_id"],60)
    rows=_bar_split(f["prices"]) if isinstance(f.get("prices"), str) else None
    if pid is None or rows is None: return _bad(wf)
    parsed=[]
    for row in rows:
        bits=row.split(":")
        if len(bits)!=2: return _bad(wf)
        ds=bits[0]; p=_to_dec(bits[1])
        if _parse_iso_date(ds) is None or p is None or p < 0: return _bad(wf)
        parsed.append((ds,p))
    parsed.sort(key=lambda x:x[0])
    prices=[p for _,p in parsed]
    all_time_low=min(prices)
    last_30 = prices[-30:] if len(prices) >= 30 else list(prices)
    mean_30 = sum(last_30) / Decimal(len(last_30))
    current=prices[-1]
    deal_pct = ((mean_30-current)/mean_30*Decimal("100")) if mean_30 > 0 else Decimal("0")
    return {"task_id":wf,"status":"valid","product_id":pid,"point_count":len(parsed),
            "all_time_low":_d2(all_time_low),"mean_30d":_d2(mean_30),"current_price":_d2(current),
            "deal_pct":_d2(deal_pct),"is_all_time_low":(current <= all_time_low)}

def v_vinyl(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["album_id","side_cap_sec","tracks"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    album=_clean_str(f["album_id"],60); cap=_to_int(f["side_cap_sec"],60,3600)
    rows=_bar_split(f["tracks"]) if isinstance(f.get("tracks"), str) else None
    if album is None or cap is None or rows is None: return _bad(wf)
    side_a=[]; side_b=[]; a_total=0; b_total=0
    for row in rows:
        bits=row.split(":")
        if len(bits)!=2: return _bad(wf)
        name=_clean_str(bits[0],60); dur=_to_int(bits[1],1,3600)
        if name is None or dur is None: return _bad(wf)
        if a_total + dur <= cap:
            side_a.append(name); a_total+=dur
        else:
            side_b.append(name); b_total+=dur
    fits = b_total <= cap
    return {"task_id":wf,"status":"valid","album_id":album,"side_cap_sec":cap,
            "side_a":side_a,"side_b":side_b,"side_a_sec":a_total,"side_b_sec":b_total,
            "fits_cap":fits,"gap_sec":(cap-b_total) if fits else (b_total-cap)}

def v_dj(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["crate_id","tracks"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    cid=_clean_str(f["crate_id"],60)
    rows=_bar_split(f["tracks"]) if isinstance(f.get("tracks"), str) else None
    if cid is None or rows is None: return _bad(wf)
    parsed=[]; seen=set()
    for row in rows:
        bits=row.split(":")
        if len(bits)!=3: return _bad(wf)
        tid=_clean_str(bits[0],60); bpm=_to_int(bits[1],40,300); camel=_clean_str(bits[2],4)
        if tid is None or bpm is None or camel is None or tid in seen: return _bad(wf)
        if len(camel) < 2: return _bad(wf)
        num=_to_int(camel[:-1],1,12); letter=camel[-1]
        if num is None or letter not in ("A","B"): return _bad(wf)
        seen.add(tid); parsed.append({"track":tid,"bpm":bpm,"camelot":camel,"num":num,"letter":letter})
    transitions=[]; smooth=0
    for i in range(1,len(parsed)):
        a,bm=parsed[i-1],parsed[i]
        same = a["camelot"]==bm["camelot"]
        adj = (a["letter"]==bm["letter"] and abs(a["num"]-bm["num"]) in (1,11))
        rel = (a["num"]==bm["num"] and a["letter"]!=bm["letter"])
        ok = same or adj or rel
        if ok: smooth+=1
        transitions.append({"from":a["track"],"to":bm["track"],"smooth":ok})
    return {"task_id":wf,"status":"valid","crate_id":cid,"track_count":len(parsed),
            "smooth_count":smooth,"rough_count":len(transitions)-smooth,"transitions":transitions}

NOTE_BASE={"C":0,"D":2,"E":4,"F":5,"G":7,"A":9,"B":11}
VOICE_RANGE={"S":(60,81),"A":(55,76),"T":(48,69),"B":(40,64)}

def _note_midi_v(name: str) -> int | None:
    if type(name) is not str or len(name) < 2 or len(name) > 4: return None
    letter=name[0]
    if letter not in NOTE_BASE: return None
    rest=name[1:]
    acc=0
    if rest and rest[0] in ("#","b"):
        acc = 1 if rest[0]=="#" else -1
        rest=rest[1:]
    if not rest or not _is_int_text(rest): return None
    octave=int(rest)
    if octave < 0 or octave > 9: return None
    midi=(octave+1)*12 + NOTE_BASE[letter] + acc
    if midi < 0 or midi > 127: return None
    return midi

def v_choir(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["piece_id","notes"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    pid=_clean_str(f["piece_id"],60)
    rows=_bar_split(f["notes"]) if isinstance(f.get("notes"), str) else None
    if pid is None or rows is None: return _bad(wf)
    per={"S":[],"A":[],"T":[],"B":[]}
    for row in rows:
        bits=row.split(":")
        if len(bits)!=2: return _bad(wf)
        voice=bits[0]; note=bits[1]
        if voice not in per: return _bad(wf)
        midi=_note_midi_v(note)
        if midi is None: return _bad(wf)
        per[voice].append(midi)
    summary=[]; out_of_range=0; max_leap=0
    for v in ["S","A","T","B"]:
        mids=per[v]; lo,hi=VOICE_RANGE[v]
        oor=sum(1 for m in mids if m < lo or m > hi); out_of_range+=oor
        leap=0
        for i in range(1,len(mids)):
            d=abs(mids[i]-mids[i-1])
            if d>leap: leap=d
        if leap>max_leap: max_leap=leap
        summary.append({"voice":v,"count":len(mids),"min_midi":(min(mids) if mids else None),
                        "max_midi":(max(mids) if mids else None),"out_of_range":oor,"max_leap":leap})
    return {"task_id":wf,"status":"valid","piece_id":pid,"note_count":len(rows),
            "out_of_range_count":out_of_range,"max_leap_semitones":max_leap,"voices":summary}

def v_temperament(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["root_hz","ratios"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    root=_to_dec(f["root_hz"])
    rows=_bar_split(f["ratios"]) if isinstance(f.get("ratios"), str) else None
    if root is None or root <= 0 or rows is None: return _bad(wf)
    out=[]
    for row in rows:
        bits=row.split(":")
        if len(bits)!=3: return _bad(wf)
        name=_clean_str(bits[0],30); num=_to_int(bits[1],1,1000); den=_to_int(bits[2],1,1000)
        if name is None or num is None or den is None: return _bad(wf)
        ratio = Decimal(num)/Decimal(den)
        ji = root * ratio
        ji_cents = Decimal(str(1200 * math.log2(float(ratio))))
        k = int(Decimal(str(round(float(ji_cents / Decimal(100))))))
        tet = root * (Decimal(2) ** (Decimal(k)/Decimal(12)))
        tet_cents = Decimal(k) * Decimal(100)
        err = ji_cents - tet_cents
        out.append({"interval":name,"ji_hz":_d4(ji),"tet_hz":_d4(tet),"tet_semitone":k,"error_cents":_d4(err)})
    return {"task_id":wf,"status":"valid","root_hz":_d4(root),"row_count":len(out),"rows":out}

def v_royalty(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["song_id","writers"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    song=_clean_str(f["song_id"],60)
    rows=_bar_split(f["writers"]) if isinstance(f.get("writers"), str) else None
    if song is None or rows is None: return _bad(wf)
    parsed=[]; lyric_sum=Decimal("0"); music_sum=Decimal("0"); seen=set()
    for row in rows:
        bits=row.split(":")
        if len(bits)!=3: return _bad(wf)
        name=_clean_str(bits[0],60); l=_to_dec(bits[1]); m=_to_dec(bits[2])
        if name is None or l is None or m is None or l < 0 or m < 0 or name in seen: return _bad(wf)
        seen.add(name); lyric_sum+=l; music_sum+=m
        parsed.append({"writer":name,"lyrics_pct":_d2(l),"music_pct":_d2(m)})
    parsed.sort(key=lambda x:x["writer"])
    return {"task_id":wf,"status":"valid","song_id":song,"writer_count":len(parsed),
            "lyrics_total":_d2(lyric_sum),"music_total":_d2(music_sum),
            "ties_out":(lyric_sum==Decimal("100") and music_sum==Decimal("100")),"writers":parsed}

def v_rehearsal(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["session_id","room_cents","gear_cents","attendees"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    sid=_clean_str(f["session_id"],60)
    room=_to_int(f["room_cents"],0,100000000); gear=_to_int(f["gear_cents"],0,100000000)
    rows=_bar_split(f["attendees"]) if isinstance(f.get("attendees"), str) else None
    if sid is None or room is None or gear is None or rows is None: return _bad(wf)
    names=[]; seen=set()
    for row in rows:
        name=_clean_str(row,60)
        if name is None or name in seen: return _bad(wf)
        seen.add(name); names.append(name)
    names.sort(); n=len(names); total=room+gear; base=total//n; rem=total%n
    shares=[]
    for i,name in enumerate(names):
        shares.append({"member":name,"cents":base + (1 if i < rem else 0)})
    return {"task_id":wf,"status":"valid","session_id":sid,"total_cents":total,"member_count":n,
            "base_cents":base,"remainder_cents":rem,"shares":shares}

def v_pano(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["sensor_w_mm","sensor_h_mm","focal_mm","fov_h_deg","fov_v_deg","overlap_pct"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    sw=_to_dec(f["sensor_w_mm"]); sh=_to_dec(f["sensor_h_mm"]); fl=_to_dec(f["focal_mm"])
    fov_h=_to_dec(f["fov_h_deg"]); fov_v=_to_dec(f["fov_v_deg"]); ov=_to_dec(f["overlap_pct"])
    if None in (sw,sh,fl,fov_h,fov_v,ov): return _bad(wf)
    assert sw is not None and sh is not None and fl is not None and fov_h is not None and fov_v is not None and ov is not None
    if sw<=0 or sh<=0 or fl<=0 or fov_h<=0 or fov_v<=0 or ov<0 or ov>=100: return _bad(wf)
    frame_h=Decimal(str(math.degrees(2*math.atan(float(sw/(2*fl))))))
    frame_v=Decimal(str(math.degrees(2*math.atan(float(sh/(2*fl))))))
    step_h=frame_h*(Decimal(1)-ov/Decimal(100)); step_v=frame_v*(Decimal(1)-ov/Decimal(100))
    if step_h<=0 or step_v<=0: return _bad(wf)
    cols = 1 if fov_h <= frame_h else int(math.ceil(float((fov_h-frame_h)/step_h)))+1
    rows = 1 if fov_v <= frame_v else int(math.ceil(float((fov_v-frame_v)/step_v)))+1
    return {"task_id":wf,"status":"valid","frame_h_deg":_d4(frame_h),"frame_v_deg":_d4(frame_v),
            "step_h_deg":_d4(step_h),"step_v_deg":_d4(step_v),"cols":cols,"rows":rows,"total_shots":cols*rows}

def v_astro(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["sensor_px_w","sensor_px_h","pixel_um","focal_mm","target_w_deg","target_h_deg","overlap_pct"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    pxw=_to_int(f["sensor_px_w"],1,100000); pxh=_to_int(f["sensor_px_h"],1,100000)
    pix=_to_dec(f["pixel_um"]); fl=_to_dec(f["focal_mm"]); tw=_to_dec(f["target_w_deg"]); th=_to_dec(f["target_h_deg"]); ov=_to_dec(f["overlap_pct"])
    if None in (pxw,pxh,pix,fl,tw,th,ov): return _bad(wf)
    assert pxw is not None and pxh is not None and pix is not None and fl is not None and tw is not None and th is not None and ov is not None
    if pix<=0 or fl<=0 or tw<=0 or th<=0 or ov<0 or ov>=100: return _bad(wf)
    sw_mm = Decimal(pxw)*pix/Decimal(1000); sh_mm=Decimal(pxh)*pix/Decimal(1000)
    fov_w=Decimal(str(math.degrees(2*math.atan(float(sw_mm/(2*fl))))))
    fov_h=Decimal(str(math.degrees(2*math.atan(float(sh_mm/(2*fl))))))
    step_w=fov_w*(Decimal(1)-ov/Decimal(100)); step_h=fov_h*(Decimal(1)-ov/Decimal(100))
    if step_w<=0 or step_h<=0: return _bad(wf)
    cols = 1 if tw <= fov_w else int(math.ceil(float((tw-fov_w)/step_w)))+1
    rows = 1 if th <= fov_h else int(math.ceil(float((th-fov_h)/step_h)))+1
    return {"task_id":wf,"status":"valid","fov_w_deg":_d4(fov_w),"fov_h_deg":_d4(fov_h),
            "cols":cols,"rows":rows,"panels":cols*rows}

def v_chess(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["player_id","results"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    pid=_clean_str(f["player_id"],60)
    rows=_bar_split(f["results"]) if isinstance(f.get("results"), str) else None
    if pid is None or rows is None: return _bad(wf)
    total=Decimal("0"); opp_sum=0; games=0; w=d=l=0
    for row in rows:
        bits=row.split(":")
        if len(bits)!=2: return _bad(wf)
        opp=_to_int(bits[0],100,4000); res=bits[1]
        if opp is None or res not in ("W","D","L"): return _bad(wf)
        games+=1; opp_sum+=opp
        if res=="W": total+=Decimal("1"); w+=1
        elif res=="D": total+=Decimal("0.5"); d+=1
        else: l+=1
    if games==0: return _bad(wf)
    avg_opp = Decimal(opp_sum)/Decimal(games)
    score_pct = total/Decimal(games)
    if score_pct >= Decimal("1"):
        tpr = avg_opp + Decimal("400")
    elif score_pct <= Decimal("0"):
        tpr = avg_opp - Decimal("400")
    else:
        p=float(score_pct)
        dp=-400.0*math.log10(1.0/p - 1.0)
        tpr = avg_opp + Decimal(str(dp))
    return {"task_id":wf,"status":"valid","player_id":pid,"games":games,"wins":w,"draws":d,"losses":l,
            "score":_d2(total),"avg_opp":_d2(avg_opp),"performance_rating":_d2(tpr)}

def v_mtg(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    needed=["deck_id","deck_size","lands","pip_cards","draw_by_turn"]
    miss=[k for k in needed if k not in f]
    if miss: return _need(wf, miss)
    did=_clean_str(f["deck_id"],60); deck=_to_int(f["deck_size"],40,120); lands=_to_int(f["lands"],0,120)
    pip_cards=_to_int(f["pip_cards"],0,120); turn=_to_int(f["draw_by_turn"],1,20)
    if None in (did,deck,lands,pip_cards,turn): return _bad(wf)
    assert did is not None and deck is not None and lands is not None and pip_cards is not None and turn is not None
    if lands > deck or pip_cards > deck: return _bad(wf)
    draw = 7 + (turn-1)
    if draw > deck: draw = deck
    def combn(n:int,k:int) -> Decimal:
        if k < 0 or k > n:
            return Decimal(0)
        kk = n - k if k > n - k else k
        result = Decimal(1)
        for j in range(kk):
            result = result * Decimal(n - j) / Decimal(j + 1)
        return result
    p_no_land = combn(deck-lands, draw) / combn(deck, draw)
    p_at_least_one = Decimal(1) - p_no_land
    p_no_pip7 = combn(deck-pip_cards, 7) / combn(deck, 7)
    p_pip7 = Decimal(1) - p_no_pip7
    return {"task_id":wf,"status":"valid","deck_id":did,"deck_size":deck,"lands":lands,"pip_cards":pip_cards,
            "draw_by_turn":turn,"cards_seen":draw,"p_at_least_one_land":_d6(p_at_least_one),
            "p_at_least_one_pip_opening7":_d6(p_pip7)}

VERIFIERS = {
    "ops-web-transit-gtfs-stop-audit": v_transit,
    "ops-web-youtube-playlist-meta-csv": v_youtube,
    "ops-web-patent-citation-backward": v_patent,
    "ops-web-currency-ecb-csv-align": v_fx,
    "ops-web-appstore-changelog-diff": v_appstore,
    "ops-web-dns-txt-spf-vendor-map": v_dns,
    "ops-web-accessibility-axe-rollup": v_axe,
    "ops-web-broken-anchor-external": v_broken,
    "ops-web-academic-hindex-calc": v_hindex,
    "ops-web-price-history-drop-alert": v_price,
    "ops-hobby-vinyl-record-side-fit": v_vinyl,
    "ops-hobby-dj-harmonic-camelot": v_dj,
    "ops-hobby-choir-part-range-check": v_choir,
    "ops-hobby-equal-vs-just-cents": v_temperament,
    "ops-hobby-song-royalty-split-sheet": v_royalty,
    "ops-hobby-rehearsal-room-split": v_rehearsal,
    "ops-hobby-camera-dof-panorama": v_pano,
    "ops-hobby-astro-mosaic-framing": v_astro,
    "ops-hobby-chess-elo-perf-rating": v_chess,
    "ops-hobby-mtg-commander-mana": v_mtg,
}

def _parse_input_text(text: str) -> tuple[str | None, dict[str, Any] | None]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    title = None
    for line in lines:
        line = line.strip()
        if not line:
            continue
        low = line.lower()
        for prefix in ("subject:", "ticket:", "memo -", "work request:", "example intake:"):
            if low.startswith(prefix):
                val = line[len(prefix):].strip()
                if val.startswith(":"):
                    val = val[1:].strip()
                title = val
                break
        if title is not None:
            break
    if title is None:
        # fallback: first non-empty line
        for line in lines:
            if line.strip():
                title = line.strip()
                break
    bullets: dict[str, Any] = {}
    for line in lines:
        if not line.startswith("- "):
            continue
        body = line[2:]
        if ": " not in body:
            continue
        key, val = body.split(": ", 1)
        key = key.strip()
        if not key:
            continue
        # parse typed value
        parsed: Any = val
        if val == "true":
            parsed = True
        elif val == "false":
            parsed = False
        elif val == "null":
            parsed = None
        elif _is_int_text(val):
            try:
                parsed = int(val)
            except Exception:
                parsed = val
        else:
            # try float/decimal-like number
            try:
                if val and any(ch == "." for ch in val):
                    # keep as string? no - but spec says integers/floats/bools keep type
                    # use float only if it's a plain decimal
                    dv = Decimal(val)
                    if dv.is_finite():
                        # represent as float for JSON-like comparison? safer keep as number via json loads
                        # but we need to match what model emits; model emits numbers.
                        # Use float for decimal point numbers.
                        parsed = float(val)
            except Exception:
                parsed = val
        bullets[key] = parsed
    return title, bullets

def _expected_wf_from_title(title: str | None) -> str | None:
    if title is None:
        return None
    return TITLE_TO_WF.get(title)

def _is_rendered_output(obj: Any) -> bool:
    return isinstance(obj, dict) and "task_id" in obj and "status" in obj and "workflow" not in obj

def _is_extraction(obj: Any) -> bool:
    return isinstance(obj, dict) and "workflow" in obj and "fields" in obj

def _validate_extraction(obj: Any, input_text: str) -> list[str]:
    errs: list[str] = []
    if not _is_extraction(obj):
        return ["FAIL: output must be a compact JSON object with the expected top-level keys."]
    if set(obj.keys()) != {"workflow", "fields"}:
        return ["FAIL: top-level keys must be exactly workflow and fields."]
    wf = obj["workflow"]
    fields = obj["fields"]
    if not isinstance(wf, str):
        return ["FAIL: workflow must be a string."]
    if not isinstance(fields, dict):
        return ["FAIL: fields must be an object."]
    title, bullets = _parse_input_text(input_text)
    expected_wf = _expected_wf_from_title(title)
    if expected_wf is None:
        # unknown title: expect empty workflow and empty fields
        if wf != "":
            errs.append("FAIL: workflow does not match the title row in SKILL.md.")
        if fields != {}:
            errs.append("FAIL: fields must be empty when the title is not recognized.")
        return errs
    if wf != expected_wf:
        errs.append("FAIL: workflow does not match the title row in SKILL.md.")
    # keys must match bullets
    if not isinstance(bullets, dict):
        bullets = {}
    # check for unknown keys or missing bullet keys presence? spec: include only keys present in memo
    for k, v in fields.items():
        if k not in bullets:
            errs.append(f"FAIL: unexpected field '{ 'x' and k[:0] }' found; only include keys present in the input bullets.".replace("''", "'field'"))
            # avoid echoing key name
            errs[-1] = "FAIL: found a field that does not appear in the input bullets."
            break
    # check values match
    for k, v in fields.items():
        if k in bullets:
            bv = bullets[k]
            # compare with type tolerance for numbers
            if type(v) is not type(bv):
                # allow int/float numeric match where memo had decimal
                if type(v) in (int, float) and type(bv) in (int, float):
                    if float(v) != float(bv):
                        errs.append("FAIL: a field value does not match the input bullet value.")
                        break
                else:
                    errs.append("FAIL: a field value type does not match the input bullet.")
                    break
            else:
                if v != bv:
                    errs.append("FAIL: a field value does not match the input bullet value.")
                    break
    for k in bullets:
        if k not in fields:
            errs.append("FIX: one or more input bullets were omitted from fields.")
            break
    return errs

def _render_expected(wf: str, fields: dict[str, Any]) -> dict[str, Any]:
    fn = VERIFIERS.get(wf)
    if fn is None:
        return {"task_id": wf, "status": "invalid", "error": "bad_input"}
    if not isinstance(fields, dict):
        return {"task_id": wf, "status": "invalid", "error": "bad_shape"}
    return fn(wf, fields)

def check_runtime(case_input: str, output_text: str) -> list[str]:
    raw = output_text.strip()
    if not raw:
        return ["FAIL: output is empty. Return a compact JSON object."]
    try:
        obj = _jload(raw)
    except Exception:
        return ["FAIL: output is not valid strict JSON. Return compact JSON only."]
    # accept either extraction or rendered output for runtime? spec says runtime validates extraction JSON
    if _is_rendered_output(obj):
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: rendered status is not recognized."]
        title, bullets = _parse_input_text(case_input)
        expected_wf = _expected_wf_from_title(title)
        if expected_wf is None:
            return ["FIX: request title does not match any row in SKILL.md."]
        if obj.get("task_id") != expected_wf:
            return ["FIX: task_id does not match the request title row in SKILL.md. Compare EVERY word of the title — especially the ending words after 'to' — against the table, not just the first word."]
        expected = _render_expected(expected_wf, bullets)
        if not isinstance(expected, dict) or not _deep_eq(obj, expected):
            return ["FIX: rendered output disagrees with input bullets. Copy every explicit '- key: value' bullet verbatim without splitting, dropping, or changing quotes. Compact one-line JSON only."]
        return []
    errs = _validate_extraction(obj, case_input)
    return errs

def _grade_check(case_obj: dict[str, Any], output_text: str) -> list[str]:
    raw = output_text.strip()
    if not raw:
        return ["FAIL: output is empty."]
    try:
        obj = _jload(raw)
    except Exception:
        return ["FAIL: output is not valid strict JSON."]
    # handle both extraction JSON and already-rendered output
    if _is_extraction(obj):
        # validate extraction first
        rt_errs = _validate_extraction(obj, case_obj.get("input", ""))
        if rt_errs:
            return rt_errs
        wf = obj["workflow"]
        fields = obj["fields"]
        if wf == "":
            # unknown workflow case - expected should be invalid/needs_more_data? compare to expected
            exp = case_obj.get("expected")
            if isinstance(exp, dict) and _deep_eq(obj, exp):
                return []
            # if expected is a rendered invalid, accept extraction that leads there
            rendered = {"task_id": "", "status": "invalid", "error": "bad_input"}
            if isinstance(exp, dict) and _deep_eq(rendered, exp):
                return []
            return ["FAIL: output does not match the expected result."]
        rendered = _render_expected(wf, fields)
        exp = case_obj.get("expected")
        if not isinstance(exp, dict) or not _deep_eq(rendered, exp):
            return [f"FAIL: output mismatch vs expected for {case_obj.get('id','case')}."]
        return []
    if _is_rendered_output(obj):
        exp = case_obj.get("expected")
        if not isinstance(exp, dict) or not _deep_eq(obj, exp):
            return [f"FAIL: output mismatch vs expected for {case_obj.get('id','case')}."]
        return []
    return ["FAIL: output must be a JSON object with the expected shape."]

def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    return _grade_check(case_obj, output_text)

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
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
