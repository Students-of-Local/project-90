#!/usr/bin/env python3
"""Deterministic renderer for ops-fit-tennis-elo-match-stats."""
from __future__ import annotations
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
import sys

KEY_TO_TASK = {
  "ops-fit-tennis-elo-match-stats": "ops-fit-tennis-elo-match-stats",
  "ops-fit-trail-ultra-vert-pace": "ops-fit-trail-ultra-vert-pace",
  "ops-fit-triathlon-brick-splits": "ops-fit-triathlon-brick-splits",
  "ops-fit-tss-ctl-atl-tsb-load": "ops-fit-tss-ctl-atl-tsb-load",
  "ops-fit-vdot-pace-zone-matrix": "ops-fit-vdot-pace-zone-matrix",
  "ops-fit-vo2-lactate-curve-fit": "ops-fit-vo2-lactate-curve-fit",
  "ops-fit-vo2max-cooper-rockport": "ops-fit-vo2max-cooper-rockport",
  "ops-fit-weekly-muscle-set-vol": "ops-fit-weekly-muscle-set-vol",
  "ops-fit-wilks-dots-powerlift": "ops-fit-wilks-dots-powerlift",
  "ops-fit-youth-playing-time-log": "ops-fit-youth-playing-time-log",
  "race-fueling-carb-plan": "race-fueling-carb-plan",
  "race-pace-splits-table": "race-pace-splits-table",
  "scuba-nitrox-mod-calc": "scuba-nitrox-mod-calc",
  "swim-track-heat-seeding": "swim-track-heat-seeding",
  "tournament-bracket-gen": "tournament-bracket-gen",
  "weight-trend-ewma-csv": "weight-trend-ewma-csv",
  "youth-sports-rotation-ics": "youth-sports-rotation-ics"
}
REQ_FIELDS = {
  "ops-fit-tennis-elo-match-stats": [
    "player",
    "surface",
    "rating",
    "opp_rating",
    "result"
  ],
  "ops-fit-trail-ultra-vert-pace": [
    "runner",
    "cutoff_min"
  ],
  "ops-fit-triathlon-brick-splits": [
    "athlete",
    "swim_m",
    "bike_mi",
    "run_mi",
    "swim_s",
    "t1_s",
    "bike_s",
    "t2_s",
    "run_s",
    "finish_s"
  ],
  "ops-fit-tss-ctl-atl-tsb-load": [
    "athlete"
  ],
  "ops-fit-vdot-pace-zone-matrix": [
    "runner",
    "distance",
    "race_seconds"
  ],
  "ops-fit-vo2-lactate-curve-fit": [
    "steps"
  ],
  "ops-fit-vo2max-cooper-rockport": [
    "test"
  ],
  "ops-fit-weekly-muscle-set-vol": [
    "sets",
    "map"
  ],
  "ops-fit-wilks-dots-powerlift": [
    "bodyweight_kg",
    "sex",
    "lifts"
  ],
  "ops-fit-youth-playing-time-log": [
    "roster",
    "slots",
    "min_play",
    "log"
  ],
  "race-fueling-carb-plan": [
    "duration_min",
    "carbs_per_hr",
    "sodium_per_hr",
    "fluid_ml_per_hr",
    "num_stations"
  ],
  "race-pace-splits-table": [
    "distance_m",
    "target_sec"
  ],
  "scuba-nitrox-mod-calc": [
    "o2_pct",
    "max_ppo2_tenths",
    "planned_depth_m"
  ],
  "swim-track-heat-seeding": [
    "lane_count"
  ],
  "tournament-bracket-gen": [
    "teams",
    "mode"
  ],
  "weight-trend-ewma-csv": [
    "unit"
  ],
  "youth-sports-rotation-ics": [
    "families",
    "schedule"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "ops-fit-tennis-elo-match-stats": [
    "opp_rating",
    "player",
    "rating",
    "result",
    "stats",
    "stats_csv",
    "surface"
  ],
  "ops-fit-trail-ultra-vert-pace": [
    "cutoff_min",
    "runner",
    "segments",
    "segments_csv"
  ],
  "ops-fit-triathlon-brick-splits": [
    "athlete",
    "bike_mi",
    "bike_s",
    "finish_s",
    "run_mi",
    "run_s",
    "swim_m",
    "swim_s",
    "t1_s",
    "t2_s"
  ],
  "ops-fit-tss-ctl-atl-tsb-load": [
    "athlete",
    "days",
    "days_csv"
  ],
  "ops-fit-vdot-pace-zone-matrix": [
    "distance",
    "race_seconds",
    "runner"
  ],
  "ops-fit-vo2-lactate-curve-fit": [
    "steps",
    "steps_csv"
  ],
  "ops-fit-vo2max-cooper-rockport": [
    "test",
    "test_csv"
  ],
  "ops-fit-weekly-muscle-set-vol": [
    "map",
    "sets",
    "sets_csv"
  ],
  "ops-fit-wilks-dots-powerlift": [
    "bodyweight_kg",
    "lifts",
    "lifts_csv",
    "sex"
  ],
  "ops-fit-youth-playing-time-log": [
    "log",
    "log_csv",
    "min_play",
    "roster",
    "slots"
  ],
  "race-fueling-carb-plan": [
    "carbs_per_hr",
    "duration_min",
    "fluid_ml_per_hr",
    "num_stations",
    "sodium_per_hr"
  ],
  "race-pace-splits-table": [
    "distance_m",
    "target_sec"
  ],
  "scuba-nitrox-mod-calc": [
    "max_ppo2_tenths",
    "o2_pct",
    "planned_depth_m"
  ],
  "swim-track-heat-seeding": [
    "entries",
    "entries_csv",
    "lane_count"
  ],
  "tournament-bracket-gen": [
    "mode",
    "teams"
  ],
  "weight-trend-ewma-csv": [
    "rows",
    "rows_csv",
    "unit"
  ],
  "youth-sports-rotation-ics": [
    "blackouts",
    "families",
    "families_csv",
    "schedule",
    "schedule_csv"
  ]
}.items()}
CSV_MODES = {
  "ops-fit-tennis-elo-match-stats": [
    ["stats", "stats_csv"]
  ],
  "ops-fit-trail-ultra-vert-pace": [
    ["segments", "segments_csv"]
  ],
  "ops-fit-tss-ctl-atl-tsb-load": [
    ["days", "days_csv"]
  ],
  "ops-fit-vo2-lactate-curve-fit": [
    ["steps", "steps_csv"]
  ],
  "ops-fit-vo2max-cooper-rockport": [
    ["test", "test_csv"]
  ],
  "ops-fit-weekly-muscle-set-vol": [
    ["sets", "sets_csv"]
  ],
  "ops-fit-wilks-dots-powerlift": [
    ["lifts", "lifts_csv"]
  ],
  "ops-fit-youth-playing-time-log": [
    ["log", "log_csv"]
  ],
  "swim-track-heat-seeding": [
    ["entries", "entries_csv"]
  ],
  "weight-trend-ewma-csv": [
    ["rows", "rows_csv"]
  ],
  "youth-sports-rotation-ics": [
    ["families", "families_csv"],
    ["schedule", "schedule_csv"]
  ]
}
AMBIGUITY_ERRORS = {
  "weight-trend-ewma-csv": {
    "rows": "ambiguous_rows"
  },
  "youth-sports-rotation-ics": {
    "families": "ambiguous_families",
    "schedule": "ambiguous_schedule"
  }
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
    req = REQ_FIELDS[tid]
    allowed = ALLOWED_FIELDS[tid]
    pairs = CSV_MODES.get(tid, [])
    if payload is None:
        if pairs:
            miss = [k for k in req if all(k not in pair for pair in pairs)]
            for jf, cf in pairs:
                miss.append(cf if cf in req else jf)
            return _H.need(tid, miss)
        return _H.need(tid, list(req))
    if type(payload) is not dict:
        return _H.inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset(allowed):
        return _H.inv(tid, "bad_shape")
    if pairs:
        ambig = AMBIGUITY_ERRORS.get(tid, {})
        for jf, cf in pairs:
            if payload.get(jf) is not None and payload.get(cf) is not None:
                return _H.inv(tid, ambig.get(jf, "bad_shape"))
        alt = {x for pair in pairs for x in pair}
        miss = [k for k in req if k not in alt and (k not in payload or payload.get(k) is None)]
        for jf, cf in pairs:
            if cf in payload:
                if payload.get(cf) is None:
                    miss.append(cf)
            elif jf not in payload or payload.get(jf) is None:
                miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    def fn_render_tennis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = [k for k in ("player", "surface", "rating", "opp_rating", "result") if k not in d or d[k] is None]
        if need:
            return u.need(tid, sorted(need))
        has_j = "stats" in d and d["stats"] is not None
        has_c = "stats_csv" in d and d["stats_csv"] is not None
        if not has_j and not has_c:
            return u.need(tid, ["stats"])
        player = u.str_id(d["player"])
        surface = d["surface"]
        result = d["result"]
        rating = u.int_in(d["rating"], 0, 4000)
        opp = u.int_in(d["opp_rating"], 0, 4000)
        if player is None or rating is None or opp is None or surface not in ("hard", "clay", "grass") or result not in ("win", "loss"):
            return u.inv(tid, "bad_input")
        rows = []
        if has_j:
            st = d["stats"]
            if not isinstance(st, list) or len(st) < 1 or len(st) > 50:
                return u.inv(tid, "bad_input")
            for it in st:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                a = u.int_in(it.get("serve_won"), 0, 100000)
                b = u.int_in(it.get("serve_played"), 0, 100000)
                c = u.int_in(it.get("return_won"), 0, 100000)
                e = u.int_in(it.get("return_played"), 0, 100000)
                if a is None or b is None or c is None or e is None:
                    return u.inv(tid, "bad_input")
                rows.append((a, b, c, e))
        else:
            raw = d["stats_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("serve_won", "serve_played", "return_won", "return_played"), 50)
            if parsed is None or len(parsed) < 1:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 4:
                    return u.inv(tid, "bad_input")
                a = u.csv_int(r[0], 0, 100000)
                b = u.csv_int(r[1], 0, 100000)
                c = u.csv_int(r[2], 0, 100000)
                e = u.csv_int(r[3], 0, 100000)
                if a is None or b is None or c is None or e is None:
                    return u.inv(tid, "bad_input")
                rows.append((a, b, c, e))
        sw = sum(x[0] for x in rows)
        sp = sum(x[1] for x in rows)
        rw = sum(x[2] for x in rows)
        rp = sum(x[3] for x in rows)
        if sp < 1 or rp < 1 or sw > sp or rw > rp:
            return u.inv(tid, "bad_input")
        sc = 1000000000000
        base = 1005773062960
        diff = opp - rating
        if diff >= 0:
            ex = diff
            res = sc
            b = base
            while ex > 0:
                if ex & 1:
                    res = (res * b) // sc
                b = (b * b) // sc
                ex >>= 1
            ratio = res
        else:
            ex = -diff
            res = sc
            b = base
            while ex > 0:
                if ex & 1:
                    res = (res * b) // sc
                b = (b * b) // sc
                ex >>= 1
            ratio = (sc * sc) // res
        exp_sc = (sc * sc) // (sc + ratio)
        s_sc = sc if result == "win" else 0
        delta = u.div_he(32 * (s_sc - exp_sc), sc)
        won = sw + rw
        total = sp + rp
        return {
            "task_id": tid, "status": "valid", "player": player, "surface": surface,
            "serve_pct_cbp": u.div_he(sw * 10000, sp), "return_pct_cbp": u.div_he(rw * 10000, rp),
            "points_won": won, "points_lost": total - won, "points_total": total,
            "elo_delta": delta, "rating_after": rating + delta,
        }

    def fn_render_trail(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = [k for k in ("runner", "cutoff_min") if k not in d or d[k] is None]
        if need:
            return u.need(tid, sorted(need))
        has_j = "segments" in d and d["segments"] is not None
        has_c = "segments_csv" in d and d["segments_csv"] is not None
        if not has_j and not has_c:
            return u.need(tid, ["segments"])
        runner = u.str_id(d["runner"])
        cutoff = u.int_in(d["cutoff_min"], 1, 100000)
        if runner is None or cutoff is None:
            return u.inv(tid, "bad_input")
        rows = []
        if has_j:
            seg = d["segments"]
            if not isinstance(seg, list) or len(seg) < 1 or len(seg) > 50:
                return u.inv(tid, "bad_input")
            for it in seg:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                mi = u.int_in(it.get("miles"), 1, 1000)
                vf = u.int_in(it.get("vert_ft"), 0, 100000)
                if mi is None or vf is None:
                    return u.inv(tid, "bad_input")
                rows.append((mi, vf))
        else:
            raw = d["segments_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("miles", "vert_ft"), 50)
            if parsed is None or len(parsed) < 1:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 2:
                    return u.inv(tid, "bad_input")
                mi = u.csv_int(r[0], 1, 1000)
                vf = u.csv_int(r[1], 0, 100000)
                if mi is None or vf is None:
                    return u.inv(tid, "bad_input")
                rows.append((mi, vf))
        total_sec = 0
        total_mi = 0
        gaps = []
        for mi, vf in rows:
            leg = mi * 720 + u.div_he(vf * 1800, 1000)
            total_sec += leg
            total_mi += mi
            gaps.append(u.div_he(leg, mi))
        cutoff_sec = cutoff * 60
        if total_sec > cutoff_sec:
            return u.inv(tid, "cutoff_exceeded")
        return {
            "task_id": tid, "status": "valid", "runner": runner,
            "total_seconds": total_sec, "cutoff_seconds": cutoff_sec,
            "gap_sec_per_mile": u.div_he(total_sec, total_mi),
            "segment_gap_sec_per_mile": gaps,
            "clears_cutoff": True,
        }

    def fn_render_tri(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("athlete", "swim_m", "bike_mi", "run_mi", "swim_s", "t1_s", "bike_s", "t2_s", "run_s", "finish_s")
        need = [k for k in keys if k not in d or d[k] is None]
        if need:
            return u.need(tid, sorted(need))
        ath = u.str_id(d["athlete"])
        sm = u.int_in(d["swim_m"], 1, 10000)
        bm = u.int_in(d["bike_mi"], 1, 500)
        rm = u.int_in(d["run_mi"], 1, 200)
        ss = u.int_in(d["swim_s"], 1, 100000)
        t1 = u.int_in(d["t1_s"], 0, 100000)
        bs = u.int_in(d["bike_s"], 1, 300000)
        t2 = u.int_in(d["t2_s"], 0, 100000)
        rs = u.int_in(d["run_s"], 1, 300000)
        fs = u.int_in(d["finish_s"], 1, 600000)
        if None in (ath, sm, bm, rm, ss, t1, bs, t2, rs, fs):
            return u.inv(tid, "bad_input")
        leg_sum = ss + t1 + bs + t2 + rs
        if leg_sum != fs:
            return u.inv(tid, "sum_mismatch")
        return {
            "task_id": tid, "status": "valid", "athlete": ath,
            "leg_sum_seconds": leg_sum, "finish_seconds": fs,
            "swim_cs_per_100m": u.div_he(ss * 10000, sm),
            "bike_cph": u.div_he(bm * 360000, bs),
            "run_cs_per_mile": u.div_he(rs * 100, rm),
        }

    def fn_render_tss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "athlete" not in d or d["athlete"] is None:
            return u.need(tid, ["athlete"])
        has_j = "days" in d and d["days"] is not None
        has_c = "days_csv" in d and d["days_csv"] is not None
        if not has_j and not has_c:
            return u.need(tid, ["days"])
        ath = u.str_id(d["athlete"])
        if ath is None:
            return u.inv(tid, "bad_input")
        pairs = []
        if has_j:
            days = d["days"]
            if not isinstance(days, list) or len(days) < 2 or len(days) > 50:
                return u.inv(tid, "bad_input")
            for it in days:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                dt = u.parse_date(it.get("date"))
                tv = u.int_in(it.get("tss"), 0, 1000)
                if dt is None or tv is None:
                    return u.inv(tid, "bad_input")
                pairs.append((dt, tv))
        else:
            raw = d["days_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            parsed = u.parse_csv(raw, ("date", "tss"), 50)
            if parsed is None or len(parsed) < 2:
                return u.inv(tid, "bad_input")
            for r in parsed:
                if not isinstance(r, list) or len(r) != 2:
                    return u.inv(tid, "bad_input")
                dt = u.parse_date(r[0])
                tv = u.csv_int(r[1], 0, 1000)
                if dt is None or tv is None:
                    return u.inv(tid, "bad_input")
                pairs.append((dt, tv))
        prev = None
        for dt, tv in pairs:
            if prev is not None and dt.toordinal() - prev.toordinal() != 1:
                return u.inv(tid, "date_gap")
            prev = dt
        sc = 1000000
        ctl = 0
        atl = 0
        for dt, tv in pairs:
            target = tv * sc
            ctl = ctl + u.div_he(target - ctl, 42)
            atl = atl + u.div_he(target - atl, 7)
        return {
            "task_id": tid, "status": "valid", "athlete": ath,
            "days_count": len(pairs),
            "ctl_centi": u.div_he(ctl, 10000),
            "atl_centi": u.div_he(atl, 10000),
            "tsb_centi": u.div_he(ctl - atl, 10000),
        }

    def fn_render_vdot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = [k for k in ("runner", "distance", "race_seconds") if k not in d or d[k] is None]
        if need:
            return u.need(tid, sorted(need))
        runner = u.str_id(d["runner"])
        dist_key = d["distance"]
        secs = u.int_in(d["race_seconds"], 600, 30000)
        if runner is None or secs is None or dist_key not in ("5k", "10k", "hm"):
            return u.inv(tid, "bad_input")
        dist = 5000 if dist_key == "5k" else (10000 if dist_key == "10k" else 21097)
        sc = 1000000
        v = u.div_he(dist * 60 * sc, secs)
        vo2 = -4600000 + u.div_he(182258 * v, 1000000) + u.div_he(104 * v * v, 1000000000000)
        pct = 1000000 - secs * 10
        if pct <= 0:
            return u.inv(tid, "bad_input")
        vd_sc = u.div_he(vo2 * 1000000, pct)
        vd = u.div_he(vd_sc, 10000)
        easy = max(1, 66000 - 5 * (vd - 3000))
        mar = max(1, easy - 8000)
        thr = max(1, mar - 6000)
        itv = max(1, thr - 5000)
        rep = max(1, itv - 4000)
        return {
            "task_id": tid, "status": "valid", "runner": runner, "distance": dist_key,
            "vdot_centi": vd,
            "zone_pace_cs_per_mile": [easy, mar, thr, itv, rep],
        }

    RENDER_FNS = {
        "ops-fit-tennis-elo-match-stats": fn_render_tennis,
        "ops-fit-trail-ultra-vert-pace": fn_render_trail,
        "ops-fit-triathlon-brick-splits": fn_render_tri,
        "ops-fit-tss-ctl-atl-tsb-load": fn_render_tss,
        "ops-fit-vdot-pace-zone-matrix": fn_render_vdot,
    }
    return RENDER_FNS


def _init_b1():
    def fn_render_lactate(tid, d, u):
        bad = u.inv(tid, "invalid")
        if not isinstance(d, dict):
            return bad
        def dec(v):
            if type(v) is int:
                return v * 1000 if -1 < v < 31 else None
            if not isinstance(v, str) or not v or len(v) > 12:
                return None
            p = v.split(".")
            if len(p) == 1:
                ip, fp = p[0], ""
            elif len(p) == 2:
                ip, fp = p[0], p[1]
            else:
                return None
            if not u.digits(ip) or len(ip) > 5 or (fp and (not u.digits(fp) or len(fp) > 3)):
                return None
            x = int(ip) * 1000 + (int((fp + "000")[:3]) if fp else 0)
            return x if x <= 30000 else None
        raw, csv = d.get("steps"), d.get("steps_csv")
        if raw is None and csv is None:
            return u.need(tid, ["steps"])
        rows = []
        if csv is not None:
            if not isinstance(csv, str):
                return bad
            tab = u.parse_csv(csv, ("watts", "hr", "lactate"), 50)
            if tab is None:
                return bad
            for r in tab:
                if not isinstance(r, list) or len(r) != 3:
                    return bad
                w, h, l = u.csv_int(r[0], 50, 600), u.csv_int(r[1], 60, 230), dec(r[2])
                if w is None or h is None or l is None:
                    return bad
                rows.append((w, h, l))
        else:
            if not isinstance(raw, list):
                return bad
            for it in raw:
                if not isinstance(it, dict):
                    return bad
                w, h, l = u.int_in(it.get("watts"), 50, 600), u.int_in(it.get("hr"), 60, 230), dec(it.get("lactate"))
                if w is None or h is None or l is None:
                    return bad
                rows.append((w, h, l))
        if len(rows) < 2:
            return bad
        for i in range(1, len(rows)):
            if rows[i][0] <= rows[i - 1][0]:
                return bad
        out = {"task_id": tid, "status": "valid"}
        for key, t in (("lt1", 2000), ("lt2", 4000)):
            val = None
            for r in rows:
                if r[2] == t:
                    val = (r[0], r[1])
                    break
            if val is None:
                for i in range(len(rows) - 1):
                    a, b = rows[i], rows[i + 1]
                    l1, l2 = a[2], b[2]
                    if (l1 < t < l2) or (l2 < t < l1):
                        den = l2 - l1
                        nw = a[0] * den + (b[0] - a[0]) * (t - l1)
                        nh = a[1] * den + (b[1] - a[1]) * (t - l1)
                        if den < 0:
                            den, nw, nh = -den, -nw, -nh
                        val = (u.div_he(nw, den), u.div_he(nh, den))
                        break
            if val is None:
                return bad
            out[key + "_watts"], out[key + "_hr"] = val
        return out

    def fn_render_cooper(tid, d, u):
        bad = u.inv(tid, "invalid")
        if not isinstance(d, dict):
            return bad
        raw, csv = d.get("test"), d.get("test_csv")
        if raw is None and csv is None:
            return u.need(tid, ["test"])
        if csv is not None:
            if not isinstance(csv, str):
                return bad
            tab = u.parse_csv(csv, ("protocol", "distance_m", "mile_time_s", "hr", "age", "weight_kg", "sex"), 5)
            if tab is None or len(tab) != 1 or not isinstance(tab[0], list) or len(tab[0]) != 7:
                return bad
            r = tab[0]
            protocol, sex = r[0], r[6]
            distance, mile = u.csv_int(r[1], 0, 10000), u.csv_int(r[2], 0, 2000)
            hr, age, wt = u.csv_int(r[3], 60, 220), u.csv_int(r[4], 10, 100), u.csv_int(r[5], 30, 300)
        else:
            if not isinstance(raw, dict):
                return bad
            protocol, sex = raw.get("protocol"), raw.get("sex")
            distance, mile = u.int_in(raw.get("distance_m"), 0, 10000), u.int_in(raw.get("mile_time_s"), 0, 2000)
            hr = u.int_in(raw.get("hr"), 60, 220)
            age, wt = u.int_in(raw.get("age"), 10, 100), u.int_in(raw.get("weight_kg"), 30, 300)
        if not isinstance(protocol, str) or not isinstance(sex, str) or sex not in ("male", "female"):
            return bad
        if distance is None or mile is None or hr is None or age is None or wt is None:
            return bad
        if protocol == "cooper":
            if distance < 1000 or distance > 5000:
                return bad
            v = u.div_he((distance * 10 - 5049) * 10, 4473)
        elif protocol == "rockport":
            if mile < 180 or mile > 1200:
                return bad
            den = 3000000000
            num = 132853 * 3000000 - wt * 220462 * 769 * 3 - 3877 * 300000 * age
            num -= 32649 * mile * 5000 + 1565 * 300000 * hr
            if sex == "male":
                num += 6315 * 3000000
            v = u.div_he(num, den)
        else:
            return bad
        p = u.div_he(v * 100, 60 if sex == "male" else 50)
        if p < 0:
            p = 0
        if p > 100:
            p = 100
        return {"task_id": tid, "status": "valid", "vo2max": v, "percentile": p}

    def fn_render_sets(tid, d, u):
        bad = u.inv(tid, "invalid")
        if not isinstance(d, dict):
            return bad
        raw, csv, mp = d.get("sets"), d.get("sets_csv"), d.get("map")
        miss = []
        if raw is None and csv is None:
            miss.append("sets")
        if mp is None:
            miss.append("map")
        if miss:
            return u.need(tid, miss)
        if not isinstance(mp, dict) or not mp:
            return bad
        clean = {}
        for ex, ms in mp.items():
            if not isinstance(ex, str) or not ex or len(ex) > 20:
                return bad
            if not isinstance(ms, list) or not ms or len(ms) > 5:
                return bad
            arr = []
            for m in ms:
                if not isinstance(m, str) or not m or len(m) > 20:
                    return bad
                if m not in arr:
                    arr.append(m)
            clean[ex] = arr
        entries = []
        if csv is not None:
            if not isinstance(csv, str):
                return bad
            tab = u.parse_csv(csv, ("exercise", "rpe", "sets"), 50)
            if tab is None:
                return bad
            for r in tab:
                if not isinstance(r, list) or len(r) != 3:
                    return bad
                ex, rpe, n = r[0], u.csv_int(r[1], 1, 10), u.csv_int(r[2], 1, 20)
                if not isinstance(ex, str) or rpe is None or n is None:
                    return bad
                entries.append((ex, rpe, n))
        else:
            if not isinstance(raw, list):
                return bad
            for it in raw:
                if not isinstance(it, dict):
                    return bad
                ex = it.get("exercise")
                rpe, n = u.int_in(it.get("rpe"), 1, 10), u.int_in(it.get("sets"), 1, 20)
                if not isinstance(ex, str) or rpe is None or n is None:
                    return bad
                entries.append((ex, rpe, n))
        vol = {}
        hard = 0
        for ex, rpe, n in entries:
            if rpe < 6:
                continue
            if ex not in clean:
                return bad
            hard += n
            for idx, m in enumerate(clean[ex]):
                p, s = vol.get(m, (0, 0))
                vol[m] = (p + 2 * n, s) if idx == 0 else (p, s + n)
        muscles = []
        for ms in clean.values():
            for m in ms:
                if m not in muscles:
                    muscles.append(m)
        rows = []
        for m in sorted(muscles):
            p, s = vol.get(m, (0, 0))
            rows.append({"muscle": m, "primary_half": p, "secondary_half": s, "total_half": p + s})
        return {"task_id": tid, "status": "valid", "hard_sets": hard, "rows": rows}

    def fn_render_powerlift(tid, d, u):
        bad = u.inv(tid, "invalid")
        if not isinstance(d, dict):
            return bad
        bw_v, sex, raw, csv = d.get("bodyweight_kg"), d.get("sex"), d.get("lifts"), d.get("lifts_csv")
        miss = []
        if bw_v is None:
            miss.append("bodyweight_kg")
        if sex is None:
            miss.append("sex")
        if raw is None and csv is None:
            miss.append("lifts")
        if miss:
            return u.need(tid, miss)
        bw = u.int_in(bw_v, 30, 300)
        if bw is None or not isinstance(sex, str) or sex not in ("male", "female"):
            return bad
        entries = []
        if csv is not None:
            if not isinstance(csv, str):
                return bad
            tab = u.parse_csv(csv, ("lift", "attempt", "kg", "good"), 30)
            if tab is None:
                return bad
            for r in tab:
                if not isinstance(r, list) or len(r) != 4:
                    return bad
                lift, att, kg, ok = r[0], u.csv_int(r[1], 1, 3), u.csv_int(r[2], 1, 1000), u.csv_bool(r[3])
                if not isinstance(lift, str) or att is None or kg is None or ok is None:
                    return bad
                entries.append((lift, att, kg, ok))
        else:
            if not isinstance(raw, list):
                return bad
            for it in raw:
                if not isinstance(it, dict):
                    return bad
                lift = it.get("lift")
                att, kg = u.int_in(it.get("attempt"), 1, 3), u.int_in(it.get("kg"), 1, 1000)
                ok = it.get("good")
                if isinstance(ok, bool):
                    pass
                elif isinstance(ok, str):
                    ok = u.csv_bool(ok)
                else:
                    ok = None
                if not isinstance(lift, str) or att is None or kg is None or ok is None:
                    return bad
                entries.append((lift, att, kg, ok))
        best = {}
        for lift, att, kg, ok in entries:
            if lift not in ("squat", "bench", "deadlift"):
                return bad
            if ok and (lift not in best or kg > best[lift]):
                best[lift] = kg
        if len(best) != 3:
            return bad
        total = best["squat"] + best["bench"] + best["deadlift"]
        if sex == "male":
            ca, cb, cc, cd, ce = -3077507600000, 240900756000, -1918759221, 7391293, -10930
            ga, gb, gc = 119972839, 102518162, 921
        else:
            ca, cb, cc, cd, ce = -579628800000, 136175032000, -1126655495, 5158568, -10706
            ga, gb, gc = 61032796, 104559282, 3048
        sc = 10000000000
        b2 = bw * bw
        den = ca + cb * bw + cc * b2 + cd * b2 * bw + ce * b2 * b2
        if den <= 0:
            return bad
        dots = u.div_he(total * 500 * sc, den)
        S = 1000000000
        x = u.div_he(gc * bw * S, 100000)
        term = S
        etot = S
        for k in range(1, 25):
            term = u.div_he(term * (-x), S * k)
            etot += term
        den_fp = ga * S - gb * etot
        if den_fp <= 0:
            return bad
        gl = u.div_he(total * 100 * 100000 * S, den_fp)
        return {"task_id": tid, "status": "valid", "total_kg": total, "dots": dots, "ipf_gl": gl}

    def fn_render_youth(tid, d, u):
        bad = u.inv(tid, "invalid")
        if not isinstance(d, dict):
            return bad
        roster, slots_v, min_v, raw, csv = d.get("roster"), d.get("slots"), d.get("min_play"), d.get("log"), d.get("log_csv")
        miss = []
        if roster is None:
            miss.append("roster")
        if slots_v is None:
            miss.append("slots")
        if min_v is None:
            miss.append("min_play")
        if raw is None and csv is None:
            miss.append("log")
        if miss:
            return u.need(tid, miss)
        if not isinstance(roster, list) or not roster or len(roster) > 30:
            return bad
        names = []
        for p in roster:
            if not isinstance(p, str) or not p or len(p) > 20 or p in names:
                return bad
            names.append(p)
        slots, minimum = u.int_in(slots_v, 1, 20), u.int_in(min_v, 0, 100)
        if slots is None or minimum is None:
            return bad
        entries = []
        if csv is not None:
            if not isinstance(csv, str):
                return bad
            tab = u.parse_csv(csv, ("period", "active"), 100)
            if tab is None:
                return bad
            for r in tab:
                if not isinstance(r, list) or len(r) != 2 or not isinstance(r[1], str):
                    return bad
                per = u.csv_int(r[0], 1, 200)
                if per is None or not r[1]:
                    return bad
                entries.append((per, r[1].split(";")))
        else:
            if not isinstance(raw, list):
                return bad
            for it in raw:
                if not isinstance(it, dict):
                    return bad
                per = u.int_in(it.get("period"), 1, 200)
                act = it.get("active")
                if isinstance(act, str):
                    act = act.split(";")
                elif isinstance(act, list):
                    for x in act:
                        if not isinstance(x, str):
                            return bad
                else:
                    return bad
                if per is None or not act:
                    return bad
                entries.append((per, act))
        periods = []
        counts = {}
        for p in names:
            counts[p] = 0
        for per, act in entries:
            if per in periods or len(act) != slots:
                return bad
            periods.append(per)
            used = []
            for p in act:
                if not isinstance(p, str) or p not in names or p in used:
                    return bad
                used.append(p)
                counts[p] += 1
        if not periods or sorted(periods) != list(range(1, len(periods) + 1)):
            return bad
        rows = []
        for p in sorted(names):
            rows.append({"player": p, "active_periods": counts[p], "below_min": counts[p] < minimum})
        return {"task_id": tid, "status": "valid", "periods": len(periods), "team_slots": len(periods) * slots, "rows": rows}

    RENDER_FNS = {
        "ops-fit-vo2-lactate-curve-fit": fn_render_lactate,
        "ops-fit-vo2max-cooper-rockport": fn_render_cooper,
        "ops-fit-weekly-muscle-set-vol": fn_render_sets,
        "ops-fit-wilks-dots-powerlift": fn_render_powerlift,
        "ops-fit-youth-playing-time-log": fn_render_youth,
    }
    return RENDER_FNS


def _init_b2():
    def fn_render_race_fueling(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            req = ("duration_min", "carbs_per_hr", "sodium_per_hr", "fluid_ml_per_hr", "num_stations")
            missing = [k for k in req if k not in d or d[k] is None]
            if missing:
                return u.need(tid, sorted(missing))
            dur = u.int_in(d["duration_min"], 1, 1440)
            carb = u.int_in(d["carbs_per_hr"], 0, 400)
            sod = u.int_in(d["sodium_per_hr"], 0, 4000)
            flu = u.int_in(d["fluid_ml_per_hr"], 0, 3000)
            stn = u.int_in(d["num_stations"], 1, 24)
            if dur is None or carb is None or sod is None or flu is None or stn is None:
                return u.inv(tid, "bad_input")
            tc = u.div_he(dur * carb, 60)
            ts = u.div_he(dur * sod, 60)
            tf = u.div_he(dur * flu, 60)
            sched = []
            for i in range(1, stn + 1):
                sched.append({
                    "station": i,
                    "minute": u.div_he(dur * i, stn),
                    "cum_carbs_g": u.div_he(tc * i, stn),
                    "cum_sodium_mg": u.div_he(ts * i, stn),
                    "cum_fluid_ml": u.div_he(tf * i, stn),
                })
            return {"task_id": tid, "status": "valid", "total_carbs_g": tc, "total_sodium_mg": ts, "total_fluid_ml": tf, "stations": sched}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_race_pace(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            missing = [k for k in ("distance_m", "target_sec") if k not in d or d[k] is None]
            if missing:
                return u.need(tid, sorted(missing))
            dist = u.int_in(d["distance_m"], 100, 100000)
            target = u.int_in(d["target_sec"], 1, 360000)
            if dist is None or target is None:
                return u.inv(tid, "bad_input")
            n = (dist + 999) // 1000
            pace_km = u.div_he(target * 1000, dist)
            pace_mi = u.div_he(target * 1609344, dist * 1000)
            splits = []
            prev = 0
            for i in range(1, n + 1):
                elapsed = u.div_he(target * i, n)
                splits.append({"km": i, "elapsed_sec": elapsed, "split_sec": elapsed - prev})
                prev = elapsed
            return {"task_id": tid, "status": "valid", "distance_m": dist, "target_sec": target, "pace_sec_per_km": pace_km, "pace_sec_per_mile": pace_mi, "split_count": n, "splits": splits}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_scuba(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            req = ("o2_pct", "max_ppo2_tenths", "planned_depth_m")
            missing = [k for k in req if k not in d or d[k] is None]
            if missing:
                return u.need(tid, sorted(missing))
            o2 = u.int_in(d["o2_pct"], 21, 99)
            ppo2 = u.int_in(d["max_ppo2_tenths"], 10, 20)
            dep = u.int_in(d["planned_depth_m"], 1, 200)
            if o2 is None or ppo2 is None or dep is None:
                return u.inv(tid, "bad_input")
            mod_m = (100 * ppo2 - 10 * o2) // o2
            mod_ft = ((10 * ppo2 - o2) * 33) // o2
            ead_m = ((100 - o2) * (dep + 10) - 790) // 79
            best = (100 * ppo2) // (dep + 10)
            return {"task_id": tid, "status": "valid", "mod_m": mod_m, "mod_ft": mod_ft, "ead_m": ead_m, "best_mix_pct": best}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_swim(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            missing = []
            if "lane_count" not in d or d["lane_count"] is None:
                missing.append("lane_count")
            has_j = "entries" in d and d["entries"] is not None and d["entries"] != ""
            has_c = "entries_csv" in d and d["entries_csv"] is not None and d["entries_csv"] != ""
            if not has_j and not has_c:
                missing.append("entries_csv")
            if missing:
                return u.need(tid, sorted(missing))
            lc = u.int_in(d["lane_count"], 4, 10)
            if lc is None or lc not in (4, 6, 8, 10):
                return u.inv(tid, "bad_input")
            entries = []
            seen = set()
            if has_j:
                raw = d["entries"]
                if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 50:
                    return u.inv(tid, "bad_input")
                for item in raw:
                    if not isinstance(item, dict) or "name" not in item or "time_cs" not in item:
                        return u.inv(tid, "bad_input")
                    nm = u.str_id(item["name"], cap=80)
                    tm = u.int_in(item["time_cs"], 1, 100000000)
                    if nm is None or tm is None or nm in seen:
                        return u.inv(tid, "bad_input")
                    seen.add(nm)
                    entries.append((nm, tm))
            else:
                raw = d["entries_csv"]
                if not isinstance(raw, str):
                    return u.inv(tid, "bad_input")
                rows = u.parse_csv(raw, ("name", "time_cs"), max_rows=50)
                if rows is None or len(rows) < 1 or len(rows) > 50:
                    return u.inv(tid, "bad_input")
                for row in rows:
                    if not isinstance(row, list) or len(row) != 2:
                        return u.inv(tid, "bad_input")
                    nm = u.str_id(row[0], cap=80)
                    tm = u.csv_int(row[1], 1, 100000000)
                    if nm is None or tm is None or nm in seen:
                        return u.inv(tid, "bad_input")
                    seen.add(nm)
                    entries.append((nm, tm))
            entries.sort(key=lambda x: (x[1], x[0]))
            n = len(entries)
            h = (n + lc - 1) // lc
            order = []
            left = lc // 2
            right = left + 1
            for k in range(lc // 2):
                order.append(left - k)
                order.append(right + k)
            sheet = []
            for r in range(n):
                nm, tm = entries[r]
                hi = h - 1 - (r // lc)
                lane = order[r % lc]
                sheet.append({"heat": hi + 1, "lane": lane, "name": nm, "time_cs": tm})
            sheet.sort(key=lambda x: (x["heat"], x["lane"]))
            return {"task_id": tid, "status": "valid", "lane_count": lc, "heat_count": h, "athlete_count": n, "heat_sheet": sheet}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_render_tournament(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            missing = [k for k in ("teams", "mode") if k not in d or d[k] is None]
            if missing:
                return u.need(tid, sorted(missing))
            raw = d["teams"]
            if not isinstance(raw, list) or len(raw) < 2 or len(raw) > 16:
                return u.inv(tid, "bad_input")
            teams = []
            seen = set()
            for x in raw:
                if not isinstance(x, str):
                    return u.inv(tid, "bad_input")
                nm = u.str_id(x, cap=80)
                if nm is None or nm in seen:
                    return u.inv(tid, "bad_input")
                seen.add(nm)
                teams.append(nm)
            mode = d["mode"]
            if not isinstance(mode, str) or mode not in ("round_robin", "single_elim"):
                return u.inv(tid, "bad_input")
            n = len(teams)
            matches = []
            if mode == "round_robin":
                for i in range(n):
                    for j in range(i + 1, n):
                        if (i + j) % 2 == 0:
                            matches.append({"home": teams[i], "away": teams[j]})
                        else:
                            matches.append({"home": teams[j], "away": teams[i]})
                mc = len(matches)
            else:
                if n not in (2, 4, 8, 16):
                    return u.inv(tid, "bad_input")
                count = n
                rnd = 1
                while count > 1:
                    mcount = count // 2
                    for m in range(mcount):
                        if rnd == 1:
                            home = teams[m]
                            away = teams[n - 1 - m]
                        else:
                            home = "W_R%dM%d" % (rnd - 1, 2 * m + 1)
                            away = "W_R%dM%d" % (rnd - 1, 2 * m + 2)
                        matches.append({"round": rnd, "match": m + 1, "home": home, "away": away})
                    count = mcount
                    rnd += 1
                mc = n - 1
            return {"task_id": tid, "status": "valid", "mode": mode, "match_count": mc, "matches": matches}
        except Exception:
            return u.inv(tid, "bad_input")

    RENDER_FNS = {
        "race-fueling-carb-plan": fn_render_race_fueling,
        "race-pace-splits-table": fn_render_race_pace,
        "scuba-nitrox-mod-calc": fn_render_scuba,
        "swim-track-heat-seeding": fn_render_swim,
        "tournament-bracket-gen": fn_render_tournament,
    }
    return RENDER_FNS


def _init_b3():
    def render_weight_trend(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        if "unit" not in d or d.get("unit") is None:
            missing.append("unit")
        has_rows = "rows" in d and d.get("rows") is not None
        has_csv = "rows_csv" in d and d.get("rows_csv") is not None
        if not has_rows and not has_csv:
            missing.append("rows")
        if missing:
            return u.need(tid, sorted(missing))
        unit = d.get("unit")
        if not isinstance(unit, str) or unit not in ("lb", "kg"):
            return u.inv(tid, "bad_unit")
        if has_rows and has_csv:
            return u.inv(tid, "ambiguous_rows")
        rows = []
        if has_rows:
            raw = d.get("rows")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_rows")
            for item in raw:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_row")
                ds = item.get("date")
                if not isinstance(ds, str):
                    return u.inv(tid, "bad_date")
                dt = u.parse_date(ds)
                if dt is None:
                    return u.inv(tid, "bad_date")
                w = u.int_in(item.get("weight"), 1, 2000)
                if w is None:
                    return u.inv(tid, "bad_weight")
                k = u.int_in(item.get("kcal"), 0, 20000)
                if k is None:
                    return u.inv(tid, "bad_kcal")
                rows.append((dt, w, k))
        else:
            raw = d.get("rows_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("date", "weight", "kcal"), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for cells in parsed:
                if not isinstance(cells, (list, tuple)) or len(cells) != 3:
                    return u.inv(tid, "bad_csv")
                if not isinstance(cells[0], str):
                    return u.inv(tid, "bad_date")
                dt = u.parse_date(cells[0])
                if dt is None:
                    return u.inv(tid, "bad_date")
                w = u.csv_int(cells[1], 1, 2000)
                if w is None:
                    return u.inv(tid, "bad_weight")
                k = u.csv_int(cells[2], 0, 20000)
                if k is None:
                    return u.inv(tid, "bad_kcal")
                rows.append((dt, w, k))
        if len(rows) < 2:
            return u.inv(tid, "too_few_rows")
        rows.sort(key=lambda r: r[0])
        for i in range(1, len(rows)):
            diff = rows[i][0].toordinal() - rows[i - 1][0].toordinal()
            if diff == 0:
                return u.inv(tid, "dup_date")
            if diff != 1:
                return u.inv(tid, "date_gap")
        n = len(rows)
        win = rows[-7:]
        rolling_mean = u.div_he(sum(r[1] for r in win), len(win))
        span = n - 1
        delta = rows[-1][1] - rows[0][1]
        weekly_rate = u.div_he(delta * 7, span)
        kcal_per = 3500 if unit == "lb" else 7700
        daily_kcal_balance = u.div_he(delta * kcal_per, span)
        avg_kcal = u.div_he(sum(r[2] for r in rows), n)
        return {
            "task_id": tid,
            "status": "valid",
            "unit": unit,
            "days": n,
            "last_date": rows[-1][0].isoformat(),
            "rolling_mean": rolling_mean,
            "weekly_rate": weekly_rate,
            "daily_kcal_balance": daily_kcal_balance,
            "avg_kcal": avg_kcal,
        }

    def render_youth_rotation(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        missing = []
        has_fam = "families" in d and d.get("families") is not None
        has_fam_csv = "families_csv" in d and d.get("families_csv") is not None
        if not has_fam and not has_fam_csv:
            missing.append("families")
        has_sched = "schedule" in d and d.get("schedule") is not None
        has_sched_csv = "schedule_csv" in d and d.get("schedule_csv") is not None
        if not has_sched and not has_sched_csv:
            missing.append("schedule")
        if missing:
            return u.need(tid, sorted(missing))
        if has_fam and has_fam_csv:
            return u.inv(tid, "ambiguous_families")
        if has_sched and has_sched_csv:
            return u.inv(tid, "ambiguous_schedule")
        fams = []
        if has_fam:
            raw = d.get("families")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_families")
            for item in raw:
                fid = u.str_id(item, cap=80)
                if fid is None:
                    return u.inv(tid, "bad_family")
                fams.append(fid)
        else:
            raw = d.get("families_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("family",), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for cells in parsed:
                if not isinstance(cells, (list, tuple)) or len(cells) != 1:
                    return u.inv(tid, "bad_csv")
                fid = u.str_id(cells[0], cap=80)
                if fid is None:
                    return u.inv(tid, "bad_family")
                fams.append(fid)
        if not fams:
            return u.inv(tid, "no_families")
        if len(set(fams)) != len(fams):
            return u.inv(tid, "dup_family")
        dates = []
        if has_sched:
            raw = d.get("schedule")
            if not isinstance(raw, list):
                return u.inv(tid, "bad_schedule")
            for item in raw:
                if not isinstance(item, str):
                    return u.inv(tid, "bad_date")
                dt = u.parse_date(item)
                if dt is None:
                    return u.inv(tid, "bad_date")
                dates.append(dt)
        else:
            raw = d.get("schedule_csv")
            if not isinstance(raw, str):
                return u.inv(tid, "bad_csv")
            parsed = u.parse_csv(raw, ("date",), max_rows=50)
            if parsed is None:
                return u.inv(tid, "bad_csv")
            for cells in parsed:
                if not isinstance(cells, (list, tuple)) or len(cells) != 1:
                    return u.inv(tid, "bad_csv")
                if not isinstance(cells[0], str):
                    return u.inv(tid, "bad_date")
                dt = u.parse_date(cells[0])
                if dt is None:
                    return u.inv(tid, "bad_date")
                dates.append(dt)
        if not dates:
            return u.inv(tid, "no_schedule")
        if len(set(dates)) != len(dates):
            return u.inv(tid, "dup_date")
        blackouts = set()
        raw_b = d.get("blackouts")
        if raw_b is not None:
            if not isinstance(raw_b, list):
                return u.inv(tid, "bad_blackouts")
            for item in raw_b:
                if not isinstance(item, str):
                    return u.inv(tid, "bad_date")
                dt = u.parse_date(item)
                if dt is None:
                    return u.inv(tid, "bad_date")
                blackouts.add(dt)
        games = sorted(dt for dt in dates if dt not in blackouts)
        if not games:
            return u.inv(tid, "no_games")
        n = len(fams)
        counts = {f: 0 for f in fams}
        assignments = []
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//blitz//rotation//EN"]
        for i, dt in enumerate(games):
            snack = fams[i % n]
            carpool = fams[(i + 1) % n]
            counts[snack] += 1
            counts[carpool] += 1
            compact = str(dt.year).zfill(4) + str(dt.month).zfill(2) + str(dt.day).zfill(2)
            assignments.append({"date": dt.isoformat(), "snack": snack, "carpool": carpool})
            lines.append("BEGIN:VEVENT")
            lines.append("UID:" + compact + "@rotation")
            lines.append("DTSTART;VALUE=DATE:" + compact)
            lines.append("SUMMARY:Snack " + snack + " Carpool " + carpool)
            lines.append("END:VEVENT")
        spread = max(counts.values()) - min(counts.values())
        if spread > 1:
            return u.inv(tid, "unfair")
        lines.append("END:VCALENDAR")
        ics = "\r\n".join(lines) + "\r\n"
        return {
            "task_id": tid,
            "status": "valid",
            "games": len(assignments),
            "max_min_diff": spread,
            "assignments": assignments,
            "ics": ics,
        }

    RENDER_FNS = {
        "weight-trend-ewma-csv": render_weight_trend,
        "youth-sports-rotation-ics": render_youth_rotation,
    }
    return RENDER_FNS


HANDLERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}

def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    pre = _check_envelope(wf, payload)
    out = pre if pre is not None else HANDLERS[wf](wf, payload, _H)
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
