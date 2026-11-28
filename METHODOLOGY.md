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
   - *Reason:* Real agents receive malformed or incomplete upstream inputs; deterministic send-back lets a coordinator fetch the exact missing fields without allowing the small model to evade hard complete inputs.
4. **Tested vs. planned catalog entries:**
   - Only entries with checkable instances, a checker whose self-tests pass, and a resolvable skill count as **`tested`** in `registry/catalog.v2.json` and public counts.
   - Every other job kind is **`planned`** with `null` artifact fields (hashes, versions, and standards are never fabricated).
   - *Reason:* Prevents metadata-only rows from inflating verified coverage claims.
5. **Honest audit record for existing certified skills:**
   - `conventional-commit` and `invoice-extract` remain **P90 Certified** under Stage 1 + Stage 2 rules, with an explicit audit note recorded in their catalog entries and Threats to Validity: both `SKILL.md` files contain specifics mirroring their held-out sets (e.g., `invoice-extract` names `CHK-309`, `BK-88412`, `"Insurance Adjustment: -$30.00"`, and `14.11.2026`; `conventional-commit` rules/examples mirror held-out diffs), and their `evals/heldout.jsonl` files with expected answers are public in the repository. Their 30/30 results are therefore **not** clean sealed-held-out evidence. New families and evals use sealed held-out splits with committed SHA-256 hashes.

## 0.5. Code First (0-Failure Bar — No Lower Bar for Code)

> "we need to make sure that if code can handle it then code is used. but only if it can handle it well. to the better degree than a model can. and be P vs NP"
> — Donovan Baney, Nov 28 2026 (8:06 AM ET)

> "it has to be as well or greater with 0 Failure rates no lower bar for code"
> — Donovan Baney, Nov 28 2026 (8:07 AM ET)

Deterministic code is cheaper, faster, and more auditable than neural inference, so Project 90 enforces a **code-first** decomposition without relaxing reliability:

1. **Same checker, same instances, 0 failures:** A pure-code step or whole-entry code solution replaces a model step **only** if it is measured on the exact same deterministic checker and evaluation split (including sealed held-out sets and identical seeds where applicable) and achieves **`failures == 0`** (`n > 0`), matching or beating the model path. There is **no lower bar for code**.
2. **Explicit `execution` and `baselines` contract:** Every Catalog v2 entry declares:
   - `execution.steps`: ordered pipeline steps tagged `"code"` or `"model"` with pinned file paths and SHA-256 hashes, plus a `rationale`.
   - `baselines`: measured results across `code_only`, `bare_model`, `skill_model`, and `code_plus_model` (each carrying `set`, `n`, `pass`, `failures`, `pass_rate`, and `notes`; `null` where unmeasured, never fabricated).
3. **Validation gate:** `p90 catalog validate` rejects any tested entry that omits a `"model"` step or marks a `"code"` step as replacing a model step unless `baselines.code_only.failures == 0` with `n > 0` on the `"certification"` or `"sealed"` set.
4. **Hybrid P vs NP default:** When pure code cannot hit 0 failures on semantic synthesis or heterogeneous unstructured parsing, the model handles only the bounded semantic step while deterministic code handles parsing, rendering, missing-input detection, and verification — and the combined `code_plus_model` pipeline must hit 0 failures.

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
