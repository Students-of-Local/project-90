#!/usr/bin/env python3
"""Deterministic renderer for sec-poe-switch-cable-drop."""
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

    def fn_render_poe(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["ports"], 1, 96)
        wp = u.int_in(d["watts_p"], 1, 90)
        bw = u.int_in(d["budget_w"], 10, 5000)
        dm = u.int_in(d["drop_mv"], 0, 20000)
        if None in (pt, wp, bw, dm):
            return u.inv(tid, "bad_input")
        tw = pt * wp
        hw = bw - tw
        return {
            "task_id": tid,
            "status": "valid",
            "total_w": tw,
            "head_w": hw,
            "poe_ok": hw >= 0 and dm <= 5000,
        }

    def fn_render_lxc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["lxc_conf"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in [p.strip() for p in s.split(";") if p.strip()]:
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            k, v = seg.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"unprivileged", "idmap", "subuid_max", "features"}:
            return u.inv(tid, "bad_input")
        unpriv = kv["unprivileged"]
        if unpriv not in ("0", "1"):
            return u.inv(tid, "bad_input")
        smax = u.csv_int(kv["subuid_max"], 65536, 10000000)
        if smax is None:
            return u.inv(tid, "bad_input")
        maps = [m.strip() for m in kv["idmap"].split(",") if m.strip()]
        if not maps:
            return u.inv(tid, "bad_input")
        max_hid = 0
        host_root = False
        over_sub = False
        for mp in maps:
            parts = [x.strip() for x in mp.split("/")]
            if len(parts) != 4 or parts[0] not in ("u", "g"):
                return u.inv(tid, "bad_input")
            cs = u.csv_int(parts[1], 0, 65535)
            hs = u.csv_int(parts[2], 0, 10000000)
            ln = u.csv_int(parts[3], 1, 1000000)
            if None in (cs, hs, ln):
                return u.inv(tid, "bad_input")
            if hs < 1000:
                host_root = True
            end_h = hs + ln
            if end_h > max_hid:
                max_hid = end_h
            if end_h > smax:
                over_sub = True
        feat_raw = kv["features"]
        unsafe_feat = False
        if feat_raw != "none":
            ftoks = [f.strip() for f in feat_raw.split(",") if f.strip()]
            if not ftoks:
                return u.inv(tid, "bad_input")
            for ft in ftoks:
                if "=" not in ft:
                    return u.inv(tid, "bad_input")
                fk, fv = ft.split("=", 1)
                fk, fv = fk.strip(), fv.strip()
                if not fk or not fv:
                    return u.inv(tid, "bad_input")
                if (fk == "mount" and fv in ("cifs", "nfs")) or (fk == "mknod" and fv == "1"):
                    unsafe_feat = True
        fails = []
        if unpriv != "1":
            fails.append("privileged_ct")
        if host_root:
            fails.append("host_root_mapped")
        if over_sub:
            fails.append("idmap_exceeds_subuid")
        if unsafe_feat:
            fails.append("unsafe_feature")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "mapped_count": len(maps),
            "max_host_id": max_hid,
            "failed_checks": fails,
            "map_ok": len(fails) == 0,
        }

    def fn_render_pbs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        sn = u.int_in(d["snaps"], 1, 50000)
        kn = u.int_in(d["keep_n"], 1, 50000)
        ge = u.int_in(d["gb_each"], 1, 50000)
        cg = u.int_in(d["cap_gb"], 10, 10**7)
        if None in (sn, kn, ge, cg) or kn > sn:
            return u.inv(tid, "bad_input")
        pr = sn - kn
        ug = kn * ge
        return {
            "task_id": tid,
            "status": "valid",
            "prune_n": pr,
            "used_gb": ug,
            "fits_cap": ug <= cg,
        }

    def fn_render_vmr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        vm = u.int_in(d["vms"], 1, 500)
        ag = u.int_in(d["alloc_gb"], 1, 100000)
        hg = u.int_in(d["host_gb"], 4, 100000)
        rg = u.int_in(d["res_gb"], 1, 50000)
        if None in (vm, ag, hg, rg) or rg >= hg:
            return u.inv(tid, "bad_input")
        av = hg - rg
        obps = u.div_he(ag * 10000, av)
        return {
            "task_id": tid,
            "status": "valid",
            "avail_gb": av,
            "commit_bps": obps,
            "ram_ok": ag <= av,
        }

    def fn_render_rst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tb = u.int_in(d["tb_cnt"], 1, 5000)
        rc = u.int_in(d["rate_c"], 10, 5000)
        ec = u.int_in(d["egress_c"], 0, 500000)
        cc = u.int_in(d["cap_c"], 10, 5 * 10**6)
        if None in (tb, rc, ec, cc):
            return u.inv(tid, "bad_input")
        tc = tb * rc + ec
        vc = cc - tc
        return {
            "task_id": tid,
            "status": "valid",
            "total_c": tc,
            "var_c": vc,
            "in_budget": vc >= 0,
        }

    RENDER_FNS = {
        "sec-poe-switch-cable-drop": fn_render_poe,
        "sec-proxmox-lxc-unpriv-map": fn_render_lxc,
        "sec-proxmox-pbs-prune-sim": fn_render_pbs,
        "sec-proxmox-vm-ram-overcommit": fn_render_vmr,
        "sec-restic-b2-offsite-budget": fn_render_rst,
    }
    return RENDER_FNS


def _init_b1():
    ROUTES = {
        "ssh_bst": "sec-reverse-ssh-bastion",
        "sdr_hlt": "sec-sdr-adsb-feed-health",
        "ir_cod": "sec-smart-ir-blaster-codes",
        "irr_et": "sec-smart-irrigation-et-calc",
        "dns_spl": "sec-split-dns-local-arpa",
    }

    def fn_render_bst(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        tn = u.int_in(d["tunnels"], 1, 5000)
        ko = u.int_in(d["key_ok"], 0, 5000)
        po = u.int_in(d["pwd_on"], 0, 5000)
        id_s = u.int_in(d["idle_s"], 10, 7200)
        if None in (tn, ko, po, id_s) or ko > tn:
            return u.inv(tid, "bad_input")
        kbps = u.div_he(ko * 10000, tn)
        return {
            "task_id": tid,
            "status": "valid",
            "key_bps": kbps,
            "unauth_n": tn - ko,
            "bst_ok": ko == tn and po == 0 and id_s <= 600,
        }

    def fn_render_sdr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mm = u.int_in(d["msgs_m"], 0, 500000)
        mn = u.int_in(d["min_m"], 1, 500000)
        rn = u.int_in(d["range_nm"], 1, 500)
        dn = u.int_in(d["drop_n"], 0, 50000)
        if None in (mm, mn, rn, dn):
            return u.inv(tid, "bad_input")
        mg = mm - mn
        return {
            "task_id": tid,
            "status": "valid",
            "msg_margin": mg,
            "range_nm": rn,
            "feed_ok": mg >= 0 and dn == 0,
        }

    def fn_render_irc(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        cm = u.int_in(d["cmds"], 1, 5000)
        mp = u.int_in(d["mapped"], 0, 5000)
        dh = u.int_in(d["dup_hex"], 0, 5000)
        kv = u.int_in(d["khz_val"], 30, 60)
        if None in (cm, mp, dh, kv) or mp > cm:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mp * 10000, cm)
        return {
            "task_id": tid,
            "status": "valid",
            "map_bps": mbps,
            "unmapped": cm - mp,
            "ir_ok": mp == cm and dh == 0,
        }

    def fn_render_irr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        et = u.int_in(d["et_mm"], 1, 500)
        rn = u.int_in(d["rain_mm"], 0, 500)
        kc = u.int_in(d["kc_pct"], 20, 150)
        cp = u.int_in(d["cap_mm"], 1, 500)
        if None in (et, rn, kc, cp):
            return u.inv(tid, "bad_input")
        cr = u.div_he(et * kc, 100)
        ap = max(0, cr - rn)
        return {
            "task_id": tid,
            "status": "valid",
            "crop_mm": cr,
            "apply_mm": ap,
            "within_cap": ap <= cp,
        }

    def fn_render_dsp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        zn = u.int_in(d["zones"], 1, 5000)
        sg = u.int_in(d["signed"], 0, 5000)
        lk = u.int_in(d["leaks"], 0, 5000)
        tt = u.int_in(d["ttl_s"], 30, 86400)
        if None in (zn, sg, lk, tt) or sg > zn:
            return u.inv(tid, "bad_input")
        sbps = u.div_he(sg * 10000, zn)
        return {
            "task_id": tid,
            "status": "valid",
            "sig_bps": sbps,
            "unsigned": zn - sg,
            "dns_ok": sg == zn and lk == 0,
        }

    RENDER_FNS = {
        "sec-reverse-ssh-bastion": fn_render_bst,
        "sec-sdr-adsb-feed-health": fn_render_sdr,
        "sec-smart-ir-blaster-codes": fn_render_irc,
        "sec-smart-irrigation-et-calc": fn_render_irr,
        "sec-split-dns-local-arpa": fn_render_dsp,
    }
    return RENDER_FNS


def _init_b2():
    ROUTES = {
        "arp_aud": "sec-subnet-arp-rogue-audit",
        "hyp_bak": "sec-synology-hyperbackup-chk",
        "ts_rtr": "sec-tailscale-subnet-router",
        "tas_rul": "sec-tasmota-rule-syntax",
        "zfs_scr": "sec-truenas-scrub-smart-plan",
    }

    def fn_render_arp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        hs = u.int_in(d["hosts"], 1, 50000)
        kn = u.int_in(d["known"], 0, 50000)
        rg = u.int_in(d["rogue"], 0, 50000)
        dm = u.int_in(d["dup_mac"], 0, 50000)
        if None in (hs, kn, rg, dm) or kn + rg != hs:
            return u.inv(tid, "bad_input")
        kbps = u.div_he(kn * 10000, hs)
        return {
            "task_id": tid,
            "status": "valid",
            "known_bps": kbps,
            "rogue_cnt": rg,
            "net_clean": rg == 0 and dm == 0,
        }

    def fn_render_hyp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        jb = u.int_in(d["jobs"], 1, 5000)
        ok = u.int_in(d["ok_jobs"], 0, 5000)
        ah = u.int_in(d["age_hrs"], 0, 5000)
        mh = u.int_in(d["max_hrs"], 1, 5000)
        if None in (jb, ok, ah, mh) or ok > jb:
            return u.inv(tid, "bad_input")
        obps = u.div_he(ok * 10000, jb)
        fr = ah <= mh
        return {
            "task_id": tid,
            "status": "valid",
            "ok_bps": obps,
            "fresh": fr,
            "bak_ok": ok == jb and fr,
        }

    def fn_render_tsr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rt = u.int_in(d["routes"], 1, 5000)
        ap = u.int_in(d["approved"], 0, 5000)
        ov = u.int_in(d["overlap"], 0, 5000)
        pr = u.int_in(d["peers"], 1, 5000)
        if None in (rt, ap, ov, pr) or ap > rt:
            return u.inv(tid, "bad_input")
        abps = u.div_he(ap * 10000, rt)
        return {
            "task_id": tid,
            "status": "valid",
            "app_bps": abps,
            "pending_r": rt - ap,
            "rtr_ok": ap == rt and ov == 0,
        }

    def fn_render_tas(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        rl = u.int_in(d["rules"], 1, 500)
        vr = u.int_in(d["valid_r"], 0, 500)
        ch = u.int_in(d["chars_n"], 1, 5000)
        mc = u.int_in(d["max_ch"], 10, 5000)
        if None in (rl, vr, ch, mc) or vr > rl:
            return u.inv(tid, "bad_input")
        vbps = u.div_he(vr * 10000, rl)
        lo = ch <= mc
        return {
            "task_id": tid,
            "status": "valid",
            "valid_bps": vbps,
            "len_ok": lo,
            "tas_ok": vr == rl and lo,
        }

    def fn_render_zfs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dk = u.int_in(d["disks"], 1, 500)
        hl = u.int_in(d["healthy"], 0, 500)
        ce = u.int_in(d["chksum_e"], 0, 50000)
        da = u.int_in(d["days_ago"], 0, 3650)
        if None in (dk, hl, ce, da) or hl > dk:
            return u.inv(tid, "bad_input")
        hbps = u.div_he(hl * 10000, dk)
        return {
            "task_id": tid,
            "status": "valid",
            "hlth_bps": hbps,
            "degraded": dk - hl,
            "pool_ok": hl == dk and ce == 0 and da <= 30,
        }

    RENDER_FNS = {
        "sec-subnet-arp-rogue-audit": fn_render_arp,
        "sec-synology-hyperbackup-chk": fn_render_hyp,
        "sec-tailscale-subnet-router": fn_render_tsr,
        "sec-tasmota-rule-syntax": fn_render_tas,
        "sec-truenas-scrub-smart-plan": fn_render_zfs,
    }
    return RENDER_FNS


def _init_b3():
    ROUTES = {
        "vln_prt": "sec-unifi-vlan-switch-port",
        "unr_par": "sec-unraid-parity-array-math",
        "kum_mon": "sec-uptime-kuma-monitor-map",
        "vlt_bak": "sec-vaultwarden-backup-plan",
        "wol_inv": "sec-wake-on-lan-inventory",
    }

    def fn_render_vln(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        pt = u.int_in(d["ports"], 1, 500)
        tg = u.int_in(d["tagged"], 0, 500)
        un = u.int_in(d["unauth"], 0, 500)
        vl = u.int_in(d["vlans"], 1, 4094)
        if None in (pt, tg, un, vl) or tg > pt:
            return u.inv(tid, "bad_input")
        tbps = u.div_he(tg * 10000, pt)
        return {
            "task_id": tid,
            "status": "valid",
            "tag_bps": tbps,
            "untagged": pt - tg,
            "sw_ok": tg == pt and un == 0,
        }

    def fn_render_unr(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        dn = u.int_in(d["data_n"], 1, 30)
        dt = u.int_in(d["disk_tb"], 1, 50)
        pt = u.int_in(d["par_tb"], 1, 50)
        ut = u.int_in(d["used_tb"], 0, 1500)
        if None in (dn, dt, pt, ut):
            return u.inv(tid, "bad_input")
        ct = dn * dt
        ft = ct - ut
        return {
            "task_id": tid,
            "status": "valid",
            "cap_tb": ct,
            "free_tb": ft,
            "par_ok": pt >= dt and ft >= 0,
        }

    def fn_render_kum(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        mn = u.int_in(d["mons"], 1, 5000)
        up = u.int_in(d["up_n"], 0, 5000)
        dn = u.int_in(d["down_n"], 0, 5000)
        pm = u.int_in(d["p95_ms"], 1, 60000)
        if None in (mn, up, dn, pm) or up + dn != mn:
            return u.inv(tid, "bad_input")
        ubps = u.div_he(up * 10000, mn)
        return {
            "task_id": tid,
            "status": "valid",
            "up_bps": ubps,
            "down_cnt": dn,
            "all_up": dn == 0 and pm <= 500,
        }

    def fn_render_vlt(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        raw = d["vw_spec"]
        if type(raw) is not str or not raw.isascii() or "\n" in raw or "\r" in raw:
            return u.inv(tid, "bad_input")
        s = raw.strip()
        if not s or len(s) > 2000:
            return u.inv(tid, "bad_input")
        kv = {}
        for seg in [p.strip() for p in s.split(";") if p.strip()]:
            if "=" not in seg:
                return u.inv(tid, "bad_input")
            k, v = seg.split("=", 1)
            k, v = k.strip(), v.strip()
            if not k or not v or k in kv:
                return u.inv(tid, "bad_input")
            kv[k] = v
        if set(kv.keys()) != {"signups_allowed", "admin_token_mode", "backup_method", "encrypted_offsite", "retention_days"}:
            return u.inv(tid, "bad_input")
        su = u.csv_bool(kv["signups_allowed"])
        at = kv["admin_token_mode"]
        bm = kv["backup_method"]
        eo = u.csv_bool(kv["encrypted_offsite"])
        rd = u.csv_int(kv["retention_days"], 1, 365)
        if su is None or eo is None or rd is None:
            return u.inv(tid, "bad_input")
        if at not in ("argon2", "plain", "disabled") or bm not in ("sqlite3_backup", "cp", "tar"):
            return u.inv(tid, "bad_input")
        fails = []
        if su:
            fails.append("open_signups")
        if at == "plain":
            fails.append("plaintext_admin_token")
        if bm != "sqlite3_backup":
            fails.append("unsafe_db_copy")
        if not eo:
            fails.append("no_offsite_enc")
        if rd < 14:
            fails.append("short_retention")
        fails.sort()
        return {
            "task_id": tid,
            "status": "valid",
            "fail_count": len(fails),
            "failed_checks": fails,
            "plan_ok": len(fails) == 0,
        }

    def fn_render_wol(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        miss = [k for k in REQ_FIELDS[tid] if k not in d or d[k] is None]
        if miss:
            return u.need(tid, miss)
        if any(k not in ALLOWED_FIELDS[tid] for k in d):
            return u.inv(tid, "bad_input")
        nd = u.int_in(d["nodes"], 1, 5000)
        mc = u.int_in(d["mac_ok"], 0, 5000)
        mg = u.int_in(d["magic_ok"], 0, 5000)
        bi = u.int_in(d["bad_ip"], 0, 5000)
        if None in (nd, mc, mg, bi) or mc > nd or mg > nd:
            return u.inv(tid, "bad_input")
        mbps = u.div_he(mc * 10000, nd)
        return {
            "task_id": tid,
            "status": "valid",
            "mac_bps": mbps,
            "miss_mac": nd - mc,
            "wol_ok": mc == nd and mg == nd and bi == 0,
        }

    RENDER_FNS = {
        "sec-unifi-vlan-switch-port": fn_render_vln,
        "sec-unraid-parity-array-math": fn_render_unr,
        "sec-uptime-kuma-monitor-map": fn_render_kum,
        "sec-vaultwarden-backup-plan": fn_render_vlt,
        "sec-wake-on-lan-inventory": fn_render_wol,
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
