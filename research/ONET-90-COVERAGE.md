# O*NET 31.0 P-vs-NP Task Coverage Report

Generated reproducibly via [`scripts/build_onet_shards.py`](../scripts/build_onet_shards.py) from O*NET 31.0 (`tasks.csv` + `dwa_stats.csv` + `occupations.csv`) using Project 90's strict digital-repetitive and deterministic-verifier eligibility filter.

## Input Schema & Provenance

The `--onet-dir` tables (`tasks.csv`, `dwa_stats.csv`) are pre-joined from USDOL/ETA O*NET 31.0 Database text tables (`Task Statements.txt`, `Task Ratings.txt`, `Work Context.txt`, `Work Activities.txt`, `Tasks to DWAs.txt`, `DWA Reference.txt`):
- `tasks.csv`: `onet_soc_code,soc6,title,task_id,task,task_type,im,rt,pct_daily_plus,pct_hourly,dwa_ids,job_zone,employment,repeat_cx,automation_cx,exact_cx,freedom_cx,hands_cx,repmotion_cx,sitting_cx,computers_im,documenting_im,processing_im,physical_im,handling_im`
- `dwa_stats.csv`: `dwa_id,gwa_id,physical_gwa`

## Attribution & License

This product includes information from O*NET 31.0 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license. O*NET® is a trademark of USDOL/ETA.

## Eligibility Funnel

- **Total O*NET 31.0 task statements:** `18,838` across `911` occupations in Work Context frame
- **Excluded — Occupation profile (`computers_im < 2.8`, `physical_im >= 3.6`, or `handling_im >= 3.6`):** `7,733`
- **Excluded — Physical General Work Activity (GWA):** `934`
- **Excluded — Interpersonal / management / teaching / care GWAs:** `1,642`
- **Excluded — Physical, clinical hands-on, live presentation, or negotiation wording:** `1,434`
- **Excluded — Too short / underspecified (`< 22` chars):** `15`
- **Excluded — Lacks explicit bounded digital action or concrete verifiable artifact:** `4,536`
- **Excluded — Exact & near-duplicate task/title clusters:** `263`
- **Admitted O*NET 31.0 P-vs-NP tasks written to `registry/domains/onet-*.json`:** **`2,281`**

## Shard Breakdown

| Shard File | Tasks |
| --- | ---: |
| `registry/domains/onet-comms-sales-ops.json` | 217 |
| `registry/domains/onet-engineering-science.json` | 524 |
| `registry/domains/onet-finance-biz.json` | 317 |
| `registry/domains/onet-health-edu-legal.json` | 228 |
| `registry/domains/onet-mgmt-admin.json` | 259 |
| `registry/domains/onet-office-clerical.json` | 292 |
| `registry/domains/onet-tech-security.json` | 291 |
| `registry/domains/onet-trades-logistics.json` | 153 |

## Top SOC Major Groups Admitted

| SOC-2 | Tasks |
| --- | ---: |
| `13-0000` | 317 |
| `17-0000` | 314 |
| `43-0000` | 292 |
| `15-0000` | 291 |
| `11-0000` | 259 |
| `19-0000` | 210 |
| `29-0000` | 95 |
| `27-0000` | 84 |
| `41-0000` | 74 |
| `51-0000` | 59 |
| `25-0000` | 52 |
| `53-0000` | 41 |
| `33-0000` | 38 |
| `21-0000` | 33 |
| `23-0000` | 27 |
| `49-0000` | 26 |
| `31-0000` | 21 |
| `39-0000` | 21 |
| `47-0000` | 14 |
| `45-0000` | 13 |

## Domain Mapping Breakdown

| P90 Domain | Admitted O*NET Tasks |
| --- | ---: |
| `science-gis-engineering` | 415 |
| `business-ops` | 200 |
| `accounting-bookkeeping` | 162 |
| `finance-accounting` | 160 |
| `data-sql-analytics` | 139 |
| `supply-chain-logistics` | 122 |
| `manufacturing-qa-cad` | 110 |
| `healthcare-bio-lab` | 100 |
| `security-compliance` | 94 |
| `office-spreadsheets-docs` | 85 |
| `code-maint` | 66 |
| `insurance-actuarial-claims` | 64 |
| `sales-revops-crm` | 63 |
| `content-docs` | 55 |
| `architecture-engineering` | 49 |
| `education-study` | 42 |
| `construction-trades` | 40 |
| `public-admin-gov` | 38 |
| `customer-support-cx` | 35 |
| `social-services-admin` | 33 |
| `media-video-audio-pub` | 29 |
| `legal-admin` | 27 |
| `laboratory-clinical-data` | 25 |
| `qa-testing-release` | 23 |
| `cloud-infra-net` | 23 |
| `email-ops` | 19 |
| `web-frontend-ui` | 15 |
| `hr-recruiting-ops` | 14 |
| `agriculture-env-ops` | 13 |
| `real-estate-property` | 11 |
| `library-archival` | 10 |
