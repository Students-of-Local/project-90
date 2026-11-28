# Clairvoyance Artisan Cards — P90 Task Classification Summary

**Source:** Clairvoyance Artisan Cards exhibit by hatcher, clairvoyanceai.com, from a critic's examples ([PROVENANCE.md](PROVENANCE.md)).

**Status:** Task candidates and rubric-triaged classes (small_model_skill_or_tool, needs_larger_model, not_checkable) are model-drafted and unreviewed hypotheses. Only direct-match no_llm_needed rows are backed by executed frozen stdlib baseline scripts passing n=35 development and n=35 second-seed synthetic instances with 0 failures (assuming structured inputs; unstructured parsing is not covered; the second seed comes from the same synthetic generator and is not independent data). No LLM was run for this classification. The exhibit's 'fit' field (automate/assist/both) is the exhibit author's label and is NOT ground truth.

**Primary unit of analysis:** The **outcome (600 outcomes across 200 role cards)**, because each card represents an occupational role rather than a single task.

**Methodological limitations and audit correction (read alongside all counts):** (a) Every `candidate_task` is formulated over structured input (JSON/tables in, JSON out), so the often-LLM-needing step of turning messy real-world workplace inputs into structured records is **not** covered by any `no_llm_needed` label; (b) all baseline instances are synthetic and were written by the same job that authored the 18 frozen scripts—the validation run is a **second seed from the same generator, not independent data** (17 of 18 scripts achieved 35/35 distinct second-seed instances with 0 dev overlap using deterministic seed counters, whereas `wcag_html_audit` (11 of 35 duplicate dev instances) because its frozen generator draws from 3 fixed color pairs per index; and `numeric_anomaly_detect.py` is transparently flagged `script_revised_after_failure = true` after initial dev-seed failures); (c) pattern-proxy evidence (`proxy_baseline`) demonstrates that a computational pattern is scriptable on another task and is **not** a direct measurement of the outcome it is attached to; and (d) the earlier `200/600` (`33.3%`) `no_llm_needed` figure at commit `5b968f6` was an overstatement because it credited pattern-proxy scripts as direct measurements—it is replaced here by **61/600 (10.2%) direct-match** `no_llm_needed` outcomes, while the **139/600 (23.2%) pattern-proxy** outcomes are reclassified to `small_model_skill_or_tool` (`scriptable_candidate_unmeasured = true`, with `proxy_baseline` preserved), alongside 10 bounded-algorithm outcomes moved out of `needs_larger_model` and 33 existing `small_model_skill_or_tool` outcomes flagged `scriptable_candidate_unmeasured = true` (see `docs/critiques/clairvoyance/RECLASSIFICATION-LOG.md`).

### Outcome Classification (Primary Unit: 600 Outcomes)

| Class | Outcomes | Share | Basis |
| --- | ---: | ---: | --- |
| `no_llm_needed` | 61 | 10.2% | `measured_baseline` (direct match only; 18 frozen stdlib scripts, dev 0/630 & val 0/630 failures) |
| `small_model_skill_or_tool` | 289 | 48.2% | `rubric_triage` (hypothesis; 99 non-scriptable + 190 unmeasured scriptable candidates incl. 139 pattern proxies) |
| `needs_larger_model` | 26 | 4.3% | `rubric_triage` (hypothesis; broad knowledge / code or legal generation / long-context synthesis; no larger model run) |
| `not_checkable` | 224 | 37.3% | `rubric_triage` (no objective acceptance test) |
| **Total** | **600** | **100.0%** | **Checkable candidates: 376/600 (62.7%)** |

### Outcomes by Domain × Class

| Domain | `no_llm_needed` | `small_model_skill_or_tool` | `needs_larger_model` | `not_checkable` | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Administration & HR | 16 | 32 | 0 | 9 | 57 |
| Customer & Marketing | 3 | 28 | 0 | 29 | 60 |
| Education & Media | 2 | 30 | 0 | 28 | 60 |
| Engineering & Industry | 4 | 24 | 2 | 30 | 60 |
| Finance & Legal | 12 | 35 | 5 | 11 | 63 |
| Government & Social | 6 | 37 | 1 | 16 | 60 |
| Healthcare | 6 | 26 | 6 | 22 | 60 |
| Logistics & Agriculture | 1 | 23 | 0 | 36 | 60 |
| Retail & Hospitality | 3 | 32 | 0 | 25 | 60 |
| Software & IT | 8 | 22 | 12 | 18 | 60 |
| **Total** | **61** | **289** | **26** | **224** | **600** |

### Exhibit Author's `fit` Label × Project 90 Outcome Class

*The exhibit's `fit` label (`automate`, `both`, `assist`) is the exhibit author's label and is not ground truth for Project 90.*

| Exhibit `fit` (Cards) | `no_llm_needed` | `small_model_skill_or_tool` | `needs_larger_model` | `not_checkable` | Outcomes |
| --- | ---: | ---: | ---: | ---: | ---: |
| `automate` (12) | 14 | 19 | 0 | 3 | 36 |
| `both` (75) | 33 | 113 | 3 | 76 | 225 |
| `assist` (113) | 14 | 157 | 23 | 145 | 339 |

### Audit Reclassification Summary (Post-`5b968f6` Correction Pass)

Complete row-by-row record of every moved or updated outcome: [`RECLASSIFICATION-LOG.md`](RECLASSIFICATION-LOG.md).

| Change Category | Rows | From -> To |
| --- | ---: | --- |
| Pattern-proxy demotions | 139 | `no_llm_needed` -> `small_model_skill_or_tool` (`scriptable_candidate_unmeasured=true`, `proxy_baseline` preserved) |
| Validation-seed failure demotions | 0 | `no_llm_needed` -> `small_model_skill_or_tool` |
| Bounded-solver re-triage | 10 | `needs_larger_model` -> `small_model_skill_or_tool` (`scriptable_candidate_unmeasured=true`) |
| Structured-input flag updates | 33 | `small_model_skill_or_tool` (`scriptable_candidate_unmeasured: false -> true`) |
| **Total class changes** | **149** | **Total rows logged in `RECLASSIFICATION-LOG.md`: 182** |

### Non-Checkable Reason Breakdown

| Reason | Outcomes |
| --- | ---: |
| `judgment_or_relationship` | 62 |
| `no_ground_truth` | 28 |
| `physical_action` | 62 |
| `requires_private_data` | 28 |
| `subjective_quality` | 44 |

### Frozen Code-Only Baselines: Direct Matches vs. Pattern Proxies (Dev & Second-Seed Synthetic Splits)

- **Prior overstatement (`5b968f6`):** `200/600` outcomes were previously credited as `no_llm_needed` without separating direct matches from pattern proxies.
- **Corrected direct-match `no_llm_needed` outcomes:** **61 / 600** (10.2%) — backed by direct-match frozen scripts passing both dev and second-seed synthetic splits with 0 failures.
- **Pattern-proxy outcomes (reclassified to `small_model_skill_or_tool`):** **139 / 600** (23.2%) — preserved in `proxy_baseline` with `scriptable_candidate_unmeasured = true`.
- **Total unmeasured scriptable candidates in `small_model_skill_or_tool`:** **190** (139 pattern-proxy + 10 re-triaged from `needs_larger_model` + 41 originally in `small_model_skill_or_tool`).
- **Distinct frozen stdlib scripts run:** 18 scripts × 35 dev instances (0/630 failures) + 35 second-seed synthetic instances from `p90-clairvoyance-val-v1:<baseline_id>[:<counter>]` (0/630 failures; second seed from the same generator, not independent data; 17/18 scripts have 35 distinct / 0 dev overlap, `wcag_html_audit` has 35 distinct / 11 dev overlap).
- **Scripts revised after initial dev failure (`script_revised_after_failure = true`):** 1 (`numeric_anomaly_detect`).

| Baseline Script | Direct | Proxy | Dev (fail/n) | Val 2nd-Seed (fail/n, dist, ovlp) | Val Seed Source (`seed`) | Revised After Failure | SHA-256 (prefix) |
| --- | ---: | ---: | ---: | ---: | --- | :---: | --- |
| `docs/critiques/clairvoyance/baselines/calendar_slot_matcher.py` | 6 | 7 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:calendar_slot_matcher` (`3044449534`) | `false` | `4039a40b9810` |
| `docs/critiques/clairvoyance/baselines/cpm_eta_pricing.py` | 2 | 9 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:cpm_eta_pricing` (`1404652304`) | `false` | `cc06509545e6` |
| `docs/critiques/clairvoyance/baselines/deadline_obligation_tracker.py` | 7 | 9 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:deadline_obligation_tracker` (`2118858285`) | `false` | `654fe92ca797` |
| `docs/critiques/clairvoyance/baselines/eligibility_dti_rules.py` | 2 | 13 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:eligibility_dti_rules:2` (`4126739815`) | `false` | `7a95c7afa2f3` |
| `docs/critiques/clairvoyance/baselines/healthcare_claim_edits.py` | 4 | 1 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:healthcare_claim_edits` (`215799960`) | `false` | `c530b01883e6` |
| `docs/critiques/clairvoyance/baselines/ledger_three_way_match.py` | 1 | 8 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:ledger_three_way_match` (`3369240247`) | `false` | `d1206078def8` |
| `docs/critiques/clairvoyance/baselines/metadata_webvtt_ops.py` | 3 | 10 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:metadata_webvtt_ops` (`1942455444`) | `false` | `3e89181721e2` |
| `docs/critiques/clairvoyance/baselines/numeric_anomaly_detect.py` | 4 | 15 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:numeric_anomaly_detect` (`446594939`) | `true` | `a1e7218ce5f2` |
| `docs/critiques/clairvoyance/baselines/payroll_overtime_calc.py` | 2 | 2 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:payroll_overtime_calc` (`1328191628`) | `false` | `913a35c27e8a` |
| `docs/critiques/clairvoyance/baselines/rate_fee_calculator.py` | 3 | 3 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:rate_fee_calculator:11` (`435494264`) | `false` | `42bce355febe` |
| `docs/critiques/clairvoyance/baselines/rbac_network_audit.py` | 5 | 3 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:rbac_network_audit` (`2975584961`) | `false` | `80b68abf14bc` |
| `docs/critiques/clairvoyance/baselines/record_clean_dedup.py` | 2 | 5 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:record_clean_dedup` (`2015966390`) | `false` | `c893a35a87af` |
| `docs/critiques/clairvoyance/baselines/schedule_reminder_plan.py` | 8 | 11 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:schedule_reminder_plan` (`3945746677`) | `false` | `93198eb0613d` |
| `docs/critiques/clairvoyance/baselines/tabular_schema_validate.py` | 2 | 23 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:tabular_schema_validate` (`3447232759`) | `false` | `4b66e8edb1d2` |
| `docs/critiques/clairvoyance/baselines/tax_kpi_segment.py` | 3 | 9 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:tax_kpi_segment:1182` (`774518880`) | `false` | `d2cf4a223358` |
| `docs/critiques/clairvoyance/baselines/training_attendance_audit.py` | 2 | 7 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:training_attendance_audit:1` (`2154451297`) | `false` | `dd239ed741dd` |
| `docs/critiques/clairvoyance/baselines/version_retention_index.py` | 2 | 3 | 0/35 | 0/35 (35 dist, 0 ovlp) | `p90-clairvoyance-val-v1:version_retention_index` (`2559121703`) | `false` | `cb131b38b072` |
| `docs/critiques/clairvoyance/baselines/wcag_html_audit.py` | 3 | 1 | 0/35 | 0/35 (35 dist, 11 ovlp) | `p90-clairvoyance-val-v1:wcag_html_audit` (`4286696364`) | `false` | `1ffaa3ab5936` |

### Per-Card Roll-Up & O*NET 31.0 Lexical Mapping (200 Role Cards)

Full 200-row table: [`cards-classified.csv`](cards-classified.csv). Modal class tie-breaking resolves toward the more demanding class (`not_checkable > needs_larger_model > small_model_skill_or_tool > no_llm_needed`).

- **Modal class across 200 cards:** `not_checkable`: 87, `needs_larger_model`: 8, `small_model_skill_or_tool`: 96, `no_llm_needed`: 9.
- **O*NET 31.0 lexical mapping:** **178 / 200** cards matched; **22 / 200** cards left unmatched (lexical mapping only, not a validated crosswalk; Jaccard threshold `0.6`).
- **Intersection with Project 90 DWA taxonomy (`taxonomy-kinds.tsv`):** 162 / 178 matched cards linked to >= 1 taxonomy kind; 98 / 178 linked to >= 1 P90 standards family via IWA prefix.
- **Match methods:** `exact_normalized_reported_title`: 131, `exact_token_set_primary`: 32, `token_jaccard_reported_title`: 15, `unmatched`: 22.
- **Unmatched cards (22):** #8 Meeting coordinator, #15 Talent sourcer, #16 Resume screener, #17 Learning administrator, #18 Timekeeping specialist, #19 Employee-helpdesk agent, #24 Expense auditor, #28 Audit associate, #30 FP&A analyst, #42 Technical-support agent, #77 Identity-and-access administrator, #92 Construction scheduler, #98 Grid operator, #153 Fleet dispatcher, #163 Rail dispatcher, #177 Fisheries observer, #179 Mining operations controller, #181 Government benefits caseworker, #183 Permit clerk, #194 Diplomatic officer, #197 Accessibility specialist, #200 Ethics and AI-governance analyst.

### Additional Limitations

1. **Roles are not tasks:** Each card is an occupational role summarized by three short descriptive phrases rather than formal task specifications.
2. **Model-drafted and unreviewed candidates:** Every one-sentence `candidate_task` and every rubric-triaged label (`small_model_skill_or_tool`, `needs_larger_model`, `not_checkable`) is an unreviewed draft hypothesis.
3. **No LLM runs performed:** Neither `<= 3B` nor larger-model evaluations were executed for this classification; only direct-match `no_llm_needed` outcomes are empirically measured.
4. **Exhibit `fit` labels are not ground truth:** `automate` / `assist` / `both` reflect the exhibit author's assessment and are reported solely for comparison.
5. **Lexical O*NET mapping:** Card-name-to-O*NET-SOC linking uses deterministic string/token matching (threshold 0.60) and is not a human-validated occupational crosswalk.
