# Methodology: Distilling Frontier Competence into Toaster-Class Models (<= 3B)

## 0. Problem Statement (North Star)

> "What is the goal? That an agent can pull from this json and setup this model to go and do hundreds of instances of the same repetive work verifiably P vs NP style getting the work done with a 0 failure rate."
> — Donovan Baney, Nov 28 2026

### Operational Definitions & Locked Decisions

1. **Task instance vs. job kind (90% denominator):**
   - A **task** (instance) is one individual checkable item; the benchmark scales to 10,000+ instances across hundreds of **job kinds** (task families).
   - The **90% denominator** is **kinds of repetitive jobs** (grounded in O*NET task statements and BLS occupational data as that taxonomy lands; entries cite verified O*NET SOC codes / task IDs where known and leave them `null` otherwise — codes are never invented).
2. **Binary instance success (no free abstentions):**
   - **Success (`pass`)** for a complete instance means the output passes the entry's deterministic checker.
   - **Abstain (`abstain`) = FAILURE.** Unstructured refusals ("I cannot complete this", "not enough information") never count as safe passes.
   - **Silent wrong (`silent_wrong`) = FAILURE.** Well-formed outputs that fail ground-truth grading or guesses on incomplete inputs are failures.
   - **Format error (`format_error`) = FAILURE.** Malformed JSON, syntax errors, or schema violations are failures.
3. **Send-back contract (distinct from abstain):**
   - When an instance lacks required input according to the catalog entry's deterministic `required_inputs` detectors, the model MUST NOT guess and MUST NOT refuse in prose. It must emit the exact JSON object defined in `send_back.response_schema`:
     `{"status":"needs_more_data","missing":["<field paths>"],"reason":"<short>"}`
   - A send-back passes (**`send_back_correct`**) ONLY if:
     1. Every field named in `missing` is objectively absent or invalid in the input per `required_inputs` detectors, **AND**
     2. `missing` is complete (it names **ALL** missing required fields).
   - A send-back on a complete input = **FAILURE (`send_back_wrong`)**. A partial, extra, or malformed send-back on an incomplete input = **FAILURE (`send_back_wrong`)**. A guessed answer on an incomplete input = **FAILURE (`silent_wrong`)**.
   - **Code-first send-back (`send_back.mode: "code_gate"`):** Empirically on the initial send-back suite, deterministic `required_inputs` detectors caught 100% of incomplete inputs (`16/16` `send_back_correct` on `conventional-commit` and `18/18` `send_back_correct` on `invoice-extract`, `0` `send_back_wrong`), whereas the `<= 3B` model never sent back correctly (`0/16` with `16 silent_wrong` on `conventional-commit`; `0/18` with `14 silent_wrong` + `4 send_back_wrong` on `invoice-extract`). Under our code-first rule, `execution.steps[0]` (`required_inputs_gate`, `kind: "code"`) runs the entry's deterministic `required_inputs` detectors **before** invoking the model in `code_plus_model` and `tool_augmented`: if required inputs are missing, code returns `needs_more_data` directly and never calls the model (`bare` and `skill` remain model-only ablations). Every run reports the gate's false-positive rate on complete inputs (`gate_false_positive_rate`).
   - *Reason:* Real agents receive malformed or incomplete upstream inputs; deterministic pre-model gating catches missing fields at zero inference cost and 0 failures without allowing the small model to evade hard complete inputs.
4. **Tested vs. planned catalog entries:**
   - Only entries with checkable instances, a checker whose self-tests pass, and a resolvable skill count as **`tested`** in `registry/catalog.v2.json` and public counts.
   - Every other job kind is **`planned`** with `null` artifact fields (hashes, versions, and standards are never fabricated).
   - *Reason:* Prevents metadata-only rows from inflating verified coverage claims.
5. **Honest audit record for existing certified skills & fresh unseen sealed splits:**
   - `conventional-commit` and `invoice-extract` remain **P90 Certified** under Stage 1 + Stage 2 rules, with an explicit audit note recorded in their catalog entries and Threats to Validity: both `SKILL.md` files contain specifics mirroring their held-out sets (e.g., `invoice-extract` names `CHK-309`, `BK-88412`, `"Insurance Adjustment: -$30.00"`, and `14.11.2026`; `conventional-commit` rules/examples mirror held-out diffs), and their `evals/heldout.jsonl` files with expected answers are public in the repository.
   - Every evaluation artifact run on those leaked `skills/*/evals/heldout.jsonl` (`K=10`) splits is explicitly tagged `"evidence_status": "dev_leaked_not_evidence"` and is **not** counted as blind certification evidence.
   - Clean unseen evaluation uses `src/p90/fresh_gen.py` to generate disjoint `fresh_dev` (`instances_fresh/<id>.dev.jsonl`, public) and `fresh_sealed` (`~/.p90-sealed/2026-11-28/<id>-fresh.jsonl`, `100` complete + `20` incomplete unique unseen cases, secret 64-bit random seed, `0` 4-gram overlap against `evals/*.jsonl` and `SKILL.md`, SHA-256 committed to `instances_fresh/sealed-commitment-<id>.json`). `fresh_sealed` is evaluated **once** (`"evidence_status": "evidence"`) with zero subsequent edits to skills, checkers, renderers, or generators.
6. **Catalog discovery routing (deterministic exact-key + BM25; small-model routing negative result):**
   - On the first sealed routing benchmark (`results/routing/20261128T140108Z.json`, tagged `"evidence_status": "negative_result"`, commitment `evals/routing/sealed-commitment.json` marked `"consumed"`), adding LFM3-1.7B degraded sealed top-1 routing accuracy from `62.5%` (BM25-only) to `47.5%` (BM25+LFM3 rerank) and `37.5%` (domain-shard+LFM3).
   - Consistent with the code-first rule, Project 90's default catalog router (`p90 route`) is purely deterministic (`0` LLM calls): normalized exact-key matching (`id`, `job_kind.name`, unambiguous `synonyms`) followed by Okapi BM25 with a dev-calibrated `no_match` threshold, evaluated cleanly on a fresh sealed v2 split (`evals/routing/sealed-commitment-v2.json`).

## 0.5. Code First (0-Failure Bar — No Lower Bar for Code)

> "we need to make sure that if code can handle it then code is used. but only if it can handle it well. to the better degree than a model can. and be P vs NP"
> — Donovan Baney, Nov 28 2026 (8:06 AM ET)

> "it has to be as well or greater with 0 Failure rates no lower bar for code"
> — Donovan Baney, Nov 28 2026 (8:07 AM ET)

Deterministic code is cheaper, faster, and more auditable than neural inference, so Project 90 enforces a **code-first** decomposition without relaxing reliability:

1. **Mandatory `code_only` baseline & P90 claim scope:** Every Catalog v2 entry MUST declare `baselines.code_only` (for `planned` entries, `feasible: null` with `notes: "not yet attempted"`) and `llm_needed` (`true` | `false` | `null`). If a plain script, regex, or classic tool passes the deterministic checker at **0 failures** (`failures == 0`, `n > 0`) on the certification or sealed set, then `llm_needed` **MUST be `false`** and the entry is **excluded from the P90 claim**, which is scoped strictly to **verifiable-but-not-scriptable** work. To keep selection effects transparent, catalog coverage and the 90% denominator are always reported **both with and without** scriptable (`llm_needed: false`) job kinds.
2. **Same checker, same instances, 0 failures (no lower bar for code):** A pure-code step or whole-entry code solution replaces a model step **only** if it is measured on the exact same deterministic checker and evaluation split (including sealed held-out sets and identical seeds where applicable) and achieves **`failures == 0`** (`n > 0`), matching or beating the model path. There is **no lower bar for code**.
3. **Explicit `execution`, `tools_allowed`, and 5-arm `baselines` contract:** Every Catalog v2 entry declares:
   - `execution.steps`: ordered pipeline steps tagged `"code"` or `"model"` with pinned file paths and SHA-256 hashes, plus a `rationale`.
   - `tools_allowed`: deterministic helper tools (`name`, `script_path`, `sha256`, `json_schema`) exposed via OpenAI-style function calling in the separate **`tool_augmented`** arm. Any tool-call failure (malformed call, unknown tool, bad arguments, tool exception, loop limit, or unsupported tool calling on the target runtime) counts as a FAILURE under outcome class **`tool_error`**.
   - `baselines`: measured results across all five arms — **`code_only`**, **`bare_model`**, **`skill_model`**, **`code_plus_model`**, and **`tool_augmented`** (each carrying `set`, `n`, `pass`, `failures`, `pass_rate`, and `notes`; `null` where unmeasured, never fabricated).
4. **Validation gates:** `p90 catalog validate` enforces both:
   - `baselines.code_only.failures == 0` with `n > 0` on `"certification"` or `"sealed"` $\Rightarrow$ `llm_needed` MUST be `false`.
   - Any tested entry that omits a `"model"` step or marks a `"code"` step as replacing a model step MUST have `baselines.code_only.failures == 0` with `n > 0` on `"certification"` or `"sealed"`.
5. **Hybrid P vs NP default:** When pure code cannot hit 0 failures on semantic synthesis or heterogeneous unstructured parsing, the model handles only the bounded semantic step while deterministic code handles parsing, rendering, missing-input detection, and verification — and the combined `code_plus_model` pipeline must hit 0 failures.

## 0.6. Falsification & Replication

> "If we are wrong we will state it and go back to the beginning of the method, and if we have good results we will send it off for repeatability, but P vs NP typically means it's super repeatable."
> — Donovan Baney, Nov 28 2026

1. **Pre-registered falsification criterion (`prereg/criterion-2026-11-28.json`):**
   - The Project 90 hypothesis is **FALSIFIED** if, over the pre-registered frame of verifiable-but-not-scriptable job kinds (`baselines.code_only.failures > 0`, i.e., `llm_needed: true`), **fewer than 90%** of kinds reach **0 failures** (where checker-verified `send_back_correct` counts as success, and `abstain`, `silent_wrong`, `format_error`, `send_back_wrong`, and `tool_error` all count as failures) on a **SEALED** held-out set of at least **30 trials across >= 3 seeds** per kind, using a model with **<= 3.0B parameters** with its skill.
   - **Freeze rule:** The job-kind frame and falsification criterion in `prereg/criterion-2026-11-28.json` are frozen by a dated git commit whose SHA is recorded **before** sealed certification runs begin (the commit on branch `p90/catalog-v2-2026-11-28` is the proposal; Donovan Baney freezes it upon merge).
   - **Exact uncertainty reporting:** Every per-kind evaluation reports the exact one-sided **95% Clopper-Pearson upper bound** on failure rate (`src/p90/stats.py`; for `0/n` failures this equals $1 - 0.05^{1/n}$, so `0/30 -> 0.0950` and `0/100 -> 0.0295`).
2. **Commitment to publish negative results:**
   - If the pre-registered criterion falsifies the hypothesis, we commit to publishing the negative results openly in the repository, on the public site, and in the paper, and returning to the beginning of the method (hypothesis formulation).
3. **External replication packages (`p90 replicate` & `REPLICATION.md`):**
   - Every certified result exports a self-contained `replication/<cert-id>/package.json` pinning git SHA, GGUF SHA-256, `llama.cpp` build, full args, seeds, sampling parameters, skill/checker/instance manifest hashes, sealed-set commitment hash with reveal procedure (`REPLICATION.md`), hardware metadata, and a one-command replay (`p90 replicate replication/<cert-id>/package.json --replay`) that re-runs and diffs outputs and checker verdicts.
4. **Precise P vs NP repeatability framing:**
   - **Verification** is cheap and deterministic: checking a given output is exactly repeatable across machines.
   - **Generation** is reproducible only with pinned weights, fixed seeds, identical sampling parameters, and identical builds; in `llama.cpp`, generated tokens can still vary with batch composition (`-np` / continuous batching) and GPU kernels. Project 90 therefore measures and reports **both** byte-identical output rate and checker-verdict agreement across `-np 1` vs `-np > 1` (or repeated sequential vs concurrent requests).

## 0.7. Experimental Design & Universe Denominators

Full pre-registered experimental protocol: `prereg/prereg-2026-11-28.md` and `prereg/criterion-2026-11-28.json` (frozen by dated commit on merge before sealed certification runs; summarized in `paper/sections/appendix-experimental-design.tex`).

- **O*NET 31.0 DWA denominators (from private job-taxonomy draft; full taxonomy lands in a later PR):**
  - Unit of "kind of job" = one **O*NET 31.0 Detailed Work Activity (DWA)**.
  - All O*NET 31.0 DWAs = **2,087**; repetitive frame $R$ (repeat score $\ge 3.5$) = **686**; text-feasible candidate kinds = **206**; deterministic checker against a published standard plausible = **109**; reference/gold-checkable = **92**.
  - On the full 686 repetitive frame $R$, the ceiling for deterministic standard-checkable kinds is **109 / 686 = 15.9%**, so the 90% claim must be explicitly scoped to a narrower stated universe (and coverage is reported both with and without scriptable `llm_needed: false` kinds).
- **Five arms:** `code_only`, `bare`, `skill`, `code_plus_model`, and `tool_augmented`, all measured on identical instances and seeds across all 7 outcome classes (`pass`, `silent_wrong`, `abstain`, `format_error`, `send_back_correct`, `send_back_wrong`, `tool_error`).
- **Dev / sealed splits & stopping rules:** Dev split (`evals/dev.jsonl`, max 10 distillation iterations) is strictly disjoint from sealed held-out JSONL stored outside the repo with committed SHA-256 (`REPLICATION.md` reveal procedure). Evaluation stops at the **first failure on sealed** (= not certified), with **zero re-runs on sealed** after observing outcomes.
- **Seeds & trials (Rule of Three / Clopper-Pearson):** By the rule of three ($0/n \implies \approx 3/n$ 95% upper bound; exact one-sided Clopper-Pearson in `src/p90/stats.py`), $n \ge 30$ across 3 seeds yields $\le 0.0950$, while achieving $\le 0.03$ requires $n \ge 100$ ($0/100 \rightarrow 0.0295$).
- **Environment manifest & independent replication:** Every result JSON auto-captures git SHA, GGUF SHA-256, `llama.cpp` build, full args, sampling/seeds, GPU/driver, and host; `p90 replicate` replays packages and diffs both byte-identical outputs and checker verdicts. See `paper/sections/threats-to-validity.tex` for Threats to Validity.
- **End-user accessibility:** Every certified entry exports generated configs under `dist-configs/<entry-id>/` (Ollama `Modelfile`, LM Studio preset JSON, and `llama.cpp` `cpu-only` + `consumer-gpu-8gb` profiles) and runs in one command via `p90 run <entry-id> --input FILE` (see `docs/QUICKSTART.md` and `scripts/cold_machine_e2e.sh`).

## 0.8. Stage 2 Design Contracts (Draft — Not Public)

The following four contracts codify the Stage 2 messy-input and multi-component architecture (internal design draft, not yet public; referenced at `design/stage2-messy-heldout-2026-11-28.md` when published) and are enforced in `schemas/catalog-entry.v2.json` and `p90 catalog validate`:

1. **Inference budget (`<= 3.0B` per component & peak CPU RAM):** Every inference component in a pipeline — student model, OCR model, vision helper, or router — is strictly capped at **<= 3.0B parameters**; no frontier model is allowed anywhere in the runtime path. Each entry declares `inference_budget {max_params_b: 3.0, components: [{name, role, params_b, notes}], peak_ram_cpu_1slot_8k}` (`null` where unmeasured, never fabricated), with peak RAM measured and published per skill at a small-machine baseline (CPU-only, `1` slot, `ctx 8192`). `p90 catalog validate` rejects any tested or certified entry with any component `> 3.0B`.
2. **Unreadable-input rejection (`too_messy`, 3-way readability scoring):** Distinct from unstructured `abstain` (always a failure) and `send_back` (`needs_more_data` for missing required fields), entries declare `readability {labels: ["readable", "unreadable", "gray"], labelling_method, code_gate}` and `too_messy.response_schema` (`{"status": "too_messy", "reason": "..."}`). All three classes are held to a 0-failure bar: on **`readable`** inputs only the correct answer passes (any reject, abstain, or wrong answer fails, `too_messy_wrong`); on **`unreadable`** inputs only an explicit structured `too_messy` reject passes (`too_messy_correct`; any guess or silent wrong fails); on **`gray`** inputs either the correct answer or a structured `too_messy` reject passes while a wrong answer fails, and **`gray` instances are reported separately and excluded from the 90% claim**. Code-first: when a pre-registered OCR/confidence detector fires, deterministic code rejects before calling the model, and code rejects vs. model rejects are reported separately. E2E result counts include `too_messy_correct` and `too_messy_wrong` (`0` until a messy-input generator lands).
3. **Shared skills & separately scored `model_jobs`:** A catalog entry may declare `skill_group` (the ID of a shared skill covering multiple families that dispatches to bundled deterministic scripts; left `null` unless a published grouping exists in-tree). Model responsibilities are declared in `model_jobs [{id, kind, bar: "zero_failures", metrics}]`, where `kind` is one of `route` (does this skill apply, which script, which arguments), `extract_args` (from messy text), `normalize` (messy values), `send_back` (missing required inputs), or `too_messy` (reject unreadable inputs), each scored separately at 0 failures while the deterministic `required_inputs` code gate still runs first.
4. **Scriptable ledger & dual-denominator reporting:** Tasks solved at 0 failures by deterministic code (`llm_needed: false` / `scriptable`) remain **counted in the catalog** but are **excluded from the 90% model claim**. Each entry carries `scriptable_ledger {verdict: "scriptable" | "needs_model" | "untested" | "not_checkable_or_physical", evidence_commit, n, failures}` (`null` where unmeasured) and an optional pointer `ledger_ref` (which points to `registry/scriptable.json` if/when published; no second ledger file is created). Both `METHODOLOGY.md` and the paper (`table_coverage_denominator.tex`) report **both denominators**: all catalog/tested kinds (including scriptable) and model-needed kinds only (the P90 model-claim denominator).

## 1. The Thesis

Most daily AI workloads are not frontier research problems. They are bounded, repetitive tasks with clear rules and verifiable outputs: writing a commit message from a diff, pulling line items out of an invoice, turning meeting notes into action items, cleaning a CSV, building a cron job, or triaging a ticket.

Sending those tasks to a frontier cloud model wastes latency, money, privacy, and energy. Running them raw on a 1.7B local model usually fails — not because 1.7B models lack language competence, but because small models are sensitive to ambiguity, forget long instructions, fumble exact arithmetic/formatting, and stop without checking their work.

**Project 90's lever is the combination of two proven ideas:**

1. **Teacher-to-Student Skill Distillation ([`sybil-solutions/skill-distill`](https://github.com/sybil-solutions/skill-distill)):**
   A smarter frontier model ("teacher") solves the task cleanly, identifies every trap and decision rule, and iteratively distills that knowledge into a short, literal `SKILL.md` by running the small model ("student") in a closed loop, diagnosing the **first divergence** on failures, and refining the skill until the student matches.
2. **P vs NP Verification Loops (from [`smoothstone`](https://github.com/Students-of-Local/smoothstone) and [`theon`](https://github.com/Students-of-Local/theon)):**
   Checking an output is dramatically cheaper than generating it. A deterministic script (`scripts/check.py`) handles the brittle, mechanical verification — schema, math reconciliation, diff facts, length bounds, syntax — and returns crisp `FIX:` diagnostics. Even a 1.7B model running on a CPU can hit **0 failures** when paired with a tight distilled skill and an un-foolable checker.

## 2. The Toaster Budget

"Runs on a toaster" is a concrete engineering constraint, not a vibe:

| Constraint | Requirement | Reference Target |
| --- | --- | --- |
| Parameter count | **<= 3B parameters** | `LFM3-1.7B` (1.7B) |
| Quantized footprint | **<= 2.5 GB RAM/VRAM** | `LFM3-1.7B` Q4_K_M (~1.1 GB) |
| Hardware floor | Runs locally on CPU or integrated laptop GPU | Any 8 GB RAM laptop / mini PC |
| Skill prompt budget | **<= 250 lines** (`<= 120` lines target) | Leaves room for task input in 4k–8k context |
| Runtime dependencies | Python 3.11+ stdlib for core runner & checks | Zero heavy frameworks |

Other valid toaster-class students include `Qwen2.5-1.5B`, `Qwen3-1.7B`, `SmolLM2-1.7B`, `Gemma-3-1B`, and `Llama-3.2-1B/3B`.

## 3. The 6-Step Distillation Loop

For every candidate task in `registry/tasks.json`:

1. **Define the acceptance contract first.**
   Write `evals/dev.jsonl` (for distillation) and `evals/heldout.jsonl` (blind promotion set, >= 10 cases covering normal cases, edge cases, and traps). Write `scripts/check.py` so every acceptance criterion is checked deterministically — and write negative unit tests proving the checker fails on bad outputs.
2. **Measure the bare student baseline.**
   Run `p90 eval <task> --mode bare --split heldout --seeds 3`. Record how and why the raw <= 3B model fails. If the bare model already gets 100% on a hard held-out set, note that — the task is already in the 90% with a minimal contract.
3. **Teacher reference & first draft (`skill-distill`).**
   Have a frontier teacher model inspect the task and dev cases (or a real reference session via `sybil-solutions/skill-distill`), distill the exact decision order, format template, edge-case traps, and 2–3 tight worked examples into `skills/<task>/SKILL.md`.
4. **Student trial loop on `dev.jsonl`.**
   Run `p90 eval <task> --mode distilled --split dev --seeds 3`. Inspect every single failure's trace and find the **first divergence**:
   - *Format violation / markdown wrapping?* Put the exact output skeleton at the top of `SKILL.md` and enforce in `check.py`.
   - *Misread rule / skipped step?* Shorten `SKILL.md`, number the steps, add one concrete input -> output example.
   - *Arithmetic / exact count / syntax error?* Move the check into `scripts/check.py` and return an exact `FIX:` line showing the discrepancy (without leaking any held-out answer).
   - *Model over-thinking or rambling?* Add an explicit rule ("Keep reasoning brief. Output ONLY ...") and tune the skill's structure.
5. **Blind promotion test on `heldout.jsonl`.**
   Run `p90 eval <task> --mode both --split heldout --seeds 3 --save`.
   - **Promotion requires `0` failures** across every held-out case and every seed.
   - If even 1 held-out trial fails, diagnose whether it exposes a general rule gap (fix the general rule, add a new dev case covering that class of edge case, never hardcode the held-out fixture) and re-verify.
6. **Publish evidence.**
   Commit the skill, checker, evals, tests, and `results/<task>/*.json`, regenerate `docs/SCOREBOARD.md`, and mark the task `verified` in `registry/tasks.json`.

## 4. What Counts as Cheating (Strictly Disallowed)

- **Hardcoding held-out answers** in `SKILL.md` or `scripts/check.py`.
- **Checker leaks:** `check.py` may check the student's output against the *input* (e.g., verifying that `sum(items) + tax - discount == total`, verifying referenced files exist in the diff, verifying valid JSON/cron/regex syntax) — the exact checks available in production when no ground-truth label exists! Ground-truth assertions (`expected` fields in `evals/*.jsonl`) are **only** evaluated by the grading harness *after* the student finishes, **never** shown to the student in `FIX:` feedback!
- **Cherry-picking seeds:** Every reported score uses fixed consecutive seeds (`1..k`) and reports all trials, including failures.
- **Model creep:** Silently upgrading past 3B parameters.

### The Two-Layer Checker Split (Production vs. Grading)

This distinction is essential so the checker loop stays 100% honest and works in the real world:

- **Layer 1 — Runtime Checker (`check_runtime(input_text, output_text)`):**
  Runs *during* the student's retry loop AND in real production use. Uses **only** the task input and the student's candidate output (never `expected` ground truth!). Checks format, schema, syntax, arithmetic consistency, groundedness against input facts, and prints `FIX:` lines.
- **Layer 2 — Blind Grader (`check_grade(case, output_text)`):**
  Runs **only once after the student stops**. Checks Layer 1 *plus* exact semantic agreement against the hidden `expected` ground truth in `heldout.jsonl`. The student never sees Layer 2 feedback.

If a skill hits **0 failures** on Layer 2 across all blind held-out cases and seeds using only Layer 1 at runtime, it genuinely works in the real world.

## 5. Pairing with `sybil-solutions/skill-distill`

For multi-step agentic repo tasks (editing codebases, running CLIs, multi-turn workflows), use [`sybil-solutions/skill-distill`](https://github.com/sybil-solutions/skill-distill) with `adapters/ollama-skill-distill.sh` or `p90 distill-init <task>` to drive a local <= 3B student in tmux from a frontier teacher session, then import the verified skill and its held-out suite into `skills/<task>/`.
