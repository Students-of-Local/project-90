---
name: n90-office-ops-05
description: Route media, subtitle, GPX, fitness, and maker memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 Office Ops 05

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` | `fields` |
| --- | --- | --- |
| SMPTE TTML/DFXP XML captions to millisecond-exact SubRip .srt file | `ops-media-ttml-dfxp-to-srt-conv` | `time_tc` |
| Episode silence intervals + target midroll windows to DAI cue-point CSV | `ops-media-podcast-dynamic-ad-markers` | `silences, target_sec` |
| ISBN-13 + 5-digit USD price add-on to Bookland EAN-13 + EAN-5 check JSON | `ops-media-print-barcode-ean13-svg` | `isbn13` |
| Screen recording ffprobe frame PTS dump to VFR jitter & freeze-frame QA | `ops-media-vfr-to-cfr-audit` | `pts_ms` |
| Stereo track L/R correlation & phase stats to mono-fold risk audit | `ops-media-stereo-to-mono-fold-qa` | `corr_pct` |
| SDH hearing-impaired SRT file to sound-cue casing & dash-dialogue lint | `ops-media-subtitle-sdh-tag-lint` | `cues` |
| Strava/Garmin GPX trackpoints XML to gain/loss, grade % & km splits CSV | `ops-fit-gpx-elevation-grade-csv` | `elev_m` |
| Rider+bike kg, tire mm, surface & tubeless spec to front/rear PSI table | `ops-fit-cycling-tire-pressure` | `weight_kg, tire_mm, tubeless` |
| Chainrings, cassette cogs & tire circumference mm to gear-inch & kph CSV | `ops-fit-cycling-gear-ratio-table` | `front_t, rear_t` |
| Competition heat results CSV (Time/AMRAP/Load) to tie-aware event pts | `ops-fit-crossfit-wod-score-rank` | `scores` |
| Daily scale weights & calorie intake CSV to empirical TDEE & delta | `ops-fit-cut-bulk-tdee-recalc` | `avg_kcal, weight_delta_g` |
| Powerlifting flight attempt weights CSV to minimal-swap loader sequence | `ops-fit-gym-plate-change-order` | `attempts` |
| Course hole pars CSV + player scorecard CSV to +/- par & rating tie-out | `ops-fit-disc-golf-par-round` | `pars, strokes` |
| Fencing pool bout matrix CSV to V/M, HS-HR indicator & DE seed table | `ops-fit-fencing-pool-bout-seed` | `wins, bouts, hs, hr` |
| Mixed ergometer pace (MM:SS.t) & watt logs CSV to unified watt & cal CSV | `ops-fit-erg-power-pace-conv` | `watts, seconds` |
| Multi-year workout CSV to chronological all-time PR progression ledger | `ops-fit-fitness-pr-milestone-log` | `lifts` |
| DC/AC load amps, round-trip wire ft & V-drop % limit to minimum AWG table | `ops-maker-wire-gauge-ampacity` | `amps, wire_ft` |
| Multi-color craft SVG rects + roll width to cut length & layer manifest | `ops-maker-vinyl-plotter-weed-box` | `layers` |
| Eurorack modules CSV (+12V/-12V/+5V mA & HP) to PSU rail & case fit QA | `ops-maker-synth-eurorack-power` | `hp_list, max_hp` |
| USB-C PD sink profiles vs charger PDO table to power-negotiation QA | `ops-maker-usb-pd-power-budget` | `sink_w, charger_pdos` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore the Subject title and lead-in text when choosing field keys. Extract only explicit bullet lines (key before `:`, value strictly after `: `).
3. Include ONLY keys that have an explicit `- key:` bullet in the memo. Omit every absent key completely (never write `""`, `null`, `0`, or `false` for an absent key). If zero bullets appear, output `"fields":{}`.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted bullet text (including pipe-separated numbers like `"10|20|30"`) -> copy characters strictly INSIDE the quotes as ONE JSON text value (preserve every `|` verbatim, one pair of quotes ONLY, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
