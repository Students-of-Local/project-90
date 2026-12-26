#!/usr/bin/env python3
"""Checker for ops-office-comms-ext-b (independent, no render import)."""
from __future__ import annotations

import argparse
import json
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path
from typing import Any

TITLE_TO_WF = {
    "5v5 shot-attempt CSV (SOG/missed/blocked) to Corsi %, Fenwick % & PDO": "ops-fit-hockey-corsi-fenwick",
    "Swiss chess round pairings & score CSV to rematch & color-streak audit": "ops-fit-chess-swiss-pairing-qa",
    "Ski GPS track CSV (elevation, mph, state) to net vertical ft & run log": "ops-fit-ski-vert-run-summary",
    "Tide high/low CSV + current knots + route nm to slack-window launch .ics": "ops-fit-paddle-kayak-tide-plan",
    "Daily morning HRV rMSSD & RHR CSV to 30d rolling baseline z-score flags": "ops-fit-sleep-hrv-recovery-z",
    "Athlete mass kg + daily meal log CSV to g/kg protein & bolus distribution": "ops-fit-protein-per-kg-audit",
    "Endurance gel/drink mix inventory CSV to hourly carb, sodium & ratio QA": "ops-fit-hydration-electrolyte-cap",
    "Weekend league games CSV + referee cert/conflict list to clean schedule": "ops-fit-referee-assign-conflict",
    "Swim meet event final places CSV + point table to team score standings": "ops-fit-swim-meet-hytek-score",
    "Runner qualifying times CSV + corral caps to pace-sorted wave plan": "ops-fit-marathon-wave-corral",
    "Run telemetry CSV (speed m/s, cadence spm, GCT ms) to stride length CSV": "ops-fit-running-cadence-stride",
    "Group river paddle roster + boat weights + PFD sizes to float-plan CSV": "ops-fit-kayak-pfds-trip-safety",
    "Course elevation profile km + target marathon clock to GAP wristband CSV": "ops-fit-marathon-pacing-band",
    "OPML subscription export + HTTP probe CSV to dead feed & duplicate QA": "ops-web-rss-opml-dead-feed-audit",
    "arXiv OAI-PMH XML records to validated ID, category & author CSV": "ops-web-arxiv-metadata-oai-pmh",
    "PubMed XML article dump to PMID, DOI, MeSH descriptor ID & date CSV": "ops-web-pubmed-pmid-mesh-extract",
    "ClinicalTrials.gov study JSON export to NCT-ID, phase & enrollment CSV": "ops-web-clinicaltrials-status-csv",
    "Wayback Machine CDX CSV + target date to closest HTTP-200 snapshot URL": "ops-web-wayback-cdx-snapshot-pick",
    "Site crawler HTTP redirect trace CSV to multi-hop, loop & 4xx report": "ops-web-http-redirect-chain-csv",
    "SERP top-10 JSONL snapshots across keywords to domain share & rank CSV": "ops-web-serp-competitor-domain",
}

WF_ORDER = [
    "ops-fit-hockey-corsi-fenwick",
    "ops-fit-chess-swiss-pairing-qa",
    "ops-fit-ski-vert-run-summary",
    "ops-fit-paddle-kayak-tide-plan",
    "ops-fit-sleep-hrv-recovery-z",
    "ops-fit-protein-per-kg-audit",
    "ops-fit-hydration-electrolyte-cap",
    "ops-fit-referee-assign-conflict",
    "ops-fit-swim-meet-hytek-score",
    "ops-fit-marathon-wave-corral",
    "ops-fit-running-cadence-stride",
    "ops-fit-kayak-pfds-trip-safety",
    "ops-fit-marathon-pacing-band",
    "ops-web-rss-opml-dead-feed-audit",
    "ops-web-arxiv-metadata-oai-pmh",
    "ops-web-pubmed-pmid-mesh-extract",
    "ops-web-clinicaltrials-status-csv",
    "ops-web-wayback-cdx-snapshot-pick",
    "ops-web-http-redirect-chain-csv",
    "ops-web-serp-competitor-domain",
]


def _reject_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for key, val in pairs:
        if key in seen:
            raise ValueError("duplicate key")
        seen[key] = val
    return seen


def _reject_const(token: str) -> Any:
    raise ValueError("bad const")


def _jload(text: str) -> Any:
    return json.loads(text, object_pairs_hook=_reject_dups, parse_constant=_reject_const)


def _deep_eq(left: Any, right: Any) -> bool:
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        if left.keys() != right.keys():
            return False
        return all(_deep_eq(left[k], right[k]) for k in left)
    if isinstance(left, list):
        if len(left) != len(right):
            return False
        return all(_deep_eq(a, b) for a, b in zip(left, right))
    return left == right

def _parse_input(text: str) -> tuple[str, dict[str, Any] | None]:
    lines = text.splitlines()
    title = ""
    for line in lines:
        for prefix in ("Subject:", "Ticket:", "Memo -", "Work Request:", "Example Intake:"):
            if line.startswith(prefix):
                title = line[len(prefix):].strip()
                break
        if title:
            break
    if title not in TITLE_TO_WF:
        raise ValueError("unmapped title")
    wf = TITLE_TO_WF[title]
    fields: dict[str, Any] = {}
    saw_empty = False
    for line in lines:
        if line.strip() == "(empty submission)":
            saw_empty = True
            continue
        if not line.startswith("- "):
            continue
        body = line[2:]
        if ": " not in body:
            continue
        key, raw = body.split(": ", 1)
        key = key.strip()
        if key == "":
            continue
        raw = raw.strip()
        if raw == "(no details provided)":
            fields[key] = None
        else:
            fields[key] = _jload(raw)
    if saw_empty and not fields:
        return wf, {}
    return wf, fields


def _expect_shape(obj: Any) -> list[str]:
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    if set(obj.keys()) != {"workflow", "fields"}:
        return ["FIX: output must contain exactly the keys workflow and fields."]
    if type(obj["workflow"]) is not str:
        return ["FIX: workflow must be a string."]
    if obj["workflow"] not in WF_ORDER:
        return ["FIX: workflow must match the title row in SKILL.md."]
    return []


def _compare_fields(expected: dict[str, Any] | None, got: Any) -> list[str]:
    if expected is None:
        if got is None:
            return []
        return ["FIX: fields must match the input bullets exactly."]
    if type(got) is not dict:
        return ["FIX: fields must be a JSON object."]
    if list(got.keys()) != list(expected.keys()):
        return ["FIX: field keys must match the input bullets in order."]
    for k in expected:
        if not _deep_eq(expected[k], got[k]):
            return ["FIX: field value for an input bullet does not match the source. Copy every explicit '- key: value' bullet verbatim (keep quoted '|' / ';' / ':' text values intact without splitting or dropping digits, keep unquoted numbers unquoted). Compact one-line JSON only."]
    return []


def _d(s: str) -> Decimal:
    return Decimal(s)


def _qi(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))


def _dec_ok(x: Any) -> bool:
    if type(x) is not str or not x or len(x) > 10:
        return False
    if x.count(".") > 1:
        return False
    parts = x.split(".")
    return all(p != "" and all("0" <= ch <= "9" for ch in p) for p in parts)


def _int_ok(v: Any, lo: int, hi: int) -> bool:
    return type(v) is int and lo <= v <= hi


def _name(s: str, extra: str = "") -> bool:
    return bool(s) and all(("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in extra for ch in s)


def _hm(s: str) -> int | None:
    if type(s) is not str or len(s) != 5 or s[2] != ":":
        return None
    hh, mm = s[:2], s[3:]
    if not (all("0" <= ch <= "9" for ch in hh) and all("0" <= ch <= "9" for ch in mm)):
        return None
    h = int(hh); m = int(mm)
    if h < 0 or h > 23 or m < 0 or m > 59:
        return None
    return h * 60 + m


def _date8(s: str) -> tuple[int, int, int] | None:
    if type(s) is not str or len(s) != 8 or not all("0" <= ch <= "9" for ch in s):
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


def _ord(t: tuple[int, int, int]) -> int:
    y, m, d = t
    yy = y - 1 if m <= 2 else y
    mm = m + 12 if m <= 2 else m
    days = 365 * yy
    days += yy // 4
    days -= yy // 100
    days += yy // 400
    days += (153 * (mm - 3) + 2) // 5
    days += d
    return days


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}


def _shape(wf: str, payload: Any, req: list[str]) -> dict[str, Any] | None:
    if not isinstance(payload, dict):
        return {"task_id": wf, "status": "invalid", "error": "bad_shape"}
    miss: list[str] = []
    for k in req:
        if k not in payload:
            miss.append(k)
    if miss:
        return {"task_id": wf, "status": "needs_more_data", "missing": sorted(miss)}
    extra = [k for k in payload.keys() if k not in req]
    if extra:
        return {"task_id": wf, "status": "invalid", "error": "bad_shape"}
    return None

# ---- independent verifiers (distinct implementations) ----

def v_hockey(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-hockey-corsi-fenwick"
    req = ["sog_for", "sog_against", "missed_for", "missed_against", "blocked_for", "blocked_against", "goals_for", "goals_against"]
    err = _shape(wf, payload, req)
    if err:
        return err
    nums: list[int] = []
    for k in req:
        v = payload[k]
        if not _int_ok(v, 0, 500):
            return _bad(wf)
        nums.append(v)
    sf, sa, mf, ma, bf, ba, gf, ga = nums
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
    corsi = _qi(_d(str(cf * 10000)) / _d(str(ct)))
    fen = _qi(_d(str(ff * 10000)) / _d(str(ft)))
    sh = _qi(_d(str(gf * 10000)) / _d(str(sf)))
    sv = _qi(_d(str((sa - ga) * 10000)) / _d(str(sa)))
    return {"task_id": wf, "status": "valid", "corsi_pct_bp": corsi, "fenwick_pct_bp": fen, "pdo": sh + sv, "shooting_pct_bp": sh, "save_pct_bp": sv}


def v_chess(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-chess-swiss-pairing-qa"
    req = ["rounds", "players", "pairings", "rematches_allowed"]
    err = _shape(wf, payload, req)
    if err:
        return err
    rounds = payload["rounds"]; players = payload["players"]; pairings = payload["pairings"]; rem = payload["rematches_allowed"]
    if not _int_ok(rounds, 1, 20) or not _int_ok(players, 2, 200) or type(rem) is not bool:
        return _bad(wf)
    if type(pairings) is not str or not pairings or len(pairings) > 500:
        return _bad(wf)
    seen: dict[tuple[str, str], int] = {}
    rematches = 0
    streak_bad = 0
    last: dict[str, str] = {}
    run: dict[str, int] = {}
    games = 0
    for entry in pairings.split("|"):
        bits = entry.split(":")
        if len(bits) != 3:
            return _bad(wf)
        rnd_s, match_s, col = bits
        if not rnd_s.startswith("R"):
            return _bad(wf)
        rn = rnd_s[1:]
        if not rn or any(not ("0" <= ch <= "9") for ch in rn):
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
            if len(p) > 20 or not _name(p, "_"):
                return _bad(wf)
        if col not in ("W", "B"):
            return _bad(wf)
        pair = (p1, p2) if p1 <= p2 else (p2, p1)
        if pair in seen:
            rematches += 1
        else:
            seen[pair] = 1
        c1 = col
        c2 = "B" if col == "W" else "W"
        for p, c in ((p1, c1), (p2, c2)):
            if last.get(p) == c:
                run[p] = run.get(p, 1) + 1
            else:
                run[p] = 1
            last[p] = c
            if run[p] >= 3:
                streak_bad += 1
        games += 1
    audit = "fail" if ((rematches > 0 and rem is False) or streak_bad > 0) else "pass"
    return {"task_id": wf, "status": "valid", "audit_status": audit, "color_streak_violations": streak_bad, "rematch_count": rematches, "total_games": games}


def v_ski(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-ski-vert-run-summary"
    req = ["samples", "lift_threshold_m"]
    err = _shape(wf, payload, req)
    if err:
        return err
    samples = payload["samples"]; thr = payload["lift_threshold_m"]
    if not _int_ok(thr, 1, 100):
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
        if not e_s or not s_s:
            return _bad(wf)
        if any(not ("0" <= ch <= "9") for ch in e_s) or any(not ("0" <= ch <= "9") for ch in s_s):
            return _bad(wf)
        e = int(e_s); sp = int(s_s)
        if e < 0 or e > 5000 or sp < 0 or sp > 200:
            return _bad(wf)
        pts.append((e, sp))
    net_vert = 0
    runs = 0
    in_run = False
    max_speed = pts[0][1]
    for i in range(1, len(pts)):
        prev_e = pts[i - 1][0]
        cur_e, cur_s = pts[i]
        if cur_s > max_speed:
            max_speed = cur_s
        diff = cur_e - prev_e
        if diff < -thr:
            net_vert += (-diff)
            if in_run is False:
                runs += 1
                in_run = True
        elif diff > thr:
            in_run = False
    return {"task_id": wf, "status": "valid", "max_speed_kmh": max_speed, "net_vertical_m": net_vert, "run_count": runs}


def v_paddle(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-paddle-kayak-tide-plan"
    req = ["route_nm", "paddle_speed_kn", "current_kn", "tide_windows", "launch_name"]
    err = _shape(wf, payload, req)
    if err:
        return err
    route = payload["route_nm"]; speed = payload["paddle_speed_kn"]; current = payload["current_kn"]
    windows = payload["tide_windows"]; name = payload["launch_name"]
    if not (_dec_ok(route) and _dec_ok(speed) and _dec_ok(current)):
        return _bad(wf)
    route_d = _d(route); speed_d = _d(speed); current_d = _d(current)
    if route_d <= 0 or route_d > 200 or speed_d <= 0 or speed_d > 20 or current_d < 0 or current_d > 10:
        return _bad(wf)
    if type(name) is not str or not name or len(name) > 60 or name != name.strip():
        return _bad(wf)
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in name):
        return _bad(wf)
    if type(windows) is not str or not windows or len(windows) > 200:
        return _bad(wf)
    wins: list[tuple[int, int, str, str]] = []
    for w in windows.split("|"):
        bits = w.split("-")
        if len(bits) != 2:
            return _bad(wf)
        a, b = bits
        sa = _hm(a); sb = _hm(b)
        if sa is None or sb is None or sb <= sa:
            return _bad(wf)
        wins.append((sa, sb, a, b))
    eff = speed_d + (current_d / Decimal(2))
    if eff <= 0:
        return _bad(wf)
    transit = _qi((route_d * Decimal(60)) / eff)
    chosen = "none"
    fit = False
    for sa, sb, a, b in wins:
        if sb - sa >= transit:
            chosen = a + "-" + b
            fit = True
            break
    return {"task_id": wf, "status": "valid", "launch_name": name, "transit_minutes": transit, "recommended_window": chosen, "window_fit": fit}


def v_hrv(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-sleep-hrv-recovery-z"
    req = ["hrv_values", "rhr_values", "today_hrv", "today_rhr"]
    err = _shape(wf, payload, req)
    if err:
        return err
    hrv = payload["hrv_values"]; rhr = payload["rhr_values"]; th = payload["today_hrv"]; tr = payload["today_rhr"]
    if not _int_ok(th, 1, 300) or not _int_ok(tr, 20, 140):
        return _bad(wf)

    def parse_list(s: Any, lo: int, hi: int) -> list[int] | None:
        if type(s) is not str or not s or len(s) > 400:
            return None
        bits = s.split("|")
        if len(bits) < 3 or len(bits) > 60:
            return None
        out: list[int] = []
        for p in bits:
            if not p or any(not ("0" <= ch <= "9") for ch in p):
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
    z_h = _qi(((Decimal(th) - mu_h) / var_h.sqrt()) * Decimal(100))
    z_r = _qi(((Decimal(tr) - mu_r) / var_r.sqrt()) * Decimal(100))
    score = z_h - z_r
    if score >= 100:
        flag = "green"
    elif score >= -100:
        flag = "yellow"
    else:
        flag = "red"
    return {"task_id": wf, "status": "valid", "hrv_z_x100": z_h, "rhr_z_x100": z_r, "recovery_flag": flag, "recovery_score_x100": score}

def v_protein(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-protein-per-kg-audit"
    req = ["athlete_kg", "meals_g", "target_g_per_kg"]
    err = _shape(wf, payload, req)
    if err:
        return err
    kg = payload["athlete_kg"]; meals = payload["meals_g"]; target = payload["target_g_per_kg"]
    if not _dec_ok(kg) or not _dec_ok(target):
        return _bad(wf)
    kg_d = _d(kg); target_d = _d(target)
    if kg_d <= Decimal("30") or kg_d > Decimal("250") or target_d <= Decimal("0.5") or target_d > Decimal("4.0"):
        return _bad(wf)
    if type(meals) is not str or not meals or len(meals) > 200:
        return _bad(wf)
    bits = meals.split("|")
    if len(bits) < 1 or len(bits) > 12:
        return _bad(wf)
    vals: list[int] = []
    for p in bits:
        if not p or any(not ("0" <= ch <= "9") for ch in p):
            return _bad(wf)
        v = int(p)
        if v < 0 or v > 300:
            return _bad(wf)
        vals.append(v)
    total = sum(vals)
    gkg = _qi((Decimal(total) * Decimal(100)) / kg_d)
    target_total = _qi(target_d * kg_d)
    deficit = target_total - total
    if deficit < 0:
        deficit = 0
    ge20 = 0
    ge30 = 0
    for v in vals:
        if v >= 20:
            ge20 += 1
        if v >= 30:
            ge30 += 1
    max_share = _qi((Decimal(max(vals)) * Decimal(10000)) / Decimal(total)) if total > 0 else 0
    return {"task_id": wf, "status": "valid", "total_g": total, "g_per_kg_x100": gkg, "target_total_g": target_total, "deficit_g": deficit, "meals_ge20": ge20, "meals_ge30": ge30, "max_meal_share_bp": max_share}


def v_hydration(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-hydration-electrolyte-cap"
    req = ["duration_hours", "items"]
    err = _shape(wf, payload, req)
    if err:
        return err
    dur = payload["duration_hours"]; items = payload["items"]
    if not _dec_ok(dur):
        return _bad(wf)
    dur_d = _d(dur)
    if dur_d <= 0 or dur_d > 24:
        return _bad(wf)
    if type(items) is not str or not items or len(items) > 400:
        return _bad(wf)
    bits = items.split("|")
    if len(bits) < 1 or len(bits) > 30:
        return _bad(wf)
    total_carb = 0
    total_na = 0
    seen: set[str] = set()
    for p in bits:
        kv = p.split(":")
        if len(kv) != 3:
            return _bad(wf)
        name, cg, sm = kv
        if not name or len(name) > 30 or not _name(name, "_-"):
            return _bad(wf)
        low = name.lower()
        if low in seen:
            return _bad(wf)
        seen.add(low)
        if not cg or not sm or any(not ("0" <= ch <= "9") for ch in cg) or any(not ("0" <= ch <= "9") for ch in sm):
            return _bad(wf)
        cg_v = int(cg); sm_v = int(sm)
        if cg_v < 0 or cg_v > 200 or sm_v < 0 or sm_v > 3000:
            return _bad(wf)
        total_carb += cg_v
        total_na += sm_v
    carb_hr = _qi(Decimal(total_carb) / dur_d)
    na_hr = _qi(Decimal(total_na) / dur_d)
    ratio = _qi((Decimal(total_na) * Decimal(100)) / Decimal(total_carb)) if total_carb > 0 else 0
    return {"task_id": wf, "status": "valid", "total_carb_g": total_carb, "total_sodium_mg": total_na, "carb_g_per_hr": carb_hr, "sodium_mg_per_hr": na_hr, "sodium_per_carb_x100": ratio, "carb_flag": ("ok" if carb_hr <= 90 else "high"), "sodium_flag": ("ok" if na_hr <= 1000 else "high")}


def v_referee(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-referee-assign-conflict"
    req = ["games", "refs", "conflicts"]
    err = _shape(wf, payload, req)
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
        if not gid or not div or not _name(gid) or not _name(div) or gid in seen_g:
            return _bad(wf)
        seen_g.add(gid)
        game_list.append((gid, div))
    ref_map: dict[str, set[str]] = {}
    for part in refs.split("|"):
        kv = part.split(":")
        if len(kv) != 2:
            return _bad(wf)
        rid, divs = kv
        if not rid or not divs or not _name(rid) or rid in ref_map:
            return _bad(wf)
        dset: set[str] = set()
        for d in divs.split(","):
            if not d or not _name(d) or d in dset:
                return _bad(wf)
            dset.add(d)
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
    used: set[str] = set()
    assigns: list[str] = []
    blocked = 0
    for gid, div in game_list:
        pick = None
        for rid in sorted(ref_map.keys()):
            if rid in used:
                continue
            if div not in ref_map[rid]:
                continue
            if (rid, gid) in conflict_set:
                continue
            pick = rid
            break
        if pick is None:
            blocked += 1
            assigns.append(gid + ":NONE")
        else:
            used.add(pick)
            assigns.append(gid + ":" + pick)
    return {"task_id": wf, "status": "valid", "assigned_count": len(game_list) - blocked, "blocked_count": blocked, "assignments": "|".join(assigns)}


def v_swim(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-swim-meet-hytek-score"
    req = ["point_table", "results"]
    err = _shape(wf, payload, req)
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
        rk, ps = kv
        if not rk or not ps or any(not ("0" <= ch <= "9") for ch in rk) or any(not ("0" <= ch <= "9") for ch in ps):
            return _bad(wf)
        r = int(rk); p = int(ps)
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
        if not ev or not team or not place_s or not _name(ev) or not _name(team, "_"):
            return _bad(wf)
        if any(not ("0" <= ch <= "9") for ch in place_s):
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
    return {"task_id": wf, "status": "valid", "event_count": len(event_places), "team_count": len(team_points), "top_team": ranking[0][0], "top_points": ranking[0][1], "total_points": sum(team_points.values()), "standings": "|".join([n + ":" + str(p) for n, p in ranking])}


def v_wave(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-marathon-wave-corral"
    req = ["corral_caps", "runners"]
    err = _shape(wf, payload, req)
    if err:
        return err
    caps = payload["corral_caps"]; runners = payload["runners"]
    if type(caps) is not str or type(runners) is not str or not caps or not runners or len(caps) > 200 or len(runners) > 800:
        return _bad(wf)
    cap_list: list[tuple[str, int]] = []
    seen: set[str] = set()
    for part in caps.split("|"):
        kv = part.split(":")
        if len(kv) != 2:
            return _bad(wf)
        name, n_s = kv
        if not name or not n_s or not _name(name, "_"):
            return _bad(wf)
        if any(not ("0" <= ch <= "9") for ch in n_s):
            return _bad(wf)
        n = int(n_s)
        if n < 1 or n > 500 or name in seen:
            return _bad(wf)
        seen.add(name)
        cap_list.append((name, n))
    run_list: list[tuple[str, int]] = []
    seen_r: set[str] = set()
    for part in runners.split("|"):
        kv = part.split(":")
        if len(kv) != 2:
            return _bad(wf)
        bib, qt = kv
        if not bib or not qt or not _name(bib, "_"):
            return _bad(wf)
        if any(not ("0" <= ch <= "9") for ch in qt):
            return _bad(wf)
        q = int(qt)
        if q < 60 or q > 1000 or bib in seen_r:
            return _bad(wf)
        seen_r.add(bib)
        run_list.append((bib, q))
    run_list.sort(key=lambda x: (x[1], x[0].lower(), x[0]))
    remaining = [n for _, n in cap_list]
    out: list[str] = []
    unplaced = 0
    for bib, _q in run_list:
        placed = False
        for i, (name, _) in enumerate(cap_list):
            if remaining[i] > 0:
                remaining[i] -= 1
                out.append(bib + ":" + name)
                placed = True
                break
        if not placed:
            unplaced += 1
            out.append(bib + ":UNPLACED")
    return {"task_id": wf, "status": "valid", "runner_count": len(run_list), "placed_count": len(run_list) - unplaced, "unplaced_count": unplaced, "assignments": "|".join(out)}

def v_stride(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-running-cadence-stride"
    req = ["samples"]
    err = _shape(wf, payload, req)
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
        if not _dec_ok(sp) or not ca or not gc or any(not ("0" <= ch <= "9") for ch in ca) or any(not ("0" <= ch <= "9") for ch in gc):
            return _bad(wf)
        sp_d = _d(sp); cad = int(ca); gct = int(gc)
        if sp_d <= 0 or sp_d > Decimal("10") or cad < 100 or cad > 260 or gct < 100 or gct > 500:
            return _bad(wf)
        rows.append((sp_d, cad, gct))
    if len(rows) < 1 or len(rows) > 100:
        return _bad(wf)
    strides: list[int] = []
    for sp_d, cad, _gct in rows:
        strides.append(_qi((sp_d * Decimal(6000)) / Decimal(cad)))
    avg_stride = _qi(Decimal(sum(strides)) / Decimal(len(strides)))
    avg_gct = _qi(Decimal(sum(g for _, _, g in rows)) / Decimal(len(rows)))
    return {"task_id": wf, "status": "valid", "sample_count": len(rows), "avg_stride_cm": avg_stride, "min_stride_cm": min(strides), "max_stride_cm": max(strides), "avg_gct_ms": avg_gct}


def v_kayak(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-kayak-pfds-trip-safety"
    req = ["paddlers", "boat_capacity_lb", "total_gear_lb"]
    err = _shape(wf, payload, req)
    if err:
        return err
    paddlers = payload["paddlers"]; cap = payload["boat_capacity_lb"]; gear = payload["total_gear_lb"]
    if not _int_ok(cap, 100, 2000) or not _int_ok(gear, 0, 1000):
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
        if not name or not wt_s or not pfd or not _name(name, "_"):
            return _bad(wf)
        low = name.lower()
        if low in seen:
            return _bad(wf)
        seen.add(low)
        if any(not ("0" <= ch <= "9") for ch in wt_s):
            return _bad(wf)
        w = int(wt_s)
        if w < 40 or w > 400 or pfd not in ("XS", "S", "M", "L", "XL"):
            return _bad(wf)
        rows.append((name, w, pfd))
    if len(rows) < 1 or len(rows) > 20:
        return _bad(wf)
    person = sum(w for _, w, _ in rows)
    total = person + gear
    util = _qi((Decimal(total) * Decimal(10000)) / Decimal(cap))
    over = total > cap
    ranges = {"XS": (40, 90), "S": (90, 120), "M": (120, 170), "L": (170, 220), "XL": (220, 400)}
    mismatch = 0
    for _, w, pfd in rows:
        lo, hi = ranges[pfd]
        if w < lo or w > hi:
            mismatch += 1
    plan = "ok" if (not over and mismatch == 0) else "review"
    return {"task_id": wf, "status": "valid", "paddler_count": len(rows), "total_person_lb": person, "total_load_lb": total, "utilization_bp": util, "over_capacity": over, "pfd_mismatch_count": mismatch, "plan_status": plan}


def v_pacing(payload: Any) -> dict[str, Any]:
    wf = "ops-fit-marathon-pacing-band"
    req = ["target_minutes", "segments"]
    err = _shape(wf, payload, req)
    if err:
        return err
    target = payload["target_minutes"]; segs = payload["segments"]
    if not _int_ok(target, 120, 600):
        return _bad(wf)
    if type(segs) is not str or not segs or len(segs) > 400:
        return _bad(wf)
    rows: list[tuple[Decimal, str]] = []
    for part in segs.split("|"):
        kv = part.split(":")
        if len(kv) != 2:
            return _bad(wf)
        km_s, grade = kv
        if not _dec_ok(km_s) or grade not in ("flat", "uphill", "downhill"):
            return _bad(wf)
        km = _d(km_s)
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
    base = (Decimal(target) * Decimal(60)) / weighted
    paces: list[str] = []
    cum = Decimal("0")
    for km, g in rows:
        cum += base * km * factor[g]
        paces.append(str(_qi(base * factor[g])))
    finish_sec = _qi(cum)
    avg_pace = _qi((Decimal(target) * Decimal(60)) / total_km)
    h = finish_sec // 3600
    m = (finish_sec % 3600) // 60
    s = finish_sec % 60
    return {"task_id": wf, "status": "valid", "segment_count": len(rows), "avg_pace_sec_per_km": avg_pace, "finish_clock": str(h) + ":" + f"{m:02d}" + ":" + f"{s:02d}", "finish_seconds": finish_sec, "segment_paces_sec": "|".join(paces)}


def v_rss(payload: Any) -> dict[str, Any]:
    wf = "ops-web-rss-opml-dead-feed-audit"
    req = ["feeds"]
    err = _shape(wf, payload, req)
    if err:
        return err
    feeds = payload["feeds"]
    if type(feeds) is not str or not feeds or len(feeds) > 800:
        return _bad(wf)
    rows_n = 0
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
        if not all(("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in "._-/" for ch in name):
            return _bad(wf)
        if not all(("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in "._-/:" for ch in url):
            return _bad(wf)
        if any(not ("0" <= ch <= "9") for ch in status_s):
            return _bad(wf)
        st = int(status_s)
        if st < 100 or st > 599:
            return _bad(wf)
        nlow = name.lower(); ulow = url.lower()
        if nlow in seen_name:
            return _bad(wf)
        seen_name.add(nlow)
        if ulow in seen_url:
            dup_url += 1
        else:
            seen_url.add(ulow)
        if st >= 400:
            dead += 1
        rows_n += 1
    if rows_n < 1 or rows_n > 50:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "feed_count": rows_n, "alive_count": rows_n - dead, "dead_count": dead, "duplicate_url_count": dup_url}


def v_arxiv(payload: Any) -> dict[str, Any]:
    wf = "ops-web-arxiv-metadata-oai-pmh"
    req = ["records"]
    err = _shape(wf, payload, req)
    if err:
        return err
    records = payload["records"]
    if type(records) is not str or not records or len(records) > 800:
        return _bad(wf)
    rows_n = 0
    seen: set[str] = set()
    bad_cat = 0
    total_authors = 0
    cats: set[str] = set()
    for part in records.split("|"):
        kv = part.split("~")
        if len(kv) != 3:
            return _bad(wf)
        aid, cat, ac = kv
        if not aid or not cat or not ac:
            return _bad(wf)
        if len(aid) < 5 or len(aid) > 20 or any(not (("0" <= ch <= "9") or ch == ".") for ch in aid):
            return _bad(wf)
        if aid in seen:
            return _bad(wf)
        seen.add(aid)
        if len(cat) > 20 or any(not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in ".-") for ch in cat):
            return _bad(wf)
        if any(not ("0" <= ch <= "9") for ch in ac):
            return _bad(wf)
        n = int(ac)
        if n < 1 or n > 50:
            return _bad(wf)
        if "." not in cat:
            bad_cat += 1
        cats.add(cat)
        total_authors += n
        rows_n += 1
    if rows_n < 1 or rows_n > 50:
        return _bad(wf)
    cat_list = sorted(cats, key=lambda x: (x.lower(), x))
    return {"task_id": wf, "status": "valid", "record_count": rows_n, "total_authors": total_authors, "unique_category_count": len(cat_list), "invalid_category_count": bad_cat, "categories": "|".join(cat_list)}

def v_pubmed(payload: Any) -> dict[str, Any]:
    wf = "ops-web-pubmed-pmid-mesh-extract"
    req = ["articles"]
    err = _shape(wf, payload, req)
    if err:
        return err
    articles = payload["articles"]
    if type(articles) is not str or not articles or len(articles) > 1000:
        return _bad(wf)
    rows_n = 0
    seen: set[str] = set()
    missing_doi = 0
    total_mesh = 0
    years: list[int] = []
    for part in articles.split("|"):
        kv = part.split("~")
        if len(kv) != 4:
            return _bad(wf)
        pmid, doi, mesh, year_s = kv
        if not pmid or not year_s:
            return _bad(wf)
        if any(not ("0" <= ch <= "9") for ch in pmid) or len(pmid) < 1 or len(pmid) > 10:
            return _bad(wf)
        if pmid in seen:
            return _bad(wf)
        seen.add(pmid)
        if doi == "NA":
            missing_doi += 1
        else:
            if len(doi) > 80 or any(not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in "./-_") for ch in doi):
                return _bad(wf)
        if mesh == "NA":
            mesh_n = 0
        else:
            mesh_list = mesh.split(",")
            if len(mesh_list) < 1 or len(mesh_list) > 20:
                return _bad(wf)
            seen_m: set[str] = set()
            for m in mesh_list:
                if not m or len(m) > 20 or any(not (("A" <= ch <= "Z") or ("0" <= ch <= "9")) for ch in m):
                    return _bad(wf)
                if m in seen_m:
                    return _bad(wf)
                seen_m.add(m)
            mesh_n = len(mesh_list)
        if any(not ("0" <= ch <= "9") for ch in year_s) or len(year_s) != 4:
            return _bad(wf)
        year = int(year_s)
        if year < 1900 or year > 2100:
            return _bad(wf)
        total_mesh += mesh_n
        years.append(year)
        rows_n += 1
    if rows_n < 1 or rows_n > 50:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "article_count": rows_n, "missing_doi_count": missing_doi, "total_mesh_terms": total_mesh, "min_year": min(years), "max_year": max(years)}


def v_clinical(payload: Any) -> dict[str, Any]:
    wf = "ops-web-clinicaltrials-status-csv"
    req = ["studies"]
    err = _shape(wf, payload, req)
    if err:
        return err
    studies = payload["studies"]
    if type(studies) is not str or not studies or len(studies) > 1000:
        return _bad(wf)
    rows_n = 0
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
        if not nct.startswith("NCT") or len(nct) != 11 or any(not ("0" <= ch <= "9") for ch in nct[3:]):
            return _bad(wf)
        if nct in seen:
            return _bad(wf)
        seen.add(nct)
        if phase not in ("Phase1", "Phase2", "Phase3", "Phase4", "NA"):
            return _bad(wf)
        if st not in ("Recruiting", "Active", "Completed", "Withdrawn", "Terminated", "Enrolling"):
            return _bad(wf)
        if any(not ("0" <= ch <= "9") for ch in en):
            return _bad(wf)
        enroll = int(en)
        if enroll < 0 or enroll > 1000000:
            return _bad(wf)
        total_enroll += enroll
        if st in active_statuses:
            active_count += 1
        by_phase[phase] = by_phase.get(phase, 0) + 1
        rows_n += 1
    if rows_n < 1 or rows_n > 50:
        return _bad(wf)
    return {"task_id": wf, "status": "valid", "study_count": rows_n, "active_count": active_count, "total_enrollment": total_enroll, "phase_summary": "|".join([k + ":" + str(by_phase[k]) for k in sorted(by_phase.keys())])}


def v_wayback(payload: Any) -> dict[str, Any]:
    wf = "ops-web-wayback-cdx-snapshot-pick"
    req = ["target_date", "snapshots"]
    err = _shape(wf, payload, req)
    if err:
        return err
    target = payload["target_date"]; snaps = payload["snapshots"]
    t = _date8(target) if type(target) is str else None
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
        dt = _date8(ds)
        if dt is None:
            return _bad(wf)
        if any(not ("0" <= ch <= "9") for ch in st_s) or len(st_s) != 3:
            return _bad(wf)
        st = int(st_s)
        if st < 100 or st > 599:
            return _bad(wf)
        if not path or len(path) > 120 or any(not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in "/._-") for ch in path):
            return _bad(wf)
        rows.append((ds, dt, st, path))
    if len(rows) < 1 or len(rows) > 50:
        return _bad(wf)
    candidates = [r for r in rows if r[2] == 200]
    if not candidates:
        return {"task_id": wf, "status": "valid", "snapshot_count": len(rows), "status_200_count": 0, "selected_date": "none", "selected_path": "none", "day_distance": -1}
    tord = _ord(t)
    best = None
    for ds, dt, _st, path in candidates:
        dist = abs(_ord(dt) - tord)
        key = (dist, ds, path)
        if best is None or key < best[0]:
            best = (key, ds, path, dist)
    assert best is not None
    return {"task_id": wf, "status": "valid", "snapshot_count": len(rows), "status_200_count": len(candidates), "selected_date": best[1], "selected_path": best[2], "day_distance": best[3]}


def v_redirect(payload: Any) -> dict[str, Any]:
    wf = "ops-web-http-redirect-chain-csv"
    req = ["traces"]
    err = _shape(wf, payload, req)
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
        if not start or len(start) > 120 or any(not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in "/._-") for ch in start):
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
            if any(not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in "/._-") for ch in path):
                return _bad(wf)
            if any(not ("0" <= ch <= "9") for ch in st_s) or len(st_s) != 3:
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


def v_serp(payload: Any) -> dict[str, Any]:
    wf = "ops-web-serp-competitor-domain"
    req = ["snapshots"]
    err = _shape(wf, payload, req)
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
        if any(not (("A" <= ch <= "Z") or ("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in " _-") for ch in kw):
            return _bad(wf)
        doms = doms_s.split(",")
        if len(doms) < 1 or len(doms) > 10:
            return _bad(wf)
        keyword_count += 1
        for i, dom in enumerate(doms, start=1):
            if not dom or len(dom) > 80:
                return _bad(wf)
            if any(not (("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in ".-") for ch in dom):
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
    share = _qi((Decimal(top_count) * Decimal(10000)) / Decimal(total_positions))
    return {"task_id": wf, "status": "valid", "keyword_count": keyword_count, "total_positions": total_positions, "unique_domain_count": len(domain_counts), "top_domain": top_domain, "top_domain_count": top_count, "top_domain_share_bp": share}


VERIFIERS = {
    "ops-fit-hockey-corsi-fenwick": v_hockey,
    "ops-fit-chess-swiss-pairing-qa": v_chess,
    "ops-fit-ski-vert-run-summary": v_ski,
    "ops-fit-paddle-kayak-tide-plan": v_paddle,
    "ops-fit-sleep-hrv-recovery-z": v_hrv,
    "ops-fit-protein-per-kg-audit": v_protein,
    "ops-fit-hydration-electrolyte-cap": v_hydration,
    "ops-fit-referee-assign-conflict": v_referee,
    "ops-fit-swim-meet-hytek-score": v_swim,
    "ops-fit-marathon-wave-corral": v_wave,
    "ops-fit-running-cadence-stride": v_stride,
    "ops-fit-kayak-pfds-trip-safety": v_kayak,
    "ops-fit-marathon-pacing-band": v_pacing,
    "ops-web-rss-opml-dead-feed-audit": v_rss,
    "ops-web-arxiv-metadata-oai-pmh": v_arxiv,
    "ops-web-pubmed-pmid-mesh-extract": v_pubmed,
    "ops-web-clinicaltrials-status-csv": v_clinical,
    "ops-web-wayback-cdx-snapshot-pick": v_wayback,
    "ops-web-http-redirect-chain-csv": v_redirect,
    "ops-web-serp-competitor-domain": v_serp,
}

def check_runtime(case_input: str, output_text: str) -> list[str]:
    try:
        obj = _jload(output_text.strip())
    except Exception:
        return ["FIX: output must be valid compact JSON."]
    try:
        wf_expected, fields_expected = _parse_input(case_input)
    except Exception:
        return ["FIX: could not parse the input case."]
    # Accept raw extraction JSON.
    if type(obj) is dict and set(obj.keys()) == {"workflow", "fields"}:
        if type(obj["workflow"]) is not str or obj["workflow"] not in WF_ORDER:
            return ["FIX: workflow must match the title row in SKILL.md."]
        if obj["workflow"] != wf_expected:
            return ["FIX: workflow must match the title row in SKILL.md."]
        return _compare_fields(fields_expected, obj["fields"])
    # Accept already-rendered output that matches the verified result for this input.
    if type(obj) is dict and "task_id" in obj and "status" in obj:
        expected = VERIFIERS[wf_expected](fields_expected)
        if _deep_eq(obj, expected):
            return []
        return ["FIX: output does not match the expected result. Copy every explicit '- key: value' bullet verbatim without splitting, truncating, or changing quotes. Compact one-line JSON only."]
    return ["FIX: output must be a JSON object with the required keys."]


def _render_expected(case_input: str) -> dict[str, Any]:
    wf, fields = _parse_input(case_input)
    return VERIFIERS[wf](fields)


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    runtime_errs = check_runtime(case_obj["input"], output_text)
    if runtime_errs:
        return runtime_errs
    try:
        obj = _jload(output_text.strip())
    except Exception:
        return ["FIX: output must be valid compact JSON."]
    expected = case_obj.get("expected")
    if type(expected) is not dict:
        return ["FIX: case expected value is missing or invalid."]
    if type(obj) is dict and "workflow" in obj and "fields" in obj:
        rendered = _render_expected(case_obj["input"])
        if not _deep_eq(rendered, expected):
            return ["FIX: expected case output does not match the verified result."]
        return []
    if not _deep_eq(obj, expected):
        return ["FIX: output does not match the expected result. Copy every explicit '- key: value' bullet verbatim without splitting, truncating, or changing quotes. Compact one-line JSON only."]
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
    if phase == "runtime":
        errs = check_runtime(case_obj["input"], out_text)
    else:
        errs = check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
