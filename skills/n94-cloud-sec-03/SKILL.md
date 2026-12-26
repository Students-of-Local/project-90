---
name: n94-cloud-sec-03
description: N94 Cloud Sec 03
---

# N94 Cloud Sec 03

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject + Keys to `workflow` Mapping

| Memo Subject / Request Title | Bullet Keys | `workflow` |
| --- | --- | --- |
| Homepage services.yaml & widgets.yaml to URL & secret lint | `urls, widget_key` | `sec-homepage-dash-yaml-lint` |
| Immich docker-compose.yml + .env to volume & pgvector audit | `tag, upload_vol, db_vol` | `sec-immich-photo-backup-cfg` |
| IoT sensor write-rate specs to InfluxDB bucket & GB sizing | `pts_per_sec, days` | `sec-influxdb-iot-retention` |
| ISP IPv6 /56 PD + homelab VLAN IDs to deterministic /64 map | `prefix56, vlans` | `sec-ipv6-pd-homelab-plan` |
| Primary + cellular/Starlink backup WAN specs to failover rules | `ping_ip, cap_gb` | `sec-isp-dual-wan-failover` |
| Media server Compose to /dev/dri VAAPI, shm & :ro media audit | `has_dri, shm_mb, media_ro` | `sec-jellyfin-plex-hwaccel` |
| Klipper 3D printer printer.cfg to temp limits & stepper lint | `max_temp, run_ma, rated_ma` | `sec-klipper-printer-cfg-lint` |
| Burst photo metadata JSON to best-resolution keeper plan | `frames` | `sec-local-immich-dup-frames` |
| Hourly inverter kWh CSV + TOU utility rates to exact monthly bill JSON | `kwh, rate_cents, fee_cents` | `solar-tariff-reconcile` |
| Old vs new image Syft/SPDX SBOM JSON to added/upgraded/removed packages | `old_pkgs, new_pkgs` | `docker-sbom-diff-report` |
| Stockholder tax-ID / wire-routing CSV export to encryption & RBAC audit | `cols, run_type` | `leg-cap-table-pii-ssn-encrypt` |
| Prod cluster image digests + Sigstore verification log to unsigned-pod diff | `images, verified` | `leg-cosign-image-attest-audit` |
| Forensic disk image verification logs (E01/AFF4) to bit-exact hash audit | `src_hash, img_hash` | `leg-forensic-e01-aff4-verify` |
| M&A/earnings MNPI insider list CSV vs SharePoint/Slack project ACLs | `acl_users, insiders` | `leg-insider-mnpi-deal-room-qa` |
| HRIS termination CSV + IdP/GitHub/AWS deprovision logs to 24h SLA audit | `term_hr, rev_hr` | `leg-soc2-offboarding-24h-sla` |
| Leaked confidential PDF/image zero-width/stego watermark to VDR bidder | `wm_id, bidder_map` | `leg-watermark-leak-forensics` |
| Review and evaluate training and apprenticeship programs for compliance with government standards | `programs, compliant` | `onet-1016-review-evaluate-training-apprenticeship-programs` |
| Prepare written, oral, tabular, and graphic reports summarizing requirements and regulations | `sections, custody_ok` | `onet-10833-prepare-written-oral-tabular-graphic` |
| Perform security analyses of developed or packaged software components | `findings, crit_n` | `onet-14691-perform-security-analyses-developed-packaged` |
| Monitor security system performance logs to identify problems and notify security specialists when problems occur | `events, err_n` | `onet-14723-monitor-security-performance-logs-identify` |

## Extraction Rules

1. Match BOTH the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` AND its bullet keys to one exact row above, then copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields`; output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes; `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"` or `"abc-xyz"`) -> plain JSON string with NO inner backslash quotes (never wrap in `[...]`, never replace `|` with `,`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
