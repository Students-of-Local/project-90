---
name: ops-office-comms-ext-d
description: Extract flat fields from office comms memos and compute deterministic web/hobby outputs.
---

# ops-office-comms-ext-d

## Workflow map
| title | workflow_id |
|---|---|
| Transit GTFS stops/trips/stop_times CSVs to sequence & coordinate QA | ops-web-transit-gtfs-stop-audit |
| Saved YouTube playlist metadata JSON to unavailable IDs & duration CSV | ops-web-youtube-playlist-meta-csv |
| Granted patent metadata JSON list to citation DAG & priority-date CSV | ops-web-patent-citation-backward |
| Multi-country economic CSV + daily ECB FX rates to USD/EUR quarterly CSV | ops-web-currency-ecb-csv-align |
| App Store / Play version history JSON to release cadence & jump CSV | ops-web-appstore-changelog-diff |
| Company domain TXT SPF records JSON + ESP lookup table to SaaS stack CSV | ops-web-dns-txt-spf-vendor-map |
| Multi-page axe-core JSON dumps to WCAG criterion & unique-selector CSV | ops-web-accessibility-axe-rollup |
| Crawled external URL#fragment check JSON to dead-page vs bad-anchor CSV | ops-web-broken-anchor-external |
| Author publication citation-count CSV to exact h-index, g-index & i10 | ops-web-academic-hindex-calc |
| Product daily price history CSV to all-time low, 30d mean & true deal % | ops-web-price-history-drop-alert |
| Album track durations CSV + 22-min LP side cap to Side A/B order & gap | ops-hobby-vinyl-record-side-fit |
| DJ crate CSV (BPM, musical key) to Camelot codes & smooth set transitions | ops-hobby-dj-harmonic-camelot |
| SATB vocal MusicXML note pitch dump to voice-part range & leap audit | ops-hobby-choir-part-range-check |
| Root Hz + Just Intonation ratio table to 12-TET vs JI cent-error CSV | ops-hobby-equal-vs-just-cents |
| Co-writer song split sheet CSV to exact 100.00% lyrics/music tie-out | ops-hobby-song-royalty-split-sheet |
| Band studio rental, PA gear & attendance CSV to per-member cent settle | ops-hobby-rehearsal-room-split |
| Camera sensor pixels, telescope mm & target deg box to RA/Dec mosaic | ops-hobby-astro-mosaic-framing |
| Sensor WxH mm, lens focal mm, target FOV & 30% overlap to pano shot grid | ops-hobby-camera-dof-panorama |
| Tournament opponent ratings + W/D/L results CSV to FIDE TPR & delta | ops-hobby-chess-elo-perf-rating |
| TCG 60/99-card decklist CSV (pip counts, lands) to turn-N mana odds JSON | ops-hobby-mtg-commander-mana |

## Extraction Rules

1. Match ALL words of the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to the single exact row above and copy that exact `workflow` slug. Never pick a row just because it shares the first word; compare the entire title including the ending words after `to`.
2. Ignore lead-in text. Extract only explicit `- key: value` bullets into `fields`.
3. Never invent keys. If a bullet is absent from the input, OMIT that key completely (do NOT add it as `""`, `null`, or `[]`). Copy every bullet key character-for-character.
4. Keep EXACT JSON types:
   - Unquoted integers (`400`) and single-dot decimals (`3.76`) -> bare JSON numbers (NEVER quote them!).
   - Unquoted `true`/`false`/`null` -> JSON literals.
   - Unquoted text tokens (`2026Q1`, `A:1.0:2.0|B:3.0:4.0`) and quoted strings -> ONE single JSON string verbatim (NEVER split on `|`, `,`, or `:`!).
5. Standalone `(no details provided)` -> `{"workflow":"<slug>","fields":{}}`.
6. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.

## Examples (synthetic)

```
Subject: Sample Optics Intake
- period: 2025Q2
- ratio_val: 2.45
- pairs: North:100.00:1.2500|South:200.00:1.2500
- px_w: 800
=> {"workflow":"<exact-slug>","fields":{"period":"2025Q2","ratio_val":2.45,"pairs":"North:100.00:1.2500|South:200.00:1.2500","px_w":800}}
```
