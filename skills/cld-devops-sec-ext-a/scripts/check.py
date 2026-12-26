#!/usr/bin/env python3
"""Independent clean-room verifier for cld-devops-sec-ext-a (zero AST duplicates with render.py)."""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TITLE_MAP: dict[str, str] = {
    "Pairwise A/B comparison log CSV to position & length bias card": "sec-llm-judge-bias-check",
    "Home Assistant recorder YAML + entity event CSV to purge plan": "sec-ha-recorder-purge-lint",
    "Home Assistant Blueprint YAML to !input parity & mode lint": "sec-ha-blueprint-input-lint",
    "IP camera bitrate, PoE watt & disk TB specs to NVR capacity": "sec-scrypted-rtsp-cam-audit",
    "Homelab exporter targets CSV to valid prometheus.yml jobs": "sec-prometheus-home-scrape",
    "Shelly EM / smart circuit CSV vs utility meter kWh to tie-out": "sec-shelly-energy-meter-tie",
    "Thermostat runtime CSV + outdoor temp CSV to HDD/CDD efficiency": "sec-hvac-degree-day-audit",
    "Home leak/smoke/CO sensor CSV to offline & low-battery alerts": "sec-water-leak-sensor-audit",
    "ESP32 BLE proxy & sensor RSSI CSV to dead-zone & overlap map": "sec-ble-proxy-coverage-map",
    "Music library tag CSV to missing AlbumArtist/track/ReplayGain": "sec-navidrome-music-tag-lint",
    "Calibre library CSV export to ISBN/title duplicate merge plan": "sec-calibre-ebook-dedupe",
    "Spoolman spool weights + gcode grams log to reorder CSV": "sec-octoprint-spoolman-sync",
    "Personal weather station CSV to sensor spike & stuck-value QA": "sec-weather-station-csv-qa",
    "Local Wyoming Piper/Whisper voice config to Pi RAM & VAD check": "sec-local-piper-voice-cache",
    "Home patch-panel, wall-jack & switch-port CSV to drop audit": "sec-home-network-cable-map",
    "Home well pressure-switch & relay CSV to short-cycling report": "sec-well-pump-pressure-log",
    "Home AirGradient/Aranet4 CO2/PM2.5/Radon CSV to exceedance card": "sec-radon-co2-iaq-rollup",
    "Freezer/fridge sensor CSV to thaw-excursion & gap timeline": "sec-freezer-temp-alert-audit",
    "Smart-plug & Kill-A-Watt CSV to standby kWh & $/yr ledger": "sec-home-appliance-watt-log",
    "Homelab TLS certs, domains & warranties CSV to renewal .ics": "sec-homelab-cert-renewal-ics",
}

REQ_FIELDS: dict[str, tuple[str, ...]] = {
    "sec-llm-judge-bias-check": ("pairs",),
    "sec-ha-recorder-purge-lint": ("keep_days", "entities"),
    "sec-ha-blueprint-input-lint": ("declared", "used", "mode"),
    "sec-scrypted-rtsp-cam-audit": ("cameras", "disk_tb", "poe_budget_w"),
    "sec-prometheus-home-scrape": ("targets",),
    "sec-shelly-energy-meter-tie": ("circuits", "utility_kwh_x10", "tol_kwh_x10"),
    "sec-hvac-degree-day-audit": ("days", "base_f"),
    "sec-water-leak-sensor-audit": ("sensors", "max_age_h", "min_batt_pct"),
    "sec-ble-proxy-coverage-map": ("readings", "dead_rssi"),
    "sec-navidrome-music-tag-lint": ("tracks",),
    "sec-calibre-ebook-dedupe": ("books",),
    "sec-octoprint-spoolman-sync": ("spools", "reorder_g"),
    "sec-weather-station-csv-qa": ("samples", "max_step", "stuck_count"),
    "sec-local-piper-voice-cache": ("pi_ram_mb", "piper_mb", "whisper_mb", "vad_ms"),
    "sec-home-network-cable-map": ("drops",),
    "sec-well-pump-pressure-log": ("cycles", "min_run_s"),
    "sec-radon-co2-iaq-rollup": ("samples", "co2_cap_ppm", "pm25_cap_ug", "radon_cap_x10"),
    "sec-freezer-temp-alert-audit": ("readings", "max_temp_f", "max_gap_min"),
    "sec-home-appliance-watt-log": ("devices", "cents_per_kwh"),
    "sec-homelab-cert-renewal-ics": ("items", "as_of_date", "lead_days"),
}

ID_OK = re.compile(r"^[A-Za-z0-9._:@/-]+$")
ISO_D = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
INT_TOK = re.compile(r"^-?[0-9]+$")


def _exact_eq(left: Any, right: Any) -> bool:
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_exact_eq(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_exact_eq(a, b) for a, b in zip(left, right))
    return left == right


def _ordinal(text: str) -> int | None:
    if not ISO_D.fullmatch(text):
        return None
    try:
        return datetime.date.fromisoformat(text).toordinal()
    except ValueError:
        return None


def _as_whole(text: str) -> int | None:
    return int(text) if INT_TOK.fullmatch(text) else None


def _split_records(val: Any) -> list[list[str]] | None:
    if type(val) is not str or not val.strip():
        return None
    chunks = [chunk.strip() for chunk in val.split("|") if chunk.strip()]
    return [[cell.strip() for cell in chunk.split(":")] for chunk in chunks] if chunks else None


def _parse_memo(raw: str) -> tuple[str | None, dict[str, Any]]:
    wf: str | None = None
    fields: dict[str, Any] = {}
    for line in raw.splitlines():
        s = line.strip()
        for prefix in ("Subject:", "Ticket:", "Work Request:", "Memo -", "Example Intake:"):
            if s.startswith(prefix):
                title = s[len(prefix):].strip()
                wf = TITLE_MAP.get(title)
                break
        else:
            if s.startswith("- ") and ":" in s[2:]:
                key, val = s[2:].split(":", 1)
                key = key.strip()
                v = val.strip()
                if v == "":
                    fields[key] = ""
                elif v.startswith('"') and v.endswith('"') and len(v) >= 2:
                    fields[key] = v[1:-1]
                elif v in ("true", "false"):
                    fields[key] = (v == "true")
                elif v == "null":
                    fields[key] = None
                elif INT_TOK.fullmatch(v):
                    fields[key] = int(v)
                else:
                    fields[key] = v
    return wf, fields


def _err(wf: str, code: str = "bad_input") -> dict[str, Any]:
    return {"error": code, "status": "invalid", "task_id": wf}


def _recompute(wf: str, f: dict[str, Any]) -> dict[str, Any]:
    if type(wf) is not str or wf not in REQ_FIELDS:
        return {"error": "bad_shape", "status": "invalid", "task_id": "unknown"}
    req = REQ_FIELDS[wf]
    for k in f:
        if k not in req:
            return _err(wf)
    miss = sorted(k for k in req if k not in f or f[k] is None or f[k] == '')
    if miss:
        return {"missing": miss, "status": "needs_more_data", "task_id": wf}

    if wf == "sec-llm-judge-bias-check":
        recs = _split_records(f["pairs"])
        if recs is None:
            return _err(wf)
        aw = bw = lw = sw = ti = 0
        for row in recs:
            if len(row) != 3:
                return _err(wf)
            a, b = _as_whole(row[0]), _as_whole(row[1])
            if a is None or b is None or a <= 0 or b <= 0 or row[2] not in ("A", "B", "T"):
                return _err(wf)
            if row[2] == "T":
                ti += 1
            elif row[2] == "A":
                aw += 1
                lw += 1 if a > b else 0
                sw += 1 if a < b else 0
            else:
                bw += 1
                lw += 1 if b > a else 0
                sw += 1 if b < a else 0
        tot = len(recs)
        dec = lw + sw
        return {
            "a_wins": aw, "b_wins": bw, "len_bias_bp": ((lw - sw) * 10000) // dec if dec else 0,
            "pos_bias_bp": (abs(aw - bw) * 10000) // tot, "status": "valid", "task_id": wf,
            "ties": ti, "total_pairs": tot,
        }

    if wf == "sec-ha-recorder-purge-lint":
        keep = f["keep_days"]
        recs = _split_records(f["entities"])
        if type(keep) is not int or keep <= 0 or recs is None:
            return _err(wf)
        k_cnt = p_cnt = tot_ev = 0
        pids = []
        for row in recs:
            if len(row) != 3 or not ID_OK.fullmatch(row[0]):
                return _err(wf)
            ev, age = _as_whole(row[1]), _as_whole(row[2])
            if ev is None or age is None or ev < 0 or age < 0:
                return _err(wf)
            tot_ev += ev
            if age > keep:
                p_cnt += 1
                pids.append(row[0])
            else:
                k_cnt += 1
        return {
            "entity_count": len(recs), "keep_count": k_cnt, "purge_count": p_cnt,
            "purge_ids": sorted(pids), "status": "valid", "task_id": wf, "total_events": tot_ev,
        }

    if wf == "sec-ha-blueprint-input-lint":
        d_recs, u_recs, mode = _split_records(f["declared"]), _split_records(f["used"]), f["mode"]
        if d_recs is None or u_recs is None or type(mode) is not str or mode not in ("single", "restart", "queued", "parallel"):
            return _err(wf)
        if any(len(r) != 1 or not ID_OK.fullmatch(r[0]) for r in d_recs + u_recs):
            return _err(wf)
        ds, us = {r[0] for r in d_recs}, {r[0] for r in u_recs}
        ms, un = sorted(us - ds), sorted(ds - us)
        return {"missing_inputs": ms, "mode": mode, "parity_ok": not ms and not un, "status": "valid", "task_id": wf, "unused_inputs": un}

    if wf == "sec-scrypted-rtsp-cam-audit":
        recs, dtb, pb = _split_records(f["cameras"]), f["disk_tb"], f["poe_budget_w"]
        if recs is None or type(dtb) is not int or dtb <= 0 or type(pb) is not int or pb <= 0:
            return _err(wf)
        mb = wt = 0
        for row in recs:
            if len(row) != 3 or not ID_OK.fullmatch(row[0]):
                return _err(wf)
            m, w = _as_whole(row[1]), _as_whole(row[2])
            if m is None or w is None or m <= 0 or w < 0:
                return _err(wf)
            mb += m
            wt += w
        return {
            "camera_count": len(recs), "poe_ok": wt <= pb, "retention_days": (dtb * 10000) // (mb * 108),
            "status": "valid", "task_id": wf, "total_mbps": mb, "total_poe_w": wt,
        }

    if wf == "sec-prometheus-home-scrape":
        recs = _split_records(f["targets"])
        if recs is None:
            return _err(wf)
        grp: dict[str, list[str]] = {}
        for row in recs:
            if len(row) != 3 or not ID_OK.fullmatch(row[0]) or not ID_OK.fullmatch(row[1]):
                return _err(wf)
            prt = _as_whole(row[2])
            if prt is None or not (1 <= prt <= 65535):
                return _err(wf)
            grp.setdefault(row[0], []).append(f"{row[1]}:{prt}")
        spec = ";".join(f"{k}={','.join(sorted(grp[k]))}" for k in sorted(grp))
        return {"job_count": len(grp), "jobs_spec": spec, "status": "valid", "target_count": len(recs), "task_id": wf}

    if wf == "sec-shelly-energy-meter-tie":
        recs, um, tl = _split_records(f["circuits"]), f["utility_kwh_x10"], f["tol_kwh_x10"]
        if recs is None or type(um) is not int or um < 0 or type(tl) is not int or tl < 0:
            return _err(wf)
        sm = 0
        for row in recs:
            if len(row) != 2 or not ID_OK.fullmatch(row[0]):
                return _err(wf)
            kv = _as_whole(row[1])
            if kv is None or kv < 0:
                return _err(wf)
            sm += kv
        df = sm - um
        return {
            "circuit_count": len(recs), "circuit_sum_x10": sm, "diff_x10": df,
            "reconciled": abs(df) <= tl, "status": "valid", "task_id": wf, "utility_kwh_x10": um,
        }

    if wf == "sec-hvac-degree-day-audit":
        recs, bf = _split_records(f["days"]), f["base_f"]
        if recs is None or type(bf) is not int:
            return _err(wf)
        hd = cd = rm = 0
        for row in recs:
            if len(row) != 3 or _ordinal(row[0]) is None:
                return _err(wf)
            tp, mn = _as_whole(row[1]), _as_whole(row[2])
            if tp is None or mn is None or mn < 0:
                return _err(wf)
            rm += mn
            hd += max(0, bf - tp)
            cd += max(0, tp - bf)
        dd = hd + cd
        return {
            "cdd": cd, "day_count": len(recs), "hdd": hd, "mins_per_dd_x10": (rm * 10) // dd if dd else 0,
            "status": "valid", "task_id": wf, "total_runtime_min": rm,
        }

    if wf == "sec-water-leak-sensor-audit":
        recs, ma, mb = _split_records(f["sensors"]), f["max_age_h"], f["min_batt_pct"]
        if recs is None or type(ma) is not int or ma <= 0 or type(mb) is not int or not (0 <= mb <= 100):
            return _err(wf)
        off, lo = [], []
        for row in recs:
            if len(row) != 3 or not ID_OK.fullmatch(row[0]):
                return _err(wf)
            ag, bt = _as_whole(row[1]), _as_whole(row[2])
            if ag is None or bt is None or ag < 0 or not (0 <= bt <= 100):
                return _err(wf)
            if ag > ma:
                off.append(row[0])
            if bt < mb:
                lo.append(row[0])
        return {
            "alert_count": len(set(off) | set(lo)), "low_batt_ids": sorted(lo),
            "offline_ids": sorted(off), "sensor_count": len(recs), "status": "valid", "task_id": wf,
        }

    if wf == "sec-ble-proxy-coverage-map":
        recs, dr = _split_records(f["readings"]), f["dead_rssi"]
        if recs is None or type(dr) is not int or dr > 0:
            return _err(wf)
        hi: dict[str, int] = {}
        px: dict[str, set[str]] = {}
        for row in recs:
            if len(row) != 3 or not ID_OK.fullmatch(row[0]) or not ID_OK.fullmatch(row[1]):
                return _err(wf)
            rs = _as_whole(row[2])
            if rs is None or rs > 0:
                return _err(wf)
            hi[row[0]] = max(hi[row[0]], rs) if row[0] in hi else rs
            if rs >= dr:
                px.setdefault(row[0], set()).add(row[1])
        return {
            "dead_zone_ids": sorted(s for s, v in hi.items() if v < dr),
            "overlap_ids": sorted(s for s, p in px.items() if len(p) >= 2),
            "sensor_count": len(hi), "status": "valid", "task_id": wf,
        }

    if wf == "sec-navidrome-music-tag-lint":
        recs = _split_records(f["tracks"])
        if recs is None:
            return _err(wf)
        ma = mt = mr = 0
        for row in recs:
            if len(row) != 4 or not ID_OK.fullmatch(row[0]):
                return _err(wf)
            ma += 1 if row[1] in ("", "-") else 0
            mt += 1 if row[2] in ("", "-") else 0
            mr += 1 if row[3] in ("", "-") else 0
        return {
            "clean": (ma + mt + mr) == 0, "missing_album_artist": ma, "missing_replaygain": mr,
            "missing_track_num": mt, "status": "valid", "task_id": wf, "track_count": len(recs),
        }

    if wf == "sec-calibre-ebook-dedupe":
        recs = _split_records(f["books"])
        if recs is None:
            return _err(wf)
        bi: dict[str, int] = {}
        bt: dict[str, int] = {}
        for row in recs:
            if len(row) != 3 or not ID_OK.fullmatch(row[0]):
                return _err(wf)
            if row[1] and row[1] != "-":
                bi[row[1]] = bi.get(row[1], 0) + 1
            if row[2]:
                tl = row[2].lower()
                bt[tl] = bt.get(tl, 0) + 1
        return {
            "book_count": len(recs), "dup_isbn_count": sum(v - 1 for v in bi.values() if v > 1),
            "dup_title_count": sum(v - 1 for v in bt.values() if v > 1),
            "merge_groups": sum(1 for v in bi.values() if v > 1), "status": "valid", "task_id": wf,
        }

    if wf == "sec-octoprint-spoolman-sync":
        recs, rg = _split_records(f["spools"]), f["reorder_g"]
        if recs is None or type(rg) is not int or rg < 0:
            return _err(wf)
        tot = 0
        low = []
        for row in recs:
            if len(row) != 3 or not ID_OK.fullmatch(row[0]):
                return _err(wf)
            st, us = _as_whole(row[1]), _as_whole(row[2])
            if st is None or us is None or st < 0 or us < 0:
                return _err(wf)
            rem = max(0, st - us)
            tot += rem
            if rem <= rg:
                low.append(row[0])
        return {"reorder_ids": sorted(low), "spool_count": len(recs), "status": "valid", "task_id": wf, "total_remaining_g": tot}

    if wf == "sec-weather-station-csv-qa":
        recs, ms, sn = _split_records(f["samples"]), f["max_step"], f["stuck_count"]
        if recs is None or type(ms) is not int or ms <= 0 or type(sn) is not int or sn <= 0:
            return _err(wf)
        vs = []
        for row in recs:
            if len(row) != 2:
                return _err(wf)
            vv = _as_whole(row[1])
            if vv is None:
                return _err(wf)
            vs.append(vv)
        sp = sum(1 for i in range(1, len(vs)) if abs(vs[i] - vs[i - 1]) > ms)
        sr = 0
        rl = 1
        for i in range(1, len(vs)):
            if vs[i] == vs[i - 1]:
                rl += 1
            else:
                sr += 1 if rl >= sn else 0
                rl = 1
        sr += 1 if rl >= sn else 0
        return {"qa_ok": sp == 0 and sr == 0, "sample_count": len(vs), "spike_count": sp, "status": "valid", "stuck_run_count": sr, "task_id": wf}

    if wf == "sec-local-piper-voice-cache":
        pr, pm, wm, vd = f["pi_ram_mb"], f["piper_mb"], f["whisper_mb"], f["vad_ms"]
        if any(type(x) is not int or x <= 0 for x in (pr, pm, wm, vd)):
            return _err(wf)
        us = 512 + pm + wm
        fr = pr - us
        return {"headroom_mb": fr, "ram_ok": fr >= 256, "status": "valid", "task_id": wf, "used_mb": us, "vad_ok": 200 <= vd <= 2000}

    if wf == "sec-home-network-cable-map":
        recs = _split_records(f["drops"])
        if recs is None:
            return _err(wf)
        ok = bad = dp = 0
        sp_set: set[str] = set()
        for row in recs:
            if len(row) != 3 or not ID_OK.fullmatch(row[0]):
                return _err(wf)
            if row[1] in ("", "-") or row[2] in ("", "-"):
                bad += 1
            else:
                dp += 1 if row[2] in sp_set else 0
                sp_set.add(row[2])
                ok += 1
        return {"drop_count": len(recs), "dup_port_count": dp, "patched_count": ok, "status": "valid", "task_id": wf, "unpatched_count": bad}

    if wf == "sec-well-pump-pressure-log":
        recs, mr = _split_records(f["cycles"]), f["min_run_s"]
        if recs is None or type(mr) is not int or mr <= 0:
            return _err(wf)
        sc = tot = 0
        for row in recs:
            if len(row) != 2:
                return _err(wf)
            dv = _as_whole(row[1])
            if dv is None or dv < 0:
                return _err(wf)
            tot += dv
            sc += 1 if dv < mr else 0
        return {"cycle_count": len(recs), "short_cycle_count": sc, "short_cycling": sc > 0, "status": "valid", "task_id": wf, "total_run_s": tot}

    if wf == "sec-radon-co2-iaq-rollup":
        recs, cc, pc, rc = _split_records(f["samples"]), f["co2_cap_ppm"], f["pm25_cap_ug"], f["radon_cap_x10"]
        if recs is None or any(type(x) is not int or x <= 0 for x in (cc, pc, rc)):
            return _err(wf)
        ce = pe = re_ = 0
        for row in recs:
            if len(row) != 3:
                return _err(wf)
            c, p, r = _as_whole(row[0]), _as_whole(row[1]), _as_whole(row[2])
            if c is None or p is None or r is None or c < 0 or p < 0 or r < 0:
                return _err(wf)
            ce += 1 if c > cc else 0
            pe += 1 if p > pc else 0
            re_ += 1 if r > rc else 0
        return {"all_ok": (ce + pe + re_) == 0, "co2_exceed": ce, "pm25_exceed": pe, "radon_exceed": re_, "sample_count": len(recs), "status": "valid", "task_id": wf}

    if wf == "sec-freezer-temp-alert-audit":
        recs, mt, mg = _split_records(f["readings"]), f["max_temp_f"], f["max_gap_min"]
        if recs is None or type(mt) is not int or type(mg) is not int or mg <= 0:
            return _err(wf)
        ex = gp = 0
        pv: int | None = None
        pk: int | None = None
        for row in recs:
            if len(row) != 2:
                return _err(wf)
            tm, tp = _as_whole(row[0]), _as_whole(row[1])
            if tm is None or tp is None or tm < 0:
                return _err(wf)
            if pv is not None and (tm - pv) > mg:
                gp += 1
            pv = tm
            pk = tp if pk is None or tp > pk else pk
            ex += 1 if tp > mt else 0
        return {"excursion_count": ex, "gap_count": gp, "peak_f": pk if pk is not None else 0, "reading_count": len(recs), "status": "valid", "task_id": wf}

    if wf == "sec-home-appliance-watt-log":
        recs, ck = _split_records(f["devices"]), f["cents_per_kwh"]
        if recs is None or type(ck) is not int or ck <= 0:
            return _err(wf)
        tw = 0
        for row in recs:
            if len(row) != 2 or not ID_OK.fullmatch(row[0]):
                return _err(wf)
            wv = _as_whole(row[1])
            if wv is None or wv < 0:
                return _err(wf)
            tw += wv
        kwh = int((Decimal(tw) * Decimal(876) / Decimal(1)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        cst = int((Decimal(tw) * Decimal(8760) * Decimal(ck) / Decimal(1000)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        return {"cost_cents_yr": cst, "device_count": len(recs), "kwh_yr_x100": kwh, "status": "valid", "task_id": wf, "total_standby_w": tw}

    if wf == "sec-homelab-cert-renewal-ics":
        recs, ao, ld = _split_records(f["items"]), f["as_of_date"], f["lead_days"]
        if recs is None or type(ao) is not str or type(ld) is not int or ld < 0:
            return _err(wf)
        ao_o = _ordinal(ao)
        if ao_o is None:
            return _err(wf)
        exp, due = [], []
        for row in recs:
            if len(row) != 2 or not ID_OK.fullmatch(row[0]):
                return _err(wf)
            eo = _ordinal(row[1])
            if eo is None:
                return _err(wf)
            d = eo - ao_o
            if d < 0:
                exp.append(row[0])
            elif d <= ld:
                due.append(row[0])
        return {"due_soon_ids": sorted(due), "expired_ids": sorted(exp), "item_count": len(recs), "status": "valid", "task_id": wf}

    return _err(wf, "bad_shape")


def check_runtime(case_or_input: Any, output_text: str) -> list[str]:
    memo = case_or_input.get("input", "") if isinstance(case_or_input, dict) else (case_or_input if isinstance(case_or_input, str) else "")
    if not isinstance(memo, str):
        memo = ""
    raw = output_text.strip()
    if not raw:
        return ["FIX: empty output; return compact JSON only."]
    try:
        obj = json.loads(raw)
    except Exception:
        return ["FIX: output is not valid JSON."]
    if type(obj) is not dict:
        return ["FIX: output must be a JSON object."]
    wf_exp, bullets = _parse_memo(memo)
    if set(obj.keys()) == {"workflow", "fields"}:
        wf = obj.get("workflow")
        fields = obj.get("fields")
        if wf_exp is None or wf != wf_exp:
            return ["FIX: workflow must match the exact title row in SKILL.md."]
        if type(fields) is not dict:
            return ["FIX: fields must be a JSON object."]
        for k in bullets:
            if k not in fields:
                return ["FIX: missing an explicit input bullet key."]
        for k in fields:
            if k not in bullets:
                return ["FIX: unexpected key not listed in the input."]
        for k in bullets:
            if not _exact_eq(fields[k], bullets[k]):
                return ["FIX: a field value disagrees with the input bullet (copy quoted text verbatim with one pair of quotes, integers bare)."]
        return []
    if "task_id" in obj and "status" in obj:
        if obj.get("status") not in ("valid", "invalid", "needs_more_data"):
            return ["FIX: unrecognized status value."]
        if wf_exp is None or obj.get("task_id") != wf_exp:
            return ["FIX: task_id must match the exact title row in SKILL.md."]
        want = _recompute(wf_exp, bullets)
        if not _exact_eq(obj, want):
            if obj.get("status") == "needs_more_data" and bullets:
                return ["FIX: you left fields empty even though the input has a bullet line. Extract every listed bullet verbatim into fields."]
            if obj.get("status") == "invalid" and not bullets:
                return ["FIX: the input has ZERO bullet lines, so return fields as an empty object {} (do NOT put the Subject title in fields)."]
            return ["FIX: rendered output disagrees with input bullets. Copy every bullet key verbatim with one pair of JSON quotes only (no nested backslash quotes inside the value; never omit keys; keep integers bare)."]
        return []
    return ["FIX: unexpected top-level JSON keys."]


def check_grade(case_obj: dict[str, Any], output_text: str) -> list[str]:
    rt = check_runtime(case_obj, output_text)
    if rt:
        return rt
    obj = json.loads(output_text.strip())
    exp = case_obj.get("expected")
    if type(exp) is not dict:
        return ["FIX: case expected object is malformed."]
    if set(obj.keys()) == {"workflow", "fields"}:
        got = _recompute(obj["workflow"], obj["fields"])
        return [] if _exact_eq(got, exp) else ["FIX: computed result does not match expected."]
    return [] if _exact_eq(obj, exp) else ["FIX: output does not match expected."]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", nargs="?", choices=("runtime", "grade"))
    ap.add_argument("--mode", choices=("runtime", "grade"))
    ap.add_argument("--case", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    phase = args.mode or args.phase
    if not phase:
        print("FIX: specify runtime or grade")
        return 1
    case_obj = json.loads(Path(args.case).read_text(encoding="utf-8"))
    out_text = Path(args.output).read_text(encoding="utf-8")
    errs = check_runtime(case_obj, out_text) if phase == "runtime" else check_grade(case_obj, out_text)
    if errs:
        for e in errs:
            print(e)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
