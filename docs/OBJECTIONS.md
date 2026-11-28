# Objections and Replies

**Status:** Draft for author review. Prepared by Grok Bot for Donovan Baney; authorship and publication decisions rest with the author.

**Date:** 2026-11-28

External critiques were collected via a read-only X API v2 search covering the conversation of the root hypothesis post[^1], its quote posts, and direct replies to the project author, retrieved on 2026-11-28 at approximately 8:30 AM ET (13:30 UTC) and preserved verbatim in the repository snapshot (`docs/critiques/x-posts-snapshot-2026-11-28.json`). Internal methodological objections from the project's baseline audit (2026-11-28) are included alongside public critiques under the same disputation format. In the body of this document, objections are examined strictly by argument; social-media handles, post identifiers, UTC and ET timestamps, and canonical URLs appear exclusively in the numbered Source notes at the end. Every non-author post in the snapshot is accounted for either in an objection below or in Appendix A of the raw critique log ([`docs/CRITIQUES.md`](CRITIQUES.md)).

## Question 1. Whether tasks that conventional software already performs belong in the claim?

### Objection 1.

Many tasks cited as suited to small language models are deterministic and programmatic problems that conventional software has solved for decades; counting them inflates the claim.

> "Don't confuse deterministic and programmatic tasks that regular computer tools have been doing for 4 decades." [^2]

### Objection 2.

Raises the same boundary objection as a direct question: whether the tasks in scope cannot already be completed in ordinary code.

> "these tasks cannot be done in.. code?" [^3]

### On the contrary,

The existence of a deterministic checker does not imply the existence of a deterministic solver. A formal specification such as [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) (verified HTTP 200 on 2026-11-28) defines syntactic validity while leaving the semantic summary open: "The description is a short summary of the code changes, e.g., fix: array parsing issue when multiple spaces were contained in string." A grammar validator can verify that a string conforms to the specification, but it cannot by itself synthesize an accurate natural-language summary of an arbitrary code diff. Empirical `code_only` baselines on unmerged PRs #3 (`736c058`, `registry/families.json`) and #8 (`d915157`, `registry/catalog.v2.json`) bear out this split: across 50 standards-verified task families, 36 pass `code_only` at 0 failures and are excluded from the claim, while 14 families involving unstructured prose, citation, clinical, or remittance extraction before deterministic checking fail `code_only` (for example, `bibtex-from-crossref` passes 46/125 public and 8/55 sealed under `families/bibtex-from-crossref/solve_code.py`), as do the tested catalog entries (`conventional-commit`: 70/100; `invoice-extract`: 90/100). The project author's stated position in the thread is that the project combines scripts for the models to run with skills and prompts[^4].

### I answer that,

The objection is valid for every task that conventional software already solves at 0 failures, and Project 90 narrows its claim accordingly to the **verifiable-but-not-scriptable** slice. **Verifiability**—the existence of a deterministic checker cheaper to run than generating a solution—is necessary for inclusion. **Scriptability**—the existence of a deterministic solver that passes the same checker at 0 failures—disqualifies a task from the small-model claim. The model's role is restricted to what code cannot yet do reliably (unstructured extraction, tool routing, fluent text), while deterministic code performs everything it can do faster, cheaper, and exactly. This aligns with the project author's stated position in the thread that the project combines scripts for the models to run with skills and prompts[^4].

**Code-first exclusion mechanism (unmerged branch `p90/catalog-v2-2026-11-28`, [PR #8](https://github.com/Students-of-Local/project-90/pull/8), head `d915157`):** Schema v2 (`schemas/catalog-entry.v2.json`) requires `baselines.code_only` on every catalog entry, and the validation gate (`src/p90/catalog_v2.py`) enforces that `code_only.failures == 0` with `n > 0` on the `certification` or `sealed` split implies `llm_needed == false`. Any such entry is excluded from the Project 90 claim and reported as "no LLM needed." In `registry/catalog.v2.json`, 3 entries are currently `tested` (`conventional-commit`, `invoice-extract`, `receipt-extract`) and 1,007 are `planned`; scriptable entries excluded so far: **0** (all tested `code_only` baselines failed the 0-failure bar: `conventional-commit` 70/100 pass, 30 `silent_wrong`, CP95(K)=0.6066 in `results/e2e/conventional-commit/20261128T131206Z-code_only.json`; `invoice-extract` 90/100 pass, 10 `format_error`, CP95(K)=0.3942 in `results/e2e/invoice-extract/20261128T131220Z-code_only.json`); tested coverage is **3/1,010 (0.30%)**.

**Standards-family scan (unmerged branch `p90/standards-families-2026-11-28`, [PR #3](https://github.com/Students-of-Local/project-90/pull/3), head `736c058`, `registry/families.json`):** Across **50** standards-verified families, **36** are `code_solvable` (`llm_needed: false`, 0 failures across all 125 public and 55 sealed instances per family) and are excluded from the claim, while **14** need a model (`llm_needed: true`). By tranche: **Tranche 1** has 31 of 41 code-solvable and 10 needing a model; **Tranche 2** has 5 of 9 code-solvable and 4 needing a model. The 14 model-needed families are those requiring unstructured prose, citation, clinical, or remittance extraction before deterministic checking, where the `code_only` arm passed fewer instances (for example, `bibtex-from-crossref` passed 46/125 public and 8/55 sealed under `families/bibtex-from-crossref/solve_code.py`).

**Tool-augmented arm and unimplemented calculator-toolkit intent (unmerged [PR #8](https://github.com/Students-of-Local/project-90/pull/8), head `d915157`):** The `tool_augmented` arm (`src/p90/e2e.py`) gives the model `SKILL.md` plus `tools_allowed` (`tools/commit_tools.py`, `tools/invoice_tools.py`) via OpenAI-style function calling for up to 4 tool turns (`max_tool_turns = 4`), counting any tool-call error or loop-limit exhaustion as `tool_error`; it is reported separately from `bare`, `skill`, and `code_plus_model`. Measured results exist only on the **public held-out (leaked), not sealed** split (`N = 100` trials over `K = 10` unique instances, where PR #8 headlines one-sided 95% Clopper-Pearson upper bound CP95(K) over `K` unique instances; 0/10 unique failures corresponds to CP95(K) = 0.2589): `conventional-commit` `tool_augmented` reached **69/100 pass (69.0%)**, 31 `format_error`, 0 `tool_error`, **CP95(K) = 0.6965** (CP95(N) = 0.3947; `results/e2e/conventional-commit/20261128T134156Z-tool_augmented.json`), and `invoice-extract` `tool_augmented` reached **81/100 pass (81.0%)**, 19 `format_error`, 0 `tool_error`, **CP95(K) = 0.5069** (CP95(N) = 0.2662; `results/e2e/invoice-extract/20261128T135526Z-tool_augmented.json`). A grouped-calculator-toolkit variant (deterministic tool groups where the model only routes and fills in arguments) is **not present in any pushed PR or branch** as of 2026-11-28 9:40 AM ET: it is a design intent, **not yet measured, no number claimed**, distinct from the existing `tool_augmented` arm in [PR #8](https://github.com/Students-of-Local/project-90/pull/8).

**Concession on incomplete-input send-back (unmerged [PR #8](https://github.com/Students-of-Local/project-90/pull/8), head `d915157`, public held-out leaked split + ablated incomplete inputs):** When incomplete inputs are included, deterministic `code_only` pre-checking caught missing inputs **16/16** on `conventional-commit` (CP95(K) = 0.2719; `results/e2e/conventional-commit/20261128T131213Z-code_only-sendback.json`) and **18/18** on `invoice-extract` (CP95(K) = 0.1698; `results/e2e/invoice-extract/20261128T131227Z-code_only-sendback.json`). By contrast, `code_plus_model` sent back correctly **0/16** on `conventional-commit` (`16 silent_wrong`, CP95(K) = 0.7743; `results/e2e/conventional-commit/20261128T134257Z-code_plus_model-sendback.json`) and **0/18** on `invoice-extract` (`14 silent_wrong` + `4 send_back_wrong`, CP95(K) = 0.8367; `results/e2e/invoice-extract/20261128T135758Z-code_plus_model-sendback.json`), so neither entry achieves 0 failures once incomplete inputs are included. We state plainly that this is a concession: the reliable part of incomplete-input detection is deterministic code, and the small model is not trusted for it.

**Caveats and threats to validity:** (1) The family and baseline instances are templated and synthetic, which inflates apparent code-solvability because a regex or parser looks easier on templated text than on messy real-world text; a messy-text re-run is pending and not done, so no claim is made that the 36/50 ratio holds on messy real-world text. (2) Scriptability is existential—a failed `code_only` baseline proves only that the recorded script failed, not that no deterministic solver exists. (3) An internal baseline audit (2026-11-28, section 5, item 8) documented a confound in `skills/conventional-commit/scripts/render.py` (`_deterministic_type_from_diff`), which deterministically derives 4 of 10 held-out commit types (`docs`, `test`, `ci`, `build`) from file paths, mixing script logic with model output in the earlier 30/30 score.

### Reply to Objection 1.

*Verdict: Valid (`valid`) · Status: Decided (pending) (`decided_pending`)*

Valid for every task that conventional software solves at 0 failures. Project 90 narrows its claim strictly to the verifiable-but-not-scriptable slice via the mandatory `baselines.code_only` arm and `llm_needed == false` exclusion gate in unmerged [PR #8](https://github.com/Students-of-Local/project-90/pull/8) (`d915157`, `schemas/catalog-entry.v2.json`, `src/p90/catalog_v2.py`: 3 tested / 1,007 planned, 0 scriptable excluded so far, 3/1,010 = 0.30% coverage) and the 50-family scan in unmerged [PR #3](https://github.com/Students-of-Local/project-90/pull/3) (`736c058`, `registry/families.json`: 36/50 code-solvable excluded, 14/50 model-needed; Tranche 1: 31/41 code-solvable, 10 model-needed; Tranche 2: 5/9 code-solvable, 4 model-needed). Incomplete-input send-back (`code_only` 16/16 and 18/18 vs. `code_plus_model` 0/16 and 0/18 in PR #8) is conceded as code-owned, not model-trusted. Caveats: synthetic/templated instances inflate code-solvability (messy-text re-run pending; no claim that 36/50 holds on messy text), `skills/conventional-commit/scripts/render.py` derives 4/10 held-out commit types deterministically from file paths, and the grouped-calculator-toolkit variant is design intent only (not yet measured, no number claimed). Status: `decided_pending` (mechanism and scans live on unmerged PR #8 and PR #3; not implemented in PR #5, though PR #5 applies the same exclusion rule to the public exhibit in Question 9).

### Reply to Objection 2.

*Verdict: Partly valid (`partly_valid`) · Status: Decided (pending) (`decided_pending`)*

Partly valid, with the same code-first exclusion rule as Reply to Objection 1. Many tasks can indeed be done in plain code: in the synthetic 50-family scan (unmerged [PR #3](https://github.com/Students-of-Local/project-90/pull/3), `736c058`, `registry/families.json`), 36 of 50 families (31/41 Tranche 1, 5/9 Tranche 2) reached 0 failures under `code_only` and are excluded from the claim. However, the broader premise that all tasks in scope can be done in code is not supported by the recorded `code_only` baseline attempts on the tested unstructured-extraction tasks (14 of 50 families failed `code_only`, e.g., `bibtex-from-crossref` 46/125 public and 8/55 sealed; in unmerged [PR #8](https://github.com/Students-of-Local/project-90/pull/8), `d915157`, `conventional-commit` `code_only` reached 70/100 and `invoice-extract` `code_only` reached 90/100; note that scriptability is existential, so failed baseline attempts do not prove no script exists) and remains untested across the 1,007 planned rows of `registry/catalog.v2.json` and on messy real-world text (messy-text re-run pending; no claim that 36/50 holds on messy text). Note also the `tool_augmented` arm in PR #8 (69/100 pass, CP95(K)=0.6965 on `conventional-commit`; 81/100 pass, CP95(K)=0.5069 on `invoice-extract`, public leaked split) and the `render.py` 4/10 file-path confound. Status: `decided_pending` (unmerged PR #8 and PR #3; messy-text re-run and 1,007 planned entries untested).

## Question 2. Whether small models should be augmented with tools, and whether tool use by small models is reliable?

### Objection 3.

Small models should be evaluated with installed tools they can invoke rather than restricted to bare text generation.

> "You can augment the smaller models by installing tools they can use." [^2]

### Objection 4.

Tool calling by this class of small model is reported to be unreliable in agent harnesses and unsafe to permit outside a strict sandbox.

> "That model can't even do proper call tooling inside harness such as oh my pi" [^5]

> "Sounds interesting, could use as subagent but it’s hit or miss with tool calls" [^6]

> "It can't even pass a car wash test, it shouldn't be even let to do any tool calls outside of sandbox at all" [^7]

### On the contrary,

One participant in the thread asserted that tool calling substantially increases the utility of small models: "true, toolcalling extends the usefulness of small model far more than general knowledge will ever do."[^8] This statement is recorded as an unsupported assertion rather than empirical evidence.

### I answer that,

Tool augmentation is permitted in Project 90 and measured as its own experimental condition, never merged into other arms. Under the study design decided at 8:27 AM ET on 2026-11-28, each catalog entry may declare `tools_allowed` as a closed allowlist of `{name, script_path, sha256, json_schema}` entries. Execution is restricted exclusively to those SHA-256-pinned scripts. Any tool-calling defect—malformed call syntax, unknown tool name, invalid arguments, tool exception, or loop-limit exhaustion—is counted as a failure under its own failure class, `tool_error`.

All experimental arms are reported side by side: `code_only`, `bare`, `skill`, `code_plus_model`, and `tool_augmented`. The primary non-tool arms do not rely on model-initiated tool calling; in `code_plus_model`, the evaluation harness—not the model—invokes deterministic rendering or checking scripts.

Stated limitation: `tool_augmented` results depend on whether the serving runtime and chat template support function calling for the specific student model. When a runtime does not support tool calling for a model, the arm is reported explicitly as "not supported" together with the server error, rather than recorded as zero or silently omitted.

### Reply to Objection 3.

*Verdict: Valid (`valid`) · Status: Decided (pending) (`decided_pending`)*

Valid. Tool augmentation is implemented as a separate `tool_augmented` arm governed by a closed, SHA-256-pinned `tools_allowed` allowlist (`tools/commit_tools.py`, `tools/invoice_tools.py`, up to 4 tool turns) in unmerged [PR #8](https://github.com/Students-of-Local/project-90/pull/8) (`d915157`, `src/p90/e2e.py`). Initial runs on the public held-out (leaked), not sealed split reached 69/100 pass on `conventional-commit` (CP95(K) = 0.6965) and 81/100 pass on `invoice-extract` (CP95(K) = 0.5069), with 0 `tool_error` and all failures in `format_error` (see Question 1). Clean sealed-split evaluation and the grouped-calculator-toolkit design intent remain not yet measured (no number claimed). Status: `decided_pending` (on unmerged PR #8; not implemented in PR #5).

### Reply to Objection 4.

*Verdict: Partly valid (`partly_valid`) · Status: Untested (`untested`)*

Partly valid; tool-call reliability for the reference student is untested in Project 90. The quoted reports do not specify model revision, quantization, chat template, harness version, or task, so they cannot be replicated or refuted from the thread alone. In the thread, the project owner replied "I have evidence to the contrary"[^9]; because that evidence is not committed in the repository, it is not relied on here. The sandboxing concern is accepted: in the planned `tool_augmented` arm, tools execute only from a closed SHA-256-pinned allowlist, and contributed monorepo skills must first pass the Stage 1 zero-execution static/AST/Unicode/entropy scan (`p90 scan --strict`, pure-stdlib allowlist blocking network, shell/process execution, dynamic calls, and filesystem writes), ClamAV scanning, and human maintainer review described in [`SECURITY.md`](../SECURITY.md) (Stage 1: Zero-Execution Security & Virus Scan). The tool-call error rate of the reference student is not yet measured.

## Question 3. Whether the claim survives in-depth tasks, long contexts, and thinking-mode latency?

### Objection 5.

Small models hold together only on shallow textual tasks and break down on in-depth problems.

> "If textual and not super in-depth, otherwise it loses it mind." [^2]

### Objection 6.

Context window size is the binding constraint; task accuracy changes substantially between 32k and 128k context budgets.

> "the limit is the context window. if it could fit 500k context then yes with a good md skill file it could do good." [^10]

> "got much diff results if i let them have 128k." [^11]

### Objection 7.

Reasoning ("thinking") mode is too slow and garbles outputs on this model, leaving it suitable mainly as a classifier for semi-serious work.

> "Thinking is way too slow on that model and garbles much […] It is a bit more of a classifier for anything semi-serious" [^12]

### On the contrary,

As written, Project 90's scope is bounded rather than universal: [`METHODOLOGY.md`](../METHODOLOGY.md) section 1 defines the target workload as "bounded, repetitive tasks with clear rules and verifiable outputs." In the thread, the project owner also stated that smaller models leave more room for skill files within a given context budget[^13]; that statement is an assertion, not measured evidence, and is not relied on here.

### I answer that,

Input depth, context length, and reasoning mode are treated as independent variables to be controlled and reported rather than assumed away. The internal baseline audit (2026-11-28) found that the existing checked-in result files (`results/*/heldout_*.json`) record `max_tokens`, `temperature`, and `think: false`, but do not record effective context length (`num_ctx`, where Ollama's default applied), GPU hardware, model weight SHA-256, or serving runtime build version.

Design decisions: (1) new end-to-end run records must log context window (`ctx`), parallel slots, sampling parameters, seeds, GPU/host hardware, runtime build, and model weight SHA-256 (implemented on branch `p90/catalog-v2-2026-11-28`, status `decided_pending`); (2) catalog entries should declare a maximum input length, with inputs exceeding that bound explicitly classified as out of scope for the entry (decided, not yet implemented); (3) a controlled context-length ablation is planned (not yet measured); and (4) whether reasoning/thinking mode was enabled must be logged as part of run provenance, while thinking-mode latency and throughput are evaluated in the separate inference-optimisation track (results not yet published).

At the prompt-budget level, `src/p90/schema.py` enforces a fixed constant `MAX_SKILL_LINES = 250` as a hard cap on `SKILL.md` length (with `<= 120` lines recommended in `METHODOLOGY.md` section 2 and `CERTIFICATION.md` Gate 6) so skill instructions remain compact relative to task inputs.

### Reply to Objection 5.

*Verdict: Partly valid (`partly_valid`) · Status: Open (`open`)*

Partly valid. Project 90 currently bounds entries by deterministic checker availability and input type rather than by an operational definition of task "depth." Because "in-depth" has no formal operationalization in the current protocol, how performance degrades with multi-step reasoning depth remains an open question.

### Reply to Objection 6.

*Verdict: Partly valid (`partly_valid`) · Status: Untested (`untested`)*

Partly valid; untested in Project 90. Existing checked-in results did not record `ctx`, and no context-length ablation has been run yet. Logging `ctx` and declaring per-entry maximum input lengths are decided (provenance schema on branch `p90/catalog-v2-2026-11-28`; max-input-length field not yet implemented); context-length sensitivity is not yet measured.

### Reply to Objection 7.

*Verdict: Partly valid (`partly_valid`) · Status: Untested (`untested`)*

Partly valid; untested. Both currently checked-in certified evaluations ran with `think: false`, and no controlled benchmark comparing thinking-on vs. thinking-off latency and accuracy has been published yet. The observation that small models often behave like classifiers aligns with Project 90's focus on verifiable tasks—many of which are extraction or classification—but that alignment is not evidence of sufficiency across the broader claim.

## Question 4. Whether a 0-failure claim is coherent when the hard cases cannot be identified in advance?

### Objection 8.

Even if 90% of repetitive tasks succeed, the operational bottleneck is identifying the failing 10% before the model emits an erroneous answer.

> "90% sounds right, hard part is spotting the other 10% before it answers" [^14]

### Objection 9.

A prior attempt using a task-routing setup across small models encountered a low capability ceiling (though the author clarified in follow-up posts that they moved off it quickly without investing substantial effort).

> "I tried, even tried a Medusa that rotated them based on task routing. Just relatively low ceiling models." [^15]

> Context: "Not at all to say that you are not capable!" [^16]

> Context: "I tried something like this but I didn't give it a whole lot of effort." [^17]

### On the contrary,

Inside the Project 90 verification loop, failure detection is performed by the deterministic checker rather than by model self-assessment. As [`METHODOLOGY.md`](../METHODOLOGY.md) section 1 states: "Checking an output is dramatically cheaper than generating it." A model therefore does not need to recognize its own errors in advance for format or checkable constraint violations to be caught and counted.

### I answer that,

The deployment objection is valid and is addressed through three design decisions:

First, **strict failure taxonomy** (decided 7:49 AM ET, 2026-11-28): abstention counts as a failure, and a silent wrong answer is tracked as a separate, more severe class (`silent_wrong`). Every trial outcome is classified into `{pass, silent_wrong, abstain, format_error, send_back_correct, send_back_wrong}`.

Second, **verified send-back** (decided 7:56 AM ET, 2026-11-28): when required input data is missing, the model may emit a structured `needs_more_data` object naming the absent fields. This counts as a pass (`send_back_correct`) only if the deterministic checker verifies both that every named field is objectively absent from the input and that all missing required fields are named; otherwise it is a failure (`send_back_wrong`). Send-back accuracy is reported as its own metric. Stated limitation: verified send-back covers objectively absent input fields only; inputs that are complete yet semantically ambiguous or outside the model's competence are not caught by this mechanism and remain an open critique.

Third, **routing and discovery**: a small-model catalog-routing evaluation including an explicit `no_match` outcome is specified on branch `p90/catalog-v2-2026-11-28` (not yet measured).

Regarding trial accounting under [`CERTIFICATION.md`](../CERTIFICATION.md): Gate 2 states "0 failures (100.0% pass rate) across >= 30 blind trials (>= 10 unseen `heldout.jsonl` cases x >= 3 consecutive seeds). Even 1 failure fails certification." `CERTIFICATION.md` does not explicitly specify whether an intermediate Layer 1 `FIX:` retry counts as a failure. In the current runner implementation (`src/p90/runner.py`), `bare` mode allows `max_attempts = 1`, whereas `distilled` mode permits up to `max_attempts` runtime retries (default 3, permitted range 1–6 in `src/p90/schema.py`) and grades only the final output (`results/conventional-commit/heldout_distilled.json` records `avg_attempts = 1.07`; `results/invoice-extract/heldout_distilled.json` records `avg_attempts = 1.2`). Because `CERTIFICATION.md` is ambiguous on first-attempt vs. post-retry pass criteria, clarifying that distinction is recorded as an open question.

### Reply to Objection 8.

*Verdict: Valid (`valid`) · Status: Decided (pending) (`decided_pending`)*

Valid. Abstention counts as a failure, silent wrong answers are separated (`silent_wrong`), verified send-back is tracked as its own metric for objectively missing inputs, and a catalog-routing evaluation with `no_match` is specified. Status: decided and pending on branch `p90/catalog-v2-2026-11-28` (not yet implemented in this PR); not yet measured. Complete-but-ambiguous inputs remain an open critique.

### Reply to Objection 9.

*Verdict: Partly valid (`partly_valid`) · Status: Untested (`untested`)*

Partly valid; untested. The quoted post reports no model names, tasks, success criteria, or sample sizes, so the finding cannot be replicated from the post alone; the author also shared a shortened repository link that was not reviewed for this document. Project 90's planned catalog-routing evaluation (`branch p90/catalog-v2-2026-11-28`) is the designated empirical test for routing reliability and is not yet measured.

## Question 5. Whether '90% of repetitive tasks' is operationally defined and representative?

### Objection 10.

The population of repetitive tasks covered by the 90% hypothesis was not defined when the claim was stated.

> "I'd like to learn what these repetitive tasks are." [^18]

### Objection 11.

Software-engineering and niche technical workflows dominate social-media discussion and do not represent what most people actually use AI tools for.

> "I mean the issue is that SWE and niche workplace stuff dominates X, but regular people are just going to ChatGPT or Google's Gemini "ai mode" on search." [^19]

### Objection 12.

Empirical claims about small models are only meaningful when grounded in one's own independently constructed, high-quality benchmarks.

> "Im doing the same. Key is get owns/goods benchmarks" [^20]

### Objection 13.

The pilot tasks were selected specifically because they are checkable and format-bound; success on convenience-selected pilot tasks cannot estimate a percentage of all repetitive tasks. (*Internal baseline audit (2026-11-28), section 5, item 4*)

Only 2 skills (fulfilling 3 of 1,010 listed registry rows: `conventional-commit`, `invoice-extract`, and `receipt-extract`) have committed held-out evaluations; the remaining 1,007 rows are unverified planned placeholders.

### I answer that,

Operational denominator (decided by Donovan Baney, 7:54 AM ET, 2026-11-28): the denominator for "90%" is **kinds of jobs**, grounded in published occupational data (O*NET task statements and U.S. Bureau of Labor Statistics occupational employment statistics) with sources cited, targeting at least 10,000 task instances distributed across hundreds of distinct job kinds. Crucially, the sampling frame must also include repetitive job kinds that cannot be verified automatically so that the non-verifiable boundary of the claim remains visible rather than hidden.

The occupational taxonomy build is in progress and is not part of this PR. Whether job kinds in the final percentage are weighted by real-world employment or usage frequency, or counted unweighted (once per kind), has not yet been decided and is recorded as an open question.

The selection-bias critique (Objection 13) is accepted in full. Until an occupational sampling frame is constructed and evaluated, reported numbers describe only the tested entries. Consistent with the owner's decision, the project site headline counts only tested tasks and lists all remaining entries as planned (merged to `main` via PR #2).

### Reply to Objection 10.

*Verdict: Valid (`valid`) · Status: Decided (pending) (`decided_pending`)*

Valid. The root post stated no operational definition of the task population. The denominator is now defined as O*NET/BLS-grounded kinds of jobs (including non-checkable repetitive work), with at least 10,000 instances across hundreds of kinds. Status: decided and pending completion of the taxonomy build (not in this PR).

### Reply to Objection 11.

*Verdict: Partly valid (`partly_valid`) · Status: Decided (pending) (`decided_pending`)*

Partly valid. Representativeness of the current registry is unmeasured, and developer-centric tasks should not stand in for general work. The planned sampling frame uses published occupational data (O*NET and BLS) rather than social-media discourse, though consumer web-search usage and frequency weighting across job kinds remain unresolved open questions. Status: decided and pending.

### Reply to Objection 12.

*Verdict: Partly valid (`partly_valid`) · Status: Decided (pending) (`decided_pending`)*

Partly valid (reading "owns/goods benchmarks" as independently built benchmarks with verifiable ground truth). Project 90 builds its own deterministic-checker benchmarks, but Question 6 documents serious limitations in the current two pilot benchmarks—including public held-out answers and skill-text overlap—that are being remediated via sealed held-out suites on branch `p90/standards-families-2026-11-28` (not in this PR).

### Reply to Objection 13.

*Verdict: Valid (`valid`) · Status: Decided (pending) (`decided_pending`)*

Valid. Convenience selection of checkable pilot tasks cannot estimate overall task coverage. Results are scoped strictly to tested entries; PR #2 on `main` updated the site headline to separate tested tasks from planned entries, and the occupational sampling frame is pending.

## Question 6. Whether the current certified results are sound evidence?

### Objection 14.

Held-out fixture specifics appear directly inside the distilled skill instructions, and the skills, evaluation splits, and results were added in a single commit, preventing audit of the distillation history. (*Internal baseline audit (2026-11-28), section 5, item 1*)

Verified directly at PR #1 head (`99c5f64`): `skills/invoice-extract/SKILL.md` contains literal examples matching held-out cases in `skills/invoice-extract/evals/heldout.jsonl`—invoice IDs `CHK-309` (`ho-bistro-receipt`) and `BK-88412` (`ho-bookstore-order`) on line 20; dates `14.11.2026` (`ho-berlin-coffee-gear`) on line 23 and `November 3, 2026` (`ho-consulting-net30`) on line 24; and `Insurance Adjustment: -$30.00` (`ho-clinic-receipt`) on line 32. `skills/conventional-commit/SKILL.md` lists example scopes (`ci`, `orders`, `pricing`, `pagination`, `cli`, `pyproject`, `reports`, `users` on line 34) and rules (`functools.lru_cache`, flattening nested conditionals, renaming a CLI `--flag` on lines 26–29) that coincide closely with `skills/conventional-commit/evals/heldout.jsonl`. Both skills, their dev and held-out splits, and all four `results/*/heldout_*.json` files were committed together in bootstrap commit `1b50a79` (`1b50a790046c2263584761725da7667895831b0e`), so distillation iteration history cannot be audited from git.

### Objection 15.

Held-out evaluation sets and expected answers are public in the repository, 10 cases across 3 seeds yields far fewer than 30 independent samples, and the bare baseline comparator is weak (one attempt, no format example, no checker loop). (*Internal baseline audit (2026-11-28), section 5, items 2, 3, and 6*)

Both `skills/*/evals/heldout.jsonl` files are committed in plaintext with `expected` answers. `src/p90/runner.py` gives `bare` mode `attempts_limit = 1` with no format example or runtime checker loop, while `distilled` mode receives `SKILL.md`, optional `render.py`, and up to 3 checker-driven retries.

### I answer that,

Owner decision (7:49 AM ET, 2026-11-28): the two existing skills (`conventional-commit` and `invoice-extract`) remain certified as recorded in the repository. At the same time, the contamination and design findings from the internal baseline audit are documented transparently here, and the audit's recommendation—that the current 30/30 results be read as development-quality evidence rather than blind held-out evidence—is reported alongside the certification status.

Statistical precision: even under an idealized assumption of 30 fully independent trials, observing 0 failures in 30 trials yields a one-sided 95% exact upper confidence bound on the true failure rate of `1 - 0.05^(1/30) = 9.50%`. Because repeating 3 low-temperature (`temperature = 0.1`) seeds over the same 10 cases produces correlated trials, the effective independent sample size is closer to 10 cases, where 0 failures gives a one-sided 95% upper bound of `1 - 0.05^(1/10) = 25.89%`. Consequently, "0 of 30" on 10 cases is statistically compatible with a true failure rate of the same order as (or larger than) the hypothesized 10% residual.

Remediation (decided; implemented on other branches, not in this PR): (1) sealed held-out instances with cryptographic hash commitments on branch `p90/standards-families-2026-11-28`; (2) a proposed automated skill-text contamination check to detect literal overlap between `SKILL.md` and held-out fixtures (not yet implemented); (3) stronger baseline comparators (`bare` plus format hint, and `bare` plus runtime checker loop; not yet run); and (4) separate per-arm reporting (`code_only`, `bare`, `skill`, `code_plus_model`, `tool_augmented`) on branch `p90/catalog-v2-2026-11-28`.

### Reply to Objection 14.

*Verdict: Valid (`valid`) · Status: Decided (pending) (`decided_pending`)*

Valid. Every cited overlap in `skills/invoice-extract/SKILL.md` and `skills/conventional-commit/SKILL.md` and the single-commit provenance (`1b50a79`) was reproduced directly at PR #1 head (`99c5f64`). Per the owner's 7:49 AM ET decision, the two skills keep their certified status while this document records the audit's recommendation to treat their 30/30 results as development-quality rather than blind held-out evidence. Sealed held-out suites are implemented on branch `p90/standards-families-2026-11-28`, and a skill-text contamination check is proposed (not yet implemented).

### Reply to Objection 15.

*Verdict: Valid (`valid`) · Status: Decided (pending) (`decided_pending`)*

Valid. Public held-out answers, correlated seeds over 10 cases (9.5% to 25.9% one-sided 95% failure-rate upper bound), and the asymmetric bare comparator are real threats to validity. Remediation—sealed held-out commitments, stronger comparators, and per-arm reporting—is decided and lives on branches `p90/standards-families-2026-11-28` and `p90/catalog-v2-2026-11-28` (not in this PR); stronger comparators have not yet been run.

## Question 7. Whether the models used may be used commercially?

### Objection 16.

The Liquid AI LFM models used by Project 90 are not licensed for commercial use, limiting the practical value of the research.

> "But it is not for commerical use." [^2]

### On the contrary,

The LFM Open License v1.0 (license file SHA-256 `4d28ca14dedc0b3d0fcc2b3339f0e79931faa33874f3d24f522183a8fc70068c`, re-verified HTTP 200 on 2026-11-28 across `LiquidAI/LFM3-1.7B`, `LiquidAI/LFM2.5-8B-A1B`, `LiquidAI/LFM2.5-24B-A2B`, and `LiquidAI/LFM3-1.7B-GGUF`) grants commercial use rights below a defined annual revenue threshold. Verbatim clauses from the license text:

- `"Commercial Use" shall mean any use of the Work for direct or indirect commercial advantage or monetary compensation.`
- `"Threshold" shall mean annual revenue of 10 million United States dollars ($10,000,000) or more.`
- Section 5(a): `"The rights granted under this License for Commercial Use are conditioned upon You or Your Legal Entity not exceeding the Threshold."`
- Section 5(b): `"Any Commercial Use of the Work or a Derivative Work by a Legal Entity that exceeds the Threshold is not licensed under this Agreement."`
- Section 5(c): `"The Threshold shall not apply to a Qualified Non-Profit Organization's use of the Work or a Derivative Work for Non-Commercial or Research Purposes."`
- `"Qualified Non-Profit Organization" shall mean a Legal Entity that is organized and operated exclusively for religious, charitable, scientific, testing for public safety, literary, or educational purposes, and which is exempt from federal income tax under Section 501(c)(3) of the United States Internal Revenue Code of 1986, as amended, or any equivalent non-profit or charitable organization in a foreign jurisdiction.`

On the canonical summary page ([liquid.ai/lfm-license](https://www.liquid.ai/lfm-license), verified HTTP 200 on 2026-11-28), Liquid AI summarizes: "Rights to use the model for commercial purposes end if your company's annual revenue exceeds $10 million USD." and "Research and Nonprofit Usage is specifically allowed with no thresholds." Note the boundary wording difference: the summary page states "exceeds," whereas the defined `Threshold` in the license text states "$10,000,000 or more"; the license text controls.

### I answer that,

The objection is accurate only for a Legal Entity at or above the US$10,000,000 annual revenue Threshold, not as a blanket prohibition on commercial use. Research use is licensed under the LFM Open License v1.0 for entities below the Threshold and for Qualified Non-Profit Organizations without a revenue threshold. Commercial adopters must evaluate their own annual revenue, including controlled or affiliated entities as defined under "Legal Entity" in the license.

Verified Hugging Face model-card metadata (re-verified via Hugging Face API on 2026-11-28): `LiquidAI/LFM3-1.7B` (commit `1da06bec6a819da10b54c67e5c90972b46d81871`), `LiquidAI/LFM2.5-8B-A1B` (commit `dd83f5cb02aa2938b66bba9a9998d38d0517c1f3`), `LiquidAI/LFM2.5-24B-A2B` (commit `3dc4cd09c9a2a99e1e819693e79d3aba5e9bb4f2`), and `LiquidAI/LFM3-1.7B-GGUF` (commit `cd0c74c575b5c416f3011b5b4c298077f26ca8c2`) each declare `license: other`, `license_name: lfm1.0`, and `license_link: LICENSE`, with identical `LICENSE` SHA-256 `4d28ca14dedc0b3d0fcc2b3339f0e79931faa33874f3d24f522183a8fc70068c`. The `LiquidAI/LFM3-1.7B` model card identifies the license as "LFM Open License v1.0." Project 90's own repository code is licensed under the MIT License (`LICENSE` at repository root), which is separate from model weights licensing.

Changes implemented in this PR: added a "Model licenses" subsection to `README.md`, added a concise license note to the footer of all generated documentation pages, and updated `src/p90/catalog.py` to emit a top-level `license_note` and a `models` array with structured `license` metadata (`name`, `version`, `url`, `commercial_terms`, plus Hub ID, canonical URL, SHA-256, and verification timestamp) in `site/catalog.json`.

Open legal questions (no legal conclusions are drawn here; not legal advice): (1) whether prompts, `SKILL.md` files, or deterministic checkers constitute "Derivative Works" under the license (the license definition excludes works that "remain separable from, or merely link (or bind by name) to the interfaces of, the Work"); (2) whether any particular Project 90 contributor or organization qualifies as a "Qualified Non-Profit Organization"; and (3) the licensing terms of any non-LFM models added later by third parties.

### Reply to Objection 16.

*Verdict: Partly valid (`partly_valid`) · Status: Implemented in this PR (`implemented_in_this_pr`)*

Partly valid. The LFM Open License v1.0 is not a blanket ban on commercial use, but it is not Apache 2.0 or MIT either: commercial use is conditional on staying below US$10,000,000 annual revenue (Threshold defined as "$10,000,000 or more"), with research and non-profit exemptions in Section 5(c). License notices and machine-readable per-model license metadata are implemented in this PR across `README.md`, the generated site documentation footers, and `site/catalog.json`. Legal-interpretation questions remain open; nothing here is legal advice.

## Question 8. Whether the hardware scope ('toaster-class') has been substantiated?

### Objection 17.

Memory-constrained consumer hardware (such as 12 GB VRAM) starves larger local models and degrades benchmark outcomes relative to cloud models.

> "in my own pc where lfm 2.5 8b can run at 300toks i have 12gb vram so it is starved, got 3/4 vs cloud models" [^21]

### Objection 18.

Alternative deployment hypotheses—running ternary-quantized models at 100+ tokens/second on a standard CPU, or deploying on FPGAs—are proposed alongside the main hypothesis.

> "Related hypothesis, as ternary these models can run at 100+ tokens per second on a standard CPU." [^22]

> "+ FPGA" [^23]

### I answer that,

In Project 90 code, "toaster-class" is enforced as a parameter-count ceiling (`MAX_TOASTER_PARAMS_B = 3.0` in `src/p90/schema.py`), not yet as a measured cross-hardware benchmark tier. Note also that the 8B model cited in Objection 17 (`LFM2.5-8B-A1B`, 8.47B total parameters) exceeds the 3.0B cap and is used in Project 90 only as a comparison model, not as a toaster-class student.

Per the internal baseline audit and the checked-in `results/*/heldout_*.json` files, all currently committed measurements come from a single Apple-silicon host (`Darwin`, `arm64`, Ollama backend). Dedicated GPU benchmark runs on the project server are in progress and not yet published.

No CPU-only, ternary-quantized, or FPGA measurement exists in the repository. The claim of 100+ tokens/second for ternary models on a standard CPU is an external proposal, not a claim made or verified by Project 90. A CPU-only benchmark run of certified entries is decided as future work and is not yet measured.

### Reply to Objection 17.

*Verdict: Partly valid (`partly_valid`) · Status: Untested (`untested`)*

Partly valid; untested across consumer hardware classes. Existing committed evidence comes from a single Apple-silicon host (`Darwin`/`arm64`), and no CPU-only or constrained-VRAM benchmark sweep has been published yet. (The referenced 8B model is above Project 90's `MAX_TOASTER_PARAMS_B = 3.0` ceiling.) Status: untested.

### Reply to Objection 18.

*Verdict: Untested (`untested`) · Status: Untested (`untested`)*

Untested proposal, not a claim made or relied on by Project 90. Neither ternary CPU throughput (100+ tokens/second) nor FPGA execution has been measured or verified by this project.

## Question 9. Whether the tedious tasks illustrated by a public set of role cards fall within the verifiable-but-not-scriptable scope?

### Objection 19.

What Project 90 should test depends on concrete use cases; a public exhibit of 200 occupational role cards (600 short outcome phrases; Clairvoyance Artisan Cards exhibit by hatcher, clairvoyanceai.com, from a critic's examples) is offered as an illustrative sample.

> "Depends on your use cases. Tap the cards to see more." [^24]

### I answer that,

To test the critique directly rather than dismiss it, every one of the 600 short outcome phrases across all 200 cards in the Clairvoyance Artisan Cards exhibit by hatcher (`clairvoyanceai.com`, factual fields only in `docs/critiques/clairvoyance/cards.json`, provenance and copyright notice in `docs/critiques/clairvoyance/PROVENANCE.md`) was converted into a concrete one-sentence candidate task (`docs/critiques/clairvoyance/outcomes-classified.json`), triaged under an explicit four-class rubric, tested with executed frozen stdlib `code_only` baselines on a development seed and a second seed from the same synthetic generator where directly matched, and lexically mapped against O*NET 31.0. The direct-match `no_llm_needed` rows below apply the exact same code-first exclusion rule established in Question 1 to a public role-card exhibit: any outcome solved at 0 failures by a direct-match script is excluded from the small-model claim.

Across the 600 outcomes (200 role cards): **376/600 (62.7%)** formulated as checkable candidates (`checkable = true`), while **224 (37.3%)** were classified `not_checkable` (`judgment_or_relationship`: 62, `physical_action`: 62, `subjective_quality`: 44, `no_ground_truth`: 28, `requires_private_data`: 28). Of the 376 checkable candidates, **61 (10.2%)** are backed by **direct-match** executed frozen stdlib `code_only` baselines (18 scripts, dev 0/630 & second-seed 0/630 failures) and are excluded from the LLM claim as `no_llm_needed` (replacing the earlier overstated 200/600 figure, which had credited 139 pattern proxies). The remaining checkable candidates comprise **289 (48.2%)** triaged as `small_model_skill_or_tool` (99 non-scriptable messy-text/constrained-drafting candidates plus 190 unmeasured scriptable candidates flagged `scriptable_candidate_unmeasured = true`, including the 139 pattern-proxy rows) and **26 (4.3%)** triaged as `needs_larger_model`. In the O*NET 31.0 lexical mapping, **178/200** cards matched an O*NET occupation title (22/200 left unmatched), with 162 cards intersecting Project 90's 686-kind DWA taxonomy and 98 linking via IWA prefix to existing P90 standards families.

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

**Methodological limitations and audit correction (read alongside all counts):** (a) Every `candidate_task` is formulated over structured input (JSON/tables in, JSON out), so the often-LLM-needing step of turning messy real-world workplace inputs into structured records is **not** covered by any `no_llm_needed` label; (b) all baseline instances are synthetic and were written by the same job that authored the 18 frozen scripts—the validation run is a **second seed from the same generator, not independent data** (17 of 18 scripts achieved 35/35 distinct second-seed instances with 0 dev overlap using deterministic seed counters, whereas `wcag_html_audit` (11 of 35 duplicate dev instances) because its frozen generator draws from 3 fixed color pairs per index; and `numeric_anomaly_detect.py` is transparently flagged `script_revised_after_failure = true` after initial dev-seed failures); (c) pattern-proxy evidence (`proxy_baseline`) demonstrates that a computational pattern is scriptable on another task and is **not** a direct measurement of the outcome it is attached to; and (d) the earlier `200/600` (`33.3%`) `no_llm_needed` figure at commit `5b968f6` was an overstatement because it credited pattern-proxy scripts as direct measurements—it is replaced here by **61/600 (10.2%) direct-match** `no_llm_needed` outcomes, while the **139/600 (23.2%) pattern-proxy** outcomes are reclassified to `small_model_skill_or_tool` (`scriptable_candidate_unmeasured = true`, with `proxy_baseline` preserved), alongside 10 bounded-algorithm outcomes moved out of `needs_larger_model` and 33 existing `small_model_skill_or_tool` outcomes flagged `scriptable_candidate_unmeasured = true` (see `docs/critiques/clairvoyance/RECLASSIFICATION-LOG.md`).

Additional stated limitations: (1) **roles are not tasks**—each card names a job role and three short descriptive outcome phrases, so the primary unit of analysis is the 600 outcomes rather than the 200 cards; (2) **candidates are model-drafted and unreviewed**; (3) the exhibit's own `automate`/`assist`/`both` labels are the exhibit author's assessment and are **not** used as ground truth; (4) **no LLM was run**—every class other than direct-match `no_llm_needed` is an untested rubric-triage hypothesis; and (5) the O*NET 31.0 linkage is a **lexical mapping**, not a human-validated crosswalk. Full per-outcome records, frozen baseline scripts, per-card CSV roll-up (`cards-classified.csv`), summary (`SUMMARY.md`), and audit reclassification log (`RECLASSIFICATION-LOG.md`) live under `docs/critiques/clairvoyance/`.

### Reply to Objection 19.

*Verdict: Valid (`valid`) · Status: Implemented in this PR (`implemented_in_this_pr`)*

Valid. On this 600-outcome sample, 376/600 (62.7%) yielded checkable candidates: 61 direct-match measured `no_llm_needed` (dev 0/630 & second-seed 0/630 failures across 18 frozen scripts; down from an earlier overstated 200/600 after separating 139 pattern proxies), 289 hypothesized `small_model_skill_or_tool` (99 non-scriptable + 190 unmeasured scriptable candidates), 26 hypothesized `needs_larger_model`, and 224 `not_checkable`. O*NET 31.0 lexical mapping matched 178/200 cards (22 unmatched). Implementing the candidate conversion, direct-vs-proxy baseline audit across development and second-seed synthetic splits, O*NET 31.0 lexical mapping, reclassification log, and summary tables is completed in this PR; evaluating the hypothesized `small_model_skill_or_tool` and `needs_larger_model` candidates on actual models remains untested future work.

## Question 10. Falsification and Replication — Whether the hypothesis is falsifiable, supported by published results, and repeatable?

### Objection 20.

No results had been published to support the hypothesis at the time it was announced.

> "any results yet?" [^25]

### I answer that,

The author's commitment (Donovan Baney, 8:27 AM ET, 2026-11-28): "If we are wrong we will state it and go back to the beginning of the method, and if we have good results we will send it off for repeatability, but P vs NP typically means it's super repeatable."

Pre-registered falsification criterion: the hypothesis is falsified if fewer than 90% of verifiable-but-not-scriptable job kinds reach 0 failures across at least 30 sealed held-out trials over 3 seeds using a model of 3.0B parameters or fewer paired with its distilled skill. Abstention counts as a failure; send-back counts as a pass only when the deterministic checker verifies that every named field is objectively absent and all missing required fields are named. Project 90 commits to publishing negative results and releasing an external replication package.

Precision on repeatability: deterministic checks are strictly repeatable—the same input, candidate output, and checker version always produce the same verdict. Model generation, by contrast, is repeatable only to the extent that model weights (by SHA-256), random seeds, sampling parameters, and serving runtime build are pinned, and floating-point outputs can still vary across batching schedules and hardware architectures. Reported generation outcomes are therefore empirical distributions over pinned runs rather than mathematical guarantees.

Statistical limitation: observing 0 failures in 30 independent trials bounds the true failure rate at approximately 9.5% (one-sided 95% exact upper confidence bound, `1 - 0.05^(1/30)`). Passing the 0-of-30 gate is therefore a necessary condition for the claim, not sufficient statistical proof of a literal zero failure rate.

The complete pre-registration protocol lives in the "Falsification & Replication" section of [`METHODOLOGY.md`](../METHODOLOGY.md) (rendered on site at [`./methodology.html`](./methodology.html)), which is added on branch `p90/catalog-v2-2026-11-28` and will resolve once that branch merges; it is not duplicated here.

### Reply to Objection 20.

*Verdict: Valid (`valid`) · Status: Decided (pending) (`decided_pending`)*

Valid. The root post[^1] announced a hypothesis under active testing without publishing results. No results beyond the two pilot skills (discussed with their limitations in Question 6) are claimed here. The pre-registered falsification criterion and replication commitment live in `METHODOLOGY.md` on branch `p90/catalog-v2-2026-11-28` (not yet merged in this PR).

## Source notes

1. `@baney75`, post `2126517925339087152`, 2026-11-28 03:25:56 UTC (2026-11-27 10:25:56 PM ET), [https://x.com/baney75/status/2126517925339087152](https://x.com/baney75/status/2126517925339087152).
2. `@technomantics`, post `2126663504933638481`, 2026-11-28 13:04:25 UTC (2026-11-28 8:04:25 AM ET), [https://x.com/technomantics/status/2126663504933638481](https://x.com/technomantics/status/2126663504933638481).
3. `@v202602`, post `2126661944614793408`, 2026-11-28 12:58:13 UTC (2026-11-28 7:58:13 AM ET), [https://x.com/v202602/status/2126661944614793408](https://x.com/v202602/status/2126661944614793408).
4. `@baney75`, post `2126663650383454487`, 2026-11-28 13:05:00 UTC (2026-11-28 8:05:00 AM ET), [https://x.com/baney75/status/2126663650383454487](https://x.com/baney75/status/2126663650383454487) — "a combo of both scripts for the models to run and skills and prompts".
5. `@iam_nota_bot`, post `2126577619500179797`, 2026-11-28 07:23:09 UTC (2026-11-28 2:23:09 AM ET), [https://x.com/iam_nota_bot/status/2126577619500179797](https://x.com/iam_nota_bot/status/2126577619500179797).
6. `@tooeni`, post `2126580244585083325`, 2026-11-28 07:33:34 UTC (2026-11-28 2:33:34 AM ET), [https://x.com/tooeni/status/2126580244585083325](https://x.com/tooeni/status/2126580244585083325).
7. `@Koksny`, post `2126585503164018754`, 2026-11-28 07:54:28 UTC (2026-11-28 2:54:28 AM ET), [https://x.com/Koksny/status/2126585503164018754](https://x.com/Koksny/status/2126585503164018754).
8. `@varundaiya`, post `2126641580748763226`, 2026-11-28 11:37:18 UTC (2026-11-28 6:37:18 AM ET), [https://x.com/varundaiya/status/2126641580748763226](https://x.com/varundaiya/status/2126641580748763226).
9. `@baney75`, post `2126630177006350458`, 2026-11-28 10:51:59 UTC (2026-11-28 5:51:59 AM ET), [https://x.com/baney75/status/2126630177006350458](https://x.com/baney75/status/2126630177006350458).
10. `@twerpzz`, post `2126547301770695124`, 2026-11-28 05:22:40 UTC (2026-11-28 12:22:40 AM ET), [https://x.com/twerpzz/status/2126547301770695124](https://x.com/twerpzz/status/2126547301770695124).
11. `@twerpzz`, post `2126549958677467163`, 2026-11-28 05:33:14 UTC (2026-11-28 12:33:14 AM ET), [https://x.com/twerpzz/status/2126549958677467163](https://x.com/twerpzz/status/2126549958677467163).
12. `@enchiriDYOR`, post `2126588885736333361`, 2026-11-28 08:07:55 UTC (2026-11-28 3:07:55 AM ET), [https://x.com/enchiriDYOR/status/2126588885736333361](https://x.com/enchiriDYOR/status/2126588885736333361).
13. `@baney75`, post `2126548277474775123`, 2026-11-28 05:26:33 UTC (2026-11-28 12:26:33 AM ET), [https://x.com/baney75/status/2126548277474775123](https://x.com/baney75/status/2126548277474775123) — "smaller models allow for the larger context window for said skills even on toaster pcs".
14. `@dr_hb_ai`, post `2126644765256995045`, 2026-11-28 11:49:57 UTC (2026-11-28 6:49:57 AM ET), [https://x.com/dr_hb_ai/status/2126644765256995045](https://x.com/dr_hb_ai/status/2126644765256995045).
15. `@CaryPalmerr`, post `2126633891788374131`, 2026-11-28 11:06:45 UTC (2026-11-28 6:06:45 AM ET), [https://x.com/CaryPalmerr/status/2126633891788374131](https://x.com/CaryPalmerr/status/2126633891788374131).
16. `@CaryPalmerr`, post `2126634576017580249`, 2026-11-28 11:09:28 UTC (2026-11-28 6:09:28 AM ET), [https://x.com/CaryPalmerr/status/2126634576017580249](https://x.com/CaryPalmerr/status/2126634576017580249).
17. `@CaryPalmerr`, post `2126634735199822177`, 2026-11-28 11:10:06 UTC (2026-11-28 6:10:06 AM ET), [https://x.com/CaryPalmerr/status/2126634735199822177](https://x.com/CaryPalmerr/status/2126634735199822177).
18. `@Sol_Survivr`, post `2126586618878505104`, 2026-11-28 07:58:54 UTC (2026-11-28 2:58:54 AM ET), [https://x.com/Sol_Survivr/status/2126586618878505104](https://x.com/Sol_Survivr/status/2126586618878505104).
19. `@The_RedW0lf`, post `2126551494002724976`, 2026-11-28 05:39:20 UTC (2026-11-28 12:39:20 AM ET), [https://x.com/The_RedW0lf/status/2126551494002724976](https://x.com/The_RedW0lf/status/2126551494002724976).
20. `@joacorob`, post `2126648570141200568`, 2026-11-28 12:05:04 UTC (2026-11-28 7:05:04 AM ET), [https://x.com/joacorob/status/2126648570141200568](https://x.com/joacorob/status/2126648570141200568).
21. `@twerpzz`, post `2126550211413610533`, 2026-11-28 05:34:14 UTC (2026-11-28 12:34:14 AM ET), [https://x.com/twerpzz/status/2126550211413610533](https://x.com/twerpzz/status/2126550211413610533).
22. `@AlbertLath14811`, post `2126576071797784840`, 2026-11-28 07:17:00 UTC (2026-11-28 2:17:00 AM ET), [https://x.com/AlbertLath14811/status/2126576071797784840](https://x.com/AlbertLath14811/status/2126576071797784840).
23. `@ppkatariya`, post `2126644017647714711`, 2026-11-28 11:46:59 UTC (2026-11-28 6:46:59 AM ET), [https://x.com/ppkatariya/status/2126644017647714711](https://x.com/ppkatariya/status/2126644017647714711).
24. `@technomantics`, post `2126673559972114936`, 2026-11-28 13:44:23 UTC (2026-11-28 8:44:23 AM ET), [https://x.com/technomantics/status/2126673559972114936](https://x.com/technomantics/status/2126673559972114936).
25. `@faizkrisnadi`, post `2126652168308703324`, 2026-11-28 12:19:22 UTC (2026-11-28 7:19:22 AM ET), [https://x.com/faizkrisnadi/status/2126652168308703324](https://x.com/faizkrisnadi/status/2126652168308703324).

## Open questions we cannot yet answer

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
