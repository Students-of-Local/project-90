---
name: sec-local-ca-step-ca-lint
description: Route unstructured operational memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---
IMPORTANT: For a bullet like `- key: "value"`, the value in JSON is `"value"` after stripping the outer quotes; never emit escaped quotes around it.
# Unstructured Memo Router & Field Extractor
Read the incoming text memo and output ONLY one compact JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT solve the calculation yourself. An audited deterministic script computes and verifies the final answer from your extracted JSON.
## Subject to `workflow` Mapping
| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Homelab step-ca ca.json to ACME duration & hierarchy lint | `sec-local-ca-step-ca-lint` |
| Forgejo/Gitea pull-mirror JSON config to URL & interval lint | `sec-local-git-mirror-sync` |
| FreshRSS / Miniflux OPML XML export to dedupe & HTTPS audit | `sec-local-rss-freshrss-opml` |
| Thread/Matter network JSON to Border Router & IPv6 mDNS check | `sec-matter-thread-border-chk` |
| avahi-daemon.conf + VLAN interface list to WAN-leak audit | `sec-mdns-avahi-reflector` |
| snapraid.conf + mergerfs fstab to parity & content-copy lint | `sec-mergerfs-snapraid-conf` |
| Meshtastic LoRa node JSON to region, hop_limit & PSK lint | `sec-meshtastic-node-config` |
| MikroTik RouterOS .rsc script to WAN input-drop & telnet audit | `sec-mikrotik-routeros-lint` |
| Mosquitto mosquitto.conf & ACL file to auth & topic-scope lint | `sec-mqtt-acl-mosquitto-lint` |
| MQTT broker retained-topic dump to stale LWT & bad JSON audit | `sec-mqtt-retained-stale-audit` |
| Nextcloud config.php + Compose to system cron & Redis lock | `sec-nextcloud-cron-redis-chk` |
| NPM / Traefik homelab host table to WAN-exposure & TLS expiry | `sec-nginx-proxy-manager-map` |
| Node-RED flows.json to dangling nodes & plaintext creds audit | `sec-node-red-flow-audit` |
| Homelab GPS/PPS chrony.conf to refclock & LAN allow lint | `sec-ntp-local-stratum1` |
| NUT ups.conf + host shutdown delays to battery-runtime fit | `sec-nut-ups-shutdown-plan` |
| OpenWrt /etc/config/firewall & network to zone & SQM lint | `sec-openwrt-uci-firewall` |
| OPNsense / pfSense rules export to IoT-to-LAN isolation proof | `sec-opnsense-pfsense-rules` |
| Raspberry Pi config.txt & cmdline.txt to PCIe, power & boot QA | `sec-pi-sbc-eeprom-boot-cfg` |
| Pi-hole regex block/allowlist to PCRE2 syntax & overblock check | `sec-pihole-regex-allow-lint` |
| Pi-hole + Unbound unbound.conf to DNSSEC & loop-free audit | `sec-pihole-unbound-dns-lint` |
## Extraction Rules
1. Match the ENTIRE memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to the single exact row in column 1 above and copy the EXACT `workflow` slug from column 2. Never guess from a single word in the title, and never kebab-case the title into a slug.
2. Ignore the lead-in line (`Please review...`, `Incoming operational details below:`, `Recorded parameters from intake:`, `Submitted values for verification:`) and extract ONLY the explicit `- key: value` bullets from the incoming memo into `"fields"`:
   - NEVER copy example keys from below into your output unless that exact `- key:` line is in the incoming memo.
   - NEVER turn words or symbols (`+`, `&`, `/`) from the title line into keys, and NEVER split prose inside a single text bullet (e.g. `- note_text: Caller ref AB12. code X9.`) into extra keys. If the incoming memo has 1 bullet, `"fields"` has ONLY that 1 key.
   - Unquoted integers become JSON numbers (`8` -> `8`, `-5` -> `-5`). Unquoted `true`/`false`/`null` become JSON booleans/null.
   - ALREADY-QUOTED bullet values (e.g. `- cols: "id,name,status"`, `- code: "24"`, `- rows_csv: "k,v\n1,a\n2,b"`) are ALREADY valid JSON string literals: copy the JSON string directly as `"cols":"id,name,status"`, `"code":"24"`, `"rows_csv":"k,v\n1,a\n2,b"`. NEVER add a second pair of escaped quotes (`"\"id,name,status\""`), NEVER double-escape `\n` into `\\n`, NEVER leave a stray trailing `\"` before the closing quote, and NEVER unquote `"24"` to `24`.
   - `[...]` arrays (including `[1250]` and arrays of objects `[{"a":1,"b":"x"}]`) and `{...}` objects are valid JSON values: copy EVERY key and value inside every object verbatim. Never drop a key, merge adjacent key/values, unwrap `[1250]` to `"1250"`, or parse quoted strings into objects/arrays.
   - `(empty submission)` -> `"fields":{}`; `(no details provided)` -> `"fields":null`; `Raw payload note: <json>` -> `"fields":<json>`.
3. Never drop any bullet (even keys named `fields`, `fields_n`, `workflow`, or `__flag__`), never expand abbreviated keys (`btch_sz` stays `btch_sz`), keep every inner character (`'`, `^`, `~`, `=`, `?`, `,`) unchanged. Output minified JSON only, no prose or fences.
## Examples (format only, never copy these sample keys into real outputs)
Input: `Subject: Sample Batch Import` / `Please review and process the following request details:`
- btch_sz: 8
- cols: "id,name,status"
- rows_csv: "k,v\n1,a\n2,b"
- fields: 3
Output:
{"workflow":"<exact-column-2-slug>","fields":{"btch_sz":8,"cols":"id,name,status","rows_csv":"k,v\n1,a\n2,b","fields":3}}
Input: `Ticket: Sample Item Audit` / `Incoming operational details below:`
- items: [{"a":1,"b":"x","c":true}]
- nums: [1250]
- code: "24"
- expr: "k='a'|v=x; y?="
Output:
{"workflow":"<exact-column-2-slug>","fields":{"items":[{"a":1,"b":"x","c":true}],"nums":[1250],"code":"24","expr":"k='a'|v=x; y?="}}
Input: `Memo - Sample Freeform Intake` / `Recorded parameters from intake:`
- note_text: Caller ref AB12. code X9. status ok.
Output:
{"workflow":"<exact-column-2-slug>","fields":{"note_text":"Caller ref AB12. code X9. status ok."}}
Input: `Work Request: Tank A & B + Pressure/Temp Log` / `Submitted values for verification:` / `- psi_in: 45`
Output: `{"workflow":"<exact-column-2-slug>","fields":{"psi_in":45}}`
Input:
Subject: Sample Zone Config
Please review:
- route_cfg: "zone=one:KEEP:KEEP:1|zone=two:KEEP:BLOCK:0"
Output:
{"workflow":"<exact-column-2-slug>","fields":{"route_cfg":"zone=one:KEEP:KEEP:1|zone=two:KEEP:BLOCK:0"}}
Input:
Ticket: Tank A & B + Pressure/Temp Log
Incoming operational details below:
(empty submission)
Output:
{"workflow":"<exact-column-2-slug>","fields":{}}