# Raw Critique Log

**Status:** Draft for author review. Prepared by Grok Bot for Donovan Baney; authorship and publication decisions rest with the author.

**Date:** 2026-11-28 · **Snapshot:** `docs/critiques/x-posts-snapshot-2026-11-28.json` (retrieved 2026-11-28 13:30:00 UTC / 2026-11-28 8:30:00 AM ET) · **Structured source:** `docs/critiques.json`

This log records every external X post retrieved in the read-only snapshot alongside internal baseline-audit objections, mapped to its verdict, response, and implementation status. The scholarly disputation synthesized from the same structured source lives in [`docs/OBJECTIONS.md`](OBJECTIONS.md).

## Summary Counts

| Dimension | Breakdown |
| --- | --- |
| Verdicts (20 objections) | `valid`: 9, `partly_valid`: 10, `not_valid`: 0, `untested`: 1 |
| Statuses (20 objections) | `implemented_in_this_pr`: 2, `decided_pending`: 11, `rebutted_with_evidence`: 0, `untested`: 6, `open`: 1 |
| Appendix A (non-critical posts) | 26 posts |
| Appendix B (open questions) | 10 items |

## Question 1: Conventional software vs. small language models

| Obj. | Post ID | Handle | Exact Quote / Source | Claim (Plain Words) | Verdict | Response | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `2126663504933638481` | `@technomantics` | "Don't confuse deterministic and programmatic tasks that regular computer tools have been doing for 4 decades." | Many tasks cited as suited to small language models are deterministic and programmatic problems that conventional software has solved for decades; counting them inflates the claim. | `valid` | Valid for any script-solvable task. Claim narrowed via mandatory code_only gate in unmerged PR #8 (d915157; 3/1,010 tested, 0 excluded) and PR #3 (736c058; 36/50 synthetic families excluded, 14/50 model-needed); send-back conceded as code-owned (16/16, 18/18 vs 0/16, 0/18); messy-text re-run and grouped-calculator-toolkit remain untested. | `decided_pending` |
| 2 | `2126661944614793408` | `@v202602` | "these tasks cannot be done in.. code?" | Raises the same boundary objection as a direct question: whether the tasks in scope cannot already be completed in ordinary code. | `partly_valid` | Partly valid: 36/50 synthetic families in unmerged PR #3 (736c058) are code-solvable and excluded, while 14/50 plus tested PR #8 entries (d915157) failed code_only; 1,007 planned catalog rows and messy-text re-runs remain untested. | `decided_pending` |

## Question 2: Tool augmentation, tool-calling reliability, and sandboxing

| Obj. | Post ID | Handle | Exact Quote / Source | Claim (Plain Words) | Verdict | Response | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 3 | `2126663504933638481` | `@technomantics` | "You can augment the smaller models by installing tools they can use." | Small models should be evaluated with installed tools they can invoke rather than restricted to bare text generation. | `valid` | Accepted. Implemented as separate tool_augmented arm in unmerged PR #8 (d915157; public leaked split 69/100 and 81/100 pass, 0 tool_error); sealed split and grouped-calculator-toolkit remain untested. | `decided_pending` |
| 4 | `2126577619500179797` | `@iam_nota_bot` | "That model can't even do proper call tooling inside harness such as oh my pi" | Tool calling by this class of small model is reported to be unreliable in agent harnesses and unsafe to permit outside a strict sandbox. | `partly_valid` | Sandbox concern accepted (closed SHA-256 allowlist + SECURITY.md Stage 1 static/AST + ClamAV gate). Tool-call reliability of reference student is not yet measured; owner's contrary claim is uncommitted and not relied upon. | `untested` |
| 4 | `2126580244585083325` | `@tooeni` | "Sounds interesting, could use as subagent but it’s hit or miss with tool calls" | Tool calling by this class of small model is reported to be unreliable in agent harnesses and unsafe to permit outside a strict sandbox. | `partly_valid` | Sandbox concern accepted (closed SHA-256 allowlist + SECURITY.md Stage 1 static/AST + ClamAV gate). Tool-call reliability of reference student is not yet measured; owner's contrary claim is uncommitted and not relied upon. | `untested` |
| 4 | `2126585503164018754` | `@Koksny` | "It can't even pass a car wash test, it shouldn't be even let to do any tool calls outside of sandbox at all" | Tool calling by this class of small model is reported to be unreliable in agent harnesses and unsafe to permit outside a strict sandbox. | `partly_valid` | Sandbox concern accepted (closed SHA-256 allowlist + SECURITY.md Stage 1 static/AST + ClamAV gate). Tool-call reliability of reference student is not yet measured; owner's contrary claim is uncommitted and not relied upon. | `untested` |

## Question 3: Task depth, context window limits, and thinking-mode latency

| Obj. | Post ID | Handle | Exact Quote / Source | Claim (Plain Words) | Verdict | Response | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 5 | `2126663504933638481` | `@technomantics` | "If textual and not super in-depth, otherwise it loses it mind." | Small models hold together only on shallow textual tasks and break down on in-depth problems. | `partly_valid` | Partly valid; P90 bounds entries by checker and input type rather than an operational definition of depth. Listed as an open question. | `open` |
| 6 | `2126547301770695124` | `@twerpzz` | "the limit is the context window. if it could fit 500k context then yes with a good md skill file it could do good." | Context window size is the binding constraint; task accuracy changes substantially between 32k and 128k context budgets. | `partly_valid` | Partly valid; untested. Existing runs omitted ctx; ctx provenance logging is on branch p90/catalog-v2-2026-11-28 and context ablation is not yet measured. | `untested` |
| 6 | `2126549958677467163` | `@twerpzz` | "got much diff results if i let them have 128k." | Context window size is the binding constraint; task accuracy changes substantially between 32k and 128k context budgets. | `partly_valid` | Partly valid; untested. Existing runs omitted ctx; ctx provenance logging is on branch p90/catalog-v2-2026-11-28 and context ablation is not yet measured. | `untested` |
| 7 | `2126588885736333361` | `@enchiriDYOR` | "Thinking is way too slow on that model and garbles much […] It is a bit more of a classifier for anything semi-serious" | Reasoning ("thinking") mode is too slow and garbles outputs on this model, leaving it suitable mainly as a classifier for semi-serious work. | `partly_valid` | Partly valid; untested. Existing certified runs used think=false; thinking-mode latency/quality benchmark is not yet published. Classifier observation aligns with extraction/classification tasks but does not establish sufficiency. | `untested` |

## Question 4: Detecting hard cases, abstention, send-back, and task routing

| Obj. | Post ID | Handle | Exact Quote / Source | Claim (Plain Words) | Verdict | Response | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 8 | `2126644765256995045` | `@dr_hb_ai` | "90% sounds right, hard part is spotting the other 10% before it answers" | Even if 90% of repetitive tasks succeed, the operational bottleneck is identifying the failing 10% before the model emits an erroneous answer. | `valid` | Valid. Abstain=failure, silent_wrong class, verified send-back metric, and catalog routing with no_match specified on branch p90/catalog-v2-2026-11-28 (not yet measured). Complete-but-ambiguous inputs remain open. | `decided_pending` |
| 9 | `2126633891788374131` | `@CaryPalmerr` | "I tried, even tried a Medusa that rotated them based on task routing. Just relatively low ceiling models." | A prior attempt using a task-routing setup across small models encountered a low capability ceiling (though the author clarified in follow-up posts that they moved off it quickly without investing substantial effort). | `partly_valid` | Partly valid; untested. Post gives no models, tasks, metrics, or sample sizes (shared shortened repo link not reviewed). Planned routing evaluation on branch p90/catalog-v2-2026-11-28 is not yet measured. | `untested` |
| 9 | `2126634576017580249` | `@CaryPalmerr` | "Not at all to say that you are not capable!" *(context)* | A prior attempt using a task-routing setup across small models encountered a low capability ceiling (though the author clarified in follow-up posts that they moved off it quickly without investing substantial effort). | `partly_valid` | Partly valid; untested. Post gives no models, tasks, metrics, or sample sizes (shared shortened repo link not reviewed). Planned routing evaluation on branch p90/catalog-v2-2026-11-28 is not yet measured. | `untested` |
| 9 | `2126634735199822177` | `@CaryPalmerr` | "I tried something like this but I didn't give it a whole lot of effort." *(context)* | A prior attempt using a task-routing setup across small models encountered a low capability ceiling (though the author clarified in follow-up posts that they moved off it quickly without investing substantial effort). | `partly_valid` | Partly valid; untested. Post gives no models, tasks, metrics, or sample sizes (shared shortened repo link not reviewed). Planned routing evaluation on branch p90/catalog-v2-2026-11-28 is not yet measured. | `untested` |

## Question 5: Operational definition of '90% of repetitive tasks' and representativeness

| Obj. | Post ID | Handle | Exact Quote / Source | Claim (Plain Words) | Verdict | Response | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | `2126586618878505104` | `@Sol_Survivr` | "I'd like to learn what these repetitive tasks are." | The population of repetitive tasks covered by the 90% hypothesis was not defined when the claim was stated. | `valid` | Valid; hypothesis lacked an operational definition when posted. Denominator now defined as O*NET/BLS-grounded job kinds (in progress, not in this PR). | `decided_pending` |
| 11 | `2126551494002724976` | `@The_RedW0lf` | "I mean the issue is that SWE and niche workplace stuff dominates X, but regular people are just going to ChatGPT or Google's Gemini "ai mode" on search." | Software-engineering and niche technical workflows dominate social-media discussion and do not represent what most people actually use AI tools for. | `partly_valid` | Partly valid; representativeness is unmeasured. Sampling frame uses O*NET/BLS occupational data rather than X discourse; frequency weighting remains open. | `decided_pending` |
| 12 | `2126648570141200568` | `@joacorob` | "Im doing the same. Key is get owns/goods benchmarks" | Empirical claims about small models are only meaningful when grounded in one's own independently constructed, high-quality benchmarks. | `partly_valid` | Partly valid; P90 uses own verifiable benchmarks, but Q6 documents contamination/public-answer limits being addressed via sealed held-out sets on branch p90/standards-families-2026-11-28. | `decided_pending` |
| 13 | internal | — | Internal baseline audit (2026-11-28), section 5, item 4 | The pilot tasks were selected specifically because they are checkable and format-bound; success on convenience-selected pilot tasks cannot estimate a percentage of all repetitive tasks. | `valid` | Valid. Accepted selection bias; results describe tested entries only. Tested-vs-planned headline merged in PR #2 on main; occupational sampling frame pending. | `decided_pending` |

## Question 6: Soundness of the two currently certified pilot results

| Obj. | Post ID | Handle | Exact Quote / Source | Claim (Plain Words) | Verdict | Response | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 14 | internal | — | Internal baseline audit (2026-11-28), section 5, item 1 | Held-out fixture specifics appear directly inside the distilled skill instructions, and the skills, evaluation splits, and results were added in a single commit, preventing audit of the distillation history. | `valid` | Valid; verified at 99c5f64. Existing 2 skills stay certified per 7:49 AM ET decision while flagged as development-quality evidence; sealed held-out sets live on branch p90/standards-families-2026-11-28 and contamination check is proposed. | `decided_pending` |
| 15 | internal | — | Internal baseline audit (2026-11-28), section 5, items 2, 3, and 6 | Held-out evaluation sets and expected answers are public in the repository, 10 cases across 3 seeds yields far fewer than 30 independent samples, and the bare baseline comparator is weak (one attempt, no format example, no checker loop). | `valid` | Valid. Addressed by sealed held-out splits (p90/standards-families-2026-11-28), stronger comparators (not yet run), and per-arm reporting (p90/catalog-v2-2026-11-28). | `decided_pending` |

## Question 7: Commercial licensing of the student and comparison models

| Obj. | Post ID | Handle | Exact Quote / Source | Claim (Plain Words) | Verdict | Response | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | `2126663504933638481` | `@technomantics` | "But it is not for commerical use." | The Liquid AI LFM models used by Project 90 are not licensed for commercial use, limiting the practical value of the research. | `partly_valid` | Partly valid: LFM Open License v1.0 allows commercial use below US$10M annual revenue and research/non-profit use without threshold. Added Model licenses notes to README.md, generated doc footers, and site/catalog.json in this PR. | `implemented_in_this_pr` |

## Question 8: Hardware scope ('toaster-class') and alternative deployment targets

| Obj. | Post ID | Handle | Exact Quote / Source | Claim (Plain Words) | Verdict | Response | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 17 | `2126550211413610533` | `@twerpzz` | "in my own pc where lfm 2.5 8b can run at 300toks i have 12gb vram so it is starved, got 3/4 vs cloud models" | Memory-constrained consumer hardware (such as 12 GB VRAM) starves larger local models and degrades benchmark outcomes relative to cloud models. | `partly_valid` | Partly valid; untested. Existing runs are from one Apple-silicon host only; CPU-only and GPU sweeps are not yet published. (8B model exceeds the 3.0B toaster cap.) | `untested` |
| 18 | `2126576071797784840` | `@AlbertLath14811` | "Related hypothesis, as ternary these models can run at 100+ tokens per second on a standard CPU." | Alternative deployment hypotheses—running ternary-quantized models at 100+ tokens/second on a standard CPU, or deploying on FPGAs—are proposed alongside the main hypothesis. | `untested` | Untested external proposal; neither ternary CPU throughput nor FPGA deployment is claimed or verified by Project 90. | `untested` |
| 18 | `2126644017647714711` | `@ppkatariya` | "+ FPGA" | Alternative deployment hypotheses—running ternary-quantized models at 100+ tokens/second on a standard CPU, or deploying on FPGAs—are proposed alongside the main hypothesis. | `untested` | Untested external proposal; neither ternary CPU throughput nor FPGA deployment is claimed or verified by Project 90. | `untested` |

## Question 9: Public role-card exhibit (200 roles / 600 outcomes) vs. P90 scope

| Obj. | Post ID | Handle | Exact Quote / Source | Claim (Plain Words) | Verdict | Response | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 19 | `2126673559972114936` | `@technomantics` | "Depends on your use cases. Tap the cards to see more." | What Project 90 should test depends on concrete use cases; a public exhibit of 200 occupational role cards (600 short outcome phrases; Clairvoyance Artisan Cards exhibit by hatcher, clairvoyanceai.com, from a critic's examples) is offered as an illustrative sample. | `valid` | Valid. Classified all 600 outcomes across the 200 role cards, audited direct vs. pattern-proxy baseline matches across dev and second-seed synthetic splits (18 frozen scripts, n=35 each), re-triaged bounded-solver candidates, and mapped O*NET 31.0 in this PR; model runs remain untested. | `implemented_in_this_pr` |

## Question 10: Falsification and Replication

| Obj. | Post ID | Handle | Exact Quote / Source | Claim (Plain Words) | Verdict | Response | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 20 | `2126652168308703324` | `@faizkrisnadi` | "any results yet?" | No results had been published to support the hypothesis at the time it was announced. | `valid` | Valid; root post stated a hypothesis without results. Pre-registered falsification criterion and replication commitment live on branch p90/catalog-v2-2026-11-28; no new results claimed. | `decided_pending` |

## Task-card exhibit: classification

Summary recomputed directly from [`docs/critiques/clairvoyance/outcomes-classified.json`](critiques/clairvoyance/outcomes-classified.json) and [`docs/critiques/clairvoyance/cards.json`](critiques/clairvoyance/cards.json) (Clairvoyance Artisan Cards exhibit by hatcher, `clairvoyanceai.com`, from a critic's examples; full narrative and baseline table in [`docs/critiques/clairvoyance/SUMMARY.md`](critiques/clairvoyance/SUMMARY.md); audit reclassification log in [`docs/critiques/clairvoyance/RECLASSIFICATION-LOG.md`](critiques/clairvoyance/RECLASSIFICATION-LOG.md)). Primary unit of analysis: 600 outcomes across 200 role cards; candidates are model-drafted and unreviewed; only direct-match `no_llm_needed` outcomes are empirically measured.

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

- **O*NET 31.0 lexical mapping:** 178/200 cards matched, 22/200 unmatched (lexical mapping only, not a validated crosswalk); 162 matched cards intersect `taxonomy-kinds.tsv` and 98 link to P90 standards families.

## Appendix A — Replies Reviewed and Judged Not Critical

Every non-`@baney75` post in the snapshot that was not classified as a primary critique is listed below with its disposition reason (including supportive assertions and hardware proposals cross-referenced in Questions 2 and 8).

| Post ID | Handle | Timestamp (UTC / ET) | Reason |
| --- | --- | --- | --- |
| `2126536124315337198` | `@Joeoqbu` | 2026-11-28 04:38:15 UTC / 2026-11-27 11:38:15 PM ET | Asks what the word 'hypothesis' means; definitional question rather than a substantive critique. |
| `2126536180296483081` | `@grok` | 2026-11-28 04:38:29 UTC / 2026-11-27 11:38:29 PM ET | Automated Grok dictionary reply explaining 'hypothesis' to the preceding question; no critique of P90. |
| `2126548377139818894` | `@The_RedW0lf` | 2026-11-28 05:26:57 UTC / 2026-11-28 12:26:57 AM ET | Extends rather than critiques the claim ('I'd go further.'); unverified supportive assertion. |
| `2126585255591051510` | `@SimonTheNoob` | 2026-11-28 07:53:29 UTC / 2026-11-28 2:53:29 AM ET | Conditional agreement ('especially if they are fine tuned'); supportive comment, not an objection. |
| `2126618055715467341` | `@z4hid_archives` | 2026-11-28 10:03:49 UTC / 2026-11-28 5:03:49 AM ET | Anecdotal supportive field report using a prior 2B model for lead collection; unverified and not relied on as evidence. |
| `2126629499454316911` | `@0xkeksgiven` | 2026-11-28 10:49:18 UTC / 2026-11-28 5:49:18 AM ET | Side remark about users defaulting to frontier models for routine tasks; non-critical commentary. |
| `2126629626143203564` | `@0xkeksgiven` | 2026-11-28 10:49:48 UTC / 2026-11-28 5:49:48 AM ET | Lighthearted reaction ('Toaster mentioned'); no substantive claim. |
| `2126633553345826909` | `@Sol_Survivr` | 2026-11-28 11:05:24 UTC / 2026-11-28 6:05:24 AM ET | Expression of interest ('Looking forward to it.'); no claim. |
| `2126635220078035453` | `@CaryPalmerr` | 2026-11-28 11:12:02 UTC / 2026-11-28 6:12:02 AM ET | Offers to share prior routing materials with the author; cooperative offer rather than a critique. |
| `2126636251801387199` | `@The_RedW0lf` | 2026-11-28 11:16:08 UTC / 2026-11-28 6:16:08 AM ET | Humorous 'right tool for the right job' analogy; supportive of the code-first principle. |
| `2126637236980502737` | `@CaryPalmerr` | 2026-11-28 11:20:02 UTC / 2026-11-28 6:20:02 AM ET | Follow-up offering to upload prior code to a repository; not reviewed. |
| `2126640919088927164` | `@CaryPalmerr` | 2026-11-28 11:34:40 UTC / 2026-11-28 6:34:40 AM ET | Shared a shortened link to a repository; external repository was not reviewed. |
| `2126641580748763226` | `@varundaiya` | 2026-11-28 11:37:18 UTC / 2026-11-28 6:37:18 AM ET | Supportive assertion on tool calling extending small-model usefulness; cited in Question 2 ('On the contrary') as an unsupported assertion. |
| `2126644017647714711` | `@ppkatariya` | 2026-11-28 11:46:59 UTC / 2026-11-28 6:46:59 AM ET | Two-word hardware proposal ('+ FPGA'); not a critique, addressed as an untested proposal in Question 8 (Objection 18). |
| `2126646581248319870` | `@Gunjanpaljii` | 2026-11-28 11:57:10 UTC / 2026-11-28 6:57:10 AM ET | Waiting for an update; no claim. |
| `2126648846226956344` | `@0xSero` | 2026-11-28 12:06:10 UTC / 2026-11-28 7:06:10 AM ET | Agreement endorsing the scientific method and referencing the Feynman method; no critique. |
| `2126651019522449747` | `@KolathuRaghuram` | 2026-11-28 12:14:48 UTC / 2026-11-28 7:14:48 AM ET | Reports intent to test on-device for repetitive business workflows; adoption interest, no critique. |
| `2126653525941960868` | `@faizkrisnadi` | 2026-11-28 12:24:46 UTC / 2026-11-28 7:24:46 AM ET | Brief thanks after receiving a link; no claim. |
| `2126653750165024955` | `@the_real_patata` | 2026-11-28 12:25:40 UTC / 2026-11-28 7:25:40 AM ET | Unmodified repost (RT) of the author's scientific-method post; no added claim. |
| `2126653755114533091` | `@Brenogds_` | 2026-11-28 12:25:41 UTC / 2026-11-28 7:25:41 AM ET | Unmodified repost (RT) of the author's scientific-method post; no added claim. |
| `2126659574858162327` | `@WanHL7` | 2026-11-28 12:48:48 UTC / 2026-11-28 7:48:48 AM ET | Different claim about a 27B model (Qwen 3.8 27B), outside Project 90's <=3.0B toaster-class parameter ceiling. |
| `2126659692080619842` | `@SOntheotherside` | 2026-11-28 12:49:16 UTC / 2026-11-28 7:49:16 AM ET | Single-word agreement ('Yup'); no claim. |
| `2126662025027698821` | `@grok` | 2026-11-28 12:58:32 UTC / 2026-11-28 7:58:32 AM ET | Automated Grok reply to a thread participant on combining code and small models; not an independent human critique. |
| `2126663549011579364` | `@iam_nota_bot` | 2026-11-28 13:04:36 UTC / 2026-11-28 8:04:36 AM ET | States 'Base model can't do it 100%. Fine tuned/distilled yeah absolutely': consistent with P90's bare-vs-skill design; note that P90 distills skills as prompt artifacts (`SKILL.md`) rather than fine-tuning model weights (METHODOLOGY.md sections 1 and 3). |
| `2126665585840750887` | `@dialectmaterial` | 2026-11-28 13:12:41 UTC / 2026-11-28 8:12:41 AM ET | Encouragement and interest in future updates; no claim. |
| `2126666192685326732` | `@Gunjanpaljii` | 2026-11-28 13:15:06 UTC / 2026-11-28 8:15:06 AM ET | Brief thanks ('Thanks man'); no claim. |

## Appendix B — Open Critiques We Cannot Yet Answer

1. **Tool-call reliability of the reference student.** Tool-call error rates of the reference student (`LFM3-1.7B`) under a pinned serving runtime, chat template, and closed SHA-256 allowlist have not yet been measured.
2. **Scriptability of planned job kinds.** No `code_only` baseline has yet been attempted across the 1,007 planned catalog entries, so it is unknown how many can be solved at 0 failures by conventional software without an LLM.
3. **Context-length sensitivity and depth bounds.** Sensitivity of <=3B distilled skills to effective context length (`ctx`) and operationalized multi-step task depth has not yet been measured in a controlled ablation.
4. **Complete but ambiguous or out-of-competence inputs.** Verified send-back covers only objectively missing input fields; detecting inputs that are syntactically complete yet ambiguous or beyond the model's competence before emitting a `silent_wrong` answer remains unresolved.
5. **License interpretation for skills and non-profit status.** Whether prompts, `SKILL.md` files, and checkers could ever be construed as 'Derivative Works' under the LFM Open License v1.0, and whether any contributor entity qualifies as a 'Qualified Non-Profit Organization,' require formal legal review rather than technical inference.
6. **Frequency weighting of the job-kind taxonomy.** Whether job kinds in the O*NET/BLS-grounded denominator should be weighted by real-world employment or task frequency, or counted equally once per kind, has not yet been settled.
7. **Thinking-mode latency and quality.** The latency and accuracy trade-off of enabling reasoning ('thinking') mode on tuned `LFM3-1.7B` configurations has not yet been published.
8. **CPU-only, ternary, and FPGA throughput.** CPU-only execution of certified skills has not yet been measured in the repository, and external proposals regarding 100+ tok/s ternary CPU inference or FPGA acceleration remain unverified.
9. **Semantic validity of deterministic checkers.** Deterministic checkers verify format and objective structural constraints, but semantic fidelity of generated natural-language fields (for example, whether a commit description accurately summarizes a diff) is only partly verifiable automatically (internal baseline audit, 2026-11-28, section 5, item 5).
10. **First-attempt vs. post-FIX-retry certification policy.** `CERTIFICATION.md` requires 0 failures across >=30 trials without specifying whether intermediate Layer 1 `FIX:` retries (`max_attempts` up to 3 in `src/p90/runner.py`, `avg_attempts` 1.07–1.20 in existing runs) should also be gated or reported separately as first-attempt pass rates.
