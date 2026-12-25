#!/usr/bin/env python3
"""Clean-room independent verifier for sec-local-ca-step-ca-lint."""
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
  "sec-local-ca-step-ca-lint": "sec-local-ca-step-ca-lint",
  "sec-local-git-mirror-sync": "sec-local-git-mirror-sync",
  "sec-local-rss-freshrss-opml": "sec-local-rss-freshrss-opml",
  "sec-matter-thread-border-chk": "sec-matter-thread-border-chk",
  "sec-mdns-avahi-reflector": "sec-mdns-avahi-reflector",
  "sec-mergerfs-snapraid-conf": "sec-mergerfs-snapraid-conf",
  "sec-meshtastic-node-config": "sec-meshtastic-node-config",
  "sec-mikrotik-routeros-lint": "sec-mikrotik-routeros-lint",
  "sec-mqtt-acl-mosquitto-lint": "sec-mqtt-acl-mosquitto-lint",
  "sec-mqtt-retained-stale-audit": "sec-mqtt-retained-stale-audit",
  "sec-nextcloud-cron-redis-chk": "sec-nextcloud-cron-redis-chk",
  "sec-nginx-proxy-manager-map": "sec-nginx-proxy-manager-map",
  "sec-node-red-flow-audit": "sec-node-red-flow-audit",
  "sec-ntp-local-stratum1": "sec-ntp-local-stratum1",
  "sec-nut-ups-shutdown-plan": "sec-nut-ups-shutdown-plan",
  "sec-openwrt-uci-firewall": "sec-openwrt-uci-firewall",
  "sec-opnsense-pfsense-rules": "sec-opnsense-pfsense-rules",
  "sec-pi-sbc-eeprom-boot-cfg": "sec-pi-sbc-eeprom-boot-cfg",
  "sec-pihole-regex-allow-lint": "sec-pihole-regex-allow-lint",
  "sec-pihole-unbound-dns-lint": "sec-pihole-unbound-dns-lint"
}
REQ_FIELDS = {
  "sec-local-ca-step-ca-lint": [
    "ca_cfg"
  ],
  "sec-local-git-mirror-sync": [
    "mirrors"
  ],
  "sec-local-rss-freshrss-opml": [
    "opml"
  ],
  "sec-matter-thread-border-chk": [
    "nodes"
  ],
  "sec-mdns-avahi-reflector": [
    "conf",
    "wan_ifaces"
  ],
  "sec-mergerfs-snapraid-conf": [
    "snapraid",
    "fstab"
  ],
  "sec-meshtastic-node-config": [
    "nodes"
  ],
  "sec-mikrotik-routeros-lint": [
    "rsc"
  ],
  "sec-mqtt-acl-mosquitto-lint": [
    "conf",
    "acl"
  ],
  "sec-mqtt-retained-stale-audit": [
    "msg_n",
    "cur_ok",
    "stl_n",
    "bad_js"
  ],
  "sec-nextcloud-cron-redis-chk": [
    "conf"
  ],
  "sec-nginx-proxy-manager-map": [
    "hosts"
  ],
  "sec-node-red-flow-audit": [
    "nod_n",
    "wir_ok",
    "dng_n",
    "crd_n"
  ],
  "sec-ntp-local-stratum1": [
    "conf"
  ],
  "sec-nut-ups-shutdown-plan": [
    "ups",
    "hosts"
  ],
  "sec-openwrt-uci-firewall": [
    "uci"
  ],
  "sec-opnsense-pfsense-rules": [
    "rul_n",
    "iso_ok",
    "iot_lan",
    "any_n"
  ],
  "sec-pi-sbc-eeprom-boot-cfg": [
    "boot_cfg"
  ],
  "sec-pihole-regex-allow-lint": [
    "patterns"
  ],
  "sec-pihole-unbound-dns-lint": [
    "conf"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-local-ca-step-ca-lint": [
    "ca_cfg"
  ],
  "sec-local-git-mirror-sync": [
    "mirrors"
  ],
  "sec-local-rss-freshrss-opml": [
    "opml"
  ],
  "sec-matter-thread-border-chk": [
    "nodes"
  ],
  "sec-mdns-avahi-reflector": [
    "conf",
    "wan_ifaces"
  ],
  "sec-mergerfs-snapraid-conf": [
    "fstab",
    "snapraid"
  ],
  "sec-meshtastic-node-config": [
    "nodes"
  ],
  "sec-mikrotik-routeros-lint": [
    "rsc"
  ],
  "sec-mqtt-acl-mosquitto-lint": [
    "acl",
    "conf"
  ],
  "sec-mqtt-retained-stale-audit": [
    "bad_js",
    "cur_ok",
    "msg_n",
    "stl_n"
  ],
  "sec-nextcloud-cron-redis-chk": [
    "conf"
  ],
  "sec-nginx-proxy-manager-map": [
    "hosts"
  ],
  "sec-node-red-flow-audit": [
    "crd_n",
    "dng_n",
    "nod_n",
    "wir_ok"
  ],
  "sec-ntp-local-stratum1": [
    "conf"
  ],
  "sec-nut-ups-shutdown-plan": [
    "hosts",
    "ups"
  ],
  "sec-openwrt-uci-firewall": [
    "uci"
  ],
  "sec-opnsense-pfsense-rules": [
    "any_n",
    "iot_lan",
    "iso_ok",
    "rul_n"
  ],
  "sec-pi-sbc-eeprom-boot-cfg": [
    "boot_cfg"
  ],
  "sec-pihole-regex-allow-lint": [
    "patterns"
  ],
  "sec-pihole-unbound-dns-lint": [
    "conf"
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
        "stp_ca": "sec-local-ca-step-ca-lint",
        "git_mir": "sec-local-git-mirror-sync",
        "rss_opm": "sec-local-rss-freshrss-opml",
        "mtr_brd": "sec-matter-thread-border-chk",
        "avh_rfl": "sec-mdns-avahi-reflector",
    }

    def fn_check_stp_ca(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        txt = u.str_id(d["ca_cfg"], 300)
        if txt is None:
            return u.inv(tid, "bad_input")
        parts = txt.split("|")
        if len(parts) < 1 or len(parts) > 12:
            return u.inv(tid, "bad_input")
        cfg = {}
        ok_keys = ("root", "crt", "key", "acme", "min_h", "def_h", "max_h", "tls_min")
        for item in parts:
            s = item.strip()
            eq = s.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            key = s[:eq].strip().lower()
            val = s[eq + 1:].strip()
            if key not in ok_keys or key in cfg or not val:
                return u.inv(tid, "bad_input")
            cfg[key] = val
        for rk in ("root", "crt", "key", "acme", "min_h", "def_h", "max_h"):
            if rk not in cfg:
                return u.inv(tid, "bad_input")
        for path_k in ("root", "crt", "key"):
            p = cfg[path_k]
            if ".." in p:
                return u.inv(tid, "bad_input")
            for c in p:
                if not (c.isascii() and (c.isalnum() or c in "._/-")):
                    return u.inv(tid, "bad_input")
        if cfg["acme"] not in ("0", "1"):
            return u.inv(tid, "bad_input")
        tls_v = cfg.get("tls_min", "1.2")
        if tls_v not in ("1.0", "1.1", "1.2", "1.3"):
            return u.inv(tid, "bad_input")
        lo_h = u.csv_int(cfg["min_h"], 1, 8760)
        df_h = u.csv_int(cfg["def_h"], 1, 8760)
        hi_h = u.csv_int(cfg["max_h"], 1, 8760)
        if lo_h is None or df_h is None or hi_h is None or hi_h < lo_h:
            return u.inv(tid, "bad_input")
        issues = []
        if cfg["root"] == cfg["crt"]:
            issues.append("root_eq_crt")
        if cfg["acme"] == "0":
            issues.append("acme_disabled")
        if not (lo_h <= df_h <= hi_h):
            issues.append("def_out_of_bounds")
        if hi_h > 2160:
            issues.append("max_over_90d")
        if tls_v in ("1.0", "1.1"):
            issues.append("weak_tls")
        issues.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "acme_enabled": cfg["acme"] == "1",
            "span_h": hi_h - lo_h,
            "findings": issues,
            "ca_ok": not issues,
        }

    def fn_check_git_mir(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["mirrors"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        repos = set()
        u_bad = []
        i_bad = []
        w_list = []
        n = 0
        for row in txt.split("|"):
            ps = row.strip().split(";")
            if len(ps) != 5:
                return u.inv(tid, "bad_input")
            rp, ur, mins_s, au, pr = (x.strip() for x in ps)
            mins = u.csv_int(mins_s, 1, 10080)
            if not rp or rp in repos or not ur or " " in ur or "://" not in ur or mins is None:
                return u.inv(tid, "bad_input")
            if au not in ("none", "token", "ssh") or pr not in ("0", "1"):
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-.") for c in rp):
                return u.inv(tid, "bad_input")
            repos.add(rp)
            n += 1
            idx = ur.find("://")
            sch = ur[:idx]
            after = ur[idx + 3:]
            sl = after.find("/")
            hostp = after[:sl] if sl >= 0 else after
            if sch not in ("https", "ssh") or "@" in hostp or not hostp:
                u_bad.append(rp)
            if mins < 10 or mins > 1440:
                i_bad.append(rp)
            if au == "none":
                w_list.append(f"{rp}:no_auth")
            if pr == "0":
                w_list.append(f"{rp}:no_prune")
        if n < 1:
            return u.inv(tid, "bad_input")
        u_bad.sort()
        i_bad.sort()
        w_list.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "repo_count": n,
            "insecure_urls": u_bad,
            "bad_intervals": i_bad,
            "config_warnings": w_list,
            "mirror_ok": not (u_bad or i_bad or w_list),
        }

    def fn_check_rss_opm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["opml"], 240)
        if src is None or "<opml" not in src or "</opml>" not in src:
            return u.inv(tid, "bad_opml")
        found = []
        idx = 0
        while True:
            s = src.find("<outline", idx)
            if s < 0:
                break
            e = src.find(">", s)
            if e < 0:
                return u.inv(tid, "bad_opml")
            tag = src[s:e]
            idx = e + 1
            p = tag.lower().find("xmlurl=")
            if p < 0:
                continue
            p += 7
            if p >= len(tag) or tag[p] not in "'\"":
                return u.inv(tid, "bad_opml")
            q = tag[p]
            end = tag.find(q, p + 1)
            if end < 0:
                return u.inv(tid, "bad_opml")
            val = tag[p + 1:end].strip().lower()
            if val:
                found.append(val)
        if not found:
            return u.inv(tid, "bad_opml")
        uniq = set(found)
        dups = sorted(x for x in uniq if found.count(x) > 1)
        bad = sorted(x for x in uniq if not x.startswith("https://"))
        return {
            "task_id": tid,
            "status": "valid",
            "total_feeds": len(found),
            "unique_feeds": len(uniq),
            "dup_urls": dups,
            "insecure_urls": bad,
            "opm_ok": len(dups) == 0 and len(bad) == 0,
        }

    def fn_check_mtr_brd(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["nodes"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        recs = []
        names = set()
        base_ch = -1
        for item in txt.split("|"):
            ps = item.strip().split(";")
            if len(ps) != 5:
                return u.inv(tid, "bad_input")
            nd, rl, v6, md, ch_s = (x.strip() for x in ps)
            ch = u.csv_int(ch_s, 11, 26)
            if not nd or nd in names or rl not in ("border", "router", "end") or v6 not in ("ula", "gua", "none") or md not in ("0", "1") or ch is None:
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-") for c in nd):
                return u.inv(tid, "bad_input")
            names.add(nd)
            if rl == "border" and base_ch < 0:
                base_ch = ch
            recs.append((nd, rl, v6, md, ch))
        if not recs:
            return u.inv(tid, "bad_input")
        if base_ch < 0:
            base_ch = recs[0][4]
        b_n = 0
        no_v6 = []
        no_m = []
        bad_c = []
        for nd, rl, v6, md, ch in recs:
            if rl == "border":
                b_n += 1
                if v6 == "none":
                    no_v6.append(nd)
                if md != "1":
                    no_m.append(nd)
            if ch != base_ch:
                bad_c.append(nd)
        no_v6.sort()
        no_m.sort()
        bad_c.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "node_count": len(recs),
            "border_count": b_n,
            "missing_ipv6": no_v6,
            "no_mdns": no_m,
            "channel_mismatch": bad_c,
            "thread_ok": b_n > 0 and not (no_v6 or no_m or bad_c),
        }

    def fn_check_avh_rfl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["conf"], 220)
        wlist = d["wan_ifaces"]
        if raw is None or type(wlist) is not list or len(wlist) == 0 or len(wlist) > 20 or not all(u.str_id(x, 30) is not None for x in wlist):
            return u.inv(tid, "bad_input")
        cfg = {}
        for item in raw.split("|"):
            s = item.strip()
            if not s:
                continue
            if "=" not in s:
                return u.inv(tid, "bad_conf")
            k, v = s.split("=", 1)
            cfg[k.strip().lower()] = v.strip().lower()
        rf = cfg.get("enable-reflector", "")
        if rf not in ("yes", "no"):
            return u.inv(tid, "bad_conf")
        on = (rf == "yes")
        al = {x.strip() for x in cfg.get("allow-interfaces", "").split(",") if x.strip()}
        dn = {x.strip() for x in cfg.get("deny-interfaces", "").split(",") if x.strip()}
        ws = {x.lower() for x in wlist}
        lk = []
        if on:
            lk = sorted((ws & al) - dn) if al else sorted(ws - dn)
        return {
            "task_id": tid,
            "status": "valid",
            "reflector_on": on,
            "leaked_wan": lk,
            "avh_ok": not lk,
        }

    CHECK_FNS = {
        "sec-local-ca-step-ca-lint": fn_check_stp_ca,
        "sec-local-git-mirror-sync": fn_check_git_mir,
        "sec-local-rss-freshrss-opml": fn_check_rss_opm,
        "sec-matter-thread-border-chk": fn_check_mtr_brd,
        "sec-mdns-avahi-reflector": fn_check_avh_rfl,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "snp_mfs": "sec-mergerfs-snapraid-conf",
        "msh_nod": "sec-meshtastic-node-config",
        "mkt_ros": "sec-mikrotik-routeros-lint",
        "msq_acl": "sec-mqtt-acl-mosquitto-lint",
        "mqt_ret": "sec-mqtt-retained-stale-audit",
    }

    def fn_check_snp_mfs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s_raw = u.str_id(d["snapraid"], 240)
        f_raw = u.str_id(d["fstab"], 200)
        if s_raw is None or f_raw is None:
            return u.inv(tid, "bad_input")
        pdirs = []
        cc = dc = 0
        for item in s_raw.split("|"):
            seg = item.strip()
            if not seg or "=" not in seg:
                return u.inv(tid, "bad_conf")
            k, v = seg.split("=", 1)
            kl, vs = k.strip().lower(), v.strip()
            if not vs:
                return u.inv(tid, "bad_conf")
            if kl == "parity" or kl.endswith("-parity"):
                pdirs.append(vs.rsplit("/", 1)[0].rstrip("/"))
            elif kl == "content":
                cc += 1
            elif kl.startswith("data "):
                dc += 1
        ws = f_raw.split()
        if len(ws) < 3 or "mergerfs" not in ws[2].lower():
            return u.inv(tid, "bad_fstab")
        srcs = {x.rstrip("/") for x in ws[0].split(":") if x}
        iss = []
        if not pdirs:
            iss.append("missing_parity")
        if dc == 0:
            iss.append("no_data_disks")
        if cc < len(pdirs) + 1:
            iss.append("low_content_copies")
        if any(p in srcs for p in pdirs):
            iss.append("parity_in_pool")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "parity_count": len(pdirs),
            "content_count": cc,
            "data_count": dc,
            "findings": iss,
            "snp_ok": not iss,
        }

    def fn_check_msh_nod(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["nodes"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        ok_reg = ("US", "EU_868", "EU_433", "AU_915", "NZ_865", "JP", "KR", "TW", "IN", "UNSET")
        ok_psk = ("default", "short", "aes128", "aes256")
        ok_role = ("client", "router", "repeater")
        names = set()
        u_r = []
        b_h = []
        w_p = []
        n = 0
        for row in txt.split("|"):
            ps = row.strip().split(";")
            if len(ps) != 5:
                return u.inv(tid, "bad_input")
            nd, rg, hp_s, pk, rl = (x.strip() for x in ps)
            hp = u.csv_int(hp_s, 0, 7)
            if not nd or nd in names or rg not in ok_reg or hp is None or pk not in ok_psk or rl not in ok_role:
                return u.inv(tid, "bad_input")
            if any(not (c.isalnum() or c in "_-") for c in nd):
                return u.inv(tid, "bad_input")
            names.add(nd)
            n += 1
            if rg == "UNSET":
                u_r.append(nd)
            if not (1 <= hp <= 3):
                b_h.append(nd)
            if pk == "default" or pk == "short":
                w_p.append(nd)
        if n < 1:
            return u.inv(tid, "bad_input")
        u_r.sort()
        b_h.sort()
        w_p.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "node_count": n,
            "unset_regions": u_r,
            "bad_hops": b_h,
            "weak_psks": w_p,
            "mesh_ok": not (u_r or b_h or w_p),
        }

    def fn_check_mkt_ros(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        script = u.str_id(d["rsc"], 360)
        if script is None:
            return u.inv(tid, "bad_input")
        lines = [x.strip() for x in script.split("|")]
        if len(lines) < 1 or len(lines) > 20:
            return u.inv(tid, "bad_input")
        svcs_all = ("telnet", "ftp", "www", "www-ssl", "ssh", "api", "api-ssl", "winbox")
        svcs_bad = ("telnet", "ftp", "www", "api")
        states_ok = ("established", "related", "untracked", "invalid", "new")
        f_cnt = 0
        wan_drop_seen = False
        exposed_svcs = set()
        open_ports = set()
        for ln in lines:
            if not ln:
                return u.inv(tid, "bad_input")
            if ln.startswith("/ip firewall filter add "):
                args = ln[len("/ip firewall filter add "):].split()
                if len(args) < 2:
                    return u.inv(tid, "bad_input")
                props = {}
                for tok in args:
                    eq = tok.find("=")
                    if eq <= 0 or eq == len(tok) - 1:
                        return u.inv(tid, "bad_input")
                    ak, av = tok[:eq], tok[eq + 1:]
                    if ak not in ("chain", "action", "in-interface-list", "dst-port", "connection-state") or ak in props:
                        return u.inv(tid, "bad_input")
                    props[ak] = av
                chain = props.get("chain")
                action = props.get("action")
                if chain not in ("input", "forward", "output") or action not in ("accept", "drop", "reject", "fasttrack-connection"):
                    return u.inv(tid, "bad_input")
                if "in-interface-list" in props:
                    if not all(c.isascii() and (c.isalnum() or c in "_-") for c in props["in-interface-list"]):
                        return u.inv(tid, "bad_input")
                plist = []
                if "dst-port" in props:
                    for pstr in props["dst-port"].split(","):
                        pnum = u.csv_int(pstr, 1, 65535)
                        if pnum is None:
                            return u.inv(tid, "bad_input")
                        plist.append(str(pnum))
                if "connection-state" in props:
                    for st_tok in props["connection-state"].split(","):
                        if st_tok not in states_ok:
                            return u.inv(tid, "bad_input")
                f_cnt += 1
                if chain == "input" and action in ("drop", "reject"):
                    if props.get("in-interface-list") == "WAN" or ("in-interface-list" not in props and "dst-port" not in props):
                        wan_drop_seen = True
                if chain == "input" and action == "accept" and props.get("in-interface-list") == "WAN":
                    open_ports.update(plist)
            elif ln.startswith("/ip service set "):
                parts = ln[len("/ip service set "):].split()
                if len(parts) != 2:
                    return u.inv(tid, "bad_input")
                svc_name, flag = parts[0], parts[1]
                if svc_name not in svcs_all or flag not in ("disabled=yes", "disabled=no"):
                    return u.inv(tid, "bad_input")
                if flag == "disabled=no" and svc_name in svcs_bad:
                    exposed_svcs.add(svc_name)
            else:
                return u.inv(tid, "bad_input")
        if f_cnt < 1:
            return u.inv(tid, "bad_input")
        issues = []
        if not wan_drop_seen:
            issues.append("missing_wan_input_drop")
        issues.extend("insecure_svc:" + x for x in exposed_svcs)
        issues.extend("wan_open_port:" + x for x in open_ports)
        issues.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "filter_count": f_cnt,
            "has_wan_input_drop": wan_drop_seen,
            "findings": issues,
            "ros_ok": not issues,
        }

    def fn_check_msq_acl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        c_raw = u.str_id(d["conf"], 200)
        a_raw = u.str_id(d["acl"], 220)
        if c_raw is None or a_raw is None:
            return u.inv(tid, "bad_input")
        cfg = {}
        for p in c_raw.split("|"):
            s = p.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_conf")
            k, v = s.split("=", 1)
            cfg[k.strip().lower()] = v.strip().lower()
        if cfg.get("allow_anonymous") not in ("true", "false"):
            return u.inv(tid, "bad_conf")
        rc = 0
        rw = False
        for r in a_raw.split("|"):
            ws = r.strip().split()
            if not ws:
                continue
            if ws[0].lower() in ("topic", "pattern"):
                if len(ws) < 2:
                    return u.inv(tid, "bad_acl")
                rc += 1
                if ws[-1] == "#":
                    rw = True
        if rc == 0:
            return u.inv(tid, "bad_acl")
        iss = []
        if cfg["allow_anonymous"] == "true":
            iss.append("anon_allowed")
        if not cfg.get("password_file"):
            iss.append("no_pwfile")
        if not cfg.get("tls_port") and not cfg.get("certfile"):
            iss.append("no_tls")
        if rw:
            iss.append("root_wild_acl")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "acl_rules": rc,
            "findings": iss,
            "acl_ok": not iss,
        }

    def fn_check_mqt_ret(tid, d, u):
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
        v0 = u.int_in(d["msg_n"], 1, 100000)
        v1 = u.int_in(d["cur_ok"], 0, 100000)
        v2 = u.int_in(d["stl_n"], 0, 100000)
        v3 = u.int_in(d["bad_js"], 0, 100000)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["old_n"] = df
        out["cur_bps"] = pc
        out["ret_ok"] = (df + v2 + v3) == 0
        return out

    CHECK_FNS = {
        "sec-mergerfs-snapraid-conf": fn_check_snp_mfs,
        "sec-meshtastic-node-config": fn_check_msh_nod,
        "sec-mikrotik-routeros-lint": fn_check_mkt_ros,
        "sec-mqtt-acl-mosquitto-lint": fn_check_msq_acl,
        "sec-mqtt-retained-stale-audit": fn_check_mqt_ret,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "nxc_crn": "sec-nextcloud-cron-redis-chk",
        "npm_map": "sec-nginx-proxy-manager-map",
        "nrd_flw": "sec-node-red-flow-audit",
        "ntp_st1": "sec-ntp-local-stratum1",
        "nut_ups": "sec-nut-ups-shutdown-plan",
    }

    def fn_check_nxc_crn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        src = u.str_id(d["conf"], 220)
        if src is None:
            return u.inv(tid, "bad_conf")
        mp = {}
        for p in src.split("|"):
            s = p.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_conf")
            k, v = s.split("=", 1)
            mp[k.strip().lower()] = v.strip().lower()
        mode = mp.get("cron_mode", "")
        if mode not in ("cron", "ajax", "webcron"):
            return u.inv(tid, "bad_conf")
        iss = []
        if mode != "cron":
            iss.append("non_sys_cron")
        if mp.get("memcache_local", "none") in ("", "none"):
            iss.append("no_local_cache")
        if mp.get("memcache_locking", "none") != "redis" or mp.get("redis_service", "false") != "true":
            iss.append("no_redis_lock")
        if mp.get("redis_pass", "false") != "true":
            iss.append("redis_no_auth")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "cron_mode": mode,
            "findings": iss,
            "nxc_ok": not iss,
        }

    def fn_check_npm_map(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_shape")
        raw = u.str_id(d["hosts"], 360)
        if raw is None:
            return u.inv(tid, "bad_input")
        recs = raw.split("|")
        if len(recs) < 1 or len(recs) > 20:
            return u.inv(tid, "bad_input")
        names = set()
        wan_n = 0
        soon = []
        issues = []
        for rec in recs:
            fields = [x.strip() for x in rec.strip().split(";")]
            if len(fields) != 5:
                return u.inv(tid, "bad_input")
            host, zone, proto, f_ssl, rem_s = fields
            if len(host) < 1 or len(host) > 80 or host in names or "." not in host or host[0] == "." or host[-1] == "." or ".." in host:
                return u.inv(tid, "bad_input")
            for c in host:
                if not (("a" <= c <= "z") or ("0" <= c <= "9") or c in ".-"):
                    return u.inv(tid, "bad_input")
            if zone not in ("lan", "wan") or proto not in ("http", "https") or f_ssl not in ("0", "1"):
                return u.inv(tid, "bad_input")
            rem = u.csv_int(rem_s, -365, 3650)
            if rem is None:
                return u.inv(tid, "bad_input")
            names.add(host)
            if zone == "wan":
                wan_n += 1
                issues.append(f"{host}:wan_exposed")
            if proto == "http":
                issues.append(f"{host}:http_only")
            else:
                if f_ssl == "0":
                    issues.append(f"{host}:no_force_ssl")
                if rem <= 0:
                    soon.append(host)
                    issues.append(f"{host}:cert_expired")
                elif rem <= 14:
                    soon.append(host)
                    issues.append(f"{host}:cert_expiring")
        soon.sort()
        issues.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "host_count": len(names),
            "wan_count": wan_n,
            "expiring_hosts": soon,
            "tls_findings": issues,
            "npm_ok": not issues,
        }

    def fn_check_nrd_flw(tid, d, u):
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
        v0 = u.int_in(d["nod_n"], 1, 5000)
        v1 = u.int_in(d["wir_ok"], 0, 5000)
        v2 = u.int_in(d["dng_n"], 0, 5000)
        v3 = u.int_in(d["crd_n"], 0, 5000)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["bad_n"] = df
        out["wir_bps"] = pc
        out["nrd_ok"] = (df + v2 + v3) == 0
        return out

    def fn_check_ntp_st1(tid, d, u):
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
        recs = [r.strip() for r in src.split("|") if r.strip()]
        if not recs:
            return u.inv(tid, "bad_conf")
        rc = 0
        pps = gps = wan = False
        nets = []
        for r in recs:
            ws = r.split()
            head = ws[0].lower()
            if head == "refclock":
                if len(ws) < 3:
                    return u.inv(tid, "bad_conf")
                rc += 1
                ru = r.upper()
                pps = pps or ("PPS" in ru)
                gps = gps or ("SHM" in ru or "GPS" in ru or "SOCK" in ru)
            elif head == "allow":
                nt = ws[1] if len(ws) > 1 else "all"
                nets.append(nt)
                if nt.lower() in ("all", "0.0.0.0/0", "::/0"):
                    wan = True
        if rc == 0 and not nets:
            return u.inv(tid, "bad_conf")
        lan_p = ("10.", "192.168.", "172.16.", "172.17.", "172.18.", "172.19.", "172.2", "172.30.", "172.31.")
        lan = any(n.startswith(lan_p) for n in nets)
        iss = []
        if not pps:
            iss.append("no_pps")
        if not gps:
            iss.append("no_gps")
        if wan:
            iss.append("open_wan")
        if not lan:
            iss.append("no_lan_allow")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "refclock_count": rc,
            "allow_count": len(nets),
            "has_lan_allow": lan,
            "findings": iss,
            "ntp_ok": not iss,
        }

    def fn_check_nut_ups(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        u_raw = u.str_id(d["ups"], 180)
        hlist = d["hosts"]
        if u_raw is None or type(hlist) is not list or len(hlist) == 0 or len(hlist) > 20:
            return u.inv(tid, "bad_input")
        ump = {}
        for p in u_raw.split("|"):
            if "=" not in p:
                return u.inv(tid, "bad_ups")
            k, v = p.split("=", 1)
            ump[k.strip().lower()] = v.strip()
        a, b, c = ump.get("runtime_s", ""), ump.get("lowbatt_pct", ""), ump.get("reserve_s", "")
        if not (u.digits(a) and u.digits(b) and u.digits(c)):
            return u.inv(tid, "bad_ups")
        rt, lb, rsv = int(a), int(b), int(c)
        if rt < 60 or rt > 36000 or lb < 5 or lb > 80 or rsv < 0 or rsv > 600:
            return u.inv(tid, "bad_ups")
        use_s = u.div_he(rt * (100 - lb), 100)
        hi = 0
        bad_h = []
        for rec in hlist:
            st = u.str_id(rec, 80)
            if st is None:
                return u.inv(tid, "bad_host")
            ps = st.split("|")
            if len(ps) != 3 or not ps[0].strip() or not u.digits(ps[1].strip()) or not u.digits(ps[2].strip()):
                return u.inv(tid, "bad_host")
            tot = int(ps[1].strip()) + int(ps[2].strip())
            if tot > hi:
                hi = tot
            if tot + rsv > use_s:
                bad_h.append(ps[0].strip())
        bad_h.sort()
        slk = use_s - hi
        return {
            "task_id": tid,
            "status": "valid",
            "usable_s": use_s,
            "max_finish_s": hi,
            "slack_s": slk,
            "over_budget_hosts": bad_h,
            "nut_ok": slk >= rsv,
        }

    CHECK_FNS = {
        "sec-nextcloud-cron-redis-chk": fn_check_nxc_crn,
        "sec-nginx-proxy-manager-map": fn_check_npm_map,
        "sec-node-red-flow-audit": fn_check_nrd_flw,
        "sec-ntp-local-stratum1": fn_check_ntp_st1,
        "sec-nut-ups-shutdown-plan": fn_check_nut_ups,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "owt_uci": "sec-openwrt-uci-firewall",
        "opn_pfs": "sec-opnsense-pfsense-rules",
        "pi_eep": "sec-pi-sbc-eeprom-boot-cfg",
        "pih_rgx": "sec-pihole-regex-allow-lint",
        "pih_unb": "sec-pihole-unbound-dns-lint",
    }

    def fn_check_owt_uci(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["uci"], 220)
        if txt is None:
            return u.inv(tid, "bad_input")
        ok_pol = ("ACCEPT", "REJECT", "DROP")
        ok_qd = ("cake", "fq_codel", "pfifo_fast")
        z_seen = set()
        s_seen = set()
        wf = []
        sf = []
        for tok in txt.split("|"):
            t = tok.strip()
            eq = t.find("=")
            if eq <= 0:
                return u.inv(tid, "bad_input")
            k, v = t[:eq].strip(), t[eq + 1:].strip()
            if k == "zone":
                ps = v.split(":")
                if len(ps) != 4:
                    return u.inv(tid, "bad_input")
                zn, ip, fw, mq = (x.strip() for x in ps)
                if not zn or zn in z_seen or ip not in ok_pol or fw not in ok_pol or mq not in ("0", "1"):
                    return u.inv(tid, "bad_input")
                if any(not (c.isalnum() or c in "_-") for c in zn):
                    return u.inv(tid, "bad_input")
                z_seen.add(zn)
                if zn == "wan":
                    if ip == "ACCEPT":
                        wf.append("wan:input_accept")
                    if fw == "ACCEPT":
                        wf.append("wan:forward_accept")
                    if mq != "1":
                        wf.append("wan:no_masq")
            elif k == "sqm":
                ps = v.split(":")
                if len(ps) != 4:
                    return u.inv(tid, "bad_input")
                ifn, qd, ds, us = (x.strip() for x in ps)
                dv = u.csv_int(ds, 0, 10000000)
                uv = u.csv_int(us, 0, 10000000)
                if not ifn or ifn in s_seen or qd not in ok_qd or dv is None or uv is None:
                    return u.inv(tid, "bad_input")
                if any(not (c.isalnum() or c in "_-.") for c in ifn):
                    return u.inv(tid, "bad_input")
                s_seen.add(ifn)
                if qd == "pfifo_fast":
                    sf.append(f"{ifn}:bad_qdisc")
                if dv < 1 or uv < 1:
                    sf.append(f"{ifn}:zero_rate")
            else:
                return u.inv(tid, "bad_input")
        if not z_seen:
            return u.inv(tid, "bad_input")
        wf.sort()
        sf.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "zone_count": len(z_seen),
            "sqm_count": len(s_seen),
            "wan_findings": wf,
            "sqm_findings": sf,
            "uci_ok": len(s_seen) > 0 and not (wf or sf),
        }

    def fn_check_opn_pfs(tid, d, u):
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
        v0 = u.int_in(d["rul_n"], 1, 5000)
        v1 = u.int_in(d["iso_ok"], 0, 5000)
        v2 = u.int_in(d["iot_lan"], 0, 5000)
        v3 = u.int_in(d["any_n"], 0, 5000)
        if any(x is None for x in (v0, v1, v2, v3)) or v1 > v0:
            return u.inv(tid, "bad_input")
        df = v0 - v1
        pc = rhe(v1 * 10000, v0)
        out = {"task_id": tid, "status": "valid"}
        out["leak_n"] = df
        out["iso_bps"] = pc
        out["opn_ok"] = (df + v2 + v3) == 0
        return out

    def fn_check_pi_eep(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        txt = u.str_id(d["boot_cfg"], 220)
        if txt is None or ".." in txt:
            return u.inv(tid, "bad_input")
        cfg_m = {}
        cmd_l = []
        for item in txt.split("|"):
            t = item.strip()
            cl = t.find(":")
            if cl <= 0:
                return u.inv(tid, "bad_input")
            sec, val = t[:cl].strip(), t[cl + 1:].strip()
            if not val or " " in val:
                return u.inv(tid, "bad_input")
            if sec == "cfg":
                eq = val.find("=")
                if eq <= 0:
                    return u.inv(tid, "bad_input")
                k, v = val[:eq].strip(), val[eq + 1:].strip()
                if not k or not v or any(not (c.isalnum() or c in "_-") for c in k):
                    return u.inv(tid, "bad_input")
                cfg_m[k] = v
            elif sec == "cmd":
                cmd_l.append(val)
            else:
                return u.inv(tid, "bad_input")
        if len(cfg_m) + len(cmd_l) == 0:
            return u.inv(tid, "bad_input")
        iss = []
        if "pciex1_gen" in cfg_m:
            pv = u.csv_int(cfg_m["pciex1_gen"], 0, 9)
            if pv is None or not (1 <= pv <= 3):
                iss.append("bad_pcie_gen")
        if cfg_m.get("usb_max_current_enable", "") != "1":
            iss.append("missing_usb_power")
        if cfg_m.get("arm_64bit", "") != "1":
            iss.append("not_64bit")
        root_ok = any(
            c[:5] == "root=" and len(c[5:]) > 6 and (c[5:].startswith("PARTUUID=") or c[5:].startswith("UUID=") or c[5:].startswith("/dev/"))
            for c in cmd_l
        )
        if not root_ok:
            iss.append("missing_root")
        if "rootwait" not in cmd_l:
            iss.append("missing_rootwait")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "cfg_count": len(cfg_m),
            "cmd_count": len(cmd_l),
            "findings": iss,
            "pi_ok": not iss,
        }

    def fn_check_pih_rgx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        arr = d["patterns"]
        if type(arr) is not list or len(arr) == 0 or len(arr) > 20:
            return u.inv(tid, "bad_input")
        broad_s = {".*", ".+", "^.*$", "^.+$", "com$", "net$", "org$", "\\.com$", "\\.net$", "\\.org$"}
        bad_syn, bad_ov = set(), set()
        for rec in arr:
            st = u.str_id(rec, 100)
            if st is None or "|" not in st:
                return u.inv(tid, "bad_pat")
            md, rx = st.split("|", 1)
            md = md.strip().lower()
            if md not in ("block", "allow") or not rx:
                return u.inv(tid, "bad_pat")
            bal = 0
            cc = False
            bs = False
            valid = True
            i = 0
            while i < len(rx):
                c = rx[i]
                if bs:
                    bs = False
                elif c == "\\":
                    bs = True
                elif cc:
                    if c == "]":
                        cc = False
                elif c == "[":
                    cc = True
                elif c == "]":
                    valid = False
                    break
                elif c == "(":
                    bal += 1
                elif c == ")":
                    bal -= 1
                    if bal < 0:
                        valid = False
                        break
                i += 1
            if not valid or bs or cc or bal != 0:
                bad_syn.add(rx)
            elif md == "block" and rx in broad_s:
                bad_ov.add(rx)
        se, ob = sorted(bad_syn), sorted(bad_ov)
        return {
            "task_id": tid,
            "status": "valid",
            "pattern_count": len(arr),
            "syntax_errors": se,
            "overbroad_patterns": ob,
            "rgx_ok": len(se) == 0 and len(ob) == 0,
        }

    def fn_check_pih_unb(tid, d, u):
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
            mp[k.strip().lower()] = v.strip().lower()
        ps, ifc, ups = mp.get("port", ""), mp.get("interface", ""), mp.get("pihole_upstream", "")
        if not u.digits(ps) or not ifc or not ups:
            return u.inv(tid, "bad_conf")
        pn = int(ps)
        if pn < 1 or pn > 65535:
            return u.inv(tid, "bad_conf")
        iss = []
        if mp.get("auto_trust_anchor", "no") != "yes" or mp.get("harden_dnssec_stripped", "no") != "yes":
            iss.append("no_dnssec")
        if ifc in ("0.0.0.0", "::"):
            iss.append("open_iface")
        if ups != f"127.0.0.1#{pn}":
            iss.append("bad_upstream")
        if mp.get("forward_addr", "") in ("127.0.0.1#53", "127.0.0.1@53", "pihole"):
            iss.append("dns_loop")
        iss.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "unbound_port": pn,
            "findings": iss,
            "unb_ok": not iss,
        }

    CHECK_FNS = {
        "sec-openwrt-uci-firewall": fn_check_owt_uci,
        "sec-opnsense-pfsense-rules": fn_check_opn_pfs,
        "sec-pi-sbc-eeprom-boot-cfg": fn_check_pi_eep,
        "sec-pihole-regex-allow-lint": fn_check_pih_rgx,
        "sec-pihole-unbound-dns-lint": fn_check_pih_unb,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Homelab step-ca ca.json to ACME duration & hierarchy lint": "sec-local-ca-step-ca-lint",
  "Forgejo/Gitea pull-mirror JSON config to URL & interval lint": "sec-local-git-mirror-sync",
  "FreshRSS / Miniflux OPML XML export to dedupe & HTTPS audit": "sec-local-rss-freshrss-opml",
  "Thread/Matter network JSON to Border Router & IPv6 mDNS check": "sec-matter-thread-border-chk",
  "avahi-daemon.conf + VLAN interface list to WAN-leak audit": "sec-mdns-avahi-reflector",
  "snapraid.conf + mergerfs fstab to parity & content-copy lint": "sec-mergerfs-snapraid-conf",
  "Meshtastic LoRa node JSON to region, hop_limit & PSK lint": "sec-meshtastic-node-config",
  "MikroTik RouterOS .rsc script to WAN input-drop & telnet audit": "sec-mikrotik-routeros-lint",
  "Mosquitto mosquitto.conf & ACL file to auth & topic-scope lint": "sec-mqtt-acl-mosquitto-lint",
  "MQTT broker retained-topic dump to stale LWT & bad JSON audit": "sec-mqtt-retained-stale-audit",
  "Nextcloud config.php + Compose to system cron & Redis lock": "sec-nextcloud-cron-redis-chk",
  "NPM / Traefik homelab host table to WAN-exposure & TLS expiry": "sec-nginx-proxy-manager-map",
  "Node-RED flows.json to dangling nodes & plaintext creds audit": "sec-node-red-flow-audit",
  "Homelab GPS/PPS chrony.conf to refclock & LAN allow lint": "sec-ntp-local-stratum1",
  "NUT ups.conf + host shutdown delays to battery-runtime fit": "sec-nut-ups-shutdown-plan",
  "OpenWrt /etc/config/firewall & network to zone & SQM lint": "sec-openwrt-uci-firewall",
  "OPNsense / pfSense rules export to IoT-to-LAN isolation proof": "sec-opnsense-pfsense-rules",
  "Raspberry Pi config.txt & cmdline.txt to PCIe, power & boot QA": "sec-pi-sbc-eeprom-boot-cfg",
  "Pi-hole regex block/allowlist to PCRE2 syntax & overblock check": "sec-pihole-regex-allow-lint",
  "Pi-hole + Unbound unbound.conf to DNSSEC & loop-free audit": "sec-pihole-unbound-dns-lint"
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
