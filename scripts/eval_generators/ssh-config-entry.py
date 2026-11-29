#!/usr/bin/env python3
"""Deterministic 3-tier seeded generator for ssh-config-entry evals (dev + heldout)."""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EVALS_DIR = ROOT / "skills" / "ssh-config-entry" / "evals"

SKILL_EXAMPLE_ENTITIES = {
    "aliases": {"demo-api", "demo-jump", "demo-cache"},
    "hostnames": {"api.demo-core.example", "2001:db8:99::5", "198.51.100.77", "198.51.100.10"},
    "users": {"demoops", "jumpuser"},
    "keys": {"/opt/demo/keys/api_ed25519", "/Users/sam/SSH Keys/jump_ecdsa"},
    "people": {"Sam Patel", "Sam"},
}

DEV_POOL: dict[str, Any] = {
    "aliases": [
        "dev-web-01",
        "north-db",
        "ci-runner-west",
        "billing-api",
        "edge-proxy-a",
        "metrics-ingest",
        "worker-node-04",
        "vault-relay",
        "media-transcode",
        "stage-gateway",
        "queue-broker",
        "audit-sink",
    ],
    "domains": [
        "web01.pinecone-ops.test",
        "db.harborline.internal",
        "runner.cedarworks.test",
        "api.silveroak.internal",
        "edge.redwoodcloud.test",
        "metrics.clearwater.internal",
        "worker04.sunridge.test",
        "relay.ironbridge.internal",
        "media.cobaltgrid.test",
        "gw.lakepoint.internal",
        "broker.mapleleaf.test",
        "audit.ridgeway.internal",
    ],
    "ipv4s": [
        "10.14.2.11",
        "10.14.2.25",
        "10.18.9.40",
        "172.16.40.12",
        "172.16.44.88",
        "192.0.2.15",
        "192.0.2.61",
        "10.22.5.109",
    ],
    "ipv6s": [
        "2001:db8:10::1a",
        "2001:db8:12::42",
        "2001:db8:14::8c",
    ],
    "users": [
        "deploy",
        "pgadmin",
        "ci_agent",
        "api_svc",
        "netops",
        "telemetry",
        "jobrunner",
        "relay_bot",
        "encoder",
        "gw_admin",
        "mq_user",
        "auditor",
    ],
    "ports": [2222, 2201, 2233, 2022, 2280, 2299, 65535, 2210, 2255, 22, 2277, 2266],
    "keys": [
        "/home/alex/.ssh/pinecone_ed25519",
        "/etc/ssh/keys/harbor_db_ecdsa",
        "/opt/cedar/keys/runner_ed25519",
        "%d/.ssh/silveroak_api",
        "~netops/.ssh/redwood_edge",
        "~/keys/clearwater_metrics",
        "/opt/ops/Café Keys/ironbridge_relay",
        "$HOME/.ssh/sunridge_worker",
        "/var/lib/cobalt/keys/media_ed25519",
        "/Users/elena/Keys/lakepoint_gw",
        "/srv/maple/keys/broker_ed25519",
        "/etc/ssh/keys/ridgeway_audit",
    ],
    "people": ["Alex Rivera", "Elena Rostova", "Marcus Chen", "Renée Laurent"],
    "orgs": ["Pinecone Ops", "Harborline Data", "CedarWorks CI", "SilverOak Cloud"],
    "channels": ["#dev-infra", "#platform-dev", "#ci-runners"],
    "tickets": ["DEVOPS-101", "OPS-204", "INFRA-319", "PLAT-412"],
    "boundary_note": "Café Wi-Fi gateway — UTF-8 path",
    "distractor": {
        "alias": "retired-jump-99",
        "ip": "192.0.2.250",
        "user": "legacy_temp",
        "port": 2291,
        "key": "/etc/ssh/keys/deprecated_rsa",
    },
}

HELDOUT_POOL: dict[str, Any] = {
    "aliases": [
        "prod-checkout",
        "eu-ledger-db",
        "build-farm-east",
        "auth-signer",
        "cdn-origin-02",
        "search-indexer",
        "batch-fleet-09",
        "dns-primary",
        "stream-router",
        "canary-bastion",
        "cache-shard-03",
        "archive-store",
    ],
    "domains": [
        "checkout.kestrelpay.org",
        "ledger.fjordbank.net",
        "farm.sprucebuild.org",
        "signer.ambertrust.net",
        "origin02.granitecdn.org",
        "search.verveindex.net",
        "batch09.aspencompute.org",
        "ns1.basaltdns.net",
        "stream.prismnet.org",
        "bastion.tundralab.net",
        "shard03.quartzcache.org",
        "archive.stonewall.net",
    ],
    "ipv4s": [
        "10.81.3.17",
        "10.81.7.53",
        "10.95.11.64",
        "172.20.80.19",
        "172.24.91.33",
        "198.51.100.14",
        "198.51.100.89",
        "203.0.113.47",
    ],
    "ipv6s": [
        "2001:db8:a0::3f",
        "2001:db8:b2::7e",
        "2001:db8:c4::9d",
    ],
    "users": [
        "checkout_ops",
        "ledger_ro",
        "builder",
        "signer_svc",
        "origin_sync",
        "indexer",
        "batch_exec",
        "bind_admin",
        "stream_ctl",
        "tundra_jump",
        "redis_ops",
        "vault_arch",
    ],
    "ports": [2322, 2400, 2444, 2522, 2680, 2799, 1, 2810, 2955, 22, 3022, 3122],
    "keys": [
        "/home/priya/.ssh/kestrel_ed25519",
        "/etc/ssh/keys/fjord_ledger_key",
        "/opt/spruce/keys/farm_ed25519",
        "%d/.ssh/amber_signer",
        "~origin_sync/.ssh/granite_origin",
        "~/keys/verve_search",
        "/opt/sec/Zürich Keys/basalt_dns",
        "$HOME/.ssh/aspen_batch",
        "/var/lib/prism/keys/stream_ed25519",
        "/Users/owen/Keys/tundra_bastion",
        "/srv/quartz/keys/shard_ed25519",
        "/etc/ssh/keys/stonewall_archive",
    ],
    "people": ["Priya Nair", "Owen Brooks", "Tariq Al-Mansoor", "Jürgen Weber"],
    "orgs": ["KestrelPay Infra", "FjordBank Sys", "SpruceBuild Ops", "AmberTrust Sec"],
    "channels": ["#prod-sre", "#core-network", "#sec-ops"],
    "tickets": ["SRE-512", "NET-640", "SEC-788", "CORE-891"],
    "boundary_note": "Zürich PoP edge — UTF-8 path",
    "distractor": {
        "alias": "old-bastion-00",
        "ip": "203.0.113.249",
        "user": "stale_ops",
        "port": 2399,
        "key": "/etc/ssh/keys/archived_dsa",
    },
}


def format_stanza(
    host: str,
    hostname: str,
    user: str | None = None,
    port: int | None = None,
    identity_file: str | None = None,
) -> str:
    lines = [f"Host {host}", f"    HostName {hostname.lower()}"]
    if user is not None:
        lines.append(f"    User {user}")
    if port is not None:
        lines.append(f"    Port {port}")
    if identity_file is not None:
        formatted = f'"{identity_file}"' if any(ch.isspace() for ch in identity_file) else identity_file
        lines.append(f"    IdentityFile {formatted}")
    return "\n".join(lines)


def _wrap_val(rng: random.Random, val: str) -> str:
    style = rng.choice(["plain", "quoted", "backtick", "bold"])
    if style == "quoted":
        return f'"{val}"'
    if style == "backtick":
        return f"`{val}`"
    if style == "bold":
        return f"**{val}**"
    return val


def _make_stress_case(
    rng: random.Random,
    prefix: str,
    idx: int,
    pool: dict[str, Any],
    *,
    host: str,
    hostname: str,
    user: str | None,
    port: int | None,
    identity_file: str | None,
    use_bracketed_v6: bool = False,
) -> dict[str, Any]:
    alias_lbl = rng.choice(["Host alias", "SSH Alias", "Config Host name", "Alias"])
    hn_lbl = rng.choice(["HostName", "Target DNS", "Server Address", "Endpoint"])
    user_lbl = rng.choice(["User", "Login User", "SSH Username", "Account"])
    port_lbl = rng.choice(["Port", "SSH Port", "TCP Port"])
    id_lbl = rng.choice(["IdentityFile", "Private key path", "Key file", "Identity File"])

    hn_display = f"[{hostname.upper()}]" if use_bracketed_v6 else (hostname.upper() if rng.random() < 0.4 else hostname)
    entries: list[str] = [
        f"{alias_lbl}{rng.choice([': ', ' = ', ' -> ', ' :: '])}{_wrap_val(rng, host)}",
        f"{hn_lbl}{rng.choice([': ', ' = ', ' -> ', ' :: '])}{_wrap_val(rng, hn_display)}",
    ]
    if user is not None:
        entries.append(f"{user_lbl}{rng.choice([': ', ' = ', ' -> ', ' :: '])}{_wrap_val(rng, user)}")
    if port is not None:
        entries.append(f"{port_lbl}{rng.choice([': ', ' = ', ' -> ', ' :: '])}{port}")
    if identity_file is not None:
        id_str = f'"{identity_file}"' if any(ch.isspace() for ch in identity_file) else _wrap_val(rng, identity_file)
        entries.append(f"{id_lbl}{rng.choice([': ', ' = ', ' -> ', ' :: '])}{id_str}")

    rng.shuffle(entries)
    body = "\n".join(entries)

    wrapper_kind = rng.choice(["slack", "syslog", "email", "notes"])
    person = rng.choice(pool["people"])
    org = rng.choice(pool["orgs"])
    channel = rng.choice(pool["channels"])
    ticket = rng.choice(pool["tickets"])

    if wrapper_kind == "slack":
        inp = (
            f"[{channel} | {ticket}] {person} posted:\n"
            f"Please add this Host stanza to ssh config:\n{body}\n"
            f"(Ignore timestamp metadata.)"
        )
    elif wrapper_kind == "syslog":
        inp = (
            f"2026-11-28T14:22:09Z [INFO] {org} provisioner ticket={ticket}\n"
            f"--- BEGIN HOST DETAILS ---\n{body}\n--- END HOST DETAILS ---"
        )
    elif wrapper_kind == "email":
        inp = (
            f"From: {person} ({org})\n"
            f"Subject: SSH access entry [{ticket}]\n\n"
            f"Hi team,\nHere are the exact fields for the new SSH config stanza:\n{body}\n\nThanks,\n{person}"
        )
    else:
        inp = (
            f"Ops Runbook Note ({ticket} / {org})\n"
            f"Requested by: {person}\n"
            f"{body}\n"
            f"Note: omit any field not listed above."
        )

    return {
        "id": f"{prefix}-stress-{idx:02d}",
        "tier": "stress",
        "input": inp,
        "expected": format_stanza(host, hostname, user, port, identity_file),
    }


def generate_cases(split: str) -> list[dict[str, Any]]:
    if split == "dev":
        rng = random.Random(1001)
        pool = DEV_POOL
        prefix = "dev"
    elif split == "heldout":
        rng = random.Random(9001)
        pool = HELDOUT_POOL
        prefix = "heldout"
    else:
        raise ValueError(f"Unsupported split: {split!r}")

    aliases = pool["aliases"]
    domains = pool["domains"]
    ipv4s = pool["ipv4s"]
    ipv6s = pool["ipv6s"]
    users = pool["users"]
    ports = pool["ports"]
    keys = pool["keys"]
    dist = pool["distractor"]
    p0, p1, p2, p3 = pool["people"]
    o0, o1, o2, _o3 = pool["orgs"]
    t0, t1, _t2, _t3 = pool["tickets"]

    cases: list[dict[str, Any]] = []

    # Tier 1: 4 Realistic messy cases
    cases.append(
        {
            "id": f"{prefix}-realistic-01",
            "tier": "realistic",
            "input": (
                f"[{t0}] {o0} Onboarding Request\n"
                f"Hey team, please add this server when you have a minute:\n"
                f"  HOST ALIAS:   \"{aliases[0]}\"  \n"
                f"  host_name:    {domains[0].upper()} \n"
                f"  Login User =  {users[0]}\n"
                f"  SSH Port :    {ports[0]}\n"
                f"  key file:     '{keys[0]}'\n"
                f"Thanks! - {p0}"
            ),
            "expected": format_stanza(aliases[0], domains[0], users[0], ports[0], keys[0]),
        }
    )

    cases.append(
        {
            "id": f"{prefix}-realistic-02",
            "tier": "realistic",
            "input": (
                f"Slack DM from {p1}:\n"
                f"Can you turn this command into an SSH config entry with alias `{aliases[1]}`?\n"
                f"ssh -i {keys[1]} -p {ports[1]} {users[1]}@{ipv4s[0]}"
            ),
            "expected": format_stanza(aliases[1], ipv4s[0], users[1], ports[1], keys[1]),
        }
    )

    cases.append(
        {
            "id": f"{prefix}-realistic-03",
            "tier": "realistic",
            "input": (
                f"### {o1} Runbook Entry ({t1})\n"
                f"- **SSH Alias:** {aliases[2]}\n"
                f"- **HostName:** {domains[2]}\n"
                f"- **User:** {users[2]}\n"
                f"- **IdentityFile:** {keys[2]}\n"
                f"(Uses standard default port; do not write a Port line.)"
            ),
            "expected": format_stanza(aliases[2], domains[2], users[2], None, keys[2]),
        }
    )

    cases.append(
        {
            "id": f"{prefix}-realistic-04",
            "tier": "realistic",
            "input": (
                f"Email from {p2} ({o2}):\n"
                f"Please add a host entry before tonight's maintenance window.\n"
                f"Alias = {aliases[3]} | Address = {ipv4s[1]} | User = {users[3]} | Port = {ports[3]}\n"
                f"No identity file is required for this host."
            ),
            "expected": format_stanza(aliases[3], ipv4s[1], users[3], ports[3], None),
        }
    )

    # Tier 2: 4 Harsher-than-realistic adversarial cases
    cases.append(
        {
            "id": f"{prefix}-adversarial-05",
            "tier": "adversarial",
            "input": (
                f"Provisioning draft for {aliases[4]}:\n"
                f"Host alias: {aliases[4]}\n"
                f"HostName: {ipv4s[2]}\n"
                f"User: {users[4]}\n"
                f"Port: {ports[4]}\n"
                f"IdentityFile: {keys[3]}\n\n"
                f"Correction from {p0}: actually change HostName to {domains[4]}, "
                f"change Port to {ports[5]}, and change IdentityFile to {keys[4]}."
            ),
            "expected": format_stanza(aliases[4], domains[4], users[4], ports[5], keys[4]),
        }
    )

    cases.append(
        {
            "id": f"{prefix}-adversarial-06",
            "tier": "adversarial",
            "input": (
                f"Audit cleanup note: old server {dist['alias']} ({dist['ip']}, user {dist['user']}, "
                f"port {dist['port']}, key {dist['key']}) was retired last quarter and should be ignored.\n\n"
                f"Create the config stanza ONLY for the new target host below:\n"
                f"SSH Alias -> {aliases[5]}\n"
                f"HostName -> {domains[5]}\n"
                f"User -> {users[5]}\n"
                f"Port -> {ports[10]}\n"
                f"IdentityFile -> {keys[5]}"
            ),
            "expected": format_stanza(aliases[5], domains[5], users[5], ports[10], keys[5]),
        }
    )

    cases.append(
        {
            "id": f"{prefix}-adversarial-07",
            "tier": "adversarial",
            "input": (
                f"Handoff from {p3} ({pool['boundary_note']}):\n"
                f"Target SSH Alias: {aliases[6]}\n"
                f"IPv6 Endpoint: [{ipv6s[0].upper()}]\n"
                f"Account: {users[6]}\n"
                f"Boundary TCP Port: {ports[6]}\n"
                f'Private Key Path: "{keys[6]}"'
            ),
            "expected": format_stanza(aliases[6], ipv6s[0], users[6], ports[6], keys[6]),
        }
    )

    cases.append(
        {
            "id": f"{prefix}-adversarial-08",
            "tier": "adversarial",
            "input": (
                f"Minimal host stanza request:\n"
                f"Alias: {aliases[7]}\n"
                f"HostName: {ipv4s[3]}\n"
                f"User: none\n"
                f"Port: omitted\n"
                f"IdentityFile: none"
            ),
            "expected": format_stanza(aliases[7], ipv4s[3], None, None, None),
        }
    )

    # Tier 3: 4 Seeded randomized compositional stress cases
    cases.append(
        _make_stress_case(
            rng,
            prefix,
            9,
            pool,
            host=aliases[8],
            hostname=domains[8],
            user=users[8],
            port=ports[8],
            identity_file=keys[8],
        )
    )
    cases.append(
        _make_stress_case(
            rng,
            prefix,
            10,
            pool,
            host=aliases[9],
            hostname=ipv4s[4],
            user=None,
            port=ports[7],
            identity_file=keys[9],
        )
    )
    cases.append(
        _make_stress_case(
            rng,
            prefix,
            11,
            pool,
            host=aliases[10],
            hostname=domains[10],
            user=users[10],
            port=ports[9],  # explicit Port 22
            identity_file=None,
        )
    )
    cases.append(
        _make_stress_case(
            rng,
            prefix,
            12,
            pool,
            host=aliases[11],
            hostname=ipv6s[1],
            user=users[11],
            port=None,
            identity_file=keys[11],
            use_bracketed_v6=True,
        )
    )

    return cases


def write_splits() -> None:
    EVALS_DIR.mkdir(parents=True, exist_ok=True)
    for split in ("dev", "heldout"):
        rows = generate_cases(split)
        out_path = EVALS_DIR / f"{split}.jsonl"
        out_path.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
            encoding="utf-8",
        )
        print(f"Wrote {len(rows)} cases to {out_path}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate dev and heldout JSONL evals for ssh-config-entry.")
    ap.add_argument("--write", action="store_true", help="Write evals/dev.jsonl and evals/heldout.jsonl")
    args = ap.parse_args()
    if not args.write:
        ap.error("Pass --write to generate evals/dev.jsonl and evals/heldout.jsonl")
    write_splits()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
