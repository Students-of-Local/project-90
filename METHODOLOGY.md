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

## 6. Climb (dev hill-climb)

`p90 climb` automates step 4 of the distillation loop as a closed, monotonic hill-climb over the **dev split only** (`evals/dev.jsonl`). Before iteration 1, an optional code-first probe checks whether a manifest-declared deterministic `solver` passes every dev case without invoking a language model (families solved with 0 failures by code defer to the shared script skill rather than climbing). The teacher operates strictly offline (`teacher_role: offline_editor`) for one-shot initial skill distillation (`p90 distill`) and candidate edit proposals; every inference component in the deployed runtime pipeline remains `<= 3B` parameters.

In each fast-loop iteration, the dev pool is pre-rendered once per skill version, a lightweight prefix-cache warmup request establishes a byte-identical `SKILL.md` system prefix for `--cache-reuse`, and the teacher may propose up to `K=2` candidate edits evaluated concurrently within the student's `-np` slot budget (leaving headroom). Candidates use fail-fast trial ordering (prior failures first, then likely regressions from previously passing cases, then remaining cases) with early rejection on any regression or inability to strictly beat the current failure count. Per-iteration timing is logged separately as `wall_s`, `teacher_s`, `student_s`, `checker_s`, and `overhead_s`, alongside `certify_at_np` so blind certification matches the deployed slot configuration. Failures are normalized and clustered by the first `FIX:`/`FAIL:` checker line, and a pluggable `TeacherBackend` (`OpenAITeacher`, `ScriptedTeacher`, or `NoTeacher`) proposes edits to `SKILL.md`, `tools/**`, or a deterministic script under `scripts/` (such as `scripts/render.py`).

### Frozen Contract and Monotonic Accept Rule

The deterministic checker (`scripts/check.py`, pinned by SHA-256 and verified before every evaluation) and `evals/**` are strictly immutable during climb; any teacher edit touching them is rejected. Candidate skill versions are content-addressed by SHA-256 over the sorted `(relpath, bytes)` of `SKILL.md`, `manifest.json`, `tools/**`, and `scripts/**`, stored under `workdir/versions/<sha>/`, and logged in `diffs.jsonl` and `trials.jsonl`. A candidate edit is **accepted** if and only if:

1. Total dev failures strictly decrease (`failures_after < failures_before`), **and**
2. Zero previously passing `(case_id, seed)` trials regress.

Any edit that fails either condition is rejected and the prior version is preserved byte-for-byte. By default the winning candidate remains in `workdir/versions/<sha>/` and is written back into the skill directory only when `--apply` is passed.

### Sealed-Split Guard and Certification Boundary

To prevent held-out leakage by construction, `p90 climb` enforces a **sealed-split guard** comprising a dev-only split resolver, refuse-to-start checks on `--workdir` and teacher payloads, an in-process `sys.addaudithook` on `"open"`, and a matching subprocess audit-hook bootstrap for Python skill scripts; any attempt to open or inspect a `*heldout*` path raises `SealedSplitAccess`.

Reaching `dev clean` (0 failures across all dev cases and seeds) terminates the climb loop and prints the follow-up evaluation commands, but **dev-clean is NOT P90 Certification**. Certification remains the independent blind held-out gate (`>= 30` trials across `>= 3` consecutive seeds with `0` failures, Stage 1 security clean, and `<= 3B` student cap) enforced by `p90 eval --split heldout` and `p90 certify`.
