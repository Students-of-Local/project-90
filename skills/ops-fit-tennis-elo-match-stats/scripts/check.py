#!/usr/bin/env python3
"""Clean-room independent verifier for ops-fit-tennis-elo-match-stats."""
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
    def fn_check_tennis(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        missing = []
        for k in ("player", "surface", "rating", "opp_rating", "result"):
            if k not in d or d[k] is None:
                missing.append(k)
        if missing:
            return u.need(tid, sorted(missing))
        if not (("stats" in d and d["stats"] is not None) or ("stats_csv" in d and d["stats_csv"] is not None)):
            return u.need(tid, ["stats"])
        pl = u.str_id(d["player"])
        sf = d["surface"]
        rs = d["result"]
        rt = u.int_in(d["rating"], 0, 4000)
        op = u.int_in(d["opp_rating"], 0, 4000)
        if pl is None or rt is None or op is None or sf not in ("hard", "clay", "grass") or rs not in ("win", "loss"):
            return u.inv(tid, "bad_input")
        pairs = []
        if "stats" in d and d["stats"] is not None:
            v = d["stats"]
            if not isinstance(v, list) or len(v) < 1 or len(v) > 50:
                return u.inv(tid, "bad_input")
            for row in v:
                if not isinstance(row, dict):
                    return u.inv(tid, "bad_input")
                q1 = u.int_in(row.get("serve_won"), 0, 100000)
                q2 = u.int_in(row.get("serve_played"), 0, 100000)
                q3 = u.int_in(row.get("return_won"), 0, 100000)
                q4 = u.int_in(row.get("return_played"), 0, 100000)
                if q1 is None or q2 is None or q3 is None or q4 is None:
                    return u.inv(tid, "bad_input")
                pairs.append((q1, q2, q3, q4))
        else:
            raw = d["stats_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            pr = u.parse_csv(raw, ("serve_won", "serve_played", "return_won", "return_played"), 50)
            if pr is None or len(pr) < 1:
                return u.inv(tid, "bad_input")
            for row in pr:
                if not isinstance(row, list) or len(row) != 4:
                    return u.inv(tid, "bad_input")
                q1 = u.csv_int(row[0], 0, 100000)
                q2 = u.csv_int(row[1], 0, 100000)
                q3 = u.csv_int(row[2], 0, 100000)
                q4 = u.csv_int(row[3], 0, 100000)
                if q1 is None or q2 is None or q3 is None or q4 is None:
                    return u.inv(tid, "bad_input")
                pairs.append((q1, q2, q3, q4))
        a = sum(x[0] for x in pairs)
        b = sum(x[1] for x in pairs)
        c = sum(x[2] for x in pairs)
        e = sum(x[3] for x in pairs)
        if b < 1 or e < 1 or a > b or c > e:
            return u.inv(tid, "bad_input")
        scale = 1000000000000
        root = 1005773062960
        dd = op - rt
        sign = 1 if dd >= 0 else -1
        n = dd if dd >= 0 else -dd
        acc = scale
        pw = root
        while n > 0:
            if n & 1:
                acc = (acc * pw) // scale
            pw = (pw * pw) // scale
            n >>= 1
        rat = acc if sign > 0 else (scale * scale) // acc
        expected = (scale * scale) // (scale + rat)
        actual = scale if rs == "win" else 0
        dl = u.div_he(32 * (actual - expected), scale)
        tw = a + c
        tt = b + e
        return {
            "task_id": tid, "status": "valid", "player": pl, "surface": sf,
            "serve_pct_cbp": u.div_he(a * 10000, b), "return_pct_cbp": u.div_he(c * 10000, e),
            "points_won": tw, "points_lost": tt - tw, "points_total": tt,
            "elo_delta": dl, "rating_after": rt + dl,
        }

    def fn_check_trail(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted([k for k in ("runner", "cutoff_min") if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        if not (("segments" in d and d["segments"] is not None) or ("segments_csv" in d and d["segments_csv"] is not None)):
            return u.need(tid, ["segments"])
        rn = u.str_id(d["runner"])
        co = u.int_in(d["cutoff_min"], 1, 100000)
        if rn is None or co is None:
            return u.inv(tid, "bad_input")
        legs = []
        if "segments" in d and d["segments"] is not None:
            v = d["segments"]
            if not isinstance(v, list) or len(v) < 1 or len(v) > 50:
                return u.inv(tid, "bad_input")
            for item in v:
                if not isinstance(item, dict):
                    return u.inv(tid, "bad_input")
                m = u.int_in(item.get("miles"), 1, 1000)
                f = u.int_in(item.get("vert_ft"), 0, 100000)
                if m is None or f is None:
                    return u.inv(tid, "bad_input")
                legs.append((m, f))
        else:
            raw = d["segments_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            pr = u.parse_csv(raw, ("miles", "vert_ft"), 50)
            if pr is None or len(pr) < 1:
                return u.inv(tid, "bad_input")
            for item in pr:
                if not isinstance(item, list) or len(item) != 2:
                    return u.inv(tid, "bad_input")
                m = u.csv_int(item[0], 1, 1000)
                f = u.csv_int(item[1], 0, 100000)
                if m is None or f is None:
                    return u.inv(tid, "bad_input")
                legs.append((m, f))
        tot_s = 0
        tot_m = 0
        out_gaps = []
        for m, f in legs:
            sec = m * 720 + u.div_he(f * 1800, 1000)
            tot_s += sec
            tot_m += m
            out_gaps.append(u.div_he(sec, m))
        limit = co * 60
        if tot_s > limit:
            return u.inv(tid, "cutoff_exceeded")
        return {
            "task_id": tid, "status": "valid", "runner": rn,
            "total_seconds": tot_s, "cutoff_seconds": limit,
            "gap_sec_per_mile": u.div_he(tot_s, tot_m),
            "segment_gap_sec_per_mile": out_gaps,
            "clears_cutoff": True,
        }

    def fn_check_tri(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted([k for k in ("athlete", "swim_m", "bike_mi", "run_mi", "swim_s", "t1_s", "bike_s", "t2_s", "run_s", "finish_s") if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        at = u.str_id(d["athlete"])
        s_m = u.int_in(d["swim_m"], 1, 10000)
        b_m = u.int_in(d["bike_mi"], 1, 500)
        r_m = u.int_in(d["run_mi"], 1, 200)
        s_s = u.int_in(d["swim_s"], 1, 100000)
        a_s = u.int_in(d["t1_s"], 0, 100000)
        b_s = u.int_in(d["bike_s"], 1, 300000)
        c_s = u.int_in(d["t2_s"], 0, 100000)
        r_s = u.int_in(d["run_s"], 1, 300000)
        f_s = u.int_in(d["finish_s"], 1, 600000)
        if None in (at, s_m, b_m, r_m, s_s, a_s, b_s, c_s, r_s, f_s):
            return u.inv(tid, "bad_input")
        total = s_s + a_s + b_s + c_s + r_s
        if total != f_s:
            return u.inv(tid, "sum_mismatch")
        return {
            "task_id": tid, "status": "valid", "athlete": at,
            "leg_sum_seconds": total, "finish_seconds": f_s,
            "swim_cs_per_100m": u.div_he(s_s * 10000, s_m),
            "bike_cph": u.div_he(b_m * 360000, b_s),
            "run_cs_per_mile": u.div_he(r_s * 100, r_m),
        }

    def fn_check_tss(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        if "athlete" not in d or d["athlete"] is None:
            return u.need(tid, ["athlete"])
        if not (("days" in d and d["days"] is not None) or ("days_csv" in d and d["days_csv"] is not None)):
            return u.need(tid, ["days"])
        at = u.str_id(d["athlete"])
        if at is None:
            return u.inv(tid, "bad_input")
        seq = []
        if "days" in d and d["days"] is not None:
            arr = d["days"]
            if not isinstance(arr, list) or len(arr) < 2 or len(arr) > 50:
                return u.inv(tid, "bad_input")
            for it in arr:
                if not isinstance(it, dict):
                    return u.inv(tid, "bad_input")
                dt = u.parse_date(it.get("date"))
                tv = u.int_in(it.get("tss"), 0, 1000)
                if dt is None or tv is None:
                    return u.inv(tid, "bad_input")
                seq.append((dt, tv))
        else:
            raw = d["days_csv"]
            if not isinstance(raw, str):
                return u.inv(tid, "bad_input")
            pr = u.parse_csv(raw, ("date", "tss"), 50)
            if pr is None or len(pr) < 2:
                return u.inv(tid, "bad_input")
            for it in pr:
                if not isinstance(it, list) or len(it) != 2:
                    return u.inv(tid, "bad_input")
                dt = u.parse_date(it[0])
                tv = u.csv_int(it[1], 0, 1000)
                if dt is None or tv is None:
                    return u.inv(tid, "bad_input")
                seq.append((dt, tv))
        last = None
        for dt, tv in seq:
            if last is not None and dt.toordinal() - last.toordinal() != 1:
                return u.inv(tid, "date_gap")
            last = dt
        scale = 1000000
        c = 0
        a = 0
        for dt, tv in seq:
            tgt = tv * scale
            c += u.div_he(tgt - c, 42)
            a += u.div_he(tgt - a, 7)
        return {
            "task_id": tid, "status": "valid", "athlete": at,
            "days_count": len(seq),
            "ctl_centi": u.div_he(c, 10000),
            "atl_centi": u.div_he(a, 10000),
            "tsb_centi": u.div_he(c - a, 10000),
        }

    def fn_check_vdot(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = sorted([k for k in ("runner", "distance", "race_seconds") if k not in d or d[k] is None])
        if miss:
            return u.need(tid, miss)
        rn = u.str_id(d["runner"])
        dk = d["distance"]
        rs = u.int_in(d["race_seconds"], 600, 30000)
        if rn is None or rs is None or dk not in ("5k", "10k", "hm"):
            return u.inv(tid, "bad_input")
        meters = {"5k": 5000, "10k": 10000, "hm": 21097}[dk]
        scale = 1000000
        vel = u.div_he(meters * 60 * scale, rs)
        oxy = -4600000 + u.div_he(182258 * vel, 1000000) + u.div_he(104 * vel * vel, 1000000000000)
        maxpct = 1000000 - rs * 10
        if maxpct <= 0:
            return u.inv(tid, "bad_input")
        vdot_s = u.div_he(oxy * 1000000, maxpct)
        vdot_c = u.div_he(vdot_s, 10000)
        e = max(1, 66000 - 5 * (vdot_c - 3000))
        m = max(1, e - 8000)
        t = max(1, m - 6000)
        i = max(1, t - 5000)
        r = max(1, i - 4000)
        return {
            "task_id": tid, "status": "valid", "runner": rn, "distance": dk,
            "vdot_centi": vdot_c,
            "zone_pace_cs_per_mile": [e, m, t, i, r],
        }

    CHECK_FNS = {
        "ops-fit-tennis-elo-match-stats": fn_check_tennis,
        "ops-fit-trail-ultra-vert-pace": fn_check_trail,
        "ops-fit-triathlon-brick-splits": fn_check_tri,
        "ops-fit-tss-ctl-atl-tsb-load": fn_check_tss,
        "ops-fit-vdot-pace-zone-matrix": fn_check_vdot,
    }
    return CHECK_FNS


def _init_b1():
    def fn_check_lactate(tid, d, u):
        bad = u.inv(tid, "invalid")
        if not isinstance(d, dict):
            return bad
        def dec(v):
            if type(v) is int:
                return v * 1000 if 0 <= v <= 30 else None
            if not isinstance(v, str) or len(v) == 0 or len(v) > 12:
                return None
            bits = v.split(".")
            if len(bits) > 2:
                return None
            ip = bits[0]
            fp = bits[1] if len(bits) == 2 else ""
            if not u.digits(ip) or len(ip) > 5:
                return None
            if fp and (not u.digits(fp) or len(fp) > 3):
                return None
            x = int(ip) * 1000
            if fp:
                x += int((fp + "000")[:3])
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
                w = u.csv_int(r[0], 50, 600)
                h = u.csv_int(r[1], 60, 230)
                l = dec(r[2])
                if w is None or h is None or l is None:
                    return bad
                rows.append((w, h, l))
        else:
            if not isinstance(raw, list):
                return bad
            for it in raw:
                if not isinstance(it, dict):
                    return bad
                w = u.int_in(it.get("watts"), 50, 600)
                h = u.int_in(it.get("hr"), 60, 230)
                l = dec(it.get("lactate"))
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

    def fn_check_cooper(tid, d, u):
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
            protocol, distance_s, mile_s, hr_s, age_s, wt_s, sex = r
            distance, mile = u.csv_int(distance_s, 0, 10000), u.csv_int(mile_s, 0, 2000)
            hr, age, wt = u.csv_int(hr_s, 60, 220), u.csv_int(age_s, 10, 100), u.csv_int(wt_s, 30, 300)
        else:
            if not isinstance(raw, dict):
                return bad
            protocol, sex = raw.get("protocol"), raw.get("sex")
            distance, mile = u.int_in(raw.get("distance_m"), 0, 10000), u.int_in(raw.get("mile_time_s"), 0, 2000)
            hr, age, wt = u.int_in(raw.get("hr"), 60, 220), u.int_in(raw.get("age"), 10, 100), u.int_in(raw.get("weight_kg"), 30, 300)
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
            num = 132853 * 3000000 - wt * 220462 * 769 * 3 - 3877 * 300000 * age
            num -= 32649 * mile * 5000 + 1565 * 300000 * hr
            if sex == "male":
                num += 6315 * 3000000
            v = u.div_he(num, 3000000000)
        else:
            return bad
        p = u.div_he(v * 100, 60 if sex == "male" else 50)
        p = 0 if p < 0 else (100 if p > 100 else p)
        return {"task_id": tid, "status": "valid", "vo2max": v, "percentile": p}

    def fn_check_sets(tid, d, u):
        bad = u.inv(tid, "invalid")
        if not isinstance(d, dict):
            return bad
        raw, csv, mp = d.get("sets"), d.get("sets_csv"), d.get("map")
        missing = []
        if raw is None and csv is None:
            missing.append("sets")
        if mp is None:
            missing.append("map")
        if missing:
            return u.need(tid, missing)
        if not isinstance(mp, dict) or len(mp) == 0:
            return bad
        clean = {}
        for ex, ms in mp.items():
            if not isinstance(ex, str) or len(ex) == 0 or len(ex) > 20 or not isinstance(ms, list) or len(ms) == 0 or len(ms) > 5:
                return bad
            arr = []
            for m in ms:
                if not isinstance(m, str) or len(m) == 0 or len(m) > 20:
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
                if not isinstance(r, list) or len(r) != 3 or not isinstance(r[0], str):
                    return bad
                rpe, n = u.csv_int(r[1], 1, 10), u.csv_int(r[2], 1, 20)
                if rpe is None or n is None:
                    return bad
                entries.append((r[0], rpe, n))
        else:
            if not isinstance(raw, list):
                return bad
            for it in raw:
                if not isinstance(it, dict) or not isinstance(it.get("exercise"), str):
                    return bad
                rpe, n = u.int_in(it.get("rpe"), 1, 10), u.int_in(it.get("sets"), 1, 20)
                if rpe is None or n is None:
                    return bad
                entries.append((it.get("exercise"), rpe, n))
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

    def fn_check_powerlift(tid, d, u):
        bad = u.inv(tid, "invalid")
        if not isinstance(d, dict):
            return bad
        bw_v, sex, raw, csv = d.get("bodyweight_kg"), d.get("sex"), d.get("lifts"), d.get("lifts_csv")
        missing = []
        if bw_v is None:
            missing.append("bodyweight_kg")
        if sex is None:
            missing.append("sex")
        if raw is None and csv is None:
            missing.append("lifts")
        if missing:
            return u.need(tid, missing)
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
                if not isinstance(r, list) or len(r) != 4 or not isinstance(r[0], str):
                    return bad
                att, kg, ok = u.csv_int(r[1], 1, 3), u.csv_int(r[2], 1, 1000), u.csv_bool(r[3])
                if att is None or kg is None or ok is None:
                    return bad
                entries.append((r[0], att, kg, ok))
        else:
            if not isinstance(raw, list):
                return bad
            for it in raw:
                if not isinstance(it, dict) or not isinstance(it.get("lift"), str):
                    return bad
                att, kg = u.int_in(it.get("attempt"), 1, 3), u.int_in(it.get("kg"), 1, 1000)
                ok = it.get("good")
                if isinstance(ok, str):
                    ok = u.csv_bool(ok)
                elif not isinstance(ok, bool):
                    ok = None
                if att is None or kg is None or ok is None:
                    return bad
                entries.append((it.get("lift"), att, kg, ok))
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
        den = ca + cb * bw + cc * bw * bw + cd * bw * bw * bw + ce * bw * bw * bw * bw
        if den <= 0:
            return bad
        dots = u.div_he(total * 500 * sc, den)
        S = 1000000000
        x = u.div_he(gc * bw * S, 100000)
        term, etot = S, S
        for k in range(1, 25):
            term = u.div_he(term * (-x), S * k)
            etot += term
        den_fp = ga * S - gb * etot
        if den_fp <= 0:
            return bad
        gl = u.div_he(total * 100 * 100000 * S, den_fp)
        return {"task_id": tid, "status": "valid", "total_kg": total, "dots": dots, "ipf_gl": gl}

    def fn_check_youth(tid, d, u):
        bad = u.inv(tid, "invalid")
        if not isinstance(d, dict):
            return bad
        roster, slots_v, min_v, raw, csv = d.get("roster"), d.get("slots"), d.get("min_play"), d.get("log"), d.get("log_csv")
        missing = []
        if roster is None:
            missing.append("roster")
        if slots_v is None:
            missing.append("slots")
        if min_v is None:
            missing.append("min_play")
        if raw is None and csv is None:
            missing.append("log")
        if missing:
            return u.need(tid, missing)
        if not isinstance(roster, list) or len(roster) == 0 or len(roster) > 30:
            return bad
        names = []
        for p in roster:
            if not isinstance(p, str) or len(p) == 0 or len(p) > 20 or p in names:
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
                if not isinstance(r, list) or len(r) != 2 or not isinstance(r[1], str) or len(r[1]) == 0:
                    return bad
                per = u.csv_int(r[0], 1, 200)
                if per is None:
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
                    parts = act.split(";")
                elif isinstance(act, list):
                    parts = []
                    for x in act:
                        if not isinstance(x, str):
                            return bad
                        parts.append(x)
                else:
                    return bad
                if per is None or len(parts) == 0:
                    return bad
                entries.append((per, parts))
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
        if len(periods) == 0 or sorted(periods) != list(range(1, len(periods) + 1)):
            return bad
        rows = []
        for p in sorted(names):
            rows.append({"player": p, "active_periods": counts[p], "below_min": counts[p] < minimum})
        return {"task_id": tid, "status": "valid", "periods": len(periods), "team_slots": len(periods) * slots, "rows": rows}

    CHECK_FNS = {
        "ops-fit-vo2-lactate-curve-fit": fn_check_lactate,
        "ops-fit-vo2max-cooper-rockport": fn_check_cooper,
        "ops-fit-weekly-muscle-set-vol": fn_check_sets,
        "ops-fit-wilks-dots-powerlift": fn_check_powerlift,
        "ops-fit-youth-playing-time-log": fn_check_youth,
    }
    return CHECK_FNS


def _init_b2():
    def fn_check_race_fueling(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            keys = ("duration_min", "carbs_per_hr", "sodium_per_hr", "fluid_ml_per_hr", "num_stations")
            miss = []
            for k in keys:
                if k not in d or d[k] is None:
                    miss.append(k)
            if miss:
                return u.need(tid, sorted(miss))
            dur = u.int_in(d["duration_min"], 1, 1440)
            carb = u.int_in(d["carbs_per_hr"], 0, 400)
            sod = u.int_in(d["sodium_per_hr"], 0, 4000)
            flu = u.int_in(d["fluid_ml_per_hr"], 0, 3000)
            stn = u.int_in(d["num_stations"], 1, 24)
            if None in (dur, carb, sod, flu, stn):
                return u.inv(tid, "bad_input")
            tot_carb = u.div_he(dur * carb, 60)
            tot_sod = u.div_he(dur * sod, 60)
            tot_flu = u.div_he(dur * flu, 60)
            sched = []
            for i in range(1, stn + 1):
                sched.append({
                    "station": i,
                    "minute": u.div_he(dur * i, stn),
                    "cum_carbs_g": u.div_he(tot_carb * i, stn),
                    "cum_sodium_mg": u.div_he(tot_sod * i, stn),
                    "cum_fluid_ml": u.div_he(tot_flu * i, stn),
                })
            return {"task_id": tid, "status": "valid", "total_carbs_g": tot_carb, "total_sodium_mg": tot_sod, "total_fluid_ml": tot_flu, "stations": sched}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_race_pace(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            req = ("distance_m", "target_sec")
            miss = [k for k in req if k not in d or d[k] is None]
            if miss:
                return u.need(tid, sorted(miss))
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

    def fn_check_scuba(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            keys = ("o2_pct", "max_ppo2_tenths", "planned_depth_m")
            miss = []
            for k in keys:
                if k not in d or d[k] is None:
                    miss.append(k)
            if miss:
                return u.need(tid, sorted(miss))
            o2 = u.int_in(d["o2_pct"], 21, 99)
            ppo2 = u.int_in(d["max_ppo2_tenths"], 10, 20)
            dep = u.int_in(d["planned_depth_m"], 1, 200)
            if None in (o2, ppo2, dep):
                return u.inv(tid, "bad_input")
            mod_m = (100 * ppo2 - 10 * o2) // o2
            mod_ft = ((10 * ppo2 - o2) * 33) // o2
            ead_m = ((100 - o2) * (dep + 10) - 790) // 79
            best = (100 * ppo2) // (dep + 10)
            return {"task_id": tid, "status": "valid", "mod_m": mod_m, "mod_ft": mod_ft, "ead_m": ead_m, "best_mix_pct": best}
        except Exception:
            return u.inv(tid, "bad_input")

    def fn_check_swim(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            miss = []
            if "lane_count" not in d or d["lane_count"] is None:
                miss.append("lane_count")
            hj = "entries" in d and d["entries"] is not None and d["entries"] != ""
            hc = "entries_csv" in d and d["entries_csv"] is not None and d["entries_csv"] != ""
            if not hj and not hc:
                miss.append("entries_csv")
            if miss:
                return u.need(tid, sorted(miss))
            lc = u.int_in(d["lane_count"], 4, 10)
            if lc is None or lc not in (4, 6, 8, 10):
                return u.inv(tid, "bad_input")
            entries = []
            names = set()
            if hj:
                raw = d["entries"]
                if not isinstance(raw, list) or len(raw) < 1 or len(raw) > 50:
                    return u.inv(tid, "bad_input")
                for item in raw:
                    if not isinstance(item, dict) or "name" not in item or "time_cs" not in item:
                        return u.inv(tid, "bad_input")
                    nm = u.str_id(item["name"], cap=80)
                    tm = u.int_in(item["time_cs"], 1, 100000000)
                    if None in (nm, tm) or nm in names:
                        return u.inv(tid, "bad_input")
                    names.add(nm)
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
                    if None in (nm, tm) or nm in names:
                        return u.inv(tid, "bad_input")
                    names.add(nm)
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

    def fn_check_tournament(tid, d, u):
        try:
            if not isinstance(d, dict):
                return u.inv(tid, "bad_input")
            req = ("teams", "mode")
            miss = [k for k in req if k not in d or d[k] is None]
            if miss:
                return u.need(tid, sorted(miss))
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

    CHECK_FNS = {
        "race-fueling-carb-plan": fn_check_race_fueling,
        "race-pace-splits-table": fn_check_race_pace,
        "scuba-nitrox-mod-calc": fn_check_scuba,
        "swim-track-heat-seeding": fn_check_swim,
        "tournament-bracket-gen": fn_check_tournament,
    }
    return CHECK_FNS


def _init_b3():
    def check_weight_trend(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        lack = []
        if d.get("unit") is None:
            lack.append("unit")
        jr = d.get("rows") is not None
        cr = d.get("rows_csv") is not None
        if not jr and not cr:
            lack.append("rows")
        if lack:
            return u.need(tid, sorted(set(lack)))
        unit = d.get("unit")
        if not isinstance(unit, str) or (unit != "lb" and unit != "kg"):
            return u.inv(tid, "bad_unit")
        if jr and cr:
            return u.inv(tid, "ambiguous_rows")
        seq = []
        if jr:
            source = d.get("rows")
            if not isinstance(source, list):
                return u.inv(tid, "bad_rows")
            for entry in source:
                if not isinstance(entry, dict):
                    return u.inv(tid, "bad_row")
                date_text = entry.get("date")
                if not isinstance(date_text, str):
                    return u.inv(tid, "bad_date")
                day = u.parse_date(date_text)
                if day is None:
                    return u.inv(tid, "bad_date")
                wt = u.int_in(entry.get("weight"), 1, 2000)
                if wt is None:
                    return u.inv(tid, "bad_weight")
                cal = u.int_in(entry.get("kcal"), 0, 20000)
                if cal is None:
                    return u.inv(tid, "bad_kcal")
                seq.append((day, wt, cal))
        else:
            text = d.get("rows_csv")
            if not isinstance(text, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(text, ("date", "weight", "kcal"), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 3:
                    return u.inv(tid, "bad_csv")
                if not isinstance(row[0], str):
                    return u.inv(tid, "bad_date")
                day = u.parse_date(row[0])
                if day is None:
                    return u.inv(tid, "bad_date")
                wt = u.csv_int(row[1], 1, 2000)
                if wt is None:
                    return u.inv(tid, "bad_weight")
                cal = u.csv_int(row[2], 0, 20000)
                if cal is None:
                    return u.inv(tid, "bad_kcal")
                seq.append((day, wt, cal))
        if len(seq) < 2:
            return u.inv(tid, "too_few_rows")
        seq.sort(key=lambda x: x[0])
        for j in range(1, len(seq)):
            gap = seq[j][0].toordinal() - seq[j - 1][0].toordinal()
            if gap == 0:
                return u.inv(tid, "dup_date")
            if gap != 1:
                return u.inv(tid, "date_gap")
        cnt = len(seq)
        tail = seq[-7:]
        mean7 = u.div_he(sum(x[1] for x in tail), len(tail))
        days_span = cnt - 1
        change = seq[-1][1] - seq[0][1]
        rate = u.div_he(change * 7, days_span)
        factor = 3500 if unit == "lb" else 7700
        balance = u.div_he(change * factor, days_span)
        mean_kcal = u.div_he(sum(x[2] for x in seq), cnt)
        return {
            "task_id": tid,
            "status": "valid",
            "unit": unit,
            "days": cnt,
            "last_date": seq[-1][0].isoformat(),
            "rolling_mean": mean7,
            "weekly_rate": rate,
            "daily_kcal_balance": balance,
            "avg_kcal": mean_kcal,
        }

    def check_youth_rotation(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_payload")
        lack = []
        jf = d.get("families") is not None
        cf = d.get("families_csv") is not None
        if not jf and not cf:
            lack.append("families")
        js = d.get("schedule") is not None
        cs = d.get("schedule_csv") is not None
        if not js and not cs:
            lack.append("schedule")
        if lack:
            return u.need(tid, sorted(set(lack)))
        if jf and cf:
            return u.inv(tid, "ambiguous_families")
        if js and cs:
            return u.inv(tid, "ambiguous_schedule")
        families = []
        if jf:
            source = d.get("families")
            if not isinstance(source, list):
                return u.inv(tid, "bad_families")
            for val in source:
                name = u.str_id(val, cap=80)
                if name is None:
                    return u.inv(tid, "bad_family")
                families.append(name)
        else:
            text = d.get("families_csv")
            if not isinstance(text, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(text, ("family",), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 1:
                    return u.inv(tid, "bad_csv")
                name = u.str_id(row[0], cap=80)
                if name is None:
                    return u.inv(tid, "bad_family")
                families.append(name)
        if len(families) == 0:
            return u.inv(tid, "no_families")
        if len(set(families)) != len(families):
            return u.inv(tid, "dup_family")
        days = []
        if js:
            source = d.get("schedule")
            if not isinstance(source, list):
                return u.inv(tid, "bad_schedule")
            for val in source:
                if not isinstance(val, str):
                    return u.inv(tid, "bad_date")
                day = u.parse_date(val)
                if day is None:
                    return u.inv(tid, "bad_date")
                days.append(day)
        else:
            text = d.get("schedule_csv")
            if not isinstance(text, str):
                return u.inv(tid, "bad_csv")
            table = u.parse_csv(text, ("date",), max_rows=50)
            if table is None:
                return u.inv(tid, "bad_csv")
            for row in table:
                if not isinstance(row, (list, tuple)) or len(row) != 1:
                    return u.inv(tid, "bad_csv")
                if not isinstance(row[0], str):
                    return u.inv(tid, "bad_date")
                day = u.parse_date(row[0])
                if day is None:
                    return u.inv(tid, "bad_date")
                days.append(day)
        if len(days) == 0:
            return u.inv(tid, "no_schedule")
        if len(set(days)) != len(days):
            return u.inv(tid, "dup_date")
        blocked = set()
        braw = d.get("blackouts")
        if braw is not None:
            if not isinstance(braw, list):
                return u.inv(tid, "bad_blackouts")
            for val in braw:
                if not isinstance(val, str):
                    return u.inv(tid, "bad_date")
                day = u.parse_date(val)
                if day is None:
                    return u.inv(tid, "bad_date")
                blocked.add(day)
        playable = sorted(day for day in days if day not in blocked)
        if len(playable) == 0:
            return u.inv(tid, "no_games")
        total = len(families)
        tally = {name: 0 for name in families}
        out = []
        cal = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//blitz//rotation//EN"]
        for idx, day in enumerate(playable):
            s = families[idx % total]
            c = families[(idx + 1) % total]
            tally[s] += 1
            tally[c] += 1
            stamp = f"{day.year:04d}{day.month:02d}{day.day:02d}"
            out.append({"date": day.isoformat(), "snack": s, "carpool": c})
            cal.extend([
                "BEGIN:VEVENT",
                "UID:" + stamp + "@rotation",
                "DTSTART;VALUE=DATE:" + stamp,
                "SUMMARY:Snack " + s + " Carpool " + c,
                "END:VEVENT",
            ])
        diff = max(tally.values()) - min(tally.values())
        if diff > 1:
            return u.inv(tid, "unfair")
        cal.append("END:VCALENDAR")
        return {
            "task_id": tid,
            "status": "valid",
            "games": len(out),
            "max_min_diff": diff,
            "assignments": out,
            "ics": "\r\n".join(cal) + "\r\n",
        }

    CHECK_FNS = {
        "weight-trend-ewma-csv": check_weight_trend,
        "youth-sports-rotation-ics": check_youth_rotation,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Tennis match stats CSV to 1st-serve %, break-point % & surface Elo JSON": "ops-fit-tennis-elo-match-stats",
  "Trail ultra segment miles + vert gain ft to GAP pace & aid cutoffs CSV": "ops-fit-trail-ultra-vert-pace",
  "Triathlon Swim/T1/Bike/T2/Run split times to /100m, mph & /mi table": "ops-fit-triathlon-brick-splits",
  "Daily training TSS CSV to 42d CTL fitness, 7d ATL fatigue & TSB form": "ops-fit-tss-ctl-atl-tsb-load",
  "Verified 5K/10K/HM race result to Daniels VDOT E/M/T/I/R pace zone table": "ops-fit-vdot-pace-zone-matrix",
  "Step-test watts, HR & blood lactate mmol/L CSV to LT1 & LT2 thresholds": "ops-fit-vo2-lactate-curve-fit",
  "12-min Cooper meters / 1-mi Rockport HR CSV to VO2max & percentile JSON": "ops-fit-vo2max-cooper-rockport",
  "Workout set-log CSV + exercise-muscle map to weekly hard-set volume CSV": "ops-fit-weekly-muscle-set-vol",
  "Powerlifter bodyweight kg + S/B/D lifts to IPF GL & DOTS score CSV": "ops-fit-wilks-dots-powerlift",
  "Game quarter/inning substitution CSV to minimum playing-time audit": "ops-fit-youth-playing-time-log",
  "Endurance duration + g/hr carb & mg/hr sodium targets to aid-station schedule": "race-fueling-carb-plan",
  "Target marathon/5K/10K finish time to even & negative-split pace band": "race-pace-splits-table",
  "O2 % mix + max PPO2 (1.4/1.6 bar) to exact MOD, EAD & best-mix table": "scuba-nitrox-mod-calc",
  "Athlete entry times CSV + lane count to circle-seeded heat sheet": "swim-track-heat-seeding",
  "Seeded team list to valid round-robin or single-elimination bracket JSON": "tournament-bracket-gen",
  "Daily scale weight & calorie CSV to 7-day moving average & weekly rate": "weight-trend-ewma-csv",
  "Game schedule CSV + family roster to fair snack & carpool rotation .ics": "youth-sports-rotation-ics"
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
    if len(st) <= 30 and st.isascii() and (
        (bool(st) and all("0" <= c <= "9" for c in st))
        or (st.startswith("-") and len(st) > 1 and all("0" <= c <= "9" for c in st[1:]))
    ):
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
        return ["FIX: wrong workflow for this memo heading. Re-read the EXACT title line after Subject:/Ticket:/Memo -/Work Request: and match EVERY word to column 1 of the mapping table. Output ONLY compact single-line JSON."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Copy every '- key:' name character-for-character (do not rename, misspell, invent, or split keys). Output ONLY compact single-line JSON."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy EVERY '- key:' bullet from the memo verbatim into fields. Output ONLY compact single-line JSON."]
        # Non-leaking structural hints derived ONLY from raw_pay (never from expected output)
        hints: list[str] = ["FIX: payload disagrees with memo bullets."]
        if isinstance(raw_pay, dict):
            has_esc = False
            has_unbal = False
            has_obj_arr = False
            has_pad_or_long_str = False
            has_delim_str = False
            has_quoted_kw = False
            has_long_rep = False
            for _rv in raw_pay.values():
                if isinstance(_rv, list) and any(isinstance(_x, dict) for _x in _rv):
                    has_obj_arr = True
                _strs = [_rv] if isinstance(_rv, str) else ([_x for _x in _rv if isinstance(_x, str)] if isinstance(_rv, list) else [])
                for _sv in _strs:
                    if "\n" in _sv or "\t" in _sv:
                        has_esc = True
                    if _sv.count("{") != _sv.count("}") or _sv.count("[") != _sv.count("]") or '"' in _sv:
                        has_unbal = True
                    if _sv == "" or _sv != _sv.strip() or len(_sv) >= 24 or ":" in _sv:
                        has_pad_or_long_str = True
                    if ";" in _sv or "|" in _sv:
                        has_delim_str = True
                    if _sv.lower() in ("true", "false", "null", "yes", "no"):
                        has_quoted_kw = True
                    if len(_sv) >= 32 and len(set(_sv)) <= 4:
                        has_long_rep = True
            if has_obj_arr:
                hints.append("Keep each {...} object inside [...] arrays intact as ONE object (do NOT split keys into separate dicts).")
            if has_delim_str:
                hints.append("Keep quoted strings containing ';' or '|' as ONE single JSON string (do NOT split into an array).")
            if has_quoted_kw:
                hints.append('Keep quoted boolean/null/numeric strings like "true", "false", "null", or "07" as JSON strings (do NOT unquote them).')
            if has_long_rep:
                hints.append("Copy long repeated-character or hex strings EXACTLY character-for-character (do NOT shorten).")
            if has_esc:
                hints.append("Preserve single \\n and \\t escapes verbatim (do NOT double-escape to \\\\n or \\\\t).")
            if has_unbal:
                hints.append("Do NOT auto-close unbalanced braces/brackets or alter quotes/punctuation/typos.")
            if has_pad_or_long_str:
                hints.append("Keep ONE single pair of JSON quotes around already-quoted strings (never double-quote and never trim spaces).")
        hints.append("Start your reply with '{' and end with '}'. Compact single-line JSON ONLY (no prose, no thinking, no markdown fences).")
        return [" ".join(hints)]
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
