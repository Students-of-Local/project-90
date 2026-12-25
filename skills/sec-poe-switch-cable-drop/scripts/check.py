#!/usr/bin/env python3
"""Clean-room independent verifier for sec-poe-switch-cable-drop."""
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
  "sec-poe-switch-cable-drop": "sec-poe-switch-cable-drop",
  "sec-proxmox-lxc-unpriv-map": "sec-proxmox-lxc-unpriv-map",
  "sec-proxmox-pbs-prune-sim": "sec-proxmox-pbs-prune-sim",
  "sec-proxmox-vm-ram-overcommit": "sec-proxmox-vm-ram-overcommit",
  "sec-restic-b2-offsite-budget": "sec-restic-b2-offsite-budget",
  "sec-reverse-ssh-bastion": "sec-reverse-ssh-bastion",
  "sec-sdr-adsb-feed-health": "sec-sdr-adsb-feed-health",
  "sec-smart-ir-blaster-codes": "sec-smart-ir-blaster-codes",
  "sec-smart-irrigation-et-calc": "sec-smart-irrigation-et-calc",
  "sec-split-dns-local-arpa": "sec-split-dns-local-arpa",
  "sec-subnet-arp-rogue-audit": "sec-subnet-arp-rogue-audit",
  "sec-synology-hyperbackup-chk": "sec-synology-hyperbackup-chk",
  "sec-tailscale-subnet-router": "sec-tailscale-subnet-router",
  "sec-tasmota-rule-syntax": "sec-tasmota-rule-syntax",
  "sec-truenas-scrub-smart-plan": "sec-truenas-scrub-smart-plan",
  "sec-unifi-vlan-switch-port": "sec-unifi-vlan-switch-port",
  "sec-unraid-parity-array-math": "sec-unraid-parity-array-math",
  "sec-uptime-kuma-monitor-map": "sec-uptime-kuma-monitor-map",
  "sec-vaultwarden-backup-plan": "sec-vaultwarden-backup-plan",
  "sec-wake-on-lan-inventory": "sec-wake-on-lan-inventory"
}
REQ_FIELDS = {
  "sec-poe-switch-cable-drop": [
    "ports",
    "watts_p",
    "budget_w",
    "drop_mv"
  ],
  "sec-proxmox-lxc-unpriv-map": [
    "lxc_conf"
  ],
  "sec-proxmox-pbs-prune-sim": [
    "snaps",
    "keep_n",
    "gb_each",
    "cap_gb"
  ],
  "sec-proxmox-vm-ram-overcommit": [
    "vms",
    "alloc_gb",
    "host_gb",
    "res_gb"
  ],
  "sec-restic-b2-offsite-budget": [
    "tb_cnt",
    "rate_c",
    "egress_c",
    "cap_c"
  ],
  "sec-reverse-ssh-bastion": [
    "tunnels",
    "key_ok",
    "pwd_on",
    "idle_s"
  ],
  "sec-sdr-adsb-feed-health": [
    "msgs_m",
    "min_m",
    "range_nm",
    "drop_n"
  ],
  "sec-smart-ir-blaster-codes": [
    "cmds",
    "mapped",
    "dup_hex",
    "khz_val"
  ],
  "sec-smart-irrigation-et-calc": [
    "et_mm",
    "rain_mm",
    "kc_pct",
    "cap_mm"
  ],
  "sec-split-dns-local-arpa": [
    "zones",
    "signed",
    "leaks",
    "ttl_s"
  ],
  "sec-subnet-arp-rogue-audit": [
    "hosts",
    "known",
    "rogue",
    "dup_mac"
  ],
  "sec-synology-hyperbackup-chk": [
    "jobs",
    "ok_jobs",
    "age_hrs",
    "max_hrs"
  ],
  "sec-tailscale-subnet-router": [
    "routes",
    "approved",
    "overlap",
    "peers"
  ],
  "sec-tasmota-rule-syntax": [
    "rules",
    "valid_r",
    "chars_n",
    "max_ch"
  ],
  "sec-truenas-scrub-smart-plan": [
    "disks",
    "healthy",
    "chksum_e",
    "days_ago"
  ],
  "sec-unifi-vlan-switch-port": [
    "ports",
    "tagged",
    "unauth",
    "vlans"
  ],
  "sec-unraid-parity-array-math": [
    "data_n",
    "disk_tb",
    "par_tb",
    "used_tb"
  ],
  "sec-uptime-kuma-monitor-map": [
    "mons",
    "up_n",
    "down_n",
    "p95_ms"
  ],
  "sec-vaultwarden-backup-plan": [
    "vw_spec"
  ],
  "sec-wake-on-lan-inventory": [
    "nodes",
    "mac_ok",
    "magic_ok",
    "bad_ip"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-poe-switch-cable-drop": [
    "budget_w",
    "drop_mv",
    "ports",
    "watts_p"
  ],
  "sec-proxmox-lxc-unpriv-map": [
    "lxc_conf"
  ],
  "sec-proxmox-pbs-prune-sim": [
    "cap_gb",
    "gb_each",
    "keep_n",
    "snaps"
  ],
  "sec-proxmox-vm-ram-overcommit": [
    "alloc_gb",
    "host_gb",
    "res_gb",
    "vms"
  ],
  "sec-restic-b2-offsite-budget": [
    "cap_c",
    "egress_c",
    "rate_c",
    "tb_cnt"
  ],
  "sec-reverse-ssh-bastion": [
    "idle_s",
    "key_ok",
    "pwd_on",
    "tunnels"
  ],
  "sec-sdr-adsb-feed-health": [
    "drop_n",
    "min_m",
    "msgs_m",
    "range_nm"
  ],
  "sec-smart-ir-blaster-codes": [
    "cmds",
    "dup_hex",
    "khz_val",
    "mapped"
  ],
  "sec-smart-irrigation-et-calc": [
    "cap_mm",
    "et_mm",
    "kc_pct",
    "rain_mm"
  ],
  "sec-split-dns-local-arpa": [
    "leaks",
    "signed",
    "ttl_s",
    "zones"
  ],
  "sec-subnet-arp-rogue-audit": [
    "dup_mac",
    "hosts",
    "known",
    "rogue"
  ],
  "sec-synology-hyperbackup-chk": [
    "age_hrs",
    "jobs",
    "max_hrs",
    "ok_jobs"
  ],
  "sec-tailscale-subnet-router": [
    "approved",
    "overlap",
    "peers",
    "routes"
  ],
  "sec-tasmota-rule-syntax": [
    "chars_n",
    "max_ch",
    "rules",
    "valid_r"
  ],
  "sec-truenas-scrub-smart-plan": [
    "chksum_e",
    "days_ago",
    "disks",
    "healthy"
  ],
  "sec-unifi-vlan-switch-port": [
    "ports",
    "tagged",
    "unauth",
    "vlans"
  ],
  "sec-unraid-parity-array-math": [
    "data_n",
    "disk_tb",
    "par_tb",
    "used_tb"
  ],
  "sec-uptime-kuma-monitor-map": [
    "down_n",
    "mons",
    "p95_ms",
    "up_n"
  ],
  "sec-vaultwarden-backup-plan": [
    "vw_spec"
  ],
  "sec-wake-on-lan-inventory": [
    "bad_ip",
    "mac_ok",
    "magic_ok",
    "nodes"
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
        "poe_drp": "sec-poe-switch-cable-drop",
        "lxc_map": "sec-proxmox-lxc-unpriv-map",
        "pbs_prn": "sec-proxmox-pbs-prune-sim",
        "vm_ram": "sec-proxmox-vm-ram-overcommit",
        "rst_bud": "sec-restic-b2-offsite-budget",
    }

    def fn_check_poe(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        p = u.int_in(d["ports"], 1, 96)
        w = u.int_in(d["watts_p"], 1, 90)
        b = u.int_in(d["budget_w"], 10, 5000)
        m = u.int_in(d["drop_mv"], 0, 20000)
        if any(v is None for v in (p, w, b, m)):
            return u.inv(tid, "bad_input")
        ld = w * p
        rem = b - ld
        res = {"task_id": tid, "status": "valid"}
        res["total_w"] = ld
        res["head_w"] = rem
        res["poe_ok"] = (b >= ld) and (m <= 5000)
        return res

    def fn_check_lxc(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        val = d["lxc_conf"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        cfg = {}
        for item in [x.strip() for x in txt.split(";") if x.strip()]:
            if "=" not in item:
                return u.inv(tid, "bad_input")
            k, v = item.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in cfg:
                return u.inv(tid, "bad_input")
            cfg[k] = v
        if set(cfg) != {"unprivileged", "idmap", "subuid_max", "features"}:
            return u.inv(tid, "bad_input")
        up = cfg["unprivileged"]
        if up not in ("0", "1"):
            return u.inv(tid, "bad_input")
        cap = u.csv_int(cfg["subuid_max"], 65536, 10000000)
        if cap is None:
            return u.inv(tid, "bad_input")
        rows = [r.strip() for r in cfg["idmap"].split(",") if r.strip()]
        if not rows:
            return u.inv(tid, "bad_input")
        top_h = 0
        bad_root = False
        bad_cap = False
        for row in rows:
            cols = [c.strip() for c in row.split("/")]
            if len(cols) != 4 or cols[0] not in ("u", "g"):
                return u.inv(tid, "bad_input")
            c0 = u.csv_int(cols[1], 0, 65535)
            h0 = u.csv_int(cols[2], 0, 10000000)
            cnt = u.csv_int(cols[3], 1, 1000000)
            if any(x is None for x in (c0, h0, cnt)):
                return u.inv(tid, "bad_input")
            if h0 < 1000:
                bad_root = True
            hi = h0 + cnt
            top_h = hi if hi > top_h else top_h
            if hi > cap:
                bad_cap = True
        f_val = cfg["features"]
        bad_f = False
        if f_val != "none":
            items = [x.strip() for x in f_val.split(",") if x.strip()]
            if not items:
                return u.inv(tid, "bad_input")
            for it in items:
                if "=" not in it:
                    return u.inv(tid, "bad_input")
                fk, fv = it.split("=", 1)
                fk, fv = fk.strip(), fv.strip()
                if not fk or not fv:
                    return u.inv(tid, "bad_input")
                if (fk == "mount" and fv in ("cifs", "nfs")) or (fk == "mknod" and fv == "1"):
                    bad_f = True
        errs = []
        if up != "1":
            errs.append("privileged_ct")
        if bad_root:
            errs.append("host_root_mapped")
        if bad_cap:
            errs.append("idmap_exceeds_subuid")
        if bad_f:
            errs.append("unsafe_feature")
        errs_s = sorted(errs)
        return {
            "task_id": tid,
            "status": "valid",
            "mapped_count": len(rows),
            "max_host_id": top_h,
            "failed_checks": errs_s,
            "map_ok": not errs_s,
        }

    def fn_check_pbs(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        s = u.int_in(d["snaps"], 1, 50000)
        k = u.int_in(d["keep_n"], 1, 50000)
        g = u.int_in(d["gb_each"], 1, 50000)
        c = u.int_in(d["cap_gb"], 10, 10**7)
        if any(v is None for v in (s, k, g, c)) or k > s:
            return u.inv(tid, "bad_input")
        tot = g * k
        res = {"task_id": tid, "status": "valid"}
        res["prune_n"] = s - k
        res["used_gb"] = tot
        res["fits_cap"] = c >= tot
        return res

    def fn_check_vmr(tid, d, u):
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
        v = u.int_in(d["vms"], 1, 500)
        a = u.int_in(d["alloc_gb"], 1, 100000)
        h = u.int_in(d["host_gb"], 4, 100000)
        r = u.int_in(d["res_gb"], 1, 50000)
        if any(x is None for x in (v, a, h, r)) or r >= h:
            return u.inv(tid, "bad_input")
        free = h - r
        out = {"task_id": tid, "status": "valid"}
        out["avail_gb"] = free
        out["commit_bps"] = rhe(a * 10000, free)
        out["ram_ok"] = free >= a
        return out

    def fn_check_rst(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        gone = [k for k in req if d.get(k) is None]
        if gone:
            return u.need(tid, gone)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        t = u.int_in(d["tb_cnt"], 1, 5000)
        r = u.int_in(d["rate_c"], 10, 5000)
        e = u.int_in(d["egress_c"], 0, 500000)
        c = u.int_in(d["cap_c"], 10, 5 * 10**6)
        if any(v is None for v in (t, r, e, c)):
            return u.inv(tid, "bad_input")
        sm = e + r * t
        rem = c - sm
        res = {"task_id": tid, "status": "valid"}
        res["total_c"] = sm
        res["var_c"] = rem
        res["in_budget"] = c >= sm
        return res

    CHECK_FNS = {
        "sec-poe-switch-cable-drop": fn_check_poe,
        "sec-proxmox-lxc-unpriv-map": fn_check_lxc,
        "sec-proxmox-pbs-prune-sim": fn_check_pbs,
        "sec-proxmox-vm-ram-overcommit": fn_check_vmr,
        "sec-restic-b2-offsite-budget": fn_check_rst,
    }
    return CHECK_FNS


def _init_b1():
    ROUTES = {
        "ssh_bst": "sec-reverse-ssh-bastion",
        "sdr_hlt": "sec-sdr-adsb-feed-health",
        "ir_cod": "sec-smart-ir-blaster-codes",
        "irr_et": "sec-smart-irrigation-et-calc",
        "dns_spl": "sec-split-dns-local-arpa",
    }

    def fn_check_bst(tid, d, u):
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
        t = u.int_in(d["tunnels"], 1, 5000)
        k = u.int_in(d["key_ok"], 0, 5000)
        p = u.int_in(d["pwd_on"], 0, 5000)
        s = u.int_in(d["idle_s"], 10, 7200)
        if any(v is None for v in (t, k, p, s)) or k > t:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["key_bps"] = rhe(k * 10000, t)
        res["unauth_n"] = t - k
        res["bst_ok"] = (k == t) and (p == 0) and (s <= 600)
        return res

    def fn_check_sdr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        m = u.int_in(d["msgs_m"], 0, 500000)
        mn = u.int_in(d["min_m"], 1, 500000)
        r = u.int_in(d["range_nm"], 1, 500)
        dr = u.int_in(d["drop_n"], 0, 50000)
        if any(v is None for v in (m, mn, r, dr)):
            return u.inv(tid, "bad_input")
        diff = m - mn
        out = {"task_id": tid, "status": "valid"}
        out["msg_margin"] = diff
        out["range_nm"] = r
        out["feed_ok"] = (m >= mn) and (dr == 0)
        return out

    def fn_check_irc(tid, d, u):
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
        c = u.int_in(d["cmds"], 1, 5000)
        m = u.int_in(d["mapped"], 0, 5000)
        dp = u.int_in(d["dup_hex"], 0, 5000)
        k = u.int_in(d["khz_val"], 30, 60)
        if any(v is None for v in (c, m, dp, k)) or m > c:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["map_bps"] = rhe(m * 10000, c)
        res["unmapped"] = c - m
        res["ir_ok"] = (m == c) and (dp == 0)
        return res

    def fn_check_irr(tid, d, u):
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
        e = u.int_in(d["et_mm"], 1, 500)
        r = u.int_in(d["rain_mm"], 0, 500)
        k = u.int_in(d["kc_pct"], 20, 150)
        c = u.int_in(d["cap_mm"], 1, 500)
        if any(v is None for v in (e, r, k, c)):
            return u.inv(tid, "bad_input")
        nd = rhe(k * e, 100)
        app = nd - r if nd > r else 0
        out = {"task_id": tid, "status": "valid"}
        out["crop_mm"] = nd
        out["apply_mm"] = app
        out["within_cap"] = c >= app
        return out

    def fn_check_dsp(tid, d, u):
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
        z = u.int_in(d["zones"], 1, 5000)
        s = u.int_in(d["signed"], 0, 5000)
        l = u.int_in(d["leaks"], 0, 5000)
        t = u.int_in(d["ttl_s"], 30, 86400)
        if any(v is None for v in (z, s, l, t)) or s > z:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["sig_bps"] = rhe(s * 10000, z)
        res["unsigned"] = z - s
        res["dns_ok"] = (s == z) and (l == 0)
        return res

    CHECK_FNS = {
        "sec-reverse-ssh-bastion": fn_check_bst,
        "sec-sdr-adsb-feed-health": fn_check_sdr,
        "sec-smart-ir-blaster-codes": fn_check_irc,
        "sec-smart-irrigation-et-calc": fn_check_irr,
        "sec-split-dns-local-arpa": fn_check_dsp,
    }
    return CHECK_FNS


def _init_b2():
    ROUTES = {
        "arp_aud": "sec-subnet-arp-rogue-audit",
        "hyp_bak": "sec-synology-hyperbackup-chk",
        "ts_rtr": "sec-tailscale-subnet-router",
        "tas_rul": "sec-tasmota-rule-syntax",
        "zfs_scr": "sec-truenas-scrub-smart-plan",
    }

    def fn_check_arp(tid, d, u):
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
        h = u.int_in(d["hosts"], 1, 50000)
        k = u.int_in(d["known"], 0, 50000)
        r = u.int_in(d["rogue"], 0, 50000)
        dp = u.int_in(d["dup_mac"], 0, 50000)
        if any(v is None for v in (h, k, r, dp)) or k + r != h:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["known_bps"] = rhe(k * 10000, h)
        res["rogue_cnt"] = r
        res["net_clean"] = (r == 0) and (dp == 0)
        return res

    def fn_check_hyp(tid, d, u):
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
        j = u.int_in(d["jobs"], 1, 5000)
        o = u.int_in(d["ok_jobs"], 0, 5000)
        a = u.int_in(d["age_hrs"], 0, 5000)
        m = u.int_in(d["max_hrs"], 1, 5000)
        if any(v is None for v in (j, o, a, m)) or o > j:
            return u.inv(tid, "bad_input")
        ok_a = a <= m
        out = {"task_id": tid, "status": "valid"}
        out["ok_bps"] = rhe(o * 10000, j)
        out["fresh"] = ok_a
        out["bak_ok"] = (o == j) and ok_a
        return out

    def fn_check_tsr(tid, d, u):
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
        r = u.int_in(d["routes"], 1, 5000)
        a = u.int_in(d["approved"], 0, 5000)
        o = u.int_in(d["overlap"], 0, 5000)
        p = u.int_in(d["peers"], 1, 5000)
        if any(v is None for v in (r, a, o, p)) or a > r:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["app_bps"] = rhe(a * 10000, r)
        res["pending_r"] = r - a
        res["rtr_ok"] = (a == r) and (o == 0)
        return res

    def fn_check_tas(tid, d, u):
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
        r = u.int_in(d["rules"], 1, 500)
        v = u.int_in(d["valid_r"], 0, 500)
        c = u.int_in(d["chars_n"], 1, 5000)
        m = u.int_in(d["max_ch"], 10, 5000)
        if any(x is None for x in (r, v, c, m)) or v > r:
            return u.inv(tid, "bad_input")
        ok_l = c <= m
        out = {"task_id": tid, "status": "valid"}
        out["valid_bps"] = rhe(v * 10000, r)
        out["len_ok"] = ok_l
        out["tas_ok"] = (v == r) and ok_l
        return out

    def fn_check_zfs(tid, d, u):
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
        ds = u.int_in(d["disks"], 1, 500)
        h = u.int_in(d["healthy"], 0, 500)
        c = u.int_in(d["chksum_e"], 0, 50000)
        dy = u.int_in(d["days_ago"], 0, 3650)
        if any(v is None for v in (ds, h, c, dy)) or h > ds:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["hlth_bps"] = rhe(h * 10000, ds)
        res["degraded"] = ds - h
        res["pool_ok"] = (h == ds) and (c == 0) and (dy <= 30)
        return res

    CHECK_FNS = {
        "sec-subnet-arp-rogue-audit": fn_check_arp,
        "sec-synology-hyperbackup-chk": fn_check_hyp,
        "sec-tailscale-subnet-router": fn_check_tsr,
        "sec-tasmota-rule-syntax": fn_check_tas,
        "sec-truenas-scrub-smart-plan": fn_check_zfs,
    }
    return CHECK_FNS


def _init_b3():
    ROUTES = {
        "vln_prt": "sec-unifi-vlan-switch-port",
        "unr_par": "sec-unraid-parity-array-math",
        "kum_mon": "sec-uptime-kuma-monitor-map",
        "vlt_bak": "sec-vaultwarden-backup-plan",
        "wol_inv": "sec-wake-on-lan-inventory",
    }

    def fn_check_vln(tid, d, u):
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
        p = u.int_in(d["ports"], 1, 500)
        t = u.int_in(d["tagged"], 0, 500)
        un = u.int_in(d["unauth"], 0, 500)
        v = u.int_in(d["vlans"], 1, 4094)
        if any(x is None for x in (p, t, un, v)) or t > p:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["tag_bps"] = rhe(t * 10000, p)
        res["untagged"] = p - t
        res["sw_ok"] = (t == p) and (un == 0)
        return res

    def fn_check_unr(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        n = u.int_in(d["data_n"], 1, 30)
        dk = u.int_in(d["disk_tb"], 1, 50)
        p = u.int_in(d["par_tb"], 1, 50)
        us = u.int_in(d["used_tb"], 0, 1500)
        if any(v is None for v in (n, dk, p, us)):
            return u.inv(tid, "bad_input")
        tot = dk * n
        rem = tot - us
        out = {"task_id": tid, "status": "valid"}
        out["cap_tb"] = tot
        out["free_tb"] = rem
        out["par_ok"] = (p >= dk) and (tot >= us)
        return out

    def fn_check_kum(tid, d, u):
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
        m = u.int_in(d["mons"], 1, 5000)
        up = u.int_in(d["up_n"], 0, 5000)
        dn = u.int_in(d["down_n"], 0, 5000)
        p = u.int_in(d["p95_ms"], 1, 60000)
        if any(v is None for v in (m, up, dn, p)) or up + dn != m:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["up_bps"] = rhe(up * 10000, m)
        res["down_cnt"] = dn
        res["all_up"] = (dn == 0) and (p <= 500)
        return res

    def fn_check_vlt(tid, d, u):
        if type(d) is not dict:
            return u.inv(tid, "bad_input")
        req = REQ_FIELDS[tid]
        absent = [k for k in req if d.get(k) is None]
        if absent:
            return u.need(tid, absent)
        if set(d) - set(req):
            return u.inv(tid, "bad_input")
        val = d["vw_spec"]
        if not isinstance(val, str) or not val.isascii() or "\n" in val or "\r" in val:
            return u.inv(tid, "bad_input")
        txt = val.strip()
        if len(txt) < 1 or len(txt) > 2000:
            return u.inv(tid, "bad_input")
        cfg = {}
        for item in [x.strip() for x in txt.split(";") if x.strip()]:
            if "=" not in item:
                return u.inv(tid, "bad_input")
            k, v = item.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in cfg:
                return u.inv(tid, "bad_input")
            cfg[k] = v
        if set(cfg) != {"signups_allowed", "admin_token_mode", "backup_method", "encrypted_offsite", "retention_days"}:
            return u.inv(tid, "bad_input")
        s_on = u.csv_bool(cfg["signups_allowed"])
        tok = cfg["admin_token_mode"]
        meth = cfg["backup_method"]
        enc = u.csv_bool(cfg["encrypted_offsite"])
        ret = u.csv_int(cfg["retention_days"], 1, 365)
        if any(x is None for x in (s_on, enc, ret)):
            return u.inv(tid, "bad_input")
        if tok not in ("argon2", "plain", "disabled") or meth not in ("sqlite3_backup", "cp", "tar"):
            return u.inv(tid, "bad_input")
        bad = []
        if s_on:
            bad.append("open_signups")
        if tok == "plain":
            bad.append("plaintext_admin_token")
        if meth != "sqlite3_backup":
            bad.append("unsafe_db_copy")
        if not enc:
            bad.append("no_offsite_enc")
        if ret < 14:
            bad.append("short_retention")
        bad_s = sorted(bad)
        return {
            "task_id": tid,
            "status": "valid",
            "fail_count": len(bad_s),
            "failed_checks": bad_s,
            "plan_ok": not bad_s,
        }

    def fn_check_wol(tid, d, u):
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
        n = u.int_in(d["nodes"], 1, 5000)
        m = u.int_in(d["mac_ok"], 0, 5000)
        g = u.int_in(d["magic_ok"], 0, 5000)
        b = u.int_in(d["bad_ip"], 0, 5000)
        if any(v is None for v in (n, m, g, b)) or m > n or g > n:
            return u.inv(tid, "bad_input")
        res = {"task_id": tid, "status": "valid"}
        res["mac_bps"] = rhe(m * 10000, n)
        res["miss_mac"] = n - m
        res["wol_ok"] = (m == n) and (g == n) and (b == 0)
        return res

    CHECK_FNS = {
        "sec-unifi-vlan-switch-port": fn_check_vln,
        "sec-unraid-parity-array-math": fn_check_unr,
        "sec-uptime-kuma-monitor-map": fn_check_kum,
        "sec-vaultwarden-backup-plan": fn_check_vlt,
        "sec-wake-on-lan-inventory": fn_check_wol,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Cat5e/6 drops + PoE devices to af/at/bt class & PSU budget": "sec-poe-switch-cable-drop",
  "Proxmox LXC /etc/pve/lxc/*.conf to unprivileged & idmap lint": "sec-proxmox-lxc-unpriv-map",
  "Proxmox Backup Server prune policy to snapshot survival sim": "sec-proxmox-pbs-prune-sim",
  "Proxmox host specs + VM/LXC list to RAM & ZFS ARC fit check": "sec-proxmox-vm-ram-overcommit",
  "Backup TB, daily churn GB & B2/R2 rates to monthly cent cost": "sec-restic-b2-offsite-budget",
  "VPS-to-homelab autossh tunnel spec to systemd service unit": "sec-reverse-ssh-bastion",
  "Local readsb/dump1090 ADS-B JSON stats to gain & range card": "sec-sdr-adsb-feed-health",
  "ESPHome/Broadlink IR remote JSON to protocol & button coverage": "sec-smart-ir-blaster-codes",
  "Rain mm, soil moisture % & zone GPM table to skip/run schedule": "sec-smart-irrigation-et-calc",
  "Homelab internal DNS records to RFC 8375 .home.arpa check": "sec-split-dns-local-arpa",
  "arp-scan JSONL vs known LAN MAC inventory to rogue device list": "sec-subnet-arp-rogue-audit",
  "Synology shares + HyperBackup jobs to unbacked-up share audit": "sec-synology-hyperbackup-chk",
  "Homelab Tailscale subnet router flags to LAN CIDR overlap": "sec-tailscale-subnet-router",
  "Tasmota Rule1/2/3 strings to 511-char cap & ON..ENDON lint": "sec-tasmota-rule-syntax",
  "TrueNAS ZFS pools & disks to staggered SMART & scrub cron": "sec-truenas-scrub-smart-plan",
  "UniFi switch port & VLAN profile table to trunk & PVID audit": "sec-unifi-vlan-switch-port",
  "Unraid disk size table to parity rule & usable TB math": "sec-unraid-parity-array-math",
  "Homelab service list to Uptime Kuma JSON monitor definitions": "sec-uptime-kuma-monitor-map",
  "Vaultwarden Compose + backup spec to signup & sqlite3 .backup": "sec-vaultwarden-backup-plan",
  "Homelab Wake-on-LAN host table to MAC-48 & broadcast checks": "sec-wake-on-lan-inventory"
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
    if len(st) <= 30 and st.isascii() and (st.isdigit() or (st.startswith("-") and len(st) > 1 and st[1:].isdigit())):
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
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Include every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Keep every [...] as a JSON array (even 1-element [x]), keep every quoted string as one JSON string verbatim (never unquote numeric strings or split on ; | =), and keep unquoted numbers/booleans exact."]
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
