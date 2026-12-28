---
name: P90
description: Check whether a repetitive task is already P90 Certified under scope before distilling a new <=3B zero-failure skill with skill-distill and P90 Certification. Use when a user has a repetitive task they want a small toaster-class local model (<=3B, like LFM3-1.7B) to run reliably with zero failures, or wants to search or certify a P90 skill.
---

# P90 — Zero-Failure Skills for <= 3B Toaster Models

The **P90** skill turns repetitive tasks into self-contained skills that run with **0 failures** on small local models (**<= 3B parameters**, reference: `LFM3-1.7B` Q4_K_M, `1.1 GB`).

## Resume After Compaction

If the conversation was compacted, or you are a fresh agent in another harness, re-orient before writing anything:

```sh
# From the project-90 checkout (or use the absolute path to this skill's scripts/)
python3 skill/scripts/resume.py "<the repetitive task you are about to do>"
```

The card prints the repo root, registry task count, certified skill count, the top 5 registry hits, and the exact `next_command` to run. It is stdlib-only, read-only, and finds the checkout from its own path, so it works from any working directory. If it cannot find a checkout it prints the remote search command instead.

1. **Locate P90 first**: this file (`skill/SKILL.md`) is the installed P90 skill; its scripts live beside it in `scripts/`.
2. **Run the card** with your task. Read `hits` and `next_command`.
   Then route it: `python3 skill/scripts/dispatch.py "<task>"` returns the engine `skill`, its
   `skill_path`, and whether it is available. Open that SKILL.md and follow it literally.
3. **If the top hit is certified**, open the `skill` path it names and follow that SKILL.md literally; run `next_command` as printed.
4. **Never re-derive a certified skill from memory.** Run `p90 search "<task>"` (or `p90 search --remote "<task>"` outside the checkout) before writing a repetitive answer.
5. **Only if no certified hit covers the task**, continue with Step 1 (distill). Do not hand-write a one-off answer that a certified skill already guarantees.

## Running Certified Skills on Real Tasks (OMP, OpenCode, Pi & CLI)

When a P90 Certified skill covers the user's request, run it directly with `--grill --json` (or via the `p90_run` tool in `p90 mcp`) so the `<= 3B` model produces verified files and reports every failure cleanly:

```sh
PYTHONPATH=src python3 -m p90 run <skill-id> "<user request>" \
  --grill --json --backend openai --base-url http://127.0.0.1:8090 \
  --model LFM3-1.7B-Q4_K_M --out ./p90-out
```

Always handle every exit code explicitly for the user (never hide errors or hand over broken files):

- **Exit `0` (`ok`):** Verified by the deterministic checker. Deliver the exact paths in `written_files`.
- **Exit `3` (`needs_clarification`):** Stop and ask the user the exact numbered `questions` before rendering (zero invented filler). Re-run once they answer.
- **Exit `4` (`refused`):** Tell the user the exact `refusal_reason` and what source input is needed.
- **Exit `1` (`verification_failed`, `skill_not_found`, `invalid_input`):** No broken deliverables were written. Tell the user the exact `fix_reasons` and `user_message`, fix invalid paths or gather missing details (`--grill`), or handle the exception directly in your host harness (OMP, OpenCode, Pi).
- **Exit `5` (`backend_unavailable`):** Local `<= 3B` server is unreachable. Show `user_message` and `next_steps` so the user can start `llama-server` or approve host-harness fallback.
- **Exit `2` (`security_blocked`):** Stage 1 security scan rejected the skill. Stop and report `security_findings`.

## Trust & Certification Boundary (Always Communicate Clearly)

- **P90 Certified** means a skill passed the strenuous P90 reliability bar: **0 failures across >= 30 blind held-out trials (>= 10 unseen cases x >= 3 seeds)** on a **<= 3B model**, with an honest bare vs. distilled A/B comparison and an un-foolable deterministic checker.
- **P90 Certified does NOT mean a skill is safe or security-audited.**
  - **Official skills inside `Students-of-Local/project-90` (`skills/`):** Authored and maintained by us — safe, zero-dependency, and P90 Certified.
  - **Third-party skills displaying P90 Certified:** Verified for `<= 3B` zero-failure capability ONLY. Students of Local does **not** vet or audit external skills for security or safety.

---

## Step 0 (MANDATORY): Search Canonical P90 Tasks First

Before designing or distilling anything, **always check whether a P90 Certified monorepo skill already fulfills the user's scope**:

```sh
# Inside the project-90 monorepo (or pass --remote from anywhere)
PYTHONPATH=src python3 -m p90 search "<user's repetitive task>"
PYTHONPATH=src python3 -m p90 search --remote "<user's repetitive task>"
```

You can also browse or search the live canonical directory at **`https://dbaney.com/p90/`**.

- **If a P90 Certified monorepo skill already fulfills the scope:**
  1. Stop — do **not** duplicate an already-certified skill.
  2. Point the user to the monorepo skill (`skills/<id>/`), summarize its verified bare vs. distilled proof, or improve that existing skill via PR if it needs a broader scope (one skill can fulfill multiple canonical tasks via `manifest.json` `"fulfills"`).
- **If the task is `open`, `draft`, or not yet in `registry/tasks.json`:** proceed to Step 1.

## Picking Up an Open P90 Desk Task (Agents, Bots & Gemini Tasks)

Individual coding agents (Claude Code, Codex, Antigravity, OpenClaw), scheduled Gemini Tasks, and GitHub App bots can claim an open task unit directly from the public P90 Desk:

```sh
# 1. Read machine-readable instructions (JSON or Accept: text/markdown)
curl -sS https://dbaney.com/p90/api/desk/guide

# 2. Claim the next open unit atomically using a zero-permission GitHub PAT (or App JWT) in $P90_LEASE_TOKEN
PYTHONPATH=src python3 -m p90 desk claim --scaffold

# Or attach the zero-dependency stdio MCP server (exposes p90_desk_list, p90_desk_claim, p90_desk_release, p90_search):
PYTHONPATH=src python3 -m p90 mcp
```

End your commit message with `Lease: <lease_id>` and open a PR under the same GitHub login (or `<app-slug>[bot]`). Held-out grading runs blind after merge; never commit `$P90_LEASE_TOKEN`.

## Step 1.5 (MANDATORY BEFORE RUNNING ANY CODE): Stage 1 Deep Security Scan

Before executing ANY candidate skill's checker or renderer script, always run:

```sh
PYTHONPATH=src python3 -m p90 scan --strict skills/<task-id>
```

Never bypass Stage 1. `p90 eval` and `p90 certify` automatically enforce Stage 1 before execution.

---

## Step 1: Confirm Toaster Feasibility & Define the Acceptance Contract

1. Verify the task fits the **90%** (bounded structure, repeatable rules, cheap deterministic verification). If only subjective taste can judge it and no deterministic checker exists, stop and tell the user it sits outside P90's current checker boundary.
2. Scaffold the skill from `skills/_template/`:
   ```sh
   cp -r skills/_template skills/<task-id>
   ```
3. Fill in `manifest.json` (including `scope`, `tags`, `max_params_b <= 3.0`, fair `bare_prompt`, and `think: false` for fast bounded tasks).
4. Write disjoint eval sets:
   - `evals/dev.jsonl`: `>= 5` cases for distillation iteration.
   - `evals/heldout.jsonl`: `>= 10` unseen blind cases covering normal inputs, edge cases, and traps (zero overlap with `dev.jsonl`).
5. Write `scripts/check.py` with a strict **two-layer split**:
   - `runtime`: sees **only** `case["input"]` and the student's candidate output (zero access to `expected`). Prints actionable `FIX:` lines.
   - `grade`: runs `runtime` plus hidden assertions against `case["expected"]`.
   - Write negative unit tests in `tests/` proving `check.py` fails on realistic broken outputs.

---

## Step 2: Check the Local <= 3B Student & Measure Bare Baseline

```sh
PYTHONPATH=src python3 -m p90 check-model --model hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M
PYTHONPATH=src python3 -m p90 eval <task-id> --mode bare --split dev --seeds 1
```

Never bump past `3.0B` parameters to make a task pass.

---

## Step 3: Distill with `skill-distill` Rules (Scripts Beat Prose)

Write `skills/<task-id>/SKILL.md` (`<= 120` lines target, hard cap `250` lines) for a literal `<= 3B` reader:

- **Fast-language scripts preferred (`check.rs` / `check.go` / `check.zig`):** For high-volume tasks (data organization, email sync/triage, bulk CSV/log processing), prefer plain-text Rust, Go, or Zig scripts audited by `p90 scan --strict` and compiled on demand by `p90` (never commit prebuilt binaries).
- **Need faster LFM3 serving?** Use Project 90's LFM3-specialized clone of Sybil's inference optimizer at `ops/lfm3-inference-optimisation/SKILL.md` (`ceiling.py`, `bench.py`, `queue.sh`).
- **Scripts beat prose:** If the small model fumbles syntax, formatting, or arithmetic, have it output a tiny flat JSON decision card and add a deterministic `scripts/render.py` or `scripts/render.rs` (`"renderer": ...` in `manifest.json`) to render the final artifact cleanly.
- **Prompt hygiene for `<= 3B`:** Never put triple-backtick code fences inside `SKILL.md` if outputs must not contain code fences. (`p90` automatically strips YAML frontmatter before injecting `SKILL.md`.)
- **Diagnose first divergence on `dev.jsonl`:**
  ```sh
  PYTHONPATH=src python3 -m p90 eval <task-id> --mode distilled --split dev --seeds 3
  ```
  Fix general rule gaps and `FIX:` clarity until `dev` reaches **0 failures** across all 3 seeds. Never leak or hardcode `heldout.jsonl` answers.

---

## Step 4: Run the Strenuous P90 Certification Gate (Blind Held-Out)

Run the apples-to-apples blind A/B on `heldout.jsonl` across 3 seeds (`>= 30` blind trials):

```sh
PYTHONPATH=src python3 -m p90 eval <task-id> --mode both --split heldout --seeds 3 --save
PYTHONPATH=src python3 -m p90 certify <task-id> --write-cert
```

- **Promotion requires `failures == 0` (100.0%).** Even 1 failure means `NOT CERTIFIED`.
- For external/third-party skills hosted outside `Students-of-Local/project-90`, run `p90 certify <task-id> --third-party --write-cert` to generate the P90 Certified reliability badge and disclosure.

---

## Step 5: Verify, Update Scoreboard & Searchable Site

```sh
python3 -m unittest discover -s tests -t .
PYTHONPATH=src python3 -m p90 verify
PYTHONPATH=src python3 -m p90 scoreboard --write
PYTHONPATH=src python3 -m p90 build-site
```

Report the exact bare vs. distilled held-out numbers, failure count, model footprint, latency, and whether the skill achieved **P90 Certified** status.
