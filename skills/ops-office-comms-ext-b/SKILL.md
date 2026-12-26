---
name: ops-office-comms-ext-b
description: Route unstructured ops/sports/web memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Ops Office Comms Extractor (Ext B)

Read the input and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do not compute results. A deterministic script renders and verifies from your JSON.

## Subject to `workflow` Mapping

| Input Subject / Request Title | `workflow` |
| --- | --- |
| 5v5 shot-attempt CSV (SOG/missed/blocked) to Corsi %, Fenwick % & PDO | `ops-fit-hockey-corsi-fenwick` |
| Swiss chess round pairings & score CSV to rematch & color-streak audit | `ops-fit-chess-swiss-pairing-qa` |
| Ski GPS track CSV (elevation, mph, state) to net vertical ft & run log | `ops-fit-ski-vert-run-summary` |
| Tide high/low CSV + current knots + route nm to slack-window launch .ics | `ops-fit-paddle-kayak-tide-plan` |
| Daily morning HRV rMSSD & RHR CSV to 30d rolling baseline z-score flags | `ops-fit-sleep-hrv-recovery-z` |
| Athlete mass kg + daily meal log CSV to g/kg protein & bolus distribution | `ops-fit-protein-per-kg-audit` |
| Endurance gel/drink mix inventory CSV to hourly carb, sodium & ratio QA | `ops-fit-hydration-electrolyte-cap` |
| Weekend league games CSV + referee cert/conflict list to clean schedule | `ops-fit-referee-assign-conflict` |
| Swim meet event final places CSV + point table to team score standings | `ops-fit-swim-meet-hytek-score` |
| Runner qualifying times CSV + corral caps to pace-sorted wave plan | `ops-fit-marathon-wave-corral` |
| Run telemetry CSV (speed m/s, cadence spm, GCT ms) to stride length CSV | `ops-fit-running-cadence-stride` |
| Group river paddle roster + boat weights + PFD sizes to float-plan CSV | `ops-fit-kayak-pfds-trip-safety` |
| Course elevation profile km + target marathon clock to GAP wristband CSV | `ops-fit-marathon-pacing-band` |
| OPML subscription export + HTTP probe CSV to dead feed & duplicate QA | `ops-web-rss-opml-dead-feed-audit` |
| arXiv OAI-PMH XML records to validated ID, category & author CSV | `ops-web-arxiv-metadata-oai-pmh` |
| PubMed XML article dump to PMID, DOI, MeSH descriptor ID & date CSV | `ops-web-pubmed-pmid-mesh-extract` |
| ClinicalTrials.gov study JSON export to NCT-ID, phase & enrollment CSV | `ops-web-clinicaltrials-status-csv` |
| Wayback Machine CDX CSV + target date to closest HTTP-200 snapshot URL | `ops-web-wayback-cdx-snapshot-pick` |
| Site crawler HTTP redirect trace CSV to multi-hop, loop & 4xx report | `ops-web-http-redirect-chain-csv` |
| SERP top-10 JSONL snapshots across keywords to domain share & rank CSV | `ops-web-serp-competitor-domain` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to one exact row and copy that `workflow` slug.
2. Ignore lead-in text. Extract only explicit `- key: value` bullets into `fields`.
3. Never invent keys. If a bullet is absent from the input, OMIT that key completely (do NOT add it as `""`, `null`, or `[]`). Copy every bullet key character-for-character.
4. Keep values typed as written: integers -> JSON numbers; `true`/`false` -> booleans; quoted strings stay strings. A quoted string containing `|`, `,`, `;`, `=`, or `:` MUST stay ONE single JSON string verbatim (NEVER split into an array or object!).
5. Standalone `(no details provided)` -> `{"workflow":"<slug>","fields":{}}`; bullet `- key: (no details provided)` -> `"key":null`.
6. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.

## Examples (synthetic)

```
Subject: Sample Ledger Intake
- tag_name: "alpha-svc"
- records: "r1:10:a|r2:20:b"
- pair_map: "k1=v1;k2=v2"
- cap_val: 10
=> {"workflow":"<exact-slug>","fields":{"tag_name":"alpha-svc","records":"r1:10:a|r2:20:b","pair_map":"k1=v1;k2=v2","cap_val":10}}

Subject: Sample Partial Intake
- id_tag: "T-1"
=> {"workflow":"<exact-slug>","fields":{"id_tag":"T-1"}}
```
