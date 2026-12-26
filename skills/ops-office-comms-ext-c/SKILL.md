---
name: ops-office-comms-ext-c
description: Route unstructured office/web-ops memos to 1 of 20 deterministic workflows and extract exact typed fields into JSON.
---

# Office/Web Ops Memo Router & Field Extractor

Read the memo and output ONLY one compact single-line JSON object with exact keys `workflow` and `fields`:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited deterministic script computes and verifies the final result from your extracted JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| Software BOM package list + OSV JSON advisories to affected version CSV | `ops-web-osv-cve-package-match` |
| Federal Register API/JSON rules feed to agency, FR cite & due-date CSV | `ops-web-federal-register-docket` |
| USPTO TSDR XML/JSON records to serial #, Nice classes & renewal CSV | `ops-web-uspto-trademark-status` |
| SEC Form 4 XML filings to insider P/S/A trade, price & share-post CSV | `ops-web-sec-form4-insider-csv` |
| FEC Schedule A/B contribution CSV to donor cap & subtotal tie-out | `ops-web-fec-campaign-filing-sum` |
| Procurement RFP notice texts to solicitation ID, NAICS & deadline CSV | `ops-web-public-bid-rfp-matrix` |
| Job listing JSON batch (hourly/monthly/annual) to annualized USD CSV | `ops-web-job-posting-salary-norm` |
| Cleaned property comp listings JSON to median $/sqft & distance CSV | `ops-web-real-estate-comp-table` |
| Flight search itinerary JSONL to total minutes, stops & $/hr rank CSV | `ops-web-flight-fare-calendar-csv` |
| Vendor API changelog texts to deprecation dates & sunset countdown CSV | `ops-web-changelog-vendor-diff` |
| Wikidata SPARQL query CSV to QID/PID syntax, dup-entity & null-label QA | `ops-web-wikidata-sparql-csv-qa` |
| Complex HTML <table> with colspan/rowspan to flat rectangular CSV | `ops-web-html-table-rowspan-norm` |
| Model eval JSON reports (MMLU/HumanEval/etc) to zero-drift score CSV | `ops-web-benchmark-leaderboard` |
| Cleaned CPU/GPU/NVMe spec sheets to normalized TDP W, GB & $/TB CSV | `ops-web-hardware-spec-sheet-csv` |
| Model provider pricing pages text to normalized $/1M token matrix CSV | `ops-web-llm-api-pricing-matrix` |
| Lighthouse JSON reports across URLs to LCP/INP/CLS budget scorecard CSV | `ops-web-lighthouse-cwv-budget` |
| Access-log crawler requests CSV + robots.txt to crawl-waste % report | `ops-web-robots-crawl-budget-map` |
| Weekly category chart snapshots JSON to rank delta & streak tracker CSV | `ops-web-feed-podcast-chart-diff` |
| Foundation grant JSON profiles + org profile to eligible deadline CSV | `ops-web-grant-database-eligibility` |
| NOAA/Open-Meteo daily CSV export to monthly Tmin/Tmax/precip & HDD/CDD | `ops-web-weather-climate-normals` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` / `Example Intake:` to one exact row and copy that `workflow` slug.
2. Ignore lead-in text. Extract only explicit `- key: value` bullets into `fields`.
3. Never invent keys and NEVER emit empty `fields:{}` when any bullet exists in the input. If a bullet is absent from the input, OMIT that key completely (do NOT add it as `""`, `null`, or `[]`). Copy every bullet key character-for-character.
4. Keep values typed as written: unquoted integers -> JSON numbers; `true`/`false` -> booleans; quoted values -> JSON text wrapped in one pair of quotes ONLY (never double-quote as `"\"val\""`!), preserving ALL spaces, slashes (`/`), semicolons (`;`), commas (`,`), and pipes (`|`) verbatim (NEVER split into arrays or objects, NEVER drop a phrase!).
5. Standalone `(no details provided)` -> `{"workflow":"<slug>","fields":{}}`; bullet `- key: (no details provided)` -> `"key":null`.
6. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.

## Examples (synthetic)

```
Subject: Sample Notice Intake
- host_tag: "alpha.org"
- paths: "/a;/b"
- items: "ID-1,10,Two Words|ID-2,20,One"
- rows: "/p,10|/q/r,25"
=> {"workflow":"<exact-slug>","fields":{"host_tag":"alpha.org","paths":"/a;/b","items":"ID-1,10,Two Words|ID-2,20,One","rows":"/p,10|/q/r,25"}}

Subject: Sample Partial Intake
- scope_name: "west"
=> {"workflow":"<exact-slug>","fields":{"scope_name":"west"}}
```
