# Clairvoyance Artisan Cards — P90 Task Classification Summary

**Source:** Clairvoyance Artisan Cards exhibit by hatcher, clairvoyanceai.com, from a critic's examples ([PROVENANCE.md](PROVENANCE.md)).

**Status:** Task candidates and rubric-triaged classes (small_model_skill_or_tool, needs_larger_model, not_checkable) are model-drafted and unreviewed hypotheses. Only no_llm_needed rows are backed by executed stdlib baseline scripts (n >= 30 synthetic instances, 0 failures). No LLM was run for this classification. The exhibit's 'fit' field (automate/assist/both) is the exhibit author's label and is NOT used as ground truth.

**Primary unit of analysis:** The **outcome (600 outcomes across 200 role cards)**, because each card represents an occupational role rather than a single task.

### Outcome Classification (Primary Unit: 600 Outcomes)

| Class | Outcomes | Share | Basis |
| --- | ---: | ---: | --- |
| `no_llm_needed` | 200 | 33.3% | `measured_baseline` (18 stdlib scripts, n=35 each, 0 failures) |
| `small_model_skill_or_tool` | 140 | 23.3% | `rubric_triage` (hypothesis; includes 8 unmeasured scriptable candidates) |
| `needs_larger_model` | 36 | 6.0% | `rubric_triage` (hypothesis; no larger model run) |
| `not_checkable` | 224 | 37.3% | `rubric_triage` (no objective acceptance test) |
| **Total** | **600** | **100.0%** | **Checkable candidates: 376/600 (62.7%)** |

### Outcomes by Domain × Class

| Domain | `no_llm_needed` | `small_model_skill_or_tool` | `needs_larger_model` | `not_checkable` | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Administration & HR | 25 | 22 | 1 | 9 | 57 |
| Customer & Marketing | 10 | 21 | 0 | 29 | 60 |
| Education & Media | 16 | 16 | 0 | 28 | 60 |
| Engineering & Industry | 17 | 7 | 6 | 30 | 60 |
| Finance & Legal | 29 | 18 | 5 | 11 | 63 |
| Government & Social | 25 | 18 | 1 | 16 | 60 |
| Healthcare | 19 | 13 | 6 | 22 | 60 |
| Logistics & Agriculture | 17 | 4 | 3 | 36 | 60 |
| Retail & Hospitality | 26 | 7 | 2 | 25 | 60 |
| Software & IT | 16 | 14 | 12 | 18 | 60 |
| **Total** | **200** | **140** | **36** | **224** | **600** |

### Exhibit Author's `fit` Label × Project 90 Outcome Class

*The exhibit's `fit` label (`automate`, `both`, `assist`) is the exhibit author's label and is not ground truth for Project 90.*

| Exhibit `fit` (Cards) | `no_llm_needed` | `small_model_skill_or_tool` | `needs_larger_model` | `not_checkable` | Outcomes |
| --- | ---: | ---: | ---: | ---: | ---: |
| `automate` (12) | 27 | 6 | 0 | 3 | 36 |
| `both` (75) | 94 | 49 | 6 | 76 | 225 |
| `assist` (113) | 79 | 85 | 30 | 145 | 339 |

### Non-Checkable Reason Breakdown

| Reason | Outcomes |
| --- | ---: |
| `judgment_or_relationship` | 62 |
| `no_ground_truth` | 28 |
| `physical_action` | 62 |
| `requires_private_data` | 28 |
| `subjective_quality` | 44 |

### Measured Code-Only Baselines (`no_llm_needed`)

- **Outcomes backed by measured `code_only` baselines:** 200 / 600 (total failures: 0).
- **Distinct stdlib baseline scripts run:** 18 scripts × 35 synthetic instances = 630 total baseline trials (0 failures).
- **Unmeasured scriptable candidates:** 8 outcomes (retained in `small_model_skill_or_tool` with `scriptable_candidate_unmeasured: true`, never labeled `no_llm_needed`).

| Baseline Script | Outcomes | n | Failures | Seed | P90 Standards Family | SHA-256 (prefix) |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| `docs/critiques/clairvoyance/baselines/calendar_slot_matcher.py` | 13 | 35 | 0 | `2026112804` | `ics-rrule-expand` | `4039a40b9810` |
| `docs/critiques/clairvoyance/baselines/cpm_eta_pricing.py` | 11 | 35 | 0 | `2026112816` | — | `cc06509545e6` |
| `docs/critiques/clairvoyance/baselines/deadline_obligation_tracker.py` | 16 | 35 | 0 | `2026112812` | — | `654fe92ca797` |
| `docs/critiques/clairvoyance/baselines/eligibility_dti_rules.py` | 15 | 35 | 0 | `2026112811` | — | `7a95c7afa2f3` |
| `docs/critiques/clairvoyance/baselines/healthcare_claim_edits.py` | 5 | 35 | 0 | `2026112815` | `npi-check-digit` | `c530b01883e6` |
| `docs/critiques/clairvoyance/baselines/ledger_three_way_match.py` | 9 | 35 | 0 | `2026112809` | — | `d1206078def8` |
| `docs/critiques/clairvoyance/baselines/metadata_webvtt_ops.py` | 13 | 35 | 0 | `2026112818` | `isbn-10-13-convert` | `3e89181721e2` |
| `docs/critiques/clairvoyance/baselines/numeric_anomaly_detect.py` | 19 | 35 | 0 | `2026112803` | — | `a1e7218ce5f2` |
| `docs/critiques/clairvoyance/baselines/payroll_overtime_calc.py` | 4 | 35 | 0 | `2026112808` | — | `913a35c27e8a` |
| `docs/critiques/clairvoyance/baselines/rate_fee_calculator.py` | 6 | 35 | 0 | `2026112810` | — | `42bce355febe` |
| `docs/critiques/clairvoyance/baselines/rbac_network_audit.py` | 8 | 35 | 0 | `2026112813` | `cidr-subnet-calc` | `80b68abf14bc` |
| `docs/critiques/clairvoyance/baselines/record_clean_dedup.py` | 7 | 35 | 0 | `2026112802` | — | `c893a35a87af` |
| `docs/critiques/clairvoyance/baselines/schedule_reminder_plan.py` | 19 | 35 | 0 | `2026112805` | — | `93198eb0613d` |
| `docs/critiques/clairvoyance/baselines/tabular_schema_validate.py` | 25 | 35 | 0 | `2026112801` | `json-schema-validate-report` | `4b66e8edb1d2` |
| `docs/critiques/clairvoyance/baselines/tax_kpi_segment.py` | 12 | 35 | 0 | `2026112817` | — | `d2cf4a223358` |
| `docs/critiques/clairvoyance/baselines/training_attendance_audit.py` | 9 | 35 | 0 | `2026112807` | — | `dd239ed741dd` |
| `docs/critiques/clairvoyance/baselines/version_retention_index.py` | 5 | 35 | 0 | `2026112806` | `semver-precedence-sort` | `cb131b38b072` |
| `docs/critiques/clairvoyance/baselines/wcag_html_audit.py` | 4 | 35 | 0 | `2026112814` | `css-color-convert` | `1ffaa3ab5936` |

### Per-Card Roll-Up & O*NET 31.0 Lexical Mapping (200 Role Cards)

Full 200-row table: [`cards-classified.csv`](cards-classified.csv). Modal class tie-breaking resolves toward the more demanding class (`not_checkable > needs_larger_model > small_model_skill_or_tool > no_llm_needed`).

- **Modal class across 200 cards:** `not_checkable`: 105, `needs_larger_model`: 8, `small_model_skill_or_tool`: 32, `no_llm_needed`: 55.
- **O*NET 31.0 lexical mapping:** **178 / 200** cards matched; **22 / 200** cards left unmatched (lexical mapping only, not a validated crosswalk; Jaccard threshold `0.6`).
- **Intersection with Project 90 DWA taxonomy (`taxonomy-kinds.tsv`):** 162 / 178 matched cards linked to >= 1 taxonomy kind; 98 / 178 linked to >= 1 P90 standards family via IWA prefix.
- **Match methods:** `exact_normalized_reported_title`: 131, `exact_token_set_primary`: 32, `token_jaccard_reported_title`: 15, `unmatched`: 22.
- **Unmatched cards (22):** #8 Meeting coordinator, #15 Talent sourcer, #16 Resume screener, #17 Learning administrator, #18 Timekeeping specialist, #19 Employee-helpdesk agent, #24 Expense auditor, #28 Audit associate, #30 FP&A analyst, #42 Technical-support agent, #77 Identity-and-access administrator, #92 Construction scheduler, #98 Grid operator, #153 Fleet dispatcher, #163 Rail dispatcher, #177 Fisheries observer, #179 Mining operations controller, #181 Government benefits caseworker, #183 Permit clerk, #194 Diplomatic officer, #197 Accessibility specialist, #200 Ethics and AI-governance analyst.

### Limitations

1. **Roles are not tasks:** Each card is an occupational role summarized by three short descriptive phrases rather than formal task specifications.
2. **Model-drafted and unreviewed candidates:** Every one-sentence `candidate_task` and every rubric-triaged label (`small_model_skill_or_tool`, `needs_larger_model`, `not_checkable`) is an unreviewed draft hypothesis.
3. **No LLM runs performed:** Neither `<= 3B` nor larger-model evaluations were executed for this classification; only `no_llm_needed` outcomes are empirically measured (via synthetic `code_only` baselines).
4. **Synthetic baselines test the formulated candidate, not real-world messiness:** Passing 35 synthetic instances proves the formulated task is scriptable, not that unstructured workplace inputs require no parsing.
5. **Exhibit `fit` labels are not ground truth:** `automate` / `assist` / `both` reflect the exhibit author's assessment and are reported solely for comparison.
6. **Lexical O*NET mapping:** Card-name-to-O*NET-SOC linking uses deterministic string/token matching (threshold 0.60) and is not a human-validated occupational crosswalk.
