#!/usr/bin/env python3
"""Deterministic renderer for sec-blackbox-exporter-yml."""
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
  "sec-blackbox-exporter-yml": "sec-blackbox-exporter-yml",
  "sec-btrfs-subvol-snapper": "sec-btrfs-subvol-snapper",
  "sec-buildah-oci-script-lint": "sec-buildah-oci-script-lint",
  "sec-buildkite-pipeline-lint": "sec-buildkite-pipeline-lint",
  "sec-caddy-nginx-rate-limit": "sec-caddy-nginx-rate-limit",
  "sec-distroless-base-migrate": "sec-distroless-base-migrate",
  "sec-dnf-automatic-conf": "sec-dnf-automatic-conf",
  "sec-docker-bake-hcl-lint": "sec-docker-bake-hcl-lint",
  "sec-docker-compose-depends": "sec-docker-compose-depends",
  "sec-docker-compose-limits": "sec-docker-compose-limits",
  "sec-incident-timeline-corr": "sec-incident-timeline-corr",
  "sec-jenkinsfile-agent-lint": "sec-jenkinsfile-agent-lint",
  "sec-journald-conf-audit": "sec-journald-conf-audit",
  "sec-keepalived-vrrp-lint": "sec-keepalived-vrrp-lint",
  "sec-lima-colima-vm-yaml": "sec-lima-colima-vm-yaml",
  "sec-nix-ci-cachix-audit": "sec-nix-ci-cachix-audit",
  "sec-nomad-job-hcl-lint": "sec-nomad-job-hcl-lint",
  "sec-ntp-clock-drift-audit": "sec-ntp-clock-drift-audit",
  "sec-oci-image-config-audit": "sec-oci-image-config-audit",
  "sec-oom-killer-dmesg-parse": "sec-oom-killer-dmesg-parse"
}
REQ_FIELDS = {
  "sec-blackbox-exporter-yml": [
    "valid_status_codes",
    "fail_if_ssl_not_present",
    "ip_protocol_fallback",
    "timeout_seconds"
  ],
  "sec-btrfs-subvol-snapper": [
    "excluded",
    "hourly",
    "daily",
    "weekly",
    "monthly",
    "yearly",
    "min_free",
    "quota"
  ],
  "sec-buildah-oci-script-lint": [
    "script",
    "rootless"
  ],
  "sec-buildkite-pipeline-lint": [
    "command",
    "queue",
    "concurrency_group",
    "retry_limit",
    "retry_codes",
    "wait_step"
  ],
  "sec-caddy-nginx-rate-limit": [
    "rps",
    "burst",
    "zone_mb",
    "status_code"
  ],
  "sec-distroless-base-migrate": [
    "base",
    "binary_path",
    "ca_certs",
    "uid"
  ],
  "sec-dnf-automatic-conf": [
    "config_file",
    "upgrade_type",
    "apply_updates",
    "emit_via",
    "timer"
  ],
  "sec-docker-bake-hcl-lint": [
    "targets",
    "group_refs",
    "platforms",
    "cache_from",
    "cache_to"
  ],
  "sec-docker-compose-depends": [
    "services",
    "healthy",
    "edges"
  ],
  "sec-docker-compose-limits": [
    "services"
  ],
  "sec-incident-timeline-corr": [
    "events"
  ],
  "sec-jenkinsfile-agent-lint": [
    "jenkinsfile"
  ],
  "sec-journald-conf-audit": [
    "journald_conf",
    "root_volume_bytes"
  ],
  "sec-keepalived-vrrp-lint": [
    "primary",
    "backup"
  ],
  "sec-lima-colima-vm-yaml": [
    "yaml",
    "host_cpus",
    "host_memory_gb",
    "host_disk_gb"
  ],
  "sec-nix-ci-cachix-audit": [
    "trigger",
    "secret_scope",
    "declared_systems",
    "checked_systems",
    "gc_max_gb"
  ],
  "sec-nomad-job-hcl-lint": [
    "job_name",
    "tasks",
    "network_ports",
    "service_ports",
    "restart_attempts",
    "restart_interval_sec"
  ],
  "sec-ntp-clock-drift-audit": [
    "reference_id",
    "stratum",
    "offset_us",
    "leap_status",
    "sources"
  ],
  "sec-oci-image-config-audit": [
    "user",
    "entrypoint",
    "cmd",
    "labels",
    "env"
  ],
  "sec-oom-killer-dmesg-parse": [
    "log"
  ]
}
ALLOWED_FIELDS = {k: set(v) for k, v in {
  "sec-blackbox-exporter-yml": [
    "fail_if_ssl_not_present",
    "ip_protocol_fallback",
    "timeout_seconds",
    "valid_status_codes"
  ],
  "sec-btrfs-subvol-snapper": [
    "daily",
    "excluded",
    "hourly",
    "min_free",
    "monthly",
    "quota",
    "weekly",
    "yearly"
  ],
  "sec-buildah-oci-script-lint": [
    "rootless",
    "script"
  ],
  "sec-buildkite-pipeline-lint": [
    "command",
    "concurrency_group",
    "queue",
    "retry_codes",
    "retry_limit",
    "wait_step"
  ],
  "sec-caddy-nginx-rate-limit": [
    "burst",
    "rps",
    "status_code",
    "zone_mb"
  ],
  "sec-distroless-base-migrate": [
    "base",
    "binary_path",
    "ca_certs",
    "tag",
    "uid"
  ],
  "sec-dnf-automatic-conf": [
    "apply_updates",
    "config_file",
    "emit_via",
    "tag",
    "timer",
    "upgrade_type"
  ],
  "sec-docker-bake-hcl-lint": [
    "cache_from",
    "cache_to",
    "group_refs",
    "platforms",
    "tag",
    "targets"
  ],
  "sec-docker-compose-depends": [
    "edges",
    "healthy",
    "services",
    "tag"
  ],
  "sec-docker-compose-limits": [
    "services",
    "tag"
  ],
  "sec-incident-timeline-corr": [
    "events",
    "window_minutes"
  ],
  "sec-jenkinsfile-agent-lint": [
    "jenkinsfile"
  ],
  "sec-journald-conf-audit": [
    "journald_conf",
    "root_volume_bytes"
  ],
  "sec-keepalived-vrrp-lint": [
    "backup",
    "primary"
  ],
  "sec-lima-colima-vm-yaml": [
    "host_cpus",
    "host_disk_gb",
    "host_memory_gb",
    "yaml"
  ],
  "sec-nix-ci-cachix-audit": [
    "checked_systems",
    "declared_systems",
    "gc_max_gb",
    "secret_scope",
    "trigger"
  ],
  "sec-nomad-job-hcl-lint": [
    "job_name",
    "network_ports",
    "restart_attempts",
    "restart_interval_sec",
    "service_ports",
    "tasks"
  ],
  "sec-ntp-clock-drift-audit": [
    "leap_status",
    "offset_us",
    "reference_id",
    "sources",
    "stratum"
  ],
  "sec-oci-image-config-audit": [
    "cmd",
    "entrypoint",
    "env",
    "labels",
    "user"
  ],
  "sec-oom-killer-dmesg-parse": [
    "log"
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
    def fn_render_blackbox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        req = ("valid_status_codes", "fail_if_ssl_not_present", "ip_protocol_fallback", "timeout_seconds")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        allow = {"valid_status_codes", "fail_if_ssl_not_present", "ip_protocol_fallback", "timeout_seconds"}
        for k in d:
            if k not in allow:
                return u.inv(tid, "invalid")
        codes = d["valid_status_codes"]
        if not isinstance(codes, list) or len(codes) < 1 or len(codes) > 16:
            return u.inv(tid, "invalid")
        out = []
        for c in codes:
            v = u.int_in(c, 100, 599)
            if v is None:
                return u.inv(tid, "invalid")
            out.append(v)
        if len(set(out)) != len(out):
            return u.inv(tid, "invalid")
        ssl = d["fail_if_ssl_not_present"]
        if not isinstance(ssl, bool) or ssl is not True:
            return u.inv(tid, "invalid")
        ip = d["ip_protocol_fallback"]
        if not isinstance(ip, bool):
            return u.inv(tid, "invalid")
        t = u.int_in(d["timeout_seconds"], 1, 120)
        if t is None:
            return u.inv(tid, "invalid")
        return {
            "task_id": tid, "status": "valid", "status_codes": sorted(out),
            "fail_if_ssl_not_present": True, "ip_protocol_fallback": ip, "timeout_seconds": t,
        }

    def fn_render_btrfs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        req = ("excluded", "hourly", "daily", "weekly", "monthly", "yearly", "min_free", "quota")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        allow = set(req)
        for k in d:
            if k not in allow:
                return u.inv(tid, "invalid")
        ex = d["excluded"]
        if not isinstance(ex, list) or len(ex) < 1 or len(ex) > 8:
            return u.inv(tid, "invalid")
        names = []
        for x in ex:
            if not isinstance(x, str) or len(x) < 1 or len(x) > 80:
                return u.inv(tid, "invalid")
            if x.startswith("/") or ".." in x:
                return u.inv(tid, "invalid")
            names.append(x)
        if len(set(names)) != len(names):
            return u.inv(tid, "invalid")
        vals = {}
        for name in ("hourly", "daily", "weekly", "monthly", "yearly"):
            v = u.int_in(d[name], 0, 10000)
            if v is None:
                return u.inv(tid, "invalid")
            vals[name] = v
        mf = u.int_in(d["min_free"], 1, 50)
        q = u.int_in(d["quota"], 1, 99)
        if mf is None or q is None or mf + q > 100:
            return u.inv(tid, "invalid")
        total = vals["hourly"] + vals["daily"] + vals["weekly"] + vals["monthly"] + vals["yearly"]
        return {
            "task_id": tid, "status": "valid", "excluded_count": len(names),
            "hourly": vals["hourly"], "daily": vals["daily"], "weekly": vals["weekly"],
            "monthly": vals["monthly"], "yearly": vals["yearly"], "total_timeline": total,
            "min_free": mf, "quota": q, "free_after_quota": 100 - mf - q,
        }

    def fn_render_buildah(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        req = ("script", "rootless")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        allow = {"script", "rootless"}
        for k in d:
            if k not in allow:
                return u.inv(tid, "invalid")
        s = d["script"]
        if not isinstance(s, str) or len(s) < 10 or len(s) > 1000:
            return u.inv(tid, "invalid")
        r = d["rootless"]
        if not isinstance(r, bool) or r is not True:
            return u.inv(tid, "invalid")
        low = s.lower()
        for tok in ("set -e", "buildah unshare", "buildah from", "buildah copy",
                    "buildah config", "buildah commit", "--workingdir", "--user"):
            if tok not in low:
                return u.inv(tid, "invalid")
        p_un = low.find("buildah unshare")
        p_from = low.find("buildah from")
        p_copy = low.find("buildah copy")
        p_cfg = low.find("buildah config")
        p_com = low.find("buildah commit")
        if not (p_un < p_from < p_copy < p_cfg < p_com):
            return u.inv(tid, "invalid")
        p_wd = low.find("--workingdir")
        p_user = low.find("--user")
        if not (p_cfg < p_wd < p_com and p_cfg < p_user < p_com):
            return u.inv(tid, "invalid")
        trap_pos = low.find("trap ")
        has_trap = ("trap " in low) and ("buildah rm" in low) and (p_from < trap_pos < p_com)
        has_cleanup_after = low.rfind("buildah rm") > p_com
        if not (has_trap or has_cleanup_after):
            return u.inv(tid, "invalid")
        return {
            "task_id": tid, "status": "valid", "rootless": True, "ordered": True,
            "has_trap": has_trap, "has_cleanup_after": has_cleanup_after, "command_count": 5,
        }

    def fn_render_buildkite(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        req = ("command", "queue", "concurrency_group", "retry_limit", "retry_codes", "wait_step")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        allow = set(req)
        for k in d:
            if k not in allow:
                return u.inv(tid, "invalid")
        cmd = d["command"]
        if not isinstance(cmd, str) or len(cmd) < 1 or len(cmd) > 200:
            return u.inv(tid, "invalid")
        q = u.str_id(d["queue"], 80)
        cg = u.str_id(d["concurrency_group"], 80)
        if q is None or cg is None:
            return u.inv(tid, "invalid")
        rl = u.int_in(d["retry_limit"], 0, 10)
        if rl is None:
            return u.inv(tid, "invalid")
        rc = d["retry_codes"]
        if not isinstance(rc, list) or len(rc) > 8:
            return u.inv(tid, "invalid")
        if rl == 0 and len(rc) != 0:
            return u.inv(tid, "invalid")
        if rl > 0 and len(rc) < 1:
            return u.inv(tid, "invalid")
        codes = []
        for c in rc:
            v = u.int_in(c, 1, 255)
            if v is None:
                return u.inv(tid, "invalid")
            codes.append(v)
        if len(set(codes)) != len(codes):
            return u.inv(tid, "invalid")
        w = d["wait_step"]
        if not isinstance(w, bool):
            return u.inv(tid, "invalid")
        return {
            "task_id": tid, "status": "valid", "retry_limit": rl,
            "retry_code_count": len(codes), "wait_step": w,
            "has_queue": True, "has_concurrency": True,
        }

    def fn_render_rate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        req = ("rps", "burst", "zone_mb", "status_code")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        allow = set(req)
        for k in d:
            if k not in allow:
                return u.inv(tid, "invalid")
        rps = u.int_in(d["rps"], 1, 100000)
        burst = u.int_in(d["burst"], 0, 100000)
        zone = u.int_in(d["zone_mb"], 1, 1000)
        status = u.int_in(d["status_code"], 100, 599)
        if rps is None or burst is None or zone is None or status is None:
            return u.inv(tid, "invalid")
        if status != 429:
            return u.inv(tid, "invalid")
        states = rps + burst
        min_zone = u.div_he(states, 16000)
        if min_zone < 1:
            min_zone = 1
        if zone < min_zone:
            return u.inv(tid, "invalid")
        return {
            "task_id": tid, "status": "valid", "rate_rps": rps, "burst": burst,
            "status_code": 429, "zone_mb": zone, "required_states": states,
            "states_per_mb": 16000, "allocated_states": zone * 16000, "min_zone_mb": min_zone,
        }

    RENDER_FNS = {
        "sec-blackbox-exporter-yml": fn_render_blackbox,
        "sec-btrfs-subvol-snapper": fn_render_btrfs,
        "sec-buildah-oci-script-lint": fn_render_buildah,
        "sec-buildkite-pipeline-lint": fn_render_buildkite,
        "sec-caddy-nginx-rate-limit": fn_render_rate,
    }


    return RENDER_FNS


def _init_b1():
    def fn_render_distroless(tid, d, u):
        req = ("base", "binary_path", "ca_certs", "uid")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if "tag" in d and (type(d["tag"]) is not str or len(d["tag"]) < 1 or len(d["tag"]) > 40):
            return u.inv(tid, "bad_tag")
        base = d["base"]
        if type(base) is not str or base not in ("distroless/static", "distroless/base", "chainguard/static", "chainguard/base"):
            return u.inv(tid, "bad_base")
        bp = d["binary_path"]
        if type(bp) is not str or len(bp) < 2 or len(bp) > 80 or bp[0] != "/" or any(c.isspace() for c in bp):
            return u.inv(tid, "bad_binary_path")
        ca = d["ca_certs"]
        if type(ca) is not bool or ca is not True:
            return u.inv(tid, "bad_ca_certs")
        uid = u.int_in(d["uid"], 0, 65535)
        if uid is None or uid != 65532:
            return u.inv(tid, "bad_uid")
        return {"task_id": tid, "status": "valid", "base": base, "binary_path": bp, "ca_certs": True, "uid": 65532}

    def fn_render_dnf(tid, d, u):
        req = ("config_file", "upgrade_type", "apply_updates", "emit_via", "timer")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if "tag" in d and (type(d["tag"]) is not str or len(d["tag"]) < 1 or len(d["tag"]) > 40):
            return u.inv(tid, "bad_tag")
        cf = d["config_file"]
        if type(cf) is not str or len(cf) < 2 or len(cf) > 80 or cf[0] != "/" or any(c.isspace() for c in cf):
            return u.inv(tid, "bad_config_file")
        ut = d["upgrade_type"]
        if type(ut) is not str or ut != "security":
            return u.inv(tid, "bad_upgrade_type")
        au = d["apply_updates"]
        if type(au) is not bool or au is not True:
            return u.inv(tid, "bad_apply_updates")
        ev = d["emit_via"]
        if type(ev) is not str or ev not in ("stdio", "email", "motd"):
            return u.inv(tid, "bad_emit_via")
        tm = d["timer"]
        if type(tm) is not str or tm not in ("daily", "weekly"):
            return u.inv(tid, "bad_timer")
        return {"task_id": tid, "status": "valid", "config_file": cf, "upgrade_type": "security", "apply_updates": True, "emit_via": ev, "timer": tm}

    def fn_render_bake(tid, d, u):
        req = ("targets", "group_refs", "platforms", "cache_from", "cache_to")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if "tag" in d and (type(d["tag"]) is not str or len(d["tag"]) < 1 or len(d["tag"]) > 40):
            return u.inv(tid, "bad_tag")
        tg = d["targets"]
        if type(tg) is not list or len(tg) < 1 or len(tg) > 20:
            return u.inv(tid, "bad_targets")
        tset = set()
        for t in tg:
            if type(t) is not str or len(t) < 1 or len(t) > 40 or t in tset or any(c.isspace() for c in t):
                return u.inv(tid, "bad_targets")
            tset.add(t)
        gr = d["group_refs"]
        if type(gr) is not list or len(gr) > 20:
            return u.inv(tid, "bad_group_refs")
        for g in gr:
            if type(g) is not str or g not in tset:
                return u.inv(tid, "bad_group_refs")
        pf = d["platforms"]
        if type(pf) is not list or len(pf) < 1 or len(pf) > 8:
            return u.inv(tid, "bad_platforms")
        for p in pf:
            if type(p) is not str or p not in ("linux/amd64", "linux/arm64"):
                return u.inv(tid, "bad_platforms")
        for key in ("cache_from", "cache_to"):
            v = d[key]
            good = type(v) is str and 6 <= len(v) <= 120 and v.startswith("type=") and not any(c.isspace() for c in v)
            if good:
                for part in v.split(","):
                    if "=" not in part:
                        good = False
                        break
                    k2, v2 = part.split("=", 1)
                    if not k2 or not v2:
                        good = False
                        break
            if not good:
                return u.inv(tid, "bad_" + key)
        return {"task_id": tid, "status": "valid", "targets": tg, "group_refs": gr, "platforms": pf, "cache_from": d["cache_from"], "cache_to": d["cache_to"]}

    def fn_render_compose_depends(tid, d, u):
        req = ("services", "healthy", "edges")
        miss = [k for k in req if k not in d]
        if miss:
            return u.need(tid, miss)
        if "tag" in d and (type(d["tag"]) is not str or len(d["tag"]) < 1 or len(d["tag"]) > 40):
            return u.inv(tid, "bad_tag")
        sv = d["services"]
        if type(sv) is not list or len(sv) < 1 or len(sv) > 20:
            return u.inv(tid, "bad_services")
        sset = set()
        for s in sv:
            if type(s) is not str or len(s) < 1 or len(s) > 40 or s in sset or any(c.isspace() or c in ":>" for c in s):
                return u.inv(tid, "bad_services")
            sset.add(s)
        hl = d["healthy"]
        if type(hl) is not list or len(hl) > 20:
            return u.inv(tid, "bad_healthy")
        hset = set()
        for h in hl:
            if type(h) is not str or h not in sset:
                return u.inv(tid, "bad_healthy")
            hset.add(h)
        ed = d["edges"]
        if type(ed) is not list or len(ed) > 40:
            return u.inv(tid, "bad_edges")
        pairs = []
        for e in ed:
            if type(e) is not str or len(e) > 80 or e.count(">") != 1:
                return u.inv(tid, "bad_edge")
            left, right = e.split(">")
            if ":" in right:
                parent, cond = right.split(":", 1)
                if ":" in parent or cond not in ("service_healthy", "service_started"):
                    return u.inv(tid, "bad_edge")
            else:
                parent = right
                cond = "service_started"
            if left not in sset or parent not in sset or left == parent:
                return u.inv(tid, "bad_edge")
            if cond == "service_healthy" and parent not in hset:
                return u.inv(tid, "bad_healthcheck")
            pairs.append((left, parent))
        indeg = {s: 0 for s in sv}
        out = {s: [] for s in sv}
        for a, b in pairs:
            out[a].append(b)
            indeg[b] += 1
        stack = [s for s in sv if indeg[s] == 0]
        seen = 0
        while stack:
            cur = stack.pop()
            seen += 1
            for nxt in out[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    stack.append(nxt)
        if seen != len(sv):
            return u.inv(tid, "cycle")
        return {"task_id": tid, "status": "valid", "services": sv, "healthy": hl, "edges": ed, "acyclic": True}

    def fn_render_compose_limits(tid, d, u):
        if "services" not in d:
            return u.need(tid, ["services"])
        if "tag" in d and (type(d["tag"]) is not str or len(d["tag"]) < 1 or len(d["tag"]) > 40):
            return u.inv(tid, "bad_tag")
        sv = d["services"]
        if type(sv) is not list or len(sv) < 1 or len(sv) > 20:
            return u.inv(tid, "bad_services")
        keys = ("name", "mem_mb", "cpu_millis", "init", "log_driver", "max_size", "max_file")
        names = set()
        out = []
        for item in sv:
            if type(item) is not dict:
                return u.inv(tid, "bad_service")
            if len(item) != 7 or any(k not in item for k in keys) or any(type(k) is not str or k not in keys for k in item):
                return u.inv(tid, "bad_service")
            nm = item["name"]
            if type(nm) is not str or len(nm) < 1 or len(nm) > 40 or nm in names or any(c.isspace() for c in nm):
                return u.inv(tid, "bad_name")
            names.add(nm)
            mem = u.int_in(item["mem_mb"], 16, 1048576)
            if mem is None:
                return u.inv(tid, "bad_mem")
            cpu = u.int_in(item["cpu_millis"], 10, 100000)
            if cpu is None:
                return u.inv(tid, "bad_cpu")
            ini = item["init"]
            if type(ini) is not bool or ini is not True:
                return u.inv(tid, "bad_init")
            ld = item["log_driver"]
            if type(ld) is not str or ld != "json-file":
                return u.inv(tid, "bad_log_driver")
            ms = item["max_size"]
            if type(ms) is not str or len(ms) < 2 or len(ms) > 10:
                return u.inv(tid, "bad_max_size")
            body = ms[:-1] if ms[-1] in "kKmMgG" else ms
            if not body or body[0] == "0" or any(c < "0" or c > "9" for c in body):
                return u.inv(tid, "bad_max_size")
            mf = u.int_in(item["max_file"], 1, 100)
            if mf is None:
                return u.inv(tid, "bad_max_file")
            out.append({"name": nm, "mem_mb": mem, "cpu_millis": cpu, "init": True, "log_driver": "json-file", "max_size": ms, "max_file": mf})
        return {"task_id": tid, "status": "valid", "services": out}

    RENDER_FNS = {
        "sec-distroless-base-migrate": fn_render_distroless,
        "sec-dnf-automatic-conf": fn_render_dnf,
        "sec-docker-bake-hcl-lint": fn_render_bake,
        "sec-docker-compose-depends": fn_render_compose_depends,
        "sec-docker-compose-limits": fn_render_compose_limits,
    }
    return RENDER_FNS


def _init_b2():
    def fn_incident(tid, d, u):
        import calendar, datetime, json, re
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "events" not in d:
            return u.need(tid, ["events"])
        if set(d) - {"events", "window_minutes"}:
            return u.inv(tid, "invalid_input")
        w = 30
        if "window_minutes" in d:
            w = u.int_in(d["window_minutes"], 1, 1440)
            if w is None:
                return u.inv(tid, "invalid_input")
        raw = d["events"]
        if isinstance(raw, str):
            evs = []
            try:
                for line in raw.splitlines():
                    if line.strip():
                        evs.append(json.loads(line))
            except Exception:
                return u.inv(tid, "invalid_input")
        elif isinstance(raw, list):
            evs = raw
        else:
            return u.inv(tid, "invalid_input")
        rows = []
        for i, e in enumerate(evs):
            if not isinstance(e, dict) or not all(k in e for k in ("id", "kind", "ts")):
                return u.inv(tid, "invalid_input")
            eid, kind, ts = e["id"], e["kind"], e["ts"]
            if not isinstance(eid, str) or not eid or len(eid) > 80 or not isinstance(kind, str) or kind not in {"deploy", "alert", "error_spike"} or not isinstance(ts, str):
                return u.inv(tid, "invalid_input")
            m = re.fullmatch(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(Z|[+-][0-9]{2}:[0-9]{2})", ts)
            if not m:
                return u.inv(tid, "invalid_input")
            y, mo, da, hh, mi, ss = (int(x) for x in m.groups()[:6])
            try:
                datetime.datetime(y, mo, da, hh, mi, ss)
            except ValueError:
                return u.inv(tid, "invalid_input")
            off = m.group(7)
            if off == "Z":
                os = 0
            else:
                oh, om = int(off[1:3]), int(off[4:6])
                if oh > 23 or om > 59:
                    return u.inv(tid, "invalid_input")
                os = (oh * 3600 + om * 60) * (1 if off[0] == "+" else -1)
            ep = calendar.timegm((y, mo, da, hh, mi, ss, 0, 0, 0)) - os
            try:
                dt_utc = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=ep)
            except OverflowError:
                return u.inv(tid, "invalid_input")
            rows.append((ep, i, eid, kind, dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")))
        rows.sort(key=lambda r: (r[0], r[1]))
        timeline = []
        for ep, _, eid, kind, ts2 in rows:
            timeline.append({"id": eid, "kind": kind, "ts": ts2})
        spikes = [r[0] for r in rows if r[3] == "error_spike"]
        flagged = []
        for ep, _, eid, kind, _ in rows:
            if kind == "deploy" and any(0 < sp - ep <= w * 60 for sp in spikes):
                flagged.append(eid)
        return {"task_id": tid, "status": "valid", "timeline": timeline, "flagged_deploys": flagged, "flagged_count": len(flagged)}

    def fn_jenkins(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        if "jenkinsfile" not in d:
            return u.need(tid, ["jenkinsfile"])
        if set(d) - {"jenkinsfile"}:
            return u.inv(tid, "invalid_input")
        text = d["jenkinsfile"]
        if not isinstance(text, str) or not text.strip():
            return u.inv(tid, "invalid_input")
        def _strip_jcomments(s_in):
            out, i, n = [], 0, len(s_in)
            while i < n:
                ch = s_in[i]
                if ch in ('"', "'"):
                    q = ch
                    out.append(ch)
                    i += 1
                    while i < n:
                        c = s_in[i]
                        out.append(c)
                        if c == "\\" and i + 1 < n:
                            out.append(s_in[i + 1])
                            i += 2
                            continue
                        i += 1
                        if c == q:
                            break
                    continue
                if ch == "/" and i + 1 < n and s_in[i + 1] == "*":
                    end = s_in.find("*/", i + 2)
                    if end == -1:
                        break
                    i = end + 2
                    continue
                if ch == "/" and i + 1 < n and s_in[i + 1] == "/":
                    nl = s_in.find("\n", i + 2)
                    if nl == -1:
                        break
                    out.append("\n")
                    i = nl + 1
                    continue
                out.append(ch)
                i += 1
            return "".join(out)
        clean = _strip_jcomments(text)
        stage = re.search(r"\bstage\s*\(", clean)
        agent = re.search(r"\bagent\s+any\b", clean)
        global_any = agent is not None and (stage is None or agent.start() < stage.start())
        pre = clean[:stage.start()] if stage else clean
        has_timeout = re.search(r"\boptions\s*\{[^{}]*\btimeout\s*\(", pre, re.S) is not None
        cred = set()
        for m in re.finditer(r"\bwithCredentials\s*\(\s*\[(.*?)\]\s*\)", clean, re.S):
            for vm in re.finditer(r"\bvariable\s*:\s*['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]", m.group(1)):
                cred.add(vm.group(1))
        for vm in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*=\s*credentials\s*\(", clean):
            cred.add(vm.group(1))
        unmasked = set()
        for m in re.finditer(r'\bsh\s+"((?:[^"\\]|\\.)*)"', clean):
            for im in re.finditer(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)", m.group(1)):
                v = im.group(1)
                if v in cred or re.search(r"(?i)(token|secret|pass|key|cred)", v):
                    unmasked.add(v)
        issues = []
        if global_any:
            issues.append("global_agent_any")
        if not has_timeout:
            issues.append("missing_timeout_option")
        if unmasked:
            issues.append("unmasked_credential_sh")
        return {"task_id": tid, "status": "valid", "ok": not issues, "issues": issues, "global_agent_any": global_any, "has_timeout": has_timeout, "unmasked_credentials": sorted(unmasked)}

    def fn_journald(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("journald_conf", "root_volume_bytes") if k not in d]
        if miss:
            return u.need(tid, miss)
        if set(d) - {"journald_conf", "root_volume_bytes"}:
            return u.inv(tid, "invalid_input")
        conf = d["journald_conf"]
        rv = u.int_in(d["root_volume_bytes"], 1, 10**15)
        if not isinstance(conf, str) or not conf.strip() or rv is None:
            return u.inv(tid, "invalid_input")
        vals = {}
        for line in conf.splitlines():
            s = line.strip()
            if not s or s[0] in "#;" or (s.startswith("[") and s.endswith("]")):
                continue
            if "=" not in s:
                return u.inv(tid, "invalid_input")
            k, v = s.split("=", 1)
            vals[k.strip().lower()] = v.split("#", 1)[0].strip()
        issues = []
        storage_ok = vals.get("storage", "").lower() == "persistent"
        if not storage_ok:
            issues.append("storage_not_persistent")
        cap = rv // 10
        use_bytes = None
        use_ok = False
        raw_use = vals.get("systemmaxuse")
        if raw_use is None:
            issues.append("missing_system_max_use")
        elif raw_use.endswith("%") and u.digits(raw_use[:-1]) and len(raw_use[:-1]) <= 13:
            pct = int(raw_use[:-1])
            use_ok = pct <= 10
            use_bytes = rv * pct // 100
            if not use_ok:
                issues.append("system_max_use_exceeds_cap")
        else:
            m = re.fullmatch(r"([0-9]+)\s*([KMGTPE])?(?:i?B)?", raw_use, re.I)
            if not m or not u.digits(m.group(1)) or len(m.group(1)) > 13:
                issues.append("invalid_system_max_use")
            else:
                mult = {"": 1, "K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4, "P": 1024**5, "E": 1024**6}[m.group(2).upper() if m.group(2) else ""]
                use_bytes = int(m.group(1)) * mult
                use_ok = use_bytes <= cap
                if not use_ok:
                    issues.append("system_max_use_exceeds_cap")
        ret = None
        raw_ret = vals.get("maxretentionsec")
        if raw_ret is None:
            issues.append("missing_max_retention")
        else:
            m = re.fullmatch(r"(-?[0-9]+)\s*([A-Za-z]*)", raw_ret)
            mults = {"": 1, "s": 1, "sec": 1, "second": 1, "seconds": 1, "m": 60, "min": 60, "minute": 60, "minutes": 60, "h": 3600, "hr": 3600, "hour": 3600, "hours": 3600, "d": 86400, "day": 86400, "days": 86400, "w": 604800, "week": 604800, "weeks": 604800, "month": 2592000, "months": 2592000, "y": 31536000, "year": 31536000, "years": 31536000}
            num_s = m.group(1) if m else ""
            dig_s = num_s[1:] if num_s.startswith("-") else num_s
            if not m or not u.digits(dig_s) or len(dig_s) > 13 or m.group(2).lower() not in mults or int(num_s) <= 0:
                issues.append("invalid_max_retention")
            else:
                ret = int(num_s) * mults[m.group(2).lower()]
        burst = None
        raw_burst = vals.get("ratelimitburst")
        if raw_burst is None:
            issues.append("missing_rate_limit_burst")
        else:
            bdig = raw_burst[1:] if raw_burst[:1] in "+-" else raw_burst
            if not u.digits(bdig) or len(bdig) > 13:
                issues.append("invalid_rate_limit_burst")
            else:
                burst = int(raw_burst)
                if burst <= 0 or burst > 10000:
                    issues.append("invalid_rate_limit_burst")
        return {"task_id": tid, "status": "valid", "ok": not issues, "issues": issues, "storage_persistent": storage_ok, "cap_bytes": cap, "system_max_use_bytes": use_bytes, "system_max_use_ok": use_ok, "max_retention_sec": ret, "rate_limit_burst": burst}

    def fn_keepalived(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("primary", "backup") if k not in d]
        if miss:
            return u.need(tid, miss)
        if set(d) - {"primary", "backup"}:
            return u.inv(tid, "invalid_input")
        p, b = d["primary"], d["backup"]
        if not isinstance(p, str) or not isinstance(b, str) or not p.strip() or not b.strip():
            return u.inv(tid, "invalid_input")
        def parse(text):
            clean = re.sub(r"(?m)#.*$", "", text)
            m = re.search(r"\bvrrp_instance\s+\S+\s*\{", clean)
            if not m:
                return None
            start = m.end() - 1
            depth = 0
            end = -1
            for j in range(start, len(clean)):
                if clean[j] == "{":
                    depth += 1
                elif clean[j] == "}":
                    depth -= 1
                    if depth == 0:
                        end = j
                        break
            if end < 0:
                return None
            block = clean[start + 1:end]
            v = re.search(r"\bvirtual_router_id\s+(-?[0-9]+)\b", block)
            pr = re.search(r"\bpriority\s+(-?[0-9]+)\b", block)
            v_val = None
            if v:
                vs = v.group(1)
                vd = vs[1:] if vs.startswith("-") else vs
                if not u.digits(vd) or len(vd) > 13:
                    return None
                v_val = int(vs)
            pr_val = None
            if pr:
                ps = pr.group(1)
                pd = ps[1:] if ps.startswith("-") else ps
                if not u.digits(pd) or len(pd) > 13:
                    return None
                pr_val = int(ps)
            ap = re.search(r"\bauth_pass\s+(\S+)", block)
            auth = ap.group(1).strip().strip('"\'').strip(";") if ap else None
            vm = re.search(r"\bvirtual_ipaddress\s*\{([^}]*)\}", block, re.S)
            vips = []
            if vm:
                for line in vm.group(1).splitlines():
                    line = line.split("#", 1)[0].strip()
                    if line:
                        vips.append(line.split()[0].strip('"\''))
            return {"vrid": v_val, "priority": pr_val, "auth": auth, "vips": sorted(vips), "has_vip": vm is not None}
        pn, bn = parse(p), parse(b)
        if pn is None or bn is None:
            return u.inv(tid, "invalid_input")
        issues = []
        pv, bv = pn["vrid"], bn["vrid"]
        if pv is None or bv is None:
            issues.append("missing_vrid")
        if (pv is not None and not 1 <= pv <= 255) or (bv is not None and not 1 <= bv <= 255):
            issues.append("vrid_out_of_range")
        if pv is not None and bv is not None and pv != bv:
            issues.append("vrid_mismatch")
        pp, bp = pn["priority"], bn["priority"]
        if pp is None or bp is None:
            issues.append("missing_priority")
        if pp is not None and pp == bp:
            issues.append("priority_same")
        pa, ba = pn["auth"], bn["auth"]
        auth_ok = pa is not None and ba is not None and len(pa) <= 8 and len(ba) <= 8
        if pa is None or ba is None:
            issues.append("missing_auth_pass")
        if (pa is not None and len(pa) > 8) or (ba is not None and len(ba) > 8):
            issues.append("auth_pass_too_long")
        if not pn["has_vip"] or not bn["has_vip"]:
            issues.append("missing_virtual_ipaddress")
        vips_match = pn["vips"] == bn["vips"]
        if not vips_match:
            issues.append("vip_mismatch")
        return {"task_id": tid, "status": "valid", "ok": not issues, "issues": issues, "primary_vrid": pv, "backup_vrid": bv, "primary_priority": pp, "backup_priority": bp, "vips_match": vips_match, "auth_ok": auth_ok}

    def fn_lima(tid, d, u):
        import re
        if not isinstance(d, dict):
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("yaml", "host_cpus", "host_memory_gb", "host_disk_gb") if k not in d]
        if miss:
            return u.need(tid, miss)
        if set(d) - {"yaml", "host_cpus", "host_memory_gb", "host_disk_gb"}:
            return u.inv(tid, "invalid_input")
        y = d["yaml"]
        hc = u.int_in(d["host_cpus"], 1, 4096)
        hm = u.int_in(d["host_memory_gb"], 1, 1000000)
        hd = u.int_in(d["host_disk_gb"], 1, 1000000)
        if not isinstance(y, str) or not y.strip() or hc is None or hm is None or hd is None:
            return u.inv(tid, "invalid_input")
        lines = [ln.rstrip() for ln in y.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
        top = {}
        mounts = []
        forwards = []
        i = 0
        while i < len(lines):
            ln = lines[i]
            indent = len(ln) - len(ln.lstrip(" "))
            s = ln.strip()
            if indent == 0 and not s.startswith("-"):
                if ":" not in s:
                    return u.inv(tid, "invalid_input")
                k, v = s.split(":", 1)
                k, v = k.strip(), v.strip()
                if k in ("mounts", "portForwards", "port_forwards"):
                    items = []
                    if v == "[]":
                        pass
                    elif v == "":
                        i += 1
                        while i < len(lines):
                            nx = lines[i]
                            ni = len(nx) - len(nx.lstrip(" "))
                            ns = nx.strip()
                            if ni == 0 and not ns.startswith("-"):
                                break
                            if ns.startswith("-"):
                                cur = {}
                                rest = ns[1:].strip()
                                if rest:
                                    if ":" not in rest:
                                        return u.inv(tid, "invalid_input")
                                    kk, vv = rest.split(":", 1)
                                    cur[kk.strip()] = vv.strip()
                                items.append(cur)
                            else:
                                if not items or ":" not in ns:
                                    return u.inv(tid, "invalid_input")
                                kk, vv = ns.split(":", 1)
                                items[-1][kk.strip()] = vv.strip()
                            i += 1
                        if k == "mounts":
                            mounts = items
                        else:
                            forwards = items
                        continue
                    else:
                        return u.inv(tid, "invalid_input")
                    if k == "mounts":
                        mounts = items
                    else:
                        forwards = items
                    i += 1
                    continue
                top[k] = v
                i += 1
            else:
                return u.inv(tid, "invalid_input")
        def sint(s):
            s = s.strip().strip('"').strip("'")
            return int(s) if (u.digits(s) and len(s) <= 13) else None
        def ssize(s):
            s = s.strip().strip('"').strip("'")
            m = re.fullmatch(r"([0-9]+)([KMGTPE]?)(?:i?B)?", s, re.I)
            if not m or not u.digits(m.group(1)) or len(m.group(1)) > 13:
                return None
            mult = {"": 1, "K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4, "P": 1024**5, "E": 1024**6}[m.group(2).upper() if m.group(2) else ""]
            return int(m.group(1)) * mult
        if any(k not in top for k in ("cpus", "memory", "disk")):
            return u.inv(tid, "invalid_input")
        vc = sint(top["cpus"])
        vm = ssize(top["memory"])
        vd = ssize(top["disk"])
        if vc is None or vm is None or vd is None:
            return u.inv(tid, "invalid_input")
        issues = []
        if vc > hc:
            issues.append("cpu_exceeds_host")
        if vm > hm * 1024**3:
            issues.append("memory_exceeds_host")
        if vd > hd * 1024**3:
            issues.append("disk_exceeds_host")
        root_writable = False
        for mnt in mounts:
            loc = str(mnt.get("location", "")).strip().strip('"').strip("'")
            wr = str(mnt.get("writable", "false")).strip().strip('"').strip("'").lower() in ("true", "yes", "1", "on")
            if wr and loc.rstrip("/") == "":
                root_writable = True
        if root_writable:
            issues.append("writable_root_mount")
        hosts = []
        bad_port = False
        for fw in forwards:
            has_hp = False
            hp = None
            for key in fw:
                if key.lower() == "hostport":
                    has_hp = True
                    hp = sint(fw[key])
            if has_hp:
                if hp is None or not 1 <= hp <= 65535:
                    bad_port = True
                else:
                    hosts.append(hp)
        collision = len(hosts) != len(set(hosts))
        if collision:
            issues.append("port_forward_collision")
        if bad_port:
            issues.append("invalid_port_forward")
        return {"task_id": tid, "status": "valid", "ok": not issues, "issues": issues, "vm_cpus": vc, "vm_memory_bytes": vm, "vm_disk_bytes": vd, "writable_root_mount": root_writable, "port_collision": collision}

    RENDER_FNS = {
        "sec-incident-timeline-corr": fn_incident,
        "sec-jenkinsfile-agent-lint": fn_jenkins,
        "sec-journald-conf-audit": fn_journald,
        "sec-keepalived-vrrp-lint": fn_keepalived,
        "sec-lima-colima-vm-yaml": fn_lima,
    }
    return RENDER_FNS


def _init_b3():
    def fn_render_nix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("trigger", "secret_scope", "declared_systems", "checked_systems", "gc_max_gb")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        trigger = d.get("trigger")
        if not isinstance(trigger, str) or trigger not in ("pull_request", "push", "pull_request_target", "workflow_dispatch"):
            return u.inv(tid, "bad_input")
        scope = d.get("secret_scope")
        if not isinstance(scope, str) or scope not in ("untrusted_pr", "trusted_only", "none"):
            return u.inv(tid, "bad_input")
        declared = d.get("declared_systems")
        checked = d.get("checked_systems")
        if not isinstance(declared, list) or not isinstance(checked, list):
            return u.inv(tid, "bad_input")
        if len(declared) == 0 or len(checked) == 0 or len(declared) > 32 or len(checked) > 32:
            return u.inv(tid, "bad_input")
        for item in declared:
            if not isinstance(item, str) or len(item) == 0 or len(item) > 80:
                return u.inv(tid, "bad_input")
        for item in checked:
            if not isinstance(item, str) or len(item) == 0 or len(item) > 80:
                return u.inv(tid, "bad_input")
        gc = u.int_in(d.get("gc_max_gb"), 0, 1000000)
        if gc is None:
            return u.inv(tid, "bad_input")
        guard_ok = not (scope == "untrusted_pr" and trigger in ("pull_request", "pull_request_target"))
        systems_covered = set(declared).issubset(set(checked))
        gc_bounded = gc > 0
        violations = []
        if not guard_ok:
            violations.append("secret_exposed_to_pr")
        if not systems_covered:
            violations.append("systems_not_covered")
        if not gc_bounded:
            violations.append("gc_limit_missing")
        violations.sort()
        return {"task_id": tid, "status": "valid", "secret_guard_ok": guard_ok, "systems_covered": systems_covered, "gc_bounded": gc_bounded, "violations": violations}

    def fn_render_nomad(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("job_name", "tasks", "network_ports", "service_ports", "restart_attempts", "restart_interval_sec")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        job_name = d.get("job_name")
        if not isinstance(job_name, str) or len(job_name) == 0 or len(job_name) > 80:
            return u.inv(tid, "bad_input")
        tasks = d.get("tasks")
        if not isinstance(tasks, list) or len(tasks) == 0 or len(tasks) > 32:
            return u.inv(tid, "bad_input")
        cpu_ok = True
        mem_ok = True
        for t in tasks:
            if not isinstance(t, dict):
                return u.inv(tid, "bad_input")
            if "name" not in t or "cpu_mhz" not in t or "memory_mb" not in t:
                return u.inv(tid, "bad_input")
            nm = t.get("name")
            if not isinstance(nm, str) or len(nm) == 0 or len(nm) > 80:
                return u.inv(tid, "bad_input")
            cpu = u.int_in(t.get("cpu_mhz"), 0, 1000000)
            mem = u.int_in(t.get("memory_mb"), 0, 1000000)
            if cpu is None or mem is None:
                return u.inv(tid, "bad_input")
            if cpu < 1 or cpu > 4000:
                cpu_ok = False
            if mem < 1 or mem > 8192:
                mem_ok = False
        net = d.get("network_ports")
        svc = d.get("service_ports")
        if not isinstance(net, list) or not isinstance(svc, list):
            return u.inv(tid, "bad_input")
        if len(net) > 32 or len(svc) > 32:
            return u.inv(tid, "bad_input")
        for item in net:
            if not isinstance(item, str) or len(item) == 0 or len(item) > 80:
                return u.inv(tid, "bad_input")
        for item in svc:
            if not isinstance(item, str) or len(item) == 0 or len(item) > 80:
                return u.inv(tid, "bad_input")
        attempts = u.int_in(d.get("restart_attempts"), 0, 100000)
        interval = u.int_in(d.get("restart_interval_sec"), 0, 100000000)
        if attempts is None or interval is None:
            return u.inv(tid, "bad_input")
        ports_match = sorted(net) == sorted(svc)
        restart_ok = attempts <= 5 and interval >= 1
        violations = []
        if not cpu_ok:
            violations.append("cpu_bounds")
        if not mem_ok:
            violations.append("memory_bounds")
        if not ports_match:
            violations.append("port_mismatch")
        if not restart_ok:
            violations.append("restart_bounds")
        violations.sort()
        return {"task_id": tid, "status": "valid", "job_name": job_name, "task_count": len(tasks), "cpu_ok": cpu_ok, "memory_ok": mem_ok, "ports_match": ports_match, "restart_ok": restart_ok, "violations": violations}

    def fn_render_ntp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("reference_id", "stratum", "offset_us", "leap_status", "sources")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        rid = d.get("reference_id")
        if not isinstance(rid, str) or len(rid) != 8:
            return u.inv(tid, "bad_input")
        for ch in rid:
            if ch not in "0123456789abcdefABCDEF":
                return u.inv(tid, "bad_input")
        stratum = u.int_in(d.get("stratum"), 0, 255)
        if stratum is None:
            return u.inv(tid, "bad_input")
        offset = u.int_in(d.get("offset_us"), -1000000000, 1000000000)
        if offset is None:
            return u.inv(tid, "bad_input")
        leap = d.get("leap_status")
        if not isinstance(leap, str) or leap not in ("Normal", "Not synchronised", "Insert second", "Delete second"):
            return u.inv(tid, "bad_input")
        sources = d.get("sources")
        if not isinstance(sources, list) or len(sources) == 0 or len(sources) > 32:
            return u.inv(tid, "bad_input")
        reachable = 0
        best_name = ""
        best_off = 0
        best_key = None
        for s in sources:
            if not isinstance(s, dict):
                return u.inv(tid, "bad_input")
            if "name" not in s or "stratum" not in s or "offset_us" not in s or "reachable" not in s:
                return u.inv(tid, "bad_input")
            nm = s.get("name")
            if not isinstance(nm, str) or len(nm) == 0 or len(nm) > 80:
                return u.inv(tid, "bad_input")
            st = u.int_in(s.get("stratum"), 0, 255)
            off = u.int_in(s.get("offset_us"), -1000000000, 1000000000)
            if st is None or off is None:
                return u.inv(tid, "bad_input")
            reach = s.get("reachable")
            if not isinstance(reach, bool):
                return u.inv(tid, "bad_input")
            if reach:
                reachable += 1
                key = (abs(off), st, nm)
                if best_key is None or key < best_key:
                    best_key = key
                    best_name = nm
                    best_off = off
        ref_locked = rid != "00000000"
        stratum_ok = 1 <= stratum <= 4
        within = abs(offset) <= 10000
        leap_ok = leap == "Normal"
        violations = []
        if not ref_locked:
            violations.append("reference_unlocked")
        if not stratum_ok:
            violations.append("stratum_high")
        if not within:
            violations.append("offset_sla")
        if not leap_ok:
            violations.append("leap_abnormal")
        if reachable == 0:
            violations.append("no_reachable_source")
        violations.sort()
        return {"task_id": tid, "status": "valid", "reference_locked": ref_locked, "stratum": stratum, "stratum_ok": stratum_ok, "offset_us": offset, "offset_ms_rounded": u.div_he(offset, 1000), "within_sla": within, "leap_ok": leap_ok, "reachable_sources": reachable, "best_source": best_name, "best_source_offset_us": best_off, "violations": violations}

    def fn_render_oci(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("user", "entrypoint", "cmd", "labels", "env")
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        user = d.get("user")
        if not isinstance(user, str) or len(user) > 100:
            return u.inv(tid, "bad_input")
        shell = False
        for key in ("entrypoint", "cmd"):
            v = d.get(key)
            if isinstance(v, str):
                if len(v) > 4096:
                    return u.inv(tid, "bad_input")
                shell = True
            elif isinstance(v, list):
                if len(v) > 128:
                    return u.inv(tid, "bad_input")
                for item in v:
                    if not isinstance(item, str) or len(item) > 4096:
                        return u.inv(tid, "bad_input")
                if len(v) >= 2 and v[1] == "-c" and v[0] in ("sh", "/bin/sh", "bash", "/bin/bash", "dash", "/bin/dash"):
                    shell = True
            else:
                return u.inv(tid, "bad_input")
        labels = d.get("labels")
        if not isinstance(labels, dict) or len(labels) > 128:
            return u.inv(tid, "bad_input")
        for lk, lv in labels.items():
            if not isinstance(lk, str) or not isinstance(lv, str) or len(lk) == 0 or len(lk) > 256 or len(lv) > 4096:
                return u.inv(tid, "bad_input")
        env = d.get("env")
        if not isinstance(env, list) or len(env) > 256:
            return u.inv(tid, "bad_input")
        secret_keys = set()
        for item in env:
            if not isinstance(item, str) or len(item) > 4096 or "=" not in item:
                return u.inv(tid, "bad_input")
            k, v = item.split("=", 1)
            if len(k) == 0:
                return u.inv(tid, "bad_input")
            ku = k.upper()
            if v != "" and any(p in ku for p in ("TOKEN", "SECRET", "PASSWORD", "PASSWD", "API_KEY", "PRIVATE_KEY", "CREDENTIAL")):
                secret_keys.add(k)
        root_user = user == "" or user == "root" or user == "0" or user.startswith("root:") or user.startswith("0:")
        non_root = not root_user
        labels_present = len(labels) > 0
        sig_ok = not shell
        violations = []
        if not non_root:
            violations.append("root_user")
        if not sig_ok:
            violations.append("shell_form_entrypoint")
        if not labels_present:
            violations.append("missing_labels")
        if len(secret_keys) > 0:
            violations.append("secret_in_env")
        violations.sort()
        return {"task_id": tid, "status": "valid", "non_root_user": non_root, "sigterm_forwarding_ok": sig_ok, "labels_present": labels_present, "secret_env_keys": sorted(secret_keys), "secret_env_count": len(secret_keys), "violations": violations}

    def fn_render_oom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        req = ("log",)
        missing = [k for k in req if k not in d or d.get(k) is None]
        if missing:
            return u.need(tid, missing)
        log = d.get("log")
        if not isinstance(log, str) or len(log) == 0 or len(log) > 20000:
            return u.inv(tid, "bad_input")
        lines = log.splitlines()
        found = False
        pid = 0
        comm = ""
        total_kb = 0
        anon_kb = 0
        file_kb = 0
        cg = {}
        for line in lines:
            if "Killed process " in line:
                rest = line.split("Killed process ", 1)[1].strip()
                parts = rest.split(" ", 1)
                if len(parts) != 2:
                    return u.inv(tid, "bad_input")
                pid_s = parts[0]
                if not u.digits(pid_s) or len(pid_s) > 13:
                    return u.inv(tid, "bad_input")
                pid_v = int(pid_s)
                if u.int_in(pid_v, 1, 4194304) is None:
                    return u.inv(tid, "bad_input")
                tail = parts[1].strip()
                if not tail.startswith("("):
                    return u.inv(tid, "bad_input")
                close = tail.find(")")
                if close <= 1:
                    return u.inv(tid, "bad_input")
                comm_v = tail[1:close]
                if len(comm_v) > 80:
                    return u.inv(tid, "bad_input")
                body = tail[close + 1:]
                vals = {}
                for key in ("total-vm", "anon-rss", "file-rss"):
                    idx = body.find(key + ":")
                    if idx < 0:
                        return u.inv(tid, "bad_input")
                    tail2 = body[idx + len(key) + 1:]
                    j = 0
                    while j < len(tail2) and "0" <= tail2[j] <= "9":
                        j += 1
                    if j == 0 or j > 13 or not u.digits(tail2[:j]):
                        return u.inv(tid, "bad_input")
                    unit = tail2[j:j + 2].lower()
                    if unit != "kb":
                        return u.inv(tid, "bad_input")
                    kb_v = int(tail2[:j])
                    if u.int_in(kb_v, 0, 1000000000000) is None:
                        return u.inv(tid, "bad_input")
                    vals[key] = kb_v
                if not found:
                    found = True
                    pid = pid_v
                    comm = comm_v
                    total_kb = vals["total-vm"]
                    anon_kb = vals["anon-rss"]
                    file_kb = vals["file-rss"]
            elif "cgroup " in line and " usage " in line:
                idx2 = line.find("cgroup ")
                after = line[idx2 + len("cgroup "):]
                if " usage " in after:
                    name_part, usage_part = after.split(" usage ", 1)
                    nm = name_part.strip()
                    up = usage_part.strip()
                    if len(nm) > 0 and len(nm) <= 80 and up.endswith("kB"):
                        up2 = up[:-2]
                        if u.digits(up2) and len(up2) <= 13:
                            uval = int(up2)
                            if uval >= 0 and uval <= 1000000000000:
                                if nm in cg:
                                    if uval > cg[nm]:
                                        cg[nm] = uval
                                else:
                                    cg[nm] = uval
        if not found:
            return u.inv(tid, "bad_input")
        ordered = sorted(cg.items(), key=lambda kv: (-kv[1], kv[0]))
        top = []
        for nm, uval in ordered[:3]:
            top.append({"name": nm, "usage_mib": u.div_he(uval, 1024)})
        return {"task_id": tid, "status": "valid", "killed_pid": pid, "killed_comm": comm, "total_vm_mib": u.div_he(total_kb, 1024), "anon_rss_mib": u.div_he(anon_kb, 1024), "file_rss_mib": u.div_he(file_kb, 1024), "top_cgroups": top}

    RENDER_FNS = {
        "sec-nix-ci-cachix-audit": fn_render_nix,
        "sec-nomad-job-hcl-lint": fn_render_nomad,
        "sec-ntp-clock-drift-audit": fn_render_ntp,
        "sec-oci-image-config-audit": fn_render_oci,
        "sec-oom-killer-dmesg-parse": fn_render_oom,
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
