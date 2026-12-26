---
name: cld-devops-sec-ext-a
description: Route homelab/security/ops memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# Cloud/DevOps/Sec Ext A

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| Pairwise A/B comparison log CSV to position & length bias card | `sec-llm-judge-bias-check` | `pairs` |
| Home Assistant recorder YAML + entity event CSV to purge plan | `sec-ha-recorder-purge-lint` | `keep_days, entities` |
| Home Assistant Blueprint YAML to !input parity & mode lint | `sec-ha-blueprint-input-lint` | `declared, used, mode` |
| IP camera bitrate, PoE watt & disk TB specs to NVR capacity | `sec-scrypted-rtsp-cam-audit` | `cameras, disk_tb, poe_budget_w` |
| Homelab exporter targets CSV to valid prometheus.yml jobs | `sec-prometheus-home-scrape` | `targets` |
| Shelly EM / smart circuit CSV vs utility meter kWh to tie-out | `sec-shelly-energy-meter-tie` | `circuits, utility_kwh_x10, tol_kwh_x10` |
| Thermostat runtime CSV + outdoor temp CSV to HDD/CDD efficiency | `sec-hvac-degree-day-audit` | `days, base_f` |
| Home leak/smoke/CO sensor CSV to offline & low-battery alerts | `sec-water-leak-sensor-audit` | `sensors, max_age_h, min_batt_pct` |
| ESP32 BLE proxy & sensor RSSI CSV to dead-zone & overlap map | `sec-ble-proxy-coverage-map` | `readings, dead_rssi` |
| Music library tag CSV to missing AlbumArtist/track/ReplayGain | `sec-navidrome-music-tag-lint` | `tracks` |
| Calibre library CSV export to ISBN/title duplicate merge plan | `sec-calibre-ebook-dedupe` | `books` |
| Spoolman spool weights + gcode grams log to reorder CSV | `sec-octoprint-spoolman-sync` | `spools, reorder_g` |
| Personal weather station CSV to sensor spike & stuck-value QA | `sec-weather-station-csv-qa` | `samples, max_step, stuck_count` |
| Local Wyoming Piper/Whisper voice config to Pi RAM & VAD check | `sec-local-piper-voice-cache` | `pi_ram_mb, piper_mb, whisper_mb, vad_ms` |
| Home patch-panel, wall-jack & switch-port CSV to drop audit | `sec-home-network-cable-map` | `drops` |
| Home well pressure-switch & relay CSV to short-cycling report | `sec-well-pump-pressure-log` | `cycles, min_run_s` |
| Home AirGradient/Aranet4 CO2/PM2.5/Radon CSV to exceedance card | `sec-radon-co2-iaq-rollup` | `samples, co2_cap_ppm, pm25_cap_ug, radon_cap_x10` |
| Freezer/fridge sensor CSV to thaw-excursion & gap timeline | `sec-freezer-temp-alert-audit` | `readings, max_temp_f, max_gap_min` |
| Smart-plug & Kill-A-Watt CSV to standby kWh & $/yr ledger | `sec-home-appliance-watt-log` | `devices, cents_per_kwh` |
| Homelab TLS certs, domains & warranties CSV to renewal .ics | `sec-homelab-cert-renewal-ics` | `items, as_of_date, lead_days` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. From the `fields` column, include a key ONLY if its `- key:` bullet actually appears in the input. OMIT every absent key completely (never add an absent key as `""`, `null`, or `0`). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text -> copy the characters strictly INSIDE the quotes as one JSON text value (no nested quotes, no `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
