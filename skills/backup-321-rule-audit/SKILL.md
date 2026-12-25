---
name: backup-321-rule-audit
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---
# Unstructured Memo Router & Field Extractor
Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.
## Subject to `workflow` Mapping
| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Personal device & backup destination JSON to 3-2-1 rule compliance card | `backup-321-rule-audit` |
| Plain-English smart-home rule to valid Home Assistant automation YAML | `home-assistant-yaml` |
| Home appliances & seasonal intervals to recurring maintenance .ics pack | `home-maint-ics-pack` |
| Device inventory + subnets to collision-free static IP & VLAN table | `homelab-ip-vlan-map` |
| GPU VRAM + GGUF model specs to verified llama-server flags & KV budget | `local-llm-flags-lint` |
| IoT sensor spec to hierarchical MQTT topics & JSON payload schema | `mqtt-topic-schema` |
| Drive sizes + RAID/ZFS topology (RAIDZ1/2/mirror) to exact TiB usable | `nas-raid-usable-capacity` |
| Local folders + 3-2-1 backup rules to verified rclone filter & schedule | `rclone-backup-manifest` |
| AdGuardHome.yaml to DoH/DoT upstream & bind port lint | `sec-adguard-home-yaml-lint` |
| Amateur radio APRS-IS iGate config to callsign & filter lint | `sec-aprs-igate-filter-lint` |
| Radarr/Sonarr/qBittorrent Compose mounts to hardlink proof | `sec-arr-hardlink-path-audit` |
| Homelab Caddyfile (*.home.arpa / DNS-01) to LAN-only TLS lint | `sec-caddy-homelab-lan-tls` |
| Cloudflare Tunnel + Access policy JSON to admin-app auth check | `sec-cloudflared-homelab-acl` |
| ddclient.conf / DDNS YAML to token scope & check-URL lint | `sec-ddns-ddclient-conf-lint` |
| Router DHCP static leases + local DNS hosts to conflict sync | `sec-dhcp-static-lease-sync` |
| /etc/dnsmasq.conf to dhcp-range, bogus-priv & option lint | `sec-dnsmasq-conf-lint` |
| ESPHome deep-sleep interval, WiFi awake ms & battery to days | `sec-esphome-deep-sleep-calc` |
| ESPHome device YAML to GPIO conflict, strapping & API key lint | `sec-esphome-yaml-pin-lint` |
| Main panel breaker amps + continuous loads to NEC 80% EVSE amp | `sec-ev-home-charger-amps` |
| Frigate NVR config.yml to stream split, zones & retention lint | `sec-frigate-nvr-config-lint` |
## Extraction Rules
1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`.
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER add invented keys (like `description`, `ticket`, `rule`). If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Copy every value EXACTLY character-for-character: preserve `*`, `.`, `/`, `|`, `;`, `:`, `=`, `?`, quotes and inner punctuation. NEVER convert `*.ext` to `.*ext` or change any character.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null. Quoted numbers stay strings (`"24"` stays the string `24`).
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- list: "a|b|c"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"list":"a|b|c"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""` is WRONG), NEVER put a literal `"` inside the string, NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, NEVER trim spaces, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, split a quoted string containing `;` or `|` into an array, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.
## Examples (format only, never copy these sample keys into real outputs)

Input:
Subject: Sample Batch Import
Please review and process the following request details:
- btch_sz: 8
- cols: "id,name,status"
- paths: "docs/tax|photos/2026"
- rows_csv: "k,v\n1,a\n2,b"
Output:
{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","paths":"docs/tax|photos/2026","rows_csv":"k,v\n1,a\n2,b"}}
Input:
Ticket: Sample Item Audit
Incoming operational details below:
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "24"
- expr: "k='a'|v=x; y?="
Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","expr":"k='a'|v=x; y?="}}
Input:
Memo - Sample Freeform Intake
Recorded parameters from intake:
- note_text: Caller ref AB12. code X9. status ok.
Output:
{"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok."}}

Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)
Output:
{"workflow":"<exact-column-2-slug>","fields":{}}
