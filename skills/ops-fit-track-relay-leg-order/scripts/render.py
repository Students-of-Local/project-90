#!/usr/bin/env python3
"""Deterministic renderer for ops-fit-track-relay-leg-order (integrating verified league3 solvers + strict CSV adapters)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

KEY_TO_TASK: dict[str, str] = {
    "relay": "ops-fit-track-relay-leg-order",
    "bowl": "ops-fit-bowling-handicap-series",
    "roster": "team-roster-eligibility",
}


# --- Integrated verified solver: league-relay.artifact ---
def relay_validate_id(value):
    if not isinstance(value, str):
        raise ValueError("runner id must be a string")
    if not value or value != value.strip() or len(value) > 64:
        raise ValueError("runner id must be a nonempty trimmed string of at most 64 characters")
    return value


def relay_permutations(items):
    if not items:
        yield ()
        return
    for index, item in enumerate(items):
        rest = items[:index] + items[index + 1:]
        for tail in relay_permutations(rest):
            yield (item,) + tail


def solve_relay(p):
    if not isinstance(p, dict):
        raise ValueError("input must be an object")
    if set(p.keys()) != {"distance_m", "runners", "exchanges"}:
        raise ValueError("input must have exactly distance_m, runners, exchanges")
    distance_m = p["distance_m"]
    if type(distance_m) is not int or distance_m not in (100, 400):
        raise ValueError("distance_m must be integer 100 or 400")
    runners_raw = p["runners"]
    if not isinstance(runners_raw, list) or len(runners_raw) != 4:
        raise ValueError("runners must be a list of exactly 4 objects")
    block_ms = {}
    flying_ms = {}
    ordered_ids = []
    runner_keys = {"id", "block_ms", "flying_ms"}
    for entry in runners_raw:
        if not isinstance(entry, dict):
            raise ValueError("each runner must be an object")
        if set(entry.keys()) != runner_keys:
            raise ValueError("each runner must have exactly id, block_ms, flying_ms")
        runner_id = relay_validate_id(entry["id"])
        if runner_id in block_ms:
            raise ValueError("runner ids must be unique")
        block = entry["block_ms"]
        flying = entry["flying_ms"]
        if type(block) is not int or not (1 <= block <= 1000000):
            raise ValueError("block_ms must be an integer in 1..1000000")
        if type(flying) is not int or not (1 <= flying <= 1000000):
            raise ValueError("flying_ms must be an integer in 1..1000000")
        block_ms[runner_id] = block
        flying_ms[runner_id] = flying
        ordered_ids.append(runner_id)
    exchanges_raw = p["exchanges"]
    if not isinstance(exchanges_raw, list) or len(exchanges_raw) > 200:
        raise ValueError("exchanges must be a list of at most 200 objects")
    exchange_keys = {"out_id", "in_id", "delta_ms"}
    deltas = {}
    for entry in exchanges_raw:
        if not isinstance(entry, dict):
            raise ValueError("each exchange must be an object")
        if set(entry.keys()) != exchange_keys:
            raise ValueError("each exchange must have exactly out_id, in_id, delta_ms")
        out_id = entry["out_id"]
        in_id = entry["in_id"]
        if not isinstance(out_id, str) or out_id not in block_ms:
            raise ValueError("out_id must be a known runner id")
        if not isinstance(in_id, str) or in_id not in block_ms:
            raise ValueError("in_id must be a known runner id")
        if out_id == in_id:
            raise ValueError("exchange runners must be distinct")
        pair = (out_id, in_id)
        if pair in deltas:
            raise ValueError("duplicate ordered exchange pair")
        delta = entry["delta_ms"]
        if type(delta) is not int or not (-100 <= delta <= 1000):
            raise ValueError("delta_ms must be an integer in -100..1000")
        if flying_ms[in_id] + delta <= 0:
            raise ValueError("exchange makes recipient leg non-positive")
        deltas[pair] = delta
    best_total = None
    best_order = None
    best_legs = None
    tied_orders = 0
    for perm in relay_permutations(tuple(ordered_ids)):
        legs = []
        total = 0
        for index, runner_id in enumerate(perm):
            if index == 0:
                leg = block_ms[runner_id]
            else:
                previous_id = perm[index - 1]
                leg = flying_ms[runner_id] + deltas.get((previous_id, runner_id), 0)
            legs.append(leg)
            total += leg
        if best_total is None or total < best_total:
            best_total = total
            best_order = perm
            best_legs = legs
            tied_orders = 1
        elif total == best_total:
            tied_orders += 1
            if perm < best_order:
                best_order = perm
                best_legs = legs
    return {
        "order": list(best_order),
        "legs_ms": best_legs,
        "total_ms": best_total,
        "tied_orders": tied_orders,
    }


# --- Integrated verified solver: league-bowl.artifact ---
_BOWL_KEYS = {"basis", "pct_bp", "players"}
_BOWL_PLAYER_KEYS = {"id", "team", "average", "games"}


def _bowl_int(value, low, high, label):
    if type(value) is not int:
        raise ValueError(f"{label} must be an integer")
    if value < low or value > high:
        raise ValueError(f"{label} must be between {low} and {high}")
    return value


def _bowl_name(value, label):
    if type(value) is not str:
        raise ValueError(f"{label} must be a string")
    if not value or value != value.strip():
        raise ValueError(f"{label} must be a nonempty trimmed string")
    if len(value) > 64:
        raise ValueError(f"{label} must be at most 64 characters")
    return value


def solve_bowl(p):
    if type(p) is not dict:
        raise ValueError("input must be a mapping")
    if set(p.keys()) != _BOWL_KEYS:
        raise ValueError("input keys must be exactly basis, pct_bp, players")
    basis = _bowl_int(p["basis"], 0, 300, "basis")
    pct_bp = _bowl_int(p["pct_bp"], 0, 10000, "pct_bp")
    players = p["players"]
    if type(players) is not list:
        raise ValueError("players must be a list")
    if not (1 <= len(players) <= 200):
        raise ValueError("players must contain between 1 and 200 entries")
    seen_ids = set()
    team_sizes = {}
    parsed = []
    for index, player in enumerate(players):
        if type(player) is not dict:
            raise ValueError(f"player {index} must be an object")
        if set(player.keys()) != _BOWL_PLAYER_KEYS:
            raise ValueError(f"player {index} keys must be exactly id, team, average, games")
        player_id = _bowl_name(player["id"], f"player {index} id")
        if player_id in seen_ids:
            raise ValueError(f"duplicate player id: {player_id}")
        seen_ids.add(player_id)
        team = _bowl_name(player["team"], f"player {index} team")
        average = _bowl_int(player["average"], 0, 300, f"player {index} average")
        games = player["games"]
        if type(games) is not list or len(games) != 3:
            raise ValueError(f"player {index} games must be a list of 3 integers")
        game_values = [_bowl_int(game, 0, 300, f"player {index} games[{slot}]") for slot, game in enumerate(games)]
        handicap = (basis - average) * pct_bp // 10000
        adjusted = [game + handicap for game in game_values]
        scratch_series = sum(game_values)
        adjusted_series = sum(adjusted)
        team_sizes[team] = team_sizes.get(team, 0) + 1
        parsed.append({"id": player_id, "team": team, "handicap": handicap, "scratch_series": scratch_series, "adjusted_series": adjusted_series, "adjusted": adjusted})
    if len(team_sizes) != 2:
        raise ValueError("players must belong to exactly two distinct teams")
    sizes = list(team_sizes.values())
    if sizes[0] != sizes[1]:
        raise ValueError("teams must have equal numbers of players")
    team_names = sorted(team_sizes.keys())
    team_games = {}
    for team in team_names:
        totals = [0, 0, 0]
        for entry in parsed:
            if entry["team"] == team:
                for slot in range(3):
                    totals[slot] += entry["adjusted"][slot]
        team_games[team] = totals
    half_points = {team_names[0]: 0, team_names[1]: 0}
    for slot in range(3):
        left = team_games[team_names[0]][slot]
        right = team_games[team_names[1]][slot]
        if left > right:
            half_points[team_names[0]] += 2
        elif right > left:
            half_points[team_names[1]] += 2
        else:
            half_points[team_names[0]] += 1
            half_points[team_names[1]] += 1
    series = {team: sum(team_games[team]) for team in team_names}
    if series[team_names[0]] > series[team_names[1]]:
        half_points[team_names[0]] += 2
    elif series[team_names[1]] > series[team_names[0]]:
        half_points[team_names[1]] += 2
    else:
        half_points[team_names[0]] += 1
        half_points[team_names[1]] += 1
    players_out = [{"id": e["id"], "handicap": e["handicap"], "scratch_series": e["scratch_series"], "adjusted_series": e["adjusted_series"]} for e in sorted(parsed, key=lambda item: item["id"])]
    teams_out = [{"team": team, "games": team_games[team], "series": series[team], "half_points": half_points[team]} for team in team_names]
    return {"players": players_out, "teams": teams_out}


# --- Integrated verified solver: league-roster.artifact ---
def roster_require_object(obj, expected_keys):
    if type(obj) is not dict:
        raise ValueError("expected object")
    if len(obj) < 1 or len(obj) > 200:
        raise ValueError("object size out of range")
    if set(obj.keys()) != set(expected_keys):
        raise ValueError("object keys mismatch")


def roster_require_string(value):
    if type(value) is not str:
        raise ValueError("expected string")
    if len(value) < 1 or len(value) > 64:
        raise ValueError("string length out of range")
    if value.strip() != value:
        raise ValueError("string is not trimmed")


def roster_require_date(value):
    if type(value) is not str or len(value) != 10:
        raise ValueError("invalid date")
    for index, char in enumerate(value):
        if index in (4, 7):
            if char != "-":
                raise ValueError("invalid date separator")
        else:
            code = ord(char)
            if code < 48 or code > 57:
                raise ValueError("invalid date digit")
    year = int(value[0:4])
    month = int(value[5:7])
    day = int(value[8:10])
    if year < 1900 or year > 2100:
        raise ValueError("year out of range")
    if month < 1 or month > 12:
        raise ValueError("month out of range")
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    month_days = (31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    if day < 1 or day > month_days[month - 1]:
        raise ValueError("day out of range")
    return value


def roster_require_bool(value):
    if type(value) is not bool:
        raise ValueError("expected bool")


def roster_require_jersey(value):
    if type(value) is not int:
        raise ValueError("expected integer")
    if value < 0 or value > 999:
        raise ValueError("jersey out of range")


def solve_roster(p):
    roster_require_object(p, ("divisions", "players"))
    divisions = p["divisions"]
    players = p["players"]
    if type(divisions) is not list or len(divisions) < 1 or len(divisions) > 200:
        raise ValueError("invalid divisions list")
    if type(players) is not list or len(players) < 1 or len(players) > 200:
        raise ValueError("invalid players list")
    division_bounds = {}
    for division in divisions:
        roster_require_object(division, ("id", "born_from", "born_through"))
        division_id = division["id"]
        roster_require_string(division_id)
        if division_id in division_bounds:
            raise ValueError("duplicate division id")
        born_from = roster_require_date(division["born_from"])
        born_through = roster_require_date(division["born_through"])
        if born_from > born_through:
            raise ValueError("birth window not ordered")
        division_bounds[division_id] = (born_from, born_through)
    player_rows = []
    seen_player_ids = set()
    for player in players:
        roster_require_object(player, ("id", "team", "division", "birth", "waiver", "jersey"))
        player_id = player["id"]
        roster_require_string(player_id)
        if player_id in seen_player_ids:
            raise ValueError("duplicate player id")
        seen_player_ids.add(player_id)
        team = player["team"]
        roster_require_string(team)
        division_id = player["division"]
        roster_require_string(division_id)
        if division_id not in division_bounds:
            raise ValueError("unknown division")
        birth = roster_require_date(player["birth"])
        waiver = player["waiver"]
        roster_require_bool(waiver)
        jersey = player["jersey"]
        roster_require_jersey(jersey)
        player_rows.append((player_id, team, division_id, birth, waiver, jersey))
    age_flags = []
    waiver_flags = []
    jersey_groups = {}
    for player_id, team, division_id, birth, waiver, jersey in player_rows:
        born_from, born_through = division_bounds[division_id]
        if birth < born_from or birth > born_through:
            age_flags.append(player_id)
        if not waiver:
            waiver_flags.append(player_id)
        jersey_groups.setdefault((team, jersey), []).append(player_id)
    jersey_flags = []
    for group in jersey_groups.values():
        if len(group) > 1:
            jersey_flags.extend(group)
    flagged = set(age_flags)
    flagged.update(waiver_flags)
    flagged.update(jersey_flags)
    eligible = sorted(player_id for player_id, _, _, _, _, _ in player_rows if player_id not in flagged)
    return {
        "age_flags": sorted(age_flags),
        "waiver_flags": sorted(waiver_flags),
        "jersey_flags": sorted(jersey_flags),
        "eligible": eligible,
        "pass_all": len(eligible) == len(player_rows),
    }


# --- Strict JSON envelope & RFC 4180 CSV adapter layer ---
def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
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
    return json.loads(s, object_pairs_hook=_no_dups, parse_constant=_no_const, parse_int=_parse_int)


def _inv(tid: str, err: str) -> dict[str, Any]:
    return {"task_id": tid, "status": "invalid", "error": err}


def _parse_csv(text: str, header: list[str], allow_empty: bool) -> list[dict[str, str]] | None:
    if type(text) is not str or not text or len(text) > 100000:
        return None
    rows: list[list[str]] = []
    cur: list[str] = []
    i = 0
    n = len(text)
    ncols = len(header)
    while i < n:
        if text[i] == '"':
            i += 1
            buf: list[str] = []
            closed = False
            while i < n:
                ch = text[i]
                if ch == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        buf.append('"')
                        i += 2
                    else:
                        i += 1
                        closed = True
                        break
                else:
                    buf.append(ch)
                    i += 1
            if not closed:
                return None
            cur.append("".join(buf))
            if i == n:
                rows.append(cur)
                cur = []
                break
            if text[i] == ",":
                i += 1
                if i == n:
                    cur.append("")
                    rows.append(cur)
                    cur = []
            elif text[i] == "\n":
                rows.append(cur)
                cur = []
                i += 1
            elif text[i] == "\r":
                if i + 1 < n and text[i + 1] == "\n":
                    rows.append(cur)
                    cur = []
                    i += 2
                else:
                    return None
            else:
                return None
        else:
            start = i
            while i < n and text[i] not in (",", "\n", "\r", '"'):
                i += 1
            if i < n and text[i] == '"':
                return None
            cur.append(text[start:i])
            if i == n:
                rows.append(cur)
                cur = []
                break
            if text[i] == ",":
                i += 1
                if i == n:
                    cur.append("")
                    rows.append(cur)
                    cur = []
            elif text[i] == "\n":
                rows.append(cur)
                cur = []
                i += 1
            elif text[i] == "\r":
                if i + 1 < n and text[i + 1] == "\n":
                    rows.append(cur)
                    cur = []
                    i += 2
                else:
                    return None
            else:
                return None
    if not rows or rows[0] != header:
        return None
    data = rows[1:]
    if (not allow_empty and not data) or len(data) > 200:
        return None
    out: list[dict[str, str]] = []
    for r in data:
        if len(r) != ncols:
            return None
        out.append(dict(zip(header, r)))
    return out


def _csv_int(s: str, lo: int, hi: int) -> int | None:
    if not s or not s.isascii() or len(s) > 12:
        return None
    if s[0] == "-":
        digits = s[1:]
        if not digits or not digits.isdigit() or digits == "0" or (len(digits) > 1 and digits[0] == "0"):
            return None
    else:
        if not s.isdigit() or (len(s) > 1 and s[0] == "0"):
            return None
    v = int(s)
    return v if lo <= v <= hi else None


def _csv_bool(s: str) -> bool | None:
    if s == "true":
        return True
    if s == "false":
        return False
    return None


def _csv_quote(s: str) -> str:
    if any(c in s for c in (",", '"', "\n", "\r")):
        return '"' + s.replace('"', '""') + '"'
    return s


def _handle_relay(tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["distance_m", "exchanges", "runners"]}
    if type(payload) is not dict:
        return _inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset({"distance_m", "runners", "runners_csv", "exchanges", "exchanges_csv"}) or ("runners" in ks and "runners_csv" in ks) or ("exchanges" in ks and "exchanges_csv" in ks):
        return _inv(tid, "bad_shape")
    missing = []
    if "distance_m" not in ks or payload["distance_m"] is None:
        missing.append("distance_m")
    if "runners" not in ks and "runners_csv" not in ks:
        missing.append("runners")
    elif "runners" in ks and payload["runners"] is None:
        missing.append("runners")
    elif "runners_csv" in ks and payload["runners_csv"] is None:
        missing.append("runners_csv")
    if "exchanges" not in ks and "exchanges_csv" not in ks:
        missing.append("exchanges")
    elif "exchanges" in ks and payload["exchanges"] is None:
        missing.append("exchanges")
    elif "exchanges_csv" in ks and payload["exchanges_csv"] is None:
        missing.append("exchanges_csv")
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

    if "runners" in payload:
        rr = payload["runners"]
        if type(rr) is not list:
            return _inv(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "block_ms", "flying_ms"} for r in rr):
            return _inv(tid, "bad_shape")
    if "exchanges" in payload:
        ex = payload["exchanges"]
        if type(ex) is not list:
            return _inv(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"out_id", "in_id", "delta_ms"} for r in ex):
            return _inv(tid, "bad_shape")

    if "runners" in payload:
        runners = payload["runners"]
    else:
        parsed = _parse_csv(payload["runners_csv"], ["id", "block_ms", "flying_ms"], allow_empty=False)
        if parsed is None:
            return _inv(tid, "bad_value")
        runners = []
        for r in parsed:
            blk = _csv_int(r["block_ms"], 1, 1000000)
            fly = _csv_int(r["flying_ms"], 1, 1000000)
            if blk is None or fly is None:
                return _inv(tid, "bad_value")
            runners.append({"id": r["id"], "block_ms": blk, "flying_ms": fly})

    if "exchanges" in payload:
        exchanges = payload["exchanges"]
    else:
        parsed = _parse_csv(payload["exchanges_csv"], ["out_id", "in_id", "delta_ms"], allow_empty=True)
        if parsed is None:
            return _inv(tid, "bad_value")
        exchanges = []
        for r in parsed:
            dl = _csv_int(r["delta_ms"], -100, 1000)
            if dl is None:
                return _inv(tid, "bad_value")
            exchanges.append({"out_id": r["out_id"], "in_id": r["in_id"], "delta_ms": dl})

    try:
        res = solve_relay({"distance_m": payload["distance_m"], "runners": runners, "exchanges": exchanges})
    except ValueError:
        return _inv(tid, "bad_value")
    csv_lines = ["leg,runner_id,leg_ms"]
    for idx in range(4):
        csv_lines.append(f"{idx + 1},{_csv_quote(res['order'][idx])},{res['legs_ms'][idx]}")
    return {"task_id": tid, "status": "valid", **res, "legs_csv": "\n".join(csv_lines)}


def _handle_bowl(tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["basis", "pct_bp", "players"]}
    if type(payload) is not dict:
        return _inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset({"basis", "pct_bp", "players", "players_csv"}) or ("players" in ks and "players_csv" in ks):
        return _inv(tid, "bad_shape")
    missing = []
    if "basis" not in ks or payload["basis"] is None:
        missing.append("basis")
    if "pct_bp" not in ks or payload["pct_bp"] is None:
        missing.append("pct_bp")
    if "players" not in ks and "players_csv" not in ks:
        missing.append("players")
    elif "players" in ks and payload["players"] is None:
        missing.append("players")
    elif "players_csv" in ks and payload["players_csv"] is None:
        missing.append("players_csv")
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

    if "players" in payload:
        rp = payload["players"]
        if type(rp) is not list:
            return _inv(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "team", "average", "games"} for r in rp):
            return _inv(tid, "bad_shape")
        players = rp
    else:
        parsed = _parse_csv(payload["players_csv"], ["id", "team", "average", "game1", "game2", "game3"], allow_empty=False)
        if parsed is None:
            return _inv(tid, "bad_value")
        players = []
        for r in parsed:
            avg = _csv_int(r["average"], 0, 300)
            g1 = _csv_int(r["game1"], 0, 300)
            g2 = _csv_int(r["game2"], 0, 300)
            g3 = _csv_int(r["game3"], 0, 300)
            if None in (avg, g1, g2, g3):
                return _inv(tid, "bad_value")
            players.append({"id": r["id"], "team": r["team"], "average": avg, "games": [g1, g2, g3]})

    try:
        res = solve_bowl({"basis": payload["basis"], "pct_bp": payload["pct_bp"], "players": players})
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res}


def _handle_roster(tid: str, payload: Any) -> dict[str, Any]:
    if payload is None:
        return {"task_id": tid, "status": "needs_more_data", "missing": ["divisions", "players"]}
    if type(payload) is not dict:
        return _inv(tid, "bad_shape")
    ks = set(payload.keys())
    if not ks.issubset({"divisions", "divisions_csv", "players", "players_csv"}) or ("divisions" in ks and "divisions_csv" in ks) or ("players" in ks and "players_csv" in ks):
        return _inv(tid, "bad_shape")
    missing = []
    if "divisions" not in ks and "divisions_csv" not in ks:
        missing.append("divisions")
    elif "divisions" in ks and payload["divisions"] is None:
        missing.append("divisions")
    elif "divisions_csv" in ks and payload["divisions_csv"] is None:
        missing.append("divisions_csv")
    if "players" not in ks and "players_csv" not in ks:
        missing.append("players")
    elif "players" in ks and payload["players"] is None:
        missing.append("players")
    elif "players_csv" in ks and payload["players_csv"] is None:
        missing.append("players_csv")
    if missing:
        return {"task_id": tid, "status": "needs_more_data", "missing": sorted(missing)}

    if "divisions" in payload:
        rd = payload["divisions"]
        if type(rd) is not list:
            return _inv(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "born_from", "born_through"} for r in rd):
            return _inv(tid, "bad_shape")
    if "players" in payload:
        rp = payload["players"]
        if type(rp) is not list:
            return _inv(tid, "bad_value")
        if any(type(r) is not dict or set(r.keys()) != {"id", "team", "division", "birth", "waiver", "jersey"} for r in rp):
            return _inv(tid, "bad_shape")

    if "divisions" in payload:
        divisions = payload["divisions"]
    else:
        parsed = _parse_csv(payload["divisions_csv"], ["id", "born_from", "born_through"], allow_empty=False)
        if parsed is None:
            return _inv(tid, "bad_value")
        divisions = [{"id": r["id"], "born_from": r["born_from"], "born_through": r["born_through"]} for r in parsed]

    if "players" in payload:
        players = payload["players"]
    else:
        parsed = _parse_csv(payload["players_csv"], ["id", "team", "division", "birth", "waiver", "jersey"], allow_empty=False)
        if parsed is None:
            return _inv(tid, "bad_value")
        players = []
        for r in parsed:
            wv = _csv_bool(r["waiver"])
            jr = _csv_int(r["jersey"], 0, 999)
            if wv is None or jr is None:
                return _inv(tid, "bad_value")
            players.append({"id": r["id"], "team": r["team"], "division": r["division"], "birth": r["birth"], "waiver": wv, "jersey": jr})

    try:
        res = solve_roster({"divisions": divisions, "players": players})
    except ValueError:
        return _inv(tid, "bad_value")
    return {"task_id": tid, "status": "valid", **res}


HANDLERS = {
    "ops-fit-track-relay-leg-order": _handle_relay,
    "ops-fit-bowling-handicap-series": _handle_bowl,
    "team-roster-eligibility": _handle_roster,
}


def render(text: str) -> str:
    env = _loads(text.strip())
    if type(env) is not dict or set(env.keys()) != {"handler", "input"}:
        raise ValueError("envelope must contain only handler and input")
    handler = env["handler"]
    inp = env["input"]
    if type(handler) is not str or handler not in HANDLERS:
        raise ValueError("unknown handler")
    if type(inp) is not dict or len(inp) != 1:
        raise ValueError("input must be a single-key object")
    rk = next(iter(inp))
    if KEY_TO_TASK.get(rk) != handler:
        raise ValueError("handler does not match input route key")
    res = HANDLERS[handler](handler, inp[rk])
    return json.dumps(res, separators=(",", ":"), sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic renderer for ops-fit-track-relay-leg-order")
    ap.add_argument("--input", dest="input_path", default=None, help="Path to envelope input file")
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
