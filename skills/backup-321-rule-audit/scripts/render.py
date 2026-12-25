#!/usr/bin/env python3
"""Deterministic renderer for backup-321-rule-audit."""
from __future__ import annotations
from datetime import date
import json
import re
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
    if den == 0:
        raise ZeroDivisionError("division by zero")
    if den < 0:
        num, den = -num, -den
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
  "backup-321-rule-audit": "backup-321-rule-audit",
  "home-assistant-yaml": "home-assistant-yaml",
  "home-maint-ics-pack": "home-maint-ics-pack",
  "homelab-ip-vlan-map": "homelab-ip-vlan-map",
  "local-llm-flags-lint": "local-llm-flags-lint",
  "mqtt-topic-schema": "mqtt-topic-schema",
  "nas-raid-usable-capacity": "nas-raid-usable-capacity",
  "rclone-backup-manifest": "rclone-backup-manifest",
  "sec-adguard-home-yaml-lint": "sec-adguard-home-yaml-lint",
  "sec-aprs-igate-filter-lint": "sec-aprs-igate-filter-lint",
  "sec-arr-hardlink-path-audit": "sec-arr-hardlink-path-audit",
  "sec-caddy-homelab-lan-tls": "sec-caddy-homelab-lan-tls",
  "sec-cloudflared-homelab-acl": "sec-cloudflared-homelab-acl",
  "sec-ddns-ddclient-conf-lint": "sec-ddns-ddclient-conf-lint",
  "sec-dhcp-static-lease-sync": "sec-dhcp-static-lease-sync",
  "sec-dnsmasq-conf-lint": "sec-dnsmasq-conf-lint",
  "sec-esphome-deep-sleep-calc": "sec-esphome-deep-sleep-calc",
  "sec-esphome-yaml-pin-lint": "sec-esphome-yaml-pin-lint",
  "sec-ev-home-charger-amps": "sec-ev-home-charger-amps",
  "sec-frigate-nvr-config-lint": "sec-frigate-nvr-config-lint"
}
REQ_FIELDS = {
  "backup-321-rule-audit": [
    "copies_n",
    "media_n",
    "offs_n",
    "age_hr"
  ],
  "home-assistant-yaml": [
    "alias",
    "trigger",
    "action",
    "mode"
  ],
  "home-maint-ics-pack": [
    "start_date",
    "tasks"
  ],
  "homelab-ip-vlan-map": [
    "devs_n",
    "uniq_ok",
    "dup_ip",
    "bad_vl"
  ],
  "local-llm-flags-lint": [
    "vram_mb",
    "wt_mb",
    "kv_mb",
    "ctx_k"
  ],
  "mqtt-topic-schema": [
    "sensors"
  ],
  "nas-raid-usable-capacity": [
    "drv_n",
    "dsk_gb",
    "par_n",
    "req_gb"
  ],
  "rclone-backup-manifest": [
    "folders",
    "excludes",
    "remotes",
    "cron_hour"
  ],
  "sec-adguard-home-yaml-lint": [
    "conf"
  ],
  "sec-aprs-igate-filter-lint": [
    "config"
  ],
  "sec-arr-hardlink-path-audit": [
    "mounts"
  ],
  "sec-caddy-homelab-lan-tls": [
    "sites"
  ],
  "sec-cloudflared-homelab-acl": [
    "app_n",
    "acl_ok",
    "pub_n",
    "byps_n"
  ],
  "sec-ddns-ddclient-conf-lint": [
    "conf"
  ],
  "sec-dhcp-static-lease-sync": [
    "lse_n",
    "syn_ok",
    "dup_mac",
    "drf_ip"
  ],
  "sec-dnsmasq-conf-lint": [
    "conf"
  ],
  "sec-esphome-deep-sleep-calc": [
    "bat_mah",
    "slp_s",
    "wak_s",
    "wak_ma"
  ],
  "sec-esphome-yaml-pin-lint": [
    "spec"
  ],
  "sec-ev-home-charger-amps": [
    "pnl_a",
    "cnt_a",
    "oth_a",
    "evs_a"
  ],
  "sec-frigate-nvr-config-lint": [
    "cams"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "backup-321-rule-audit": [
    "age_hr",
    "copies_n",
    "media_n",
    "offs_n"
  ],
  "home-assistant-yaml": [
    "action",
    "alias",
    "mode",
    "trigger"
  ],
  "home-maint-ics-pack": [
    "start_date",
    "tasks"
  ],
  "homelab-ip-vlan-map": [
    "bad_vl",
    "devs_n",
    "dup_ip",
    "uniq_ok"
  ],
  "local-llm-flags-lint": [
    "ctx_k",
    "kv_mb",
    "vram_mb",
    "wt_mb"
  ],
  "mqtt-topic-schema": [
    "sensors"
  ],
  "nas-raid-usable-capacity": [
    "drv_n",
    "dsk_gb",
    "par_n",
    "req_gb"
  ],
  "rclone-backup-manifest": [
    "cron_hour",
    "excludes",
    "folders",
    "remotes"
  ],
  "sec-adguard-home-yaml-lint": [
    "conf"
  ],
  "sec-aprs-igate-filter-lint": [
    "config"
  ],
  "sec-arr-hardlink-path-audit": [
    "mounts"
  ],
  "sec-caddy-homelab-lan-tls": [
    "sites"
  ],
  "sec-cloudflared-homelab-acl": [
    "acl_ok",
    "app_n",
    "byps_n",
    "pub_n"
  ],
  "sec-ddns-ddclient-conf-lint": [
    "conf"
  ],
  "sec-dhcp-static-lease-sync": [
    "drf_ip",
    "dup_mac",
    "lse_n",
    "syn_ok"
  ],
  "sec-dnsmasq-conf-lint": [
    "conf"
  ],
  "sec-esphome-deep-sleep-calc": [
    "bat_mah",
    "slp_s",
    "wak_ma",
    "wak_s"
  ],
  "sec-esphome-yaml-pin-lint": [
    "spec"
  ],
  "sec-ev-home-charger-amps": [
    "cnt_a",
    "evs_a",
    "oth_a",
    "pnl_a"
  ],
  "sec-frigate-nvr-config-lint": [
    "cams"
  ]
}.items()}
CSV_MODES = {}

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
    csv_pair = CSV_MODES.get(tid)
    if payload is None:
        return _check_envelope(tid, {})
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
        if cf in payload:
            if payload[cf] is None:
                miss.append(cf)
        elif jf not in payload or payload[jf] is None:
            miss.append(cf if cf in req else jf)
        return _H.need(tid, miss) if miss else None
    miss = [k for k in req if k not in payload or payload[k] is None]
    return _H.need(tid, miss) if miss else None


def _init_b0():
    ROUTES = {
        "bkp_321": "backup-321-rule-audit",
        "ha_yml": "home-assistant-yaml",
        "mnt_ics": "home-maint-ics-pack",
        "ip_vln": "homelab-ip-vlan-map",
        "llm_flg": "local-llm-flags-lint",
    }

    def fn_render_bkp_321(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["copies_n"], 0, 50)
        a1 = u.int_in(d["media_n"], 0, 20)
        a2 = u.int_in(d["offs_n"], 0, 20)
        a3 = u.int_in(d["age_hr"], 0, 10000)
        if None in (a0, a1, a2, a3):
            return u.inv(tid, "bad_input")
        df = max(0, 3 - a0) + max(0, 2 - a1) + max(0, 1 - a2)
        return {
            "task_id": tid,
            "status": "valid",
            "def_cnt": df,
            "rule_ok": df == 0 and a3 <= 24,
        }

    def fn_render_ha_yml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        alias = u.str_id(d["alias"], 60)
        trig = u.str_id(d["trigger"], 100)
        act = u.str_id(d["action"], 100)
        mode = u.str_id(d["mode"], 20)
        if None in (alias, trig, act, mode) or mode not in ("single", "restart", "queued", "parallel"):
            return u.inv(tid, "bad_input")
        tp = trig.split("|")
        ap = act.split("|")
        _eid_re = re.compile(r"\A[A-Za-z0-9_]+\.[A-Za-z0-9_]+\Z")
        if len(ap) != 2:
            return u.inv(tid, "bad_act")
        svc, tgt = ap[0].strip(), ap[1].strip()
        if not _eid_re.fullmatch(svc) or not _eid_re.fullmatch(tgt):
            return u.inv(tid, "bad_act")
        alias_yml = alias.replace("'", "''")
        plat = tp[0].strip().lower()
        if plat == "state" and len(tp) == 3 and _eid_re.fullmatch(tp[1].strip()):
            to_yml = tp[2].strip().replace("'", "''")
            t_lines = [f"  - platform: state", f"    entity_id: {tp[1].strip()}", f"    to: '{to_yml}'"]
        elif plat == "time" and len(tp) == 2 and len(tp[1]) == 5 and tp[1][2] == ":" and u.digits(tp[1][:2]) and u.digits(tp[1][3:]):
            hh, mm = int(tp[1][:2]), int(tp[1][3:])
            if hh > 23 or mm > 59:
                return u.inv(tid, "bad_trig")
            t_lines = [f"  - platform: time", f"    at: '{tp[1]}:00'"]
        else:
            return u.inv(tid, "bad_trig")
        yml = "\n".join(
            [f"alias: '{alias_yml}'", f"mode: {mode}", "trigger:"]
            + t_lines
            + ["action:", f"  - service: {svc}", "    target:", f"      entity_id: {tgt}"]
        )
        return {
            "task_id": tid,
            "status": "valid",
            "platform": plat,
            "yaml_text": yml,
            "ha_ok": True,
        }

    def fn_render_mnt_ics(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        dt = u.parse_date(d["start_date"])
        tasks = d["tasks"]
        if dt is None or type(tasks) is not list or not tasks or len(tasks) > 10:
            return u.inv(tid, "bad_input")
        dt_s = f"{dt.year:04d}{dt.month:02d}{dt.day:02d}"
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//HomeMaint//EN"]
        for idx, t in enumerate(tasks, 1):
            s = u.str_id(t, 80)
            if s is None:
                return u.inv(tid, "bad_task")
            cols = s.split("|")
            if len(cols) != 3:
                return u.inv(tid, "bad_task")
            nm, fq, iv_s = cols[0].strip(), cols[1].strip().upper(), cols[2].strip()
            if not nm or fq not in ("WEEKLY", "MONTHLY", "YEARLY") or not u.digits(iv_s):
                return u.inv(tid, "bad_task")
            iv = int(iv_s)
            if iv < 1 or iv > 12:
                return u.inv(tid, "bad_task")
            lines.extend([
                "BEGIN:VEVENT",
                f"UID:maint-{idx}@home",
                f"DTSTART;VALUE=DATE:{dt_s}",
                f"RRULE:FREQ={fq};INTERVAL={iv}",
                f"SUMMARY:{nm}",
                "END:VEVENT",
            ])
        lines.append("END:VCALENDAR")
        return {
            "task_id": tid,
            "status": "valid",
            "event_count": len(tasks),
            "ics_text": "\n".join(lines),
            "mnt_ok": True,
        }

    def fn_render_ip_vln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["devs_n"], 1, 5000)
        a1 = u.int_in(d["uniq_ok"], 0, 5000)
        a2 = u.int_in(d["dup_ip"], 0, 5000)
        a3 = u.int_in(d["bad_vl"], 0, 5000)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "confl_n": rm,
            "uniq_bps": bp,
            "map_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    def fn_render_llm_flg(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["vram_mb"], 1024, 262144)
        a1 = u.int_in(d["wt_mb"], 256, 200000)
        a2 = u.int_in(d["kv_mb"], 1, 4096)
        a3 = u.int_in(d["ctx_k"], 1, 256)
        if None in (a0, a1, a2, a3):
            return u.inv(tid, "bad_input")
        nd = a1 + a2 * a3
        fr = a0 - nd
        ub = u.div_he(nd * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "need_mb": nd,
            "free_mb": fr,
            "vram_bps": ub,
            "fit_ok": fr >= 512,
        }

    RENDER_FNS = {
        "backup-321-rule-audit": fn_render_bkp_321,
        "home-assistant-yaml": fn_render_ha_yml,
        "home-maint-ics-pack": fn_render_mnt_ics,
        "homelab-ip-vlan-map": fn_render_ip_vln,
        "local-llm-flags-lint": fn_render_llm_flg,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "mqt_top": "mqtt-topic-schema",
        "nas_rid": "nas-raid-usable-capacity",
        "rcl_bkp": "rclone-backup-manifest",
        "adg_yml": "sec-adguard-home-yaml-lint",
        "apr_igt": "sec-aprs-igate-filter-lint",
    }

    def fn_render_mqt_top(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["sensors"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        alert_metrics = {"alarm", "door", "smoke"}
        seen = set()
        dups = set()
        low_q = set()
        topics = []
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 6:
                return u.inv(tid, "bad_input")
            site, room, dev, met, qos, ret = cols
            if qos not in ("0", "1", "2") or ret not in ("0", "1"):
                return u.inv(tid, "bad_input")
            for part in (site, room, dev, met):
                if not part or part.startswith("-") or ".." in part or not all(ch.isalnum() or ch in "_-" for ch in part):
                    return u.inv(tid, "bad_input")
            topic = site + "/" + room + "/" + dev + "/" + met
            cnt += 1
            if topic in seen:
                dups.add(topic)
            else:
                seen.add(topic)
                topics.append(topic)
            if met.lower() in alert_metrics and qos == "0":
                low_q.add(topic)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        topics.sort()
        dup_l = sorted(dups)
        low_l = sorted(low_q)
        return {
            "task_id": tid,
            "status": "valid",
            "sensor_count": cnt,
            "topics": topics,
            "dup_topics": dup_l,
            "low_qos_alerts": low_l,
            "schema_ok": (not dup_l) and (not low_l),
        }

    def fn_render_nas_rid(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["drv_n"], 2, 64)
        a1 = u.int_in(d["dsk_gb"], 100, 32000)
        a2 = u.int_in(d["par_n"], 0, 8)
        a3 = u.int_in(d["req_gb"], 100, 1000000)
        if None in (a0, a1, a2, a3) or a2 >= a0:
            return u.inv(tid, "bad_input")
        rw = a0 * a1
        us = (a0 - a2) * a1
        ef = u.div_he(us * 10000, rw)
        return {
            "task_id": tid,
            "status": "valid",
            "use_gb": us,
            "eff_bps": ef,
            "cap_ok": us >= a3,
        }

    def fn_render_rcl_bkp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        f_raw = u.str_id(d["folders"], 160)
        e_raw = u.str_id(d["excludes"], 100)
        r_raw = u.str_id(d["remotes"], 160)
        hr = u.int_in(d["cron_hour"], 0, 23)
        if None in (f_raw, e_raw, r_raw, hr):
            return u.inv(tid, "bad_input")
        bad_ch = set(";|&$`><'\"\t ")
        folders = []
        f_seen = set()
        for seg in f_raw.split("|"):
            p = seg.strip()
            if not p or p.startswith("/") or p.startswith("-") or ".." in p or p in f_seen or any(c in bad_ch for c in p):
                return u.inv(tid, "bad_input")
            if any(not part or part in (".", "..") or part.startswith("-") for part in p.split("/")):
                return u.inv(tid, "bad_input")
            f_seen.add(p)
            folders.append(p)
        if not folders:
            return u.inv(tid, "bad_input")
        excls = []
        if e_raw != "none":
            for tok in e_raw.split(","):
                ex = tok.strip()
                if not ex or ex.startswith("/") or ex.startswith("-") or ".." in ex or any(c in bad_ch for c in ex):
                    return u.inv(tid, "bad_input")
                excls.append(ex)
        r_seen = set()
        media = {"local"}
        offsite = 0
        rem_cnt = 0
        for seg in r_raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 3:
                return u.inv(tid, "bad_input")
            rn, md, off = cols
            if not rn or rn in r_seen or rn.startswith("-") or not all(ch.isalnum() or ch in "_-" for ch in rn):
                return u.inv(tid, "bad_input")
            if md not in ("local", "nas", "cloud") or off not in ("0", "1"):
                return u.inv(tid, "bad_input")
            r_seen.add(rn)
            media.add(md)
            if off == "1":
                offsite += 1
            rem_cnt += 1
        if rem_cnt == 0:
            return u.inv(tid, "bad_input")
        folders.sort()
        excls.sort()
        rules = ["- " + ex for ex in excls] + ["+ /" + fp + "/**" for fp in folders] + ["- *"]
        tot_c = 1 + rem_cnt
        dist_m = len(media)
        return {
            "task_id": tid,
            "status": "valid",
            "folder_count": len(folders),
            "filter_rules": rules,
            "total_copies": tot_c,
            "distinct_media": dist_m,
            "offsite_count": offsite,
            "schedule": f"0 {hr} * * *",
            "rule_321_ok": tot_c >= 3 and dist_m >= 2 and offsite >= 1,
        }

    def fn_render_adg_yml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["conf"], 240)
        if raw is None:
            return u.inv(tid, "bad_conf")
        kv = {}
        for seg in raw.split("|"):
            seg = seg.strip()
            if not seg or "=" not in seg:
                return u.inv(tid, "bad_conf")
            k, v = seg.split("=", 1)
            kl = k.strip().lower()
            if not kl or kl in kv:
                return u.inv(tid, "bad_conf")
            kv[kl] = v.strip()
        ps = kv.get("dns_port", "")
        bh = kv.get("bind_host", "")
        ups = [x.strip() for x in kv.get("upstreams", "").split(",") if x.strip()]
        if not u.digits(ps) or not bh or not ups:
            return u.inv(tid, "bad_conf")
        port = int(ps)
        if port < 1 or port > 65535:
            return u.inv(tid, "bad_conf")
        plain = [x for x in ups if not x.lower().startswith(("https://", "tls://", "quic://", "sdns://"))]
        findings = []
        if plain:
            findings.append("plain_upstream")
        if not kv.get("bootstrap_dns", ""):
            findings.append("no_bootstrap")
        if kv.get("dnssec", "false").lower() != "true":
            findings.append("no_dnssec")
        if bh in ("0.0.0.0", "::") and not kv.get("allow_clients", ""):
            findings.append("open_bind")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "upstream_count": len(ups),
            "plain_count": len(plain),
            "findings": findings,
            "adg_ok": len(findings) == 0,
        }

    def fn_render_apr_igt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["config"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        req_k = ("callsign", "passcode", "server", "filter", "tx_enable")
        kv = {}
        for seg in raw.split("|"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            k, v = s.split("=", 1)
            k, v = k.strip(), v.strip()
            if k not in req_k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if len(kv) != 5 or kv["tx_enable"] not in ("0", "1"):
            return u.inv(tid, "bad_input")
        pc = u.csv_int(kv["passcode"], -1, 32767)
        if pc is None or pc == 0:
            return u.inv(tid, "bad_input")
        findings = []
        # Validate callsign
        cs = kv["callsign"]
        cs_ok = True
        if "-" in cs:
            base, ssid_s = cs.split("-", 1)
            ssid = u.csv_int(ssid_s, 0, 15)
            if ssid is None:
                cs_ok = False
        else:
            base = cs
        if not (3 <= len(base) <= 6) or not all(("A" <= c <= "Z") or ("0" <= c <= "9") for c in base):
            cs_ok = False
        if not any("A" <= c <= "Z" for c in base) or not any("0" <= c <= "9" for c in base):
            cs_ok = False
        if not cs_ok:
            findings.append("bad_callsign")
        if kv["tx_enable"] == "1" and pc == -1:
            findings.append("tx_without_passcode")
        srv = kv["server"]
        srv_ok = False
        if ":" in srv and " " not in srv:
            shost, sport_s = srv.rsplit(":", 1)
            sport = u.csv_int(sport_s, 1024, 65535)
            if shost and "." in shost and sport is not None:
                srv_ok = True
        if not srv_ok:
            findings.append("bad_server")
        terms = [t for t in kv["filter"].split() if t]
        if not terms:
            return u.inv(tid, "bad_input")
        bad_rad = False
        for t in terms:
            if len(t) < 3 or t[1] != "/" or t[0] not in ("r", "p", "b", "t"):
                return u.inv(tid, "bad_input")
            if t[0] == "r":
                rp = t.split("/")
                if len(rp) != 4:
                    return u.inv(tid, "bad_input")
                lat = u.csv_int(rp[1], -90, 90)
                lon = u.csv_int(rp[2], -180, 180)
                km = u.csv_int(rp[3], 1, 50000)
                if None in (lat, lon, km):
                    return u.inv(tid, "bad_input")
                if km > 500:
                    bad_rad = True
        if bad_rad:
            findings.append("excessive_radius")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "callsign": cs,
            "filter_terms": len(terms),
            "findings": findings,
            "apr_ok": len(findings) == 0,
        }

    RENDER_FNS = {
        "mqtt-topic-schema": fn_render_mqt_top,
        "nas-raid-usable-capacity": fn_render_nas_rid,
        "rclone-backup-manifest": fn_render_rcl_bkp,
        "sec-adguard-home-yaml-lint": fn_render_adg_yml,
        "sec-aprs-igate-filter-lint": fn_render_apr_igt,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "arr_hlk": "sec-arr-hardlink-path-audit",
        "cdy_tls": "sec-caddy-homelab-lan-tls",
        "cfd_acl": "sec-cloudflared-homelab-acl",
        "ddn_cnf": "sec-ddns-ddclient-conf-lint",
        "dhc_lse": "sec-dhcp-static-lease-sync",
    }

    def fn_render_arr_hlk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        mounts = d["mounts"]
        if type(mounts) is not list or len(mounts) < 2 or len(mounts) > 12:
            return u.inv(tid, "bad_input")
        roots = set()
        uids = set()
        c_roots = set()
        for m in mounts:
            s = u.str_id(m, 100)
            if s is None:
                return u.inv(tid, "bad_mnt")
            cols = s.split("|")
            if len(cols) != 4:
                return u.inv(tid, "bad_mnt")
            svc, hp, cp, uid_s = [c.strip() for c in cols]
            if not svc or not hp.startswith("/") or not cp.startswith("/") or not u.digits(uid_s):
                return u.inv(tid, "bad_mnt")
            roots.add(hp.rstrip("/") or "/")
            c_roots.add(cp.rstrip("/") or "/")
            uids.add(int(uid_s))
        findings = []
        if len(roots) > 1:
            findings.append("split_host_vol")
        if len(c_roots) > 1:
            findings.append("split_cont_vol")
        if len(uids) > 1:
            findings.append("uid_mismatch")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "service_count": len(mounts),
            "distinct_roots": len(roots),
            "uid_match": len(uids) == 1,
            "findings": findings,
            "hardlink_ok": len(findings) == 0,
        }

    def fn_render_cdy_tls(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["sites"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        seen = set()
        pub = []
        btls = []
        open_c = []
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 4:
                return u.inv(tid, "bad_input")
            host, tls, cidr, up = cols
            if not host or host in seen or "." not in host or " " in host or tls not in ("dns01", "internal", "http01", "off"):
                return u.inv(tid, "bad_input")
            if "/" not in cidr or ":" not in up or " " in cidr or " " in up:
                return u.inv(tid, "bad_input")
            ip_s, pfx_s = cidr.split("/", 1)
            pfx = u.csv_int(pfx_s, 0, 32)
            octs = ip_s.split(".")
            if pfx is None or len(octs) != 4:
                return u.inv(tid, "bad_input")
            vals = [u.csv_int(o, 0, 255) for o in octs]
            if any(v is None for v in vals):
                return u.inv(tid, "bad_input")
            uh, up_s = up.rsplit(":", 1)
            uport = u.csv_int(up_s, 1, 65535)
            if not uh or uport is None or not all(ch.isalnum() or ch in "._-" for ch in uh):
                return u.inv(tid, "bad_input")
            seen.add(host)
            cnt += 1
            hl = host.lower()
            if not (hl.endswith(".home.arpa") or hl.endswith(".lan") or hl.endswith(".internal")):
                pub.append(host)
            if tls in ("http01", "off"):
                btls.append(host)
            is_priv = (
                (vals[0] == 10 and pfx >= 8)
                or (vals[0] == 192 and vals[1] == 168 and pfx >= 16)
                or (vals[0] == 172 and 16 <= vals[1] <= 31 and pfx >= 12)
            )
            if not is_priv:
                open_c.append(host)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        pub.sort()
        btls.sort()
        open_c.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "site_count": cnt,
            "public_hosts": pub,
            "bad_tls": btls,
            "open_cidrs": open_c,
            "caddy_ok": (not pub) and (not btls) and (not open_c),
        }

    def fn_render_cfd_acl(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["app_n"], 1, 2000)
        a1 = u.int_in(d["acl_ok"], 0, 2000)
        a2 = u.int_in(d["pub_n"], 0, 2000)
        a3 = u.int_in(d["byps_n"], 0, 2000)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "exp_n": rm,
            "acl_bps": bp,
            "cfd_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    def fn_render_ddn_cnf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["conf"], 240)
        if raw is None:
            return u.inv(tid, "bad_conf")
        kv = {}
        for seg in raw.split("|"):
            seg = seg.strip()
            if not seg or "=" not in seg:
                return u.inv(tid, "bad_conf")
            k, v = seg.split("=", 1)
            kl = k.strip().lower()
            if not kl or kl in kv:
                return u.inv(tid, "bad_conf")
            kv[kl] = v.strip().lower()
        proto = kv.get("protocol", "")
        if proto not in ("cloudflare", "route53", "duckdns", "dyndns2"):
            return u.inv(tid, "bad_conf")
        findings = []
        if kv.get("ssl", "no") != "yes":
            findings.append("ssl_off")
        web = kv.get("web", "")
        if not web.startswith("https://"):
            findings.append("bad_check_url")
        if kv.get("token_scope", "") != "zone_dns_edit":
            findings.append("broad_scope")
        if not kv.get("zone", ""):
            findings.append("no_zone")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "protocol": proto,
            "findings": findings,
            "ddn_ok": len(findings) == 0,
        }

    def fn_render_dhc_lse(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["lse_n"], 1, 5000)
        a1 = u.int_in(d["syn_ok"], 0, 5000)
        a2 = u.int_in(d["dup_mac"], 0, 5000)
        a3 = u.int_in(d["drf_ip"], 0, 5000)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_n": rm,
            "syn_bps": bp,
            "dhc_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    RENDER_FNS = {
        "sec-arr-hardlink-path-audit": fn_render_arr_hlk,
        "sec-caddy-homelab-lan-tls": fn_render_cdy_tls,
        "sec-cloudflared-homelab-acl": fn_render_cfd_acl,
        "sec-ddns-ddclient-conf-lint": fn_render_ddn_cnf,
        "sec-dhcp-static-lease-sync": fn_render_dhc_lse,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "dsm_cnf": "sec-dnsmasq-conf-lint",
        "esp_slp": "sec-esphome-deep-sleep-calc",
        "esp_pin": "sec-esphome-yaml-pin-lint",
        "ev_nec": "sec-ev-home-charger-amps",
        "frg_nvr": "sec-frigate-nvr-config-lint",
    }

    def fn_render_dsm_cnf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["conf"], 240)
        if raw is None:
            return u.inv(tid, "bad_conf")

        def parse_ip4(s):
            ps = s.split(".")
            if len(ps) != 4:
                return None
            vals = []
            for p in ps:
                if not u.digits(p) or int(p) > 255:
                    return None
                vals.append(int(p))
            return tuple(vals)

        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_conf")
        has_dn = has_bp = has_bi = has_rtr = False
        pool_sz = 0
        range_ok = False
        range_seen = False
        for ln in lines:
            low = ln.lower()
            if low == "domain-needed":
                has_dn = True
            elif low == "bogus-priv":
                has_bp = True
            elif low in ("bind-interfaces", "bind-dynamic"):
                has_bi = True
            elif low.startswith("dhcp-option=") and ("router" in low or low.startswith("dhcp-option=3,")):
                has_rtr = True
            elif low.startswith("dhcp-range="):
                range_seen = True
                parts = [p.strip() for p in ln.split("=", 1)[1].split(",")]
                if len(parts) < 2:
                    return u.inv(tid, "bad_conf")
                ip1, ip2 = parse_ip4(parts[0]), parse_ip4(parts[1])
                if ip1 and ip2 and ip1[:3] == ip2[:3] and ip2[3] >= ip1[3]:
                    pool_sz = ip2[3] - ip1[3] + 1
                    range_ok = True
        if not range_seen:
            return u.inv(tid, "bad_conf")
        findings = []
        if not has_dn:
            findings.append("no_dom_need")
        if not has_bp:
            findings.append("no_bogus_prv")
        if not has_bi:
            findings.append("no_bind_ifc")
        if not range_ok:
            findings.append("bad_range")
        if not has_rtr:
            findings.append("no_router")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "pool_size": pool_sz,
            "findings": findings,
            "dsm_ok": len(findings) == 0,
        }

    def fn_render_esp_slp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["bat_mah"], 100, 50000)
        a1 = u.int_in(d["slp_s"], 10, 86400)
        a2 = u.int_in(d["wak_s"], 1, 300)
        a3 = u.int_in(d["wak_ma"], 10, 500)
        if None in (a0, a1, a2, a3):
            return u.inv(tid, "bad_input")
        ua = u.div_he(a2 * a3 * 1000 + a1 * 50, a1 + a2)
        hr = u.div_he(a0 * 1000, ua)
        dy = u.div_he(hr, 24)
        return {
            "task_id": tid,
            "status": "valid",
            "avg_ua": ua,
            "est_day": dy,
            "bat_ok": dy >= 30,
        }

    def fn_render_esp_pin(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["spec"], 240)
        if raw is None:
            return u.inv(tid, "bad_spec")
        kv = {}
        for seg in raw.split("|"):
            seg = seg.strip()
            if not seg or "=" not in seg:
                return u.inv(tid, "bad_spec")
            k, v = seg.split("=", 1)
            kl = k.strip().lower()
            if not kl or kl in kv:
                return u.inv(tid, "bad_spec")
            kv[kl] = v.strip()
        board = kv.get("board", "").lower()
        if board not in ("esp32", "esp8266"):
            return u.inv(tid, "bad_spec")
        pins_s = kv.get("pins", "")
        if not pins_s:
            return u.inv(tid, "bad_spec")
        STRAP = {0, 2, 5, 12, 15} if board == "esp32" else {0, 2, 15}
        FLASH = {6, 7, 8, 9, 10, 11}
        seen = {}
        strap_hit = set()
        flash_hit = set()
        total_p = 0
        for item in pins_s.split(","):
            item = item.strip()
            if ":" not in item:
                return u.inv(tid, "bad_spec")
            _, gp = item.split(":", 1)
            gp = gp.strip().upper()
            if not gp.startswith("GPIO") or not u.digits(gp[4:]):
                return u.inv(tid, "bad_spec")
            pn = int(gp[4:])
            if pn > 48:
                return u.inv(tid, "bad_spec")
            total_p += 1
            seen[pn] = seen.get(pn, 0) + 1
            if pn in STRAP:
                strap_hit.add(pn)
            if board == "esp32" and pn in FLASH:
                flash_hit.add(pn)
        dups = sorted(p for p, c in seen.items() if c > 1)
        findings = []
        if dups:
            findings.append("dup_gpio")
        if strap_hit:
            findings.append("strapping_pin")
        if flash_hit:
            findings.append("flash_pin")
        if kv.get("api_key", "").lower() != "set":
            findings.append("no_api_key")
        if kv.get("ota_pass", "").lower() != "set":
            findings.append("no_ota_pass")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "pin_count": total_p,
            "dup_pins": dups,
            "strapping_pins": sorted(strap_hit),
            "findings": findings,
            "pin_ok": len(findings) == 0,
        }

    def fn_render_ev_nec(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["pnl_a"], 60, 400)
        a1 = u.int_in(d["cnt_a"], 0, 300)
        a2 = u.int_in(d["oth_a"], 0, 300)
        a3 = u.int_in(d["evs_a"], 8, 80)
        if None in (a0, a1, a2, a3):
            return u.inv(tid, "bad_input")
        al = u.div_he(a0 * 80, 100)
        mx = max(0, al - a1 - a2)
        return {
            "task_id": tid,
            "status": "valid",
            "lim_a": al,
            "ev_max": mx,
            "nec_ok": a3 <= mx,
        }

    def fn_render_frg_nvr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        cams = d["cams"]
        if type(cams) is not list or not cams or len(cams) > 16:
            return u.inv(tid, "bad_input")
        findings = set()
        for c in cams:
            s = u.str_id(c, 80)
            if s is None:
                return u.inv(tid, "bad_cam")
            cols = s.split("|")
            if len(cols) != 5 or not cols[0].strip() or not all(u.digits(x.strip()) for x in cols[1:]):
                return u.inv(tid, "bad_cam")
            dw, rw, zn, rt = int(cols[1]), int(cols[2]), int(cols[3]), int(cols[4])
            if dw < 160 or rw < 320 or rt > 365:
                return u.inv(tid, "bad_cam")
            if dw >= rw or dw > 1280:
                findings.add("no_substream")
            if zn == 0:
                findings.add("no_zones")
            if rt == 0 or rt > 30:
                findings.add("bad_retain")
        fl = sorted(findings)
        return {
            "task_id": tid,
            "status": "valid",
            "cam_count": len(cams),
            "findings": fl,
            "frg_ok": len(fl) == 0,
        }

    RENDER_FNS = {
        "sec-dnsmasq-conf-lint": fn_render_dsm_cnf,
        "sec-esphome-deep-sleep-calc": fn_render_esp_slp,
        "sec-esphome-yaml-pin-lint": fn_render_esp_pin,
        "sec-ev-home-charger-amps": fn_render_ev_nec,
        "sec-frigate-nvr-config-lint": fn_render_frg_nvr,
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
