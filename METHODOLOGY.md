# Methodology: Distilling Frontier Competence into Toaster-Class Models (<= 3B)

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

## 6. Repeatability, 3-Way Ablation & SFT/RLVR Trainability

- **3-Way Blind Held-Out Ablation (`p90 eval <skill> --mode ablation --split heldout`):** Every skill that defines a graded-output schema (`bare_output_schema`, or `output_schema` when no `renderer` is declared) reports `bare` (raw prompt, unconstrained), `bare_schema` (raw prompt + schema on the graded output contract, 1 attempt, no `SKILL.md` or checker loop), and `distilled` (`SKILL.md` + `output_schema` + `render.py`/`check.py`). Skills with a renderer and no separate `bare_output_schema` evaluate `bare` and `distilled` so the intermediate renderer-input schema is never graded raw. Held-out runs enforce `--workers 1` (an idle server is recommended), and certification checks `bare_schema` model/trial consistency when present without requiring it for non-JSON rendered skills.
- **Full Run Provenance:** Every saved eval JSON logs `git_sha`, `git_dirty`, `harness_sha256`, `generator_sha256`, `reasoning_effort` (requested parameter sent on OpenAI-compatible endpoints when `think=false`), `server_build_info` (when exposed by the server, `null` on Ollama/servers without build metadata), `structured_output`, `output_schema_sha256`, and SHA-256 digests of `manifest.json`, `SKILL.md`, `renderer`, `checker`, and the evaluated split.
- **Retry Policy:** Distilled retries rebuild `[base_messages, last_assistant_reply, checker_FIX_feedback]` at constant temperature with per-attempt seed offsets `seed + (attempt - 1) * 1000` (earlier pre-provenance baseline runs used cumulative multi-turn retry history).
- **Direct Weight Training (`p90 export-train`):** Future `<= 3B` models (including next-gen LFM3 weights or local fine-tunes) can distill P90 competence directly into bare weights without runtime scaffolding by exporting `dev.jsonl` ONLY after verifying split disjointness (`heldout.jsonl` is strictly excluded):

```sh
PYTHONPATH=src python3 -m p90 export-train --certified-only --out runs/train-dev.jsonl
```

Every emitted `sft+rlvr` record provides a ChatML conversation (`bare_prompt + input -> grade-verified output`) alongside deterministic `checker` / `renderer` / schema hooks for RLVR reward computation, while blind `heldout` remains untouched as the promotion benchmark.
