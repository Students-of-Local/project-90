---
name: n90-general-ops-03
description: Route environmental QA, waste/water & web metadata audit memos to 1 of 20 deterministic workflows and extract exact flat typed fields into JSON.
---

# N90 General Ops 03

Read the memo and output ONLY one compact single-line JSON object:
`{"workflow":"<workflow_slug>","fields":{...}}`
Do NOT compute the answer. An audited script computes and verifies the final result from your JSON.

## Subject to `workflow` Mapping

| Memo Subject / Request Title | `workflow` |
| --- | --- |
| EPA Method 9 15-sec opacity readings + haul-road watering log to 6-min avg QA | `mfg-method9-opacity-fugitive-dust` |
| Soil-vapor / tank-vent carbon drum CFM, VOC ppm & FID readings to swap date | `mfg-gac-vapor-canister-breakthru` |
| Monitoring well TOC elevations, XYZ coords & DTW depths to gradient & flow dir | `mfg-gw-potentiometric-gradient` |
| Groundwater pump-and-treat influent/effluent ppb & GPM logs to lbs removed | `mfg-gw-pump-treat-mass-removal` |
| Mine waste-rock sulfur % & neutralization potential lab CSV to ABA NP/AP | `mfg-mining-aba-acid-rock-ratio` |
| Harbor dredging barge scow draft-volume logs + CDF cell capacity to fill tie | `mfg-dredge-scow-upland-cell-tie` |
| MRF inbound scale tickets vs baled OCC/PET/HDPE/Al sales & landfill residue | `mfg-mrf-bale-residue-mass-tie` |
| Refuse truck route lift counts, GPS stops & transfer-station weights to KPI | `mfg-msw-route-collection-tieout` |
| Scrap-tire shredder throughput tons vs crumb-rubber, steel & fiber output CSV | `mfg-tire-crumb-steel-recovery` |
| Multi-site utility water meters & waste manifests to CSRD E3/E5 disclosure | `mfg-csrd-gri-water-waste-ledger` |
| Multi-locale HTML canonical & hreflang tags to reciprocal link QA JSON | `ops-web-canonical-hreflang-audit` |
| HTML head og:* & twitter:* meta tags to required fields & char-cap QA | `ops-web-opengraph-twitter-card-qa` |
| HTTP Content-Security-Policy header string to unsafe & syntax audit | `ops-web-csp-policy-directive-lint` |
| Publisher ads.txt lines vs sellers.json dump to valid ID & TAG-ID QA | `ops-web-ads-txt-sellers-match` |
| GitHub Releases API JSON to SemVer sequence, date & asset checksum QA | `ops-web-github-release-semver-gap` |
| Package registry metadata JSON to SPDX license & deprecated-pkg audit | `ops-web-pypi-npm-license-tree` |
| IRS Form 990 XML/extracted summary to program/admin/fundraise % tie-out | `ops-web-irs-990-nonprofit-ratios` |
| Vendor status-page incident JSON history to monthly uptime % scorecard | `ops-web-saas-status-uptime-calc` |
| Extracted paper reference list vs CrossRef JSON to DOI & year audit | `ops-web-pdf-bibliography-verify` |
| AWS/GCP/Azure SKU pricing JSON exports to $/vCPU-hr & $/GB-mo comparison | `ops-web-cloud-region-price-diff` |

## Extraction Rules

1. Match the full memo title after `Subject:` / `Ticket:` / `Memo -` / `Work Request:` to one exact row above and copy that `workflow` slug.
2. Ignore lead-in text. Extract EVERY listed `- key: value` bullet into `fields` (key before `:`, value strictly after `: `).
3. Never invent keys. Omit any absent bullet completely. ALWAYS extract every listed `- ` bullet line into `fields` (even when there is only 1 bullet line); output empty `fields` only when zero bullets appear below the Subject.
4. Keep EXACT JSON types:
   - Unquoted positive or negative integers (`4096`, `400`, `-85`, `10`) -> bare JSON numbers with NO quotes (NEVER `"4096"` or `"-85"`); `true`/`false` -> booleans.
   - Quoted strings (`"a:1|b:2"`) -> ONE JSON string verbatim with one pair of quotes ONLY (never double-quote, never wrap in `[...]`, never split on `|`, `;`, `,`, or `:`).
5. Output minified JSON only, starting `{` and ending `}`. No prose, no markdown.
