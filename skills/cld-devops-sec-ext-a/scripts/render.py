#!/usr/bin/env python3
"""Deterministic pure-Python renderer for cld-devops-sec-ext-a (20 workflows)."""
from __future__ import annotations

import datetime
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._:@/-]+$")
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
INT_RE = re.compile(r"^-?[0-9]+$")


def _is_int(v: Any) -> bool:
    return type(v) is int


def _is_pos_int(v: Any) -> bool:
    return type(v) is int and v > 0


def _is_nonneg_int(v: Any) -> bool:
    return type(v) is int and v >= 0


def _is_str(v: Any) -> bool:
    return type(v) is str and len(v.strip()) > 0


def _parse_num_int(s: str) -> int | None:
    s = s.strip()
    if INT_RE.fullmatch(s):
        return int(s)
    return None


def _parse_dec(s: str) -> Decimal | None:
    s = s.strip()
    if not s or not re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", s):
        return None
    try:
        return Decimal(s)
    except Exception:
        return None


def _parse_iso_day(s: str) -> int | None:
    s = s.strip()
    if not DATE_RE.fullmatch(s):
        return None
    try:
        return datetime.date.fromisoformat(s).toordinal()
    except ValueError:
        return None


def _rows(s: Any) -> list[list[str]] | None:
    if not _is_str(s):
        return None
    parts = [p.strip() for p in s.split("|") if p.strip() != ""]
    if not parts:
        return None
    return [[c.strip() for c in p.split(":")] for p in parts]


def _round2(d: Decimal) -> int:
    return int((d * Decimal(100)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _bad(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"task_id": wf, "status": "invalid", "error": code}


def _need(wf: str, missing: list[str]) -> dict[str, Any]:
    return {"task_id": wf, "status": "needs_more_data", "missing": sorted(missing)}


def _r_judge_bias(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("pairs"))
    if rows is None:
        return _bad(wf)
    a_wins = b_wins = longer_wins = shorter_wins = ties = 0
    for r in rows:
        if len(r) != 3:
            return _bad(wf)
        la, lb = _parse_num_int(r[0]), _parse_num_int(r[1])
        win = r[2]
        if la is None or lb is None or la <= 0 or lb <= 0 or win not in ("A", "B", "T"):
            return _bad(wf)
        if win == "T":
            ties += 1
        elif win == "A":
            a_wins += 1
            if la > lb:
                longer_wins += 1
            elif la < lb:
                shorter_wins += 1
        else:
            b_wins += 1
            if lb > la:
                longer_wins += 1
            elif lb < la:
                shorter_wins += 1
    total = len(rows)
    pos_bias_bp = (abs(a_wins - b_wins) * 10000) // total
    decisive = longer_wins + shorter_wins
    len_bias_bp = ((longer_wins - shorter_wins) * 10000) // decisive if decisive else 0
    return {
        "task_id": wf,
        "status": "valid",
        "total_pairs": total,
        "a_wins": a_wins,
        "b_wins": b_wins,
        "ties": ties,
        "pos_bias_bp": pos_bias_bp,
        "len_bias_bp": len_bias_bp,
    }


def _r_ha_recorder(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    keep = f.get("keep_days")
    rows = _rows(f.get("entities"))
    if not _is_pos_int(keep) or rows is None:
        return _bad(wf)
    kept = purged = total_events = 0
    purge_ids: list[str] = []
    for r in rows:
        if len(r) != 3:
            return _bad(wf)
        eid, evs, age = r[0], _parse_num_int(r[1]), _parse_num_int(r[2])
        if not SAFE_ID_RE.fullmatch(eid) or evs is None or age is None or evs < 0 or age < 0:
            return _bad(wf)
        total_events += evs
        if age > keep:
            purged += 1
            purge_ids.append(eid)
        else:
            kept += 1
    return {
        "task_id": wf,
        "status": "valid",
        "entity_count": len(rows),
        "keep_count": kept,
        "purge_count": purged,
        "purge_ids": sorted(purge_ids),
        "total_events": total_events,
    }


def _r_ha_blueprint(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    declared = _rows(f.get("declared"))
    used = _rows(f.get("used"))
    mode = f.get("mode")
    if declared is None or used is None or not _is_str(mode):
        return _bad(wf)
    if mode not in ("single", "restart", "queued", "parallel"):
        return _bad(wf)
    dset = set()
    for r in declared:
        if len(r) != 1 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        dset.add(r[0])
    uset = set()
    for r in used:
        if len(r) != 1 or not SAFE_ID_RE.fullmatch(r[0]):
            return _bad(wf)
        uset.add(r[0])
    missing = sorted(uset - dset)
    unused = sorted(dset - uset)
    return {
        "task_id": wf,
        "status": "valid",
        "mode": mode,
        "missing_inputs": missing,
        "unused_inputs": unused,
        "parity_ok": len(missing) == 0 and len(unused) == 0,
    }


def _r_nvr_capacity(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("cameras"))
    disk_tb = f.get("disk_tb")
    poe_budget = f.get("poe_budget_w")
    if rows is None or not _is_pos_int(disk_tb) or not _is_pos_int(poe_budget):
        return _bad(wf)
    total_mbps = total_w = 0
    for r in rows:
        if len(r) != 3:
            return _bad(wf)
        cid, mbps, watts = r[0], _parse_num_int(r[1]), _parse_num_int(r[2])
        if not SAFE_ID_RE.fullmatch(cid) or mbps is None or watts is None or mbps <= 0 or watts < 0:
            return _bad(wf)
        total_mbps += mbps
        total_w += watts
    # 1 Mbps = 0.0108 TB/day -> use exact integer GB/day: mbps * 10800 / 1000 = mbps * 108 / 10 (wait: 1 Mbps = 86400s / 8 = 10800 MB/day = 10.8 GB/day decimal)
    daily_gb_x10 = total_mbps * 108
    days = (disk_tb * 10000) // daily_gb_x10 if daily_gb_x10 else 0
    return {
        "task_id": wf,
        "status": "valid",
        "camera_count": len(rows),
        "total_mbps": total_mbps,
        "total_poe_w": total_w,
        "poe_ok": total_w <= poe_budget,
        "retention_days": days,
    }


def _r_prom_scrape(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("targets"))
    if rows is None:
        return _bad(wf)
    jobs: dict[str, list[str]] = {}
    for r in rows:
        if len(r) != 3:
            return _bad(wf)
        job, host, port = r[0], r[1], _parse_num_int(r[2])
        if not SAFE_ID_RE.fullmatch(job) or not SAFE_ID_RE.fullmatch(host) or port is None or port < 1 or port > 65535:
            return _bad(wf)
        jobs.setdefault(job, []).append(f"{host}:{port}")
    rendered = ";".join(f"{j}={','.join(sorted(jobs[j]))}" for j in sorted(jobs))
    return {
        "task_id": wf,
        "status": "valid",
        "job_count": len(jobs),
        "target_count": len(rows),
        "jobs_spec": rendered,
    }


def _r_shelly_tie(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("circuits"))
    meter_x10 = f.get("utility_kwh_x10")
    tol_x10 = f.get("tol_kwh_x10")
    if rows is None or not _is_nonneg_int(meter_x10) or not _is_nonneg_int(tol_x10):
        return _bad(wf)
    sum_x10 = 0
    for r in rows:
        if len(r) != 2:
            return _bad(wf)
        cid, kwh = r[0], _parse_num_int(r[1])
        if not SAFE_ID_RE.fullmatch(cid) or kwh is None or kwh < 0:
            return _bad(wf)
        sum_x10 += kwh
    diff = sum_x10 - meter_x10
    return {
        "task_id": wf,
        "status": "valid",
        "circuit_count": len(rows),
        "circuit_sum_x10": sum_x10,
        "utility_kwh_x10": meter_x10,
        "diff_x10": diff,
        "reconciled": abs(diff) <= tol_x10,
    }


def _r_hvac_dd(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("days"))
    base_f = f.get("base_f")
    if rows is None or not _is_int(base_f):
        return _bad(wf)
    hdd = cdd = total_mins = 0
    for r in rows:
        if len(r) != 3:
            return _bad(wf)
        d_ord, temp_f, mins = _parse_iso_day(r[0]), _parse_num_int(r[1]), _parse_num_int(r[2])
        if d_ord is None or temp_f is None or mins is None or mins < 0:
            return _bad(wf)
        total_mins += mins
        if temp_f < base_f:
            hdd += base_f - temp_f
        elif temp_f > base_f:
            cdd += temp_f - base_f
    dd_total = hdd + cdd
    mins_per_dd_x10 = (total_mins * 10) // dd_total if dd_total else 0
    return {
        "task_id": wf,
        "status": "valid",
        "day_count": len(rows),
        "hdd": hdd,
        "cdd": cdd,
        "total_runtime_min": total_mins,
        "mins_per_dd_x10": mins_per_dd_x10,
    }


def _r_leak_sensor(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("sensors"))
    max_age_h = f.get("max_age_h")
    min_batt = f.get("min_batt_pct")
    if rows is None or not _is_pos_int(max_age_h) or not _is_nonneg_int(min_batt) or min_batt > 100:
        return _bad(wf)
    offline: list[str] = []
    low_batt: list[str] = []
    for r in rows:
        if len(r) != 3:
            return _bad(wf)
        sid, age_h, batt = r[0], _parse_num_int(r[1]), _parse_num_int(r[2])
        if not SAFE_ID_RE.fullmatch(sid) or age_h is None or batt is None or age_h < 0 or batt < 0 or batt > 100:
            return _bad(wf)
        if age_h > max_age_h:
            offline.append(sid)
        if batt < min_batt:
            low_batt.append(sid)
    return {
        "task_id": wf,
        "status": "valid",
        "sensor_count": len(rows),
        "offline_ids": sorted(offline),
        "low_batt_ids": sorted(low_batt),
        "alert_count": len(set(offline) | set(low_batt)),
    }


def _r_ble_proxy(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("readings"))
    dead_rssi = f.get("dead_rssi")
    if rows is None or not _is_int(dead_rssi) or dead_rssi > 0:
        return _bad(wf)
    best: dict[str, int] = {}
    proxies_seen: dict[str, set[str]] = {}
    for r in rows:
        if len(r) != 3:
            return _bad(wf)
        sensor, proxy, rssi = r[0], r[1], _parse_num_int(r[2])
        if not SAFE_ID_RE.fullmatch(sensor) or not SAFE_ID_RE.fullmatch(proxy) or rssi is None or rssi > 0:
            return _bad(wf)
        if sensor not in best or rssi > best[sensor]:
            best[sensor] = rssi
        if rssi >= dead_rssi:
            proxies_seen.setdefault(sensor, set()).add(proxy)
    dead_zones = sorted(s for s, val in best.items() if val < dead_rssi)
    overlaps = sorted(s for s, ps in proxies_seen.items() if len(ps) >= 2)
    return {
        "task_id": wf,
        "status": "valid",
        "sensor_count": len(best),
        "dead_zone_ids": dead_zones,
        "overlap_ids": overlaps,
    }


def _r_music_tags(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("tracks"))
    if rows is None:
        return _bad(wf)
    miss_aa = miss_tn = miss_rg = 0
    for r in rows:
        if len(r) != 4:
            return _bad(wf)
        tid, aa, tn, rg = r[0], r[1], r[2], r[3]
        if not SAFE_ID_RE.fullmatch(tid):
            return _bad(wf)
        if aa == "" or aa == "-":
            miss_aa += 1
        if tn == "" or tn == "-":
            miss_tn += 1
        if rg == "" or rg == "-":
            miss_rg += 1
    return {
        "task_id": wf,
        "status": "valid",
        "track_count": len(rows),
        "missing_album_artist": miss_aa,
        "missing_track_num": miss_tn,
        "missing_replaygain": miss_rg,
        "clean": miss_aa == 0 and miss_tn == 0 and miss_rg == 0,
    }


def _r_calibre_dedupe(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("books"))
    if rows is None:
        return _bad(wf)
    by_isbn: dict[str, list[str]] = {}
    by_title: dict[str, list[str]] = {}
    for r in rows:
        if len(r) != 3:
            return _bad(wf)
        bid, isbn, title = r[0], r[1], r[2].lower()
        if not SAFE_ID_RE.fullmatch(bid):
            return _bad(wf)
        if isbn and isbn != "-":
            by_isbn.setdefault(isbn, []).append(bid)
        if title:
            by_title.setdefault(title, []).append(bid)
    dup_isbn = sum(len(v) - 1 for v in by_isbn.values() if len(v) > 1)
    dup_title = sum(len(v) - 1 for v in by_title.values() if len(v) > 1)
    merge_groups = sum(1 for v in by_isbn.values() if len(v) > 1)
    return {
        "task_id": wf,
        "status": "valid",
        "book_count": len(rows),
        "dup_isbn_count": dup_isbn,
        "dup_title_count": dup_title,
        "merge_groups": merge_groups,
    }


def _r_spoolman(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("spools"))
    reorder_g = f.get("reorder_g")
    if rows is None or not _is_nonneg_int(reorder_g):
        return _bad(wf)
    reorder_ids: list[str] = []
    total_rem = 0
    for r in rows:
        if len(r) != 3:
            return _bad(wf)
        sid, start_g, used_g = r[0], _parse_num_int(r[1]), _parse_num_int(r[2])
        if not SAFE_ID_RE.fullmatch(sid) or start_g is None or used_g is None or start_g < 0 or used_g < 0:
            return _bad(wf)
        rem = start_g - used_g
        if rem < 0:
            rem = 0
        total_rem += rem
        if rem <= reorder_g:
            reorder_ids.append(sid)
    return {
        "task_id": wf,
        "status": "valid",
        "spool_count": len(rows),
        "total_remaining_g": total_rem,
        "reorder_ids": sorted(reorder_ids),
    }


def _r_weather_qa(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("samples"))
    max_step = f.get("max_step")
    stuck_n = f.get("stuck_count")
    if rows is None or not _is_pos_int(max_step) or not _is_pos_int(stuck_n):
        return _bad(wf)
    vals: list[int] = []
    for r in rows:
        if len(r) != 2:
            return _bad(wf)
        v = _parse_num_int(r[1])
        if v is None:
            return _bad(wf)
        vals.append(v)
    spikes = 0
    for i in range(1, len(vals)):
        if abs(vals[i] - vals[i - 1]) > max_step:
            spikes += 1
    stuck_runs = 0
    run_len = 1
    for i in range(1, len(vals)):
        if vals[i] == vals[i - 1]:
            run_len += 1
        else:
            if run_len >= stuck_n:
                stuck_runs += 1
            run_len = 1
    if run_len >= stuck_n:
        stuck_runs += 1
    return {
        "task_id": wf,
        "status": "valid",
        "sample_count": len(vals),
        "spike_count": spikes,
        "stuck_run_count": stuck_runs,
        "qa_ok": spikes == 0 and stuck_runs == 0,
    }


def _r_piper_voice(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    pi_ram_mb = f.get("pi_ram_mb")
    piper_mb = f.get("piper_mb")
    whisper_mb = f.get("whisper_mb")
    vad_ms = f.get("vad_ms")
    if not all(_is_pos_int(x) for x in (pi_ram_mb, piper_mb, whisper_mb, vad_ms)):
        return _bad(wf)
    os_reserve_mb = 512
    used = os_reserve_mb + piper_mb + whisper_mb
    free = pi_ram_mb - used
    vad_ok = 200 <= vad_ms <= 2000
    return {
        "task_id": wf,
        "status": "valid",
        "used_mb": used,
        "headroom_mb": free,
        "ram_ok": free >= 256,
        "vad_ok": vad_ok,
    }


def _r_cable_map(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("drops"))
    if rows is None:
        return _bad(wf)
    ok = broken = 0
    seen_ports: set[str] = set()
    dup_ports = 0
    for r in rows:
        if len(r) != 3:
            return _bad(wf)
        panel, jack, port = r[0], r[1], r[2]
        if not SAFE_ID_RE.fullmatch(panel):
            return _bad(wf)
        if port == "" or port == "-" or jack == "" or jack == "-":
            broken += 1
        else:
            if port in seen_ports:
                dup_ports += 1
            seen_ports.add(port)
            ok += 1
    return {
        "task_id": wf,
        "status": "valid",
        "drop_count": len(rows),
        "patched_count": ok,
        "unpatched_count": broken,
        "dup_port_count": dup_ports,
    }


def _r_well_pump(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("cycles"))
    min_run_s = f.get("min_run_s")
    if rows is None or not _is_pos_int(min_run_s):
        return _bad(wf)
    short_c = 0
    total_s = 0
    for r in rows:
        if len(r) != 2:
            return _bad(wf)
        dur = _parse_num_int(r[1])
        if dur is None or dur < 0:
            return _bad(wf)
        total_s += dur
        if dur < min_run_s:
            short_c += 1
    return {
        "task_id": wf,
        "status": "valid",
        "cycle_count": len(rows),
        "short_cycle_count": short_c,
        "total_run_s": total_s,
        "short_cycling": short_c > 0,
    }


def _r_iaq_rollup(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("samples"))
    co2_cap = f.get("co2_cap_ppm")
    pm_cap = f.get("pm25_cap_ug")
    radon_cap = f.get("radon_cap_x10")
    if rows is None or not _is_pos_int(co2_cap) or not _is_pos_int(pm_cap) or not _is_pos_int(radon_cap):
        return _bad(wf)
    co2_ex = pm_ex = radon_ex = 0
    for r in rows:
        if len(r) != 3:
            return _bad(wf)
        co2, pm, rad = _parse_num_int(r[0]), _parse_num_int(r[1]), _parse_num_int(r[2])
        if co2 is None or pm is None or rad is None or co2 < 0 or pm < 0 or rad < 0:
            return _bad(wf)
        if co2 > co2_cap:
            co2_ex += 1
        if pm > pm_cap:
            pm_ex += 1
        if rad > radon_cap:
            radon_ex += 1
    return {
        "task_id": wf,
        "status": "valid",
        "sample_count": len(rows),
        "co2_exceed": co2_ex,
        "pm25_exceed": pm_ex,
        "radon_exceed": radon_ex,
        "all_ok": (co2_ex + pm_ex + radon_ex) == 0,
    }


def _r_freezer_audit(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("readings"))
    max_temp_f = f.get("max_temp_f")
    max_gap_min = f.get("max_gap_min")
    if rows is None or not _is_int(max_temp_f) or not _is_pos_int(max_gap_min):
        return _bad(wf)
    excursions = gaps = 0
    prev_t: int | None = None
    peak_f: int | None = None
    for r in rows:
        if len(r) != 2:
            return _bad(wf)
        t_min, temp = _parse_num_int(r[0]), _parse_num_int(r[1])
        if t_min is None or temp is None or t_min < 0:
            return _bad(wf)
        if prev_t is not None and (t_min - prev_t) > max_gap_min:
            gaps += 1
        prev_t = t_min
        if peak_f is None or temp > peak_f:
            peak_f = temp
        if temp > max_temp_f:
            excursions += 1
    return {
        "task_id": wf,
        "status": "valid",
        "reading_count": len(rows),
        "excursion_count": excursions,
        "gap_count": gaps,
        "peak_f": peak_f if peak_f is not None else 0,
    }


def _r_appliance_watt(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("devices"))
    cents_per_kwh = f.get("cents_per_kwh")
    if rows is None or not _is_pos_int(cents_per_kwh):
        return _bad(wf)
    total_w = 0
    for r in rows:
        if len(r) != 2:
            return _bad(wf)
        did, watts = r[0], _parse_num_int(r[1])
        if not SAFE_ID_RE.fullmatch(did) or watts is None or watts < 0:
            return _bad(wf)
        total_w += watts
    # kWh/yr = total_w * 8760 / 1000
    kwh_yr = _round2(Decimal(total_w) * Decimal(8760) / Decimal(1000))
    cost_cents_yr = _round2(Decimal(total_w) * Decimal(8760) * Decimal(cents_per_kwh) / Decimal(100000))
    return {
        "task_id": wf,
        "status": "valid",
        "device_count": len(rows),
        "total_standby_w": total_w,
        "kwh_yr_x100": kwh_yr,
        "cost_cents_yr": cost_cents_yr,
    }


def _r_cert_renewal(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    rows = _rows(f.get("items"))
    as_of = f.get("as_of_date")
    lead_days = f.get("lead_days")
    if rows is None or not _is_str(as_of) or not _is_nonneg_int(lead_days):
        return _bad(wf)
    as_of_ord = _parse_iso_day(as_of)
    if as_of_ord is None:
        return _bad(wf)
    due_ids: list[str] = []
    expired_ids: list[str] = []
    for r in rows:
        if len(r) != 2:
            return _bad(wf)
        name, exp = r[0], r[1]
        exp_ord = _parse_iso_day(exp)
        if not SAFE_ID_RE.fullmatch(name) or exp_ord is None:
            return _bad(wf)
        delta = exp_ord - as_of_ord
        if delta < 0:
            expired_ids.append(name)
        elif delta <= lead_days:
            due_ids.append(name)
    return {
        "task_id": wf,
        "status": "valid",
        "item_count": len(rows),
        "expired_ids": sorted(expired_ids),
        "due_soon_ids": sorted(due_ids),
    }


REQUIRED: dict[str, list[str]] = {
    "sec-llm-judge-bias-check": ["pairs"],
    "sec-ha-recorder-purge-lint": ["keep_days", "entities"],
    "sec-ha-blueprint-input-lint": ["declared", "used", "mode"],
    "sec-scrypted-rtsp-cam-audit": ["cameras", "disk_tb", "poe_budget_w"],
    "sec-prometheus-home-scrape": ["targets"],
    "sec-shelly-energy-meter-tie": ["circuits", "utility_kwh_x10", "tol_kwh_x10"],
    "sec-hvac-degree-day-audit": ["days", "base_f"],
    "sec-water-leak-sensor-audit": ["sensors", "max_age_h", "min_batt_pct"],
    "sec-ble-proxy-coverage-map": ["readings", "dead_rssi"],
    "sec-navidrome-music-tag-lint": ["tracks"],
    "sec-calibre-ebook-dedupe": ["books"],
    "sec-octoprint-spoolman-sync": ["spools", "reorder_g"],
    "sec-weather-station-csv-qa": ["samples", "max_step", "stuck_count"],
    "sec-local-piper-voice-cache": ["pi_ram_mb", "piper_mb", "whisper_mb", "vad_ms"],
    "sec-home-network-cable-map": ["drops"],
    "sec-well-pump-pressure-log": ["cycles", "min_run_s"],
    "sec-radon-co2-iaq-rollup": ["samples", "co2_cap_ppm", "pm25_cap_ug", "radon_cap_x10"],
    "sec-freezer-temp-alert-audit": ["readings", "max_temp_f", "max_gap_min"],
    "sec-home-appliance-watt-log": ["devices", "cents_per_kwh"],
    "sec-homelab-cert-renewal-ics": ["items", "as_of_date", "lead_days"],
}

HANDLERS = {
    "sec-llm-judge-bias-check": _r_judge_bias,
    "sec-ha-recorder-purge-lint": _r_ha_recorder,
    "sec-ha-blueprint-input-lint": _r_ha_blueprint,
    "sec-scrypted-rtsp-cam-audit": _r_nvr_capacity,
    "sec-prometheus-home-scrape": _r_prom_scrape,
    "sec-shelly-energy-meter-tie": _r_shelly_tie,
    "sec-hvac-degree-day-audit": _r_hvac_dd,
    "sec-water-leak-sensor-audit": _r_leak_sensor,
    "sec-ble-proxy-coverage-map": _r_ble_proxy,
    "sec-navidrome-music-tag-lint": _r_music_tags,
    "sec-calibre-ebook-dedupe": _r_calibre_dedupe,
    "sec-octoprint-spoolman-sync": _r_spoolman,
    "sec-weather-station-csv-qa": _r_weather_qa,
    "sec-local-piper-voice-cache": _r_piper_voice,
    "sec-home-network-cable-map": _r_cable_map,
    "sec-well-pump-pressure-log": _r_well_pump,
    "sec-radon-co2-iaq-rollup": _r_iaq_rollup,
    "sec-freezer-temp-alert-audit": _r_freezer_audit,
    "sec-home-appliance-watt-log": _r_appliance_watt,
    "sec-homelab-cert-renewal-ics": _r_cert_renewal,
}


def render_payload(payload: Any) -> dict[str, Any]:
    if type(payload) is not dict:
        return {"task_id": "unknown", "status": "invalid", "error": "bad_shape"}
    wf = payload.get("workflow")
    fields = payload.get("fields")
    if type(wf) is not str or wf not in HANDLERS:
        return {"task_id": wf if type(wf) is str else "unknown", "status": "invalid", "error": "bad_shape"}
    if type(fields) is not dict:
        return _bad(wf, "bad_shape")
    allowed = set(REQUIRED[wf])
    for k in fields:
        if type(k) is not str or k not in allowed:
            return _bad(wf, "bad_input")
    missing = [k for k in REQUIRED[wf] if k not in fields or fields[k] is None or fields[k] == '']
    if missing:
        return _need(wf, missing)
    return HANDLERS[wf](wf, fields)


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) >= 2 and args[0] == "--input":
        raw = open(args[1], "r", encoding="utf-8").read()
    else:
        raw = sys.stdin.read()
    if not raw.strip():
        print("FIX: empty input")
        return 1
    try:
        obj = json.loads(raw)
    except Exception:
        print("FIX: malformed JSON")
        return 1
    if type(obj) is not dict or not obj:
        print("FIX: input must be a non-empty JSON object")
        return 1
    out = render_payload(obj)
    print(json.dumps(out, separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
