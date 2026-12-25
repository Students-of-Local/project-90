#!/usr/bin/env python3
"""Deterministic renderer for sec-local-ca-step-ca-lint."""
from __future__ import annotations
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
import sys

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

    def fn_render_stp_ca(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        raw = u.str_id(d["ca_cfg"], 300)
        if raw is None:
            return u.inv(tid, "bad_input")
        segs = raw.split("|")
        if not (1 <= len(segs) <= 12):
            return u.inv(tid, "bad_input")
        allowed_k = {"root", "crt", "key", "acme", "min_h", "def_h", "max_h", "tls_min"}
        req_k = {"root", "crt", "key", "acme", "min_h", "def_h", "max_h"}
        kv = {}
        for seg in segs:
            part = seg.strip()
            if not part or "=" not in part:
                return u.inv(tid, "bad_input")
            k, v = part.split("=", 1)
            k = k.strip().lower()
            v = v.strip()
            if k not in allowed_k or k in kv or not v:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if not req_k.issubset(kv):
            return u.inv(tid, "bad_input")
        for pk in ("root", "crt", "key"):
            pv = kv[pk]
            if ".." in pv or not all((ch.isascii() and (ch.isalnum() or ch in "._/-")) for ch in pv):
                return u.inv(tid, "bad_input")
        acme = kv["acme"]
        if acme not in ("0", "1"):
            return u.inv(tid, "bad_input")
        tls_min = kv.get("tls_min", "1.2")
        if tls_min not in ("1.0", "1.1", "1.2", "1.3"):
            return u.inv(tid, "bad_input")
        min_h = u.csv_int(kv["min_h"], 1, 8760)
        def_h = u.csv_int(kv["def_h"], 1, 8760)
        max_h = u.csv_int(kv["max_h"], 1, 8760)
        if None in (min_h, def_h, max_h) or max_h < min_h:
            return u.inv(tid, "bad_input")
        findings = []
        if kv["root"] == kv["crt"]:
            findings.append("root_eq_crt")
        if acme == "0":
            findings.append("acme_disabled")
        if def_h < min_h or def_h > max_h:
            findings.append("def_out_of_bounds")
        if max_h > 2160:
            findings.append("max_over_90d")
        if tls_min in ("1.0", "1.1"):
            findings.append("weak_tls")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "acme_enabled": acme == "1",
            "span_h": max_h - min_h,
            "findings": findings,
            "ca_ok": len(findings) == 0,
        }

    def fn_render_git_mir(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["mirrors"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        seen = set()
        insec = []
        bad_int = []
        warns = []
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 5:
                return u.inv(tid, "bad_input")
            repo, url, iv_s, auth, prune = cols
            iv = u.csv_int(iv_s, 1, 10080)
            if not repo or repo in seen or not url or " " in url or "://" not in url or iv is None:
                return u.inv(tid, "bad_input")
            if auth not in ("none", "token", "ssh") or prune not in ("0", "1"):
                return u.inv(tid, "bad_input")
            if not all(ch.isalnum() or ch in "_-." for ch in repo):
                return u.inv(tid, "bad_input")
            seen.add(repo)
            cnt += 1
            scheme, rest = url.split("://", 1)
            auth_part = rest.split("/", 1)[0]
            if scheme not in ("https", "ssh") or "@" in auth_part or not auth_part:
                insec.append(repo)
            if iv < 10 or iv > 1440:
                bad_int.append(repo)
            if auth == "none":
                warns.append(repo + ":no_auth")
            if prune == "0":
                warns.append(repo + ":no_prune")
        if cnt == 0:
            return u.inv(tid, "bad_input")
        insec.sort()
        bad_int.sort()
        warns.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "repo_count": cnt,
            "insecure_urls": insec,
            "bad_intervals": bad_int,
            "config_warnings": warns,
            "mirror_ok": (not insec) and (not bad_int) and (not warns),
        }

    def fn_render_rss_opm(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        xml = u.str_id(d["opml"], 240)
        if xml is None or "<opml" not in xml or "</opml>" not in xml:
            return u.inv(tid, "bad_opml")
        urls = []
        pos = 0
        while True:
            a = xml.find("<outline", pos)
            if a == -1:
                break
            b = xml.find(">", a)
            if b == -1:
                return u.inv(tid, "bad_opml")
            seg = xml[a:b]
            pos = b + 1
            k = seg.lower().find("xmlurl=")
            if k == -1:
                continue
            qpos = k + 7
            if qpos >= len(seg) or seg[qpos] not in "'\"":
                return u.inv(tid, "bad_opml")
            qc = seg[qpos]
            endq = seg.find(qc, qpos + 1)
            if endq == -1:
                return u.inv(tid, "bad_opml")
            url = seg[qpos + 1:endq].strip().lower()
            if url:
                urls.append(url)
        if not urls:
            return u.inv(tid, "bad_opml")
        cnt = {}
        for x in urls:
            cnt[x] = cnt.get(x, 0) + 1
        dups = sorted(k for k, v in cnt.items() if v > 1)
        insec = sorted(k for k in cnt if not k.startswith("https://"))
        return {
            "task_id": tid,
            "status": "valid",
            "total_feeds": len(urls),
            "unique_feeds": len(cnt),
            "dup_urls": dups,
            "insecure_urls": insec,
            "opm_ok": not dups and not insec,
        }

    def fn_render_mtr_brd(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["nodes"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        rows = []
        seen = set()
        ref_ch = None
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 5:
                return u.inv(tid, "bad_input")
            nm, role, ip6, mdns, ch_s = cols
            ch = u.csv_int(ch_s, 11, 26)
            if not nm or nm in seen or role not in ("border", "router", "end") or ip6 not in ("ula", "gua", "none") or mdns not in ("0", "1") or ch is None:
                return u.inv(tid, "bad_input")
            if not all(ch_c.isalnum() or ch_c in "_-" for ch_c in nm):
                return u.inv(tid, "bad_input")
            seen.add(nm)
            if role == "border" and ref_ch is None:
                ref_ch = ch
            rows.append((nm, role, ip6, mdns, ch))
        if not rows:
            return u.inv(tid, "bad_input")
        if ref_ch is None:
            ref_ch = rows[0][4]
        br_cnt = 0
        miss_v6 = []
        no_mdns = []
        ch_bad = []
        for nm, role, ip6, mdns, ch in rows:
            if role == "border":
                br_cnt += 1
                if ip6 == "none":
                    miss_v6.append(nm)
                if mdns == "0":
                    no_mdns.append(nm)
            if ch != ref_ch:
                ch_bad.append(nm)
        miss_v6.sort()
        no_mdns.sort()
        ch_bad.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "node_count": len(rows),
            "border_count": br_cnt,
            "missing_ipv6": miss_v6,
            "no_mdns": no_mdns,
            "channel_mismatch": ch_bad,
            "thread_ok": br_cnt >= 1 and (not miss_v6) and (not no_mdns) and (not ch_bad),
        }

    def fn_render_avh_rfl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        conf = u.str_id(d["conf"], 220)
        wans = d["wan_ifaces"]
        if conf is None or type(wans) is not list or not wans or len(wans) > 20 or any(u.str_id(w, 30) is None for w in wans):
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in conf.split("|"):
            seg = seg.strip()
            if not seg:
                continue
            if "=" not in seg:
                return u.inv(tid, "bad_conf")
            k, v = seg.split("=", 1)
            kv[k.strip().lower()] = v.strip().lower()
        ref_s = kv.get("enable-reflector", "")
        if ref_s not in ("yes", "no"):
            return u.inv(tid, "bad_conf")
        ref_on = ref_s == "yes"
        allow = {x.strip() for x in kv.get("allow-interfaces", "").split(",") if x.strip()}
        deny = {x.strip() for x in kv.get("deny-interfaces", "").split(",") if x.strip()}
        wan_set = {w.lower() for w in wans}
        leaked = []
        if ref_on:
            if allow:
                leaked = sorted(w for w in wan_set if w in allow and w not in deny)
            else:
                leaked = sorted(w for w in wan_set if w not in deny)
        return {
            "task_id": tid,
            "status": "valid",
            "reflector_on": ref_on,
            "leaked_wan": leaked,
            "avh_ok": len(leaked) == 0,
        }

    RENDER_FNS = {
        "sec-local-ca-step-ca-lint": fn_render_stp_ca,
        "sec-local-git-mirror-sync": fn_render_git_mir,
        "sec-local-rss-freshrss-opml": fn_render_rss_opm,
        "sec-matter-thread-border-chk": fn_render_mtr_brd,
        "sec-mdns-avahi-reflector": fn_render_avh_rfl,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "snp_mfs": "sec-mergerfs-snapraid-conf",
        "msh_nod": "sec-meshtastic-node-config",
        "mkt_ros": "sec-mikrotik-routeros-lint",
        "msq_acl": "sec-mqtt-acl-mosquitto-lint",
        "mqt_ret": "sec-mqtt-retained-stale-audit",
    }

    def fn_render_snp_mfs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        sr = u.str_id(d["snapraid"], 240)
        fs = u.str_id(d["fstab"], 200)
        if sr is None or fs is None:
            return u.inv(tid, "bad_input")
        par_dirs = []
        cnt_n = 0
        dat_n = 0
        for ln in sr.split("|"):
            ln = ln.strip()
            if not ln or "=" not in ln:
                return u.inv(tid, "bad_conf")
            k, v = ln.split("=", 1)
            kl, vs = k.strip().lower(), v.strip()
            if not vs:
                return u.inv(tid, "bad_conf")
            if kl == "parity" or kl.endswith("-parity"):
                par_dirs.append(vs.rsplit("/", 1)[0])
            elif kl == "content":
                cnt_n += 1
            elif kl.startswith("data "):
                dat_n += 1
        ftoks = fs.split()
        if len(ftoks) < 3 or "mergerfs" not in ftoks[2].lower():
            return u.inv(tid, "bad_fstab")
        pool_srcs = [p.rstrip("/") for p in ftoks[0].split(":") if p]
        findings = []
        if len(par_dirs) == 0:
            findings.append("missing_parity")
        if dat_n == 0:
            findings.append("no_data_disks")
        if cnt_n < len(par_dirs) + 1:
            findings.append("low_content_copies")
        if any(pd.rstrip("/") in pool_srcs for pd in par_dirs):
            findings.append("parity_in_pool")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "parity_count": len(par_dirs),
            "content_count": cnt_n,
            "data_count": dat_n,
            "findings": findings,
            "snp_ok": len(findings) == 0,
        }

    def fn_render_msh_nod(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["nodes"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        regs = {"US", "EU_868", "EU_433", "AU_915", "NZ_865", "JP", "KR", "TW", "IN", "UNSET"}
        psks = {"default", "short", "aes128", "aes256"}
        roles = {"client", "router", "repeater"}
        seen = set()
        unset = []
        hops = []
        weak = []
        cnt = 0
        for seg in raw.split("|"):
            cols = [p.strip() for p in seg.strip().split(";")]
            if len(cols) != 5:
                return u.inv(tid, "bad_input")
            nm, reg, hop_s, psk, role = cols
            hop = u.csv_int(hop_s, 0, 7)
            if not nm or nm in seen or reg not in regs or hop is None or psk not in psks or role not in roles:
                return u.inv(tid, "bad_input")
            if not all(ch.isalnum() or ch in "_-" for ch in nm):
                return u.inv(tid, "bad_input")
            seen.add(nm)
            cnt += 1
            if reg == "UNSET":
                unset.append(nm)
            if hop < 1 or hop > 3:
                hops.append(nm)
            if psk in ("default", "short"):
                weak.append(nm)
        if cnt == 0:
            return u.inv(tid, "bad_input")
        unset.sort()
        hops.sort()
        weak.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "node_count": cnt,
            "unset_regions": unset,
            "bad_hops": hops,
            "weak_psks": weak,
            "mesh_ok": (not unset) and (not hops) and (not weak),
        }

    def fn_render_mkt_ros(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        raw = u.str_id(d["rsc"], 360)
        if raw is None:
            return u.inv(tid, "bad_input")
        stmts = [s.strip() for s in raw.split("|")]
        if not (1 <= len(stmts) <= 20):
            return u.inv(tid, "bad_input")
        valid_svcs = {"telnet", "ftp", "www", "www-ssl", "ssh", "api", "api-ssl", "winbox"}
        insec_set = {"telnet", "ftp", "www", "api"}
        valid_states = {"established", "related", "untracked", "invalid", "new"}
        flt_keys = {"chain", "action", "in-interface-list", "dst-port", "connection-state"}
        filter_count = 0
        has_wan_drop = False
        bad_svcs = set()
        wan_ports = set()
        for st in stmts:
            if not st:
                return u.inv(tid, "bad_input")
            if st.startswith("/ip firewall filter add "):
                toks = st[24:].split()
                if len(toks) < 2:
                    return u.inv(tid, "bad_input")
                kv = {}
                for tok in toks:
                    if "=" not in tok:
                        return u.inv(tid, "bad_input")
                    k, v = tok.split("=", 1)
                    if k not in flt_keys or k in kv or not v:
                        return u.inv(tid, "bad_input")
                    kv[k] = v
                ch = kv.get("chain")
                act = kv.get("action")
                if ch not in ("input", "forward", "output") or act not in ("accept", "drop", "reject", "fasttrack-connection"):
                    return u.inv(tid, "bad_input")
                if "in-interface-list" in kv:
                    il = kv["in-interface-list"]
                    if not all(c.isascii() and (c.isalnum() or c in "_-") for c in il):
                        return u.inv(tid, "bad_input")
                ports = []
                if "dst-port" in kv:
                    for ps in kv["dst-port"].split(","):
                        pv = u.csv_int(ps, 1, 65535)
                        if pv is None:
                            return u.inv(tid, "bad_input")
                        ports.append(str(pv))
                if "connection-state" in kv:
                    for cs in kv["connection-state"].split(","):
                        if cs not in valid_states:
                            return u.inv(tid, "bad_input")
                filter_count += 1
                if ch == "input" and act in ("drop", "reject"):
                    if kv.get("in-interface-list") == "WAN" or ("in-interface-list" not in kv and "dst-port" not in kv):
                        has_wan_drop = True
                if ch == "input" and act == "accept" and kv.get("in-interface-list") == "WAN" and ports:
                    for p in ports:
                        wan_ports.add(p)
            elif st.startswith("/ip service set "):
                toks = st[16:].split()
                if len(toks) != 2:
                    return u.inv(tid, "bad_input")
                svc, kv_s = toks
                if svc not in valid_svcs or "=" not in kv_s:
                    return u.inv(tid, "bad_input")
                k, v = kv_s.split("=", 1)
                if k != "disabled" or v not in ("yes", "no"):
                    return u.inv(tid, "bad_input")
                if v == "no" and svc in insec_set:
                    bad_svcs.add(svc)
            else:
                return u.inv(tid, "bad_input")
        if filter_count == 0:
            return u.inv(tid, "bad_input")
        findings = []
        if not has_wan_drop:
            findings.append("missing_wan_input_drop")
        for s in sorted(bad_svcs):
            findings.append("insecure_svc:" + s)
        for p in sorted(wan_ports):
            findings.append("wan_open_port:" + p)
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "filter_count": filter_count,
            "has_wan_input_drop": has_wan_drop,
            "findings": findings,
            "ros_ok": len(findings) == 0,
        }

    def fn_render_msq_acl(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        conf = u.str_id(d["conf"], 200)
        acl = u.str_id(d["acl"], 220)
        if conf is None or acl is None:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in conf.split("|"):
            seg = seg.strip()
            if not seg or "=" not in seg:
                return u.inv(tid, "bad_conf")
            k, v = seg.split("=", 1)
            kv[k.strip().lower()] = v.strip().lower()
        anon = kv.get("allow_anonymous", "")
        if anon not in ("true", "false"):
            return u.inv(tid, "bad_conf")
        rules = 0
        wild_root = False
        for ln in acl.split("|"):
            ln = ln.strip()
            if not ln:
                continue
            toks = ln.split()
            if toks[0].lower() in ("topic", "pattern"):
                if len(toks) < 2:
                    return u.inv(tid, "bad_acl")
                rules += 1
                if toks[-1] == "#":
                    wild_root = True
        if rules == 0:
            return u.inv(tid, "bad_acl")
        findings = []
        if anon == "true":
            findings.append("anon_allowed")
        if not kv.get("password_file", ""):
            findings.append("no_pwfile")
        if not kv.get("tls_port", "") and not kv.get("certfile", ""):
            findings.append("no_tls")
        if wild_root:
            findings.append("root_wild_acl")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "acl_rules": rules,
            "findings": findings,
            "acl_ok": len(findings) == 0,
        }

    def fn_render_mqt_ret(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["msg_n"], 1, 100000)
        a1 = u.int_in(d["cur_ok"], 0, 100000)
        a2 = u.int_in(d["stl_n"], 0, 100000)
        a3 = u.int_in(d["bad_js"], 0, 100000)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "old_n": rm,
            "cur_bps": bp,
            "ret_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    RENDER_FNS = {
        "sec-mergerfs-snapraid-conf": fn_render_snp_mfs,
        "sec-meshtastic-node-config": fn_render_msh_nod,
        "sec-mikrotik-routeros-lint": fn_render_mkt_ros,
        "sec-mqtt-acl-mosquitto-lint": fn_render_msq_acl,
        "sec-mqtt-retained-stale-audit": fn_render_mqt_ret,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "nxc_crn": "sec-nextcloud-cron-redis-chk",
        "npm_map": "sec-nginx-proxy-manager-map",
        "nrd_flw": "sec-node-red-flow-audit",
        "ntp_st1": "sec-ntp-local-stratum1",
        "nut_ups": "sec-nut-ups-shutdown-plan",
    }

    def fn_render_nxc_crn(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["conf"], 220)
        if raw is None:
            return u.inv(tid, "bad_conf")
        kv = {}
        for seg in raw.split("|"):
            seg = seg.strip()
            if not seg or "=" not in seg:
                return u.inv(tid, "bad_conf")
            k, v = seg.split("=", 1)
            kv[k.strip().lower()] = v.strip().lower()
        cm = kv.get("cron_mode", "")
        if cm not in ("cron", "ajax", "webcron"):
            return u.inv(tid, "bad_conf")
        findings = []
        if cm != "cron":
            findings.append("non_sys_cron")
        if kv.get("memcache_local", "none") in ("", "none"):
            findings.append("no_local_cache")
        if kv.get("memcache_locking", "none") != "redis" or kv.get("redis_service", "false") != "true":
            findings.append("no_redis_lock")
        if kv.get("redis_pass", "false") != "true":
            findings.append("redis_no_auth")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "cron_mode": cm,
            "findings": findings,
            "nxc_ok": len(findings) == 0,
        }

    def fn_render_npm_map(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_shape")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_shape")
        raw = u.str_id(d["hosts"], 360)
        if raw is None:
            return u.inv(tid, "bad_input")
        rows = raw.split("|")
        if not (1 <= len(rows) <= 20):
            return u.inv(tid, "bad_input")
        seen = set()
        wan_count = 0
        expiring = []
        findings = []
        for row in rows:
            cols = [c.strip() for c in row.strip().split(";")]
            if len(cols) != 5:
                return u.inv(tid, "bad_input")
            dom, exp, sch, fssl, days_s = cols
            if (
                not (1 <= len(dom) <= 80)
                or dom in seen
                or "." not in dom
                or dom.startswith(".")
                or dom.endswith(".")
                or ".." in dom
                or not all(("a" <= ch <= "z") or ("0" <= ch <= "9") or ch in ".-" for ch in dom)
            ):
                return u.inv(tid, "bad_input")
            if exp not in ("lan", "wan") or sch not in ("http", "https") or fssl not in ("0", "1"):
                return u.inv(tid, "bad_input")
            days = u.csv_int(days_s, -365, 3650)
            if days is None:
                return u.inv(tid, "bad_input")
            seen.add(dom)
            if exp == "wan":
                wan_count += 1
                findings.append(dom + ":wan_exposed")
            if sch == "http":
                findings.append(dom + ":http_only")
            else:
                if fssl == "0":
                    findings.append(dom + ":no_force_ssl")
                if days <= 0:
                    expiring.append(dom)
                    findings.append(dom + ":cert_expired")
                elif days <= 14:
                    expiring.append(dom)
                    findings.append(dom + ":cert_expiring")
        expiring.sort()
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "host_count": len(seen),
            "wan_count": wan_count,
            "expiring_hosts": expiring,
            "tls_findings": findings,
            "npm_ok": len(findings) == 0,
        }

    def fn_render_nrd_flw(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["nod_n"], 1, 5000)
        a1 = u.int_in(d["wir_ok"], 0, 5000)
        a2 = u.int_in(d["dng_n"], 0, 5000)
        a3 = u.int_in(d["crd_n"], 0, 5000)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "bad_n": rm,
            "wir_bps": bp,
            "nrd_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    def fn_render_ntp_st1(tid, d, u):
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
        lines = [ln.strip() for ln in raw.split("|") if ln.strip()]
        if not lines:
            return u.inv(tid, "bad_conf")
        refs = 0
        has_pps = has_gps = False
        allows = []
        open_wan = False
        for ln in lines:
            toks = ln.split()
            cmd = toks[0].lower()
            if cmd == "refclock":
                if len(toks) < 3:
                    return u.inv(tid, "bad_conf")
                refs += 1
                up = ln.upper()
                if "PPS" in up:
                    has_pps = True
                if "SHM" in up or "GPS" in up or "SOCK" in up:
                    has_gps = True
            elif cmd == "allow":
                net = toks[1] if len(toks) >= 2 else "all"
                allows.append(net)
                if net.lower() in ("all", "0.0.0.0/0", "::/0"):
                    open_wan = True
        if refs == 0 and not allows:
            return u.inv(tid, "bad_conf")
        has_lan = any(n.startswith(("10.", "192.168.", "172.16.", "172.17.", "172.18.", "172.19.", "172.2", "172.30.", "172.31.")) for n in allows)
        findings = []
        if not has_pps:
            findings.append("no_pps")
        if not has_gps:
            findings.append("no_gps")
        if open_wan:
            findings.append("open_wan")
        if not has_lan:
            findings.append("no_lan_allow")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "refclock_count": refs,
            "allow_count": len(allows),
            "has_lan_allow": has_lan,
            "findings": findings,
            "ntp_ok": len(findings) == 0,
        }

    def fn_render_nut_ups(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        ups_s = u.str_id(d["ups"], 180)
        hosts = d["hosts"]
        if ups_s is None or type(hosts) is not list or not hosts or len(hosts) > 20:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in ups_s.split("|"):
            if "=" not in seg:
                return u.inv(tid, "bad_ups")
            k, v = seg.split("=", 1)
            kv[k.strip().lower()] = v.strip()
        rt_s, lb_s, rs_s = kv.get("runtime_s", ""), kv.get("lowbatt_pct", ""), kv.get("reserve_s", "")
        if not (u.digits(rt_s) and u.digits(lb_s) and u.digits(rs_s)):
            return u.inv(tid, "bad_ups")
        rt, lb, res = int(rt_s), int(lb_s), int(rs_s)
        if not (60 <= rt <= 36000 and 5 <= lb <= 80 and 0 <= res <= 600):
            return u.inv(tid, "bad_ups")
        usable = u.div_he(rt * (100 - lb), 100)
        max_fin = 0
        over_hosts = []
        for h in hosts:
            s = u.str_id(h, 80)
            if s is None:
                return u.inv(tid, "bad_host")
            cols = s.split("|")
            if len(cols) != 3 or not cols[0].strip() or not u.digits(cols[1].strip()) or not u.digits(cols[2].strip()):
                return u.inv(tid, "bad_host")
            nm = cols[0].strip()
            fin = int(cols[1].strip()) + int(cols[2].strip())
            if fin > max_fin:
                max_fin = fin
            if fin > usable - res:
                over_hosts.append(nm)
        over_hosts.sort()
        slack = usable - max_fin
        return {
            "task_id": tid,
            "status": "valid",
            "usable_s": usable,
            "max_finish_s": max_fin,
            "slack_s": slack,
            "over_budget_hosts": over_hosts,
            "nut_ok": slack >= res,
        }

    RENDER_FNS = {
        "sec-nextcloud-cron-redis-chk": fn_render_nxc_crn,
        "sec-nginx-proxy-manager-map": fn_render_npm_map,
        "sec-node-red-flow-audit": fn_render_nrd_flw,
        "sec-ntp-local-stratum1": fn_render_ntp_st1,
        "sec-nut-ups-shutdown-plan": fn_render_nut_ups,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "owt_uci": "sec-openwrt-uci-firewall",
        "opn_pfs": "sec-opnsense-pfsense-rules",
        "pi_eep": "sec-pi-sbc-eeprom-boot-cfg",
        "pih_rgx": "sec-pihole-regex-allow-lint",
        "pih_unb": "sec-pihole-unbound-dns-lint",
    }

    def fn_render_owt_uci(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["uci"], 220)
        if raw is None:
            return u.inv(tid, "bad_input")
        pols = {"ACCEPT", "REJECT", "DROP"}
        qdiscs = {"cake", "fq_codel", "pfifo_fast"}
        zones = set()
        sqms = set()
        wan_f = []
        sqm_f = []
        for seg in raw.split("|"):
            s = seg.strip()
            if not s or "=" not in s:
                return u.inv(tid, "bad_input")
            kind, body = s.split("=", 1)
            kind, body = kind.strip(), body.strip()
            if kind == "zone":
                ps = [p.strip() for p in body.split(":")]
                if len(ps) != 4:
                    return u.inv(tid, "bad_input")
                zn, inp, fwd, msq = ps
                if not zn or zn in zones or inp not in pols or fwd not in pols or msq not in ("0", "1"):
                    return u.inv(tid, "bad_input")
                if not all(ch.isalnum() or ch in "_-" for ch in zn):
                    return u.inv(tid, "bad_input")
                zones.add(zn)
                if zn == "wan":
                    if inp == "ACCEPT":
                        wan_f.append("wan:input_accept")
                    if fwd == "ACCEPT":
                        wan_f.append("wan:forward_accept")
                    if msq == "0":
                        wan_f.append("wan:no_masq")
            elif kind == "sqm":
                ps = [p.strip() for p in body.split(":")]
                if len(ps) != 4:
                    return u.inv(tid, "bad_input")
                ifc, qd, dn_s, up_s = ps
                dn = u.csv_int(dn_s, 0, 10000000)
                up = u.csv_int(up_s, 0, 10000000)
                if not ifc or ifc in sqms or qd not in qdiscs or dn is None or up is None:
                    return u.inv(tid, "bad_input")
                if not all(ch.isalnum() or ch in "_-." for ch in ifc):
                    return u.inv(tid, "bad_input")
                sqms.add(ifc)
                if qd == "pfifo_fast":
                    sqm_f.append(ifc + ":bad_qdisc")
                if dn == 0 or up == 0:
                    sqm_f.append(ifc + ":zero_rate")
            else:
                return u.inv(tid, "bad_input")
        if not zones:
            return u.inv(tid, "bad_input")
        wan_f.sort()
        sqm_f.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "zone_count": len(zones),
            "sqm_count": len(sqms),
            "wan_findings": wan_f,
            "sqm_findings": sqm_f,
            "uci_ok": len(sqms) >= 1 and (not wan_f) and (not sqm_f),
        }

    def fn_render_opn_pfs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        a0 = u.int_in(d["rul_n"], 1, 5000)
        a1 = u.int_in(d["iso_ok"], 0, 5000)
        a2 = u.int_in(d["iot_lan"], 0, 5000)
        a3 = u.int_in(d["any_n"], 0, 5000)
        if None in (a0, a1, a2, a3) or a1 > a0:
            return u.inv(tid, "bad_input")
        rm = a0 - a1
        bp = u.div_he(a1 * 10000, a0)
        return {
            "task_id": tid,
            "status": "valid",
            "leak_n": rm,
            "iso_bps": bp,
            "opn_ok": rm == 0 and a2 == 0 and a3 == 0,
        }

    def fn_render_pi_eep(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = u.str_id(d["boot_cfg"], 220)
        if raw is None or ".." in raw:
            return u.inv(tid, "bad_input")
        cfg = {}
        cmds = []
        for seg in raw.split("|"):
            s = seg.strip()
            if not s or ":" not in s:
                return u.inv(tid, "bad_input")
            kind, body = s.split(":", 1)
            kind, body = kind.strip(), body.strip()
            if not body or " " in body:
                return u.inv(tid, "bad_input")
            if kind == "cfg":
                if "=" not in body:
                    return u.inv(tid, "bad_input")
                k, v = body.split("=", 1)
                k, v = k.strip(), v.strip()
                if not k or not v or not all(ch.isalnum() or ch in "_-" for ch in k):
                    return u.inv(tid, "bad_input")
                cfg[k] = v
            elif kind == "cmd":
                cmds.append(body)
            else:
                return u.inv(tid, "bad_input")
        if not cfg and not cmds:
            return u.inv(tid, "bad_input")
        findings = []
        if "pciex1_gen" in cfg:
            g = u.csv_int(cfg["pciex1_gen"], 0, 9)
            if g is None or g < 1 or g > 3:
                findings.append("bad_pcie_gen")
        if cfg.get("usb_max_current_enable") != "1":
            findings.append("missing_usb_power")
        if cfg.get("arm_64bit") != "1":
            findings.append("not_64bit")
        has_root = False
        has_rw = False
        for tok in cmds:
            if tok == "rootwait":
                has_rw = True
            elif tok.startswith("root="):
                rv = tok[5:]
                if rv.startswith("PARTUUID=") or rv.startswith("UUID=") or rv.startswith("/dev/"):
                    if len(rv) > 6:
                        has_root = True
        if not has_root:
            findings.append("missing_root")
        if not has_rw:
            findings.append("missing_rootwait")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "cfg_count": len(cfg),
            "cmd_count": len(cmds),
            "findings": findings,
            "pi_ok": len(findings) == 0,
        }

    def fn_render_pih_rgx(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if set(d) - ALLOWED_FIELDS[tid]:
            return u.inv(tid, "bad_input")
        pats = d["patterns"]
        if type(pats) is not list or not pats or len(pats) > 20:
            return u.inv(tid, "bad_input")
        BROAD = {".*", ".+", "^.*$", "^.+$", "com$", "net$", "org$"}
        syn_err = []
        over_b = []
        for item in pats:
            s = u.str_id(item, 100)
            if s is None or "|" not in s:
                return u.inv(tid, "bad_pat")
            mode, pat = s.split("|", 1)
            mode = mode.strip().lower()
            if mode not in ("block", "allow") or not pat:
                return u.inv(tid, "bad_pat")
            # Linear PCRE2 delimiter balance check
            p_dep = 0
            in_cc = False
            esc = False
            ok = True
            for ch in pat:
                if esc:
                    esc = False
                    continue
                if ch == "\\":
                    esc = True
                    continue
                if in_cc:
                    if ch == "]":
                        in_cc = False
                    continue
                if ch == "[":
                    in_cc = True
                elif ch == "]":
                    ok = False
                    break
                elif ch == "(":
                    p_dep += 1
                elif ch == ")":
                    p_dep -= 1
                    if p_dep < 0:
                        ok = False
                        break
            if esc or in_cc or p_dep != 0 or not ok:
                syn_err.append(pat)
            elif mode == "block" and (pat in BROAD or pat in ("\\.com$", "\\.net$", "\\.org$")):
                over_b.append(pat)
        syn_err = sorted(set(syn_err))
        over_b = sorted(set(over_b))
        return {
            "task_id": tid,
            "status": "valid",
            "pattern_count": len(pats),
            "syntax_errors": syn_err,
            "overbroad_patterns": over_b,
            "rgx_ok": not syn_err and not over_b,
        }

    def fn_render_pih_unb(tid, d, u):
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
            kv[k.strip().lower()] = v.strip().lower()
        ps = kv.get("port", "")
        iface = kv.get("interface", "")
        up = kv.get("pihole_upstream", "")
        if not u.digits(ps) or not iface or not up:
            return u.inv(tid, "bad_conf")
        port = int(ps)
        if not (1 <= port <= 65535):
            return u.inv(tid, "bad_conf")
        findings = []
        if kv.get("auto_trust_anchor", "no") != "yes" or kv.get("harden_dnssec_stripped", "no") != "yes":
            findings.append("no_dnssec")
        if iface in ("0.0.0.0", "::"):
            findings.append("open_iface")
        if up != f"127.0.0.1#{port}":
            findings.append("bad_upstream")
        fwd = kv.get("forward_addr", "")
        if fwd in ("127.0.0.1#53", "127.0.0.1@53", "pihole"):
            findings.append("dns_loop")
        findings.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "unbound_port": port,
            "findings": findings,
            "unb_ok": len(findings) == 0,
        }

    RENDER_FNS = {
        "sec-openwrt-uci-firewall": fn_render_owt_uci,
        "sec-opnsense-pfsense-rules": fn_render_opn_pfs,
        "sec-pi-sbc-eeprom-boot-cfg": fn_render_pi_eep,
        "sec-pihole-regex-allow-lint": fn_render_pih_rgx,
        "sec-pihole-unbound-dns-lint": fn_render_pih_unb,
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
