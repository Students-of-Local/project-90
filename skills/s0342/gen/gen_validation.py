import argparse
import hashlib
import json
import sys
from typing import Dict, List, Any, Tuple


def derive_bytes(seed: str, n: int, extra: str = "") -> bytes:
    """Derive deterministic bytes from seed and index."""
    h = hashlib.sha256(f"{seed}-{n}-{extra}".encode())
    return h.digest()

def derive_int(seed: str, n: int, extra: str = "", max_val: int = 2**31) -> int:
    """Derive deterministic integer."""
    b = derive_bytes(seed, n, extra)
    return int.from_bytes(b[:4], 'big') % max_val

def derive_choice(seed: str, n: int, extra: str, choices: List[Any]) -> Any:
    """Derive deterministic choice from list."""
    return choices[derive_int(seed, n, extra, len(choices))]

def derive_bool(seed: str, n: int, extra: str, p: float = 0.5) -> bool:
    """Derive deterministic boolean."""
    return derive_int(seed, n, extra, 10000) < int(p * 10000)


# Host/device name generators
def gen_host(seed: str, n: int, variant: int) -> str:
    patterns = [
        lambda: f"edge-rtr-{derive_int(seed, n, f'host{variant}a', 99):02d}",
        lambda: f"core-sw-{derive_int(seed, n, f'host{variant}b', 99):02d}",
        lambda: f"fw-{derive_int(seed, n, f'host{variant}c', 99):02d}",
        lambda: f"vpn-gw-{derive_int(seed, n, f'host{variant}d', 99):02d}",
        lambda: f"dmz-host-{derive_int(seed, n, f'host{variant}e', 99):02d}",
        lambda: f"branch-{derive_int(seed, n, f'host{variant}f', 20):02d}-rtr",
        lambda: f"dc-{derive_int(seed, n, f'host{variant}g', 10):01d}-leaf-{derive_int(seed, n, f'host{variant}h', 99):02d}",
        lambda: f"sec-{derive_int(seed, n, f'host{variant}i', 99):02d}",
    ]
    return derive_choice(seed, n, f'host{variant}', patterns)()


# Software packages by category
SOFTWARE_PACKAGES = {
    "network": [
        ("Cisco AnyConnect VPN Client", ["4.10.04065", "4.9.04053", "4.8.02045"]),
        ("FortiClient VPN", ["7.0.1", "7.0.0", "6.4.3"]),
        ("Palo Alto GlobalProtect", ["5.2.10", "5.1.8", "5.0.7"]),
        ("OpenVPN Connect", ["3.3.6", "3.3.5", "3.3.2"]),
        ("WireGuard Client", ["0.5.3", "0.5.2", "0.4.11"]),
        ("RouterOS WinBox", ["3.27", "3.26", "3.25"]),
        ("Network Configuration Manager", ["12.5", "12.4", "12.3"]),
        ("SolarWinds Network Performance Monitor", ["2023.4", "2023.3", "2023.2"]),
    ],
    "security": [
        ("CrowdStrike Falcon Sensor", ["6.45", "6.44", "6.43"]),
        ("SentinelOne Endpoint Protection", ["23.4.2", "23.3.1", "23.2.0"]),
        ("Microsoft Defender for Endpoint", ["10.8240", "10.8230", "10.8220"]),
        ("Cortex XDR Agent", ["7.5.2", "7.5.1", "7.4.3"]),
        ("Trend Micro Apex One", ["2023.1", "2022.2", "2022.1"]),
        ("Sophos Intercept X", ["2023.2", "2023.1", "2022.3"]),
        ("Carbon Black Cloud Sensor", ["3.12", "3.11", "3.10"]),
        ("Malwarebytes Endpoint Protection", ["4.5.2", "4.5.1", "4.4.3"]),
    ],
    "firewall": [
        ("Palo Alto PAN-OS", ["11.0.3", "10.2.5", "10.1.12"]),
        ("FortiOS", ["7.2.4", "7.0.11", "6.4.12"]),
        ("Cisco ASA/FTD", ["9.18.1", "9.17.2", "9.16.3"]),
        ("Check Point Gaia", ["R81.20", "R81.10", "R80.40"]),
        ("pfSense Plus", ["23.05", "23.01", "22.05"]),
        ("OPNsense", ["23.7", "23.1", "22.7"]),
        ("Juniper SRX JunOS", ["22.4R1", "22.3R1", "22.2R1"]),
        ("Sophos XG Firewall", ["19.5", "19.0", "18.5"]),
    ],
}

# Status cues mapping
STATUS_CUES = {
    "installed": ["installed", "completed"],
    "failed": ["failed", "error"],
    "pending": ["pending", "queued"],
}

CATEGORY_CUES = {
    "network": ["network", "router", "vpn client"],
    "security": ["antivirus", "endpoint", "security"],
    "firewall": ["firewall"],
}


def gen_installs(seed: str, n: int, variant: int) -> Tuple[List[Dict], int]:
    """Generate installs list and blocking issues count."""
    # Determine number of installs (1-3)
    num_installs = derive_int(seed, n, f'installs_count{variant}', 3) + 1
    
    # Pick categories - ensure variety across cases
    all_categories = ["network", "security", "firewall"]
    # For this variant, pick a primary category but allow mixing
    primary_cat = derive_choice(seed, n, f'primary_cat{variant}', all_categories)
    
    installs = []
    blocking_issues = 0
    
    for i in range(num_installs):
        # 70% chance primary category, 30% other
        if derive_bool(seed, n, f'cat_choice{variant}_{i}', 0.7):
            cat = primary_cat
        else:
            cat = derive_choice(seed, n, f'cat_other{variant}_{i}', 
                              [c for c in all_categories if c != primary_cat])
        
        # Pick software and version
        pkg_name, versions = derive_choice(seed, n, f'pkg{variant}_{i}', SOFTWARE_PACKAGES[cat])
        version = derive_choice(seed, n, f'ver{variant}_{i}', versions)
        
        # Pick status - weight towards installed/pending, some failed
        status_choices = ["installed", "pending", "failed"]
        status_weights = [0.55, 0.30, 0.15]
        r = derive_int(seed, n, f'status{variant}_{i}', 100)
        if r < 55:
            status = "installed"
        elif r < 85:
            status = "pending"
        else:
            status = "failed"
            blocking_issues += 1
        
        # Add extra blocking issues occasionally
        if derive_bool(seed, n, f'extra_block{variant}_{i}', 0.15):
            blocking_issues += derive_int(seed, n, f'extra_block_cnt{variant}_{i}', 2) + 1
        
        installs.append({
            "software": pkg_name,
            "category": cat,
            "version": version,
            "status": status
        })
    
    return installs, blocking_issues


# Document templates - each produces a realistic work artifact
def render_template_1(seed: str, n: int, host: str, installs: List[Dict], blocking: int) -> str:
    """Change Management Ticket (ITSM format)"""
    ticket_id = f"CHG-{derive_int(seed, n, 'tid1', 1000000):07d}"
    lines = [
        f"CHANGE MANAGEMENT TICKET: {ticket_id}",
        f"==============================",
        f"",
        f"Requestor: Network Operations Team",
        f"Assigned To: {derive_choice(seed, n, 'tech1', ['J. Martinez', 'K. Chen', 'R. Patel', 'A. Kim', 'M. Johnson'])}  (NetOps Tier 2)",
        f"Priority: {derive_choice(seed, n, 'pri1', ['Standard', 'High', 'Urgent'])}",
        f"Target Device: {host}",
        f"Maintenance Window: {derive_choice(seed, n, 'mw1', ['2024-01-15 02:00-04:00 UTC', '2024-01-20 03:00-05:00 UTC', '2024-01-25 01:00-03:00 UTC'])}",
        f"",
        f"SOFTWARE INSTALLATION REQUESTS:",
        f"------------------------------",
    ]
    for idx, inst in enumerate(installs, 1):
        cue = derive_choice(seed, n, f'cue1_{idx}', CATEGORY_CUES[inst['category']])
        status_cue = derive_choice(seed, n, f'scue1_{idx}', STATUS_CUES[inst['status']])
        lines.append(f"  {idx}. Package: {inst['software']}")
        lines.append(f"     Category: {cue} ({inst['category']})")
        lines.append(f"     Version: {inst['version']}")
        lines.append(f"     Target Status: {status_cue}")
        lines.append(f""
    )
    lines.append(f"BLOCKING ISSUES IDENTIFIED: {blocking}")
    if blocking > 0:
        for b in range(blocking):
            lines.append(f"  - {derive_choice(seed, n, f'block1_{b}', [
        'Insufficient disk space on target',
        'Conflicting software version detected',
        'Pending reboot required',
        'License key validation failed',
        'Network connectivity to repo unavailable',
        'Incompatible OS patch level',
    ])}")
    lines.append(f""
    )
    lines.append(f"Approval: {derive_choice(seed, n, 'appr1', ['Approved - CAB-2024-0142', 'Pending CAB Review', 'Emergency Approval - Mgr Override'])}")
    return "\n".join(lines)


def render_template_2(seed: str, n: int, host: str, installs: List[Dict], blocking: int) -> str:
    """Field Technician Work Order (paper-style)"""
    wo_num = f"WO-{derive_int(seed, n, 'wo2', 100000):06d}"
    tech = derive_choice(seed, n, 'tech2', ['Tech: S. Williams', 'Tech: D. Nguyen', 'Tech: L. Garcia', 'Tech: P. Okafor', 'Tech: H. Schmidt'])
    lines = [
        f"========================================",
        f"  NETWORK SOFTWARE INSTALL WORK ORDER  ",
        f"========================================",
        f"Work Order #: {wo_num}",
        f"Date: {derive_choice(seed, n, 'date2', ['2024-01-10', '2024-01-12', '2024-01-18', '2024-01-22'])}",
        f"{tech}",
        f"Site/Device: {host}",
        f"",
        f"INSTALL CHECKLIST:",
        f"----------------",
    ]
    for idx, inst in enumerate(installs, 1):
        cue = derive_choice(seed, n, f'cue2_{idx}', CATEGORY_CUES[inst['category']])
        status_cue = derive_choice(seed, n, f'scue2_{idx}', STATUS_CUES[inst['status']])
        checkbox = "[X]" if inst['status'] == "installed" else ("[!]" if inst['status'] == "failed" else "[ ]")
        lines.append(f"{checkbox} Item {idx}: {inst['software']} v{inst['version']}")
        lines.append(f"      Type: {cue} software")
        lines.append(f"      Status: {status_cue}")
        lines.append(f"")
    lines.append(f"BLOCKERS: {blocking} issue(s) noted")
    if blocking > 0:
        for b in range(blocking):
            lines.append(f"  * {derive_choice(seed, n, f'block2_{b}', [
        'Disk space < 2GB free',
        'Existing v4.8 conflicts with v5.x',
        'Host reboot pending from prior patch',
        'License server unreachable',
        'Management interface locked',
        'Kernel module version mismatch',
    ])}")
    lines.append(f""
    )
    lines.append(f"Sign-off: _________________  Time: ______")
    return "\n".join(lines)


def render_template_3(seed: str, n: int, host: str, installs: List[Dict], blocking: int) -> str:
    """Automated Deployment Log (JSON-lines style output)"""
    run_id = f"deploy-{derive_int(seed, n, 'run3', 100000):06d}"
    lines = [
        f"=== DEPLOYMENT LOG: {run_id} ===",
        f"timestamp,host,package,category,version,status,details",
    ]
    base_time = derive_int(seed, n, 'time3', 86400)
    for idx, inst in enumerate(installs):
        ts = base_time + idx * derive_int(seed, n, f'dt3_{idx}', 120) + 30
        hh = ts // 3600
        mm = (ts % 3600) // 60
        ss = ts % 60
        timestamp = f"2024-01-15T{hh:02d}:{mm:02d}:{ss:02d}Z"
        cue = derive_choice(seed, n, f'cue3_{idx}', CATEGORY_CUES[inst['category']])
        status_cue = derive_choice(seed, n, f'scue3_{idx}', STATUS_CUES[inst['status']])
        detail = derive_choice(seed, n, f'det3_{idx}', [
            'success',
            'completed without errors',
            'install ok',
            'failed: exit code 1',
            'error: dependency missing',
            'error: checksum mismatch',
            'queued for next window',
            'pending approval',
        ])
        lines.append(f"{timestamp},{host},{inst['software']},{cue},{inst['version']},{status_cue},{detail}")
    lines.append(f""
    )
    lines.append(f"SUMMARY: {len(installs)} packages processed, {blocking} blocking issue(s)")
    return "\n".join(lines)


def render_template_4(seed: str, n: int, host: str, installs: List[Dict], blocking: int) -> str:
    """Software Rollout Checklist (markdown-style)"""
    checklist_id = f"RL-{derive_int(seed, n, 'cl4', 10000):05d}"
    lines = [
        f"# Rollout Checklist: {checklist_id}",
        f"",
        f"**Target:** `{host}`" ,
        f"**Initiated by:** {derive_choice(seed, n, 'init4', ['Security Team', 'Network Engineering', 'IT Operations', 'Vendor Managed Services'])}",
        f"**Date:** {derive_choice(seed, n, 'date4', ['2024-01-08', '2024-01-11', '2024-01-16', '2024-01-19'])}",
        f"",
        f"## Installation Items",
        f"",
        f"| # | Software | Category | Version | Status | Notes |",
        f"|---|----------|----------|---------|--------|-------|",
    ]
    for idx, inst in enumerate(installs, 1):
        cue = derive_choice(seed, n, f'cue4_{idx}', CATEGORY_CUES[inst['category']])
        status_cue = derive_choice(seed, n, f'scue4_{idx}', STATUS_CUES[inst['status']])
        note = derive_choice(seed, n, f'note4_{idx}', [
            'Standard deployment',
            'Requires reboot',
            'Manual config needed',
            'License applied',
            'Rollback plan ready',
            'Pending vendor cert',
            '',
        ])
        lines.append(f"| {idx} | {inst['software']} | {cue} | {inst['version']} | {status_cue} | {note} |")
    lines.append(f""
    )
    lines.append(f"## Blocking Issues: {blocking}")
    if blocking > 0:
        for b in range(blocking):
            lines.append(f"- {derive_choice(seed, n, f'block4_{b}', [
        'Storage threshold exceeded',
        'Version conflict with existing agent',
        'Reboot required before proceeding',
        'License activation failed',
        'Repository sync incomplete',
        'Kernel headers missing',
    ])}")
    lines.append(f""
    )
    lines.append(f"---")
    lines.append(f"Reviewed: {derive_choice(seed, n, 'rev4', ['Yes', 'No', 'Partial'])}")
    return "\n".join(lines)


def render_template_5(seed: str, n: int, host: str, installs: List[Dict], blocking: int) -> str:
    """Vendor Deployment Schedule (tabular export)"""
    sched_id = f"SCHED-{derive_int(seed, n, 'sch5', 10000):05d}"
    lines = [
        f"Vendor Deployment Schedule: {sched_id}",
        f"=====================================",
        f"",
        f"Customer Site: {host}",
        f"Vendor: {derive_choice(seed, n, 'vend5', ['Cisco Systems', 'Fortinet', 'Palo Alto Networks', 'Check Point', 'Juniper Networks'])}",
        f"Engineer: {derive_choice(seed, n, 'eng5', ['A. Rodriguez', 'S. Park', 'M. Dubois', 'K. Yamamoto', 'R. Singh'])}",
        f"Scheduled: {derive_choice(seed, n, 'sched5', ['Week of 2024-01-15', 'Week of 2024-01-22', 'Week of 2024-01-29'])}",
        f"",
        f"DEPLOYMENT PLAN:",
        f"----------------",
    ]
    for idx, inst in enumerate(installs, 1):
        cue = derive_choice(seed, n, f'cue5_{idx}', CATEGORY_CUES[inst['category']])
        status_cue = derive_choice(seed, n, f'scue5_{idx}', STATUS_CUES[inst['status']])
        lines.append(f"  Phase {idx}: {inst['software']}")
        lines.append(f"    Software Type: {cue}")
        lines.append(f"    Target Version: {inst['version']}")
        lines.append(f"    Expected Outcome: {status_cue}")
        lines.append(f"    Duration Est: {derive_int(seed, n, f'dur5_{idx}', 90) + 30} min")
        lines.append(f"")
    lines.append(f"RISK ASSESSMENT:")
    lines.append(f"  Blocking Issues Count: {blocking}")
    if blocking > 0:
        for b in range(blocking):
            lines.append(f"  [!] {derive_choice(seed, n, f'block5_{b}', [
        'Incompatible firmware baseline',
        'HA pair sync required first',
        'Custom cert chain not imported',
        'Management VLAN access restricted',
        'Change freeze period active',
        'Prior hotfix rollback incomplete',
    ])}")
    lines.append(f""
    )
    lines.append(f"Sign-off Required: {derive_choice(seed, n, 'sign5', ['Customer + Vendor', 'Customer Only', 'Vendor Only', 'Auto-Approved'])}")
    return "\n".join(lines)


def render_template_6(seed: str, n: int, host: str, installs: List[Dict], blocking: int) -> str:
    """Network Maintenance Window Plan"""
    mw_id = f"MW-{derive_int(seed, n, 'mw6', 1000):04d}"
    lines = [
        f"MAINTENANCE WINDOW PLAN: {mw_id}",
        f"===============================",
        f"",
        f"Window: {derive_choice(seed, n, 'win6', ['Sat 2024-01-20 22:00 - Sun 2024-01-21 04:00', 'Sun 2024-01-21 01:00-05:00', 'Sat 2024-01-27 23:00 - Sun 2024-01-28 03:00'])}",
        f"Affected Device: {host}",
        f"Change Type: Software Installation / Upgrade",
        f"Impact: {derive_choice(seed, n, 'imp6', ['Low - Management plane only', 'Medium - Brief data plane pause', 'High - Full reboot required'])}",
        f"",
        f"INSTALL SEQUENCE:",
        f"-----------------",
    ]
    for idx, inst in enumerate(installs, 1):
        cue = derive_choice(seed, n, f'cue6_{idx}', CATEGORY_CUES[inst['category']])
        status_cue = derive_choice(seed, n, f'scue6_{idx}', STATUS_CUES[inst['status']])
        step = derive_choice(seed, n, f'step6_{idx}', ['Pre-check', 'Backup config', 'Stage package', 'Install', 'Verify', 'Post-check'])
        lines.append(f"  Step {idx} [{step}]: {inst['software']} v{inst['version']}")
        lines.append(f"    Component: {cue} software")
        lines.append(f"    Target State: {status_cue}")
        lines.append(f"")
    lines.append(f"CONTINGENCY:")
    lines.append(f"  Blocking Issues: {blocking}")
    if blocking > 0:
        for b in range(blocking):
            lines.append(f"  - {derive_choice(seed, n, f'block6_{b}', [
        'Config backup verification failed',
        'Staging directory permissions error',
        'Peer device not in standby',
        'License grace period expired',
        'NTP sync offset > 1s',
        'Insufficient flash for rollback',
    ])}")
    lines.append(f""
    )
    lines.append(f"Rollback Plan: {derive_choice(seed, n, 'rb6', ['Full revert to pre-window snapshot', 'Selective package removal', 'Config restore from archive', 'Vendor TAC escalation'])}")
    return "\n".join(lines)


def render_template_7(seed: str, n: int, host: str, installs: List[Dict], blocking: int) -> str:
    """Security Patch Deployment Email"""
    ticket = f"SEC-{derive_int(seed, n, 'sec7', 100000):06d}"
    lines = [
        f"From: security-ops@company.internal",
        f"To: netops-team@company.internal",
        f"Subject: [ACTION REQUIRED] Security Software Deployment - {ticket} - {host}",
        f"Date: {derive_choice(seed, n, 'date7', ['Mon, 8 Jan 2024 09:15:00', 'Wed, 10 Jan 2024 14:30:00', 'Fri, 12 Jan 2024 11:00:00'])}",
        f"",
        f"Team,",
        f"",
        f"Please deploy the following security packages to {host} during the next maintenance window.",
        f"",
        f"DEPLOYMENT LIST:",
        f"----------------",
    ]
    for idx, inst in enumerate(installs, 1):
        cue = derive_choice(seed, n, f'cue7_{idx}', CATEGORY_CUES[inst['category']])
        status_cue = derive_choice(seed, n, f'scue7_{idx}', STATUS_CUES[inst['status']])
        lines.append(f"  {idx}. {inst['software']}")
        lines.append(f"     Classification: {cue} protection")
        lines.append(f"     Version: {inst['version']}")
        lines.append(f"     Required State: {status_cue}")
        lines.append(f"")
    lines.append(f"BLOCKING CONCERNS: {blocking} identified")
    if blocking > 0:
        for b in range(blocking):
            lines.append(f"  * {derive_choice(seed, n, f'block7_{b}', [
        'Existing endpoint agent version mismatch',
        'Kernel module signing key expired',
        'TPM firmware below minimum',
        'Secure Boot configuration conflict',
        'Policy server certificate renewal needed',
        'Exclusion list requires update',
    ])}")
    lines.append(f""
    )
    lines.append(f"Compliance Deadline: {derive_choice(seed, n, 'dl7', ['2024-01-31', '2024-02-15', '2024-02-28'])}")
    lines.append(f""
    )
    lines.append(f"-- ")
    lines.append(f"Security Operations Center")
    return "\n".join(lines)


def render_template_8(seed: str, n: int, host: str, installs: List[Dict], blocking: int) -> str:
    """Firewall Rule Installation Request"""
    req_id = f"FR-{derive_int(seed, n, 'fr8', 100000):06d}"
    lines = [
        f"FIREWALL RULE SET INSTALLATION REQUEST",
        f"======================================",
        f"",
        f"Request ID: {req_id}",
        f"Firewall: {host}",
        f"Requestor: {derive_choice(seed, n, 'req8', ['Network Security Team', 'Cloud Operations', 'Application Owner: Finance', 'Application Owner: HR', 'Audit Remediation'])}",
        f"Urgency: {derive_choice(seed, n, 'urg8', ['Routine', 'Expedited', 'Emergency'])}",
        f"",
        f"SOFTWARE COMPONENTS TO INSTALL:",
        f"-------------------------------",
    ]
    for idx, inst in enumerate(installs, 1):
        cue = derive_choice(seed, n, f'cue8_{idx}', CATEGORY_CUES[inst['category']])
        status_cue = derive_choice(seed, n, f'scue8_{idx}', STATUS_CUES[inst['status']])
        lines.append(f"  Component {idx}: {inst['software']} ({inst['version']})")
        lines.append(f"    Module Type: {cue}")
        lines.append(f"    Deployment Status: {status_cue}")
        lines.append(f"    Rule Set: {derive_choice(seed, n, f'rs8_{idx}', ['BASE-POLICY', 'DMZ-INGRESS', 'MGMT-ACCESS', 'VPN-TERMINATION', 'APP-SEGMENTATION', 'THREAT-PREVENTION'])}")
        lines.append(f"")
    lines.append(f"PRE-FLIGHT CHECKS:")
    lines.append(f"  Blocking Issues: {blocking}")
    if blocking > 0:
        for b in range(blocking):
            lines.append(f"  [!] {derive_choice(seed, n, f'block8_{b}', [
        'HA peer version mismatch',
        'Management plane CPU > 80%',
        'Session table near capacity',
        'Certificate chain validation error',
        'Disk usage /var/log > 85%',
        'Pending commit from prior change',
    ])}")
    lines.append(f""
    )
    lines.append(f"Approval: {derive_choice(seed, n, 'appr8', ['CISO Approved', 'SecOps Lead Approved', 'Emergency - Post-Impl Review'])}")
    return "\n".join(lines)


def render_template_9(seed: str, n: int, host: str, installs: List[Dict], blocking: int) -> str:
    """VPN Client Upgrade Tracker (spreadsheet-style)"""
    tracker = f"VPN-UPG-{derive_int(seed, n, 'vpn9', 10000):05d}"
    lines = [
        f"VPN Client Upgrade Tracker: {tracker}",
        f"===================================",
        f"",
        f"Gateway: {host}",
        f"Region: {derive_choice(seed, n, 'reg9', ['AMER', 'EMEA', 'APAC', 'GLOBAL'])}",
        f"Coordinator: {derive_choice(seed, n, 'coord9', ['T. Anderson', 'V. Morales', 'J. Kowalski', 'S. Patel', 'M. Larsson'])}",
        f"",
        f"HOST	SOFTWARE		CATEGORY	VERSION	STATUS	NOTES",
        f"----	--------		--------	-------	------	-----",
    ]
    for idx, inst in enumerate(installs):
        cue = derive_choice(seed, n, f'cue9_{idx}', CATEGORY_CUES[inst['category']])
        status_cue = derive_choice(seed, n, f'scue9_{idx}', STATUS_CUES[inst['status']])
        note = derive_choice(seed, n, f'note9_{idx}', [
            'auto-deploy',
            'manual push',
            'user-initiated',
            'staged',
            'rollback',
            '',
        ])
        lines.append(f"{host}	{inst['software']}	{cue}	{inst['version']}	{status_cue}	{note}")
    lines.append(f""
    )
    lines.append(f"SUMMARY: {len(installs)} client packages, {blocking} blocking issue(s)")
    if blocking > 0:
        for b in range(blocking):
            lines.append(f"  BLOCKER: {derive_choice(seed, n, f'block9_{b}', [
        'Legacy OS client unsupported',
        'SAML IdP cert rotation pending',
        'Split-tunnel config conflict',
        'Device trust score below threshold',
        'MDM enrollment required first',
        'Bandwidth policy limit reached',
    ])}")
    lines.append(f""
    )
    lines.append(f"Next Sync: {derive_choice(seed, n, 'sync9', ['2024-01-15 06:00 UTC', '2024-01-22 06:00 UTC', '2024-01-29 06:00 UTC'])}")
    return "\n".join(lines)


def render_template_10(seed: str, n: int, host: str, installs: List[Dict], blocking: int) -> str:
    """Endpoint Protection Rollout Status Report"""
    report = f"EPR-{derive_int(seed, n, 'epr10', 10000):05d}"
    lines = [
        f"ENDPOINT PROTECTION ROLLOUT - STATUS REPORT",
        f"============================================",
        f"",
        f"Report ID: {report}",
        f"Target Host: {host}",
        f"Generated: {derive_choice(seed, n, 'gen10', ['2024-01-10 08:00', '2024-01-12 08:00', '2024-01-17 08:00', '2024-01-19 08:00'])}",
        f"Rollout Wave: {derive_choice(seed, n, 'wave10', ['Wave 3', 'Wave 4', 'Wave 5', 'Pilot Group'])}",
        f"",
        f"DEPLOYMENT DETAILS:",
        f"-------------------",
    ]
    for idx, inst in enumerate(installs, 1):
        cue = derive_choice(seed, n, f'cue10_{idx}', CATEGORY_CUES[inst['category']])
        status_cue = derive_choice(seed, n, f'scue10_{idx}', STATUS_CUES[inst['status']])
        lines.append(f"  Package {idx}: {inst['software']}")
        lines.append(f"    Protection Type: {cue}")
        lines.append(f"    Version: {inst['version']}")
        lines.append(f"    Deployment Status: {status_cue}")
        lines.append(f"    Install Path: {derive_choice(seed, n, f'path10_{idx}', ['/opt/', '/usr/local/', '/Applications/', 'C:\\Program Files\\', '/var/lib/'])}")
        lines.append(f"")
    lines.append(f"ISSUES & BLOCKERS:")
    lines.append(f"  Total Blocking Issues: {blocking}")
    if blocking > 0:
        for b in range(blocking):
            lines.append(f"  {b+1}. {derive_choice(seed, n, f'block10_{b}', [
        'Real-time protection service failed to start',
        'Kernel extension not approved in System Preferences',
        'Conflicting AV detected: legacy McAfee agent',
        'Network quarantine policy preventing phone-home',
        'Insufficient permissions for kernel module load',
        'Feature license count exceeded',
    ])}")
    lines.append(f""
    )
    lines.append(f"OVERALL STATUS: {derive_choice(seed, n, 'overall10', ['COMPLETED', 'IN PROGRESS', 'BLOCKED', 'PARTIAL - RETRY SCHEDULED'])}")
    lines.append(f"Next Action: {derive_choice(seed, n, 'next10', ['Monitor for 24h', 'Schedule retry', 'Escalate to vendor', 'Manual remediation required', 'No action needed'])}")
    return "\n".join(lines)


TEMPLATES = [
    render_template_1,
    render_template_2,
    render_template_3,
    render_template_4,
    render_template_5,
    render_template_6,
    render_template_7,
    render_template_8,
    render_template_9,
    render_template_10,
]

def normalize_input(text: str) -> str:
    """Normalize for uniqueness check: lowercase, fold whitespace, digits->0."""
    import re
    text = text.lower()
    text = re.sub(r'\d+', '0', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def generate_case(seed: str, sample_no: int, case_idx: int, per_task: int) -> Dict[str, Any]:
    """Generate a single validation case."""
    # Use a unique n for each case
    n = case_idx
    
    # Pick template (cycle through for variety)
    template_idx = case_idx % len(TEMPLATES)
    
    # Generate host
    host = gen_host(seed, n, template_idx)
    
    # Generate installs and blocking issues
    installs, blocking = gen_installs(seed, n, template_idx)
    
    # Render input document
    input_text = TEMPLATES[template_idx](seed, n, host, installs, blocking)
    
    # Build facts
    facts = {
        "host": host,
        "installs": installs,
        "blocking_issues": blocking
    }
    
    # Generate unique ID
    id_suffix = f"t{sample_no}-{case_idx:02d}"
    case_id = f"v-{id_suffix}"
    
    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": input_text,
        "facts": facts
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    
    seed = args.seed
    per_task = args.per_task
    
    # Family has only sample_no 342
    sample_no = 342
    
    # Generate cases
    cases = []
    seen_normalized = set()
    
    for i in range(per_task):
        # Try generating with different template indices if collision
        for attempt in range(20):
            case = generate_case(seed, sample_no, i * 20 + attempt, per_task)
            norm = normalize_input(case["input"])
            if norm not in seen_normalized:
                seen_normalized.add(norm)
                cases.append(case)
                break
        else:
            # Fallback: just use it
            case = generate_case(seed, sample_no, i, per_task)
            cases.append(case)
    
    # Output JSONL
    for case in cases:
        print(json.dumps(case, ensure_ascii=False))

if __name__ == "__main__":
    main()
