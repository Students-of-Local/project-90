#!/usr/bin/env python3
"""Deterministic renderer for ops-fit-backpack-baseweight-oz (3 fitness/sports standards).

Embeds the verified DeepSeek solvers (gear-pack, gear-shots, gear-shoes) behind
explicit strict RFC 4180 CSV-to-JSON adapters with deterministic shape-first validation.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import sys
from typing import Any

ROUTE_MAP: dict[str, str] = {
    "ops-fit-backpack-baseweight-oz": "pack",
    "ops-fit-soccer-xg-shot-rollup": "shots",
    "ops-fit-strava-shoe-mileage-log": "shoes",
}

# --- Verified DeepSeek solver: gear-pack.artifact ---
pack_GROUPS = ("pack", "worn", "consumable")
pack_GRAMS_PER_LB = Fraction("453.59237")
pack_ITEM_KEYS = {"id", "grams", "group"}


def pack_is_trimmed_name(value):
    return (
        type(value) is str
        and 0 < len(value) <= 64
        and value == value.strip()
    )


def pack_fraction_text(value):
    if value.denominator == 1:
        return str(value.numerator)
    return f"{value.numerator}/{value.denominator}"


def pack_mass(grams):
    gram_value = Fraction(grams)
    ounces = gram_value * 16 / pack_GRAMS_PER_LB
    pounds = gram_value / pack_GRAMS_PER_LB
    return {
        "grams": grams,
        "oz": pack_fraction_text(ounces),
        "lb": pack_fraction_text(pounds),
    }


def pack_solve(p):
    if type(p) is not dict or set(p.keys()) != {"items"}:
        raise ValueError("payload must be an object with only an items key")

    items = p["items"]
    if type(items) is not list or not 1 <= len(items) <= 200:
        raise ValueError("items must be a list of length 1 to 200")

    seen_ids = set()
    items_by_group = {group: [] for group in pack_GROUPS}
    all_grams = []

    for item in items:
        if type(item) is not dict or set(item.keys()) != pack_ITEM_KEYS:
            raise ValueError("each item must have exactly id, grams, and group")

        item_id = item["id"]
        if not pack_is_trimmed_name(item_id):
            raise ValueError("id must be a nonempty trimmed string up to 64 characters")
        if item_id in seen_ids:
            raise ValueError("ids must be unique")
        seen_ids.add(item_id)

        grams = item["grams"]
        if type(grams) is not int or not 0 <= grams <= 1000000:
            raise ValueError("grams must be an integer from 0 to 1000000")

        group = item["group"]
        if type(group) is not str or group not in pack_GROUPS:
            raise ValueError("group must be pack, worn, or consumable")

        items_by_group[group].append(grams)
        all_grams.append(grams)

    result = {}
    group_grams_sum = 0
    group_ounces_sum = Fraction(0)
    group_pounds_sum = Fraction(0)

    for group in pack_GROUPS:
        group_list = items_by_group[group]
        grams_sum = sum(group_list)
        ounces_sum = sum(
            (Fraction(g) * 16 / pack_GRAMS_PER_LB for g in group_list),
            Fraction(0),
        )
        pounds_sum = sum(
            (Fraction(g) / pack_GRAMS_PER_LB for g in group_list),
            Fraction(0),
        )
        result[group] = pack_mass(grams_sum)
        group_grams_sum += grams_sum
        group_ounces_sum += ounces_sum
        group_pounds_sum += pounds_sum

    total_grams = sum(all_grams)
    total_ounces = sum(
        (Fraction(g) * 16 / pack_GRAMS_PER_LB for g in all_grams),
        Fraction(0),
    )
    total_pounds = sum(
        (Fraction(g) / pack_GRAMS_PER_LB for g in all_grams),
        Fraction(0),
    )
    result["total"] = pack_mass(total_grams)
    result["conserved"] = (
        group_grams_sum == total_grams
        and group_ounces_sum == total_ounces
        and group_pounds_sum == total_pounds
    )
    return result


# --- Verified DeepSeek solver: gear-shots.artifact ---
SHOTS_TEAM_KEYS = {"teams", "shots"}
SHOTS_SHOT_KEYS = {"id", "team", "xg", "on_target", "goal"}


def shots_text(value):
    if type(value) is not str:
        raise ValueError("expected string")
    if not value or len(value) > 64:
        raise ValueError("invalid string length")
    if value.strip() != value:
        raise ValueError("string is not trimmed")
    return value


def shots_xg(value):
    if type(value) not in (int, float):
        raise ValueError("xg must be a number")
    if type(value) is float and not math.isfinite(value):
        raise ValueError("xg must be finite")
    if abs(value) > 1000000:
        raise ValueError("xg out of numeric range")
    if value < 0 or value > 1:
        raise ValueError("xg out of range")
    return Fraction(str(value))


def shots_round6(value):
    scaled = value * 1000000
    quotient, remainder = divmod(scaled.numerator, scaled.denominator)
    twice = remainder * 2
    if twice > scaled.denominator:
        quotient += 1
    elif twice == scaled.denominator and quotient % 2 == 1:
        quotient += 1
    return quotient / 1000000


def shots_solve(p):
    if type(p) is not dict or set(p.keys()) != SHOTS_TEAM_KEYS:
        raise ValueError("invalid payload keys")

    teams_raw = p["teams"]
    if type(teams_raw) is not list or len(teams_raw) != 2:
        raise ValueError("teams must contain exactly two ids")
    team_ids = [shots_text(item) for item in teams_raw]
    if team_ids[0] == team_ids[1]:
        raise ValueError("team ids must be distinct")
    team_ids.sort()
    team_set = set(team_ids)

    shots_raw = p["shots"]
    if type(shots_raw) is not list or len(shots_raw) > 200:
        raise ValueError("shots must be a list of at most 200 items")

    stats = {
        team: {"shots": 0, "on_target": 0, "goals": 0, "xg": Fraction(0)}
        for team in team_ids
    }
    seen_ids = set()
    match_stats = {"shots": 0, "on_target": 0, "goals": 0, "xg": Fraction(0)}

    for shot in shots_raw:
        if type(shot) is not dict or set(shot.keys()) != SHOTS_SHOT_KEYS:
            raise ValueError("invalid shot object")
        shot_id = shots_text(shot["id"])
        if shot_id in seen_ids:
            raise ValueError("duplicate shot id")
        seen_ids.add(shot_id)

        team = shots_text(shot["team"])
        if team not in team_set:
            raise ValueError("unknown team")
        xg = shots_xg(shot["xg"])

        on_target = shot["on_target"]
        goal = shot["goal"]
        if type(on_target) is not bool or type(goal) is not bool:
            raise ValueError("on_target and goal must be booleans")
        if goal and not on_target:
            raise ValueError("goal requires on_target")

        row = stats[team]
        row["shots"] += 1
        if on_target:
            row["on_target"] += 1
        if goal:
            row["goals"] += 1
        row["xg"] += xg

        match_stats["shots"] += 1
        if on_target:
            match_stats["on_target"] += 1
        if goal:
            match_stats["goals"] += 1
        match_stats["xg"] += xg

    conserved = True
    exact_team_xg = Fraction(0)
    for team in team_ids:
        row = stats[team]
        if not (row["goals"] <= row["on_target"] <= row["shots"]):
            conserved = False
        exact_team_xg += row["xg"]
    if exact_team_xg != match_stats["xg"]:
        conserved = False

    teams_out = []
    for team in team_ids:
        row = stats[team]
        if row["shots"] == 0:
            conversion = None
        else:
            conversion = shots_round6(Fraction(row["goals"], row["shots"]))
        teams_out.append(
            {
                "team": team,
                "shots": row["shots"],
                "on_target": row["on_target"],
                "goals": row["goals"],
                "xg": shots_round6(row["xg"]),
                "conversion": conversion,
            }
        )

    return {
        "teams": teams_out,
        "match": {
            "shots": match_stats["shots"],
            "on_target": match_stats["on_target"],
            "goals": match_stats["goals"],
            "xg": shots_round6(match_stats["xg"]),
        },
        "conserved": conserved,
    }


# --- Verified DeepSeek solver: gear-shoes.artifact ---
def shoes_validate_id(value):
    if type(value) is not str:
        raise ValueError("id must be a string")
    if not value or value != value.strip() or len(value) > 64:
        raise ValueError("id must be nonempty, trimmed, at most 64 characters")
    return value


def shoes_is_number(value):
    if type(value) is int:
        return abs(value) <= 1000000
    if type(value) is float:
        return math.isfinite(value) and abs(value) <= 1000000
    return False


def shoes_round6(value):
    scaled_numerator = value.numerator * 1000000
    denominator = value.denominator
    quotient, remainder = divmod(scaled_numerator, denominator)
    twice_remainder = remainder * 2
    if twice_remainder > denominator or (
        twice_remainder == denominator and quotient % 2 == 1
    ):
        quotient += 1
    if quotient == 0:
        return 0.0
    return float(Fraction(quotient, 1000000))


def shoes_solve(p):
    if type(p) is not dict or set(p.keys()) != {"shoes", "activities"}:
        raise ValueError("payload must have exactly shoes and activities")

    shoes_rows = p["shoes"]
    activity_rows = p["activities"]
    if type(shoes_rows) is not list or not (1 <= len(shoes_rows) <= 200):
        raise ValueError("shoes must be a nonempty list of at most 200 rows")
    if type(activity_rows) is not list or not (0 <= len(activity_rows) <= 200):
        raise ValueError("activities must be a list of at most 200 rows")

    thresholds = {}
    for row in shoes_rows:
        if type(row) is not dict or set(row.keys()) != {"id", "threshold_km"}:
            raise ValueError("shoe row must have exactly id and threshold_km")
        shoe_id = shoes_validate_id(row["id"])
        threshold = row["threshold_km"]
        if type(threshold) is not int or not (600 <= threshold <= 800):
            raise ValueError("threshold_km must be an integer from 600 to 800")
        if shoe_id in thresholds:
            raise ValueError("shoe ids must be unique")
        thresholds[shoe_id] = threshold

    totals = {shoe_id: Fraction(0) for shoe_id in thresholds}
    crossed = {shoe_id: None for shoe_id in thresholds}
    total_km = Fraction(0)
    activity_ids = set()

    for row in activity_rows:
        if type(row) is not dict or set(row.keys()) != {"id", "shoe_id", "km"}:
            raise ValueError("activity row must have exactly id, shoe_id, km")
        activity_id = shoes_validate_id(row["id"])
        shoe_id = shoes_validate_id(row["shoe_id"])
        if shoe_id not in thresholds:
            raise ValueError("activity references an unknown shoe")
        if activity_id in activity_ids:
            raise ValueError("activity ids must be unique")
        activity_ids.add(activity_id)
        km = row["km"]
        if not shoes_is_number(km) or km < 0:
            raise ValueError("km must be a finite nonnegative number up to 1000000")
        exact_km = Fraction(str(km))
        totals[shoe_id] += exact_km
        total_km += exact_km
        if crossed[shoe_id] is None and totals[shoe_id] >= thresholds[shoe_id]:
            crossed[shoe_id] = activity_id

    result_shoes = []
    retire_ids = []
    for shoe_id in sorted(thresholds):
        km = totals[shoe_id]
        retire = km >= thresholds[shoe_id]
        if retire:
            retire_ids.append(shoe_id)
        result_shoes.append(
            {
                "id": shoe_id,
                "km": shoes_round6(km),
                "retire": retire,
                "crossed_on": crossed[shoe_id],
            }
        )

    return {
        "shoes": result_shoes,
        "retire_ids": retire_ids,
        "total_km": shoes_round6(total_km),
    }


# --- Strict RFC 4180 CSV Adapter & Envelope Layer ---
def _no_dup(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out


def _no_const(tok: str) -> Any:
    raise ValueError(tok)


def _parse_int(tok: str) -> Any:
    return float("inf") if len(tok) > 32 else int(tok)


def _loads(s: str) -> Any:
    return json.loads(s, object_pairs_hook=_no_dup, parse_constant=_no_const, parse_int=_parse_int)


def _inv(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _csv_rows(text: str, header: list[str], allow_empty: bool) -> list[dict[str, str]] | None:
    if type(text) is not str or not text or len(text) > 100000:
        return None
    rows: list[list[str]] = []
    row: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == '"':
            i += 1
            parts: list[str] = []
            closed = False
            while i < n:
                ch = text[i]
                if ch == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        parts.append('"')
                        i += 2
                    else:
                        i += 1
                        closed = True
                        break
                else:
                    parts.append(ch)
                    i += 1
            if not closed:
                return None
            row.append("".join(parts))
            if i == n:
                rows.append(row); row = []; break
            if text[i] == ",":
                i += 1
                if i == n:
                    row.append(""); rows.append(row); row = []
            elif text[i] == "\n":
                rows.append(row); row = []; i += 1
            elif text[i] == "\r":
                if i + 1 < n and text[i + 1] == "\n":
                    rows.append(row); row = []; i += 2
                else:
                    return None
            else:
                return None
        else:
            st = i
            while i < n and text[i] not in (",", "\n", "\r", '"'):
                i += 1
            if i < n and text[i] == '"':
                return None
            row.append(text[st:i])
            if i == n:
                rows.append(row); row = []; break
            if text[i] == ",":
                i += 1
                if i == n:
                    row.append(""); rows.append(row); row = []
            elif text[i] == "\n":
                rows.append(row); row = []; i += 1
            elif text[i] == "\r":
                if i + 1 < n and text[i + 1] == "\n":
                    rows.append(row); row = []; i += 2
                else:
                    return None
            else:
                return None
    if not rows or rows[0] != header:
        return None
    body = rows[1:]
    if (not allow_empty and not body) or len(body) > 200:
        return None
    out: list[dict[str, str]] = []
    for r in body:
        if len(r) != len(header):
            return None
        out.append(dict(zip(header, r)))
    return out


def _csv_int(s: str, lo: int, hi: int) -> int | None:
    if not s or not s.isascii() or not s.isdigit() or (len(s) > 1 and s[0] == "0") or len(s) > 10:
        return None
    v = int(s)
    return v if lo <= v <= hi else None


def _csv_num(s: str, lo: Fraction, hi: Fraction) -> float | None:
    if not s or s != s.strip() or len(s) > 32 or s[0] in ("+", "-"):
        return None
    ps = s.split(".")
    if len(ps) > 2 or not all(p.isascii() and p.isdigit() for p in ps if p != ""):
        return None
    if (len(ps) == 1 and not ps[0]) or (len(ps) == 2 and (not ps[0] or not ps[1])):
        return None
    fr = Fraction(s)
    if not (lo <= fr <= hi):
        return None
    fv = float(s)
    if not math.isfinite(fv) or Fraction(str(fv)) != fr:
        return None
    return fv


def _csv_bool(s: str) -> bool | None:
    return True if s == "true" else (False if s == "false" else None)


def _h_pack(tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["items"]}
    if type(payload) is not dict:
        return _inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["items"]}
    if not ks.issubset({"items", "items_csv"}) or ks == {"items", "items_csv"}:
        return _inv(tid, "bad_shape")
    if "items" in payload:
        if payload["items"] is None:
            return {"task_id": tid, "status": "needs_more_data", "missing": ["items"]}
        if type(payload["items"]) is not list:
            return _inv(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != pack_ITEM_KEYS for r in payload["items"]):
            return _inv(tid, "bad_shape")
        native = {"items": payload["items"]}
    else:
        if payload["items_csv"] is None:
            return {"task_id": tid, "status": "needs_more_data", "missing": ["items_csv"]}
        parsed = _csv_rows(payload["items_csv"], ["id", "grams", "group"], allow_empty=False)
        if parsed is None:
            return _inv(tid, "bad_value")
        items = []
        for r in parsed:
            gv = _csv_int(r["grams"], 0, 1000000)
            if gv is None:
                return _inv(tid, "bad_value")
            items.append({"id": r["id"], "grams": gv, "group": r["group"]})
        native = {"items": items}
    try:
        res = pack_solve(native)
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res}


def _h_shots(tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["shots", "teams"]}
    if type(payload) is not dict:
        return _inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset({"teams", "shots", "shots_csv"}) or ("shots" in ks and "shots_csv" in ks):
        return _inv(tid, "bad_shape")
    missing = []
    if "teams" not in ks or payload["teams"] is None:
        missing.append("teams")
    if "shots" not in ks and "shots_csv" not in ks:
        missing.append("shots")
    elif "shots" in ks and payload["shots"] is None:
        missing.append("shots")
    elif "shots_csv" in ks and payload["shots_csv"] is None:
        missing.append("shots_csv")
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

    teams = payload["teams"]
    if type(teams) is not list or len(teams) != 2:
        return _inv(tid, "bad_value")
    try:
        t0, t1 = shots_text(teams[0]), shots_text(teams[1])
    except ValueError:
        return _inv(tid, "bad_value")
    if t0 == t1:
        return _inv(tid, "bad_value")

    if "shots" in payload:
        raw_s = payload["shots"]
        if type(raw_s) is not list:
            return _inv(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != SHOTS_SHOT_KEYS for r in raw_s):
            return _inv(tid, "bad_shape")
        native = {"teams": teams, "shots": raw_s}
    else:
        parsed = _csv_rows(payload["shots_csv"], ["id", "team", "xg", "on_target", "goal"], allow_empty=True)
        if parsed is None:
            return _inv(tid, "bad_value")
        s_list = []
        for r in parsed:
            xg = _csv_num(r["xg"], Fraction(0), Fraction(1))
            ot, gl = _csv_bool(r["on_target"]), _csv_bool(r["goal"])
            if xg is None or ot is None or gl is None:
                return _inv(tid, "bad_value")
            s_list.append({"id": r["id"], "team": r["team"], "xg": xg, "on_target": ot, "goal": gl})
        native = {"teams": teams, "shots": s_list}
    try:
        res = shots_solve(native)
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res}


def _h_shoes(tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["activities", "shoes"]}
    if type(payload) is not dict:
        return _inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset({"shoes", "shoes_csv", "activities", "activities_csv"}) or ("shoes" in ks and "shoes_csv" in ks) or ("activities" in ks and "activities_csv" in ks):
        return _inv(tid, "bad_shape")
    missing = []
    if "shoes" not in ks and "shoes_csv" not in ks:
        missing.append("shoes")
    elif "shoes" in ks and payload["shoes"] is None:
        missing.append("shoes")
    elif "shoes_csv" in ks and payload["shoes_csv"] is None:
        missing.append("shoes_csv")
    if "activities" not in ks and "activities_csv" not in ks:
        missing.append("activities")
    elif "activities" in ks and payload["activities"] is None:
        missing.append("activities")
    elif "activities_csv" in ks and payload["activities_csv"] is None:
        missing.append("activities_csv")
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

    # Shape-first validation in deterministic order: shoes then activities
    if "shoes" in payload:
        if type(payload["shoes"]) is not list:
            return _inv(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "threshold_km"} for r in payload["shoes"]):
            return _inv(tid, "bad_shape")
    if "activities" in payload:
        if type(payload["activities"]) is not list:
            return _inv(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "shoe_id", "km"} for r in payload["activities"]):
            return _inv(tid, "bad_shape")

    if "shoes" in payload:
        sh_list = payload["shoes"]
    else:
        parsed = _csv_rows(payload["shoes_csv"], ["id", "threshold_km"], allow_empty=False)
        if parsed is None:
            return _inv(tid, "bad_value")
        sh_list = []
        for r in parsed:
            thr = _csv_int(r["threshold_km"], 600, 800)
            if thr is None:
                return _inv(tid, "bad_value")
            sh_list.append({"id": r["id"], "threshold_km": thr})

    if "activities" in payload:
        ac_list = payload["activities"]
    else:
        parsed = _csv_rows(payload["activities_csv"], ["id", "shoe_id", "km"], allow_empty=True)
        if parsed is None:
            return _inv(tid, "bad_value")
        ac_list = []
        for r in parsed:
            km = _csv_num(r["km"], Fraction(0), Fraction(1000000))
            if km is None:
                return _inv(tid, "bad_value")
            ac_list.append({"id": r["id"], "shoe_id": r["shoe_id"], "km": km})

    try:
        res = shoes_solve({"shoes": sh_list, "activities": ac_list})
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res}


HANDLERS = {
    "ops-fit-backpack-baseweight-oz": _h_pack,
    "ops-fit-soccer-xg-shot-rollup": _h_shots,
    "ops-fit-strava-shoe-mileage-log": _h_shoes,
}


def parse_envelope(text: str) -> tuple[str, dict[str, Any]]:
    raw = _loads(text.strip())
    if not isinstance(raw, dict) or set(raw.keys()) != {"handler", "input"}:
        raise ValueError("INVALID_ENVELOPE")
    tid = raw["handler"]
    if not isinstance(tid, str) or tid not in ROUTE_MAP:
        raise ValueError("UNKNOWN_TASK")
    doc = raw["input"]
    if not isinstance(doc, dict) or len(doc) != 1:
        raise ValueError("INVALID_JSON_WRAPPER")
    if ROUTE_MAP[tid] not in doc:
        raise ValueError("ROUTE_MISMATCH")
    return tid, doc


def render(text: str) -> str:
    tid, doc = parse_envelope(text)
    res = HANDLERS[tid](tid, doc[ROUTE_MAP[tid]])
    return json.dumps(res, sort_keys=True, separators=(",", ":"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic renderer for ops-fit-backpack-baseweight-oz")
    ap.add_argument("--input", dest="input_path", default=None, help="Path to envelope input file")
    args = ap.parse_args(argv)
    raw = Path(args.input_path).read_text(encoding="utf-8") if args.input_path else sys.stdin.read()
    try:
        out = render(raw)
    except Exception as exc:
        print(f"RENDER_ERROR: {exc}", file=sys.stderr)
        return 1
    sys.stdout.write(out + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
