#!/usr/bin/env python3
"""Two-layer checker for the devops-security bot cluster family skill.

Layer 1, runtime: reads the case brief and the rendered result only, verifies the result is
grounded in that brief (entity, as-of date, record count, row ids, every copied value), then
re-proves the task arithmetic identities from the brief. It never reads the expected answer,
and its FIX lines name the rule that failed, never a value.

Layer 2, grade: runs layer 1, then dispatches on task_id to one of twenty dedicated task
graders, each comparing the whole result with the case expected result strictly.

Both a positional phase (runtime or grade) and --mode are accepted.
Pure standard library, read-only.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

TASK_IDS: tuple[str, ...] = (
    "access-log-bot-cluster",
    "ansible-inventory-gen",
    "backup-retention-plan",
    "branch-protection-json",
    "caddyfile-route-gen",
    "cloudflare-headers-gen",
    "cloudtrail-risk-extract",
    "compose-healthcheck-audit",
    "cron-overlap-audit",
    "csp-header-builder",
    "cve-cvss-matcher",
    "firewall-shadow-check",
    "firewall-ufw-rules",
    "gdpr-retention-map",
    "gha-pin-sha-audit",
    "haproxy-acl-gen",
    "har-cookie-inventory",
    "helm-values-schema",
    "http-sec-headers-audit",
    "iam-least-priv-diff",
)

# One private parameter key per task. A copied card that carries another task's key cannot be
# solved as this task, which powers the mechanical misroute fix.
SIGNATURES: dict[str, frozenset[str]] = {
    "access-log-bot-cluster": frozenset({"burst_min"}),
    "ansible-inventory-gen": frozenset({"ssh_user"}),
    "backup-retention-plan": frozenset({"snapshots"}),
    "branch-protection-json": frozenset({"reviewers"}),
    "caddyfile-route-gen": frozenset({"tls_mode"}),
    "cloudflare-headers-gen": frozenset({"edge_ttl"}),
    "cloudtrail-risk-extract": frozenset({"root_actor"}),
    "compose-healthcheck-audit": frozenset({"db_port"}),
    "cron-overlap-audit": frozenset({"alert_concurrency"}),
    "csp-header-builder": frozenset({"report_uri"}),
    "cve-cvss-matcher": frozenset({"cvss"}),
    "firewall-shadow-check": frozenset({"default_action"}),
    "firewall-ufw-rules": frozenset({"ssh_port"}),
    "gdpr-retention-map": frozenset({"default_ttl_days"}),
    "gha-pin-sha-audit": frozenset({"sha_len"}),
    "haproxy-acl-gen": frozenset({"rate_limit"}),
    "har-cookie-inventory": frozenset({"site_domain"}),
    "helm-values-schema": frozenset({"schema_draft"}),
    "http-sec-headers-audit": frozenset({"expect_hsts"}),
    "iam-least-priv-diff": frozenset({"deny_guard"}),
}

TIER_ORDER = ("daily", "weekly", "monthly", "yearly")
RISK_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}
EXPECTED_HEADERS = (
    "content-security-policy",
    "permissions-policy",
    "referrer-policy",
    "strict-transport-security",
    "x-content-type-options",
)
CVSS_WEIGHTS = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.20},
    "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62},
    "C": {"H": 0.56, "L": 0.22, "N": 0.0},
    "I": {"H": 0.56, "L": 0.22, "N": 0.0},
    "A": {"H": 0.56, "L": 0.22, "N": 0.0},
}
CVSS_PR_UNCHANGED = {"N": 0.85, "L": 0.62, "H": 0.27}
CVSS_PR_CHANGED = {"N": 0.85, "L": 0.68, "H": 0.50}
IPV4_RE = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?:/(\d{1,2}))?$")
INT_RE = re.compile(r"^[+-]?\d+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CRON_ITEM_RE = re.compile(r"^(?:\*|\*/(\d+)|(\d+)(?:-(\d+))?)$")


class SkillError(Exception):
    """A card that cannot be rendered exactly."""

    def __init__(self, messages: list[str]):
        super().__init__("; ".join(messages))
        self.messages = messages


def _fail(message: str) -> None:
    raise SkillError([message])


def _norm_key(text: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).strip().lower()).strip("_")


def _clean(line: Any) -> str:
    text = str(line).strip()
    while text[:2] in ("- ", "* ", "+ "):
        text = text[2:].strip()
    return text


def _pairs(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for part in str(text).split("|"):
        item = part.strip()
        if not item:
            continue
        if "=" in item:
            key, value = item.split("=", 1)
        elif ":" in item:
            key, value = item.split(":", 1)
        else:
            key, value = item, ""
        key = _norm_key(key)
        if key:
            out.append((key, value.strip()))
    return out


END_PREFIXES = ("task:", "task id:", "task_id:", "task=", "task_id=", "task id=")


class Brief:
    """Entity, as-of date, parameter map and record list parsed from copied lines."""

    def __init__(self, entity: str, as_of: str, params: dict[str, str], records: list[dict[str, str]]):
        self.entity = entity
        self.as_of = as_of
        self.params = params
        self.records = records

    def text(self, *names: str) -> str:
        for name in names:
            key = _norm_key(name)
            if key in self.params and self.params[key] != "":
                return self.params[key]
        return ""

    def need(self, *names: str) -> str:
        found = self.text(*names)
        if not found:
            _fail("FIX: params line is missing the " + _norm_key(names[0]) + " key.")
        return found

    def whole(self, *names: str) -> int:
        return _as_int(self.need(*names), _norm_key(names[0]))


def _as_int(text: str, label: str) -> int:
    raw = str(text).strip()
    if INT_RE.fullmatch(raw) is None:
        _fail("FIX: " + label + " must be a whole number.")
    return int(raw)


def _as_yes(text: str) -> bool:
    return str(text).strip().lower() in ("yes", "true", "y", "1", "on")


def _parse_brief(lines: list[str]) -> Brief:
    entity = ""
    as_of = ""
    params: dict[str, str] = {}
    records: list[dict[str, str]] = []
    seen = 0
    for raw in lines:
        line = _clean(raw)
        if not line:
            continue
        seen += 1
        low = line.lower()
        if any(low.startswith(prefix) for prefix in END_PREFIXES):
            continue
        stripped = re.sub(r"^[^:=]*[:=]", "", line, count=1).strip()
        if low.startswith("entity") and re.match(r"^entity\s*[:=]", low):
            for part in line.split("|"):
                if ":" not in part and "=" not in part:
                    continue
                key, value = re.split(r"[:=]", part, maxsplit=1)
                key = _norm_key(key)
                if key == "entity" and not entity:
                    entity = value.strip()
                elif key in ("as_of", "as_of_date", "date") and not as_of:
                    as_of = value.strip()
            continue
        if re.match(r"^(params?|settings?)\s*[:=]", low):
            for key, value in _pairs(stripped):
                params[key] = value
            continue
        if re.match(r"^(records?|rows?|lines?|items?)\s*[:=]", low):
            parts = [part.strip() for part in stripped.split("|") if part.strip()]
            if not parts:
                continue
            record: dict[str, str] = {}
            head = parts[0]
            if "=" in head or ":" in head:
                pairs = _pairs(stripped)
                if not pairs:
                    continue
                row_id = pairs[0][1]
                for key, value in pairs:
                    record[key] = value
            else:
                row_id = head
                for key, value in _pairs("|".join(parts[1:])):
                    record[key] = value
            if not row_id:
                _fail("FIX: every record line needs a row id before the first pipe.")
            record["_id"] = row_id
            records.append(record)
            continue
        if ":" not in line and "=" not in line:
            # A copied title or heading carries no data: ignore it instead of rejecting the card.
            continue
        for key, value in _pairs(line):
            if key in ("as_of", "as_of_date", "date") and not as_of and value:
                as_of = value
            else:
                params.setdefault(key, value)
    if not seen:
        _fail("FIX: card lines are empty.")
    if not entity:
        _fail("FIX: entity line is missing.")
    if DATE_RE.fullmatch(as_of) is None:
        _fail("FIX: as-of date must be YYYY-MM-DD.")
    if not params:
        _fail("FIX: params line is missing.")
    if not records:
        _fail("FIX: record lines are missing.")
    return Brief(entity, as_of, params, records)


def _parse_card(card: Any) -> tuple[str, Brief]:
    if not isinstance(card, dict):
        _fail("FIX: card must be one JSON object.")
    if set(card) != {"task_id", "lines"}:
        _fail("FIX: card must have exactly the task_id and lines keys.")
    task_id = card.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        _fail("FIX: task_id must be one exact id from the cue table.")
    lines = card.get("lines")
    if not isinstance(lines, list) or not lines:
        _fail("FIX: lines must be a non-empty array of strings.")
    for item in lines:
        if not isinstance(item, str):
            _fail("FIX: every lines entry must be a string.")
    brief = _parse_brief(lines)
    return task_id, brief


def _card_keys(brief: Brief) -> set[str]:
    keys = set(brief.params)
    for record in brief.records:
        keys.update(record)
    keys.discard("_id")
    return keys


def _check_signature(task_id: str, brief: Brief) -> None:
    keys = _card_keys(brief)
    if SIGNATURES[task_id] <= keys:
        return
    matches = [other for other in TASK_IDS if SIGNATURES[other] <= keys]
    if len(matches) == 1:
        other = matches[0]
        _fail("FIX: copied lines match " + other + " keys, set task_id to " + other)
    _fail("FIX: copied lines are missing the " + sorted(SIGNATURES[task_id])[0] + " key.")


def _ip4(text: str) -> int:
    match = IPV4_RE.fullmatch(str(text).strip())
    if match is None:
        _fail("FIX: every record needs a dotted IPv4 address.")
    octets = [int(match.group(index)) for index in (1, 2, 3, 4)]
    if any(octet > 255 for octet in octets):
        _fail("FIX: every record needs a dotted IPv4 address.")
    return (octets[0] << 24) | (octets[1] << 16) | (octets[2] << 8) | octets[3]


def _ip_text(value: int) -> str:
    return ".".join(str((value >> shift) & 0xFF) for shift in (24, 16, 8, 0))


def _cidr(text: str) -> tuple[int, int]:
    match = IPV4_RE.fullmatch(str(text).strip())
    if match is None:
        _fail("FIX: every source must be a dotted IPv4 address or CIDR block.")
    octets = [int(match.group(index)) for index in (1, 2, 3, 4)]
    if any(octet > 255 for octet in octets):
        _fail("FIX: every source must be a dotted IPv4 address or CIDR block.")
    prefix = int(match.group(5)) if match.group(5) is not None else 32
    if prefix > 32:
        _fail("FIX: every source prefix must be 0 to 32.")
    net = (octets[0] << 24) | (octets[1] << 16) | (octets[2] << 8) | octets[3]
    mask = 0 if prefix == 0 else (0xFFFFFFFF << (32 - prefix)) & 0xFFFFFFFF
    return net & mask, prefix


def _cidr_covers(broader: tuple[int, int], narrower: tuple[int, int]) -> bool:
    base, width = broader
    other, other_width = narrower
    if width > other_width:
        return False
    shift = 32 - width
    return (base >> shift) == (other >> shift)


def _version(text: str) -> tuple[int, ...]:
    parts = str(text).strip().split(".")
    out: list[int] = []
    for part in parts:
        if INT_RE.fullmatch(part) is None:
            _fail("FIX: every package version must be dotted whole numbers.")
        out.append(int(part))
    return tuple(out)


def _version_lt(left: tuple[int, ...], right: tuple[int, ...]) -> bool:
    width = max(len(left), len(right))
    padded_left = left + (0,) * (width - len(left))
    padded_right = right + (0,) * (width - len(right))
    return padded_left < padded_right


def _cron_field(text: str, low: int, high: int) -> set[int] | None:
    values: set[int] = set()
    for item in text.split(","):
        match = CRON_ITEM_RE.fullmatch(item)
        if match is None:
            return None
        if item == "*":
            values.update(range(low, high + 1))
        elif match.group(1) is not None:
            step = int(match.group(1))
            if step < 1:
                return None
            values.update(range(low, high + 1, step))
        elif match.group(3) is not None:
            start, stop = int(match.group(2)), int(match.group(3))
            if start < low or stop > high or start > stop:
                return None
            values.update(range(start, stop + 1))
        else:
            number = int(match.group(2))
            if number < low or number > high:
                return None
            values.add(number)
    return values


def _cron_minutes(expr: str) -> list[int] | None:
    fields = str(expr).split()
    if len(fields) != 5:
        return None
    minutes = _cron_field(fields[0], 0, 59)
    hours = _cron_field(fields[1], 0, 23)
    if minutes is None or hours is None:
        return None
    if fields[2] != "*" or fields[3] != "*" or fields[4] != "*":
        return None
    return sorted(hour * 60 + minute for hour in hours for minute in minutes)


def _requirement(brief: Brief, key: str) -> str:
    value = brief.params.get(key, "")
    if not value:
        _fail("FIX: params line is missing the " + key + " key.")
    return value


# --- SOLVERS BEGIN ---


def _solve_access_log_bot_cluster(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    burst = brief.whole("burst_min")
    top_n = brief.whole("top_n")
    scanner = _requirement(brief, "scanner_ua")
    total = 0
    status_hits: dict[str, int] = {}
    blocks: dict[str, int] = {}
    burst_ids: list[str] = []
    scanner_hits = 0
    for record in brief.records:
        hits = _as_int(record.get("hits", ""), "hits")
        status = record.get("status", "")
        agent = record.get("ua", "")
        if not status or not agent:
            _fail("FIX: every log row needs status, hits and ua fields.")
        block = _ip_text(_ip4(record["_id"]) & 0xFFFFFF00) + "/24"
        total += hits
        status_hits[status] = status_hits.get(status, 0) + hits
        blocks[block] = blocks.get(block, 0) + hits
        if hits >= burst:
            burst_ids.append(record["_id"])
        if agent == scanner:
            scanner_hits += hits
    ranked = sorted(blocks, key=lambda block: (-blocks[block], block))
    values = {
        "total_hits": total,
        "status_hits": status_hits,
        "burst_ips": sorted(burst_ids),
        "top_blocks": ranked[:top_n],
        "scanner_hits": scanner_hits,
        "log_lines": len(brief.records),
    }
    checks = {"hits_tie": sum(status_hits.values()) == total}
    return values, checks


def _solve_ansible_inventory_gen(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    ssh_user = _requirement(brief, "ssh_user")
    inventory = _requirement(brief, "inventory_name")
    hosts: list[str] = []
    groups: set[str] = set()
    ips: list[str] = []
    lines: list[str] = []
    for record in brief.records:
        host = record["_id"]
        ip = record.get("ip", "")
        group = record.get("group", "ungrouped")
        _ip4(ip)
        hosts.append(host)
        groups.add(group)
        ips.append(ip)
        lines.append(host + " ansible_host=" + ip + " ansible_user=" + ssh_user)
    duplicates = sorted({ip for ip in ips if ips.count(ip) > 1})
    values = {
        "groups": sorted(groups),
        "host_count": len(hosts),
        "duplicate_ips": duplicates,
        "ssh_user": ssh_user,
        "inventory_name": inventory,
        "host_lines": [line for _, line in sorted(zip(hosts, lines))],
    }
    checks = {"hosts_unique": len(hosts) == len(set(hosts))}
    return values, checks


def _solve_backup_retention_plan(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    snapshots = brief.whole("snapshots")
    tool = _requirement(brief, "tool")
    tiers: dict[str, int] = {}
    order: list[str] = []
    for record in brief.records:
        tier = record["_id"].strip().lower()
        keep = _as_int(record.get("keep", ""), "keep")
        if keep < 0:
            _fail("FIX: every keep count must be zero or more.")
        tiers[tier] = keep
        order.append(tier)
    canonical = [tier for tier in TIER_ORDER if tier in tiers]
    if sorted(canonical) != sorted(tiers):
        _fail("FIX: every tier must be daily, weekly, monthly or yearly.")
    flags = " ".join("--keep-" + tier + " " + str(tiers[tier]) for tier in canonical)
    kept = min(snapshots, sum(tiers.values()))
    values = {
        "flags": flags,
        "kept": kept,
        "dropped": snapshots - kept,
        "tiers": {tier: tiers[tier] for tier in canonical},
        "tool": tool,
        "snapshot_total": snapshots,
    }
    checks = {"gfs_order": order == canonical, "kept_within_total": 0 <= kept <= snapshots}
    return values, checks


def _solve_branch_protection_json(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    reviewers = brief.whole("reviewers")
    ruleset = _requirement(brief, "ruleset")
    linear = _as_yes(_requirement(brief, "linear"))
    force_push = _as_yes(_requirement(brief, "force_push"))
    required: list[str] = []
    for record in brief.records:
        check = record["_id"]
        if _as_yes(record.get("required", "no")):
            required.append(check)
    values = {
        "ruleset": ruleset,
        "required_checks": sorted(required),
        "required_approvals": reviewers,
        "linear_history": linear,
        "allow_force_pushes": force_push,
    }
    checks = {
        "approvals_min_1": reviewers >= 1,
        "force_push_off": not force_push,
        "checks_unique": len(required) == len(set(required)),
    }
    return values, checks


def _solve_caddyfile_route_gen(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    tls = _requirement(brief, "tls_mode")
    email = _requirement(brief, "email")
    hosts: list[str] = []
    directives: list[str] = []
    for record in brief.records:
        host = record["_id"]
        upstream = record.get("upstream", "")
        if not upstream:
            _fail("FIX: every route row needs an upstream field.")
        hosts.append(host)
        directives.append(host + " { reverse_proxy " + upstream + " }")
    collisions = len(hosts) - len(set(hosts))
    values = {
        "sites": len(hosts),
        "hosts": sorted(hosts),
        "collisions": collisions,
        "tls": tls,
        "email": email,
        "directives": [line for _, line in sorted(zip(hosts, directives))],
    }
    checks = {"hosts_unique": collisions == 0}
    return values, checks


def _solve_cloudflare_headers_gen(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    edge_ttl = brief.whole("edge_ttl")
    redirect_code = brief.whole("redirect_code")
    cache_rules = 0
    redirects: dict[str, str] = {}
    cache_values: list[int] = []
    for record in brief.records:
        path = record["_id"]
        if "cache" in record:
            cache_rules += 1
            cache_values.append(_as_int(record["cache"], "cache"))
        if "to" in record or "target" in record:
            redirects[path] = record.get("to") or record.get("target", "")
    loop_count = 0
    for source, target in redirects.items():
        seen_paths = {source}
        cursor = target
        while cursor:
            if cursor in seen_paths:
                loop_count += 1
                break
            seen_paths.add(cursor)
            cursor = redirects.get(cursor, "")
    values = {
        "cache_rules": cache_rules,
        "redirects": len(redirects),
        "cache_max": max(cache_values) if cache_values else 0,
        "edge_ttl": edge_ttl,
        "redirect_code": redirect_code,
        "loop_count": loop_count,
    }
    checks = {"loop_free": loop_count == 0}
    return values, checks


def _solve_cloudtrail_risk_extract(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    root_actor = _requirement(brief, "root_actor")
    floor = _requirement(brief, "min_risk").strip().lower()
    if floor not in RISK_RANK:
        _fail("FIX: min_risk must be low, medium, high or critical.")
    high_ids: list[str] = []
    actors: set[str] = set()
    events: dict[str, int] = {}
    root_events = 0
    for record in brief.records:
        event = record.get("event", "")
        actor = record.get("actor", "")
        risk = record.get("risk", "").strip().lower()
        if not event or not actor or risk not in RISK_RANK:
            _fail("FIX: every audit row needs event, actor and risk fields.")
        actors.add(actor)
        events[event] = events.get(event, 0) + 1
        if actor == root_actor:
            root_events += 1
        if RISK_RANK[risk] >= RISK_RANK[floor]:
            high_ids.append(record["_id"])
    values = {
        "high_ids": sorted(high_ids),
        "root_events": root_events,
        "actors": sorted(actors),
        "events": events,
        "event_count": len(brief.records),
    }
    checks = {"ids_grounded": len({record["_id"] for record in brief.records}) == len(brief.records)}
    return values, checks


def _solve_compose_healthcheck_audit(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    db_port = brief.whole("db_port")
    _requirement(brief, "stack")
    missing: list[str] = []
    latest: list[str] = []
    privileged: list[str] = []
    exposed: list[str] = []
    names: list[str] = []
    for record in brief.records:
        service = record["_id"]
        image = record.get("image", "")
        names.append(service)
        if not image:
            _fail("FIX: every service row needs an image field.")
        if not _as_yes(record.get("healthcheck", "no")):
            missing.append(service)
        if image.endswith(":latest"):
            latest.append(service)
        if _as_yes(record.get("privileged", "no")):
            privileged.append(service)
        publish = record.get("publish", "")
        if publish.startswith("0.0.0.0:") and publish.endswith(":" + str(db_port)):
            exposed.append(service)
    values = {
        "missing_healthcheck": sorted(missing),
        "latest_tags": sorted(latest),
        "privileged": sorted(privileged),
        "exposed_db": sorted(exposed),
        "service_count": len(names),
    }
    universe = set(names)
    checks = {"findings_tie": all(set(item) <= universe for item in (missing, latest, privileged, exposed))}
    return values, checks


def _solve_cron_overlap_audit(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    alert = brief.whole("alert_concurrency")
    windows: dict[str, list[tuple[int, int]]] = {}
    invalid: list[str] = []
    for record in brief.records:
        job = record["_id"]
        starts = _cron_minutes(record.get("expr", ""))
        if starts is None:
            invalid.append(job)
            continue
        duration = _as_int(record.get("minutes", ""), "minutes")
        if duration <= 0:
            invalid.append(job)
            continue
        windows[job] = [(start, start + duration) for start in starts]
    names = sorted(windows)
    overlaps: set[str] = set()
    for index, left in enumerate(names):
        for right in names[index + 1:]:
            if any(a_start < b_end and b_start < a_end for a_start, a_end in windows[left] for b_start, b_end in windows[right]):
                overlaps.add(left + "+" + right)
    events: list[tuple[int, int]] = []
    for spans in windows.values():
        for start, end in spans:
            events.append((start, 1))
            events.append((end, -1))
    active = 0
    peak = 0
    for _, delta in sorted(events):
        active += delta
        peak = max(peak, active)
    values = {
        "overlap_pairs": sorted(overlaps),
        "peak_concurrency": peak,
        "invalid": sorted(invalid),
        "job_count": len(brief.records),
        "window_minutes": 1440,
    }
    checks = {"peak_alert": peak >= alert, "expr_valid": not invalid}
    return values, checks


def _solve_csp_header_builder(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    report_uri = _requirement(brief, "report_uri")
    _requirement(brief, "mode")
    directives: dict[str, list[str]] = {}
    unsafe_dropped = 0
    wildcard_dropped = 0
    kept = 0
    for record in brief.records:
        directive = record["_id"]
        origin = record.get("origin", "")
        if not origin:
            _fail("FIX: every source row needs an origin field.")
        if "unsafe-inline" in origin or "unsafe-eval" in origin:
            unsafe_dropped += 1
            continue
        if "*" in origin:
            wildcard_dropped += 1
            continue
        directives.setdefault(directive, []).append(origin)
        kept += 1
    ordered = {directive: sorted(directives[directive]) for directive in sorted(directives)}
    header = "; ".join(directive + " " + " ".join(ordered[directive]) for directive in ordered)
    values = {
        "directives": ordered,
        "origin_count": kept,
        "unsafe_dropped": unsafe_dropped,
        "wildcard_dropped": wildcard_dropped,
        "header": header,
        "report_uri": report_uri,
    }
    checks = {"zero_unsafe": unsafe_dropped == 0, "zero_wildcard": wildcard_dropped == 0}
    return values, checks


def _cvss_roundup(value: float) -> float:
    return math.ceil(round(value, 6) * 10) / 10.0


def _cvss_score(vector: str) -> tuple[str, str]:
    metrics: dict[str, str] = {}
    for part in str(vector).strip().split("/"):
        if ":" not in part:
            continue
        key, value = part.split(":", 1)
        metrics[key.strip().upper()] = value.strip().upper()
    for key in ("AV", "AC", "PR", "UI", "S", "C", "I", "A"):
        if key not in metrics:
            _fail("FIX: the cvss vector must name AV, AC, PR, UI, S, C, I and A.")
    if metrics["AV"] not in CVSS_WEIGHTS["AV"] or metrics["AC"] not in CVSS_WEIGHTS["AC"]:
        _fail("FIX: the cvss vector has an unknown AV or AC value.")
    if metrics["S"] not in ("U", "C") or metrics["UI"] not in CVSS_WEIGHTS["UI"]:
        _fail("FIX: the cvss vector has an unknown S or UI value.")
    for key in ("C", "I", "A"):
        if metrics[key] not in CVSS_WEIGHTS[key]:
            _fail("FIX: the cvss vector has an unknown C, I or A value.")
    table = CVSS_PR_UNCHANGED if metrics["S"] == "U" else CVSS_PR_CHANGED
    if metrics["PR"] not in table:
        _fail("FIX: the cvss vector has an unknown PR value.")
    confidentiality = CVSS_WEIGHTS["C"][metrics["C"]]
    integrity = CVSS_WEIGHTS["I"][metrics["I"]]
    availability = CVSS_WEIGHTS["A"][metrics["A"]]
    iss = 1.0 - (1.0 - confidentiality) * (1.0 - integrity) * (1.0 - availability)
    if metrics["S"] == "U":
        impact = 6.42 * iss
    else:
        impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15
    exploitability = 8.22 * CVSS_WEIGHTS["AV"][metrics["AV"]] * CVSS_WEIGHTS["AC"][metrics["AC"]]
    exploitability *= table[metrics["PR"]] * CVSS_WEIGHTS["UI"][metrics["UI"]]
    if impact <= 0:
        base = 0.0
    elif metrics["S"] == "U":
        base = _cvss_roundup(min(impact + exploitability, 10.0))
    else:
        base = _cvss_roundup(min(1.08 * (impact + exploitability), 10.0))
    score = str(Decimal(str(base)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    if base == 0.0:
        severity = "none"
    elif base < 4.0:
        severity = "low"
    elif base < 7.0:
        severity = "medium"
    elif base < 9.0:
        severity = "high"
    else:
        severity = "critical"
    return score, severity


def _solve_cve_cvss_matcher(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    score, severity = _cvss_score(_requirement(brief, "cvss"))
    _requirement(brief, "package")
    affected: list[str] = []
    patched: list[str] = []
    for record in brief.records:
        pkg = record["_id"]
        locked = _version(record.get("locked", ""))
        fixed = _version(record.get("fixed", ""))
        if _version_lt(locked, fixed):
            affected.append(pkg)
        else:
            patched.append(pkg)
    values = {
        "base_score": score,
        "severity": severity,
        "affected": sorted(affected),
        "patched": sorted(patched),
        "package_count": len(brief.records),
    }
    checks = {"semver_grounded": len(affected) + len(patched) == len(brief.records)}
    return values, checks


def _solve_firewall_shadow_check(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    _requirement(brief, "default_action")
    _requirement(brief, "table")
    parsed: list[tuple[str, str, tuple[int, int], str]] = []
    for record in brief.records:
        rule_id = record["_id"]
        action = record.get("action", "")
        if action not in ("allow", "deny"):
            _fail("FIX: every rule needs an allow or deny action.")
        network = _cidr(record.get("src", ""))
        port = record.get("port", "any")
        parsed.append((rule_id, action, network, port))
    shadowed: list[str] = []
    redundant: list[str] = []
    for index, (rule_id, action, network, port) in enumerate(parsed):
        for earlier_id, earlier_action, earlier_net, earlier_port in parsed[:index]:
            if not _cidr_covers(earlier_net, network):
                continue
            if earlier_port != "any" and earlier_port != port:
                continue
            shadowed.append(rule_id)
            if earlier_action == action:
                redundant.append(rule_id)
            break
    values = {
        "shadowed": sorted(shadowed),
        "redundant": sorted(redundant),
        "effective": len(parsed) - len(shadowed),
        "rule_count": len(parsed),
    }
    checks = {"proofs_exact": all(rule_id in {record["_id"] for record in brief.records} for rule_id in shadowed)}
    return values, checks


def _solve_firewall_ufw_rules(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    ssh_port = brief.whole("ssh_port")
    _requirement(brief, "default_in")
    allow: list[str] = []
    invalid: list[str] = []
    ssh_rule = ""
    for record in brief.records:
        rule_id = record["_id"]
        port_text = record.get("port", "")
        proto = record.get("proto", "tcp").strip().lower()
        try:
            port = _as_int(port_text, "port")
        except SkillError:
            invalid.append(rule_id)
            continue
        if port < 1 or port > 65535 or proto not in ("tcp", "udp"):
            invalid.append(rule_id)
            continue
        try:
            _cidr(record.get("src", ""))
        except SkillError:
            invalid.append(rule_id)
            continue
        rule = str(port) + "/" + proto + " from " + record["src"].strip()
        allow.append(rule)
        if port == ssh_port:
            ssh_rule = rule
    values = {
        "allow": sorted(allow),
        "invalid": sorted(invalid),
        "ssh_rule": ssh_rule,
        "ssh_preserved": bool(ssh_rule),
        "rule_count": len(brief.records),
    }
    checks = {"ports_valid": not invalid}
    return values, checks


def _solve_gdpr_retention_map(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    default_ttl = brief.whole("default_ttl_days")
    mode = _requirement(brief, "delete_mode").strip().lower()
    if mode not in ("hard", "anonymize"):
        _fail("FIX: delete_mode must be hard or anonymize.")
    pii_tables: list[str] = []
    cascades: dict[str, int] = {}
    for record in brief.records:
        table = record["_id"]
        pii = record.get("pii", "none").strip().lower()
        cascade = _as_int(record.get("cascade", "0"), "cascade")
        if cascade < 0:
            _fail("FIX: every cascade depth must be zero or more.")
        _as_int(record.get("ttl_days", "0"), "ttl_days")
        cascades[table] = cascade
        if pii != "none":
            pii_tables.append(table)
    order = sorted(pii_tables, key=lambda table: (-cascades[table], table))
    values = {
        "pii_tables": sorted(pii_tables),
        "delete_order": order,
        "hard_delete": order if mode == "hard" else [],
        "anonymize": order if mode == "anonymize" else [],
        "default_ttl_days": default_ttl,
        "delete_mode": mode,
    }
    checks = {
        "fk_order_ok": order == sorted(pii_tables, key=lambda table: -cascades[table]),
        "coverage_ok": all(table in cascades for table in pii_tables),
    }
    return values, checks


def _solve_gha_pin_sha_audit(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    sha_len = brief.whole("sha_len")
    _requirement(brief, "perm_default")
    unpinned: list[str] = []
    write_all: list[str] = []
    pr_target: list[str] = []
    for record in brief.records:
        repo = record["_id"]
        ref = record.get("ref", "")
        perms = record.get("perms", "")
        trigger = record.get("trigger", "push")
        if not ref:
            _fail("FIX: every action row needs a ref field.")
        pinned = len(ref) == sha_len and all(ch in "0123456789abcdef" for ch in ref)
        if not pinned:
            unpinned.append(repo + "@" + ref)
        if perms == "write-all":
            write_all.append(repo)
        if trigger == "pull_request_target":
            pr_target.append(repo)
    values = {
        "unpinned": sorted(unpinned),
        "write_all": sorted(write_all),
        "pr_target": sorted(pr_target),
        "workflow_count": len(brief.records),
    }
    checks = {
        "shas_verified": sum(
            1
            for record in brief.records
            if len(record.get("ref", "")) == sha_len and all(ch in "0123456789abcdef" for ch in record.get("ref", ""))
        )
        == len(brief.records) - len(unpinned)
    }
    return values, checks


def _solve_haproxy_acl_gen(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    rate_limit = brief.whole("rate_limit")
    stick_table = _requirement(brief, "stick_table")
    servers: set[str] = set()
    for entry in _requirement(brief, "servers").split(","):
        item = entry.strip()
        if not item:
            continue
        servers.add(item.split("@", 1)[0].strip())
    refs: list[str] = []
    for record in brief.records:
        backend = record.get("backend", "")
        if not backend:
            _fail("FIX: every route row needs a backend field.")
        refs.append(backend)
    missing = sorted({ref for ref in refs if ref not in servers})
    values = {
        "acl_count": len(brief.records),
        "backend_refs": sorted(set(refs)),
        "missing_backends": missing,
        "stick_table": stick_table,
        "rate_limit": rate_limit,
    }
    checks = {"refs_exist": not missing}
    return values, checks


def _solve_har_cookie_inventory(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    site = _requirement(brief, "site_domain").strip().lower()
    _requirement(brief, "sample")
    cookies: list[str] = []
    third_party: list[str] = []
    insecure: list[str] = []
    no_httponly: list[str] = []
    samesite_none: list[str] = []
    for record in brief.records:
        name = record["_id"]
        domain = record.get("domain", "").strip().lower().lstrip(".")
        if not domain:
            _fail("FIX: every cookie row needs a domain field.")
        cookies.append(name)
        first_party = domain == site or domain.endswith("." + site)
        if not first_party:
            third_party.append(name)
        if not _as_yes(record.get("secure", "no")):
            insecure.append(name)
        if not _as_yes(record.get("httponly", "no")):
            no_httponly.append(name)
        if record.get("samesite", "").strip().lower() == "none":
            samesite_none.append(name)
    values = {
        "cookies": sorted(cookies),
        "third_party": sorted(third_party),
        "insecure": sorted(insecure),
        "no_httponly": sorted(no_httponly),
        "samesite_none": sorted(samesite_none),
        "site_domain": site,
    }
    checks = {"flags_grounded": len(cookies) == len(set(cookies))}
    return values, checks


def _solve_helm_values_schema(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    draft = _requirement(brief, "schema_draft")
    additional = _as_yes(_requirement(brief, "additional_props"))
    keys: list[str] = []
    bounds: dict[str, list[int]] = {}
    enums: dict[str, list[str]] = {}
    required: list[str] = []
    for record in brief.records:
        key = record["_id"]
        kind = record.get("type", "")
        if kind not in ("string", "integer", "number", "boolean"):
            _fail("FIX: every field type must be string, integer, number or boolean.")
        keys.append(key)
        if "min" in record and "max" in record:
            low = _as_int(record["min"], "min")
            high = _as_int(record["max"], "max")
            if low > high:
                _fail("FIX: every field minimum must not exceed its maximum.")
            bounds[key] = [low, high]
        if "enum" in record:
            enums[key] = sorted(item.strip() for item in record["enum"].split(",") if item.strip())
        if "default" not in record:
            required.append(key)
    values = {
        "keys": sorted(keys),
        "typed": len(keys),
        "bounds": bounds,
        "enums": enums,
        "additional_props": additional,
        "required": sorted(required),
        "draft": draft,
    }
    checks = {"schema_valid": len(keys) == len(set(keys))}
    return values, checks


def _solve_http_sec_headers_audit(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    expect_hsts = _as_yes(_requirement(brief, "expect_hsts"))
    _requirement(brief, "profile")
    present: list[str] = []
    hsts_max_age = 0
    cors_wildcard = False
    for record in brief.records:
        header = record["_id"].strip().lower()
        value = record.get("value", "").strip()
        if not value:
            _fail("FIX: every header row needs a value field.")
        present.append(header)
        if header == "strict-transport-security":
            match = re.search(r"max-age=(\d+)", value)
            if match is not None:
                hsts_max_age = int(match.group(1))
        if header == "access-control-allow-origin" and value == "*":
            cors_wildcard = True
    missing = sorted(set(EXPECTED_HEADERS) - set(present))
    values = {
        "present": sorted(present),
        "missing": missing,
        "hsts_max_age": hsts_max_age,
        "cors_wildcard": cors_wildcard,
        "score": len(set(present) & set(EXPECTED_HEADERS)),
        "expect_hsts": expect_hsts,
    }
    checks = {"owasp_tie": len(missing) + len(set(present) & set(EXPECTED_HEADERS)) == len(EXPECTED_HEADERS)}
    return values, checks


def _solve_iam_least_priv_diff(brief: Brief) -> tuple[dict[str, Any], dict[str, bool]]:
    deny_guard = _as_yes(_requirement(brief, "deny_guard"))
    policy_name = _requirement(brief, "policy_name")
    star_actions: list[str] = []
    star_resources: list[str] = []
    admin: list[str] = []
    for record in brief.records:
        statement = record["_id"]
        action = record.get("action", "")
        resource = record.get("resource", "")
        if not action or not resource:
            _fail("FIX: every statement needs action and resource fields.")
        if "*" in action:
            star_actions.append(statement)
        if resource == "*":
            star_resources.append(statement)
        if action in ("*", "iam:*"):
            admin.append(statement)
    patches = sorted(set(star_actions) | set(star_resources))
    values = {
        "star_actions": sorted(star_actions),
        "star_resources": sorted(star_resources),
        "admin": sorted(admin),
        "patches": len(patches),
        "policy_name": policy_name,
        "deny_guard": deny_guard,
    }
    checks = {"zero_star": not star_actions}
    return values, checks


SOLVERS: dict[str, Any] = {
    "access-log-bot-cluster": _solve_access_log_bot_cluster,
    "ansible-inventory-gen": _solve_ansible_inventory_gen,
    "backup-retention-plan": _solve_backup_retention_plan,
    "branch-protection-json": _solve_branch_protection_json,
    "caddyfile-route-gen": _solve_caddyfile_route_gen,
    "cloudflare-headers-gen": _solve_cloudflare_headers_gen,
    "cloudtrail-risk-extract": _solve_cloudtrail_risk_extract,
    "compose-healthcheck-audit": _solve_compose_healthcheck_audit,
    "cron-overlap-audit": _solve_cron_overlap_audit,
    "csp-header-builder": _solve_csp_header_builder,
    "cve-cvss-matcher": _solve_cve_cvss_matcher,
    "firewall-shadow-check": _solve_firewall_shadow_check,
    "firewall-ufw-rules": _solve_firewall_ufw_rules,
    "gdpr-retention-map": _solve_gdpr_retention_map,
    "gha-pin-sha-audit": _solve_gha_pin_sha_audit,
    "haproxy-acl-gen": _solve_haproxy_acl_gen,
    "har-cookie-inventory": _solve_har_cookie_inventory,
    "helm-values-schema": _solve_helm_values_schema,
    "http-sec-headers-audit": _solve_http_sec_headers_audit,
    "iam-least-priv-diff": _solve_iam_least_priv_diff,
}

# --- SOLVERS END ---


RESULT_KEYS = frozenset({"task_id", "entity", "as_of_date", "row_ids", "values", "checks"})

FIX_EMPTY = "FIX: output is empty."
FIX_JSON = "FIX: output must be one JSON object."
FIX_SHAPE = "FIX: output must have exactly the task_id, entity, as_of_date, row_ids, values and checks keys."
FIX_TASK = "FIX: task_id must be one exact id from the cue table."
FIX_TASK_KEYS = "FIX: task_id does not match the input brief keys."
FIX_BRIEF = "FIX: the input brief could not be read."
FIX_ENTITY = "FIX: entity does not match the input header."
FIX_DATE = "FIX: as_of_date does not match the input header."
FIX_ROWS = "FIX: row_ids do not match the input record lines."
FIX_VALUES = "FIX: values do not match the input brief."
FIX_CHECKS = "FIX: checks do not tie to the input brief."
FIX_CASE = "FIX: case must be a JSON object."
FIX_EXPECTED = "FIX: result differs from the expected result."


def _loads_object(text: Any) -> dict[str, Any] | None:
    if not isinstance(text, str) or not text.strip():
        return None
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def _input_task_id(text: Any) -> str | None:
    """The one task whose private key set the brief carries."""
    if not isinstance(text, str) or not text.strip():
        return None
    try:
        brief = _parse_brief(text.splitlines())
    except SkillError:
        return None
    keys = _card_keys(brief)
    matches = [task for task in TASK_IDS if SIGNATURES[task] <= keys]
    return matches[0] if len(matches) == 1 else None


def check_runtime(case_input: Any, output: str) -> list[str]:
    data = _loads_object(output)
    if data is None:
        return [FIX_EMPTY if not isinstance(output, str) or not output.strip() else FIX_JSON]
    if set(data) != RESULT_KEYS:
        return [FIX_SHAPE]
    task_id = data.get("task_id")
    if not isinstance(task_id, str) or task_id not in TASK_IDS:
        return [FIX_TASK]
    brief = None
    if isinstance(case_input, str) and case_input.strip():
        try:
            brief = _parse_brief(case_input.splitlines())
        except SkillError:
            brief = None
    if brief is None:
        return [FIX_BRIEF]
    expected_task = _input_task_id(case_input)
    if expected_task is None or task_id != expected_task:
        return [FIX_TASK_KEYS]
    try:
        values, checks = SOLVERS[task_id](brief)
    except SkillError:
        return [FIX_BRIEF]
    issues: list[str] = []
    if data.get("entity") != brief.entity:
        issues.append(FIX_ENTITY)
    if data.get("as_of_date") != brief.as_of:
        issues.append(FIX_DATE)
    if data.get("row_ids") != [record["_id"] for record in brief.records]:
        issues.append(FIX_ROWS)
    if data.get("values") != values:
        issues.append(FIX_VALUES)
    if data.get("checks") != checks:
        issues.append(FIX_CHECKS)
    return issues


def _grade_task(task_id: str, case: dict[str, Any], output: str) -> list[str]:
    """One task's strict grade: the case must carry this task, and the result must match it exactly."""
    if not isinstance(case, dict):
        return [FIX_CASE]
    expected = case.get("expected")
    if not isinstance(expected, dict) or expected.get("task_id") != task_id:
        return [FIX_EXPECTED]
    if case.get("task_id") not in (None, task_id):
        return [FIX_EXPECTED]
    if _input_task_id(case.get("input", "")) != task_id:
        return [FIX_EXPECTED]
    data = _loads_object(output)
    if data is None or data != expected:
        return [FIX_EXPECTED]
    return []


def _grade_access_log_bot_cluster(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("access-log-bot-cluster", case, output)


def _grade_ansible_inventory_gen(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("ansible-inventory-gen", case, output)


def _grade_backup_retention_plan(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("backup-retention-plan", case, output)


def _grade_branch_protection_json(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("branch-protection-json", case, output)


def _grade_caddyfile_route_gen(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("caddyfile-route-gen", case, output)


def _grade_cloudflare_headers_gen(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("cloudflare-headers-gen", case, output)


def _grade_cloudtrail_risk_extract(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("cloudtrail-risk-extract", case, output)


def _grade_compose_healthcheck_audit(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("compose-healthcheck-audit", case, output)


def _grade_cron_overlap_audit(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("cron-overlap-audit", case, output)


def _grade_csp_header_builder(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("csp-header-builder", case, output)


def _grade_cve_cvss_matcher(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("cve-cvss-matcher", case, output)


def _grade_firewall_shadow_check(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("firewall-shadow-check", case, output)


def _grade_firewall_ufw_rules(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("firewall-ufw-rules", case, output)


def _grade_gdpr_retention_map(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("gdpr-retention-map", case, output)


def _grade_gha_pin_sha_audit(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("gha-pin-sha-audit", case, output)


def _grade_haproxy_acl_gen(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("haproxy-acl-gen", case, output)


def _grade_har_cookie_inventory(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("har-cookie-inventory", case, output)


def _grade_helm_values_schema(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("helm-values-schema", case, output)


def _grade_http_sec_headers_audit(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("http-sec-headers-audit", case, output)


def _grade_iam_least_priv_diff(case: dict[str, Any], output: str) -> list[str]:
    return _grade_task("iam-least-priv-diff", case, output)


GRADERS: dict[str, Any] = {
    "access-log-bot-cluster": _grade_access_log_bot_cluster,
    "ansible-inventory-gen": _grade_ansible_inventory_gen,
    "backup-retention-plan": _grade_backup_retention_plan,
    "branch-protection-json": _grade_branch_protection_json,
    "caddyfile-route-gen": _grade_caddyfile_route_gen,
    "cloudflare-headers-gen": _grade_cloudflare_headers_gen,
    "cloudtrail-risk-extract": _grade_cloudtrail_risk_extract,
    "compose-healthcheck-audit": _grade_compose_healthcheck_audit,
    "cron-overlap-audit": _grade_cron_overlap_audit,
    "csp-header-builder": _grade_csp_header_builder,
    "cve-cvss-matcher": _grade_cve_cvss_matcher,
    "firewall-shadow-check": _grade_firewall_shadow_check,
    "firewall-ufw-rules": _grade_firewall_ufw_rules,
    "gdpr-retention-map": _grade_gdpr_retention_map,
    "gha-pin-sha-audit": _grade_gha_pin_sha_audit,
    "haproxy-acl-gen": _grade_haproxy_acl_gen,
    "har-cookie-inventory": _grade_har_cookie_inventory,
    "helm-values-schema": _grade_helm_values_schema,
    "http-sec-headers-audit": _grade_http_sec_headers_audit,
    "iam-least-priv-diff": _grade_iam_least_priv_diff,
}


def check_grade(case: Any, output: str) -> list[str]:
    if not isinstance(case, dict):
        return [FIX_CASE]
    task_id = case.get("task_id")
    if task_id not in GRADERS:
        expected = case.get("expected")
        task_id = expected.get("task_id") if isinstance(expected, dict) else None
    if task_id not in GRADERS:
        task_id = _input_task_id(case.get("input", ""))
    grader = GRADERS.get(task_id)
    if grader is None:
        return [FIX_TASK]
    issues = check_runtime(case.get("input", ""), output)
    if issues:
        return issues
    return grader(case, output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"], help="Alias for the positional phase")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    phase = args.phase or args.mode
    if phase is None:
        print("FIX: phase must be runtime or grade.")
        return 1
    try:
        case = json.loads(Path(args.case).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print(FIX_CASE)
        return 1
    try:
        output = Path(args.output).read_text(encoding="utf-8")
    except OSError:
        print(FIX_EMPTY)
        return 1
    if phase == "runtime":
        issues = check_runtime(case.get("input", "") if isinstance(case, dict) else "", output)
    else:
        issues = check_grade(case, output)
    for issue in issues:
        print(issue)
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
