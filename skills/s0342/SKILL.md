---
name: s0342
description: Turn an install ticket, vendor install guide and host inventory for network, security or firewall software into a JSON install runbook (package type, pre-install check, ordered install steps per host, firewall rules).
---

# Install Network / Security / Firewall Software (Project 90, <= 3B Tier)

The input is a work packet: an install ticket (product, version, category), a vendor install
guide excerpt (supported platforms, minimum disk and RAM, restart rule, port table) and a host
inventory export. You write the install runbook. Output ONE JSON object. No ``` fences, no prose.

## Output Format

{"software": "<product name>", "version": "<version>",
 "firewall_rules": [{"port": 443, "protocol": "tcp", "rule": "allow_inbound"}],
 "hosts": [{"host": "<name>", "package_type": "deb", "preflight": "ready", "steps": ["..."]}],
 "hosts_ready": 0, "hosts_blocked": 0}

- `software`, `version`, `host`: copy character for character (keep capitals, dashes, dots).
  `software` has no version number in it.
- `port`, `hosts_ready`, `hosts_blocked` are plain numbers, never quoted.
- One `firewall_rules` entry per port row, in the order printed. One `hosts` entry per inventory
  host, in the order printed. Never skip or reorder.

## Steps

1. Copy software and version from the ticket.
2. Firewall rules, one per port row:
   - necessity optional -> `leave_closed` (even if inbound).
   - required and inbound -> `allow_inbound`.
   - required and outbound -> `allow_outbound`.
   - `protocol` is `tcp` or `udp` in lowercase.
3. For each host choose `package_type` from its OS (always, even if the host is blocked):
   - Windows 11 or Windows Server 2022 -> `msi`
   - Ubuntu 22.04 -> `deb`
   - RHEL 9 / Red Hat Enterprise Linux 9 -> `rpm`
   - macOS 14 / Sonoma -> `pkg`
4. For each host set `preflight`, checking in THIS order and stopping at the first that applies:
   - `unsupported_os`: the host OS is not in the guide's supported platform list.
   - `low_disk`: free disk is LESS than the minimum disk. Equal is fine.
   - `low_ram`: RAM is LESS than the minimum RAM. Equal is fine.
   - `ready`: none of the above.
5. For each host set `steps`:
   - preflight not `ready` -> exactly `["hold_and_escalate"]`.
   - preflight `ready` -> build the list in this order, adding only the steps whose condition holds:
     1. `export_current_rules` only if the ticket category is a firewall product.
     2. `verify_checksum` always.
     3. `remove_old_version` only if the inventory says an older version is present.
     4. `run_installer` always.
     5. `reboot_host` only if the guide says restart Windows hosts AND this host is Windows.
     6. `open_firewall_ports` only if at least one firewall rule is not `leave_closed`.
     7. `start_service` always.
     8. `verify_service` always.
6. `hosts_ready` = number of hosts with preflight `ready`. `hosts_blocked` = all other hosts.
7. Re-read: counts add up to the number of hosts, every name copied exactly, no fences.

## Traps (Do Not Do These)

- Do not install or run anything; you only write the runbook.
- Do not change host capitalization (`North-Probe2` stays `North-Probe2`).
- Do not mark `low_disk` when free disk equals the minimum (20 GB free with 20 GB needed = ready).
- Do not use the OS to decide `preflight` unless it is missing from the supported list.
- Do not add steps for a blocked host besides `hold_and_escalate`.
- Do not put a version number in `software`.

## Example 1 (firewall, Linux and Windows hosts)

Input:
TICKET 5521 - Install Bastion Edge Firewall 4.2.1 on branch edge devices
Requester: Harbor Supply Co IT. Category: firewall software.
Vendor guide: Supported platforms: Windows Server 2022, Ubuntu 22.04, RHEL 9.
Minimum free disk: 20 GB. Minimum RAM: 8 GB. No restart needed after install.
Ports: 443/tcp inbound required (console); 514/udp inbound optional (syslog);
8883/tcp outbound required (cloud sync).
Inventory:
host,os,free_disk_gb,ram_gb,current
HSC-FW-01,Ubuntu 22.04,48.5,16,not installed
HSC-FW-02,Windows Server 2022,15,16,older version present
HSC-FW-03,macOS 14,100,16,not installed
HSC-FW-04,RHEL 9,30,4,not installed

Output:
{"software": "Bastion Edge Firewall", "version": "4.2.1", "firewall_rules": [{"port": 443, "protocol": "tcp", "rule": "allow_inbound"}, {"port": 514, "protocol": "udp", "rule": "leave_closed"}, {"port": 8883, "protocol": "tcp", "rule": "allow_outbound"}], "hosts": [{"host": "HSC-FW-01", "package_type": "deb", "preflight": "ready", "steps": ["export_current_rules", "verify_checksum", "run_installer", "open_firewall_ports", "start_service", "verify_service"]}, {"host": "HSC-FW-02", "package_type": "msi", "preflight": "low_disk", "steps": ["hold_and_escalate"]}, {"host": "HSC-FW-03", "package_type": "pkg", "preflight": "unsupported_os", "steps": ["hold_and_escalate"]}, {"host": "HSC-FW-04", "package_type": "rpm", "preflight": "low_ram", "steps": ["hold_and_escalate"]}], "hosts_ready": 1, "hosts_blocked": 3}

## Example 2 (monitoring agent, upgrade plus Windows restart)

Input:
Change request: deploy Lanwatch Agent 2.0.7 (network monitoring agent) to the switch-management PCs.
Guide: supported: Windows 11, Ubuntu 22.04. Needs 2.5 GB free disk, 2 GB RAM.
Restart required on Windows hosts after install.
Ports: 161/udp inbound mandatory; 8443/tcp outbound only if feature enabled.
north-sw-mgmt | Win 11 Pro | free 2.5 GB | RAM 8 GB | previous release installed
North-Probe2 | Ubuntu 22.04 LTS | free 40 GB | RAM 2 GB | not installed

Output:
{"software": "Lanwatch Agent", "version": "2.0.7", "firewall_rules": [{"port": 161, "protocol": "udp", "rule": "allow_inbound"}, {"port": 8443, "protocol": "tcp", "rule": "leave_closed"}], "hosts": [{"host": "north-sw-mgmt", "package_type": "msi", "preflight": "ready", "steps": ["verify_checksum", "remove_old_version", "run_installer", "reboot_host", "open_firewall_ports", "start_service", "verify_service"]}, {"host": "North-Probe2", "package_type": "deb", "preflight": "ready", "steps": ["verify_checksum", "run_installer", "open_firewall_ports", "start_service", "verify_service"]}], "hosts_ready": 2, "hosts_blocked": 0}
