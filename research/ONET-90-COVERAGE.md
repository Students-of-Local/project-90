# O*NET 31.0 P-vs-NP Task Coverage Report

Generated reproducibly via [`scripts/build_onet_shards.py`](../scripts/build_onet_shards.py) from O*NET 31.0 (`tasks.csv` + `dwa_stats.csv` + `occupations.csv`) using Project 90's strict digital-repetitive and deterministic-verifier eligibility filter.

## Attribution & License

This product includes information from O*NET 31.0 Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA). Used under the CC BY 4.0 license. O*NET® is a trademark of USDOL/ETA.

## Eligibility Funnel

- **Total O*NET 31.0 task statements:** `18,838` across `911` occupations in Work Context frame
- **Excluded — Occupation profile (`computers_im < 2.8`, `physical_im >= 3.6`, or `handling_im >= 3.6`):** `7,733`
- **Excluded — Physical General Work Activity (GWA):** `934`
- **Excluded — Interpersonal / management / teaching / care GWAs:** `1,642`
- **Excluded — Physical, clinical hands-on, live presentation, or negotiation wording:** `1,309`
- **Excluded — Too short / underspecified (`< 22` chars):** `15`
- **Excluded — Lacks explicit bounded digital action or concrete verifiable artifact:** `4,630`
- **Excluded — Exact & near-duplicate task/title clusters:** `263`
- **Admitted O*NET 31.0 P-vs-NP tasks written to `registry/domains/onet-*.json`:** **`2,312`**

## Shard Breakdown

| Shard File | Tasks |
| --- | ---: |
| `registry/domains/onet-comms-sales-ops.json` | 222 |
| `registry/domains/onet-engineering-science.json` | 525 |
| `registry/domains/onet-finance-biz.json` | 317 |
| `registry/domains/onet-health-edu-legal.json` | 245 |
| `registry/domains/onet-mgmt-admin.json` | 261 |
| `registry/domains/onet-office-clerical.json` | 294 |
| `registry/domains/onet-tech-security.json` | 293 |
| `registry/domains/onet-trades-logistics.json` | 155 |

## Top SOC Major Groups Admitted

| SOC-2 | Tasks |
| --- | ---: |
| `13-0000` | 317 |
| `17-0000` | 314 |
| `43-0000` | 294 |
| `15-0000` | 293 |
| `11-0000` | 261 |
| `19-0000` | 211 |
| `29-0000` | 110 |
| `27-0000` | 87 |
| `41-0000` | 76 |
| `51-0000` | 60 |
| `25-0000` | 52 |
| `53-0000` | 41 |
| `33-0000` | 38 |
| `21-0000` | 35 |
| `23-0000` | 27 |
| `49-0000` | 27 |
| `31-0000` | 21 |
| `39-0000` | 21 |
| `47-0000` | 14 |
| `45-0000` | 13 |

## Domain Mapping Breakdown

| P90 Domain | Admitted O*NET Tasks |
| --- | ---: |
| `science-gis-engineering` | 416 |
| `business-ops` | 201 |
| `accounting-bookkeeping` | 162 |
| `finance-accounting` | 160 |
| `data-sql-analytics` | 139 |
| `supply-chain-logistics` | 123 |
| `healthcare-bio-lab` | 114 |
| `manufacturing-qa-cad` | 111 |
| `security-compliance` | 94 |
| `office-spreadsheets-docs` | 87 |
| `code-maint` | 66 |
| `sales-revops-crm` | 65 |
| `insurance-actuarial-claims` | 64 |
| `content-docs` | 55 |
| `architecture-engineering` | 49 |
| `education-study` | 42 |
| `construction-trades` | 41 |
| `public-admin-gov` | 38 |
| `social-services-admin` | 35 |
| `customer-support-cx` | 35 |
| `media-video-audio-pub` | 32 |
| `legal-admin` | 27 |
| `laboratory-clinical-data` | 26 |
| `cloud-infra-net` | 25 |
| `qa-testing-release` | 23 |
| `email-ops` | 19 |
| `web-frontend-ui` | 15 |
| `hr-recruiting-ops` | 14 |
| `agriculture-env-ops` | 13 |
| `real-estate-property` | 11 |
| `library-archival` | 10 |
