#!/usr/bin/env python3
"""Clean-room independent verifier for sec-blackbox-exporter-yml."""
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
    def fn_check_blackbox(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        keys = ("valid_status_codes", "fail_if_ssl_not_present", "ip_protocol_fallback", "timeout_seconds")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        allowed = {"valid_status_codes", "fail_if_ssl_not_present", "ip_protocol_fallback", "timeout_seconds"}
        for k in d.keys():
            if k not in allowed:
                return u.inv(tid, "invalid")
        vals = d["valid_status_codes"]
        if not isinstance(vals, list) or len(vals) < 1 or len(vals) > 16:
            return u.inv(tid, "invalid")
        parsed = []
        for item in vals:
            num = u.int_in(item, 100, 599)
            if num is None:
                return u.inv(tid, "invalid")
            parsed.append(num)
        if len(set(parsed)) != len(parsed):
            return u.inv(tid, "invalid")
        ssl_flag = d["fail_if_ssl_not_present"]
        if type(ssl_flag) is not bool or ssl_flag is not True:
            return u.inv(tid, "invalid")
        ip_flag = d["ip_protocol_fallback"]
        if type(ip_flag) is not bool:
            return u.inv(tid, "invalid")
        timeout = u.int_in(d["timeout_seconds"], 1, 120)
        if timeout is None:
            return u.inv(tid, "invalid")
        return {
            "task_id": tid, "status": "valid", "status_codes": sorted(parsed),
            "fail_if_ssl_not_present": True, "ip_protocol_fallback": ip_flag, "timeout_seconds": timeout,
        }

    def fn_check_btrfs(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        needed_keys = ("excluded", "hourly", "daily", "weekly", "monthly", "yearly", "min_free", "quota")
        missing = [k for k in needed_keys if k not in d]
        if missing:
            return u.need(tid, missing)
        allowed = set(needed_keys)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid")
        vols = d["excluded"]
        if not isinstance(vols, list) or len(vols) < 1 or len(vols) > 8:
            return u.inv(tid, "invalid")
        clean = []
        for x in vols:
            if not isinstance(x, str) or len(x) < 1 or len(x) > 80:
                return u.inv(tid, "invalid")
            if x[:1] == "/" or ".." in x:
                return u.inv(tid, "invalid")
            clean.append(x)
        if len(set(clean)) != len(clean):
            return u.inv(tid, "invalid")
        res = {}
        for name in ("hourly", "daily", "weekly", "monthly", "yearly"):
            n = u.int_in(d[name], 0, 10000)
            if n is None:
                return u.inv(tid, "invalid")
            res[name] = n
        min_free = u.int_in(d["min_free"], 1, 50)
        quota = u.int_in(d["quota"], 1, 99)
        if min_free is None or quota is None or min_free + quota > 100:
            return u.inv(tid, "invalid")
        total = res["hourly"] + res["daily"] + res["weekly"] + res["monthly"] + res["yearly"]
        return {
            "task_id": tid, "status": "valid", "excluded_count": len(clean),
            "hourly": res["hourly"], "daily": res["daily"], "weekly": res["weekly"],
            "monthly": res["monthly"], "yearly": res["yearly"], "total_timeline": total,
            "min_free": min_free, "quota": quota, "free_after_quota": 100 - min_free - quota,
        }

    def fn_check_buildah(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        keys = ("script", "rootless")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        allowed = {"script", "rootless"}
        for k in d.keys():
            if k not in allowed:
                return u.inv(tid, "invalid")
        text = d["script"]
        if not isinstance(text, str) or len(text) < 10 or len(text) > 1000:
            return u.inv(tid, "invalid")
        rootless = d["rootless"]
        if type(rootless) is not bool or rootless is not True:
            return u.inv(tid, "invalid")
        low = text.lower()
        required = ("set -e", "buildah unshare", "buildah from", "buildah copy",
                    "buildah config", "buildah commit", "--workingdir", "--user")
        for tok in required:
            if tok not in low:
                return u.inv(tid, "invalid")
        i_un = low.find("buildah unshare")
        i_from = low.find("buildah from")
        i_copy = low.find("buildah copy")
        i_cfg = low.find("buildah config")
        i_com = low.find("buildah commit")
        if not (i_un < i_from < i_copy < i_cfg < i_com):
            return u.inv(tid, "invalid")
        i_wd = low.find("--workingdir")
        i_user = low.find("--user")
        if not (i_cfg < i_wd < i_com and i_cfg < i_user < i_com):
            return u.inv(tid, "invalid")
        i_trap = low.find("trap ")
        trap_ok = ("trap " in low) and ("buildah rm" in low) and (i_from < i_trap < i_com)
        rm_after = low.rfind("buildah rm") > i_com
        if not (trap_ok or rm_after):
            return u.inv(tid, "invalid")
        return {
            "task_id": tid, "status": "valid", "rootless": True, "ordered": True,
            "has_trap": trap_ok, "has_cleanup_after": rm_after, "command_count": 5,
        }

    def fn_check_buildkite(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        keys = ("command", "queue", "concurrency_group", "retry_limit", "retry_codes", "wait_step")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        allowed = set(keys)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid")
        command = d["command"]
        if not isinstance(command, str) or len(command) < 1 or len(command) > 200:
            return u.inv(tid, "invalid")
        queue = u.str_id(d["queue"], 80)
        group = u.str_id(d["concurrency_group"], 80)
        if queue is None or group is None:
            return u.inv(tid, "invalid")
        limit = u.int_in(d["retry_limit"], 0, 10)
        if limit is None:
            return u.inv(tid, "invalid")
        raw = d["retry_codes"]
        if not isinstance(raw, list) or len(raw) > 8:
            return u.inv(tid, "invalid")
        if limit == 0 and len(raw) != 0:
            return u.inv(tid, "invalid")
        if limit > 0 and len(raw) < 1:
            return u.inv(tid, "invalid")
        parsed = []
        for item in raw:
            num = u.int_in(item, 1, 255)
            if num is None:
                return u.inv(tid, "invalid")
            parsed.append(num)
        if len(set(parsed)) != len(parsed):
            return u.inv(tid, "invalid")
        wait = d["wait_step"]
        if type(wait) is not bool:
            return u.inv(tid, "invalid")
        return {
            "task_id": tid, "status": "valid", "retry_limit": limit,
            "retry_code_count": len(parsed), "wait_step": wait,
            "has_queue": True, "has_concurrency": True,
        }

    def fn_check_rate(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "invalid")
        keys = ("rps", "burst", "zone_mb", "status_code")
        missing = [k for k in keys if k not in d]
        if missing:
            return u.need(tid, missing)
        allowed = set(keys)
        for k in d:
            if k not in allowed:
                return u.inv(tid, "invalid")
        rate = u.int_in(d["rps"], 1, 100000)
        burst = u.int_in(d["burst"], 0, 100000)
        zone = u.int_in(d["zone_mb"], 1, 1000)
        code = u.int_in(d["status_code"], 100, 599)
        if rate is None or burst is None or zone is None or code is None:
            return u.inv(tid, "invalid")
        if code != 429:
            return u.inv(tid, "invalid")
        required = rate + burst
        needed_mb = u.div_he(required, 16000)
        if needed_mb < 1:
            needed_mb = 1
        if zone < needed_mb:
            return u.inv(tid, "invalid")
        return {
            "task_id": tid, "status": "valid", "rate_rps": rate, "burst": burst,
            "status_code": 429, "zone_mb": zone, "required_states": required,
            "states_per_mb": 16000, "allocated_states": zone * 16000, "min_zone_mb": needed_mb,
        }

    CHECK_FNS = {
        "sec-blackbox-exporter-yml": fn_check_blackbox,
        "sec-btrfs-subvol-snapper": fn_check_btrfs,
        "sec-buildah-oci-script-lint": fn_check_buildah,
        "sec-buildkite-pipeline-lint": fn_check_buildkite,
        "sec-caddy-nginx-rate-limit": fn_check_rate,
    }


    return CHECK_FNS


def _init_b1():
    def fn_check_distroless(tid, d, u):
        req = ("base", "binary_path", "ca_certs", "uid")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        if "tag" in d and (not isinstance(d["tag"], str) or not (1 <= len(d["tag"]) <= 40)):
            return u.inv(tid, "bad_tag")
        base = d["base"]
        if type(base) is not str or base not in ("chainguard/base", "chainguard/static", "distroless/base", "distroless/static"):
            return u.inv(tid, "bad_base")
        bp = d["binary_path"]
        if type(bp) is not str or len(bp) < 2 or len(bp) > 80 or bp[0] != "/" or any(x.isspace() for x in bp):
            return u.inv(tid, "bad_binary_path")
        ca = d["ca_certs"]
        if type(ca) is not bool or ca is not True:
            return u.inv(tid, "bad_ca_certs")
        uid = u.int_in(d["uid"], 0, 65535)
        if uid != 65532:
            return u.inv(tid, "bad_uid")
        return {"task_id": tid, "status": "valid", "base": base, "binary_path": bp, "ca_certs": True, "uid": 65532}

    def fn_check_dnf(tid, d, u):
        req = ("config_file", "upgrade_type", "apply_updates", "emit_via", "timer")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        if "tag" in d and (not isinstance(d["tag"], str) or not (1 <= len(d["tag"]) <= 40)):
            return u.inv(tid, "bad_tag")
        cf = d["config_file"]
        if not isinstance(cf, str) or len(cf) < 2 or len(cf) > 80 or cf[:1] != "/" or sum(1 for c in cf if c.isspace()) > 0:
            return u.inv(tid, "bad_config_file")
        ut = d["upgrade_type"]
        if not isinstance(ut, str) or ut != "security":
            return u.inv(tid, "bad_upgrade_type")
        au = d["apply_updates"]
        if not isinstance(au, bool) or au is not True:
            return u.inv(tid, "bad_apply_updates")
        ev = d["emit_via"]
        if not isinstance(ev, str) or ev not in ("stdio", "email", "motd"):
            return u.inv(tid, "bad_emit_via")
        tm = d["timer"]
        if not isinstance(tm, str) or tm not in ("daily", "weekly"):
            return u.inv(tid, "bad_timer")
        return {"task_id": tid, "status": "valid", "config_file": cf, "upgrade_type": "security", "apply_updates": True, "emit_via": ev, "timer": tm}

    def fn_check_bake(tid, d, u):
        req = ("targets", "group_refs", "platforms", "cache_from", "cache_to")
        missing = []
        for k in req:
            if k not in d:
                missing.append(k)
        if missing:
            return u.need(tid, missing)
        if "tag" in d and (not isinstance(d["tag"], str) or not (1 <= len(d["tag"]) <= 40)):
            return u.inv(tid, "bad_tag")
        tg = d["targets"]
        if not isinstance(tg, list) or not (1 <= len(tg) <= 20):
            return u.inv(tid, "bad_targets")
        tset = set()
        for t in tg:
            if not isinstance(t, str) or not (1 <= len(t) <= 40) or t in tset or any(ch.isspace() for ch in t):
                return u.inv(tid, "bad_targets")
            tset.add(t)
        gr = d["group_refs"]
        if not isinstance(gr, list) or len(gr) > 20:
            return u.inv(tid, "bad_group_refs")
        for g in gr:
            if not isinstance(g, str) or g not in tset:
                return u.inv(tid, "bad_group_refs")
        pf = d["platforms"]
        if not isinstance(pf, list) or not (1 <= len(pf) <= 8):
            return u.inv(tid, "bad_platforms")
        for p in pf:
            if not isinstance(p, str) or p not in ("linux/arm64", "linux/amd64"):
                return u.inv(tid, "bad_platforms")
        for key in ("cache_from", "cache_to"):
            v = d[key]
            good = isinstance(v, str) and 6 <= len(v) <= 120 and v[:5] == "type=" and all(not c.isspace() for c in v)
            if good:
                for part in v.split(","):
                    k2, sep, v2 = part.partition("=")
                    if not sep or not k2 or not v2:
                        good = False
                        break
            if not good:
                return u.inv(tid, "bad_" + key)
        return {"task_id": tid, "status": "valid", "targets": tg, "group_refs": gr, "platforms": pf, "cache_from": d["cache_from"], "cache_to": d["cache_to"]}

    def fn_check_compose_depends(tid, d, u):
        req = ("services", "healthy", "edges")
        missing = [k for k in req if k not in d]
        if missing:
            return u.need(tid, missing)
        if "tag" in d and (not isinstance(d["tag"], str) or not (1 <= len(d["tag"]) <= 40)):
            return u.inv(tid, "bad_tag")
        sv = d["services"]
        if not isinstance(sv, list) or len(sv) < 1 or len(sv) > 20:
            return u.inv(tid, "bad_services")
        sset = set()
        for s in sv:
            if not isinstance(s, str) or not (1 <= len(s) <= 40) or s in sset or any(ch.isspace() or ch == ":" or ch == ">" for ch in s):
                return u.inv(tid, "bad_services")
            sset.add(s)
        hl = d["healthy"]
        if not isinstance(hl, list) or len(hl) > 20:
            return u.inv(tid, "bad_healthy")
        hset = set()
        for h in hl:
            if not isinstance(h, str) or h not in sset:
                return u.inv(tid, "bad_healthy")
            hset.add(h)
        ed = d["edges"]
        if not isinstance(ed, list) or len(ed) > 40:
            return u.inv(tid, "bad_edges")
        pairs = []
        for e in ed:
            if not isinstance(e, str) or len(e) > 80 or e.count(">") != 1:
                return u.inv(tid, "bad_edge")
            left, right = e.split(">")
            if ":" in right:
                parent, cond = right.split(":", 1)
                if ":" in parent or cond not in ("service_started", "service_healthy"):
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

    def fn_check_compose_limits(tid, d, u):
        if "services" not in d:
            return u.need(tid, ["services"])
        if "tag" in d and (not isinstance(d["tag"], str) or not (1 <= len(d["tag"]) <= 40)):
            return u.inv(tid, "bad_tag")
        sv = d["services"]
        if not isinstance(sv, list) or not (1 <= len(sv) <= 20):
            return u.inv(tid, "bad_services")
        keys = frozenset(("name", "mem_mb", "cpu_millis", "init", "log_driver", "max_size", "max_file"))
        seen_names = set()
        out = []
        for item in sv:
            if not isinstance(item, dict):
                return u.inv(tid, "bad_service")
            if len(item) != 7 or set(item.keys()) != keys:
                return u.inv(tid, "bad_service")
            for k in item.keys():
                if not isinstance(k, str):
                    return u.inv(tid, "bad_service")
            nm = item["name"]
            if not isinstance(nm, str) or not (1 <= len(nm) <= 40) or nm in seen_names or any(ch.isspace() for ch in nm):
                return u.inv(tid, "bad_name")
            seen_names.add(nm)
            mem = u.int_in(item["mem_mb"], 16, 1048576)
            if mem is None:
                return u.inv(tid, "bad_mem")
            cpu = u.int_in(item["cpu_millis"], 10, 100000)
            if cpu is None:
                return u.inv(tid, "bad_cpu")
            ini = item["init"]
            if not isinstance(ini, bool) or ini is not True:
                return u.inv(tid, "bad_init")
            ld = item["log_driver"]
            if not isinstance(ld, str) or ld != "json-file":
                return u.inv(tid, "bad_log_driver")
            ms = item["max_size"]
            if not isinstance(ms, str) or not (2 <= len(ms) <= 10):
                return u.inv(tid, "bad_max_size")
            body = ms[:-1] if ms[-1] in ("k", "K", "m", "M", "g", "G") else ms
            if not body or body[0] == "0" or any(not ("0" <= c <= "9") for c in body):
                return u.inv(tid, "bad_max_size")
            mf = u.int_in(item["max_file"], 1, 100)
            if mf is None:
                return u.inv(tid, "bad_max_file")
            out.append({"name": nm, "mem_mb": mem, "cpu_millis": cpu, "init": True, "log_driver": "json-file", "max_size": ms, "max_file": mf})
        return {"task_id": tid, "status": "valid", "services": out}

    CHECK_FNS = {
        "sec-distroless-base-migrate": fn_check_distroless,
        "sec-dnf-automatic-conf": fn_check_dnf,
        "sec-docker-bake-hcl-lint": fn_check_bake,
        "sec-docker-compose-depends": fn_check_compose_depends,
        "sec-docker-compose-limits": fn_check_compose_limits,
    }
    return CHECK_FNS


def _init_b2():
    def chk_incident(tid, d, u):
        import calendar, datetime, json, re
        if type(d) is not dict:
            return u.inv(tid, "invalid_input")
        if "events" not in d:
            return u.need(tid, ["events"])
        if set(d.keys()) - {"events", "window_minutes"}:
            return u.inv(tid, "invalid_input")
        win = 30
        if "window_minutes" in d:
            win = u.int_in(d["window_minutes"], 1, 1440)
            if win is None:
                return u.inv(tid, "invalid_input")
        src = d["events"]
        if type(src) is str:
            arr = []
            for row in src.splitlines():
                if not row.strip():
                    continue
                try:
                    arr.append(json.loads(row))
                except Exception:
                    return u.inv(tid, "invalid_input")
        elif type(src) is list:
            arr = src
        else:
            return u.inv(tid, "invalid_input")
        parsed = []
        for idx, item in enumerate(arr):
            if type(item) is not dict or set(("id", "kind", "ts")) - set(item.keys()):
                return u.inv(tid, "invalid_input")
            ident, kind, stamp = item["id"], item["kind"], item["ts"]
            if type(ident) is not str or not ident or len(ident) > 80 or type(kind) is not str or kind not in ("deploy", "alert", "error_spike") or type(stamp) is not str:
                return u.inv(tid, "invalid_input")
            rx = re.fullmatch(r"([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(Z|[+-][0-9]{2}:[0-9]{2})", stamp)
            if rx is None:
                return u.inv(tid, "invalid_input")
            y, mo, da, hh, mi, ss = [int(x) for x in rx.groups()[:6]]
            try:
                datetime.datetime(y, mo, da, hh, mi, ss)
            except ValueError:
                return u.inv(tid, "invalid_input")
            tz = rx.group(7)
            shift = 0
            if tz != "Z":
                oh, om = int(tz[1:3]), int(tz[4:6])
                if oh > 23 or om > 59:
                    return u.inv(tid, "invalid_input")
                shift = (oh * 3600 + om * 60) * (1 if tz[0] == "+" else -1)
            epoch = calendar.timegm((y, mo, da, hh, mi, ss, 0, 0, 0)) - shift
            try:
                utc_dt = datetime.datetime(1970, 1, 1) + datetime.timedelta(seconds=epoch)
            except OverflowError:
                return u.inv(tid, "invalid_input")
            parsed.append((epoch, idx, ident, kind, utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")))
        parsed.sort(key=lambda t: (t[0], t[1]))
        tl = [{"id": ident, "kind": kind, "ts": fmt} for _, _, ident, kind, fmt in parsed]
        spike_times = [t[0] for t in parsed if t[3] == "error_spike"]
        flagged = [t[2] for t in parsed if t[3] == "deploy" and any(0 < s - t[0] <= win * 60 for s in spike_times)]
        return {"task_id": tid, "status": "valid", "timeline": tl, "flagged_deploys": flagged, "flagged_count": len(flagged)}

    def chk_jenkins(tid, d, u):
        import re
        if type(d) is not dict:
            return u.inv(tid, "invalid_input")
        if "jenkinsfile" not in d:
            return u.need(tid, ["jenkinsfile"])
        if set(d.keys()) - {"jenkinsfile"}:
            return u.inv(tid, "invalid_input")
        src = d["jenkinsfile"]
        if type(src) is not str or not src.strip():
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
        body = _strip_jcomments(src)
        st = re.search(r"\bstage\s*\(", body)
        ag = re.search(r"\bagent\s+any\b", body)
        gan = bool(ag and (st is None or ag.start() < st.start()))
        head = body[:st.start()] if st else body
        timeout = re.search(r"\boptions\s*\{[^{}]*\btimeout\s*\(", head, re.S) is not None
        names = set()
        for wc in re.finditer(r"\bwithCredentials\s*\(\s*\[(.*?)\]\s*\)", body, re.S):
            for vr in re.finditer(r"\bvariable\s*:\s*['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]", wc.group(1)):
                names.add(vr.group(1))
        for cr in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*=\s*credentials\s*\(", body):
            names.add(cr.group(1))
        leaked = set()
        for shm in re.finditer(r'\bsh\s+"((?:[^"\\]|\\.)*)"', body):
            for varm in re.finditer(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)", shm.group(1)):
                name = varm.group(1)
                if name in names or re.search(r"(?i)(token|secret|pass|key|cred)", name):
                    leaked.add(name)
        out = []
        if gan:
            out.append("global_agent_any")
        if not timeout:
            out.append("missing_timeout_option")
        if leaked:
            out.append("unmasked_credential_sh")
        return {"task_id": tid, "status": "valid", "ok": not out, "issues": out, "global_agent_any": gan, "has_timeout": timeout, "unmasked_credentials": sorted(leaked)}

    def chk_journald(tid, d, u):
        import re
        if type(d) is not dict:
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("journald_conf", "root_volume_bytes") if k not in d]
        if miss:
            return u.need(tid, miss)
        if set(d.keys()) - {"journald_conf", "root_volume_bytes"}:
            return u.inv(tid, "invalid_input")
        text = d["journald_conf"]
        root = u.int_in(d["root_volume_bytes"], 1, 10**15)
        if type(text) is not str or not text.strip() or root is None:
            return u.inv(tid, "invalid_input")
        conf = {}
        for line in text.splitlines():
            line = line.strip()
            if not line or line[0] in "#;" or (line[0] == "[" and line[-1] == "]"):
                continue
            if "=" not in line:
                return u.inv(tid, "invalid_input")
            key, val = line.split("=", 1)
            conf[key.strip().lower()] = val.split("#", 1)[0].strip()
        out = []
        storage = conf.get("storage", "").lower() == "persistent"
        if not storage:
            out.append("storage_not_persistent")
        cap = root // 10
        use = None
        use_ok = False
        raw = conf.get("systemmaxuse")
        if raw is None:
            out.append("missing_system_max_use")
        elif len(raw) >= 2 and raw[-1] == "%" and u.digits(raw[:-1]) and len(raw[:-1]) <= 13:
            pct = int(raw[:-1])
            use = root * pct // 100
            use_ok = pct <= 10
            if not use_ok:
                out.append("system_max_use_exceeds_cap")
        else:
            mm = re.fullmatch(r"([0-9]+)\s*([KMGTPE])?(?:i?B)?", raw, re.I)
            if mm is None or not u.digits(mm.group(1)) or len(mm.group(1)) > 13:
                out.append("invalid_system_max_use")
            else:
                powers = {"": 0, "K": 1, "M": 2, "G": 3, "T": 4, "P": 5, "E": 6}
                unit = mm.group(2).upper() if mm.group(2) else ""
                use = int(mm.group(1)) * (1024 ** powers[unit])
                use_ok = use <= cap
                if not use_ok:
                    out.append("system_max_use_exceeds_cap")
        ret = None
        raw = conf.get("maxretentionsec")
        if raw is None:
            out.append("missing_max_retention")
        else:
            mm = re.fullmatch(r"(-?[0-9]+)\s*([A-Za-z]*)", raw)
            factors = {"": 1, "s": 1, "sec": 1, "second": 1, "seconds": 1, "m": 60, "min": 60, "minute": 60, "minutes": 60, "h": 3600, "hr": 3600, "hour": 3600, "hours": 3600, "d": 86400, "day": 86400, "days": 86400, "w": 604800, "week": 604800, "weeks": 604800, "month": 2592000, "months": 2592000, "y": 31536000, "year": 31536000, "years": 31536000}
            tok_n = mm.group(1) if mm is not None else ""
            mag_n = tok_n.lstrip("-")
            if mm is None or not u.digits(mag_n) or len(mag_n) > 13 or mm.group(2).lower() not in factors or int(tok_n) <= 0:
                out.append("invalid_max_retention")
            else:
                ret = int(tok_n) * factors[mm.group(2).lower()]
        burst = None
        raw = conf.get("ratelimitburst")
        if raw is None:
            out.append("missing_rate_limit_burst")
        else:
            mag_b = raw[1:] if (raw and raw[0] in "+-") else raw
            if not u.digits(mag_b) or len(mag_b) > 13:
                out.append("invalid_rate_limit_burst")
            else:
                burst = int(raw)
                if not 0 < burst <= 10000:
                    out.append("invalid_rate_limit_burst")
        return {"task_id": tid, "status": "valid", "ok": not out, "issues": out, "storage_persistent": storage, "cap_bytes": cap, "system_max_use_bytes": use, "system_max_use_ok": use_ok, "max_retention_sec": ret, "rate_limit_burst": burst}

    def chk_keepalived(tid, d, u):
        import re
        if type(d) is not dict:
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("primary", "backup") if k not in d]
        if miss:
            return u.need(tid, miss)
        if set(d.keys()) - {"primary", "backup"}:
            return u.inv(tid, "invalid_input")
        p, b = d["primary"], d["backup"]
        if type(p) is not str or type(b) is not str or not p.strip() or not b.strip():
            return u.inv(tid, "invalid_input")
        def one(txt):
            txt = re.sub(r"(?m)#.*$", "", txt)
            hm = re.search(r"\bvrrp_instance\s+\S+\s*\{", txt)
            if not hm:
                return None
            k = hm.end() - 1
            level = 0
            close = None
            while k < len(txt):
                if txt[k] == "{":
                    level += 1
                elif txt[k] == "}":
                    level -= 1
                    if level == 0:
                        close = k
                        break
                k += 1
            if close is None:
                return None
            body = txt[hm.end():close]
            v = re.search(r"\bvirtual_router_id\s+(-?[0-9]+)\b", body)
            pr = re.search(r"\bpriority\s+(-?[0-9]+)\b", body)
            vnum = None
            if v is not None:
                vstr = v.group(1)
                vmag = vstr[1:] if vstr[:1] == "-" else vstr
                if not u.digits(vmag) or len(vmag) > 13:
                    return None
                vnum = int(vstr)
            pnum = None
            if pr is not None:
                pstr = pr.group(1)
                pmag = pstr[1:] if pstr[:1] == "-" else pstr
                if not u.digits(pmag) or len(pmag) > 13:
                    return None
                pnum = int(pstr)
            au = re.search(r"\bauth_pass\s+(\S+)", body)
            vipm = re.search(r"\bvirtual_ipaddress\s*\{([^}]*)\}", body, re.S)
            vals = []
            if vipm:
                for row in vipm.group(1).splitlines():
                    row = row.split("#", 1)[0].strip()
                    if row:
                        vals.append(row.split()[0].strip('"\''))
            auth = au.group(1).strip().strip('"\'').strip(";") if au else None
            return (vnum, pnum, auth, sorted(vals), vipm is not None)
        pa, pb = one(p), one(b)
        if pa is None or pb is None:
            return u.inv(tid, "invalid_input")
        pv, pp, psa, pvs, phv = pa
        bv, bp, bsa, bvs, bhv = pb
        out = []
        if pv is None or bv is None:
            out.append("missing_vrid")
        if (pv is not None and (pv < 1 or pv > 255)) or (bv is not None and (bv < 1 or bv > 255)):
            out.append("vrid_out_of_range")
        if pv is not None and bv is not None and pv != bv:
            out.append("vrid_mismatch")
        if pp is None or bp is None:
            out.append("missing_priority")
        if pp is not None and pp == bp:
            out.append("priority_same")
        ok_auth = psa is not None and bsa is not None and len(psa) <= 8 and len(bsa) <= 8
        if psa is None or bsa is None:
            out.append("missing_auth_pass")
        if (psa is not None and len(psa) > 8) or (bsa is not None and len(bsa) > 8):
            out.append("auth_pass_too_long")
        if not phv or not bhv:
            out.append("missing_virtual_ipaddress")
        same = pvs == bvs
        if not same:
            out.append("vip_mismatch")
        return {"task_id": tid, "status": "valid", "ok": not out, "issues": out, "primary_vrid": pv, "backup_vrid": bv, "primary_priority": pp, "backup_priority": bp, "vips_match": same, "auth_ok": ok_auth}

    def chk_lima(tid, d, u):
        import re
        if type(d) is not dict:
            return u.inv(tid, "invalid_input")
        miss = [k for k in ("yaml", "host_cpus", "host_memory_gb", "host_disk_gb") if k not in d]
        if miss:
            return u.need(tid, miss)
        if set(d.keys()) - {"yaml", "host_cpus", "host_memory_gb", "host_disk_gb"}:
            return u.inv(tid, "invalid_input")
        y = d["yaml"]
        hc = u.int_in(d["host_cpus"], 1, 4096)
        hm = u.int_in(d["host_memory_gb"], 1, 1000000)
        hd = u.int_in(d["host_disk_gb"], 1, 1000000)
        if type(y) is not str or not y.strip() or hc is None or hm is None or hd is None:
            return u.inv(tid, "invalid_input")
        rows = [r.rstrip() for r in y.splitlines() if r.strip() and not r.lstrip().startswith("#")]
        vals = {}
        mounts = []
        fwds = []
        idx = 0
        while idx < len(rows):
            row = rows[idx]
            ind = len(row) - len(row.lstrip(" "))
            st = row.strip()
            if ind != 0 or st.startswith("-"):
                return u.inv(tid, "invalid_input")
            if ":" not in st:
                return u.inv(tid, "invalid_input")
            key, val = st.split(":", 1)
            key, val = key.strip(), val.strip()
            if key in ("mounts", "portForwards", "port_forwards"):
                got = []
                if val == "[]":
                    idx += 1
                elif val == "":
                    idx += 1
                    while idx < len(rows):
                        nrow = rows[idx]
                        nind = len(nrow) - len(nrow.lstrip(" "))
                        nst = nrow.strip()
                        if nind == 0 and not nst.startswith("-"):
                            break
                        if nst.startswith("-"):
                            cur = {}
                            tail = nst[1:].strip()
                            if tail:
                                if ":" not in tail:
                                    return u.inv(tid, "invalid_input")
                                a, b = tail.split(":", 1)
                                cur[a.strip()] = b.strip()
                            got.append(cur)
                        else:
                            if not got or ":" not in nst:
                                return u.inv(tid, "invalid_input")
                            a, b = nst.split(":", 1)
                            got[-1][a.strip()] = b.strip()
                        idx += 1
                else:
                    return u.inv(tid, "invalid_input")
                if key == "mounts":
                    mounts = got
                else:
                    fwds = got
                continue
            vals[key] = val
            idx += 1
        def as_int(s):
            s = s.strip().strip('"').strip("'")
            if not u.digits(s) or len(s) > 13:
                return None
            return int(s)
        def as_size(s):
            s = s.strip().strip('"').strip("'")
            m = re.fullmatch(r"([0-9]+)([KMGTPE]?)(?:i?B)?", s, re.I)
            if m is None or not u.digits(m.group(1)) or len(m.group(1)) > 13:
                return None
            power = {"": 0, "K": 1, "M": 2, "G": 3, "T": 4, "P": 5, "E": 6}[m.group(2).upper() if m.group(2) else ""]
            return int(m.group(1)) * (1024 ** power)
        if "cpus" not in vals or "memory" not in vals or "disk" not in vals:
            return u.inv(tid, "invalid_input")
        vc, vm, vd = as_int(vals["cpus"]), as_size(vals["memory"]), as_size(vals["disk"])
        if vc is None or vm is None or vd is None:
            return u.inv(tid, "invalid_input")
        out = []
        if vc > hc:
            out.append("cpu_exceeds_host")
        if vm > hm * (1024 ** 3):
            out.append("memory_exceeds_host")
        if vd > hd * (1024 ** 3):
            out.append("disk_exceeds_host")
        bad_root = False
        for mnt in mounts:
            loc = str(mnt.get("location", "")).strip().strip('"').strip("'")
            wr = str(mnt.get("writable", "false")).strip().strip('"').strip("'").lower() in ("true", "yes", "1", "on")
            if wr and loc.rstrip("/") == "":
                bad_root = True
        if bad_root:
            out.append("writable_root_mount")
        ports = []
        bad = False
        for fw in fwds:
            seen_hp = False
            hp = None
            for k, v in fw.items():
                if k.lower() == "hostport":
                    seen_hp = True
                    hp = as_int(v)
            if seen_hp:
                if hp is None or not (1 <= hp <= 65535):
                    bad = True
                else:
                    ports.append(hp)
        collide = len(ports) != len(set(ports))
        if collide:
            out.append("port_forward_collision")
        if bad:
            out.append("invalid_port_forward")
        return {"task_id": tid, "status": "valid", "ok": not out, "issues": out, "vm_cpus": vc, "vm_memory_bytes": vm, "vm_disk_bytes": vd, "writable_root_mount": bad_root, "port_collision": collide}

    CHECK_FNS = {
        "sec-incident-timeline-corr": chk_incident,
        "sec-jenkinsfile-agent-lint": chk_jenkins,
        "sec-journald-conf-audit": chk_journald,
        "sec-keepalived-vrrp-lint": chk_keepalived,
        "sec-lima-colima-vm-yaml": chk_lima,
    }
    return CHECK_FNS


def _init_b3():
    def fn_check_nix(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need_keys = ("trigger", "secret_scope", "declared_systems", "checked_systems", "gc_max_gb")
        miss = []
        for k in need_keys:
            if d.get(k) is None:
                miss.append(k)
        if miss:
            return u.need(tid, miss)
        trig = d.get("trigger")
        if not isinstance(trig, str):
            return u.inv(tid, "bad_input")
        if trig not in ("pull_request", "push", "pull_request_target", "workflow_dispatch"):
            return u.inv(tid, "bad_input")
        sc = d.get("secret_scope")
        if not isinstance(sc, str):
            return u.inv(tid, "bad_input")
        if sc not in ("untrusted_pr", "trusted_only", "none"):
            return u.inv(tid, "bad_input")
        dec = d.get("declared_systems")
        chk = d.get("checked_systems")
        if not isinstance(dec, list) or not isinstance(chk, list):
            return u.inv(tid, "bad_input")
        if len(dec) == 0 or len(chk) == 0 or len(dec) > 32 or len(chk) > 32:
            return u.inv(tid, "bad_input")
        for arr in (dec, chk):
            for el in arr:
                if not isinstance(el, str) or len(el) == 0 or len(el) > 80:
                    return u.inv(tid, "bad_input")
        gcv = u.int_in(d.get("gc_max_gb"), 0, 1000000)
        if gcv is None:
            return u.inv(tid, "bad_input")
        guard = not (sc == "untrusted_pr" and (trig == "pull_request" or trig == "pull_request_target"))
        covered = set(dec).issubset(set(chk))
        gc_ok = gcv > 0
        viol = []
        if guard is False:
            viol.append("secret_exposed_to_pr")
        if covered is False:
            viol.append("systems_not_covered")
        if gc_ok is False:
            viol.append("gc_limit_missing")
        viol.sort()
        return {"task_id": tid, "status": "valid", "secret_guard_ok": guard, "systems_covered": covered, "gc_bounded": gc_ok, "violations": viol}

    def fn_check_nomad(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        keys = ("job_name", "tasks", "network_ports", "service_ports", "restart_attempts", "restart_interval_sec")
        absent = []
        for k in keys:
            if d.get(k) is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        jn = d.get("job_name")
        if not isinstance(jn, str) or len(jn) < 1 or len(jn) > 80:
            return u.inv(tid, "bad_input")
        tlist = d.get("tasks")
        if not isinstance(tlist, list) or len(tlist) < 1 or len(tlist) > 32:
            return u.inv(tid, "bad_input")
        cpu_good = True
        mem_good = True
        for task in tlist:
            if not isinstance(task, dict):
                return u.inv(tid, "bad_input")
            if not ("name" in task and "cpu_mhz" in task and "memory_mb" in task):
                return u.inv(tid, "bad_input")
            tn = task.get("name")
            if not isinstance(tn, str) or len(tn) < 1 or len(tn) > 80:
                return u.inv(tid, "bad_input")
            c = u.int_in(task.get("cpu_mhz"), 0, 1000000)
            m = u.int_in(task.get("memory_mb"), 0, 1000000)
            if c is None or m is None:
                return u.inv(tid, "bad_input")
            if c < 1 or c > 4000:
                cpu_good = False
            if m < 1 or m > 8192:
                mem_good = False
        netp = d.get("network_ports")
        svcp = d.get("service_ports")
        if not isinstance(netp, list) or not isinstance(svcp, list):
            return u.inv(tid, "bad_input")
        if len(netp) > 32 or len(svcp) > 32:
            return u.inv(tid, "bad_input")
        for arr in (netp, svcp):
            for el in arr:
                if not isinstance(el, str) or len(el) < 1 or len(el) > 80:
                    return u.inv(tid, "bad_input")
        ra = u.int_in(d.get("restart_attempts"), 0, 100000)
        ri = u.int_in(d.get("restart_interval_sec"), 0, 100000000)
        if ra is None or ri is None:
            return u.inv(tid, "bad_input")
        pm = sorted(netp) == sorted(svcp)
        rok = ra <= 5 and ri >= 1
        viol = []
        if cpu_good is False:
            viol.append("cpu_bounds")
        if mem_good is False:
            viol.append("memory_bounds")
        if pm is False:
            viol.append("port_mismatch")
        if rok is False:
            viol.append("restart_bounds")
        viol.sort()
        return {"task_id": tid, "status": "valid", "job_name": jn, "task_count": len(tlist), "cpu_ok": cpu_good, "memory_ok": mem_good, "ports_match": pm, "restart_ok": rok, "violations": viol}

    def fn_check_ntp(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        fields = ("reference_id", "stratum", "offset_us", "leap_status", "sources")
        gone = []
        for k in fields:
            if d.get(k) is None:
                gone.append(k)
        if gone:
            return u.need(tid, gone)
        ref = d.get("reference_id")
        if not isinstance(ref, str) or len(ref) != 8:
            return u.inv(tid, "bad_input")
        for c in ref:
            if c not in "0123456789abcdefABCDEF":
                return u.inv(tid, "bad_input")
        st_main = u.int_in(d.get("stratum"), 0, 255)
        if st_main is None:
            return u.inv(tid, "bad_input")
        off_main = u.int_in(d.get("offset_us"), -1000000000, 1000000000)
        if off_main is None:
            return u.inv(tid, "bad_input")
        leap_v = d.get("leap_status")
        if not isinstance(leap_v, str):
            return u.inv(tid, "bad_input")
        if leap_v not in ("Normal", "Not synchronised", "Insert second", "Delete second"):
            return u.inv(tid, "bad_input")
        srcs = d.get("sources")
        if not isinstance(srcs, list) or len(srcs) < 1 or len(srcs) > 32:
            return u.inv(tid, "bad_input")
        n_reach = 0
        b_name = ""
        b_off = 0
        b_key = None
        for src in srcs:
            if not isinstance(src, dict):
                return u.inv(tid, "bad_input")
            if not ("name" in src and "stratum" in src and "offset_us" in src and "reachable" in src):
                return u.inv(tid, "bad_input")
            sn = src.get("name")
            if not isinstance(sn, str) or len(sn) < 1 or len(sn) > 80:
                return u.inv(tid, "bad_input")
            ss = u.int_in(src.get("stratum"), 0, 255)
            so = u.int_in(src.get("offset_us"), -1000000000, 1000000000)
            if ss is None or so is None:
                return u.inv(tid, "bad_input")
            sr = src.get("reachable")
            if not isinstance(sr, bool):
                return u.inv(tid, "bad_input")
            if sr:
                n_reach += 1
                k2 = (abs(so), ss, sn)
                if b_key is None or k2 < b_key:
                    b_key = k2
                    b_name = sn
                    b_off = so
        locked = ref != "00000000"
        st_ok = 1 <= st_main <= 4
        sla_ok = abs(off_main) <= 10000
        lp_ok = leap_v == "Normal"
        viol = []
        if locked is False:
            viol.append("reference_unlocked")
        if st_ok is False:
            viol.append("stratum_high")
        if sla_ok is False:
            viol.append("offset_sla")
        if lp_ok is False:
            viol.append("leap_abnormal")
        if n_reach == 0:
            viol.append("no_reachable_source")
        viol.sort()
        return {"task_id": tid, "status": "valid", "reference_locked": locked, "stratum": st_main, "stratum_ok": st_ok, "offset_us": off_main, "offset_ms_rounded": u.div_he(off_main, 1000), "within_sla": sla_ok, "leap_ok": lp_ok, "reachable_sources": n_reach, "best_source": b_name, "best_source_offset_us": b_off, "violations": viol}

    def fn_check_oci(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        required = ("user", "entrypoint", "cmd", "labels", "env")
        lack = []
        for k in required:
            if d.get(k) is None:
                lack.append(k)
        if lack:
            return u.need(tid, lack)
        usr = d.get("user")
        if not isinstance(usr, str) or len(usr) > 100:
            return u.inv(tid, "bad_input")
        sh = False
        for fld in ("entrypoint", "cmd"):
            val = d.get(fld)
            if isinstance(val, str):
                if len(val) > 4096:
                    return u.inv(tid, "bad_input")
                sh = True
            elif isinstance(val, list):
                if len(val) > 128:
                    return u.inv(tid, "bad_input")
                for part in val:
                    if not isinstance(part, str) or len(part) > 4096:
                        return u.inv(tid, "bad_input")
                if len(val) >= 2 and val[1] == "-c" and val[0] in ("sh", "/bin/sh", "bash", "/bin/bash", "dash", "/bin/dash"):
                    sh = True
            else:
                return u.inv(tid, "bad_input")
        lbls = d.get("labels")
        if not isinstance(lbls, dict) or len(lbls) > 128:
            return u.inv(tid, "bad_input")
        for kk, vv in lbls.items():
            if not isinstance(kk, str) or not isinstance(vv, str) or len(kk) < 1 or len(kk) > 256 or len(vv) > 4096:
                return u.inv(tid, "bad_input")
        ev = d.get("env")
        if not isinstance(ev, list) or len(ev) > 256:
            return u.inv(tid, "bad_input")
        sec = set()
        for ent in ev:
            if not isinstance(ent, str) or len(ent) > 4096 or "=" not in ent:
                return u.inv(tid, "bad_input")
            kk, vv = ent.split("=", 1)
            if len(kk) < 1:
                return u.inv(tid, "bad_input")
            upper_k = kk.upper()
            if vv != "" and any(tok in upper_k for tok in ("TOKEN", "SECRET", "PASSWORD", "PASSWD", "API_KEY", "PRIVATE_KEY", "CREDENTIAL")):
                sec.add(kk)
        is_root = usr == "" or usr == "root" or usr == "0" or usr.startswith("root:") or usr.startswith("0:")
        nr = not is_root
        lp = len(lbls) > 0
        sig = not sh
        viol = []
        if nr is False:
            viol.append("root_user")
        if sig is False:
            viol.append("shell_form_entrypoint")
        if lp is False:
            viol.append("missing_labels")
        if len(sec) > 0:
            viol.append("secret_in_env")
        viol.sort()
        return {"task_id": tid, "status": "valid", "non_root_user": nr, "sigterm_forwarding_ok": sig, "labels_present": lp, "secret_env_keys": sorted(sec), "secret_env_count": len(sec), "violations": viol}

    def fn_check_oom(tid, d, u):
        if not isinstance(d, dict):
            return u.inv(tid, "bad_input")
        need = ("log",)
        absent = []
        for k in need:
            if d.get(k) is None:
                absent.append(k)
        if absent:
            return u.need(tid, absent)
        text = d.get("log")
        if not isinstance(text, str) or len(text) < 1 or len(text) > 20000:
            return u.inv(tid, "bad_input")
        got = False
        out_pid = 0
        out_comm = ""
        tot = 0
        anon = 0
        fil = 0
        groups = {}
        for row in text.splitlines():
            if "Killed process " in row:
                piece = row.split("Killed process ", 1)[1].strip()
                bits = piece.split(" ", 1)
                if len(bits) != 2:
                    return u.inv(tid, "bad_input")
                pnum = bits[0]
                if not u.digits(pnum) or len(pnum) > 13:
                    return u.inv(tid, "bad_input")
                pval = int(pnum)
                if u.int_in(pval, 1, 4194304) is None:
                    return u.inv(tid, "bad_input")
                rem = bits[1].strip()
                if not rem.startswith("("):
                    return u.inv(tid, "bad_input")
                rp = rem.find(")")
                if rp <= 1:
                    return u.inv(tid, "bad_input")
                cval = rem[1:rp]
                if len(cval) > 80:
                    return u.inv(tid, "bad_input")
                rest_body = rem[rp + 1:]
                parsed = {}
                for tag in ("total-vm", "anon-rss", "file-rss"):
                    pos = rest_body.find(tag + ":")
                    if pos < 0:
                        return u.inv(tid, "bad_input")
                    sub = rest_body[pos + len(tag) + 1:]
                    p = 0
                    while p < len(sub) and "0" <= sub[p] <= "9":
                        p += 1
                    if p == 0 or p > 13 or not u.digits(sub[:p]):
                        return u.inv(tid, "bad_input")
                    if sub[p:p + 2].lower() != "kb":
                        return u.inv(tid, "bad_input")
                    kval = int(sub[:p])
                    if u.int_in(kval, 0, 1000000000000) is None:
                        return u.inv(tid, "bad_input")
                    parsed[tag] = kval
                if got is False:
                    got = True
                    out_pid = pval
                    out_comm = cval
                    tot = parsed["total-vm"]
                    anon = parsed["anon-rss"]
                    fil = parsed["file-rss"]
            elif "cgroup " in row and " usage " in row:
                pos2 = row.find("cgroup ")
                rem2 = row[pos2 + len("cgroup "):]
                if " usage " in rem2:
                    gname, guse = rem2.split(" usage ", 1)
                    gname = gname.strip()
                    guse = guse.strip()
                    if len(gname) > 0 and len(gname) <= 80 and guse.endswith("kB"):
                        digits = guse[:-2]
                        if u.digits(digits) and len(digits) <= 13:
                            gval = int(digits)
                            if gval >= 0 and gval <= 1000000000000:
                                if gname in groups:
                                    if gval > groups[gname]:
                                        groups[gname] = gval
                                else:
                                    groups[gname] = gval
        if got is False:
            return u.inv(tid, "bad_input")
        ranked = sorted(groups.items(), key=lambda kv: (-kv[1], kv[0]))
        tops = []
        for gname, gval in ranked[:3]:
            tops.append({"name": gname, "usage_mib": u.div_he(gval, 1024)})
        return {"task_id": tid, "status": "valid", "killed_pid": out_pid, "killed_comm": out_comm, "total_vm_mib": u.div_he(tot, 1024), "anon_rss_mib": u.div_he(anon, 1024), "file_rss_mib": u.div_he(fil, 1024), "top_cgroups": tops}

    CHECK_FNS = {
        "sec-nix-ci-cachix-audit": fn_check_nix,
        "sec-nomad-job-hcl-lint": fn_check_nomad,
        "sec-ntp-clock-drift-audit": fn_check_ntp,
        "sec-oci-image-config-audit": fn_check_oci,
        "sec-oom-killer-dmesg-parse": fn_check_oom,
    }
    return CHECK_FNS


VERIFIERS = {
    **_init_b0(),
    **_init_b1(),
    **_init_b2(),
    **_init_b3(),
}


TITLE_TO_TASK: dict[str, str] = {
  "Prometheus blackbox.yml probes to TLS & status-code check": "sec-blackbox-exporter-yml",
  "Btrfs subvolume layout + snapper config to timeline prune audit": "sec-btrfs-subvol-snapper",
  "Buildah shell build script to rootless & cleanup audit": "sec-buildah-oci-script-lint",
  "Buildkite pipeline.yml to concurrency, retry & queue lint": "sec-buildkite-pipeline-lint",
  "Endpoint burst/RPS spec to Nginx limit_req & Caddy rate rules": "sec-caddy-nginx-rate-limit",
  "Debian/Alpine runtime Dockerfile to Distroless/Chainguard patch": "sec-distroless-base-migrate",
  "RHEL/Fedora /etc/dnf/automatic.conf to security patch audit": "sec-dnf-automatic-conf",
  "docker-bake.hcl to target inheritance, platforms & cache lint": "sec-docker-bake-hcl-lint",
  "docker-compose.yml to service_healthy depends_on & cycle audit": "sec-docker-compose-depends",
  "docker-compose.yml to CPU/mem limits & log rotation audit": "sec-docker-compose-limits",
  "Deploy, alert & error-spike JSONL logs to unified timeline": "sec-incident-timeline-corr",
  "Declarative Jenkinsfile to timeout, agent & credential lint": "sec-jenkinsfile-agent-lint",
  "/etc/systemd/journald.conf to disk cap & rate-limit audit": "sec-journald-conf-audit",
  "Primary & Backup keepalived.conf pair to VRRP parity audit": "sec-keepalived-vrrp-lint",
  "Lima / Colima VM YAML to host-capacity & mount safety lint": "sec-lima-colima-vm-yaml",
  "Nix CI workflow YAML to Cachix secret scope & flake check lint": "sec-nix-ci-cachix-audit",
  "HashiCorp Nomad job .nomad.hcl to resource & restart audit": "sec-nomad-job-hcl-lint",
  "chronyc tracking & sources dump to stratum & offset SLA check": "sec-ntp-clock-drift-audit",
  "OCI image inspect JSON to exec-form CMD & env secret audit": "sec-oci-image-config-audit",
  "Linux kernel dmesg OOM-killer log to memory-culprit JSON": "sec-oom-killer-dmesg-parse"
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
        return ["FIX: wrong workflow for this memo heading."]
    if not _eq(out, exp):
        _, raw_pay = _parse_messy_memo(raw_input)
        cnt_hint = f" Memo has EXACTLY {len(raw_pay)} bullet(s)." if isinstance(raw_pay, dict) else ""
        if out.get("status") == "invalid" and out.get("error") == "bad_shape":
            return [f"FIX: unexpected or altered bullet, or wrong JSON kind.{cnt_hint} Keep only the memo bullets verbatim."]
        if out.get("status") == "needs_more_data" and exp.get("status") != "needs_more_data":
            return [f"FIX: omitted memo bullet(s).{cnt_hint} Copy every memo bullet verbatim."]
        return ["FIX: payload disagrees with memo bullets. Preserve each memo bullet verbatim."]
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
