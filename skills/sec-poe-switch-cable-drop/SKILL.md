---
name: sec-poe-switch-cable-drop
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Unstructured Memo Router & Field Extractor

Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`

Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Cat5e/6 drops + PoE devices to af/at/bt class & PSU budget | `sec-poe-switch-cable-drop` |
| Proxmox LXC /etc/pve/lxc/*.conf to unprivileged & idmap lint | `sec-proxmox-lxc-unpriv-map` |
| Proxmox Backup Server prune policy to snapshot survival sim | `sec-proxmox-pbs-prune-sim` |
| Proxmox host specs + VM/LXC list to RAM & ZFS ARC fit check | `sec-proxmox-vm-ram-overcommit` |
| Backup TB, daily churn GB & B2/R2 rates to monthly cent cost | `sec-restic-b2-offsite-budget` |
| VPS-to-homelab autossh tunnel spec to systemd service unit | `sec-reverse-ssh-bastion` |
| Local readsb/dump1090 ADS-B JSON stats to gain & range card | `sec-sdr-adsb-feed-health` |
| ESPHome/Broadlink IR remote JSON to protocol & button coverage | `sec-smart-ir-blaster-codes` |
| Rain mm, soil moisture % & zone GPM table to skip/run schedule | `sec-smart-irrigation-et-calc` |
| Homelab internal DNS records to RFC 8375 .home.arpa check | `sec-split-dns-local-arpa` |
| arp-scan JSONL vs known LAN MAC inventory to rogue device list | `sec-subnet-arp-rogue-audit` |
| Synology shares + HyperBackup jobs to unbacked-up share audit | `sec-synology-hyperbackup-chk` |
| Homelab Tailscale subnet router flags to LAN CIDR overlap | `sec-tailscale-subnet-router` |
| Tasmota Rule1/2/3 strings to 511-char cap & ON..ENDON lint | `sec-tasmota-rule-syntax` |
| TrueNAS ZFS pools & disks to staggered SMART & scrub cron | `sec-truenas-scrub-smart-plan` |
| UniFi switch port & VLAN profile table to trunk & PVID audit | `sec-unifi-vlan-switch-port` |
| Unraid disk size table to parity rule & usable TB math | `sec-unraid-parity-array-math` |
| Homelab service list to Uptime Kuma JSON monitor definitions | `sec-uptime-kuma-monitor-map` |
| Vaultwarden Compose + backup spec to signup & sqlite3 .backup | `sec-vaultwarden-backup-plan` |
| Homelab Wake-on-LAN host table to MAC-48 & broadcast checks | `sec-wake-on-lan-inventory` |

## Extraction Rules

1. Match the memo's opening Subject / Ticket / Memo / Work Request title line to the exact `workflow` slug above. NEVER turn words from the title line into fields!
2. Extract ONLY the explicit `- key: value` bullets listed below the opening line into `"fields"`, keeping exact key names and JSON types:
   - Unquoted integers become JSON numbers (`2` -> `2`, `-5` -> `-5`).
   - Unquoted `true`/`false`/`null` become JSON booleans/null.
   - Quoted strings (including dates, quoted numeric strings like `"10"`, strings with `;`, `|`, `=`, and CSV strings with `\n`), `[...]` arrays (including 1-element arrays like `[1250]`), and `{...}` objects are valid JSON values: copy their exact JSON value and type unchanged. Never unquote `"10"` to `10`, never unwrap `[1250]` to `"1250"`, and never split quoted strings on `;`, `|`, or `=`.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never invent extra keys from the title line, never drop bullets, never rename keys, never convert a JSON array bullet into CSV (or vice versa), and never compute answers. Output minified JSON only, no prose or markdown fences.

## Examples

Input:
Example Intake: Sample Quota Check
Reference parameters:
- max_units: 16
- unit_size: 40
- tag: d4

Output:
{"workflow":"<matching-workflow-slug>","fields":{"max_units":16,"unit_size":40,"tag":"d4"}}

Input:
Example Intake: Sample Table Import
Reference parameters:
- items: [{"code":"A1","qty":2,"active":true}]
- table_csv: "id,val\n1,10\n2,20"

Output:
{"workflow":"<matching-workflow-slug>","fields":{"items":[{"code":"A1","qty":2,"active":true}],"table_csv":"id,val\n1,10\n2,20"}}

Input:
Example Intake: Sample Spec Audit
Reference parameters:
- site: s1
- code: "24"
- spec: "k=1;m=2|ok"
- nums: [1250]
- win: 90

Output:
{"workflow":"<matching-workflow-slug>","fields":{"site":"s1","code":"24","spec":"k=1;m=2|ok","nums":[1250],"win":90}}
