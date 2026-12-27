---
name: n94-cloud-sec-02
description: N94 Cloud Sec 02
---

# N94 Cloud Sec 02

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | Keys |
| --- | --- | --- |
| macOS TCC / PPPC permissions CSV to risky privacy-grant audit | `sec-macos-tcc-audit-report` | `grants, auth_val` |
| Windows System EventLog CSV (41/6008/1001) to BSOD & crash card | `sec-win-eventlog-bsod-parse` | `event_ids, bugcheck` |
| Get-NetFirewallRule CSV export to open-port & profile audit | `sec-win-firewall-profile-csv` | `profile, ports` |
| Windows Scheduled Tasks XML/CSV to writable-path & SYSTEM lint | `sec-win-schtasks-unquoted-audit` | `principal, action_path` |
| Windows Get-Service & WMI PathName CSV to unquoted-path audit | `sec-win-services-autostart` | `start_mode, bin_path` |
| Password vault metadata export (domain/user/totp/age) to audit | `sec-xplat-keepass-csv-hygiene` | `has_totp, age_days` |
| 3D print job log + spool weights to remaining-gram & part-cost CSV | `filament-spool-ledger` | `spool_g, used_g` |
| PoE camera/AP watt specs + switch PoE budget to port & headroom table | `home-network-poe-budget` | `budget_w, draw_list` |
| Video library ffprobe dump to safe HEVC/AV1 batch transcode plan | `media-transcode-manifest` | `codec, height_px` |
| Roof catchment sqft + monthly rainfall CSV to runoff gallons & tank days | `rainwater-cistern-sizing` | `sqft, rain_in` |
| Home critical circuit Watts & surge table to L1/L2 leg balance | `sec-generator-transfer-plan` | `l1_watts, l2_watts` |
| Forgejo / Gitea app.ini to registration, SSH & LFS path lint | `sec-gitea-forgejo-appini` | `reg_open, lfs_enabled` |
| Home Assistant Lovelace dashboard YAML to card & entity check | `sec-ha-dashboard-lovelace` | `cards, entities` |
| Home Assistant automations.yaml + entity registry to orphan map | `sec-ha-entity-orphan-audit` | `auto_ents, reg_ents` |
| Home Assistant Jinja2 templates to default-filter & state lint | `sec-ha-template-jinja-lint` | `expr, has_default` |
| Hourly solar PV kWh, home load kWh & LFP kWh battery to SoC sim | `sec-home-solar-battery-sim` | `pv_kwh, load_kwh` |
| Homebridge config.json to MAC username, PIN & port check | `sec-homebridge-config-lint` | `mac_addr, port` |
| Homelab rack watt/PF table + UPS VA spec to load & runtime | `sec-homelab-rack-power-va` | `watts, ups_va` |
| Homelab rack Watts + closet delta-T spec to BTU/hr & CFM fan | `sec-homelab-thermal-btu-calc` | `rack_w, delta_f` |
| Watchtower / Diun Compose config to DB/proxy auto-update lock | `sec-homelab-watchtower-audit` | `images, watch_mode` |

## Extraction Rules

1. Match the FULL memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` word-for-word to its row above and copy that EXACT `workflow` slug.
   - Check the row's `Keys` column to confirm you picked the right row (never guess a neighbor row).
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. Output `fields: {}` when zero bullets appear below the Subject.
4. Exact JSON types: bare integers (`18`, `12`, `-5`) have NO quotes; `true`/`false` are booleans; quoted strings (`"a|b"` or `"abc-xyz"`) stay plain JSON strings with NO `[...]`.
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.

## Disambiguation (shared prefixes)

- `L1/L2 leg balance` -> `sec-generator-transfer-plan` (`l1_watts`, `l2_watts`)
- `solar PV kWh / LFP battery` -> `sec-home-solar-battery-sim` (`pv_kwh`, `load_kwh`)
- `Homebridge config.json` -> `sec-homebridge-config-lint` (`mac_addr`, `port`)
- **BTU / CFM / delta-T / rack_w** -> `sec-homelab-thermal-btu-calc` (`rack_w`, `delta_f`) — NEVER `sec-homelab-rack-power-va`!
- **UPS VA / runtime / ups_va** -> `sec-homelab-rack-power-va` (`watts`, `ups_va`) — only when title says `UPS VA`.
