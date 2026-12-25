#!/usr/bin/env python3
"""Clean-room independent verifier for backup-321-rule-audit."""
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

    def fn_check_bkp_321(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["copies_n"], 0, 50)
        v1 = u.int_in(d["media_n"], 0, 20)
        v2 = u.int_in(d["offs_n"], 0, 20)
        v3 = u.int_in(d["age_hr"], 0, 10000)
        if any(x is None for x in (v0, v1, v2, v3)):
            return u.inv(tid, "bad_input")
        g0 = 3 - v0 if v0 < 3 else 0
        g1 = 2 - v1 if v1 < 2 else 0
        g2 = 1 - v2 if v2 < 1 else 0
        sm = g0 + g1 + g2
        out = {"task_id": tid, "status": "valid"}
        out["def_cnt"] = sm
        out["rule_ok"] = (not (sm >= 1)) and not (v3 > 24)
        return out

    def fn_check_ha_yml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        al = u.str_id(d["alias"], 60)
        tr = u.str_id(d["trigger"], 100)
        ac = u.str_id(d["action"], 100)
        md = u.str_id(d["mode"], 20)
        if any(x is None for x in (al, tr, ac, md)) or md not in ("single", "restart", "queued", "parallel"):
            return u.inv(tid, "bad_input")
        t_cols = tr.split("|")
        a_cols = ac.split("|")
        _eid_re = re.compile(r"\A[A-Za-z0-9_]+\.[A-Za-z0-9_]+\Z")
        if len(a_cols) != 2 or not _eid_re.fullmatch(a_cols[0].strip()) or not _eid_re.fullmatch(a_cols[1].strip()):
            return u.inv(tid, "bad_act")
        al_yml = al.replace("'", "''")
        pl = t_cols[0].strip().lower()
        if pl == "state" and len(t_cols) == 3 and _eid_re.fullmatch(t_cols[1].strip()):
            to_yml = t_cols[2].strip().replace("'", "''")
            tb = ["  - platform: state", f"    entity_id: {t_cols[1].strip()}", f"    to: '{to_yml}'"]
        elif pl == "time" and len(t_cols) == 2 and len(t_cols[1]) == 5 and t_cols[1][2] == ":" and u.digits(t_cols[1][:2]) and u.digits(t_cols[1][3:]):
            if int(t_cols[1][:2]) > 23 or int(t_cols[1][3:]) > 59:
                return u.inv(tid, "bad_trig")
            tb = ["  - platform: time", f"    at: '{t_cols[1]}:00'"]
        else:
            return u.inv(tid, "bad_trig")
        out_y = "\n".join([
            f"alias: '{al_yml}'",
            f"mode: {md}",
            "trigger:",
            *tb,
            "action:",
            f"  - service: {a_cols[0].strip()}",
            "    target:",
            f"      entity_id: {a_cols[1].strip()}",
        ])
        return {
            "task_id": tid,
            "status": "valid",
            "platform": pl,
            "yaml_text": out_y,
            "ha_ok": True,
        }

    def fn_check_mnt_ics(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        sd = u.parse_date(d["start_date"])
        tlist = d["tasks"]
        if sd is None or type(tlist) is not list or len(tlist) == 0 or len(tlist) > 10:
            return u.inv(tid, "bad_input")
        ymd = sd.isoformat().replace("-", "")
        buf = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//HomeMaint//EN"]
        for n, item in enumerate(tlist, 1):
            st = u.str_id(item, 80)
            if st is None:
                return u.inv(tid, "bad_task")
            ps = st.split("|")
            if len(ps) != 3:
                return u.inv(tid, "bad_task")
            title, freq, ivs = ps[0].strip(), ps[1].strip().upper(), ps[2].strip()
            if not title or freq not in ("WEEKLY", "MONTHLY", "YEARLY") or not u.digits(ivs):
                return u.inv(tid, "bad_task")
            iv = int(ivs)
            if not (1 <= iv <= 12):
                return u.inv(tid, "bad_task")
            buf += [
                "BEGIN:VEVENT",
                f"UID:maint-{n}@home",
                f"DTSTART;VALUE=DATE:{ymd}",
                f"RRULE:FREQ={freq};INTERVAL={iv}",
                f"SUMMARY:{title}",
                "END:VEVENT",
            ]
        buf.append("END:VCALENDAR")
        return {
            "task_id": tid,
            "status": "valid",
            "event_count": len(tlist),
            "ics_text": "\n".join(buf),
            "mnt_ok": True,
        }

    def fn_check_ip_vln(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and a % 2 != 0) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["devs_n"], 1, 5000)
        v1 = u.int_in(d["uniq_ok"], 0, 5000)
        v2 = u.int_in(d["dup_ip"], 0, 5000)
        v3 = u.int_in(d["bad_vl"], 0, 5000)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["confl_n"] = df
        out["uniq_bps"] = pc
        out["map_ok"] = (df + v2 + v3) == 0
        return out

    def fn_check_llm_flg(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["vram_mb"], 1024, 262144)
        v1 = u.int_in(d["wt_mb"], 256, 200000)
        v2 = u.int_in(d["kv_mb"], 1, 4096)
        v3 = u.int_in(d["ctx_k"], 1, 256)
        if any(x is None for x in (v0, v1, v2, v3)):
            return u.inv(tid, "bad_input")
        us = v3 * v2 + v1
        rm = v0 - us
        rt = rhe(us * 10000, v0)
        res = {"task_id": tid, "status": "valid"}
        res["need_mb"] = us
        res["free_mb"] = rm
        res["vram_bps"] = rt
        res["fit_ok"] = not (rm < 512)
        return res

    CHECK_FNS = {
        "backup-321-rule-audit": fn_check_bkp_321,
        "home-assistant-yaml": fn_check_ha_yml,
        "home-maint-ics-pack": fn_check_mnt_ics,
        "homelab-ip-vlan-map": fn_check_ip_vln,
        "local-llm-flags-lint": fn_check_llm_flg,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "mqt_top": "mqtt-topic-schema",
        "nas_rid": "nas-raid-usable-capacity",
        "rcl_bkp": "rclone-backup-manifest",
        "adg_yml": "sec-adguard-home-yaml-lint",
        "apr_igt": "sec-aprs-igate-filter-lint",
    }

    def fn_check_mqt_top(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["sensors"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        crit = ("alarm", "door", "smoke")
        uniq = set()
        dup_s = set()
        lq_s = set()
        n = 0
        for row in txt.split("|"):
            ps = row.strip().split(";")
            if len(ps) != 6:
                return u.inv(tid, "bad_input")
            st, rm, dv, mt, qs, rt = (x.strip() for x in ps)
            if qs not in ("0", "1", "2") or rt not in ("0", "1"):
                return u.inv(tid, "bad_input")
            for tk in (st, rm, dv, mt):
                if not tk or tk[0] == "-" or ".." in tk or any(not (c.isalnum() or c in "_-") for c in tk):
                    return u.inv(tid, "bad_input")
            tp = f"{st}/{rm}/{dv}/{mt}"
            n += 1
            if tp in uniq:
                dup_s.add(tp)
            uniq.add(tp)
            if mt.lower() in crit and qs == "0":
                lq_s.add(tp)
        if n < 1:
            return u.inv(tid, "bad_input")
        t_list = sorted(uniq)
        d_list = sorted(dup_s)
        l_list = sorted(lq_s)
        return {
            "task_id": tid,
            "status": "valid",
            "sensor_count": n,
            "topics": t_list,
            "dup_topics": d_list,
            "low_qos_alerts": l_list,
            "schema_ok": not (d_list or l_list),
        }

    def fn_check_nas_rid(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["drv_n"], 2, 64)
        v1 = u.int_in(d["dsk_gb"], 100, 32000)
        v2 = u.int_in(d["par_n"], 0, 8)
        v3 = u.int_in(d["req_gb"], 100, 1000000)
        if any(x is None for x in (v0, v1, v2, v3)) or v2 >= v0:
            return u.inv(tid, "bad_input")
        dd = v0 - v2
        ug = v1 * dd
        rt = rhe(dd * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["use_gb"] = ug
        out["eff_bps"] = rt
        out["cap_ok"] = not (ug < v3)
        return out

    def fn_check_rcl_bkp(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        ft = u.str_id(d["folders"], 160)
        et = u.str_id(d["excludes"], 100)
        rt = u.str_id(d["remotes"], 160)
        h = u.int_in(d["cron_hour"], 0, 23)
        if any(x is None for x in (ft, et, rt, h)):
            return u.inv(tid, "bad_input")
        meta = ";|&$`><'\"\t "
        flist = []
        fset = set()
        for seg in ft.split("|"):
            fp = seg.strip()
            if not fp or fp[0] in ("/", "-") or ".." in fp or fp in fset or any(c in meta for c in fp):
                return u.inv(tid, "bad_input")
            for comp in fp.split("/"):
                if not comp or comp in (".", "..") or comp[0] == "-":
                    return u.inv(tid, "bad_input")
            fset.add(fp)
            flist.append(fp)
        if not flist:
            return u.inv(tid, "bad_input")
        elist = []
        if et != "none":
            for seg in et.split(","):
                ex = seg.strip()
                if not ex or ex[0] in ("/", "-") or ".." in ex or any(c in meta for c in ex):
                    return u.inv(tid, "bad_input")
                elist.append(ex)
        rnames = set()
        mtypes = {"local"}
        off_n = 0
        for rec in rt.split("|"):
            ps = rec.strip().split(";")
            if len(ps) != 3:
                return u.inv(tid, "bad_input")
            rn, md, of = (x.strip() for x in ps)
            if not rn or rn in rnames or rn[0] == "-" or md not in ("local", "nas", "cloud") or of not in ("0", "1"):
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-") for c in rn):
                return u.inv(tid, "bad_input")
            rnames.add(rn)
            mtypes.add(md)
            if of == "1":
                off_n += 1
        if not rnames:
            return u.inv(tid, "bad_input")
        flist.sort()
        elist.sort()
        flt = [f"- {x}" for x in elist] + [f"+ /{x}/**" for x in flist] + ["- *"]
        copies = len(rnames) + 1
        med_n = len(mtypes)
        return {
            "task_id": tid,
            "status": "valid",
            "folder_count": len(flist),
            "filter_rules": flt,
            "total_copies": copies,
            "distinct_media": med_n,
            "offsite_count": off_n,
            "schedule": "0 " + str(h) + " * * *",
            "rule_321_ok": copies >= 3 and med_n >= 2 and off_n >= 1,
        }

    def fn_check_adg_yml(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["conf"], 240)
        if src is None:
            return u.inv(tid, "bad_conf")
        mp = {}
        for p in src.split("|"):
            s = p.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_conf")
            k, v = s.split("=", 1)
            kl = k.strip().lower()
            if not kl or kl in mp:
                return u.inv(tid, "bad_conf")
            mp[kl] = v.strip()
        ps, bh = mp.get("dns_port", ""), mp.get("bind_host", "")
        ulist = [x.strip() for x in mp.get("upstreams", "").split(",") if x.strip()]
        if not u.digits(ps) or not bh or not ulist:
            return u.inv(tid, "bad_conf")
        pn = int(ps)
        if not (1 <= pn <= 65535):
            return u.inv(tid, "bad_conf")
        enc_p = ("https://", "tls://", "quic://", "sdns://")
        pl = [x for x in ulist if not x.lower().startswith(enc_p)]
        iss = []
        if pl:
            iss.append("plain_upstream")
        if not mp.get("bootstrap_dns"):
            iss.append("no_bootstrap")
        if mp.get("dnssec", "false").lower() != "true":
            iss.append("no_dnssec")
        if bh in ("0.0.0.0", "::") and not mp.get("allow_clients"):
            iss.append("open_bind")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "upstream_count": len(ulist),
            "plain_count": len(pl),
            "findings": iss,
            "adg_ok": not iss,
        }

    def fn_check_apr_igt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["config"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        keys = {"callsign", "passcode", "server", "filter", "tx_enable"}
        cfg = {}
        for seg in txt.split("|"):
            s = seg.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = s[:eq].strip(), s[eq + 1:].strip()
            if k not in keys or not v or k in cfg:
                return u.inv(tid, "bad_input")
            cfg[k] = v
        if set(cfg) != keys or cfg["tx_enable"] not in ("0", "1"):
            return u.inv(tid, "bad_input")
        pcode = u.csv_int(cfg["passcode"], -1, 32767)
        if pcode is None or pcode == 0:
            return u.inv(tid, "bad_input")
        iss = []
        call = cfg["callsign"]
        dash = call.find("-")
        good_call = True
        if dash >= 0:
            bcall = call[:dash]
            if u.csv_int(call[dash + 1:], 0, 15) is None:
                good_call = False
        else:
            bcall = call
        if len(bcall) < 3 or len(bcall) > 6 or any(not (("A" <= c <= "Z") or ("0" <= c <= "9")) for c in bcall):
            good_call = False
        if not any("A" <= c <= "Z" for c in bcall) or not any("0" <= c <= "9" for c in bcall):
            good_call = False
        if not good_call:
            iss.append("bad_callsign")
        if cfg["tx_enable"] == "1" and pcode < 0:
            iss.append("tx_without_passcode")
        sv = cfg["server"]
        cl = sv.rfind(":")
        if cl <= 0 or " " in sv or "." not in sv[:cl] or u.csv_int(sv[cl + 1:], 1024, 65535) is None:
            iss.append("bad_server")
        flt_terms = [x for x in cfg["filter"].split() if x]
        if not flt_terms:
            return u.inv(tid, "bad_input")
        over_r = False
        for ft in flt_terms:
            if len(ft) < 3 or ft[1] != "/" or ft[0] not in "rpbt":
                return u.inv(tid, "bad_input")
            if ft[0] == "r":
                parts = ft.split("/")
                if len(parts) != 4:
                    return u.inv(tid, "bad_input")
                la = u.csv_int(parts[1], -90, 90)
                lo = u.csv_int(parts[2], -180, 180)
                rd = u.csv_int(parts[3], 1, 50000)
                if any(x is None for x in (la, lo, rd)):
                    return u.inv(tid, "bad_input")
                if rd > 500:
                    over_r = True
        if over_r:
            iss.append("excessive_radius")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "callsign": call,
            "filter_terms": len(flt_terms),
            "findings": iss,
            "apr_ok": not iss,
        }

    CHECK_FNS = {
        "mqtt-topic-schema": fn_check_mqt_top,
        "nas-raid-usable-capacity": fn_check_nas_rid,
        "rclone-backup-manifest": fn_check_rcl_bkp,
        "sec-adguard-home-yaml-lint": fn_check_adg_yml,
        "sec-aprs-igate-filter-lint": fn_check_apr_igt,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "arr_hlk": "sec-arr-hardlink-path-audit",
        "cdy_tls": "sec-caddy-homelab-lan-tls",
        "cfd_acl": "sec-cloudflared-homelab-acl",
        "ddn_cnf": "sec-ddns-ddclient-conf-lint",
        "dhc_lse": "sec-dhcp-static-lease-sync",
    }

    def fn_check_arr_hlk(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["mounts"]
        if type(arr) is not list or len(arr) < 2 or len(arr) > 12:
            return u.inv(tid, "bad_input")
        h_set, c_set, u_set = set(), set(), set()
        for rec in arr:
            st = u.str_id(rec, 100)
            if st is None:
                return u.inv(tid, "bad_mnt")
            ps = [x.strip() for x in st.split("|")]
            if len(ps) != 4 or not ps[0] or not ps[1].startswith("/") or not ps[2].startswith("/") or not u.digits(ps[3]):
                return u.inv(tid, "bad_mnt")
            h_set.add(ps[1].rstrip("/") or "/")
            c_set.add(ps[2].rstrip("/") or "/")
            u_set.add(int(ps[3]))
        iss = []
        if len(h_set) != 1:
            iss.append("split_host_vol")
        if len(c_set) != 1:
            iss.append("split_cont_vol")
        if len(u_set) != 1:
            iss.append("uid_mismatch")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "service_count": len(arr),
            "distinct_roots": len(h_set),
            "uid_match": len(u_set) == 1,
            "findings": iss,
            "hardlink_ok": not iss,
        }

    def fn_check_cdy_tls(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["sites"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        hosts = set()
        p_h = []
        b_t = []
        o_c = []
        n = 0
        for row in txt.split("|"):
            ps = row.strip().split(";")
            if len(ps) != 4:
                return u.inv(tid, "bad_input")
            h, tm, cd, up = (x.strip() for x in ps)
            if not h or h in hosts or "." not in h or " " in h or tm not in ("dns01", "internal", "http01", "off"):
                return u.inv(tid, "bad_input")
            sl = cd.find("/")
            cl = up.rfind(":")
            if sl <= 0 or cl <= 0 or " " in cd or " " in up:
                return u.inv(tid, "bad_input")
            bits = u.csv_int(cd[sl + 1:], 0, 32)
            parts = cd[:sl].split(".")
            if bits is None or len(parts) != 4:
                return u.inv(tid, "bad_input")
            nums = [u.csv_int(x, 0, 255) for x in parts]
            if any(x is None for x in nums):
                return u.inv(tid, "bad_input")
            uhost = up[:cl]
            uport = u.csv_int(up[cl + 1:], 1, 65535)
            if not uhost or uport is None or any(not (c.isalnum() or c in "._-") for c in uhost):
                return u.inv(tid, "bad_input")
            hosts.add(h)
            n += 1
            hlw = h.lower()
            if not (hlw.endswith(".home.arpa") or hlw.endswith(".lan") or hlw.endswith(".internal")):
                p_h.append(h)
            if tm not in ("dns01", "internal"):
                b_t.append(h)
            priv = (
                (nums[0] == 10 and bits >= 8)
                or (nums[0] == 192 and nums[1] == 168 and bits >= 16)
                or (nums[0] == 172 and 16 <= nums[1] <= 31 and bits >= 12)
            )
            if not priv:
                o_c.append(h)
        if n < 1:
            return u.inv(tid, "bad_input")
        p_h.sort()
        b_t.sort()
        o_c.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "site_count": n,
            "public_hosts": p_h,
            "bad_tls": b_t,
            "open_cidrs": o_c,
            "caddy_ok": not (p_h or b_t or o_c),
        }

    def fn_check_cfd_acl(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["app_n"], 1, 2000)
        v1 = u.int_in(d["acl_ok"], 0, 2000)
        v2 = u.int_in(d["pub_n"], 0, 2000)
        v3 = u.int_in(d["byps_n"], 0, 2000)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["exp_n"] = df
        out["acl_bps"] = pc
        out["cfd_ok"] = (df + v2 + v3) == 0
        return out

    def fn_check_ddn_cnf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["conf"], 240)
        if src is None:
            return u.inv(tid, "bad_conf")
        mp = {}
        for p in src.split("|"):
            s = p.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_conf")
            k, v = s.split("=", 1)
            kl = k.strip().lower()
            if not kl or kl in mp:
                return u.inv(tid, "bad_conf")
            mp[kl] = v.strip().lower()
        pr = mp.get("protocol", "")
        if pr not in ("cloudflare", "route53", "duckdns", "dyndns2"):
            return u.inv(tid, "bad_conf")
        iss = []
        if mp.get("ssl", "no") != "yes":
            iss.append("ssl_off")
        if not mp.get("web", "").startswith("https://"):
            iss.append("bad_check_url")
        if mp.get("token_scope", "") != "zone_dns_edit":
            iss.append("broad_scope")
        if not mp.get("zone"):
            iss.append("no_zone")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "protocol": pr,
            "findings": iss,
            "ddn_ok": not iss,
        }

    def fn_check_dhc_lse(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["lse_n"], 1, 5000)
        v1 = u.int_in(d["syn_ok"], 0, 5000)
        v2 = u.int_in(d["dup_mac"], 0, 5000)
        v3 = u.int_in(d["drf_ip"], 0, 5000)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["bad_n"] = df
        out["syn_bps"] = pc
        out["dhc_ok"] = (df + v2 + v3) == 0
        return out

    CHECK_FNS = {
        "sec-arr-hardlink-path-audit": fn_check_arr_hlk,
        "sec-caddy-homelab-lan-tls": fn_check_cdy_tls,
        "sec-cloudflared-homelab-acl": fn_check_cfd_acl,
        "sec-ddns-ddclient-conf-lint": fn_check_ddn_cnf,
        "sec-dhcp-static-lease-sync": fn_check_dhc_lse,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "dsm_cnf": "sec-dnsmasq-conf-lint",
        "esp_slp": "sec-esphome-deep-sleep-calc",
        "esp_pin": "sec-esphome-yaml-pin-lint",
        "ev_nec": "sec-ev-home-charger-amps",
        "frg_nvr": "sec-frigate-nvr-config-lint",
    }

    def fn_check_dsm_cnf(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["conf"], 240)
        if src is None:
            return u.inv(tid, "bad_conf")

        def ip_octs(t):
            cols = t.split(".")
            if len(cols) != 4 or not all(u.digits(c) and 0 <= int(c) <= 255 for c in cols):
                return None
            return [int(c) for c in cols]

        recs = [r.strip() for r in src.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_conf")
        dn = bp = bi = rtr = False
        r_seen = r_ok = False
        psz = 0
        for r in recs:
            rl = r.lower()
            if rl == "domain-needed":
                dn = True
            elif rl == "bogus-priv":
                bp = True
            elif rl in ("bind-interfaces", "bind-dynamic"):
                bi = True
            elif rl.startswith("dhcp-option=") and ("router" in rl or rl.startswith("dhcp-option=3,")):
                rtr = True
            elif rl.startswith("dhcp-range="):
                r_seen = True
                ps = [x.strip() for x in r.split("=", 1)[1].split(",")]
                if len(ps) < 2:
                    return u.inv(tid, "bad_conf")
                a, b = ip_octs(ps[0]), ip_octs(ps[1])
                if a and b and a[0:3] == b[0:3] and b[3] >= a[3]:
                    psz = b[3] - a[3] + 1
                    r_ok = True
        if not r_seen:
            return u.inv(tid, "bad_conf")
        iss = []
        if not dn:
            iss.append("no_dom_need")
        if not bp:
            iss.append("no_bogus_prv")
        if not bi:
            iss.append("no_bind_ifc")
        if not r_ok:
            iss.append("bad_range")
        if not rtr:
            iss.append("no_router")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "pool_size": psz,
            "findings": iss,
            "dsm_ok": not iss,
        }

    def fn_check_esp_slp(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["bat_mah"], 100, 50000)
        v1 = u.int_in(d["slp_s"], 10, 86400)
        v2 = u.int_in(d["wak_s"], 1, 300)
        v3 = u.int_in(d["wak_ma"], 10, 500)
        if any(x is None for x in (v0, v1, v2, v3)):
            return u.inv(tid, "bad_input")
        cy = v2 + v1
        ch = 50 * v1 + 1000 * v2 * v3
        av = rhe(ch, cy)
        tm = rhe(1000 * v0, av)
        ds = rhe(tm, 24)
        res = {"task_id": tid, "status": "valid"}
        res["avg_ua"] = av
        res["est_day"] = ds
        res["bat_ok"] = not (ds < 30)
        return res

    def fn_check_esp_pin(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["spec"], 240)
        if src is None:
            return u.inv(tid, "bad_spec")
        mp = {}
        for p in src.split("|"):
            s = p.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_spec")
            k, v = s.split("=", 1)
            kl = k.strip().lower()
            if not kl or kl in mp:
                return u.inv(tid, "bad_spec")
            mp[kl] = v.strip()
        bd = mp.get("board", "").lower()
        if bd not in ("esp32", "esp8266") or not mp.get("pins"):
            return u.inv(tid, "bad_spec")
        st_set = {0, 2, 5, 12, 15} if bd == "esp32" else {0, 2, 15}
        fl_set = {6, 7, 8, 9, 10, 11}
        p_nums = []
        s_hit, f_hit = set(), set()
        for ent in mp["pins"].split(","):
            ent = ent.strip()
            if ":" not in ent:
                return u.inv(tid, "bad_spec")
            g = ent.split(":", 1)[1].strip().upper()
            if not g.startswith("GPIO") or not u.digits(g[4:]) or int(g[4:]) > 48:
                return u.inv(tid, "bad_spec")
            n = int(g[4:])
            p_nums.append(n)
            if n in st_set:
                s_hit.add(n)
            if bd == "esp32" and n in fl_set:
                f_hit.add(n)
        dp = sorted({x for x in p_nums if p_nums.count(x) > 1})
        iss = []
        if dp:
            iss.append("dup_gpio")
        if s_hit:
            iss.append("strapping_pin")
        if f_hit:
            iss.append("flash_pin")
        if mp.get("api_key", "").lower() != "set":
            iss.append("no_api_key")
        if mp.get("ota_pass", "").lower() != "set":
            iss.append("no_ota_pass")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "pin_count": len(p_nums),
            "dup_pins": dp,
            "strapping_pins": sorted(s_hit),
            "findings": iss,
            "pin_ok": not iss,
        }

    def fn_check_ev_nec(tid, d, u):
        def rhe(n, q):
            a, b = divmod(n, q)
            return a + 1 if 2 * b > q or (2 * b == q and (a & 1)) else a
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        v0 = u.int_in(d["pnl_a"], 60, 400)
        v1 = u.int_in(d["cnt_a"], 0, 300)
        v2 = u.int_in(d["oth_a"], 0, 300)
        v3 = u.int_in(d["evs_a"], 8, 80)
        if any(x is None for x in (v0, v1, v2, v3)):
            return u.inv(tid, "bad_input")
        lm = rhe(80 * v0, 100)
        us = v1 + v2
        av = lm - us if lm > us else 0
        out = {"task_id": tid, "status": "valid"}
        out["lim_a"] = lm
        out["ev_max"] = av
        out["nec_ok"] = av >= v3
        return out

    def fn_check_frg_nvr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["cams"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 16:
            return u.inv(tid, "bad_input")
        iss = set()
        for rec in arr:
            st = u.str_id(rec, 80)
            if st is None:
                return u.inv(tid, "bad_cam")
            ps = [x.strip() for x in st.split("|")]
            if len(ps) != 5 or not ps[0] or not all(u.digits(x) for x in ps[1:]):
                return u.inv(tid, "bad_cam")
            dw, rw, zn, rd = int(ps[1]), int(ps[2]), int(ps[3]), int(ps[4])
            if dw < 160 or rw < 320 or rd > 365:
                return u.inv(tid, "bad_cam")
            if dw >= rw or dw > 1280:
                iss.add("no_substream")
            if zn < 1:
                iss.add("no_zones")
            if not (1 <= rd <= 30):
                iss.add("bad_retain")
        fl = sorted(iss)
        return {
            "task_id": tid,
            "status": "valid",
            "cam_count": len(arr),
            "findings": fl,
            "frg_ok": not fl,
        }

    CHECK_FNS = {
        "sec-dnsmasq-conf-lint": fn_check_dsm_cnf,
        "sec-esphome-deep-sleep-calc": fn_check_esp_slp,
        "sec-esphome-yaml-pin-lint": fn_check_esp_pin,
        "sec-ev-home-charger-amps": fn_check_ev_nec,
        "sec-frigate-nvr-config-lint": fn_check_frg_nvr,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Personal device & backup destination JSON to 3-2-1 rule compliance card": "backup-321-rule-audit",
  "Plain-English smart-home rule to valid Home Assistant automation YAML": "home-assistant-yaml",
  "Home appliances & seasonal intervals to recurring maintenance .ics pack": "home-maint-ics-pack",
  "Device inventory + subnets to collision-free static IP & VLAN table": "homelab-ip-vlan-map",
  "GPU VRAM + GGUF model specs to verified llama-server flags & KV budget": "local-llm-flags-lint",
  "IoT sensor spec to hierarchical MQTT topics & JSON payload schema": "mqtt-topic-schema",
  "Drive sizes + RAID/ZFS topology (RAIDZ1/2/mirror) to exact TiB usable": "nas-raid-usable-capacity",
  "Local folders + 3-2-1 backup rules to verified rclone filter & schedule": "rclone-backup-manifest",
  "AdGuardHome.yaml to DoH/DoT upstream & bind port lint": "sec-adguard-home-yaml-lint",
  "Amateur radio APRS-IS iGate config to callsign & filter lint": "sec-aprs-igate-filter-lint",
  "Radarr/Sonarr/qBittorrent Compose mounts to hardlink proof": "sec-arr-hardlink-path-audit",
  "Homelab Caddyfile (*.home.arpa / DNS-01) to LAN-only TLS lint": "sec-caddy-homelab-lan-tls",
  "Cloudflare Tunnel + Access policy JSON to admin-app auth check": "sec-cloudflared-homelab-acl",
  "ddclient.conf / DDNS YAML to token scope & check-URL lint": "sec-ddns-ddclient-conf-lint",
  "Router DHCP static leases + local DNS hosts to conflict sync": "sec-dhcp-static-lease-sync",
  "/etc/dnsmasq.conf to dhcp-range, bogus-priv & option lint": "sec-dnsmasq-conf-lint",
  "ESPHome deep-sleep interval, WiFi awake ms & battery to days": "sec-esphome-deep-sleep-calc",
  "ESPHome device YAML to GPIO conflict, strapping & API key lint": "sec-esphome-yaml-pin-lint",
  "Main panel breaker amps + continuous loads to NEC 80% EVSE amp": "sec-ev-home-charger-amps",
  "Frigate NVR config.yml to stream split, zones & retention lint": "sec-frigate-nvr-config-lint"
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
