#!/usr/bin/env python3
"""Clean-room independent verifier for ops-media-broadcast-safe-luma-qa."""
from __future__ import annotations
import re
from datetime import date
import json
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

def _digits(s: str) -> bool:
    return bool(s) and all("0" <= c <= "9" for c in s)

def _int_in(v: Any, lo: int, hi: int) -> int | None:
    return v if (type(v) is int and lo <= v <= hi) else None

def _str_id(v: Any, cap: int = 80) -> str | None:
    if type(v) is not str or not v or len(v) > cap or v != v.strip():
        return None
    if any(ord(c) < 32 or ord(c) == 127 for c in v):
        return None
    return v

def _parse_date(v: Any) -> date | None:
    if type(v) is not str or len(v) != 10 or v[4] != "-" or v[7] != "-":
        return None
    a, b, c = v[0:4], v[5:7], v[8:10]
    if not (_digits(a) and _digits(b) and _digits(c)):
        return None
    y, m, d = int(a), int(b), int(c)
    if not (1900 <= y <= 2100):
        return None
    try:
        return date(y, m, d)
    except ValueError:
        return None

def _div_he(num: int, den: int) -> int:
    neg = num < 0
    an = -num if neg else num
    q, r = divmod(an, den)
    if r * 2 > den or (r * 2 == den and (q & 1) == 1):
        q += 1
    return -q if neg else q

def _csv_int(cell: str, lo: int, hi: int) -> int | None:
    if not cell or len(cell) > 4096:
        return None
    neg, body = (True, cell[1:]) if (cell[0] == "-" and lo < 0 and len(cell) > 1) else (False, cell)
    if not _digits(body):
        return None
    sig = body.lstrip("0") or "0"
    if len(sig) > max(len(str(abs(lo))), len(str(abs(hi)))):
        return None
    val = -int(sig) if neg else int(sig)
    return val if lo <= val <= hi else None

def _csv_bool(cell: str) -> bool | None:
    return True if cell == "true" else (False if cell == "false" else None)

def _parse_strict_csv(raw: Any, hdr: tuple[str, ...], max_rows: int = 50) -> list[list[str]] | None:
    if type(raw) is not str or not raw or len(raw) > 65536:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    buf: list[str] = []
    in_q = closed_q = False
    start = True
    i, n, w = 0, len(raw), len(hdr)
    while i < n:
        c = raw[i]
        if in_q:
            if c == '"':
                if i + 1 < n and raw[i + 1] == '"':
                    buf.append('"'); i += 2
                else:
                    in_q, closed_q = False, True; i += 1
            else:
                buf.append(c); i += 1
            if len(buf) > 4096: return None
        else:
            if closed_q:
                if c == ",": row.append("".join(buf)); buf = []; closed_q = False; start = True; i += 1
                elif c == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 1
                elif c == "\r" and i + 1 < n and raw[i + 1] == "\n": row.append("".join(buf)); buf = []; rows.append(row); row = []; closed_q = False; start = True; i += 2
                else: return None
            elif start and c == '"': in_q, start = True, False; i += 1
            elif c == '"': return None
            elif c == ",": row.append("".join(buf)); buf = []; start = True; i += 1
            elif c == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 1
            elif c == "\r" and i + 1 < n and raw[i + 1] == "\n":
                if not row and not buf: return None
                row.append("".join(buf)); buf = []; rows.append(row); row = []; start = True; i += 2
            elif c == "\r": return None
            else:
                buf.append(c); start = False; i += 1
                if len(buf) > 4096: return None
        if len(rows) > max_rows + 1: return None
    if in_q: return None
    if row or buf or closed_q: row.append("".join(buf)); rows.append(row)
    if len(rows) < 2 or len(rows) > max_rows + 1 or tuple(rows[0]) != hdr: return None
    return rows[1:] if all(len(r) == w for r in rows[1:]) else None
import argparse
from pathlib import Path

KEY_TO_TASK = {
  "ops-media-broadcast-safe-luma-qa": "ops-media-broadcast-safe-luma-qa",
  "ops-media-color-lut-cube-lint": "ops-media-color-lut-cube-lint",
  "ops-media-dash-mpd-segment-qa": "ops-media-dash-mpd-segment-qa",
  "ops-media-dvd-blu-chapter-xml": "ops-media-dvd-blu-chapter-xml",
  "ops-media-ebook-cover-aspect-qa": "ops-media-ebook-cover-aspect-qa",
  "ops-media-exif-iptc-credit-sync": "ops-media-exif-iptc-credit-sync",
  "ops-media-fcpxml-resolve-edl": "ops-media-fcpxml-resolve-edl",
  "ops-media-ffmpeg-chapter-ffmeta": "ops-media-ffmpeg-chapter-ffmeta",
  "ops-media-ffmpeg-concat-probe-qa": "ops-media-ffmpeg-concat-probe-qa",
  "ops-media-font-embed-pdf-preflight": "ops-media-font-embed-pdf-preflight",
  "ops-media-video-aspect-crop-plan": "ops-media-video-aspect-crop-plan",
  "ops-media-video-audio-av-sync": "ops-media-video-audio-av-sync",
  "ops-media-video-watermark-coords": "ops-media-video-watermark-coords",
  "ops-media-vtt-line-wrap-cps": "ops-media-vtt-line-wrap-cps",
  "ops-media-youtube-srt-multi-lang": "ops-media-youtube-srt-multi-lang",
  "video-storage-bitrate-calc": "video-storage-bitrate-calc",
  "youtube-chapters-tags-lint": "youtube-chapters-tags-lint"
}
REQ_FIELDS = {
  "ops-media-broadcast-safe-luma-qa": [
    "ymin",
    "ymax",
    "satmax"
  ],
  "ops-media-color-lut-cube-lint": [
    "size",
    "rows",
    "vmin",
    "vmax",
    "dmin",
    "dmax"
  ],
  "ops-media-dash-mpd-segment-qa": [
    "timescale",
    "segs",
    "bitrates"
  ],
  "ops-media-dvd-blu-chapter-xml": [
    "fps",
    "gop",
    "chapters"
  ],
  "ops-media-ebook-cover-aspect-qa": [
    "covers",
    "covers_csv"
  ],
  "ops-media-exif-iptc-credit-sync": [
    "roster",
    "images"
  ],
  "ops-media-fcpxml-resolve-edl": [
    "fps",
    "events"
  ],
  "ops-media-ffmpeg-chapter-ffmeta": [
    "duration_ms",
    "chapters"
  ],
  "ops-media-ffmpeg-concat-probe-qa": [
    "clips"
  ],
  "ops-media-font-embed-pdf-preflight": [
    "fonts"
  ],
  "ops-media-video-aspect-crop-plan": [
    "source_w",
    "source_h",
    "ratio"
  ],
  "ops-media-video-audio-av-sync": [
    "video_start_ms",
    "video_duration_ms",
    "audio_start_ms",
    "audio_duration_ms"
  ],
  "ops-media-video-watermark-coords": [
    "video_w",
    "video_h",
    "logo_w",
    "logo_h",
    "corner"
  ],
  "ops-media-vtt-line-wrap-cps": [
    "cue_text",
    "duration_ms"
  ],
  "ops-media-youtube-srt-multi-lang": [
    "master_cues",
    "localized_cues"
  ],
  "video-storage-bitrate-calc": [
    "bitrate_mbps",
    "shoot_hours",
    "card_gb",
    "drive_tb"
  ],
  "youtube-chapters-tags-lint": [
    "title",
    "video_seconds",
    "chapters",
    "tags"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ops-media-broadcast-safe-luma-qa": [
    "satmax",
    "ymax",
    "ymin"
  ],
  "ops-media-color-lut-cube-lint": [
    "dmax",
    "dmin",
    "rows",
    "size",
    "vmax",
    "vmin"
  ],
  "ops-media-dash-mpd-segment-qa": [
    "bitrates",
    "segs",
    "timescale"
  ],
  "ops-media-dvd-blu-chapter-xml": [
    "chapters",
    "fps",
    "gop"
  ],
  "ops-media-ebook-cover-aspect-qa": [
    "covers",
    "covers_csv"
  ],
  "ops-media-exif-iptc-credit-sync": [
    "images",
    "roster"
  ],
  "ops-media-fcpxml-resolve-edl": [
    "events",
    "fps"
  ],
  "ops-media-ffmpeg-chapter-ffmeta": [
    "chapters",
    "duration_ms"
  ],
  "ops-media-ffmpeg-concat-probe-qa": [
    "clips"
  ],
  "ops-media-font-embed-pdf-preflight": [
    "fonts"
  ],
  "ops-media-video-aspect-crop-plan": [
    "ratio",
    "source_h",
    "source_w"
  ],
  "ops-media-video-audio-av-sync": [
    "audio_duration_ms",
    "audio_start_ms",
    "video_duration_ms",
    "video_start_ms"
  ],
  "ops-media-video-watermark-coords": [
    "corner",
    "logo_h",
    "logo_w",
    "video_h",
    "video_w"
  ],
  "ops-media-vtt-line-wrap-cps": [
    "cue_text",
    "duration_ms"
  ],
  "ops-media-youtube-srt-multi-lang": [
    "localized_cues",
    "master_cues"
  ],
  "video-storage-bitrate-calc": [
    "bitrate_mbps",
    "card_gb",
    "drive_tb",
    "shoot_hours"
  ],
  "youtube-chapters-tags-lint": [
    "chapters",
    "tags",
    "title",
    "video_seconds"
  ]
}.items()}
CSV_MODES = {
  "ops-media-ebook-cover-aspect-qa": [
    "covers",
    "covers_csv"
  ]
}
CSV_MISSING = {
  "ops-media-ebook-cover-aspect-qa": [
    "covers",
    "covers_csv"
  ]
}

class _HelperNS:
    loads = staticmethod(_loads)
    eq = staticmethod(_eq)
    digits = staticmethod(_digits)
    int_in = staticmethod(_int_in)
    str_id = staticmethod(_str_id)
    parse_date = staticmethod(_parse_date)
    div_he = staticmethod(_div_he)
    csv_int = staticmethod(_csv_int)
    csv_bool = staticmethod(_csv_bool)
    parse_csv = staticmethod(_parse_strict_csv)

    @staticmethod
    def inv(tid: str, code: str) -> dict[str, Any]:
        return {"task_id": tid, "status": "invalid", "error": code}

    @staticmethod
    def need(tid: str, missing: list[str]) -> dict[str, Any]:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(set(missing))}

_H = _HelperNS()

def _check_envelope(tid: str, payload: Any) -> dict[str, Any] | None:
    if payload is None:
        return _check_envelope(tid, {})
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    csv_pair = CSV_MODES.get(tid)
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if csv_pair is not None:
        jf, cf = csv_pair
        if jf in payload and cf in payload:
            return _H.inv(tid, "bad_shape")
        miss = [k for k in req if k not in (jf, cf) and (k not in payload or payload[k] is None)]
        has_j = jf in payload and payload[jf] is not None
        has_c = cf in payload and payload[cf] is not None
        if not has_j and not has_c:
            miss.extend(CSV_MISSING[tid])
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_check_luma(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("ymin", "ymax", "satmax")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        a = u.int_in(d.get("ymin"), 0, 255)
        b = u.int_in(d.get("ymax"), 0, 255)
        c = u.int_in(d.get("satmax"), 0, 255)
        if a is None or b is None or c is None:
            return u.inv(tid, "bad_luma")
        if a < 16 or b > 235 or a > b or c > 150:
            return u.inv(tid, "bad_luma")
        return {"task_id": tid, "status": "valid", "safe": True, "ymin": a, "ymax": b, "satmax": c}

    def fn_check_cube(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("size", "rows", "vmin", "vmax", "dmin", "dmax")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        n = u.int_in(d.get("size"), 1, 64)
        cnt = u.int_in(d.get("rows"), 1, 262144)
        low = u.int_in(d.get("vmin"), 0, 1)
        high = u.int_in(d.get("vmax"), 0, 1)
        dmn = d.get("dmin")
        dmx = d.get("dmax")
        if n is None or cnt is None or low is None or high is None:
            return u.inv(tid, "bad_cube")
        if not isinstance(dmn, str) or not isinstance(dmx, str):
            return u.inv(tid, "bad_cube")
        if len(dmn) > 20 or len(dmx) > 20:
            return u.inv(tid, "bad_cube")
        amin = dmn.split(",")
        amax = dmx.split(",")
        if len(amin) != 3 or len(amax) != 3:
            return u.inv(tid, "bad_cube")
        for j in range(3):
            x = u.csv_int(amin[j].strip(), 0, 1)
            y = u.csv_int(amax[j].strip(), 0, 1)
            if x is None or y is None or x > y:
                return u.inv(tid, "bad_cube")
        if cnt != n * n * n or low > high:
            return u.inv(tid, "bad_cube")
        return {"task_id": tid, "status": "valid", "entries": cnt, "size": n}

    def fn_check_dash(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("timescale", "segs", "bitrates")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        ts = u.int_in(d.get("timescale"), 1, 1000000)
        ls = d.get("segs")
        br = d.get("bitrates")
        if ts is None or not isinstance(ls, list) or not isinstance(br, list):
            return u.inv(tid, "bad_dash")
        if len(ls) < 1 or len(ls) > 50 or len(br) < 1 or len(br) > 50:
            return u.inv(tid, "bad_dash")
        last = None
        for item in br:
            v = u.int_in(item, 1, 100000000)
            if v is None:
                return u.inv(tid, "bad_dash")
            if last is not None and v <= last:
                return u.inv(tid, "bad_dash")
            last = v
        end = None
        for item in ls:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_dash")
            t = u.int_in(item.get("t"), 0, 900000000)
            dd = u.int_in(item.get("d"), 1, 900000000)
            rr = u.int_in(item.get("r"), 0, 10000)
            if t is None or dd is None or rr is None:
                return u.inv(tid, "bad_dash")
            if end is not None and t != end:
                return u.inv(tid, "bad_dash")
            end = t + dd * (rr + 1)
        return {"task_id": tid, "status": "valid", "segments": len(ls), "representations": len(br), "end": end}

    def fn_check_chapters(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        req = ("fps", "gop", "chapters")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        fps = u.int_in(d.get("fps"), 1, 240)
        gop = u.int_in(d.get("gop"), 1, 1200)
        cs = d.get("chapters")
        if fps is None or gop is None or not isinstance(cs, list):
            return u.inv(tid, "bad_chapter")
        if len(cs) < 1 or len(cs) > 100:
            return u.inv(tid, "bad_chapter")
        pf = None
        pu = None
        for item in cs:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_chapter")
            fr = u.int_in(item.get("frame"), 0, 100000000)
            ui = u.int_in(item.get("uid"), 1, 1000000)
            if fr is None or ui is None:
                return u.inv(tid, "bad_chapter")
            if fr % gop != 0:
                return u.inv(tid, "bad_chapter")
            if pf is None and fr != 0:
                return u.inv(tid, "bad_chapter")
            if pf is not None and fr <= pf:
                return u.inv(tid, "bad_chapter")
            if pu is not None and ui <= pu:
                return u.inv(tid, "bad_chapter")
            pf = fr
            pu = ui
        return {"task_id": tid, "status": "valid", "chapters": len(cs), "frames": pf}

    def fn_check_cover(tid, d, u):
        recs = []
        if "covers_csv" in d:
            txt = d.get("covers_csv")
            if type(txt) is not str:
                return u.inv(tid, "bad_cover")
            tbl = u.parse_csv(txt, ("id", "width", "height", "mode", "bytes"))
            if tbl is None or not (1 <= len(tbl) <= 50):
                return u.inv(tid, "bad_cover")
            for row in tbl:
                if not isinstance(row, (list, tuple)) or len(row) != 5 or type(row[0]) is not str or type(row[3]) is not str:
                    return u.inv(tid, "bad_cover")
                cid, w, h, md, b = u.str_id(row[0]), u.csv_int(row[1], 1, 100000), u.csv_int(row[2], 1, 100000), row[3], u.csv_int(row[4], 0, 100000000)
                if cid is None or w is None or h is None or b is None:
                    return u.inv(tid, "bad_cover")
                recs.append((w, h, md, b))
        else:
            src = d.get("covers")
            if type(src) is not list or not (1 <= len(src) <= 50):
                return u.inv(tid, "bad_cover")
            for rec in src:
                if type(rec) is not dict:
                    return u.inv(tid, "bad_cover")
                cid, w, h, md, b = u.str_id(rec.get("id")), u.int_in(rec.get("width"), 1, 100000), u.int_in(rec.get("height"), 1, 100000), rec.get("mode"), u.int_in(rec.get("bytes"), 0, 100000000)
                if cid is None or type(md) is not str or w is None or h is None or b is None:
                    return u.inv(tid, "bad_cover")
                recs.append((w, h, md, b))
        for w, h, md, b in recs:
            if h < 1600 or not (w * 14 <= h * 10 <= w * 16) or md != "RGB" or b > 52428800:
                return u.inv(tid, "bad_cover")
        return {"task_id": tid, "status": "valid", "count": len(recs)}

    CHECK_FNS = {
        "ops-media-broadcast-safe-luma-qa": fn_check_luma,
        "ops-media-color-lut-cube-lint": fn_check_cube,
        "ops-media-dash-mpd-segment-qa": fn_check_dash,
        "ops-media-dvd-blu-chapter-xml": fn_check_chapters,
        "ops-media-ebook-cover-aspect-qa": fn_check_cover,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_exif(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        roster = d.get("roster")
        if roster is None or roster == "" or roster == []:
            missing.append("roster")
        elif isinstance(roster, list):
            for item in roster:
                if not isinstance(item, str) or len(item.strip()) == 0:
                    return u.inv(tid, "bad_roster")
        else:
            return u.inv(tid, "bad_roster")
        images = d.get("images")
        if images is None:
            missing.append("images")
        elif not isinstance(images, list):
            return u.inv(tid, "bad_images")
        elif len(images) == 0:
            missing.append("images")
        else:
            for idx in range(len(images)):
                row = images[idx]
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_image")
                for field in ("name", "creator", "copyright", "date_created", "credit"):
                    val = row.get(field)
                    if val is None or (isinstance(val, str) and len(val.strip()) == 0):
                        missing.append("images[%d].%s" % (idx, field))
                    elif field == "date_created":
                        if u.parse_date(val) is None:
                            return u.inv(tid, "bad_date")
                    elif not isinstance(val, str):
                        return u.inv(tid, "bad_image_field")
        if missing:
            return u.need(tid, missing)
        names = set()
        for item in roster:
            sid = u.str_id(item)
            if sid is None:
                return u.inv(tid, "bad_roster")
            names.add(sid)
        for row in images:
            name = u.str_id(row["name"])
            creator = u.str_id(row["creator"])
            credit = u.str_id(row["credit"])
            notice = u.str_id(row["copyright"])
            when = u.parse_date(row["date_created"])
            if name is None or creator is None or credit is None or notice is None:
                return u.inv(tid, "bad_image_field")
            if when is None:
                return u.inv(tid, "bad_date")
            if creator not in names:
                return u.inv(tid, "bad_creator")
            if credit not in names:
                return u.inv(tid, "bad_credit")
            if ("%d" % when.year) not in notice:
                return u.inv(tid, "bad_copyright")
        return {"task_id": tid, "status": "valid", "images": len(images)}

    def fn_check_edl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        fps = d.get("fps")
        if fps is None or fps == "":
            missing.append("fps")
        events = d.get("events")
        if events is None:
            missing.append("events")
        elif not isinstance(events, list):
            return u.inv(tid, "bad_events")
        elif len(events) == 0:
            missing.append("events")
        else:
            for idx in range(len(events)):
                ev = events[idx]
                if not isinstance(ev, dict):
                    return u.inv(tid, "bad_event")
                for field in ("src_in", "src_out", "rec_in", "rec_out"):
                    val = ev.get(field)
                    if val is None or val == "":
                        missing.append("events[%d].%s" % (idx, field))
        if missing:
            return u.need(tid, missing)
        rate = u.int_in(fps, 1, 240)
        if rate is None:
            return u.inv(tid, "bad_fps")
        last_in = None
        last_out = None
        frames = 0
        for ev in events:
            src_in = u.int_in(ev["src_in"], 0, 1000000000)
            src_out = u.int_in(ev["src_out"], 0, 1000000000)
            rec_in = u.int_in(ev["rec_in"], 0, 1000000000)
            rec_out = u.int_in(ev["rec_out"], 0, 1000000000)
            if src_in is None or src_out is None or rec_in is None or rec_out is None:
                return u.inv(tid, "bad_time")
            if src_in >= src_out or rec_in >= rec_out:
                return u.inv(tid, "bad_range")
            if (src_out - src_in) != (rec_out - rec_in):
                return u.inv(tid, "dur_mismatch")
            if last_in is not None:
                if rec_in < last_out or rec_in <= last_in:
                    return u.inv(tid, "not_monotonic")
            last_in = rec_in
            last_out = rec_out
            frames += src_out - src_in
        return {"task_id": tid, "status": "valid", "events": len(events), "frames": frames, "fps": rate}

    def fn_check_ffmeta(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        duration = d.get("duration_ms")
        if duration is None or duration == "":
            missing.append("duration_ms")
        chapters = d.get("chapters")
        if chapters is None:
            missing.append("chapters")
        elif not isinstance(chapters, list):
            return u.inv(tid, "bad_chapters")
        elif len(chapters) == 0:
            missing.append("chapters")
        else:
            for idx in range(len(chapters)):
                ch = chapters[idx]
                if not isinstance(ch, dict):
                    return u.inv(tid, "bad_chapter")
                for field in ("title", "start_ms", "end_ms"):
                    val = ch.get(field)
                    if val is None or (isinstance(val, str) and len(val.strip()) == 0):
                        missing.append("chapters[%d].%s" % (idx, field))
        if missing:
            return u.need(tid, missing)
        total = u.int_in(duration, 1, 1000000000000)
        if total is None:
            return u.inv(tid, "bad_duration")
        cursor = 0
        for idx in range(len(chapters)):
            ch = chapters[idx]
            title = u.str_id(ch["title"])
            begin = u.int_in(ch["start_ms"], 0, 1000000000000)
            finish = u.int_in(ch["end_ms"], 0, 1000000000000)
            if title is None:
                return u.inv(tid, "bad_title")
            if begin is None or finish is None:
                return u.inv(tid, "bad_ms")
            if idx == 0 and begin != 0:
                return u.inv(tid, "bad_chapters")
            if idx > 0 and begin != cursor:
                return u.inv(tid, "bad_chapters")
            if finish <= begin:
                return u.inv(tid, "bad_chapters")
            cursor = finish
        if cursor != total:
            return u.inv(tid, "bad_chapters")
        return {"task_id": tid, "status": "valid", "chapters": len(chapters), "duration_ms": total}

    def fn_check_concat(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        clips = d.get("clips")
        if clips is None:
            missing.append("clips")
        elif not isinstance(clips, list):
            return u.inv(tid, "bad_clips")
        elif len(clips) == 0:
            missing.append("clips")
        else:
            for idx in range(len(clips)):
                clip = clips[idx]
                if not isinstance(clip, dict):
                    return u.inv(tid, "bad_clip")
                for field in ("codec", "w", "h", "tb", "pix", "ar"):
                    val = clip.get(field)
                    if val is None or (isinstance(val, str) and len(val.strip()) == 0):
                        missing.append("clips[%d].%s" % (idx, field))
        if missing:
            return u.need(tid, missing)
        reference = None
        for clip in clips:
            codec = u.str_id(clip["codec"], 40)
            width = u.int_in(clip["w"], 1, 100000)
            height = u.int_in(clip["h"], 1, 100000)
            pix = u.str_id(clip["pix"], 40)
            rate = u.int_in(clip["ar"], 1, 768000)
            raw_tb = clip["tb"]
            if not isinstance(raw_tb, str):
                return u.inv(tid, "bad_tb")
            nums = raw_tb.split("/")
            if len(nums) != 2 or not u.digits(nums[0]) or not u.digits(nums[1]):
                return u.inv(tid, "bad_tb")
            if len(nums[0]) > 9 or len(nums[1]) > 9:
                return u.inv(tid, "bad_tb")
            top = int(nums[0])
            bottom = int(nums[1])
            if top < 1 or bottom < 1 or top > 100000 or bottom > 100000:
                return u.inv(tid, "bad_tb")
            if codec is None or pix is None or width is None or height is None or rate is None:
                return u.inv(tid, "bad_clip")
            sig = (codec, width, height, top, bottom, pix, rate)
            if reference is None:
                reference = sig
            elif sig != reference:
                return u.inv(tid, "param_mismatch")
        return {"task_id": tid, "status": "valid", "clips": len(clips)}

    def fn_check_fonts(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        fonts = d.get("fonts")
        if fonts is None:
            missing.append("fonts")
        elif not isinstance(fonts, list):
            return u.inv(tid, "bad_fonts")
        elif len(fonts) == 0:
            missing.append("fonts")
        else:
            for idx in range(len(fonts)):
                font = fonts[idx]
                if not isinstance(font, dict):
                    return u.inv(tid, "bad_font")
                for field in ("name", "emb", "type", "unicode"):
                    val = font.get(field)
                    if val is None or (isinstance(val, str) and len(val.strip()) == 0):
                        missing.append("fonts[%d].%s" % (idx, field))
        if missing:
            return u.need(tid, missing)
        for font in fonts:
            name = u.str_id(font["name"], 80)
            kind = u.str_id(font["type"], 40)
            embedded = font["emb"]
            cmap = font["unicode"]
            if name is None or kind is None:
                return u.inv(tid, "bad_font")
            if not isinstance(embedded, bool) or not isinstance(cmap, bool):
                return u.inv(tid, "bad_font")
            if embedded is not True or cmap is not True:
                return u.inv(tid, "font_fail")
            if kind.replace(" ", "").lower().startswith("type3"):
                return u.inv(tid, "font_fail")
        return {"task_id": tid, "status": "valid", "fonts": len(fonts)}

    CHECK_FNS = {
        "ops-media-exif-iptc-credit-sync": fn_check_exif,
        "ops-media-fcpxml-resolve-edl": fn_check_edl,
        "ops-media-ffmpeg-chapter-ffmeta": fn_check_ffmeta,
        "ops-media-ffmpeg-concat-probe-qa": fn_check_concat,
        "ops-media-font-embed-pdf-preflight": fn_check_fonts,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_crop(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        out = []
        for k in ("source_w", "source_h", "ratio"):
            if k not in d or d[k] is None:
                out.append(k)
        if out:
            return u.need(tid, out)
        sw = u.int_in(d["source_w"], 2, 16384)
        sh = u.int_in(d["source_h"], 2, 16384)
        if sw is None:
            return u.inv(tid, "bad_source_w")
        if sh is None:
            return u.inv(tid, "bad_source_h")
        ratio = d["ratio"]
        if not isinstance(ratio, str):
            return u.inv(tid, "bad_ratio")
        if ratio == "16:9":
            rw, rh = 16, 9
        elif ratio == "9:16":
            rw, rh = 9, 16
        elif ratio == "1:1":
            rw, rh = 1, 1
        else:
            return u.inv(tid, "bad_ratio")
        a = sw - (sw & 1)
        b = sh - (sh & 1)
        if a * rh >= b * rw:
            ch = b
            cw = (b * rw // rh) & ~1
        else:
            cw = a
            ch = (a * rh // rw) & ~1
        if cw < 2 or ch < 2:
            return u.inv(tid, "crop_too_small")
        return {"task_id": tid, "status": "valid", "crop_w": cw, "crop_h": ch, "x": (sw - cw) // 2, "y": (sh - ch) // 2}

    def fn_check_av(tid, d, u):
        req = ("video_start_ms", "video_duration_ms", "audio_start_ms", "audio_duration_ms")
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vs = u.int_in(d["video_start_ms"], 0, 86400000)
        if vs is None:
            return u.inv(tid, "bad_video_start")
        vd = u.int_in(d["video_duration_ms"], 1, 86400000)
        if vd is None:
            return u.inv(tid, "bad_video_duration")
        ar = u.int_in(d["audio_start_ms"], 0, 86400000)
        if ar is None:
            return u.inv(tid, "bad_audio_start")
        ad = u.int_in(d["audio_duration_ms"], 1, 86400000)
        if ad is None:
            return u.inv(tid, "bad_audio_duration")
        s = abs(vs - ar)
        t = abs(vd - ad)
        ok = s <= 40 and t <= 40
        return {"task_id": tid, "status": "valid", "start_delta_ms": s, "duration_delta_ms": t, "ok": ok}

    def fn_check_wm(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("video_w", "video_h", "logo_w", "logo_h", "corner")
        miss = [k for k in req if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        vw = u.int_in(d["video_w"], 1, 16384)
        if vw is None:
            return u.inv(tid, "bad_video_w")
        vh = u.int_in(d["video_h"], 1, 16384)
        if vh is None:
            return u.inv(tid, "bad_video_h")
        lw = u.int_in(d["logo_w"], 1, 16384)
        if lw is None:
            return u.inv(tid, "bad_logo_w")
        lh = u.int_in(d["logo_h"], 1, 16384)
        if lh is None:
            return u.inv(tid, "bad_logo_h")
        c = d["corner"]
        if not isinstance(c, str) or c not in ("tl", "tr", "bl", "br"):
            return u.inv(tid, "bad_corner")
        mx = (vw * 5) // 100
        my = (vh * 5) // 100
        if lw + mx + mx > vw or lh + my + my > vh:
            return u.inv(tid, "logo_too_large")
        x = mx
        if c in ("tr", "br"):
            x = vw - lw - mx
        y = my
        if c in ("bl", "br"):
            y = vh - lh - my
        return {"task_id": tid, "status": "valid", "x": x, "y": y}

    def fn_check_vtt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = []
        for k in ("cue_text", "duration_ms"):
            if k not in d or d[k] is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        text = d["cue_text"]
        if not isinstance(text, str):
            return u.inv(tid, "bad_text")
        clean = text.strip()
        if len(clean) == 0:
            return u.inv(tid, "empty_text")
        dur = u.int_in(d["duration_ms"], 1, 3600000)
        if dur is None:
            return u.inv(tid, "bad_duration")
        n = len(clean)
        if n > 84:
            return u.inv(tid, "too_long")
        ws = clean.split()
        ok_words = True
        for w in ws:
            if len(w) > 42:
                ok_words = False
                break
        if not ok_words:
            return u.inv(tid, "word_too_long")
        l1 = clean
        l2 = ""
        if n > 42:
            found = False
            bd = None
            bl1 = ""
            bl2 = ""
            for i in range(1, len(ws)):
                x = " ".join(ws[:i])
                y = " ".join(ws[i:])
                if len(x) <= 42 and len(y) <= 42:
                    df = abs(len(x) - len(y))
                    if (not found) or df < bd:
                        found = True
                        bd = df
                        bl1 = x
                        bl2 = y
            if not found:
                return u.inv(tid, "line_overflow")
            l1, l2 = bl1, bl2
        if n * 1000 > 20 * dur:
            return u.inv(tid, "cps_exceeded")
        cm = u.div_he(n * 1000000, dur)
        return {"task_id": tid, "status": "valid", "line1": l1, "line2": l2, "chars": n, "cps_milli": cm}

    def fn_check_srt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in ("master_cues", "localized_cues") if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)

        def parse2(s):
            if not isinstance(s, str) or not s or len(s) > 400:
                return None
            out = {}
            for tok in s.split(";"):
                f = tok.split(":")
                if len(f) != 3:
                    return None
                if any((not p.isascii()) or (not p.isdigit()) or len(p) > 10 for p in f):
                    return None
                if len(f[0]) > 6:
                    return None
                cid = int(f[0])
                st = int(f[1])
                en = int(f[2])
                if cid < 1 or st < 0 or en <= st or cid in out:
                    return None
                out[cid] = (st, en)
            return out if out else None

        mm = parse2(d["master_cues"])
        if mm is None:
            return u.inv(tid, "bad_cues")
        ll = parse2(d["localized_cues"])
        if ll is None:
            return u.inv(tid, "bad_cues")
        common = []
        for cid in mm:
            if cid in ll:
                common.append(cid)
        bijection = len(mm) == len(ll) and len(common) == len(mm)
        maxd = 0
        for cid in common:
            for idx in (0, 1):
                delta = mm[cid][idx] - ll[cid][idx]
                if delta < 0:
                    delta = -delta
                if delta > maxd:
                    maxd = delta
        ok = bijection and maxd <= 100
        return {"task_id": tid, "status": "valid", "cue_count": len(mm), "max_delta_ms": maxd, "ok": ok}

    CHECK_FNS = {
        "ops-media-video-aspect-crop-plan": fn_check_crop,
        "ops-media-video-audio-av-sync": fn_check_av,
        "ops-media-video-watermark-coords": fn_check_wm,
        "ops-media-vtt-line-wrap-cps": fn_check_vtt,
        "ops-media-youtube-srt-multi-lang": fn_check_srt,
    }
    return CHECK_FNS


def _init_b3():
    def fn_video_storage_check(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = {"bitrate_mbps", "shoot_hours", "card_gb", "drive_tb"}
        for k in d.keys():
            if not isinstance(k, str) or k not in fields:
                return u.inv(tid, "bad_input")
        need_fields = []
        for f in ("bitrate_mbps", "shoot_hours", "card_gb", "drive_tb"):
            if f not in d:
                need_fields.append(f)
        if need_fields:
            return u.need(tid, need_fields)
        vals = []
        limits = (
            ("bitrate_mbps", 100000),
            ("shoot_hours", 100000),
            ("card_gb", 1000000),
            ("drive_tb", 100000),
        )
        for name, hi in limits:
            val = u.int_in(d[name], 1, hi)
            if val is None:
                return u.inv(tid, "bad_int")
            vals.append(val)
        bitrate, hours, card, drive = vals
        gb_hr = u.div_he(bitrate * 9, 20)
        total_gb = u.div_he(bitrate * hours * 9, 20)
        cards = -(-total_gb // card)
        three_gb = -(-(total_gb * 18) // 5)
        req_tb = -(-three_gb // 1000)
        drives = -(-req_tb // drive)
        return {
            "task_id": tid,
            "status": "valid",
            "gb_per_hr": gb_hr,
            "total_gb": total_gb,
            "cards": cards,
            "three_copy_gb": three_gb,
            "required_tb": req_tb,
            "drives": drives,
        }

    def fn_yt_chapters_check(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = {"title", "video_seconds", "chapters", "tags"}
        for k in d.keys():
            if not isinstance(k, str) or k not in fields:
                return u.inv(tid, "bad_input")
        need_fields = []
        for f in ("title", "video_seconds", "chapters", "tags"):
            if f not in d:
                need_fields.append(f)
        if need_fields:
            return u.need(tid, need_fields)
        title = d.get("title")
        if not isinstance(title, str):
            return u.inv(tid, "bad_input")
        video_seconds = u.int_in(d.get("video_seconds"), 1, 1000000)
        if video_seconds is None:
            return u.inv(tid, "bad_int")
        raw_ch = d.get("chapters")
        if not isinstance(raw_ch, list):
            return u.inv(tid, "bad_input")
        starts = []
        for ch in raw_ch:
            if not isinstance(ch, dict):
                return u.inv(tid, "bad_input")
            if len(ch) != 2 or "t" not in ch or "n" not in ch:
                return u.inv(tid, "bad_input")
            t = u.int_in(ch.get("t"), 0, 1000000)
            if t is None:
                return u.inv(tid, "bad_int")
            if not isinstance(ch.get("n"), str):
                return u.inv(tid, "bad_input")
            starts.append(t)
        raw_tags = d.get("tags")
        if not isinstance(raw_tags, list):
            return u.inv(tid, "bad_input")
        tag_chars = 0
        for tag in raw_tags:
            if not isinstance(tag, str):
                return u.inv(tid, "bad_input")
            tag_chars = tag_chars + len(tag)
        ok = True
        if len(title) < 1 or len(title) > 100:
            ok = False
        if len(starts) < 3 or tag_chars > 500:
            ok = False
        if ok:
            if starts[0] != 0:
                ok = False
        if ok:
            prev = -10
            for i, s in enumerate(starts):
                if s >= video_seconds:
                    ok = False
                    break
                if i > 0 and s - prev < 10:
                    ok = False
                    break
                prev = s
        if not ok:
            return u.inv(tid, "rule_violation")
        return {
            "task_id": tid,
            "status": "valid",
            "title_len": len(title),
            "chapter_count": len(starts),
            "total_tag_chars": tag_chars,
        }

    CHECK_FNS = {
        "video-storage-bitrate-calc": fn_video_storage_check,
        "youtube-chapters-tags-lint": fn_yt_chapters_check,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Video signalstats YMIN/YMAX/SATMAX dump to broadcast Rec.709 legal QA": "ops-media-broadcast-safe-luma-qa",
  "Color-grading .cube 3D LUT file to LUT_3D_SIZE count & float bounds QA": "ops-media-color-lut-cube-lint",
  "MPEG-DASH .mpd XML manifest to timeline continuity & bandwidth audit": "ops-media-dash-mpd-segment-qa",
  "Chapter timestamps + disc FPS to frame-accurate Blu-ray/MKV chapter XML": "ops-media-dvd-blu-chapter-xml",
  "Ebook cover image specs CSV vs KDP/Apple/Draft2Digital rules to QA JSON": "ops-media-ebook-cover-aspect-qa",
  "Photo EXIF/IPTC dump + photographer roster to missing-credit audit": "ops-media-exif-iptc-credit-sync",
  "Edit timecode notes + clip FPS to valid CMX 3600 EDL cut sheet": "ops-media-fcpxml-resolve-edl",
  "Timestamped chapter list + media ms duration to valid FFMETADATA1 file": "ops-media-ffmpeg-chapter-ffmeta",
  "Clip list ffprobe JSON to codec, pix_fmt & sample-rate concat blockers": "ops-media-ffmpeg-concat-probe-qa",
  "Print PDF pdffonts table dump to unembedded & Type3 font preflight QA": "ops-media-font-embed-pdf-preflight",
  "Source video WxH + target ratios (16:9/9:16/1:1) to even ffmpeg crop": "ops-media-video-aspect-crop-plan",
  "ffprobe video/audio stream timestamps to >40ms A/V skew & drift audit": "ops-media-video-audio-av-sync",
  "Target video WxH + logo PNG WxH + corner % to safe ffmpeg overlay expr": "ops-media-video-watermark-coords",
  "WebVTT captions to <=42 char/line, <=2 lines & <=20 CPS re-wrap plan": "ops-media-vtt-line-wrap-cps",
  "Master English SRT vs localized SRT tracks to cue-count & time drift": "ops-media-youtube-srt-multi-lang",
  "Camera codec Mbps + shoot hours + backup copies to exact TB storage plan": "video-storage-bitrate-calc",
  "Draft YouTube title, description, chapters & tags to upload-policy JSON": "youtube-chapters-tags-lint"
}

def _parse_scalar_val(s: str) -> Any:
    st = s.strip()
    if st == "null":
        return None
    if st == "true":
        return True
    if st == "false":
        return False
    if st.startswith(('"', "[", "{")):
        try:
            return _loads(st)
        except Exception:
            return s
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
        if st == "0" or (not st.startswith("0") and not st.startswith("-0")):
            return int(st)
    if len(st) <= 30 and st.isascii() and re.fullmatch(r"-?(?:0|[1-9][0-9]*)\.[0-9]+(?:[eE][+-]?[0-9]+)?", st):
        return float(st)
    return s


def _parse_messy_memo(raw_text: str) -> tuple[str | None, Any]:
    """Independently parse an unstructured text memo back into (task_id, payload) for verification."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        return None, None
    lines = raw_text.replace("\r\n", "\n").rstrip("\n").split("\n")
    if not lines:
        return None, None
    first = lines[0].strip()
    title = None
    for pref in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
        if first.startswith(pref):
            title = first[len(pref):].strip()
            break
    if not title or title not in TITLE_TO_TASK:
        return None, None
    tid = TITLE_TO_TASK[title]
    rest_lines = [ln for ln in lines[1:] if ln.strip()]
    if rest_lines and not rest_lines[0].startswith(("- ", "(", "Raw payload note: ")):
        body = rest_lines[1:]
    else:
        body = rest_lines
    if len(body) == 1 and body[0].strip() == "(no details provided)":
        return tid, None
    if len(body) == 1 and body[0].strip() == "(empty submission)":
        return tid, {}
    if len(body) == 1 and body[0].startswith("Raw payload note: "):
        try:
            return tid, _loads(body[0][len("Raw payload note: "):])
        except Exception:
            return tid, body[0][len("Raw payload note: "):]

    payload: dict[str, Any] = {}
    i = 0
    while i < len(body):
        ln = body[i]
        if ln.startswith("- ") and ln.endswith(" (multiline block):"):
            key = ln[2 : -len(" (multiline block):")]
            sub_lines: list[str] = []
            i += 1
            while i < len(body) and body[i].startswith("  | "):
                sub_lines.append(body[i][4:])
                i += 1
            payload[key] = "\n".join(sub_lines)
            continue
        m_list = re.fullmatch(r"- ([A-Za-z0-9_.-]+) \(\d+ entries\):", ln)
        if m_list:
            key = m_list.group(1)
            items: list[dict[str, Any]] = []
            i += 1
            while i < len(body) and re.match(r"^  \* item \d+:$", body[i]):
                obj: dict[str, Any] = {}
                i += 1
                while i < len(body) and body[i].startswith("    - ") and ": " in body[i]:
                    ik, iv = body[i][6:].split(": ", 1)
                    obj[ik] = _parse_scalar_val(iv)
                    i += 1
                items.append(obj)
            payload[key] = items
            continue
        if ln.startswith("- ") and ": " in ln:
            k, v_str = ln[2:].split(": ", 1)
            payload[k] = _parse_scalar_val(v_str)
        i += 1
    return tid, payload

def compute_expected(raw_input: str) -> tuple[str | None, dict[str, Any] | None]:
    tid, payload = _parse_messy_memo(raw_input)
    if tid is None or tid not in VERIFIERS:
        return None, None
    pre = _check_envelope(tid, payload)
    return (tid, pre) if pre is not None else (tid, VERIFIERS[tid](tid, payload, _H))


def check_runtime(raw_input: str, output_text: str) -> list[str]:
    if not isinstance(output_text, str) or not output_text.strip():
        return ["FIX: malformed syntax."]
    try:
        out = _loads(output_text.strip())
    except Exception:
        return ["FIX: malformed syntax."]
    if type(out) is not dict:
        return ["FIX: malformed syntax."]
    tid = out.get("task_id")
    if type(tid) is not str or tid not in VERIFIERS:
        if "workflow" in out and "fields" in out:
            wf_bad = out.get("workflow")
            if type(wf_bad) is not str or wf_bad not in VERIFIERS:
                return ["FIX: unknown workflow. Use the exact workflow slug from the mapping."]
            return ["FIX: bad JSON payload. Emit only workflow and fields."]
        return ["FIX: bad tag."]
    det_tid, exp = compute_expected(raw_input)
    if det_tid is None or exp is None:
        return ["FIX: bad req."]
    if tid != det_tid:
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
    return []


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    errs = check_runtime(case_obj["input"], output_text)
    if errs:
        return errs
    out = _loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict or not _eq(out, exp):
        return [f"FAIL: output mismatch vs expected for {case_obj.get('id')}"]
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
    errs = check_runtime(case_obj["input"], out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
