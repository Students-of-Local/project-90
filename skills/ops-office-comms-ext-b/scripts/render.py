#!/usr/bin/env python3
"""Deterministic renderer for ops-office-comms-ext-b."""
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


def _loads(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_no_dups, parse_constant=_no_const)


def _is_dec_str(x: Any) -> bool:
    if type(x) is not str or not x or len(x) > 10:
        return False
    if x.count(".") > 1:
        return False
    parts = x.split(".")
    return all(p != "" and all("0" <= c <= "9" for c in p) for p in parts)


def _dec(x: str) -> Decimal:
    return Decimal(x)


def _qint(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}


def _ensure_obj(wf: str, payload: Any, req: list[str]) -> dict[str, Any] | None:
    if type(payload) is not dict:
        return _bad(wf, "bad_shape")
    missing = [k for k in req if k not in payload]
    if missing:
        return _need(wf, missing)
    if any(k not in req for k in payload.keys()):
        return _bad(wf, "bad_shape")
    return None


def _is_int(v: Any, lo: int, hi: int) -> bool:
    return type(v) is int and lo <= v <= hi


def _name_ok(s: str, extra: str = "") -> bool:
    return bool(s) and all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in extra for c in s)


def _hm_to_min(s: str) -> int | None:
    if type(s) is not str or len(s) != 5 or s[2] != ":":
        return None
    hh, mm = s[:2], s[3:]
    if not (all("0" <= c <= "9" for c in hh) and all("0" <= c <= "9" for c in mm)):
        return None
    h = int(hh)
    m = int(mm)
    if h < 0 or h > 23 or m < 0 or m > 59:
        return None
    return h * 60 + m


def _parse_date8(s: str) -> tuple[int, int, int] | None:
    if type(s) is not str or len(s) != 8 or not all("0" <= c <= "9" for c in s):
        return None
    y = int(s[0:4]); mo = int(s[4:6]); d = int(s[6:8])
    if y < 1990 or y > 2100 or mo < 1 or mo > 12 or d < 1 or d > 31:
        return None
    if mo in (4, 6, 9, 11) and d > 30:
        return None
    if mo == 2:
        leap = (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0))
        if d > (29 if leap else 28):
            return None
    return (y, mo, d)


def _date_ord(t: tuple[int, int, int]) -> int:
    y, m, d = t
    if m <= 2:
        y -= 1
        m += 12
    return 365 * y + y // 4 - y // 100 + y // 400 + (153 * (m - 3) + 2) // 5 + d


def wf_hockey(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-hockey-corsi-fenwick"
    req = ["sog_for", "sog_against", "missed_for", "missed_against", "blocked_for", "blocked_against", "goals_for", "goals_against"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    vals: dict[str, int] = {}
    for k in req:
        v = payload[k]
        if not _is_int(v, 0, 500):
            return _bad(wf)
        vals[k] = v
    sf, sa, mf, ma, bf, ba, gf, ga = [vals[k] for k in req]
    if gf > sf or ga > sa:
        return _bad(wf)
    cf = sf + mf + bf
    ca = sa + ma + ba
    ff = sf + mf
    fa = sa + ma
    ct = cf + ca
    ft = ff + fa
    if ct == 0 or ft == 0 or sf == 0 or sa == 0:
        return _bad(wf)
    corsi_bp = _qint(Decimal(cf * 10000) / Decimal(ct))
    fen_bp = _qint(Decimal(ff * 10000) / Decimal(ft))
    sh_bp = _qint(Decimal(gf * 10000) / Decimal(sf))
    sv_bp = _qint(Decimal((sa - ga) * 10000) / Decimal(sa))
    return {"task_id": wf, "status": "valid", "corsi_pct_bp": corsi_bp, "fenwick_pct_bp": fen_bp, "pdo": sh_bp + sv_bp, "shooting_pct_bp": sh_bp, "save_pct_bp": sv_bp}


def wf_chess(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-chess-swiss-pairing-qa"
    req = ["rounds", "players", "pairings", "rematches_allowed"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    rounds = payload["rounds"]
    players = payload["players"]
    pairings = payload["pairings"]
    rem = payload["rematches_allowed"]
    if not _is_int(rounds, 1, 20) or not _is_int(players, 2, 200) or type(rem) is not bool:
        return _bad(wf)
    if type(pairings) is not str or not pairings or len(pairings) > 500:
        return _bad(wf)
    seen_pairs: set[tuple[str, str]] = set()
    rematch_count = 0
    streak_viol = 0
    last_color: dict[str, str] = {}
    streak: dict[str, int] = {}
    total_games = 0
    for entry in pairings.split("|"):
        parts = entry.split(":")
        if len(parts) != 3:
            return _bad(wf)
        rnd_s, match_s, col = parts
        if not rnd_s.startswith("R"):
            return _bad(wf)
        rn = rnd_s[1:]
        if not rn or not all("0" <= c <= "9" for c in rn):
            return _bad(wf)
        rnd = int(rn)
        if rnd < 1 or rnd > rounds:
            return _bad(wf)
        pp = match_s.split("-")
        if len(pp) != 2:
            return _bad(wf)
        p1, p2 = pp
        if not p1 or not p2 or p1 == p2:
            return _bad(wf)
        for p in (p1, p2):
            if len(p) > 20 or not _name_ok(p, "_"):
                return _bad(wf)
        if col not in ("W", "B"):
            return _bad(wf)
        key = tuple(sorted([p1, p2]))
        if key in seen_pairs:
            rematch_count += 1
        else:
            seen_pairs.add(key)  # type: ignore[arg-type]
        c1 = col
        c2 = "B" if col == "W" else "W"
        for p, c in ((p1, c1), (p2, c2)):
            if p in last_color and last_color[p] == c:
                streak[p] = streak.get(p, 1) + 1
            else:
                streak[p] = 1
            last_color[p] = c
            if streak[p] >= 3:
                streak_viol += 1
        total_games += 1
    audit = "fail" if ((rematch_count > 0 and not rem) or streak_viol > 0) else "pass"
    return {"task_id": wf, "status": "valid", "audit_status": audit, "color_streak_violations": streak_viol, "rematch_count": rematch_count, "total_games": total_games}


def wf_ski(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-ski-vert-run-summary"
    req = ["samples", "lift_threshold_m"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    samples = payload["samples"]
    thr = payload["lift_threshold_m"]
    if not _is_int(thr, 1, 100):
        return _bad(wf)
    if type(samples) is not str or not samples or len(samples) > 800:
        return _bad(wf)
    parts = samples.split("|")
    if len(parts) < 2 or len(parts) > 200:
        return _bad(wf)
    pts: list[tuple[int, int]] = []
    for p in parts:
        kv = p.split(",")
        if len(kv) != 2:
            return _bad(wf)
        e_s, s_s = kv
        if not e_s or not s_s or not all("0" <= c <= "9" for c in e_s) or not all("0" <= c <= "9" for c in s_s):
            return _bad(wf)
        e = int(e_s); sp = int(s_s)
        if e < 0 or e > 5000 or sp < 0 or sp > 200:
            return _bad(wf)
        pts.append((e, sp))
    net_vert = 0
    run_count = 0
    in_run = False
    max_speed = 0
    for i in range(1, len(pts)):
        prev_e, _ = pts[i - 1]
        cur_e, cur_s = pts[i]
        if cur_s > max_speed:
            max_speed = cur_s
        diff = cur_e - prev_e
        if diff < -thr:
            net_vert += (-diff)
            if not in_run:
                run_count += 1
                in_run = True
        elif diff > thr:
            in_run = False
    if pts[0][1] > max_speed:
        max_speed = pts[0][1]
    return {"task_id": wf, "status": "valid", "max_speed_kmh": max_speed, "net_vertical_m": net_vert, "run_count": run_count}

def wf_paddle(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-paddle-kayak-tide-plan"
    req = ["route_nm", "paddle_speed_kn", "current_kn", "tide_windows", "launch_name"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    route = payload["route_nm"]; speed = payload["paddle_speed_kn"]; current = payload["current_kn"]
    windows = payload["tide_windows"]; name = payload["launch_name"]
    for v in (route, speed, current):
        if not _is_dec_str(v):
            return _bad(wf)
    route_d = _dec(route); speed_d = _dec(speed); current_d = _dec(current)
    if route_d <= 0 or route_d > 200 or speed_d <= 0 or speed_d > 20 or current_d < 0 or current_d > 10:
        return _bad(wf)
    if type(name) is not str or not name or len(name) > 60 or name != name.strip():
        return _bad(wf)
    if any(ord(c) < 32 or ord(c) == 127 for c in name):
        return _bad(wf)
    if type(windows) is not str or not windows or len(windows) > 200:
        return _bad(wf)
    wins: list[tuple[int, int, str, str]] = []
    for w in windows.split("|"):
        parts = w.split("-")
        if len(parts) != 2:
            return _bad(wf)
        a, b = parts
        sa = _hm_to_min(a); sb = _hm_to_min(b)
        if sa is None or sb is None or sb <= sa:
            return _bad(wf)
        wins.append((sa, sb, a, b))
    eff = speed_d + (current_d / Decimal(2))
    if eff <= 0:
        return _bad(wf)
    transit_minutes = _qint((route_d * Decimal(60)) / eff)
    chosen = "none"
    fit = False
    for sa, sb, a, b in wins:
        if sb - sa >= transit_minutes:
            chosen = a + "-" + b
            fit = True
            break
    return {"task_id": wf, "status": "valid", "launch_name": name, "transit_minutes": transit_minutes, "recommended_window": chosen, "window_fit": fit}


def wf_hrv(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-sleep-hrv-recovery-z"
    req = ["hrv_values", "rhr_values", "today_hrv", "today_rhr"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    hrv = payload["hrv_values"]; rhr = payload["rhr_values"]; th = payload["today_hrv"]; tr = payload["today_rhr"]
    if not _is_int(th, 1, 300) or not _is_int(tr, 20, 140):
        return _bad(wf)

    def parse_list(s: Any, lo: int, hi: int) -> list[int] | None:
        if type(s) is not str or not s or len(s) > 400:
            return None
        parts = s.split("|")
        if len(parts) < 3 or len(parts) > 60:
            return None
        out: list[int] = []
        for p in parts:
            if not p or not all("0" <= c <= "9" for c in p):
                return None
            v = int(p)
            if v < lo or v > hi:
                return None
            out.append(v)
        return out

    hrv_l = parse_list(hrv, 1, 300)
    rhr_l = parse_list(rhr, 20, 140)
    if hrv_l is None or rhr_l is None:
        return _bad(wf)
    mu_h = sum(Decimal(v) for v in hrv_l) / Decimal(len(hrv_l))
    mu_r = sum(Decimal(v) for v in rhr_l) / Decimal(len(rhr_l))
    var_h = sum((Decimal(v) - mu_h) * (Decimal(v) - mu_h) for v in hrv_l) / Decimal(len(hrv_l))
    var_r = sum((Decimal(v) - mu_r) * (Decimal(v) - mu_r) for v in rhr_l) / Decimal(len(rhr_l))
    if var_h == 0 or var_r == 0:
        return _bad(wf)
    sd_h = var_h.sqrt()
    sd_r = var_r.sqrt()
    z_hrv = _qint(((Decimal(th) - mu_h) / sd_h) * Decimal(100))
    z_rhr = _qint(((Decimal(tr) - mu_r) / sd_r) * Decimal(100))
    recovery = z_hrv - z_rhr
    if recovery >= 100:
        flag = "green"
    elif recovery >= -100:
        flag = "yellow"
    else:
        flag = "red"
    return {"task_id": wf, "status": "valid", "hrv_z_x100": z_hrv, "rhr_z_x100": z_rhr, "recovery_flag": flag, "recovery_score_x100": recovery}


def wf_protein(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-protein-per-kg-audit"
    req = ["athlete_kg", "meals_g", "target_g_per_kg"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    kg = payload["athlete_kg"]; meals = payload["meals_g"]; target = payload["target_g_per_kg"]
    if not _is_dec_str(kg) or not _is_dec_str(target):
        return _bad(wf)
    kg_d = _dec(kg); target_d = _dec(target)
    if kg_d <= Decimal("30") or kg_d > Decimal("250") or target_d <= Decimal("0.5") or target_d > Decimal("4.0"):
        return _bad(wf)
    if type(meals) is not str or not meals or len(meals) > 200:
        return _bad(wf)
    parts = meals.split("|")
    if len(parts) < 1 or len(parts) > 12:
        return _bad(wf)
    vals: list[int] = []
    for p in parts:
        if not p or not all("0" <= c <= "9" for c in p):
            return _bad(wf)
        v = int(p)
        if v < 0 or v > 300:
            return _bad(wf)
        vals.append(v)
    total = sum(vals)
    gkg_x100 = _qint((Decimal(total) * Decimal(100)) / kg_d)
    target_total = _qint(target_d * kg_d)
    deficit = target_total - total
    if deficit < 0:
        deficit = 0
    meals_ge20 = sum(1 for v in vals if v >= 20)
    meals_ge30 = sum(1 for v in vals if v >= 30)
    max_share = _qint((Decimal(max(vals)) * Decimal(10000)) / Decimal(total)) if total > 0 else 0
    return {"task_id": wf, "status": "valid", "total_g": total, "g_per_kg_x100": gkg_x100, "target_total_g": target_total, "deficit_g": deficit, "meals_ge20": meals_ge20, "meals_ge30": meals_ge30, "max_meal_share_bp": max_share}


def wf_hydration(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-hydration-electrolyte-cap"
    req = ["duration_hours", "items"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    dur = payload["duration_hours"]; items = payload["items"]
    if not _is_dec_str(dur):
        return _bad(wf)
    dur_d = _dec(dur)
    if dur_d <= 0 or dur_d > 24:
        return _bad(wf)
    if type(items) is not str or not items or len(items) > 400:
        return _bad(wf)
    parts = items.split("|")
    if len(parts) < 1 or len(parts) > 30:
        return _bad(wf)
    total_carb = 0
    total_sodium = 0
    seen: set[str] = set()
    for p in parts:
        kv = p.split(":")
        if len(kv) != 3:
            return _bad(wf)
        name, cg, sm = kv
        if not name or len(name) > 30 or not _name_ok(name, "_-"):
            return _bad(wf)
        low = name.lower()
        if low in seen:
            return _bad(wf)
        seen.add(low)
        if not cg or not sm or not all("0" <= c <= "9" for c in cg) or not all("0" <= c <= "9" for c in sm):
            return _bad(wf)
        cg_v = int(cg); sm_v = int(sm)
        if cg_v < 0 or cg_v > 200 or sm_v < 0 or sm_v > 3000:
            return _bad(wf)
        total_carb += cg_v
        total_sodium += sm_v
    carb_hr = _qint(Decimal(total_carb) / dur_d)
    sodium_hr = _qint(Decimal(total_sodium) / dur_d)
    ratio = _qint((Decimal(total_sodium) * Decimal(100)) / Decimal(total_carb)) if total_carb > 0 else 0
    carb_flag = "ok" if carb_hr <= 90 else "high"
    sodium_flag = "ok" if sodium_hr <= 1000 else "high"
    return {"task_id": wf, "status": "valid", "total_carb_g": total_carb, "total_sodium_mg": total_sodium, "carb_g_per_hr": carb_hr, "sodium_mg_per_hr": sodium_hr, "sodium_per_carb_x100": ratio, "carb_flag": carb_flag, "sodium_flag": sodium_flag}


def wf_referee(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-referee-assign-conflict"
    req = ["games", "refs", "conflicts"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    games = payload["games"]; refs = payload["refs"]; conflicts = payload["conflicts"]
    if type(games) is not str or type(refs) is not str or type(conflicts) is not str:
        return _bad(wf)
    if not games or len(games) > 300 or not refs or len(refs) > 300 or len(conflicts) > 300:
        return _bad(wf)
    game_list: list[tuple[str, str]] = []
    seen_g: set[str] = set()
    for part in games.split("|"):
        kv = part.split(":")
        if len(kv) != 2:
            return _bad(wf)
        gid, div = kv
        if not gid or not div or not _name_ok(gid) or not _name_ok(div):
            return _bad(wf)
        if gid in seen_g:
            return _bad(wf)
        seen_g.add(gid)
        game_list.append((gid, div))
    ref_map: dict[str, set[str]] = {}
    for part in refs.split("|"):
        kv = part.split(":")
        if len(kv) != 2:
            return _bad(wf)
        rid, divs = kv
        if not rid or not divs or not _name_ok(rid):
            return _bad(wf)
        div_list = divs.split(",")
        dset: set[str] = set()
        for d in div_list:
            if not d or not _name_ok(d) or d in dset:
                return _bad(wf)
            dset.add(d)
        if rid in ref_map:
            return _bad(wf)
        ref_map[rid] = dset
    conflict_set: set[tuple[str, str]] = set()
    if conflicts != "none":
        for part in conflicts.split("|"):
            if not part:
                return _bad(wf)
            kv = part.split(":")
            if len(kv) != 2:
                return _bad(wf)
            rid, gid = kv
            if not rid or not gid:
                return _bad(wf)
            conflict_set.add((rid, gid))
    game_ids = {g for g, _ in game_list}
    ref_ids = set(ref_map.keys())
    for rid, gid in conflict_set:
        if rid not in ref_ids or gid not in game_ids:
            return _bad(wf)
    if len(game_list) < 1 or len(game_list) > 30 or len(ref_map) < 1 or len(ref_map) > 30:
        return _bad(wf)
    assigned: dict[str, str] = {}
    assignments: list[str] = []
    blocked = 0
    for gid, div in game_list:
        used = set(assigned.values())
        chosen = None
        for rid in sorted(ref_map.keys()):
            if rid in used:
                continue
            if div not in ref_map[rid]:
                continue
            if (rid, gid) in conflict_set:
                continue
            chosen = rid
            break
        if chosen is None:
            blocked += 1
            assignments.append(gid + ":NONE")
        else:
            assigned[gid] = chosen
            assignments.append(gid + ":" + chosen)
    return {"task_id": wf, "status": "valid", "assigned_count": len(game_list) - blocked, "blocked_count": blocked, "assignments": "|".join(assignments)}

def wf_swim(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-swim-meet-hytek-score"
    req = ["point_table", "results"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    pt = payload["point_table"]; res = payload["results"]
    if type(pt) is not str or type(res) is not str or not pt or not res or len(pt) > 200 or len(res) > 500:
        return _bad(wf)
    table: dict[int, int] = {}
    for part in pt.split("|"):
        kv = part.split(":")
        if len(kv) != 2:
            return _bad(wf)
        rk, pts_s = kv
        if not rk or not pts_s or not all("0" <= c <= "9" for c in rk) or not all("0" <= c <= "9" for c in pts_s):
            return _bad(wf)
        r = int(rk); p = int(pts_s)
        if r < 1 or r > 50 or p < 0 or p > 100 or r in table:
            return _bad(wf)
        table[r] = p
    team_points: dict[str, int] = {}
    event_places: set[tuple[str, int]] = set()
    for part in res.split("|"):
        kv = part.split(":")
        if len(kv) != 3:
            return _bad(wf)
        ev, team, place_s = kv
        if not ev or not team or not place_s:
            return _bad(wf)
        if not _name_ok(ev) or not _name_ok(team, "_"):
            return _bad(wf)
        if not all("0" <= c <= "9" for c in place_s):
            return _bad(wf)
        place = int(place_s)
        if place < 1 or place > 50 or place not in table:
            return _bad(wf)
        key = (ev, place)
        if key in event_places:
            return _bad(wf)
        event_places.add(key)
        team_points[team] = team_points.get(team, 0) + table[place]
    if not team_points:
        return _bad(wf)
    ranking = sorted(team_points.items(), key=lambda x: (-x[1], x[0].lower(), x[0]))
    standings = "|".join([n + ":" + str(p) for n, p in ranking])
    return {"task_id": wf, "status": "valid", "event_count": len(event_places), "team_count": len(team_points), "top_team": ranking[0][0], "top_points": ranking[0][1], "total_points": sum(team_points.values()), "standings": standings}


def wf_marathon_wave(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-marathon-wave-corral"
    req = ["corral_caps", "runners"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    caps = payload["corral_caps"]; runners = payload["runners"]
    if type(caps) is not str or type(runners) is not str or not caps or not runners or len(caps) > 200 or len(runners) > 800:
        return _bad(wf)
    cap_list: list[list[Any]] = []
    seen: set[str] = set()
    for part in caps.split("|"):
        kv = part.split(":")
        if len(kv) != 2:
            return _bad(wf)
        name, n_s = kv
        if not name or not n_s or not _name_ok(name, "_"):
            return _bad(wf)
        if not all("0" <= c <= "9" for c in n_s):
            return _bad(wf)
        n = int(n_s)
        if n < 1 or n > 500 or name in seen:
            return _bad(wf)
        seen.add(name)
        cap_list.append([name, n])
    run_list: list[tuple[str, int]] = []
    seen_r: set[str] = set()
    for part in runners.split("|"):
        kv = part.split(":")
        if len(kv) != 2:
            return _bad(wf)
        bib, qt = kv
        if not bib or not qt or not _name_ok(bib, "_"):
            return _bad(wf)
        if not all("0" <= c <= "9" for c in qt):
            return _bad(wf)
        q = int(qt)
        if q < 60 or q > 1000 or bib in seen_r:
            return _bad(wf)
        seen_r.add(bib)
        run_list.append((bib, q))
    run_list.sort(key=lambda x: (x[1], x[0].lower(), x[0]))
    cap_remaining = [int(c[1]) for c in cap_list]
    assignments: list[str] = []
    unplaced = 0
    for bib, _q in run_list:
        placed = False
        for i, cinfo in enumerate(cap_list):
            if cap_remaining[i] > 0:
                cap_remaining[i] -= 1
                assignments.append(bib + ":" + str(cinfo[0]))
                placed = True
                break
        if not placed:
            unplaced += 1
            assignments.append(bib + ":UNPLACED")
    return {"task_id": wf, "status": "valid", "runner_count": len(run_list), "placed_count": len(run_list) - unplaced, "unplaced_count": unplaced, "assignments": "|".join(assignments)}


def wf_stride(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-running-cadence-stride"
    req = ["samples"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    samples = payload["samples"]
    if type(samples) is not str or not samples or len(samples) > 800:
        return _bad(wf)
    rows: list[tuple[Decimal, int, int]] = []
    for part in samples.split("|"):
        kv = part.split(":")
        if len(kv) != 3:
            return _bad(wf)
        sp, ca, gc = kv
        if not _is_dec_str(sp) or not ca or not gc or not all("0" <= c <= "9" for c in ca) or not all("0" <= c <= "9" for c in gc):
            return _bad(wf)
        sp_d = _dec(sp); cad = int(ca); gct = int(gc)
        if sp_d <= 0 or sp_d > Decimal("10") or cad < 100 or cad > 260 or gct < 100 or gct > 500:
            return _bad(wf)
        rows.append((sp_d, cad, gct))
    if len(rows) < 1 or len(rows) > 100:
        return _bad(wf)
    stride_cms: list[int] = []
    for sp_d, cad, _gct in rows:
        stride_cms.append(_qint((sp_d * Decimal(6000)) / Decimal(cad)))
    avg_stride = _qint(Decimal(sum(stride_cms)) / Decimal(len(stride_cms)))
    avg_gct = _qint(Decimal(sum(g for _, _, g in rows)) / Decimal(len(rows)))
    return {"task_id": wf, "status": "valid", "sample_count": len(rows), "avg_stride_cm": avg_stride, "min_stride_cm": min(stride_cms), "max_stride_cm": max(stride_cms), "avg_gct_ms": avg_gct}


def wf_kayak(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-kayak-pfds-trip-safety"
    req = ["paddlers", "boat_capacity_lb", "total_gear_lb"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    paddlers = payload["paddlers"]; cap = payload["boat_capacity_lb"]; gear = payload["total_gear_lb"]
    if not _is_int(cap, 100, 2000) or not _is_int(gear, 0, 1000):
        return _bad(wf)
    if type(paddlers) is not str or not paddlers or len(paddlers) > 500:
        return _bad(wf)
    rows: list[tuple[str, int, str]] = []
    seen: set[str] = set()
    for part in paddlers.split("|"):
        kv = part.split(":")
        if len(kv) != 3:
            return _bad(wf)
        name, wt_s, pfd = kv
        if not name or not wt_s or not pfd or not _name_ok(name, "_"):
            return _bad(wf)
        low = name.lower()
        if low in seen:
            return _bad(wf)
        seen.add(low)
        if not all("0" <= c <= "9" for c in wt_s):
            return _bad(wf)
        w = int(wt_s)
        if w < 40 or w > 400 or pfd not in ("XS", "S", "M", "L", "XL"):
            return _bad(wf)
        rows.append((name, w, pfd))
    if len(rows) < 1 or len(rows) > 20:
        return _bad(wf)
    total_person = sum(w for _, w, _ in rows)
    total_load = total_person + gear
    util_bp = _qint((Decimal(total_load) * Decimal(10000)) / Decimal(cap))
    over = total_load > cap

    def pfd_ok(w: int, pfd: str) -> bool:
        ranges = {"XS": (40, 90), "S": (90, 120), "M": (120, 170), "L": (170, 220), "XL": (220, 400)}
        lo, hi = ranges[pfd]
        return w >= lo and w <= hi

    mismatch = sum(0 if pfd_ok(w, p) else 1 for _, w, p in rows)
    plan = "ok" if (not over and mismatch == 0) else "review"
    return {"task_id": wf, "status": "valid", "paddler_count": len(rows), "total_person_lb": total_person, "total_load_lb": total_load, "utilization_bp": util_bp, "over_capacity": over, "pfd_mismatch_count": mismatch, "plan_status": plan}

def wf_pacing(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-marathon-pacing-band"
    req = ["target_minutes", "segments"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    target = payload["target_minutes"]; segs = payload["segments"]
    if not _is_int(target, 120, 600):
        return _bad(wf)
    if type(segs) is not str or not segs or len(segs) > 400:
        return _bad(wf)
    rows: list[tuple[Decimal, str]] = []
    for part in segs.split("|"):
        kv = part.split(":")
        if len(kv) != 2:
            return _bad(wf)
        km_s, grade = kv
        if not _is_dec_str(km_s) or grade not in ("flat", "uphill", "downhill"):
            return _bad(wf)
        km = _dec(km_s)
        if km <= 0 or km > 30:
            return _bad(wf)
        rows.append((km, grade))
    if len(rows) < 1 or len(rows) > 20:
        return _bad(wf)
    total_km = sum((km for km, _ in rows), Decimal("0"))
    if total_km < Decimal("40") or total_km > Decimal("45"):
        return _bad(wf)
    factor = {"flat": Decimal("1.00"), "uphill": Decimal("1.10"), "downhill": Decimal("0.95")}
    weighted = sum((km * factor[g] for km, g in rows), Decimal("0"))
    base_sec_per_km = (Decimal(target) * Decimal(60)) / weighted
    paces: list[str] = []
    cum = Decimal("0")
    for km, g in rows:
        seg_sec = base_sec_per_km * km * factor[g]
        cum += seg_sec
        pace_sec = _qint(base_sec_per_km * factor[g])
        paces.append(str(pace_sec))
    finish_sec = _qint(cum)
    avg_pace = _qint((Decimal(target) * Decimal(60)) / total_km)
    h = finish_sec // 3600
    m = (finish_sec % 3600) // 60
    s = finish_sec % 60
    finish_clock = str(h) + ":" + f"{m:02d}" + ":" + f"{s:02d}"
    return {"task_id": wf, "status": "valid", "segment_count": len(rows), "avg_pace_sec_per_km": avg_pace, "finish_clock": finish_clock, "finish_seconds": finish_sec, "segment_paces_sec": "|".join(paces)}


def wf_rss(payload: Any) -> dict[str, Any]:
    wf = "ops-web-rss-opml-dead-feed-audit"
    req = ["feeds"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    feeds = payload["feeds"]
    if type(feeds) is not str or not feeds or len(feeds) > 800:
        return _bad(wf)
    rows: list[tuple[str, str, int]] = []
    seen_name: set[str] = set()
    seen_url: set[str] = set()
    dead = 0
    dup_url = 0
    for part in feeds.split("|"):
        kv = part.split("~")
        if len(kv) != 3:
            return _bad(wf)
        name, url, status_s = kv
        if not name or not url or not status_s:
            return _bad(wf)
        if len(name) > 60 or len(url) > 200:
            return _bad(wf)
        if not all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "._-/" for c in name):
            return _bad(wf)
        if not all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "._-/:" for c in url):
            return _bad(wf)
        if not all("0" <= c <= "9" for c in status_s):
            return _bad(wf)
        st = int(status_s)
        if st < 100 or st > 599:
            return _bad(wf)
        nlow = name.lower()
        if nlow in seen_name:
            return _bad(wf)
        seen_name.add(nlow)
        ulow = url.lower()
        if ulow in seen_url:
            dup_url += 1
        else:
            seen_url.add(ulow)
        if st >= 400:
            dead += 1
        rows.append((name, url, st))
    if len(rows) < 1 or len(rows) > 50:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "feed_count": len(rows), "alive_count": len(rows) - dead, "dead_count": dead, "duplicate_url_count": dup_url}


def wf_arxiv(payload: Any) -> dict[str, Any]:
    wf = "ops-web-arxiv-metadata-oai-pmh"
    req = ["records"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    records = payload["records"]
    if type(records) is not str or not records or len(records) > 800:
        return _bad(wf)
    rows: list[tuple[str, str, int]] = []
    seen: set[str] = set()
    bad_cat = 0
    for part in records.split("|"):
        kv = part.split("~")
        if len(kv) != 3:
            return _bad(wf)
        aid, cat, ac = kv
        if not aid or not cat or not ac:
            return _bad(wf)
        if len(aid) < 5 or len(aid) > 20 or not all(("0" <= c <= "9") or c == "." for c in aid):
            return _bad(wf)
        if aid in seen:
            return _bad(wf)
        seen.add(aid)
        if len(cat) > 20 or not all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in ".-" for c in cat):
            return _bad(wf)
        if not all("0" <= c <= "9" for c in ac):
            return _bad(wf)
        n = int(ac)
        if n < 1 or n > 50:
            return _bad(wf)
        if "." not in cat:
            bad_cat += 1
        rows.append((aid, cat, n))
    if len(rows) < 1 or len(rows) > 50:
        return _bad(wf)
    cats = sorted(set(c for _, c, _ in rows), key=lambda x: (x.lower(), x))
    return {"task_id": wf, "status": "valid", "record_count": len(rows), "total_authors": sum(n for _, _, n in rows), "unique_category_count": len(cats), "invalid_category_count": bad_cat, "categories": "|".join(cats)}


def wf_pubmed(payload: Any) -> dict[str, Any]:
    wf = "ops-web-pubmed-pmid-mesh-extract"
    req = ["articles"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    articles = payload["articles"]
    if type(articles) is not str or not articles or len(articles) > 1000:
        return _bad(wf)
    rows: list[tuple[str, str, list[str], int]] = []
    seen: set[str] = set()
    missing_doi = 0
    for part in articles.split("|"):
        kv = part.split("~")
        if len(kv) != 4:
            return _bad(wf)
        pmid, doi, mesh, year_s = kv
        if not pmid or not year_s:
            return _bad(wf)
        if not all("0" <= c <= "9" for c in pmid) or len(pmid) < 1 or len(pmid) > 10:
            return _bad(wf)
        if pmid in seen:
            return _bad(wf)
        seen.add(pmid)
        if doi == "NA":
            missing_doi += 1
        else:
            if len(doi) > 80 or not all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "./-_" for c in doi):
                return _bad(wf)
        if mesh == "NA":
            mesh_list: list[str] = []
        else:
            mesh_list = mesh.split(",")
            if len(mesh_list) < 1 or len(mesh_list) > 20:
                return _bad(wf)
            seen_m: set[str] = set()
            for m in mesh_list:
                if not m or len(m) > 20 or not all(("A" <= c <= "Z") or ("0" <= c <= "9") for c in m):
                    return _bad(wf)
                if m in seen_m:
                    return _bad(wf)
                seen_m.add(m)
        if not all("0" <= c <= "9" for c in year_s) or len(year_s) != 4:
            return _bad(wf)
        year = int(year_s)
        if year < 1900 or year > 2100:
            return _bad(wf)
        rows.append((pmid, doi, mesh_list, year))
    if len(rows) < 1 or len(rows) > 50:
        return _bad(wf)
    years = [y for _, _, _, y in rows]
    return {"task_id": wf, "status": "valid", "article_count": len(rows), "missing_doi_count": missing_doi, "total_mesh_terms": sum(len(m) for _, _, m, _ in rows), "min_year": min(years), "max_year": max(years)}


def wf_clinical(payload: Any) -> dict[str, Any]:
    wf = "ops-web-clinicaltrials-status-csv"
    req = ["studies"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    studies = payload["studies"]
    if type(studies) is not str or not studies or len(studies) > 1000:
        return _bad(wf)
    rows: list[tuple[str, str, str, int]] = []
    seen: set[str] = set()
    active_statuses = {"Recruiting", "Active", "Enrolling"}
    total_enroll = 0
    active_count = 0
    by_phase: dict[str, int] = {}
    for part in studies.split("|"):
        kv = part.split("~")
        if len(kv) != 4:
            return _bad(wf)
        nct, phase, st, en = kv
        if not nct or not phase or not st or not en:
            return _bad(wf)
        if not nct.startswith("NCT") or len(nct) != 11 or not all("0" <= c <= "9" for c in nct[3:]):
            return _bad(wf)
        if nct in seen:
            return _bad(wf)
        seen.add(nct)
        if phase not in ("Phase1", "Phase2", "Phase3", "Phase4", "NA"):
            return _bad(wf)
        if st not in ("Recruiting", "Active", "Completed", "Withdrawn", "Terminated", "Enrolling"):
            return _bad(wf)
        if not all("0" <= c <= "9" for c in en):
            return _bad(wf)
        enroll = int(en)
        if enroll < 0 or enroll > 1000000:
            return _bad(wf)
        total_enroll += enroll
        if st in active_statuses:
            active_count += 1
        by_phase[phase] = by_phase.get(phase, 0) + 1
        rows.append((nct, phase, st, enroll))
    if len(rows) < 1 or len(rows) > 50:
        return _bad(wf)
    phase_summary = "|".join([k + ":" + str(by_phase[k]) for k in sorted(by_phase.keys())])
    return {"task_id": wf, "status": "valid", "study_count": len(rows), "active_count": active_count, "total_enrollment": total_enroll, "phase_summary": phase_summary}


def wf_wayback(payload: Any) -> dict[str, Any]:
    wf = "ops-web-wayback-cdx-snapshot-pick"
    req = ["target_date", "snapshots"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    target = payload["target_date"]; snaps = payload["snapshots"]
    t = _parse_date8(target) if type(target) is str else None
    if t is None:
        return _bad(wf)
    if type(snaps) is not str or not snaps or len(snaps) > 800:
        return _bad(wf)
    rows: list[tuple[str, tuple[int, int, int], int, str]] = []
    for part in snaps.split("|"):
        kv = part.split("~")
        if len(kv) != 3:
            return _bad(wf)
        ds, st_s, path = kv
        dt = _parse_date8(ds)
        if dt is None:
            return _bad(wf)
        if not all("0" <= c <= "9" for c in st_s) or len(st_s) != 3:
            return _bad(wf)
        st = int(st_s)
        if st < 100 or st > 599:
            return _bad(wf)
        if not path or len(path) > 120 or not all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "/._-" for c in path):
            return _bad(wf)
        rows.append((ds, dt, st, path))
    if len(rows) < 1 or len(rows) > 50:
        return _bad(wf)
    candidates = [r for r in rows if r[2] == 200]
    if not candidates:
        return {"task_id": wf, "status": "valid", "snapshot_count": len(rows), "status_200_count": 0, "selected_date": "none", "selected_path": "none", "day_distance": -1}
    tord = _date_ord(t)
    best = None
    for ds, dt, _st, path in candidates:
        dist = abs(_date_ord(dt) - tord)
        key = (dist, ds, path)
        if best is None or key < best[0]:
            best = (key, ds, path, dist)
    assert best is not None
    return {"task_id": wf, "status": "valid", "snapshot_count": len(rows), "status_200_count": len(candidates), "selected_date": best[1], "selected_path": best[2], "day_distance": best[3]}


def wf_redirect(payload: Any) -> dict[str, Any]:
    wf = "ops-web-http-redirect-chain-csv"
    req = ["traces"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    traces = payload["traces"]
    if type(traces) is not str or not traces or len(traces) > 1000:
        return _bad(wf)
    rows_n = 0
    loop_count = 0
    multi_hop_count = 0
    error4xx_count = 0
    terminal_200_count = 0
    for part in traces.split("|"):
        if ";hops=" not in part:
            return _bad(wf)
        left, right = part.split(";hops=", 1)
        if not left.startswith("start="):
            return _bad(wf)
        start = left[6:]
        if not start or len(start) > 120 or not all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "/._-" for c in start):
            return _bad(wf)
        if not right:
            return _bad(wf)
        hops: list[tuple[str, int]] = []
        for h in right.split(","):
            kv = h.rsplit(":", 1)
            if len(kv) != 2:
                return _bad(wf)
            path, st_s = kv
            if not path or not st_s:
                return _bad(wf)
            if not all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in "/._-" for c in path):
                return _bad(wf)
            if not all("0" <= c <= "9" for c in st_s) or len(st_s) != 3:
                return _bad(wf)
            st = int(st_s)
            if st < 100 or st > 599:
                return _bad(wf)
            hops.append((path, st))
        if len(hops) < 1 or len(hops) > 20:
            return _bad(wf)
        seen_paths: list[str] = []
        loop = False
        for p, _ in hops:
            if p in seen_paths:
                loop = True
                break
            seen_paths.append(p)
        if loop:
            loop_count += 1
        if len(hops) > 1:
            multi_hop_count += 1
        last_st = hops[-1][1]
        if 400 <= last_st <= 499:
            error4xx_count += 1
        if last_st == 200:
            terminal_200_count += 1
        rows_n += 1
    if rows_n < 1 or rows_n > 30:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "trace_count": rows_n, "multi_hop_count": multi_hop_count, "loop_count": loop_count, "terminal_4xx_count": error4xx_count, "terminal_200_count": terminal_200_count}


def wf_serp(payload: Any) -> dict[str, Any]:
    wf = "ops-web-serp-competitor-domain"
    req = ["snapshots"]
    err = _ensure_obj(wf, payload, req)
    if err:
        return err
    snaps = payload["snapshots"]
    if type(snaps) is not str or not snaps or len(snaps) > 1200:
        return _bad(wf)
    domain_counts: dict[str, int] = {}
    domain_best_rank: dict[str, int] = {}
    total_positions = 0
    keyword_count = 0
    for part in snaps.split("|"):
        kv = part.split(":", 1)
        if len(kv) != 2:
            return _bad(wf)
        kw, doms_s = kv
        if not kw or not doms_s or len(kw) > 80:
            return _bad(wf)
        if not all(("A" <= c <= "Z") or ("a" <= c <= "z") or ("0" <= c <= "9") or c in " _-" for c in kw):
            return _bad(wf)
        doms = doms_s.split(",")
        if len(doms) < 1 or len(doms) > 10:
            return _bad(wf)
        keyword_count += 1
        for i, dom in enumerate(doms, start=1):
            if not dom or len(dom) > 80:
                return _bad(wf)
            if not all(("a" <= c <= "z") or ("0" <= c <= "9") or c in ".-" for c in dom):
                return _bad(wf)
            if dom.startswith(".") or dom.endswith(".") or ".." in dom:
                return _bad(wf)
            domain_counts[dom] = domain_counts.get(dom, 0) + 1
            total_positions += 1
            if dom not in domain_best_rank or i < domain_best_rank[dom]:
                domain_best_rank[dom] = i
    if keyword_count < 1 or keyword_count > 30:
        return _bad(wf)
    ranked = sorted(domain_counts.items(), key=lambda x: (-x[1], domain_best_rank[x[0]], x[0]))
    top_domain = ranked[0][0]
    top_count = ranked[0][1]
    top_share_bp = _qint((Decimal(top_count) * Decimal(10000)) / Decimal(total_positions))
    return {"task_id": wf, "status": "valid", "keyword_count": keyword_count, "total_positions": total_positions, "unique_domain_count": len(domain_counts), "top_domain": top_domain, "top_domain_count": top_count, "top_domain_share_bp": top_share_bp}


HANDLERS = {
    "ops-fit-hockey-corsi-fenwick": wf_hockey,
    "ops-fit-chess-swiss-pairing-qa": wf_chess,
    "ops-fit-ski-vert-run-summary": wf_ski,
    "ops-fit-paddle-kayak-tide-plan": wf_paddle,
    "ops-fit-sleep-hrv-recovery-z": wf_hrv,
    "ops-fit-protein-per-kg-audit": wf_protein,
    "ops-fit-hydration-electrolyte-cap": wf_hydration,
    "ops-fit-referee-assign-conflict": wf_referee,
    "ops-fit-swim-meet-hytek-score": wf_swim,
    "ops-fit-marathon-wave-corral": wf_marathon_wave,
    "ops-fit-running-cadence-stride": wf_stride,
    "ops-fit-kayak-pfds-trip-safety": wf_kayak,
    "ops-fit-marathon-pacing-band": wf_pacing,
    "ops-web-rss-opml-dead-feed-audit": wf_rss,
    "ops-web-arxiv-metadata-oai-pmh": wf_arxiv,
    "ops-web-pubmed-pmid-mesh-extract": wf_pubmed,
    "ops-web-clinicaltrials-status-csv": wf_clinical,
    "ops-web-wayback-cdx-snapshot-pick": wf_wayback,
    "ops-web-http-redirect-chain-csv": wf_redirect,
    "ops-web-serp-competitor-domain": wf_serp,
}


def render(text: str) -> str:
    obj = _loads(text.strip())
    if type(obj) is not dict or set(obj.keys()) != {"workflow", "fields"}:
        raise ValueError("renderer input must contain only workflow and fields")
    wf = obj["workflow"]
    if type(wf) is not str or wf not in HANDLERS:
        raise ValueError("unknown or missing workflow")
    payload = obj["fields"]
    out = HANDLERS[wf](payload)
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
