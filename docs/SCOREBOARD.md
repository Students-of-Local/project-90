# Project 90 Scoreboard

> Auto-generated from checked-in blind held-out results in [`results/`](../results) via `p90 scoreboard --write`. Never edit by hand.

> **Architecture:** 90% of repetitive work belongs on a 1.1 GB local stack: <=3B model for routing & extraction, audited deterministic code for exact execution, zero-failure CI gates before merge.

## Progress Toward the 90%

- **Status:** P90 Certified: 11,023 canonical workflows packaged & verified (623 skills) · 27 awaiting tests
- **Cataloged repetitive tasks:** 11,050 across 76 domains ([`registry/tasks.json`](../registry/tasks.json) + [`registry/domains/`](../registry/domains))
- **Verified skills (Zero-Failure Release Bar):** 623
- **Unique blind held-out cases (certified skills):** 25,295
- **Multi-seed gate runs (3 seeds per skill at temp=0):** 75,885 (0 failures on held-out gates)
- **Release bar:** `<= 3B` local model + audited deterministic scripts, blind `heldout.jsonl`, **0 failures on held-out gates** across all seeds (1 failure blocks merge).

## Benchmark Tier Split

| Tier | Certified Skills | Canonical Workflows Packaged & Verified | Unique Held-Out Cases | Multi-Seed Gate Runs (3 seeds @ temp=0) | Held-Out Gate Failures |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Tier 1: Unstructured / Messy-Input Extraction Skills** | 487 | 8,695 | 19,259 | 57,777 | 0 |
| **Tier 2: Deterministic Routed Tool Suites** | 136 | 2,328 | 6,036 | 18,108 | 0 |
| **Total Monorepo Certified** | **623** | **11,023** | **25,295** | **75,885** | **0** |

## Held-Out A/B Results (Bare vs. Distilled)

### Tier 1: Unstructured / Messy-Input Extraction Skills

Inputs are messy/unstructured text (diffs, invoices, logs, notes, policies) without a top-level route giveaway. The `<= 3B` model extracts structured fields before audited deterministic scripts (`render.py`/`check.py`) format and verify the result.

| Skill | Domain | Student Model | Size | Unique Cases | Seeds | Bare (Held-out) | Distilled (Held-out) | Delta | Gate Failures | Avg Attempts | Speed | Release Gate |
| --- | --- | --- | --- | ---: | ---: | --- | --- | --- | ---: | ---: | --- | --- |
| `ab-test-stats-card` | `data-sql-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 115.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `academic-bibliography-manage` | `academic-research-writing` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 86.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `academic-citation-format` | `academic-research-writing` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 43 | 3 | 3/129 (2.3%) | 129/129 (100.0%) | +97.7 pp (vs bare+schema) | 0 | 1.02 | 112.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `academic-grammar-mechanics-lint` | `academic-research-writing` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 32 | 3 | 0/96 (0.0%) | 96/96 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.02 | 69.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `access-log-bot-cluster` | `devops-security` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.02 | 27.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `address-parse` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 100 | 3 | 0/300 (0.0%) | 300/300 (100.0%) | +92.3 pp (vs bare+schema) | 0 | 1.00 | 78.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `agenda-to-minutes-diff` | `comms-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 1/123 (0.8%) | 123/123 (100.0%) | +91.1 pp (vs bare+schema) | 0 | 1.00 | 95.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `alt-text-captions` | `content-docs` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.02 | 88.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `api-token-cost-estimator` | `ml-ai-local-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 39 | 3 | 0/117 (0.0%) | 117/117 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 123.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `app-store-aso-lint` | `marketing-seo-growth` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 210.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `apt-pin-preferences-gen` | `desktop-os-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 175.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `aquarium-dosing-water-calc` | `creative-hobbies-music` | `lfm-3-1.7b` | - | 41 | 3 | 22/123 (17.9%) | 123/123 (100.0%) | +79.7 pp (vs bare+schema) | 0 | 1.00 | 240.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `archive-listing-index` | `data-organization` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.9 pp (vs bare+schema) | 0 | 1.00 | 83.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `aria-form-upgrade` | `code-maint` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 46 | 3 | 1/138 (0.7%) | 138/138 (100.0%) | +94.2 pp (vs bare+schema) | 0 | 1.00 | 122.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `assignment-rubric-gap-check` | `education-study` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 21.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `astronomy-obs-window-ics` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 6/123 (4.9%) | 123/123 (100.0%) | +92.7 pp (vs bare+schema) | 0 | 1.00 | 55.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `autoscaling-hpa-bounds` | `cloud-infra-net` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +85.4 pp (vs bare+schema) | 0 | 1.05 | 54.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `aws-kms-key-policy-lint` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +94.3 pp (vs bare+schema) | 0 | 1.00 | 362.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `backup-321-rule-audit` | `home-iot-local` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +92.7 pp (vs bare+schema) | 0 | 1.00 | 223.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `barbell-plate-loading` | `sports-hobbies-personal-life` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 24.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `bates-stamp-index-plan` | `legal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.02 | 170.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `benefits-plan-compare` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 30.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `bibtex-from-crossref` | `library-archival` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +94.3 pp (vs bare+schema) | 0 | 1.02 | 82.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `bill-due-tracker` | `personal-finance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 102.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `ble-gatt-profile-lint` | `embedded-firmware-hw` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.8 pp (vs bare+schema) | 0 | 1.00 | 102.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `branch-name-gen` | `dev-git` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12 | 3 | 0/36 (0.0%) | 36/36 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 89.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `brief-clarifier-griller` | `interaction` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | +94.4 pp (vs bare+schema) | 0 | 2.33 | 179.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `bug-duplicate-link` | `customer-support-cx` | `lfm-3-1.7b` | - | 41 | 3 | 25/123 (20.3%) | 123/123 (100.0%) | +77.2 pp (vs bare+schema) | 0 | 1.00 | 225.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `calendar-ics` | `personal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.02 | 43.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `calibration-due-schedule` | `manufacturing-qa-cad` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 1/120 (0.8%) | 120/120 (100.0%) | +94.2 pp (vs bare+schema) | 0 | 1.03 | 66.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `cap-table-dilution-check` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.9 pp (vs bare+schema) | 0 | 1.00 | 126.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `carrier-rate-compare` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 20 | 3 | 0/60 (0.0%) | 60/60 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 58.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `cell-count-hemocytometer` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.8 pp (vs bare+schema) | 0 | 1.00 | 117.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `changelog-entry` | `dev-git` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 5/123 (4.1%) | 123/123 (100.0%) | +82.1 pp (vs bare+schema) | 0 | 1.06 | 63.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `charitable-bunching-calc` | `personal-finance` | `lfm-3-1.7b` | - | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.05 | 225.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `chart-builder` | `data-viz` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 54/54 (100.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.15 | 86.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `chmod-symbolic-calc` | `devops-sysadmin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12 | 3 | 0/36 (0.0%) | 36/36 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 92.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `cidr-subnet-calc` | `formats-interop-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.15 | 173.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `citation-normalize` | `education-study` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +89.4 pp (vs bare+schema) | 0 | 1.00 | 81.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `class-schedule-credit-check` | `education-study` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 38 | 3 | 6/114 (5.3%) | 114/114 (100.0%) | +89.5 pp (vs bare+schema) | 0 | 1.00 | 53.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `cld-devops-sec-ext-a` | `p90-10k-cloud-devops-sec` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +80.8 pp (vs bare+schema) | 0 | 1.05 | 77.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `conventional-commit` | `dev-git` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 10 | 3 | 0/30 (0.0%) | 30/30 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.07 | 76.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `cookie-banner-consent-map` | `web-frontend-ui` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 30.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `cpq-quote-discount-check` | `sales-revops-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +76.4 pp (vs bare+schema) | 0 | 1.00 | 37.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `crm-lead-qualify` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 12 | 3 | 0/36 (0.0%) | 36/36 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 225.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `cron-builder` | `devops-sysadmin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +94.3 pp (vs bare+schema) | 0 | 1.00 | 81.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `cron-schedule-audit` | `devops-sysadmin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 40.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `csv-table-normalize` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 16 | 3 | 0/48 (0.0%) | 48/48 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 112.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `customs-commercial-inv` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 130.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-crm-retention-suite-a` | `p90-10k-commerce-cx-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +88.3 pp (vs bare+schema) | 0 | 1.10 | 168.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-dup-charge-refund-detect` | `customer-support-cx` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 8/123 (6.5%) | 123/123 (100.0%) | +88.6 pp (vs bare+schema) | 0 | 1.00 | 109.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-partner-app-cert-gate` | `product-pm-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 20 | 3 | 0/60 (0.0%) | 60/60 (100.0%) | +90.0 pp (vs bare+schema) | 0 | 1.00 | 87.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-plan-downgrade-credit-calc` | `customer-support-cx` | `lfm-3-1.7b` | - | 41 | 3 | 21/123 (17.1%) | 123/123 (100.0%) | +82.1 pp (vs bare+schema) | 0 | 1.00 | 228.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-release-train-freeze-ics` | `product-pm-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 5/123 (4.1%) | 123/123 (100.0%) | +88.6 pp (vs bare+schema) | 0 | 1.04 | 130.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-renewal-ryg-audit-check` | `sales-revops-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +98.4 pp (vs bare+schema) | 0 | 1.00 | 61.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-sub-box-cutoff-bill-calc` | `ecommerce-retail` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 42 | 3 | 0/126 (0.0%) | 126/126 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.01 | 83.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-vip-entitlement-route` | `customer-support-cx` | `lfm-3-1.7b` | - | 41 | 3 | 33/123 (26.8%) | 123/123 (100.0%) | +69.9 pp (vs bare+schema) | 0 | 1.00 | 245.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `datetime-normalize` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 17 | 3 | 17/51 (33.3%) | 51/51 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.65 | 30.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `doc-template-generate` | `content-docs` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 55.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `editorial-chart-spec` | `data-viz` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 111.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-ap-early-term-buyout-calc` | `accounting-bookkeeping` | `lfm-3-1.7b` | - | 41 | 3 | 10/123 (8.1%) | 123/123 (100.0%) | +90.2 pp (vs bare+schema) | 0 | 1.00 | 230.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-ar-lockbox-cash-app-match` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 30 | 3 | 0/90 (0.0%) | 90/90 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 80.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-ar-multi-rate-tax-refund` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 38 | 3 | 0/114 (0.0%) | 114/114 (100.0%) | +89.5 pp (vs bare+schema) | 0 | 1.03 | 102.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-ar-retro-volume-rebate-ar` | `accounting-bookkeeping` | `lfm-3-1.7b` | - | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.03 | 218.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-fpa-bank-nim-efficiency-tier1` | `finance-accounting` | `lfm-3-1.7b` | - | 41 | 3 | 6/123 (4.9%) | 123/123 (100.0%) | +99.2 pp (vs bare+schema) | 0 | 1.00 | 231.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-gl-accrued-payroll-split` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.02 | 31.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-gl-fifo-lifo-wavg-costing` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 61.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-tax-sales-fips-multi-layer` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 45 | 3 | 0/135 (0.0%) | 135/135 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.01 | 43.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `font-license-audit` | `maker-media` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +91.1 pp (vs bare+schema) | 0 | 1.00 | 81.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-edu-latex-ref-cite-lint` | `education-study` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 32 | 3 | 0/96 (0.0%) | 96/96 (100.0%) | +89.6 pp (vs bare+schema) | 0 | 1.06 | 197.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-edu-phd-stipend-tuition-tie` | `education-study` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.02 | 15.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-ins-premium-finance-pfa-calc` | `insurance-actuarial-claims` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 278.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-ins-shock-loss-layer-cap` | `insurance-actuarial-claims` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 32 | 3 | 0/96 (0.0%) | 96/96 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 113.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-np-501h-lobbying-cap-math` | `nonprofit-church-civic` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.05 | 24.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-pub-foodtruck-health-fire-qa` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 1/120 (0.8%) | 120/120 (100.0%) | +91.7 pp (vs bare+schema) | 0 | 1.02 | 62.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-pub-liquor-license-proximity` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 253.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-pub-park-field-permit-book` | `public-admin-gov` | `lfm-3-1.7b` | - | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.01 | 227.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-re-1031-exchange-boot-dates` | `real-estate-property` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 18.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-re-prepaid-perdiem-interest` | `real-estate-property` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 41.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-trv-5k-race-bib-corral-assign` | `travel-hospitality-events` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.09 | 39.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-trv-conf-room-turn-av-buffer` | `travel-hospitality-events` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.10 | 21.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-trv-expense-3way-pnr-folio` | `travel-hospitality-events` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.07 | 48.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-trv-hackathon-team-track-fit` | `travel-hospitality-events` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.06 | 15.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-trv-pov-mileage-vs-rental` | `travel-hospitality-events` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.19 | 16.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `grade-calculator` | `education-study` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 345.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `hotel-folio-perdiem-audit` | `travel-hospitality-events` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 5/123 (4.1%) | 123/123 (100.0%) | +77.2 pp (vs bare+schema) | 0 | 1.00 | 145.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-401k-415c-annual-additions` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +94.2 pp (vs bare+schema) | 0 | 1.00 | 163.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-403b-15yr-catchup-calc` | `social-services-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.9 pp (vs bare+schema) | 0 | 1.00 | 114.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-aca-4980h-98pct-exempt-cert` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 40.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-analytics-sick-day-cluster` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 3/123 (2.4%) | 123/123 (100.0%) | +98.4 pp (vs bare+schema) | 0 | 1.00 | 125.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-biz-parallel-payroll-cutover` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.05 | 108.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-deduct-arrears-recovery-cap` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.20 | 19.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-flsa-ak-co-daily-overtime` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.02 | 15.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-flsa-retro-raise-ot-recalc` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 15.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-garnish-state-stricter-caps` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.00 | 78.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-immig-itar-ear-deemed-export` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.05 | 24.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-jd-wa-epoa-benefits-lint` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.18 | 21.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-offer-relocation-grossup` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | +98.3 pp (vs bare+schema) | 0 | 1.03 | 360.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-offer-zero-template-tokens` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.05 | 84.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-people-ops-admin-suite-a` | `p90-10k-hr-people-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +94.2 pp (vs bare+schema) | 0 | 1.10 | 70.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-people-ops-ext-a` | `p90-10k-hr-people-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.06 | 185.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-resume-cover-letter-claims` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 3/123 (2.4%) | 123/123 (100.0%) | +94.3 pp (vs bare+schema) | 0 | 1.00 | 124.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-sep-fsa-underspent-cobra` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 33.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-soc-eldercare-24x7-rn-floor` | `social-services-admin` | `lfm-3-1.7b` | - | 41 | 3 | 18/123 (14.6%) | 123/123 (100.0%) | +91.9 pp (vs bare+schema) | 0 | 1.02 | 246.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-soc-transit-fta-drug-pool-50` | `social-services-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 6/123 (4.9%) | 123/123 (100.0%) | +95.9 pp (vs bare+schema) | 0 | 1.02 | 139.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-timecard-24h-sleep-exclusion` | `social-services-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.05 | 20.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `ics-calendar-event-build` | `office-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 99.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `inventory-rop-eoq-calc` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 55.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `invoice-extract` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 10 | 3 | 12/30 (40.0%) | 30/30 (100.0%) | +60.0 pp | 0 | 1.20 | 72.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `json-card-extract` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 14 | 3 | 39/42 (92.9%) | 42/42 (100.0%) | +7.1 pp | 0 | 1.00 | 34.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `json-repair-validate` | `data-config` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 16 | 3 | 48/48 (100.0%) | 48/48 (100.0%) | +0.0 pp | 0 | 1.12 | 31.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `junit-flaky-test-rollup` | `qa-testing-release` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +90.2 pp (vs bare+schema) | 0 | 1.00 | 18.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `k8s-networkpolicy-gen` | `cloud-infra-net` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.01 | 49.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-api-openapi-auth-coverage` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 34.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-brief-caption-cos-parity` | `legal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +78.3 pp (vs bare+schema) | 0 | 1.02 | 99.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-c2pa-content-cred-verify` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 126.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-compliance-ext-a` | `p90-10k-legal-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +88.3 pp (vs bare+schema) | 0 | 1.00 | 123.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-dpia-trigger-screener` | `legal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 3/120 (2.5%) | 120/120 (100.0%) | +95.8 pp (vs bare+schema) | 0 | 1.00 | 72.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-fdic-call-report-tieout` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +99.2 pp (vs bare+schema) | 0 | 1.00 | 88.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-fema-pa-project-worksheet` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.8 pp (vs bare+schema) | 0 | 1.02 | 84.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-gov-trademark-anti-spoof` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +90.2 pp (vs bare+schema) | 0 | 1.00 | 141.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-llc-waterfall-distrib` | `legal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +86.7 pp (vs bare+schema) | 0 | 1.05 | 79.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-oem-royalty-schedule` | `legal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +88.3 pp (vs bare+schema) | 0 | 1.00 | 80.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-oss-notice-spdx-parity` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +92.7 pp (vs bare+schema) | 0 | 1.07 | 92.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-payment-terms-deviation` | `legal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +87.5 pp (vs bare+schema) | 0 | 1.02 | 75.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-pci-asv-quarterly-scan` | `legal-compliance-security` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 24.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-prompt-payment-interest` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +81.7 pp (vs bare+schema) | 0 | 1.00 | 183.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-sec-proxy-cyber-item1c-qa` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 101.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-small-claims-cap-venue` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.8 pp (vs bare+schema) | 0 | 1.00 | 59.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-source-escrow-triggers` | `legal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +84.2 pp (vs bare+schema) | 0 | 1.00 | 43.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-subpoena-cloud-tenant-audit` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +91.1 pp (vs bare+schema) | 0 | 1.00 | 93.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-subpoena-request-matrix` | `legal-admin` | `lfm-3-1.7b` | - | 41 | 3 | 16/123 (13.0%) | 123/123 (100.0%) | +87.0 pp (vs bare+schema) | 0 | 1.00 | 245.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-ufcmjra-apostille-checklist` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 2/123 (1.6%) | 123/123 (100.0%) | +87.8 pp (vs bare+schema) | 0 | 1.00 | 97.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `loan-amortization-calc` | `personal-finance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 81.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-bloodbank-isbt128-barcode-parse` | `laboratory-clinical-data` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +92.7 pp (vs bare+schema) | 0 | 1.02 | 67.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-caqh-provider-id-npi-link-audit` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 25.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-ccda-schematron-error-triage` | `laboratory-clinical-data` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 3/120 (2.5%) | 120/120 (100.0%) | +81.7 pp (vs bare+schema) | 0 | 1.01 | 86.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-cms-hcc-risk-score-calc` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.8 pp (vs bare+schema) | 0 | 1.00 | 101.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-cpt-addon-plus-orphan-check` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 26.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-cpt-em-new-vs-established-3yr` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.02 | 61.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-fhir-conceptmap-translate-check` | `laboratory-clinical-data` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.02 | 91.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-fhir-r4-to-r5-resource-diff` | `laboratory-clinical-data` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 2/120 (1.7%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.02 | 83.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-hipaa-roi-authorization-lint` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.00 | 77.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-hospice-noe-5day-timely-calc` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 3/120 (2.5%) | 120/120 (100.0%) | +91.7 pp (vs bare+schema) | 0 | 1.00 | 78.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-ihe-pix-pdq-iti-trace-match` | `laboratory-clinical-data` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +87.5 pp (vs bare+schema) | 0 | 1.00 | 53.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-lab-clia-pt-sdi-80pct-eval` | `laboratory-clinical-data` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 46 | 3 | 4/138 (2.9%) | 138/138 (100.0%) | +93.5 pp (vs bare+schema) | 0 | 1.00 | 105.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-ngs-undetermined-barcode-audit` | `laboratory-clinical-data` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 5/123 (4.1%) | 123/123 (100.0%) | +85.4 pp (vs bare+schema) | 0 | 1.00 | 115.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-ub04-fl76-79-provider-npi` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 3/123 (2.4%) | 123/123 (100.0%) | +87.8 pp (vs bare+schema) | 0 | 1.01 | 144.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-uscdi-v4-data-class-compliance` | `laboratory-clinical-data` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 1/123 (0.8%) | 123/123 (100.0%) | +82.1 pp (vs bare+schema) | 0 | 1.00 | 64.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `meeting-tz-overlap-grid` | `office-spreadsheets-docs` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 125.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-baba-buy-america-cost-pct` | `construction-trades` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.00 | 107.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-cmu-masonry-mortar-grout-qty` | `construction-trades` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +96.8 pp (vs bare+schema) | 0 | 1.03 | 129.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-cryo-tank-boiloff-bor-calc` | `architecture-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 87.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-dpp-recycled-mass-balance` | `manufacturing-qa-cad` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +98.4 pp (vs bare+schema) | 0 | 1.00 | 102.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-drip-tape-lateral-eu-check` | `agriculture-env-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.04 | 67.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-edi-846-inventory-advice` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 20 | 3 | 0/60 (0.0%) | 60/60 (100.0%) | +90.0 pp (vs bare+schema) | 0 | 1.00 | 114.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-firewise-defensible-space-qa` | `agriculture-env-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.05 | 101.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-horizontal-circular-curve` | `architecture-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.05 | 25.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-lcl-wm-revenue-ton-audit` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +96.8 pp (vs bare+schema) | 0 | 1.00 | 136.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-nec3005-trench-cover-depth` | `construction-trades` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 3/120 (2.5%) | 120/120 (100.0%) | +90.8 pp (vs bare+schema) | 0 | 1.00 | 117.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-niosh-lifting-rwl-li-calc` | `manufacturing-qa-cad` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.06 | 19.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-poultry-house-nh3-water-feed` | `agriculture-env-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 3/120 (2.5%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.00 | 36.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-smacna-duct-gauge-hanger-bom` | `construction-trades` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 1/120 (0.8%) | 120/120 (100.0%) | +87.5 pp (vs bare+schema) | 0 | 1.02 | 30.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-spcc-secondary-containment` | `agriculture-env-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 42 | 3 | 0/126 (0.0%) | 126/126 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.02 | 94.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-wire-harness-cut-crimp-bom` | `manufacturing-qa-cad` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.04 | 99.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-data-std-07` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.0 pp (vs bare+schema) | 0 | 1.10 | 17.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-data-std-10` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.0 pp (vs bare+schema) | 0 | 1.02 | 226.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-fin-tax-01` | `p90-10k-finance-tax-acct` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.08 | 28.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-general-ops-02` | `p90-10k-hr-people-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 3/120 (2.5%) | 120/120 (100.0%) | +88.3 pp (vs bare+schema) | 0 | 1.18 | 170.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-general-ops-03` | `p90-10k-logistics-mfg-qa` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.14 | 24.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-general-ops-06` | `onet-engineering-science` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +87.5 pp (vs bare+schema) | 0 | 1.02 | 224.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-general-ops-07` | `onet-engineering-science` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.22 | 69.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-general-ops-23` | `multimodal-audio` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +87.5 pp (vs bare+schema) | 0 | 1.07 | 113.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-general-ops-26` | `qa-testing-product-pm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.02 | 26.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-health-adm-01` | `p90-10k-healthcare-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.02 | 111.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-health-adm-03` | `p90-10k-healthcare-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.05 | 136.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-legal-comp-04` | `p90-10k-legal-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.48 | 19.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-office-ops-01` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 5/120 (4.2%) | 120/120 (100.0%) | +85.8 pp (vs bare+schema) | 0 | 1.06 | 68.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-office-ops-05` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.8 pp (vs bare+schema) | 0 | 1.07 | 134.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-prop-gov-01` | `p90-10k-property-ins-edu-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.23 | 55.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-prop-gov-02` | `p90-10k-property-ins-edu-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.00 | 108.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-prop-gov-04` | `p90-10k-property-ins-edu-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.02 | 121.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-prop-gov-05` | `p90-10k-property-ins-edu-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.05 | 225.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-sw-dev-02` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.69 | 165.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n90-sw-dev-07` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.02 | 101.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-cloud-sec-01` | `p90-10k-cloud-devops-sec` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.12 | 220.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-cloud-sec-03` | `cloud-security` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +88.3 pp (vs bare+schema) | 0 | 1.40 | 182.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-cx-crm-01` | `p90-10k-commerce-cx-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.01 | 73.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-cx-crm-03` | `customer-growth` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.27 | 97.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-cx-crm-04` | `p90-10k-property-ins-edu-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.06 | 30.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-general-ops-12` | `science-gis-legal-deep` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.10 | 26.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-health-adm-04` | `p90-10k-healthcare-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +94.2 pp (vs bare+schema) | 0 | 1.10 | 22.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-hr-ops-03` | `p90-10k-hr-people-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.05 | 16.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-hr-ops-07` | `p90-10k-hr-people-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +98.3 pp (vs bare+schema) | 0 | 1.07 | 31.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-legal-comp-05` | `legal-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +87.5 pp (vs bare+schema) | 0 | 1.06 | 60.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-mfg-qa-01` | `manufacturing-qa` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.02 | 208.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-sw-dev-08` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.02 | 124.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n91-sw-dev-09` | `software-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.07 | 88.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-cloud-sec-01` | `p90-10k-cloud-devops-sec` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 29.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-cx-crm-02` | `customer-growth` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.8 pp (vs bare+schema) | 0 | 1.24 | 67.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-general-ops-01` | `general-operations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.18 | 27.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-general-ops-06` | `onet-health-edu-legal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +85.0 pp (vs bare+schema) | 0 | 1.02 | 150.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-general-ops-08` | `ml-sales-marketing` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.05 | 93.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-general-ops-18` | `industrial-trades-food` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +87.5 pp (vs bare+schema) | 0 | 1.12 | 200.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-health-adm-03` | `p90-10k-healthcare-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.0 pp (vs bare+schema) | 0 | 1.11 | 66.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-hr-ops-01` | `human-resources` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.8 pp (vs bare+schema) | 0 | 1.25 | 70.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-hr-ops-05` | `human-resources` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.13 | 35.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-mfg-qa-01` | `p90-10k-logistics-mfg-qa` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 29.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-mfg-qa-04` | `p90-10k-logistics-mfg-qa` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.07 | 54.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-office-ops-02` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 71.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-office-ops-03` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.8 pp (vs bare+schema) | 0 | 1.12 | 32.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-office-ops-04` | `office-operations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +87.5 pp (vs bare+schema) | 0 | 1.08 | 68.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-office-ops-05` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +75.0 pp (vs bare+schema) | 0 | 1.10 | 72.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-office-ops-06` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 75.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-office-ops-07` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.02 | 170.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-prop-gov-02` | `p90-10k-property-ins-edu-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 20.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `n92-sw-dev-06` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.06 | 47.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-data-std-02` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.8 pp (vs bare+schema) | 0 | 1.11 | 55.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-data-std-07` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.27 | 37.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-data-std-11` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +72.5 pp (vs bare+schema) | 0 | 1.14 | 58.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-health-adm-01` | `p90-10k-healthcare-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +98.3 pp (vs bare+schema) | 0 | 1.12 | 219.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-health-adm-02` | `p90-10k-healthcare-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +82.5 pp (vs bare+schema) | 0 | 1.05 | 53.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-health-adm-03` | `p90-10k-healthcare-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 89.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-health-adm-04` | `p90-10k-healthcare-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +99.2 pp (vs bare+schema) | 0 | 1.02 | 94.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-hr-ops-01` | `p90-10k-hr-people-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +93.3 pp (vs bare+schema) | 0 | 1.20 | 60.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-hr-ops-03` | `p90-10k-hr-people-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.8 pp (vs bare+schema) | 0 | 1.00 | 228.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-legal-comp-01` | `p90-10k-legal-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 77.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-legal-comp-02` | `p90-10k-legal-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.0 pp (vs bare+schema) | 0 | 1.02 | 165.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-legal-comp-03` | `p90-10k-legal-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +94.2 pp (vs bare+schema) | 0 | 1.10 | 215.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-legal-comp-04` | `p90-10k-legal-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +86.7 pp (vs bare+schema) | 0 | 1.13 | 33.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-sw-dev-01` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.30 | 141.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-sw-dev-02` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +77.5 pp (vs bare+schema) | 0 | 1.27 | 227.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-sw-dev-04` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.0 pp (vs bare+schema) | 0 | 1.00 | 182.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n93-sw-dev-05` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.35 | 221.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-cloud-sec-01` | `p90-10k-cloud-security` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +91.7 pp (vs bare+schema) | 0 | 1.12 | 87.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-cloud-sec-02` | `p90-10k-cloud-security` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.10 | 28.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-cloud-sec-03` | `p90-10k-cloud-security` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.06 | 62.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-data-std-01` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.8 pp (vs bare+schema) | 0 | 1.10 | 55.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-data-std-02` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.11 | 88.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-data-std-03` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +77.5 pp (vs bare+schema) | 0 | 1.12 | 107.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-data-std-04` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +94.2 pp (vs bare+schema) | 0 | 1.17 | 107.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-data-std-05` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.19 | 77.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-data-std-06` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.0 pp (vs bare+schema) | 0 | 1.02 | 38.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-data-std-07` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.10 | 74.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-data-std-08` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +86.7 pp (vs bare+schema) | 0 | 1.07 | 18.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-data-std-09` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.21 | 120.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-data-std-10` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +86.7 pp (vs bare+schema) | 0 | 1.14 | 121.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-data-std-11` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +72.5 pp (vs bare+schema) | 0 | 1.15 | 51.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-data-std-12` | `p90-10k-data-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +85.8 pp (vs bare+schema) | 0 | 1.14 | 25.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-01` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +96.7 pp (vs bare+schema) | 0 | 1.31 | 34.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-02` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +91.7 pp (vs bare+schema) | 0 | 1.15 | 24.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-03` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.06 | 47.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-04` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.18 | 232.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-05` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.8 pp (vs bare+schema) | 0 | 1.22 | 38.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-06` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.18 | 37.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-07` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.8 pp (vs bare+schema) | 0 | 1.15 | 40.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-08` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.8 pp (vs bare+schema) | 0 | 1.08 | 43.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-09` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.22 | 32.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-10` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.18 | 24.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-11` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.17 | 23.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-12` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.05 | 18.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-13` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.36 | 21.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-14` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.09 | 63.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-15` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.02 | 61.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-16` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.25 | 24.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-17` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +99.2 pp (vs bare+schema) | 0 | 1.10 | 50.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-general-ops-18` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +85.8 pp (vs bare+schema) | 0 | 1.18 | 48.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-health-adm-01` | `p90-10k-health-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.0 pp (vs bare+schema) | 0 | 1.07 | 228.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-mfg-qa-01` | `p90-10k-mfg-supply` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +91.7 pp (vs bare+schema) | 0 | 1.10 | 21.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-mfg-qa-02` | `p90-10k-mfg-supply` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +96.7 pp (vs bare+schema) | 0 | 1.00 | 19.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-mixed-01` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.0 pp (vs bare+schema) | 0 | 1.02 | 153.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-mixed-02` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.02 | 36.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-mixed-03` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.8 pp (vs bare+schema) | 0 | 1.02 | 18.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-mixed-04` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 38 | 3 | 0/114 (0.0%) | 114/114 (100.0%) | +82.5 pp (vs bare+schema) | 0 | 1.20 | 18.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-office-ops-01` | `p90-10k-office-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.32 | 12.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-office-ops-02` | `p90-10k-office-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.18 | 11.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-sw-dev-01` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +90.8 pp (vs bare+schema) | 0 | 1.20 | 31.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-sw-dev-02` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.20 | 24.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-sw-dev-03` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +89.2 pp (vs bare+schema) | 0 | 1.05 | 28.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-sw-dev-04` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +89.2 pp (vs bare+schema) | 0 | 1.07 | 61.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-sw-dev-05` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +99.2 pp (vs bare+schema) | 0 | 1.09 | 56.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `n94-sw-dev-06` | `p90-10k-software-dev` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.32 | 36.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n95-audio-01` | `audio-omni` | `LFM3-Omni-2B-GGUF:Q4_K_M` | 1.09 GB | 22 | 3 | 0/66 (0.0%) | 66/66 (100.0%) | +81.8 pp (vs bare+schema) | 0 | 1.00 | 84.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n95-maker-media-01` | `maker-media` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 12 | 3 | 0/36 (0.0%) | 36/36 (100.0%) | +66.7 pp (vs bare+schema) | 0 | 1.00 | 29.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n95-text-cleanup-01` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 34 | 3 | 0/102 (0.0%) | 102/102 (100.0%) | +86.3 pp (vs bare+schema) | 0 | 1.03 | 29.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `n95-text-cleanup-02` | `p90-10k-general-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 34 | 3 | 0/102 (0.0%) | 102/102 (100.0%) | +91.2 pp (vs bare+schema) | 0 | 1.18 | 20.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `n95-vl-03` | `multimodal-vl` | `LFM3-VL-2B-GGUF:Q4_K_M` | 1.09 GB | 16 | 3 | 3/48 (6.2%) | 48/48 (100.0%) | +75.0 pp (vs bare+schema) | 0 | 1.06 | 28.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `n95-vl-04` | `p90-10k-multimodal-vl` | `LFM3-VL-2B-GGUF:Q4_K_M` | 1.09 GB | 15 | 3 | 0/45 (0.0%) | 45/45 (100.0%) | +86.7 pp (vs bare+schema) | 0 | 1.07 | 19.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `n95-vl-05` | `multimodal-vl` | `LFM3-VL-2B-GGUF:Q4_K_M` | 1.09 GB | 15 | 3 | 0/45 (0.0%) | 45/45 (100.0%) | +86.7 pp (vs bare+schema) | 0 | 1.13 | 27.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-1009-evaluate-instructor-performance-effectiveness-trai` | `business-ops` | `lfm-3-1.7b` | - | 40 | 3 | 13/120 (10.8%) | 120/120 (100.0%) | +86.7 pp (vs bare+schema) | 0 | 1.00 | 239.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-10600-write-specified-flight-records-flight` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.9 pp (vs bare+schema) | 0 | 1.05 | 171.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-10848-review-evaluate-applications-registration-product` | `security-compliance` | `lfm-3-1.7b` | - | 41 | 3 | 1/123 (0.8%) | 123/123 (100.0%) | +98.4 pp (vs bare+schema) | 0 | 1.02 | 239.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-10907-design-computer-simulations-model-physical` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +98.3 pp (vs bare+schema) | 0 | 1.00 | 212.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-11270-prepare-documents-correspondence-damage-claims` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 17.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-11271-compile-data-records-prepare-periodic` | `email-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 133.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-1151-maintain-review-computerized-manual-records` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 53.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-12305-monitor-record-switchboard-control-board` | `manufacturing-qa-cad` | `lfm-3-1.7b` | - | 41 | 3 | 2/123 (1.6%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 234.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-1270-write-update-maintain-computer-programs` | `data-sql-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 44.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-12882-review-orders-product-types-quantities` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 112.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-13029-read-scripts-consult-production-staff` | `media-video-audio-pub` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 161.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-1364-collect-data-relating-commercial-residential` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 5/120 (4.2%) | 120/120 (100.0%) | +93.3 pp (vs bare+schema) | 0 | 1.01 | 107.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-14671-evaluate-current-emerging-technologies-consider` | `code-maint` | `lfm-3-1.7b` | - | 41 | 3 | 2/123 (1.6%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.03 | 235.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-1482-analyze-test-results-relation-design` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.00 | 49.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-14863-examine-weigh-measure-commodities-poultry` | `agriculture-env-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 97.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-15458-monitor-meters-flow-gauges-real` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +93.5 pp (vs bare+schema) | 0 | 1.01 | 127.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-15613-monitor-study-compliance-protocols-relevant` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 12/120 (10.0%) | 120/120 (100.0%) | +85.8 pp (vs bare+schema) | 0 | 1.01 | 159.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-15669-monitor-financial-operational-performance-individ` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +90.2 pp (vs bare+schema) | 0 | 1.00 | 135.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-15781-review-loss-prevention-exception-reports` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.02 | 142.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-15803-analyze-retail-data-identify-current` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +96.7 pp (vs bare+schema) | 0 | 1.04 | 26.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-15886-develop-maintain-freight-rate-databases` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 124.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-15990-develop-core-analytical-capabilities-model` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 133.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-16129-create-supporting-documentation-metadata-diagrams` | `data-sql-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 213.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-16209-develop-maintain-design-level-documentation` | `code-maint` | `lfm-3-1.7b` | - | 41 | 3 | 3/123 (2.4%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.02 | 234.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-16235-analyze-interpret-disseminate-performance-data` | `data-sql-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 376.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-16286-design-forms-receiving-processing-tracking` | `data-sql-analytics` | `lfm-3-1.7b` | - | 40 | 3 | 18/120 (15.0%) | 120/120 (100.0%) | +95.8 pp (vs bare+schema) | 0 | 1.00 | 234.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-16305-prepare-administrative-technical-statistical-repo` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 4/120 (3.3%) | 120/120 (100.0%) | +91.7 pp (vs bare+schema) | 0 | 1.04 | 122.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-16329-develop-plans-new-water-resources` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.02 | 41.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-16397-design-evaluate-human-human-factors` | `manufacturing-qa-cad` | `lfm-3-1.7b` | - | 41 | 3 | 1/123 (0.8%) | 123/123 (100.0%) | +98.4 pp (vs bare+schema) | 0 | 1.03 | 235.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-16521-debug-robotics-programs` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 16.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-16782-prepare-summary-statistics-regarding-human` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 363.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-16834-evaluate-genetic-data-performing-mathematical` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.00 | 374.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-16993-develop-maintain-geospatial-databases` | `engineering-geospatial` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 17.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-17265-record-athletes-medical-histories-perform` | `healthcare-bio-lab` | `lfm-3-1.7b` | - | 41 | 3 | 1/123 (0.8%) | 123/123 (100.0%) | +96.8 pp (vs bare+schema) | 0 | 1.00 | 235.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-17578-identify-report-safety-concerns-maintain` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 218.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-17908-prepare-bills-lading-statements-shipping` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 102.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-1795-read-material-index-arrange-them` | `content-docs` | `lfm-3-1.7b` | - | 41 | 3 | 11/123 (8.9%) | 123/123 (100.0%) | +88.6 pp (vs bare+schema) | 0 | 1.00 | 254.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-18054-coordinate-efforts-associated-preparation-regulat` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.02 | 159.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-18071-measure-energy-usage-devices-data` | `construction-trades` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 150.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-18287-identify-areas-need-pesticide-treatment` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 1/120 (0.8%) | 120/120 (100.0%) | +95.8 pp (vs bare+schema) | 0 | 1.03 | 131.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-18421-report-patterns-patients-health-conditions` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 379.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-18574-perform-office-duties-ordering-supplies` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 125.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-18984-research-test-new-modified-hardware` | `cloud-infra-net` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +91.9 pp (vs bare+schema) | 0 | 1.00 | 79.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-19572-analyze-pricing-risks-carbon-trading` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 329.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-19755-analyze-climate-data-sets-techniques` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.07 | 83.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-20205-analyze-historical-climate-precipitation-temperat` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.00 | 85.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-20336-interpret-explain-plans-contract-terms` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 3/120 (2.5%) | 120/120 (100.0%) | +95.8 pp (vs bare+schema) | 0 | 1.02 | 134.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-2034-schedule-appointments-patients` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.04 | 65.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-20620-verify-customer-credit-ratings` | `sales-revops-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 114.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-20874-analyze-data-harvester-monitors-develop` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.00 | 55.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-20932-create-design-specifications-provide-instructions` | `manufacturing-qa-cad` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 133.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21014-manage-schedules-set-dates-times` | `office-spreadsheets-docs` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +99.2 pp (vs bare+schema) | 0 | 1.00 | 157.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21317-examine-evaluate-process-loan-applications` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +91.1 pp (vs bare+schema) | 0 | 1.00 | 368.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21332-conduct-site-audits-adherence-safety` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 369.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21439-report-overpayments-underpayments-irregularities` | `insurance-actuarial-claims` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 195.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21449-prepare-reports-evaluations-recommendations-decis` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 45.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21467-identify-project-needs-resources-staff` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 3/120 (2.5%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.00 | 275.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21514-prepare-examine-analyze-accounting-records` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 363.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21644-maintain-review-account-records-updating` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 93.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21655-identify-evaluate-industry-trends-database` | `data-sql-analytics` | `lfm-3-1.7b` | - | 40 | 3 | 14/120 (11.7%) | 120/120 (100.0%) | +88.3 pp (vs bare+schema) | 0 | 1.00 | 235.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21716-design-prepare-graphic-representations-geographic` | `data-sql-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 137.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21754-document-penetration-test-findings` | `qa-testing-release` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 64.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21805-write-technical-summaries-report-findings` | `code-maint` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 65.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-21874-review-employee-safety-programs-adequacy` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 1/120 (0.8%) | 120/120 (100.0%) | +90.8 pp (vs bare+schema) | 0 | 1.01 | 146.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-22063-maintain-accurate-record-batch-record` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 50.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-22170-write-reports-clients-maintain-required` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 4/123 (3.2%) | 123/123 (100.0%) | +85.4 pp (vs bare+schema) | 0 | 1.00 | 110.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-22438-analyze-performance-data-effectiveness-instructio` | `education-study` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +92.7 pp (vs bare+schema) | 0 | 1.00 | 110.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-227-conduct-field-investigations-surveys-impact` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.05 | 25.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-22893-transcribe-medical-reports` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 17.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-23311-prepare-reports-findings-recommendations` | `accounting-bookkeeping` | `lfm-3-1.7b` | - | 41 | 3 | 11/123 (8.9%) | 123/123 (100.0%) | +91.1 pp (vs bare+schema) | 0 | 1.00 | 228.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-23316-transmit-claims-payment-further-investigation` | `insurance-actuarial-claims` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 5/123 (4.1%) | 123/123 (100.0%) | +92.7 pp (vs bare+schema) | 0 | 1.03 | 195.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-23627-compute-costs-labor-production-costs` | `manufacturing-qa-cad` | `lfm-3-1.7b` | - | 41 | 3 | 14/123 (11.4%) | 123/123 (100.0%) | +82.9 pp (vs bare+schema) | 0 | 1.00 | 249.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-2425-read-catalogs-microfiche-viewers-computer` | `sales-revops-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +94.3 pp (vs bare+schema) | 0 | 1.00 | 103.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-2443-prepare-documents-representation-contracts-purchas` | `real-estate-property` | `lfm-3-1.7b` | - | 41 | 3 | 16/123 (13.0%) | 123/123 (100.0%) | +94.3 pp (vs bare+schema) | 0 | 1.00 | 252.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-2511-maintain-inventory-records` | `accounting-bookkeeping` | `lfm-3-1.7b` | - | 41 | 3 | 31/123 (25.2%) | 123/123 (100.0%) | +78.9 pp (vs bare+schema) | 0 | 1.00 | 250.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-2539-track-status-requisitions-contracts-orders` | `customer-support-cx` | `lfm-3-1.7b` | - | 41 | 3 | 28/123 (22.8%) | 123/123 (100.0%) | +78.9 pp (vs bare+schema) | 0 | 1.00 | 246.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-2570-compute-financial-fees-interest-service` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 364.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-2583-charges-services-requested-collect-deposits` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 283.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-2720-monitor-alarm-detect-emergencies-fires` | `office-spreadsheets-docs` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.05 | 38.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-2723-schedule-dispatch-crews-equipment-service` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 115.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-3416-submit-applications-credit-verification-recommenda` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 129.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-3780-examine-legal-data-advisability-defending` | `legal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 378.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-3967-maintain-records-files-revisions` | `content-docs` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 6/123 (4.9%) | 123/123 (100.0%) | +91.1 pp (vs bare+schema) | 0 | 1.00 | 133.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-5202-scope-educational-program-offerings-prepare` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 277.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-5228-review-interpret-government-codes-develop` | `business-ops` | `lfm-3-1.7b` | - | 40 | 3 | 5/120 (4.2%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.00 | 239.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-5303-examine-analyze-tax-assets-liabilities` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 101.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-5339-design-electronic-components-software-products` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.02 | 362.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-730-monitor-insurance-claims-they-settled` | `insurance-actuarial-claims` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.05 | 165.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-7388-design-conduct-evaluate-experimental-operational` | `data-sql-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +92.7 pp (vs bare+schema) | 0 | 1.00 | 100.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-7393-test-verify-hardware-support-peripherals` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 2/123 (1.6%) | 123/123 (100.0%) | +86.2 pp (vs bare+schema) | 0 | 1.00 | 43.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-7533-develop-modify-astronomy-programs-public` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 42 | 3 | 0/126 (0.0%) | 126/126 (100.0%) | +92.9 pp (vs bare+schema) | 0 | 1.00 | 20.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-772-review-legal-publications-perform-database` | `office-spreadsheets-docs` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 89.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-8600-compute-estimate-cash-payroll-transportation` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 21.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-894-maintain-inventory-spare-parts` | `construction-trades` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 3/123 (2.4%) | 123/123 (100.0%) | +89.4 pp (vs bare+schema) | 0 | 1.02 | 87.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-9351-estimate-measure-light-levels-distances` | `content-docs` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 1/123 (0.8%) | 123/123 (100.0%) | +91.1 pp (vs bare+schema) | 0 | 1.00 | 116.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-9458-duty-taxes-paid-goods` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 5/123 (4.1%) | 123/123 (100.0%) | +89.4 pp (vs bare+schema) | 0 | 1.00 | 130.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-951-identify-develop-evaluate-marketing-strategy` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 113.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `onet-9696-develop-sales-plans-introduce-products` | `sales-revops-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 3/123 (2.4%) | 123/123 (100.0%) | +88.6 pp (vs bare+schema) | 0 | 1.02 | 96.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-comms-meeting-action-carry` | `comms-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 239.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-email-autoresponder-loop-guard` | `email-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.02 | 168.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-email-travel-confirm-ics` | `email-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +90.2 pp (vs bare+schema) | 0 | 1.00 | 134.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-fit-tennis-elo-match-stats` | `fitness-sports-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 34 | 3 | 4/102 (3.9%) | 102/102 (100.0%) | +92.2 pp (vs bare+schema) | 0 | 1.04 | 147.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-hobby-geocache-coord-offset` | `creative-hobbies-music` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 1/123 (0.8%) | 123/123 (100.0%) | +96.8 pp (vs bare+schema) | 0 | 1.00 | 131.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-home-child-chore-allowance` | `personal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 32 | 3 | 0/96 (0.0%) | 96/96 (100.0%) | +92.7 pp (vs bare+schema) | 0 | 1.07 | 87.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-home-life-admin-suite` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 73.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-home-podcast-queue-commute` | `personal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 3/123 (2.4%) | 123/123 (100.0%) | +87.8 pp (vs bare+schema) | 0 | 1.07 | 64.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-media-broadcast-safe-luma-qa` | `media-video-audio-pub` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 34 | 3 | 0/102 (0.0%) | 102/102 (100.0%) | +86.3 pp (vs bare+schema) | 0 | 1.00 | 73.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-office-comms-ext-b` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +94.2 pp (vs bare+schema) | 0 | 1.00 | 123.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-office-comms-ext-c` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 53.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-office-comms-ext-d` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 45.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-omni-podcast-edit-cut-cues` | `audio-omni` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.02 | 141.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-omni-voice-notes-suite` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 1/120 (0.8%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.04 | 116.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-personal-life-qa-suite` | `p90-10k-office-comms-personal` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 141.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `parish-event-calendar-ics` | `nonprofit-church-civic` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 3/123 (2.4%) | 123/123 (100.0%) | +92.7 pp (vs bare+schema) | 0 | 1.00 | 155.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `pii-redact-audit` | `data-privacy` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 122.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `po-to-json` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 100 | 3 | 0/300 (0.0%) | 300/300 (100.0%) | +94.0 pp (vs bare+schema) | 0 | 1.00 | 95.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `prop-ins-edu-gov-ext-a` | `p90-10k-property-ins-edu-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 6/120 (5.0%) | 120/120 (100.0%) | +95.8 pp (vs bare+schema) | 0 | 1.00 | 148.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `prop-ins-edu-gov-suite-a` | `p90-10k-property-ins-edu-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.05 | 61.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `quarterly-estimated-tax-calc` | `tax-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 92.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `real-chartx-type-audit` | `multimodal-vl` | `LFM3-VL-2B-GGUF:Q4_K_M` | 1.09 GB | 33 | 3 | 3/99 (3.0%) | 99/99 (100.0%) | +90.9 pp (vs bare+schema) | 0 | 1.00 | 82.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `real-med-scan-triage` | `multimodal-vl` | `LFM3-VL-2B-GGUF:Q4_K_M` | 1.09 GB | 33 | 3 | 0/99 (0.0%) | 99/99 (100.0%) | +57.6 pp (vs bare+schema) | 0 | 1.00 | 109.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `recipe-macro-scale` | `personal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 58.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `record-match-reconcile` | `finance-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 96.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `rental-cap-rate-calc` | `real-estate-property` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 36 | 3 | 0/108 (0.0%) | 108/108 (100.0%) | +99.1 pp (vs bare+schema) | 0 | 1.03 | 105.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `research-lss-synthesis` | `research-synthesis` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 17 | 3 | 15/51 (29.4%) | 51/51 (100.0%) | +58.8 pp (vs bare+schema) | 0 | 1.35 | 117.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `rust-serde-struct-gen` | `code-maint` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 1/123 (0.8%) | 123/123 (100.0%) | +90.2 pp (vs bare+schema) | 0 | 1.00 | 219.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `s0116` | `Business and Financial Operations Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 10 | 3 | 0/30 (0.0%) | 30/30 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 223.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `s0432` | `Architecture and Engineering Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 10 | 3 | 0/30 (0.0%) | 30/30 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 225.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `s0853` | `healthcare-data-entry` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 10 | 3 | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 215.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `s0882` | `Protective Service Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 10 | 3 | 0/30 (0.0%) | 30/30 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 225.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `s0981` | `sales-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 10 | 3 | 0/30 (0.0%) | 30/30 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 228.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `s1065` | `office-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 10 | 3 | 0/30 (0.0%) | 30/30 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 229.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `s1261` | `Office and Administrative Support Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 10 | 3 | 0/30 (0.0%) | 30/30 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 224.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `s1363` | `Production Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 10 | 3 | 0/30 (0.0%) | 30/30 (100.0%) | +100.0 pp | 0 | 1.00 | 217.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `s1378` | `Production Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 10 | 3 | 0/30 (0.0%) | 30/30 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 218.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `s1436` | `Production Occupations` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 10 | 3 | 0/30 (0.0%) | 30/30 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 126.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `s1498` | `transportation-inspection` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 10 | 3 | 0/30 (0.0%) | 30/30 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 80.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `sales-tax-nexus-check` | `tax-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 39.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `sbom-license-policy` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +92.7 pp (vs bare+schema) | 0 | 1.00 | 126.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-age-encrypt-decrypt-argv` | `cli-shell-automation` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 82.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-blackbox-exporter-yml` | `devops-sysadmin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +84.2 pp (vs bare+schema) | 0 | 1.00 | 32.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-cfn-iam-changeset-diff` | `cloud-infra-net` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 3/120 (2.5%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.05 | 215.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-cis-etcd-flag-audit` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +90.2 pp (vs bare+schema) | 0 | 1.00 | 97.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-codecov-yaml-lint` | `devops-sysadmin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +90.2 pp (vs bare+schema) | 0 | 1.00 | 31.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-cpu-numa-thread-pin` | `ml-ai-local-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 95 | 3 | 0/285 (0.0%) | 285/285 (100.0%) | +88.1 pp (vs bare+schema) | 0 | 1.00 | 85.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-dracut-mkinitcpio-lint` | `devops-sysadmin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +64.2 pp (vs bare+schema) | 0 | 1.07 | 53.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-imatrix-calib-corpus-qa` | `ml-ai-local-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 9/123 (7.3%) | 123/123 (100.0%) | +86.2 pp (vs bare+schema) | 0 | 1.00 | 87.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-k8s-topology-spread-chk` | `cloud-infra-net` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +88.3 pp (vs bare+schema) | 0 | 1.00 | 155.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-kubectl-jsonpath-argv` | `cli-shell-automation` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 91.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-linux-grub-theme-efi` | `desktop-os-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +87.8 pp (vs bare+schema) | 0 | 1.00 | 109.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-local-ca-step-ca-lint` | `home-iot-local` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 102.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-macos-pkgbuild-scripts` | `desktop-os-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 39 | 3 | 4/117 (3.4%) | 117/117 (100.0%) | +91.5 pp (vs bare+schema) | 0 | 1.02 | 56.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-npm-lockfile-integrity` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 3/123 (2.4%) | 123/123 (100.0%) | +75.6 pp (vs bare+schema) | 0 | 1.00 | 23.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-ollama-systemd-env-lint` | `ml-ai-local-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 124.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-poe-switch-cable-drop` | `home-iot-local` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 1/123 (0.8%) | 123/123 (100.0%) | +78.0 pp (vs bare+schema) | 0 | 1.01 | 95.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-semantic-release-cfg` | `devops-sysadmin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 100 | 3 | 3/300 (1.0%) | 300/300 (100.0%) | +92.0 pp (vs bare+schema) | 0 | 1.01 | 79.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-shell-alias-shadow-audit` | `cli-shell-automation` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 39 | 3 | 0/117 (0.0%) | 117/117 (100.0%) | +97.4 pp (vs bare+schema) | 0 | 1.00 | 228.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-sops-config-rule-lint` | `security-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +91.1 pp (vs bare+schema) | 0 | 1.00 | 54.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-tokenizer-json-special-tok` | `ml-ai-local-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +85.4 pp (vs bare+schema) | 0 | 1.00 | 62.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `sec-win-wslconfig-memory-lint` | `desktop-os-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 39 | 3 | 4/117 (3.4%) | 117/117 (100.0%) | +88.0 pp (vs bare+schema) | 0 | 1.00 | 60.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `serial-dilution-cfu-calc` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 2/123 (1.6%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 27.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `shipping-tracking-extract` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 12 | 3 | 0/36 (0.0%) | 36/36 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 225.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `soil-npk-fertilizer-calc` | `agriculture-food-service` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 46.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `ssh-config-entry` | `devops-sysadmin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12 | 3 | 0/36 (0.0%) | 36/36 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.08 | 27.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-aba-routing-check-digit` | `formats-interop-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 80 | 3 | 0/240 (0.0%) | 240/240 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.26 | 182.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-arxiv-oai-pmh-xml-extract` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 95 | 3 | 0/285 (0.0%) | 285/285 (100.0%) | +93.3 pp (vs bare+schema) | 0 | 1.00 | 176.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-base85-ascii85-z85` | `formats-interop-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +92.5 pp (vs bare+schema) | 0 | 1.02 | 86.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-dbt-snapshot-strategy-yaml` | `data-sql-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.02 | 65.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-duckdb-csv-sniff-override` | `data-sql-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 20 | 3 | 0/60 (0.0%) | 60/60 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.00 | 61.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-excel-serial-date-convert` | `data-sql-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +95.0 pp (vs bare+schema) | 0 | 1.00 | 98.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-geojson-to-wkb-ewkb-hex` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +97.5 pp (vs bare+schema) | 0 | 1.00 | 196.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-lcov-coverage-rollup` | `formats-interop-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 30 | 3 | 0/90 (0.0%) | 90/90 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.27 | 75.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-pcb-creepage-clearance-ipc2221b` | `science-gis-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 26.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-us-itin-atin-tin-classify` | `formats-interop-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 136 | 3 | 0/408 (0.0%) | 408/408 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.25 | 183.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `subscription-bill-ledger` | `personal-finance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 79.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `support-ticket-route` | `comms-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 95.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-api-openapi-server-env-lint` | `backend-api-db` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 100 | 3 | 0/300 (0.0%) | 300/300 (100.0%) | +89.0 pp (vs bare+schema) | 0 | 1.00 | 66.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-auth-rbac-privilege-audit` | `backend-api-db` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +92.7 pp (vs bare+schema) | 0 | 1.00 | 54.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-db-pg-plan-skew-nodes` | `backend-api-db` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 97.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-fw-c-header-abi-size-asserts` | `embedded-firmware-hw` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 100.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-game-bmfont-fnt-atlas-qa` | `gamedev-asset-pipeline` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | +85.0 pp (vs bare+schema) | 0 | 1.04 | 79.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-game-lightmap-uv2-overlap-qa` | `gamedev-asset-pipeline` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.00 | 93.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-game-quest-dag-softlock-qa` | `gamedev-asset-pipeline` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 34 | 3 | 0/102 (0.0%) | 102/102 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.00 | 171.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-git-monorepo-pkg-changelog` | `dev-git` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +94.3 pp (vs bare+schema) | 0 | 1.00 | 89.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-jvm-slf4j-concat-fix` | `code-maint` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +92.7 pp (vs bare+schema) | 0 | 1.00 | 51.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-mob-ios-bg-modes-audit` | `mobile-app-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +90.2 pp (vs bare+schema) | 0 | 1.00 | 101.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-py-pydantic-v1-to-v2` | `code-maint` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.05 | 75.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-qa-crypto-export-flag-gate` | `qa-testing-release` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 1/123 (0.8%) | 123/123 (100.0%) | +71.5 pp (vs bare+schema) | 0 | 1.00 | 214.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-ui-fetch-abort-signal-audit` | `web-frontend-ui` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +98.4 pp (vs bare+schema) | 0 | 1.00 | 94.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-ui-popover-anchor-a11y-check` | `web-frontend-ui` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +97.6 pp (vs bare+schema) | 0 | 1.05 | 20.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `tax-1099-extract` | `personal-finance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 12 | 3 | 0/36 (0.0%) | 36/36 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 210.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `terms-arbitration-flag` | `legal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.06 | 65.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `ticket-multichannel-dedupe` | `customer-support-cx` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +100.0 pp (vs bare+schema) | 0 | 1.02 | 63.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `txn-rule-categorize` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 108.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `us-federal-tax-estimator` | `personal-finance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.06 | 106.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `us-state-tax-router` | `tax-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 47.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `wireshark-display-filter` | `cli-shell-automation` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 42 | 3 | 8/126 (6.3%) | 126/126 (100.0%) | +90.5 pp (vs bare+schema) | 0 | 1.02 | 84.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `zotero-bibtex-dedupe` | `data-organization` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 41 | 3 | 0/123 (0.0%) | 123/123 (100.0%) | +95.1 pp (vs bare+schema) | 0 | 1.00 | 101.7 tok/s | **P90 CERTIFIED (0 failures)** |

### Tier 2: Deterministic Routed Tool Suites

> **Fair-baseline disclosure:** In these multi-task routed suites, `LFM3-1.7B` dispatches structured JSON/CSV payloads to audited deterministic scripts (`render.py`/`check.py`). Because bare runs had no access to the routing schema or renderer, raw `Bare -> Distilled` percentage-point deltas are omitted (`n/a (bare lacked tool/schema)`) rather than advertised as `+100 pp`.

| Skill | Domain | Student Model | Size | Unique Cases | Seeds | Bare (Held-out) | Distilled (Held-out) | Delta | Gate Failures | Avg Attempts | Speed | Release Gate |
| --- | --- | --- | --- | ---: | ---: | --- | --- | --- | ---: | ---: | --- | --- |
| `abc-xyz-inventory-class` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 24 | 3 | 0/72 (0.0%) | 72/72 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.04 | 203.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `adc-lsb-quant-error-table` | `embedded-firmware-hw` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 42.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `ap-three-way-match` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 72.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `api-contract-diff-check` | `qa-testing-release` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 220.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `boarding-pass-extract` | `multimodal-vl` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 41.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `broker-commission-split` | `insurance-actuarial-claims` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 104.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `bundle-sku-margin-calc` | `ecommerce-retail` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 181.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `change-order-ledger` | `construction-trades` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 31.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `config-format-normalize` | `data-config` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 39.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-acct-seat-penetration-calc` | `sales-revops-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 190.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-ai-eval-release-gate` | `product-pm-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 34.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-auction-lot-settlement-calc` | `ecommerce-retail` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 160.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-booth-badge-mql-sla-track` | `marketing-seo-growth` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.24 | 35.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-channel-conflict-ts-audit` | `sales-revops-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 40.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-comm-clawback-90d-calc` | `sales-revops-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 42.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-csat-driver-pareto-rollup` | `customer-support-cx` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 35.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-demo-tenant-expiry-audit` | `sales-revops-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 44.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-eng-allocation-pct-sum-100` | `commerce-cx-crm-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 35.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-forecast-hierarchy-tieout` | `sales-revops-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 35.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-gmc-feed-taxonomy-lint` | `ecommerce-retail` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.02 | 52.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-internal-301-href-rewrite` | `marketing-seo-growth` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 26.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-kb-orphan-link-graph-audit` | `customer-support-cx` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 33.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-loyalty-points-liability-tie` | `ecommerce-retail` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.02 | 20.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-mktg-budget-po-accrual-tie` | `marketing-seo-growth` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 57.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-partial-refund-promo-prorate` | `ecommerce-retail` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 115.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-sdr-activity-cap-audit` | `sales-revops-crm` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.07 | 18.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-surge-overtime-hours-calc` | `customer-support-cx` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 34.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-ticket-sev-priority-score` | `customer-support-cx` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 33.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `cx-walmart-item-spec-lint` | `ecommerce-retail` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.08 | 34.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `dmarc-xml-report-audit` | `email-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 224.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-ap-1042s-foreign-vendor-tax` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 200.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-ap-aba-routing-checksum` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 111.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-ap-blanket-po-drawdown` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 78.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-ap-factoring-noa-routing` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 30 | 3 | 0/90 (0.0%) | 90/90 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 102.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-ap-import-lc-drawdown-tie` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 232.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-ar-coupa-ariba-reject-fix` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 106.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-ar-subledger-gl-tieout` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 105.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-fpa-cvp-multi-product-mix` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 103.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-fpa-insurance-combined-ratio` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 172.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-gl-asc840-to-842-day1-conv` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 210.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-gl-cash-to-accrual-bridge` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 45 | 3 | 0/135 (0.0%) | 135/135 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 128.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-gl-sepa-pain008-sdd-audit` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 90.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-gl-toast-pos-delivery-3p` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 166.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-gl-treasury-stock-cost-retire` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 45 | 3 | 0/135 (0.0%) | 135/135 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 59.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-lease-asc842-step-rent-free` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 96.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-pf-401k-loan-vs-early-dist` | `personal-finance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 53.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-pf-mortgage-escrow-analysis` | `personal-finance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 100.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-rev-asc340-cost-to-fulfill` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 170.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-rev-asc606-loss-contract-605` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 125.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-rev-asc606-service-warranty` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 64.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-saas-impl-attach-serv-margin` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 166.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-tax-4684-fema-disaster-loss` | `personal-finance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 100.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-tax-8606-backdoor-pro-rata` | `personal-finance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 101.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-tax-final-paycheck-pto-laws` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 61.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `fin-tres-13week-actual-variance` | `finance-accounting` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 92.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `fixed-width-to-csv` | `formats-interop-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12 | 3 | 0/36 (0.0%) | 36/36 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 143.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `franchise-royalty-calc` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 231.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-edu-waitlist-priority-order` | `education-study` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 24 | 3 | 0/72 (0.0%) | 72/72 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 75.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-ins-cancel-statutory-notice` | `insurance-actuarial-claims` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 18.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-ins-excess-tower-waterfall` | `insurance-actuarial-claims` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 210.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-ins-life-mortality-nsp-calc` | `insurance-actuarial-claims` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 56.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-np-crisis-hotline-247-cover` | `nonprofit-church-civic` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.08 | 21.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-np-impact-report-990-parity` | `nonprofit-church-civic` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.05 | 27.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-pub-311-pothole-sla-route` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.33 | 97.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-pub-code-enforce-fine-ladder` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.03 | 18.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-pub-ng911-gis-address-qa` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 231.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-re-closing-disclosure-tie` | `real-estate-property` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 77.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-re-hoa-arc-sla-clock` | `real-estate-property` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.05 | 20.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `gov-re-mortgage-amort-extra-prin` | `real-estate-property` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 20.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-401k-safeharbor-trueup-calc` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 80.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-ben-adoption-assist-cap-125` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 232.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-comp-radford-survey-submit` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.02 | 54.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-global-eor-invoice-reconcile` | `business-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 233.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-offer-payroll-cutoff-align` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 101.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-pto-loa-accrual-freeze` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 172.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `hr-pwfa-predictable-accomm-qa` | `hr-recruiting-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.05 | 232.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `kicad-bom-mouser-csv` | `maker-media` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 221.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-cbp-180day-protest-clock` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 232.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-cftc-swap-reporting-clock` | `legal-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 32.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-commercial-lease-abstract` | `legal-admin` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 21.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-depo-qa-page-line-index` | `legal-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 24.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-escrow-sha256-reconcile` | `legal-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.10 | 23.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-ip-escrow-verification-fee` | `legal-compliance` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 32.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `leg-state-insurance-rate-serff` | `public-admin-gov` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 227.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-cms1500-box24-line-reconcile` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 56 | 3 | 0/168 (0.0%) | 168/168 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 50.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-flow-antibody-panel-cocktail` | `laboratory-clinical-data` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 230.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-hl7v2-vxu-immunization-cdc-lint` | `laboratory-clinical-data` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 110.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-icd10cm-unacceptable-principal` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 42 | 3 | 0/126 (0.0%) | 126/126 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 73.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-ltch-site-neutral-blend-calc` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 177.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-nemt-trip-manifest-geofence-tie` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 228.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-patient-payment-plan-amort` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 235.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-pbm-ncpdp-b1-b2-reversal-tie` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.05 | 186.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-radiation-tx-77xxx-weekly-calc` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 158.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `med-x12-835-bpr-trn-routing` | `healthcare-bio-lab` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 110.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `media-triage` | `media-video-audio-pub` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 16 | 3 | 0/48 (0.0%) | 48/48 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.25 | 48.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-1d-bar-stock-cut-nesting` | `manufacturing-qa-cad` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 32 | 3 | 0/96 (0.0%) | 96/96 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 236.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-2d-truss-joints-equilibrium` | `architecture-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.02 | 232.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-activated-sludge-fm-srt-svi` | `agriculture-env-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 159.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-asce7-gravity-load-combos` | `architecture-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 35 | 3 | 0/105 (0.0%) | 105/105 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 103.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-cif-110pct-marine-insure` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 235.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-coil-spring-wahl-stress` | `manufacturing-qa-cad` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 226.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-dbe-mbe-wbe-participation` | `construction-trades` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 232.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-directed-putaway-rule-check` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 103.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-fan-system-curve-bhp-match` | `architecture-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 90.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-fence-guardrail-post-takeoff` | `construction-trades` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 80.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-h2s-perimeter-windrose-audit` | `agriculture-env-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 192.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-hazmat-lq-eq-threshold-qa` | `supply-chain-logistics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 222.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-ies-lumen-method-rcr-fc` | `architecture-engineering` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 71.5 tok/s | **P90 CERTIFIED (0 failures)** |
| `mfg-water-heater-gph-booster-btu` | `construction-trades` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 24 | 3 | 0/72 (0.0%) | 72/72 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.04 | 57.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `multi-step-runner` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 16 | 3 | 3/48 (6.2%) | 48/48 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.12 | 33.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-csv-pivot-spec-tieout` | `office-spreadsheets-docs` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.02 | 76.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-fit-backpack-baseweight-oz` | `fitness-sports-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 15 | 3 | 0/45 (0.0%) | 45/45 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 73.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-fit-track-relay-leg-order` | `fitness-sports-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 15 | 3 | 0/45 (0.0%) | 45/45 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 112.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-maker-audio-crossover-lpf` | `maker-media` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 44 | 3 | 0/132 (0.0%) | 132/132 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 131.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-maker-mouser-lcsc-alt-bom` | `maker-media` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 34 | 3 | 0/102 (0.0%) | 102/102 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 231.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-media-book-spine-cover-calc` | `media-video-audio-pub` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 51 | 3 | 0/153 (0.0%) | 153/153 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.02 | 209.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-post-ocr-structured-audit` | `post-ocr-audit` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 232.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `ops-xlsx-circular-ref-dag` | `office-spreadsheets-docs` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 75.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `petty-cash-match` | `accounting-bookkeeping` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 60 | 3 | 0/180 (0.0%) | 180/180 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 74.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-bigquery-clustering-ddl` | `data-sql-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12 | 3 | 0/36 (0.0%) | 36/36 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 73.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-canbus-dbc-signal-extract` | `formats-interop-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12 | 3 | 0/36 (0.0%) | 36/36 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 73.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-codata-2022-constants-calc` | `formats-interop-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 80 | 3 | 0/240 (0.0%) | 240/240 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 170.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-elf-macho-symbol-table-extract` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 30 | 3 | 0/90 (0.0%) | 90/90 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 204.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-enu-local-tangent-transform` | `formats-interop-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 24 | 3 | 0/72 (0.0%) | 72/72 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 191.3 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-las-lidar-header-extract` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 24 | 3 | 0/72 (0.0%) | 72/72 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.04 | 204.8 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-music-m3u8-pls-playlist-sync` | `data-organization` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12 | 3 | 0/36 (0.0%) | 36/36 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 69.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-polyline-frechet-hausdorff` | `formats-interop-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 39 | 3 | 0/117 (0.0%) | 117/117 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 66.9 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-sql-anti-join-not-exists` | `formats-interop-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 50 | 3 | 0/150 (0.0%) | 150/150 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 76.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-sql-postgres-explain-json-diff` | `data-sql-analytics` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 145 | 3 | 0/435 (0.0%) | 435/435 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.04 | 169.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `std-time-series-resampling-agg` | `formats-interop-standards` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 12 | 3 | 0/36 (0.0%) | 36/36 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 189.1 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-fw-fault-log-coredump-parse` | `embedded-firmware-hw` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 189.6 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-fw-lora-sx1262-budget-audit` | `embedded-firmware-hw` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 188.2 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-game-lua-mod-sandbox-audit` | `gamedev-asset-pipeline` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 53.0 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-mob-device-qa-matrix-cover` | `mobile-app-ops` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 148.7 tok/s | **P90 CERTIFIED (0 failures)** |
| `sw-qa-junit-trend-flake-score` | `qa-testing-release` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.09 GB | 40 | 3 | 0/120 (0.0%) | 120/120 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.00 | 230.4 tok/s | **P90 CERTIFIED (0 failures)** |
| `text-field-extract` | `data-extract` | `LFM3-1.7B-GGUF:Q4_K_M` | 1.10 GB | 18 | 3 | 0/54 (0.0%) | 54/54 (100.0%) | n/a (bare lacked tool/schema) | 0 | 1.11 | 32.1 tok/s | **P90 CERTIFIED (0 failures)** |


## Constrained-Decoding Ablation (Bare vs. Bare+Schema vs. Distilled)

| Skill | Bare (Held-out) | Bare+Schema (Held-out) | Distilled (Held-out) | Schema Gain | Skill+Checker Gain |
| --- | --- | --- | --- | --- | --- |
| `ab-test-stats-card` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `academic-bibliography-manage` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `academic-citation-format` | 3/129 (2.3%) | 3/129 (2.3%) | 129/129 (100.0%) | +0.0 pp | +97.7 pp |
| `academic-grammar-mechanics-lint` | 0/96 (0.0%) | 0/96 (0.0%) | 96/96 (100.0%) | +0.0 pp | +100.0 pp |
| `address-parse` | 0/300 (0.0%) | 23/300 (7.7%) | 300/300 (100.0%) | +7.7 pp | +92.3 pp |
| `agenda-to-minutes-diff` | 1/123 (0.8%) | 11/123 (8.9%) | 123/123 (100.0%) | +8.1 pp | +91.1 pp |
| `alt-text-captions` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `api-token-cost-estimator` | 0/117 (0.0%) | 0/117 (0.0%) | 117/117 (100.0%) | +0.0 pp | +100.0 pp |
| `app-store-aso-lint` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `apt-pin-preferences-gen` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `aquarium-dosing-water-calc` | 22/123 (17.9%) | 25/123 (20.3%) | 123/123 (100.0%) | +2.4 pp | +79.7 pp |
| `archive-listing-index` | 0/123 (0.0%) | 5/123 (4.1%) | 123/123 (100.0%) | +4.1 pp | +95.9 pp |
| `aria-form-upgrade` | 1/138 (0.7%) | 8/138 (5.8%) | 138/138 (100.0%) | +5.1 pp | +94.2 pp |
| `astronomy-obs-window-ics` | 6/123 (4.9%) | 9/123 (7.3%) | 123/123 (100.0%) | +2.4 pp | +92.7 pp |
| `autoscaling-hpa-bounds` | 0/123 (0.0%) | 18/123 (14.6%) | 123/123 (100.0%) | +14.6 pp | +85.4 pp |
| `aws-kms-key-policy-lint` | 0/123 (0.0%) | 7/123 (5.7%) | 123/123 (100.0%) | +5.7 pp | +94.3 pp |
| `backup-321-rule-audit` | 0/123 (0.0%) | 9/123 (7.3%) | 123/123 (100.0%) | +7.3 pp | +92.7 pp |
| `bates-stamp-index-plan` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `bibtex-from-crossref` | 0/123 (0.0%) | 7/123 (5.7%) | 123/123 (100.0%) | +5.7 pp | +94.3 pp |
| `bill-due-tracker` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `ble-gatt-profile-lint` | 0/120 (0.0%) | 5/120 (4.2%) | 120/120 (100.0%) | +4.2 pp | +95.8 pp |
| `brief-clarifier-griller` | 0/54 (0.0%) | 3/54 (5.6%) | 54/54 (100.0%) | +5.6 pp | +94.4 pp |
| `bug-duplicate-link` | 25/123 (20.3%) | 28/123 (22.8%) | 123/123 (100.0%) | +2.4 pp | +77.2 pp |
| `calendar-ics` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `calibration-due-schedule` | 1/120 (0.8%) | 7/120 (5.8%) | 120/120 (100.0%) | +5.0 pp | +94.2 pp |
| `cap-table-dilution-check` | 0/123 (0.0%) | 5/123 (4.1%) | 123/123 (100.0%) | +4.1 pp | +95.9 pp |
| `carrier-rate-compare` | 0/60 (0.0%) | 0/60 (0.0%) | 60/60 (100.0%) | +0.0 pp | +100.0 pp |
| `cell-count-hemocytometer` | 0/120 (0.0%) | 11/120 (9.2%) | 120/120 (100.0%) | +9.2 pp | +90.8 pp |
| `changelog-entry` | 5/123 (4.1%) | 22/123 (17.9%) | 123/123 (100.0%) | +13.8 pp | +82.1 pp |
| `charitable-bunching-calc` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `citation-normalize` | 0/123 (0.0%) | 13/123 (10.6%) | 123/123 (100.0%) | +10.6 pp | +89.4 pp |
| `class-schedule-credit-check` | 6/114 (5.3%) | 12/114 (10.5%) | 114/114 (100.0%) | +5.3 pp | +89.5 pp |
| `cld-devops-sec-ext-a` | 0/120 (0.0%) | 23/120 (19.2%) | 120/120 (100.0%) | +19.2 pp | +80.8 pp |
| `cookie-banner-consent-map` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `cpq-quote-discount-check` | 0/123 (0.0%) | 29/123 (23.6%) | 123/123 (100.0%) | +23.6 pp | +76.4 pp |
| `cron-builder` | 0/123 (0.0%) | 7/123 (5.7%) | 123/123 (100.0%) | +5.7 pp | +94.3 pp |
| `customs-commercial-inv` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `cx-crm-retention-suite-a` | 0/120 (0.0%) | 14/120 (11.7%) | 120/120 (100.0%) | +11.7 pp | +88.3 pp |
| `cx-dup-charge-refund-detect` | 8/123 (6.5%) | 14/123 (11.4%) | 123/123 (100.0%) | +4.9 pp | +88.6 pp |
| `cx-partner-app-cert-gate` | 0/60 (0.0%) | 6/60 (10.0%) | 60/60 (100.0%) | +10.0 pp | +90.0 pp |
| `cx-plan-downgrade-credit-calc` | 21/123 (17.1%) | 22/123 (17.9%) | 123/123 (100.0%) | +0.8 pp | +82.1 pp |
| `cx-release-train-freeze-ics` | 5/123 (4.1%) | 14/123 (11.4%) | 123/123 (100.0%) | +7.3 pp | +88.6 pp |
| `cx-renewal-ryg-audit-check` | 0/123 (0.0%) | 2/123 (1.6%) | 123/123 (100.0%) | +1.6 pp | +98.4 pp |
| `cx-sub-box-cutoff-bill-calc` | 0/126 (0.0%) | 3/126 (2.4%) | 126/126 (100.0%) | +2.4 pp | +97.6 pp |
| `cx-vip-entitlement-route` | 33/123 (26.8%) | 37/123 (30.1%) | 123/123 (100.0%) | +3.2 pp | +69.9 pp |
| `fin-ap-early-term-buyout-calc` | 10/123 (8.1%) | 12/123 (9.8%) | 123/123 (100.0%) | +1.6 pp | +90.2 pp |
| `fin-ar-multi-rate-tax-refund` | 0/114 (0.0%) | 12/114 (10.5%) | 114/114 (100.0%) | +10.5 pp | +89.5 pp |
| `fin-ar-retro-volume-rebate-ar` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `fin-fpa-bank-nim-efficiency-tier1` | 6/123 (4.9%) | 1/123 (0.8%) | 123/123 (100.0%) | -4.1 pp | +99.2 pp |
| `fin-gl-accrued-payroll-split` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `fin-gl-fifo-lifo-wavg-costing` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `font-license-audit` | 0/123 (0.0%) | 11/123 (8.9%) | 123/123 (100.0%) | +8.9 pp | +91.1 pp |
| `gov-edu-latex-ref-cite-lint` | 0/96 (0.0%) | 10/96 (10.4%) | 96/96 (100.0%) | +10.4 pp | +89.6 pp |
| `gov-ins-premium-finance-pfa-calc` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `gov-ins-shock-loss-layer-cap` | 0/96 (0.0%) | 0/96 (0.0%) | 96/96 (100.0%) | +0.0 pp | +100.0 pp |
| `gov-pub-foodtruck-health-fire-qa` | 1/120 (0.8%) | 10/120 (8.3%) | 120/120 (100.0%) | +7.5 pp | +91.7 pp |
| `gov-pub-liquor-license-proximity` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `gov-pub-park-field-permit-book` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `grade-calculator` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `hotel-folio-perdiem-audit` | 5/123 (4.1%) | 28/123 (22.8%) | 123/123 (100.0%) | +18.7 pp | +77.2 pp |
| `hr-401k-415c-annual-additions` | 0/120 (0.0%) | 7/120 (5.8%) | 120/120 (100.0%) | +5.8 pp | +94.2 pp |
| `hr-403b-15yr-catchup-calc` | 0/123 (0.0%) | 5/123 (4.1%) | 123/123 (100.0%) | +4.1 pp | +95.9 pp |
| `hr-aca-4980h-98pct-exempt-cert` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `hr-analytics-sick-day-cluster` | 3/123 (2.4%) | 2/123 (1.6%) | 123/123 (100.0%) | -0.8 pp | +98.4 pp |
| `hr-biz-parallel-payroll-cutover` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `hr-garnish-state-stricter-caps` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `hr-offer-relocation-grossup` | 0/180 (0.0%) | 3/180 (1.7%) | 180/180 (100.0%) | +1.7 pp | +98.3 pp |
| `hr-people-ops-admin-suite-a` | 0/120 (0.0%) | 7/120 (5.8%) | 120/120 (100.0%) | +5.8 pp | +94.2 pp |
| `hr-people-ops-ext-a` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `hr-resume-cover-letter-claims` | 3/123 (2.4%) | 7/123 (5.7%) | 123/123 (100.0%) | +3.3 pp | +94.3 pp |
| `hr-sep-fsa-underspent-cobra` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `hr-soc-eldercare-24x7-rn-floor` | 18/123 (14.6%) | 10/123 (8.1%) | 123/123 (100.0%) | -6.5 pp | +91.9 pp |
| `hr-soc-transit-fta-drug-pool-50` | 6/123 (4.9%) | 5/123 (4.1%) | 123/123 (100.0%) | -0.8 pp | +95.9 pp |
| `junit-flaky-test-rollup` | 0/123 (0.0%) | 12/123 (9.8%) | 123/123 (100.0%) | +9.8 pp | +90.2 pp |
| `k8s-networkpolicy-gen` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `leg-brief-caption-cos-parity` | 0/120 (0.0%) | 26/120 (21.7%) | 120/120 (100.0%) | +21.7 pp | +78.3 pp |
| `leg-c2pa-content-cred-verify` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `leg-compliance-ext-a` | 0/120 (0.0%) | 14/120 (11.7%) | 120/120 (100.0%) | +11.7 pp | +88.3 pp |
| `leg-dpia-trigger-screener` | 3/120 (2.5%) | 5/120 (4.2%) | 120/120 (100.0%) | +1.7 pp | +95.8 pp |
| `leg-fdic-call-report-tieout` | 0/120 (0.0%) | 1/120 (0.8%) | 120/120 (100.0%) | +0.8 pp | +99.2 pp |
| `leg-fema-pa-project-worksheet` | 0/120 (0.0%) | 11/120 (9.2%) | 120/120 (100.0%) | +9.2 pp | +90.8 pp |
| `leg-gov-trademark-anti-spoof` | 0/123 (0.0%) | 12/123 (9.8%) | 123/123 (100.0%) | +9.8 pp | +90.2 pp |
| `leg-llc-waterfall-distrib` | 0/120 (0.0%) | 16/120 (13.3%) | 120/120 (100.0%) | +13.3 pp | +86.7 pp |
| `leg-oem-royalty-schedule` | 0/120 (0.0%) | 14/120 (11.7%) | 120/120 (100.0%) | +11.7 pp | +88.3 pp |
| `leg-oss-notice-spdx-parity` | 0/123 (0.0%) | 9/123 (7.3%) | 123/123 (100.0%) | +7.3 pp | +92.7 pp |
| `leg-payment-terms-deviation` | 0/120 (0.0%) | 15/120 (12.5%) | 120/120 (100.0%) | +12.5 pp | +87.5 pp |
| `leg-prompt-payment-interest` | 0/120 (0.0%) | 22/120 (18.3%) | 120/120 (100.0%) | +18.3 pp | +81.7 pp |
| `leg-sec-proxy-cyber-item1c-qa` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `leg-small-claims-cap-venue` | 0/120 (0.0%) | 11/120 (9.2%) | 120/120 (100.0%) | +9.2 pp | +90.8 pp |
| `leg-source-escrow-triggers` | 0/120 (0.0%) | 19/120 (15.8%) | 120/120 (100.0%) | +15.8 pp | +84.2 pp |
| `leg-subpoena-cloud-tenant-audit` | 0/123 (0.0%) | 11/123 (8.9%) | 123/123 (100.0%) | +8.9 pp | +91.1 pp |
| `leg-subpoena-request-matrix` | 16/123 (13.0%) | 16/123 (13.0%) | 123/123 (100.0%) | +0.0 pp | +87.0 pp |
| `leg-ufcmjra-apostille-checklist` | 2/123 (1.6%) | 15/123 (12.2%) | 123/123 (100.0%) | +10.6 pp | +87.8 pp |
| `med-bloodbank-isbt128-barcode-parse` | 0/123 (0.0%) | 9/123 (7.3%) | 123/123 (100.0%) | +7.3 pp | +92.7 pp |
| `med-caqh-provider-id-npi-link-audit` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `med-ccda-schematron-error-triage` | 3/120 (2.5%) | 22/120 (18.3%) | 120/120 (100.0%) | +15.8 pp | +81.7 pp |
| `med-cms-hcc-risk-score-calc` | 0/120 (0.0%) | 5/120 (4.2%) | 120/120 (100.0%) | +4.2 pp | +95.8 pp |
| `med-cpt-addon-plus-orphan-check` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `med-cpt-em-new-vs-established-3yr` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `med-fhir-conceptmap-translate-check` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `med-fhir-r4-to-r5-resource-diff` | 2/120 (1.7%) | 9/120 (7.5%) | 120/120 (100.0%) | +5.8 pp | +92.5 pp |
| `med-hipaa-roi-authorization-lint` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `med-hospice-noe-5day-timely-calc` | 3/120 (2.5%) | 10/120 (8.3%) | 120/120 (100.0%) | +5.8 pp | +91.7 pp |
| `med-ihe-pix-pdq-iti-trace-match` | 0/120 (0.0%) | 15/120 (12.5%) | 120/120 (100.0%) | +12.5 pp | +87.5 pp |
| `med-lab-clia-pt-sdi-80pct-eval` | 4/138 (2.9%) | 9/138 (6.5%) | 138/138 (100.0%) | +3.6 pp | +93.5 pp |
| `med-ngs-undetermined-barcode-audit` | 5/123 (4.1%) | 18/123 (14.6%) | 123/123 (100.0%) | +10.6 pp | +85.4 pp |
| `med-ub04-fl76-79-provider-npi` | 3/123 (2.4%) | 15/123 (12.2%) | 123/123 (100.0%) | +9.8 pp | +87.8 pp |
| `med-uscdi-v4-data-class-compliance` | 1/123 (0.8%) | 22/123 (17.9%) | 123/123 (100.0%) | +17.1 pp | +82.1 pp |
| `meeting-tz-overlap-grid` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `mfg-baba-buy-america-cost-pct` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `mfg-cmu-masonry-mortar-grout-qty` | 0/123 (0.0%) | 4/123 (3.2%) | 123/123 (100.0%) | +3.2 pp | +96.8 pp |
| `mfg-cryo-tank-boiloff-bor-calc` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `mfg-dpp-recycled-mass-balance` | 0/123 (0.0%) | 2/123 (1.6%) | 123/123 (100.0%) | +1.6 pp | +98.4 pp |
| `mfg-drip-tape-lateral-eu-check` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `mfg-edi-846-inventory-advice` | 0/60 (0.0%) | 6/60 (10.0%) | 60/60 (100.0%) | +10.0 pp | +90.0 pp |
| `mfg-firewise-defensible-space-qa` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `mfg-horizontal-circular-curve` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `mfg-lcl-wm-revenue-ton-audit` | 0/123 (0.0%) | 4/123 (3.2%) | 123/123 (100.0%) | +3.2 pp | +96.8 pp |
| `mfg-nec3005-trench-cover-depth` | 3/120 (2.5%) | 11/120 (9.2%) | 120/120 (100.0%) | +6.7 pp | +90.8 pp |
| `mfg-niosh-lifting-rwl-li-calc` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `mfg-poultry-house-nh3-water-feed` | 3/120 (2.5%) | 6/120 (5.0%) | 120/120 (100.0%) | +2.5 pp | +95.0 pp |
| `mfg-smacna-duct-gauge-hanger-bom` | 1/120 (0.8%) | 15/120 (12.5%) | 120/120 (100.0%) | +11.7 pp | +87.5 pp |
| `mfg-spcc-secondary-containment` | 0/126 (0.0%) | 3/126 (2.4%) | 126/126 (100.0%) | +2.4 pp | +97.6 pp |
| `mfg-wire-harness-cut-crimp-bom` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `n90-data-std-07` | 0/120 (0.0%) | 12/120 (10.0%) | 120/120 (100.0%) | +10.0 pp | +90.0 pp |
| `n90-data-std-10` | 0/120 (0.0%) | 12/120 (10.0%) | 120/120 (100.0%) | +10.0 pp | +90.0 pp |
| `n90-fin-tax-01` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n90-general-ops-02` | 3/120 (2.5%) | 14/120 (11.7%) | 120/120 (100.0%) | +9.2 pp | +88.3 pp |
| `n90-general-ops-03` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n90-general-ops-06` | 0/120 (0.0%) | 15/120 (12.5%) | 120/120 (100.0%) | +12.5 pp | +87.5 pp |
| `n90-general-ops-07` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n90-general-ops-23` | 0/120 (0.0%) | 15/120 (12.5%) | 120/120 (100.0%) | +12.5 pp | +87.5 pp |
| `n90-general-ops-26` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n90-health-adm-01` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n90-health-adm-03` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n90-legal-comp-04` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n90-office-ops-01` | 5/120 (4.2%) | 17/120 (14.2%) | 120/120 (100.0%) | +10.0 pp | +85.8 pp |
| `n90-office-ops-05` | 0/120 (0.0%) | 5/120 (4.2%) | 120/120 (100.0%) | +4.2 pp | +95.8 pp |
| `n90-prop-gov-01` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n90-prop-gov-02` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n90-prop-gov-04` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n90-prop-gov-05` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n90-sw-dev-02` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n90-sw-dev-07` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n91-cloud-sec-01` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n91-cloud-sec-03` | 0/120 (0.0%) | 14/120 (11.7%) | 120/120 (100.0%) | +11.7 pp | +88.3 pp |
| `n91-cx-crm-01` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n91-cx-crm-03` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n91-cx-crm-04` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n91-general-ops-12` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n91-health-adm-04` | 0/120 (0.0%) | 7/120 (5.8%) | 120/120 (100.0%) | +5.8 pp | +94.2 pp |
| `n91-hr-ops-03` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `n91-hr-ops-07` | 0/120 (0.0%) | 2/120 (1.7%) | 120/120 (100.0%) | +1.7 pp | +98.3 pp |
| `n91-legal-comp-05` | 0/120 (0.0%) | 15/120 (12.5%) | 120/120 (100.0%) | +12.5 pp | +87.5 pp |
| `n91-mfg-qa-01` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n91-sw-dev-08` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n91-sw-dev-09` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `n92-cloud-sec-01` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n92-cx-crm-02` | 0/120 (0.0%) | 11/120 (9.2%) | 120/120 (100.0%) | +9.2 pp | +90.8 pp |
| `n92-general-ops-01` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n92-general-ops-06` | 0/120 (0.0%) | 18/120 (15.0%) | 120/120 (100.0%) | +15.0 pp | +85.0 pp |
| `n92-general-ops-08` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n92-general-ops-18` | 0/120 (0.0%) | 15/120 (12.5%) | 120/120 (100.0%) | +12.5 pp | +87.5 pp |
| `n92-health-adm-03` | 0/120 (0.0%) | 12/120 (10.0%) | 120/120 (100.0%) | +10.0 pp | +90.0 pp |
| `n92-hr-ops-01` | 0/120 (0.0%) | 5/120 (4.2%) | 120/120 (100.0%) | +4.2 pp | +95.8 pp |
| `n92-hr-ops-05` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n92-mfg-qa-01` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n92-mfg-qa-04` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n92-office-ops-02` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n92-office-ops-03` | 0/120 (0.0%) | 11/120 (9.2%) | 120/120 (100.0%) | +9.2 pp | +90.8 pp |
| `n92-office-ops-04` | 0/120 (0.0%) | 15/120 (12.5%) | 120/120 (100.0%) | +12.5 pp | +87.5 pp |
| `n92-office-ops-05` | 0/120 (0.0%) | 30/120 (25.0%) | 120/120 (100.0%) | +25.0 pp | +75.0 pp |
| `n92-office-ops-06` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n92-office-ops-07` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n92-prop-gov-02` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n92-sw-dev-06` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n93-data-std-02` | 0/120 (0.0%) | 5/120 (4.2%) | 120/120 (100.0%) | +4.2 pp | +95.8 pp |
| `n93-data-std-07` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n93-data-std-11` | 0/120 (0.0%) | 33/120 (27.5%) | 120/120 (100.0%) | +27.5 pp | +72.5 pp |
| `n93-health-adm-01` | 0/120 (0.0%) | 2/120 (1.7%) | 120/120 (100.0%) | +1.7 pp | +98.3 pp |
| `n93-health-adm-02` | 0/120 (0.0%) | 21/120 (17.5%) | 120/120 (100.0%) | +17.5 pp | +82.5 pp |
| `n93-health-adm-03` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n93-health-adm-04` | 0/120 (0.0%) | 1/120 (0.8%) | 120/120 (100.0%) | +0.8 pp | +99.2 pp |
| `n93-hr-ops-01` | 0/120 (0.0%) | 8/120 (6.7%) | 120/120 (100.0%) | +6.7 pp | +93.3 pp |
| `n93-hr-ops-03` | 0/120 (0.0%) | 5/120 (4.2%) | 120/120 (100.0%) | +4.2 pp | +95.8 pp |
| `n93-legal-comp-01` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n93-legal-comp-02` | 0/120 (0.0%) | 12/120 (10.0%) | 120/120 (100.0%) | +10.0 pp | +90.0 pp |
| `n93-legal-comp-03` | 0/120 (0.0%) | 7/120 (5.8%) | 120/120 (100.0%) | +5.8 pp | +94.2 pp |
| `n93-legal-comp-04` | 0/120 (0.0%) | 16/120 (13.3%) | 120/120 (100.0%) | +13.3 pp | +86.7 pp |
| `n93-sw-dev-01` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `n93-sw-dev-02` | 0/120 (0.0%) | 27/120 (22.5%) | 120/120 (100.0%) | +22.5 pp | +77.5 pp |
| `n93-sw-dev-04` | 0/120 (0.0%) | 12/120 (10.0%) | 120/120 (100.0%) | +10.0 pp | +90.0 pp |
| `n93-sw-dev-05` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n94-cloud-sec-01` | 0/120 (0.0%) | 10/120 (8.3%) | 120/120 (100.0%) | +8.3 pp | +91.7 pp |
| `n94-cloud-sec-02` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n94-cloud-sec-03` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n94-data-std-01` | 0/120 (0.0%) | 11/120 (9.2%) | 120/120 (100.0%) | +9.2 pp | +90.8 pp |
| `n94-data-std-02` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n94-data-std-03` | 0/120 (0.0%) | 27/120 (22.5%) | 120/120 (100.0%) | +22.5 pp | +77.5 pp |
| `n94-data-std-04` | 0/120 (0.0%) | 7/120 (5.8%) | 120/120 (100.0%) | +5.8 pp | +94.2 pp |
| `n94-data-std-05` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `n94-data-std-06` | 0/120 (0.0%) | 12/120 (10.0%) | 120/120 (100.0%) | +10.0 pp | +90.0 pp |
| `n94-data-std-07` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n94-data-std-08` | 0/120 (0.0%) | 16/120 (13.3%) | 120/120 (100.0%) | +13.3 pp | +86.7 pp |
| `n94-data-std-09` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `n94-data-std-10` | 0/120 (0.0%) | 16/120 (13.3%) | 120/120 (100.0%) | +13.3 pp | +86.7 pp |
| `n94-data-std-11` | 0/120 (0.0%) | 33/120 (27.5%) | 120/120 (100.0%) | +27.5 pp | +72.5 pp |
| `n94-data-std-12` | 0/120 (0.0%) | 17/120 (14.2%) | 120/120 (100.0%) | +14.2 pp | +85.8 pp |
| `n94-general-ops-01` | 0/120 (0.0%) | 4/120 (3.3%) | 120/120 (100.0%) | +3.3 pp | +96.7 pp |
| `n94-general-ops-02` | 0/120 (0.0%) | 10/120 (8.3%) | 120/120 (100.0%) | +8.3 pp | +91.7 pp |
| `n94-general-ops-03` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n94-general-ops-04` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n94-general-ops-05` | 0/120 (0.0%) | 11/120 (9.2%) | 120/120 (100.0%) | +9.2 pp | +90.8 pp |
| `n94-general-ops-06` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n94-general-ops-07` | 0/120 (0.0%) | 11/120 (9.2%) | 120/120 (100.0%) | +9.2 pp | +90.8 pp |
| `n94-general-ops-08` | 0/120 (0.0%) | 5/120 (4.2%) | 120/120 (100.0%) | +4.2 pp | +95.8 pp |
| `n94-general-ops-09` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `n94-general-ops-10` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n94-general-ops-11` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n94-general-ops-12` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `n94-general-ops-13` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `n94-general-ops-14` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `n94-general-ops-15` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n94-general-ops-16` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `n94-general-ops-17` | 0/120 (0.0%) | 1/120 (0.8%) | 120/120 (100.0%) | +0.8 pp | +99.2 pp |
| `n94-general-ops-18` | 0/120 (0.0%) | 17/120 (14.2%) | 120/120 (100.0%) | +14.2 pp | +85.8 pp |
| `n94-health-adm-01` | 0/120 (0.0%) | 12/120 (10.0%) | 120/120 (100.0%) | +10.0 pp | +90.0 pp |
| `n94-mfg-qa-01` | 0/120 (0.0%) | 10/120 (8.3%) | 120/120 (100.0%) | +8.3 pp | +91.7 pp |
| `n94-mfg-qa-02` | 0/120 (0.0%) | 4/120 (3.3%) | 120/120 (100.0%) | +3.3 pp | +96.7 pp |
| `n94-mixed-01` | 0/120 (0.0%) | 12/120 (10.0%) | 120/120 (100.0%) | +10.0 pp | +90.0 pp |
| `n94-mixed-02` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `n94-mixed-03` | 0/120 (0.0%) | 11/120 (9.2%) | 120/120 (100.0%) | +9.2 pp | +90.8 pp |
| `n94-mixed-04` | 0/114 (0.0%) | 20/114 (17.5%) | 114/114 (100.0%) | +17.5 pp | +82.5 pp |
| `n94-office-ops-01` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `n94-office-ops-02` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n94-sw-dev-01` | 0/120 (0.0%) | 11/120 (9.2%) | 120/120 (100.0%) | +9.2 pp | +90.8 pp |
| `n94-sw-dev-02` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `n94-sw-dev-03` | 0/120 (0.0%) | 13/120 (10.8%) | 120/120 (100.0%) | +10.8 pp | +89.2 pp |
| `n94-sw-dev-04` | 0/120 (0.0%) | 13/120 (10.8%) | 120/120 (100.0%) | +10.8 pp | +89.2 pp |
| `n94-sw-dev-05` | 0/120 (0.0%) | 1/120 (0.8%) | 120/120 (100.0%) | +0.8 pp | +99.2 pp |
| `n94-sw-dev-06` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `n95-audio-01` | 0/66 (0.0%) | 12/66 (18.2%) | 66/66 (100.0%) | +18.2 pp | +81.8 pp |
| `n95-maker-media-01` | 0/36 (0.0%) | 12/36 (33.3%) | 36/36 (100.0%) | +33.3 pp | +66.7 pp |
| `n95-text-cleanup-01` | 0/102 (0.0%) | 14/102 (13.7%) | 102/102 (100.0%) | +13.7 pp | +86.3 pp |
| `n95-text-cleanup-02` | 0/102 (0.0%) | 9/102 (8.8%) | 102/102 (100.0%) | +8.8 pp | +91.2 pp |
| `n95-vl-03` | 3/48 (6.2%) | 12/48 (25.0%) | 48/48 (100.0%) | +18.8 pp | +75.0 pp |
| `n95-vl-04` | 0/45 (0.0%) | 6/45 (13.3%) | 45/45 (100.0%) | +13.3 pp | +86.7 pp |
| `n95-vl-05` | 0/45 (0.0%) | 6/45 (13.3%) | 45/45 (100.0%) | +13.3 pp | +86.7 pp |
| `onet-1009-evaluate-instructor-performance-effectiveness-trai` | 13/120 (10.8%) | 16/120 (13.3%) | 120/120 (100.0%) | +2.5 pp | +86.7 pp |
| `onet-10600-write-specified-flight-records-flight` | 0/123 (0.0%) | 5/123 (4.1%) | 123/123 (100.0%) | +4.1 pp | +95.9 pp |
| `onet-10848-review-evaluate-applications-registration-product` | 1/123 (0.8%) | 2/123 (1.6%) | 123/123 (100.0%) | +0.8 pp | +98.4 pp |
| `onet-10907-design-computer-simulations-model-physical` | 0/120 (0.0%) | 2/120 (1.7%) | 120/120 (100.0%) | +1.7 pp | +98.3 pp |
| `onet-11270-prepare-documents-correspondence-damage-claims` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-11271-compile-data-records-prepare-periodic` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `onet-1151-maintain-review-computerized-manual-records` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `onet-12305-monitor-record-switchboard-control-board` | 2/123 (1.6%) | 0/123 (0.0%) | 123/123 (100.0%) | -1.6 pp | +100.0 pp |
| `onet-1270-write-update-maintain-computer-programs` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-12882-review-orders-product-types-quantities` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-13029-read-scripts-consult-production-staff` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-1364-collect-data-relating-commercial-residential` | 5/120 (4.2%) | 8/120 (6.7%) | 120/120 (100.0%) | +2.5 pp | +93.3 pp |
| `onet-14671-evaluate-current-emerging-technologies-consider` | 2/123 (1.6%) | 0/123 (0.0%) | 123/123 (100.0%) | -1.6 pp | +100.0 pp |
| `onet-1482-analyze-test-results-relation-design` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `onet-14863-examine-weigh-measure-commodities-poultry` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-15458-monitor-meters-flow-gauges-real` | 0/123 (0.0%) | 8/123 (6.5%) | 123/123 (100.0%) | +6.5 pp | +93.5 pp |
| `onet-15613-monitor-study-compliance-protocols-relevant` | 12/120 (10.0%) | 17/120 (14.2%) | 120/120 (100.0%) | +4.2 pp | +85.8 pp |
| `onet-15669-monitor-financial-operational-performance-individ` | 0/123 (0.0%) | 12/123 (9.8%) | 123/123 (100.0%) | +9.8 pp | +90.2 pp |
| `onet-15781-review-loss-prevention-exception-reports` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-15803-analyze-retail-data-identify-current` | 0/120 (0.0%) | 4/120 (3.3%) | 120/120 (100.0%) | +3.3 pp | +96.7 pp |
| `onet-15886-develop-maintain-freight-rate-databases` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-15990-develop-core-analytical-capabilities-model` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-16129-create-supporting-documentation-metadata-diagrams` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-16209-develop-maintain-design-level-documentation` | 3/123 (2.4%) | 0/123 (0.0%) | 123/123 (100.0%) | -2.4 pp | +100.0 pp |
| `onet-16235-analyze-interpret-disseminate-performance-data` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `onet-16286-design-forms-receiving-processing-tracking` | 18/120 (15.0%) | 5/120 (4.2%) | 120/120 (100.0%) | -10.8 pp | +95.8 pp |
| `onet-16305-prepare-administrative-technical-statistical-repo` | 4/120 (3.3%) | 10/120 (8.3%) | 120/120 (100.0%) | +5.0 pp | +91.7 pp |
| `onet-16329-develop-plans-new-water-resources` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-16397-design-evaluate-human-human-factors` | 1/123 (0.8%) | 2/123 (1.6%) | 123/123 (100.0%) | +0.8 pp | +98.4 pp |
| `onet-16521-debug-robotics-programs` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-16782-prepare-summary-statistics-regarding-human` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-16834-evaluate-genetic-data-performing-mathematical` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `onet-16993-develop-maintain-geospatial-databases` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-17265-record-athletes-medical-histories-perform` | 1/123 (0.8%) | 4/123 (3.2%) | 123/123 (100.0%) | +2.4 pp | +96.8 pp |
| `onet-17578-identify-report-safety-concerns-maintain` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `onet-17908-prepare-bills-lading-statements-shipping` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `onet-1795-read-material-index-arrange-them` | 11/123 (8.9%) | 14/123 (11.4%) | 123/123 (100.0%) | +2.4 pp | +88.6 pp |
| `onet-18054-coordinate-efforts-associated-preparation-regulat` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `onet-18071-measure-energy-usage-devices-data` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-18287-identify-areas-need-pesticide-treatment` | 1/120 (0.8%) | 5/120 (4.2%) | 120/120 (100.0%) | +3.3 pp | +95.8 pp |
| `onet-18421-report-patterns-patients-health-conditions` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-18574-perform-office-duties-ordering-supplies` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-18984-research-test-new-modified-hardware` | 0/123 (0.0%) | 10/123 (8.1%) | 123/123 (100.0%) | +8.1 pp | +91.9 pp |
| `onet-19572-analyze-pricing-risks-carbon-trading` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `onet-19755-analyze-climate-data-sets-techniques` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `onet-20205-analyze-historical-climate-precipitation-temperat` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `onet-20336-interpret-explain-plans-contract-terms` | 3/120 (2.5%) | 5/120 (4.2%) | 120/120 (100.0%) | +1.7 pp | +95.8 pp |
| `onet-2034-schedule-appointments-patients` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-20620-verify-customer-credit-ratings` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-20874-analyze-data-harvester-monitors-develop` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `onet-20932-create-design-specifications-provide-instructions` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `onet-21014-manage-schedules-set-dates-times` | 0/123 (0.0%) | 1/123 (0.8%) | 123/123 (100.0%) | +0.8 pp | +99.2 pp |
| `onet-21317-examine-evaluate-process-loan-applications` | 0/123 (0.0%) | 11/123 (8.9%) | 123/123 (100.0%) | +8.9 pp | +91.1 pp |
| `onet-21332-conduct-site-audits-adherence-safety` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `onet-21439-report-overpayments-underpayments-irregularities` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-21449-prepare-reports-evaluations-recommendations-decis` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-21467-identify-project-needs-resources-staff` | 3/120 (2.5%) | 9/120 (7.5%) | 120/120 (100.0%) | +5.0 pp | +92.5 pp |
| `onet-21514-prepare-examine-analyze-accounting-records` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-21644-maintain-review-account-records-updating` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-21655-identify-evaluate-industry-trends-database` | 14/120 (11.7%) | 14/120 (11.7%) | 120/120 (100.0%) | +0.0 pp | +88.3 pp |
| `onet-21716-design-prepare-graphic-representations-geographic` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-21754-document-penetration-test-findings` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-21805-write-technical-summaries-report-findings` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-21874-review-employee-safety-programs-adequacy` | 1/120 (0.8%) | 11/120 (9.2%) | 120/120 (100.0%) | +8.3 pp | +90.8 pp |
| `onet-22063-maintain-accurate-record-batch-record` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-22170-write-reports-clients-maintain-required` | 4/123 (3.2%) | 18/123 (14.6%) | 123/123 (100.0%) | +11.4 pp | +85.4 pp |
| `onet-22438-analyze-performance-data-effectiveness-instructio` | 0/123 (0.0%) | 9/123 (7.3%) | 123/123 (100.0%) | +7.3 pp | +92.7 pp |
| `onet-227-conduct-field-investigations-surveys-impact` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `onet-22893-transcribe-medical-reports` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-23311-prepare-reports-findings-recommendations` | 11/123 (8.9%) | 11/123 (8.9%) | 123/123 (100.0%) | +0.0 pp | +91.1 pp |
| `onet-23316-transmit-claims-payment-further-investigation` | 5/123 (4.1%) | 9/123 (7.3%) | 123/123 (100.0%) | +3.2 pp | +92.7 pp |
| `onet-23627-compute-costs-labor-production-costs` | 14/123 (11.4%) | 21/123 (17.1%) | 123/123 (100.0%) | +5.7 pp | +82.9 pp |
| `onet-2425-read-catalogs-microfiche-viewers-computer` | 0/123 (0.0%) | 7/123 (5.7%) | 123/123 (100.0%) | +5.7 pp | +94.3 pp |
| `onet-2443-prepare-documents-representation-contracts-purchas` | 16/123 (13.0%) | 7/123 (5.7%) | 123/123 (100.0%) | -7.3 pp | +94.3 pp |
| `onet-2511-maintain-inventory-records` | 31/123 (25.2%) | 26/123 (21.1%) | 123/123 (100.0%) | -4.1 pp | +78.9 pp |
| `onet-2539-track-status-requisitions-contracts-orders` | 28/123 (22.8%) | 26/123 (21.1%) | 123/123 (100.0%) | -1.6 pp | +78.9 pp |
| `onet-2570-compute-financial-fees-interest-service` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-2583-charges-services-requested-collect-deposits` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-2720-monitor-alarm-detect-emergencies-fires` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-2723-schedule-dispatch-crews-equipment-service` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-3416-submit-applications-credit-verification-recommenda` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-3780-examine-legal-data-advisability-defending` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-3967-maintain-records-files-revisions` | 6/123 (4.9%) | 11/123 (8.9%) | 123/123 (100.0%) | +4.1 pp | +91.1 pp |
| `onet-5202-scope-educational-program-offerings-prepare` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-5228-review-interpret-government-codes-develop` | 5/120 (4.2%) | 3/120 (2.5%) | 120/120 (100.0%) | -1.7 pp | +97.5 pp |
| `onet-5303-examine-analyze-tax-assets-liabilities` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-5339-design-electronic-components-software-products` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-730-monitor-insurance-claims-they-settled` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-7388-design-conduct-evaluate-experimental-operational` | 0/123 (0.0%) | 9/123 (7.3%) | 123/123 (100.0%) | +7.3 pp | +92.7 pp |
| `onet-7393-test-verify-hardware-support-peripherals` | 2/123 (1.6%) | 17/123 (13.8%) | 123/123 (100.0%) | +12.2 pp | +86.2 pp |
| `onet-7533-develop-modify-astronomy-programs-public` | 0/126 (0.0%) | 9/126 (7.1%) | 126/126 (100.0%) | +7.1 pp | +92.9 pp |
| `onet-772-review-legal-publications-perform-database` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `onet-8600-compute-estimate-cash-payroll-transportation` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-894-maintain-inventory-spare-parts` | 3/123 (2.4%) | 13/123 (10.6%) | 123/123 (100.0%) | +8.1 pp | +89.4 pp |
| `onet-9351-estimate-measure-light-levels-distances` | 1/123 (0.8%) | 11/123 (8.9%) | 123/123 (100.0%) | +8.1 pp | +91.1 pp |
| `onet-9458-duty-taxes-paid-goods` | 5/123 (4.1%) | 13/123 (10.6%) | 123/123 (100.0%) | +6.5 pp | +89.4 pp |
| `onet-951-identify-develop-evaluate-marketing-strategy` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `onet-9696-develop-sales-plans-introduce-products` | 3/123 (2.4%) | 14/123 (11.4%) | 123/123 (100.0%) | +8.9 pp | +88.6 pp |
| `ops-comms-meeting-action-carry` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `ops-email-autoresponder-loop-guard` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `ops-email-travel-confirm-ics` | 0/123 (0.0%) | 12/123 (9.8%) | 123/123 (100.0%) | +9.8 pp | +90.2 pp |
| `ops-fit-tennis-elo-match-stats` | 4/102 (3.9%) | 8/102 (7.8%) | 102/102 (100.0%) | +3.9 pp | +92.2 pp |
| `ops-hobby-geocache-coord-offset` | 1/123 (0.8%) | 4/123 (3.2%) | 123/123 (100.0%) | +2.4 pp | +96.8 pp |
| `ops-home-child-chore-allowance` | 0/96 (0.0%) | 7/96 (7.3%) | 96/96 (100.0%) | +7.3 pp | +92.7 pp |
| `ops-home-life-admin-suite` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `ops-home-podcast-queue-commute` | 3/123 (2.4%) | 15/123 (12.2%) | 123/123 (100.0%) | +9.8 pp | +87.8 pp |
| `ops-media-broadcast-safe-luma-qa` | 0/102 (0.0%) | 14/102 (13.7%) | 102/102 (100.0%) | +13.7 pp | +86.3 pp |
| `ops-office-comms-ext-b` | 0/120 (0.0%) | 7/120 (5.8%) | 120/120 (100.0%) | +5.8 pp | +94.2 pp |
| `ops-office-comms-ext-c` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `ops-office-comms-ext-d` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `ops-omni-podcast-edit-cut-cues` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `ops-omni-voice-notes-suite` | 1/120 (0.8%) | 3/120 (2.5%) | 120/120 (100.0%) | +1.7 pp | +97.5 pp |
| `ops-personal-life-qa-suite` | 0/120 (0.0%) | 0/120 (0.0%) | 120/120 (100.0%) | +0.0 pp | +100.0 pp |
| `parish-event-calendar-ics` | 3/123 (2.4%) | 9/123 (7.3%) | 123/123 (100.0%) | +4.9 pp | +92.7 pp |
| `po-to-json` | 0/300 (0.0%) | 18/300 (6.0%) | 300/300 (100.0%) | +6.0 pp | +94.0 pp |
| `prop-ins-edu-gov-ext-a` | 6/120 (5.0%) | 5/120 (4.2%) | 120/120 (100.0%) | -0.8 pp | +95.8 pp |
| `prop-ins-edu-gov-suite-a` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `real-chartx-type-audit` | 3/99 (3.0%) | 9/99 (9.1%) | 99/99 (100.0%) | +6.1 pp | +90.9 pp |
| `real-med-scan-triage` | 0/99 (0.0%) | 42/99 (42.4%) | 99/99 (100.0%) | +42.4 pp | +57.6 pp |
| `rental-cap-rate-calc` | 0/108 (0.0%) | 1/108 (0.9%) | 108/108 (100.0%) | +0.9 pp | +99.1 pp |
| `research-lss-synthesis` | 15/51 (29.4%) | 21/51 (41.2%) | 51/51 (100.0%) | +11.8 pp | +58.8 pp |
| `rust-serde-struct-gen` | 1/123 (0.8%) | 12/123 (9.8%) | 123/123 (100.0%) | +8.9 pp | +90.2 pp |
| `sbom-license-policy` | 0/123 (0.0%) | 9/123 (7.3%) | 123/123 (100.0%) | +7.3 pp | +92.7 pp |
| `sec-age-encrypt-decrypt-argv` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `sec-blackbox-exporter-yml` | 0/120 (0.0%) | 19/120 (15.8%) | 120/120 (100.0%) | +15.8 pp | +84.2 pp |
| `sec-cfn-iam-changeset-diff` | 3/120 (2.5%) | 6/120 (5.0%) | 120/120 (100.0%) | +2.5 pp | +95.0 pp |
| `sec-cis-etcd-flag-audit` | 0/123 (0.0%) | 12/123 (9.8%) | 123/123 (100.0%) | +9.8 pp | +90.2 pp |
| `sec-codecov-yaml-lint` | 0/123 (0.0%) | 12/123 (9.8%) | 123/123 (100.0%) | +9.8 pp | +90.2 pp |
| `sec-cpu-numa-thread-pin` | 0/285 (0.0%) | 34/285 (11.9%) | 285/285 (100.0%) | +11.9 pp | +88.1 pp |
| `sec-dracut-mkinitcpio-lint` | 0/120 (0.0%) | 43/120 (35.8%) | 120/120 (100.0%) | +35.8 pp | +64.2 pp |
| `sec-imatrix-calib-corpus-qa` | 9/123 (7.3%) | 17/123 (13.8%) | 123/123 (100.0%) | +6.5 pp | +86.2 pp |
| `sec-k8s-topology-spread-chk` | 0/120 (0.0%) | 14/120 (11.7%) | 120/120 (100.0%) | +11.7 pp | +88.3 pp |
| `sec-kubectl-jsonpath-argv` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `sec-linux-grub-theme-efi` | 0/123 (0.0%) | 15/123 (12.2%) | 123/123 (100.0%) | +12.2 pp | +87.8 pp |
| `sec-local-ca-step-ca-lint` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `sec-macos-pkgbuild-scripts` | 4/117 (3.4%) | 10/117 (8.6%) | 117/117 (100.0%) | +5.1 pp | +91.5 pp |
| `sec-npm-lockfile-integrity` | 3/123 (2.4%) | 30/123 (24.4%) | 123/123 (100.0%) | +21.9 pp | +75.6 pp |
| `sec-ollama-systemd-env-lint` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `sec-poe-switch-cable-drop` | 1/123 (0.8%) | 27/123 (21.9%) | 123/123 (100.0%) | +21.1 pp | +78.0 pp |
| `sec-semantic-release-cfg` | 3/300 (1.0%) | 24/300 (8.0%) | 300/300 (100.0%) | +7.0 pp | +92.0 pp |
| `sec-shell-alias-shadow-audit` | 0/117 (0.0%) | 3/117 (2.6%) | 117/117 (100.0%) | +2.6 pp | +97.4 pp |
| `sec-sops-config-rule-lint` | 0/123 (0.0%) | 11/123 (8.9%) | 123/123 (100.0%) | +8.9 pp | +91.1 pp |
| `sec-tokenizer-json-special-tok` | 0/123 (0.0%) | 18/123 (14.6%) | 123/123 (100.0%) | +14.6 pp | +85.4 pp |
| `sec-win-wslconfig-memory-lint` | 4/117 (3.4%) | 14/117 (12.0%) | 117/117 (100.0%) | +8.6 pp | +88.0 pp |
| `serial-dilution-cfu-calc` | 2/123 (1.6%) | 6/123 (4.9%) | 123/123 (100.0%) | +3.2 pp | +95.1 pp |
| `soil-npk-fertilizer-calc` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `std-arxiv-oai-pmh-xml-extract` | 0/285 (0.0%) | 19/285 (6.7%) | 285/285 (100.0%) | +6.7 pp | +93.3 pp |
| `std-base85-ascii85-z85` | 0/120 (0.0%) | 9/120 (7.5%) | 120/120 (100.0%) | +7.5 pp | +92.5 pp |
| `std-dbt-snapshot-strategy-yaml` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `std-duckdb-csv-sniff-override` | 0/60 (0.0%) | 3/60 (5.0%) | 60/60 (100.0%) | +5.0 pp | +95.0 pp |
| `std-excel-serial-date-convert` | 0/120 (0.0%) | 6/120 (5.0%) | 120/120 (100.0%) | +5.0 pp | +95.0 pp |
| `std-geojson-to-wkb-ewkb-hex` | 0/120 (0.0%) | 3/120 (2.5%) | 120/120 (100.0%) | +2.5 pp | +97.5 pp |
| `std-pcb-creepage-clearance-ipc2221b` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `sw-api-openapi-server-env-lint` | 0/300 (0.0%) | 33/300 (11.0%) | 300/300 (100.0%) | +11.0 pp | +89.0 pp |
| `sw-auth-rbac-privilege-audit` | 0/123 (0.0%) | 9/123 (7.3%) | 123/123 (100.0%) | +7.3 pp | +92.7 pp |
| `sw-db-pg-plan-skew-nodes` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `sw-fw-c-header-abi-size-asserts` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `sw-game-bmfont-fnt-atlas-qa` | 0/120 (0.0%) | 18/120 (15.0%) | 120/120 (100.0%) | +15.0 pp | +85.0 pp |
| `sw-game-lightmap-uv2-overlap-qa` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `sw-game-quest-dag-softlock-qa` | 0/102 (0.0%) | 0/102 (0.0%) | 102/102 (100.0%) | +0.0 pp | +100.0 pp |
| `sw-git-monorepo-pkg-changelog` | 0/123 (0.0%) | 7/123 (5.7%) | 123/123 (100.0%) | +5.7 pp | +94.3 pp |
| `sw-jvm-slf4j-concat-fix` | 0/123 (0.0%) | 9/123 (7.3%) | 123/123 (100.0%) | +7.3 pp | +92.7 pp |
| `sw-mob-ios-bg-modes-audit` | 0/123 (0.0%) | 12/123 (9.8%) | 123/123 (100.0%) | +9.8 pp | +90.2 pp |
| `sw-py-pydantic-v1-to-v2` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `sw-qa-crypto-export-flag-gate` | 1/123 (0.8%) | 35/123 (28.5%) | 123/123 (100.0%) | +27.7 pp | +71.5 pp |
| `sw-ui-fetch-abort-signal-audit` | 0/123 (0.0%) | 2/123 (1.6%) | 123/123 (100.0%) | +1.6 pp | +98.4 pp |
| `sw-ui-popover-anchor-a11y-check` | 0/123 (0.0%) | 3/123 (2.4%) | 123/123 (100.0%) | +2.4 pp | +97.6 pp |
| `terms-arbitration-flag` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |
| `ticket-multichannel-dedupe` | 0/123 (0.0%) | 0/123 (0.0%) | 123/123 (100.0%) | +0.0 pp | +100.0 pp |
| `wireshark-display-filter` | 8/126 (6.3%) | 12/126 (9.5%) | 126/126 (100.0%) | +3.2 pp | +90.5 pp |
| `zotero-bibtex-dedupe` | 0/123 (0.0%) | 6/123 (4.9%) | 123/123 (100.0%) | +4.9 pp | +95.1 pp |

## Reproduce Any Row

```sh
PYTHONPATH=src python3 -m p90 eval <skill-id> --mode both --split heldout --seeds 3 --save
PYTHONPATH=src python3 -m p90 scoreboard --write
```
