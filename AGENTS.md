# AGENTS.md — Project 90

## Mission

Project 90 tests one hypothesis:

> "My hypothesis is that 90% of repetitive tasks can be done by small models like LFM3 1.7B. And I am currently testing that hypothesis. More about this soon."

We identify the 90% of high-frequency repetitive tasks, use smarter teacher models plus [`skill-distill`](https://github.com/sybil-solutions/skill-distill) to distill each task into a self-contained skill, and hold every skill to a **0-failure bar** on toaster-class models (<= 3B parameters, <= 2.5 GB quantized RAM, CPU-viable).

## Non-negotiable rules

1. **Search P90 first.** Always run `p90 search "<task>"` before distilling a new skill so we never duplicate an already **P90 Certified** skill under scope.
2. **Toaster cap is hard.** Target student models must be **<= 3B parameters** (reference model: `LFM3-1.7B` Q4_K_M, ~1.1 GB). Never "solve" a task by quietly bumping to a 7B, 14B, or cloud model.
3. **Zero failures to certify.** A skill is `draft` until it passes **100% of held-out cases across all seeds (0 failures, >= 30 blind trials)** and passes `p90 certify <skill>`. Even 1 failure blocks **P90 Certified** status.
4. **Certification != safety for third-party skills.** Official skills in `Students-of-Local/project-90` are authored and vetted by us (safe + P90 Certified). Never imply that P90 Certification audits third-party/external skills for security or safety.
5. **Measure bare vs. distilled.** Every certified skill must ship both the bare student baseline (no skill, no checker loop) and the distilled result on the exact same held-out split, model, and sampling settings.
6. **Never leak held-out cases into the skill.** `evals/dev.jsonl` is for iteration during `skill-distill`. `evals/heldout.jsonl` is blind grading data. Never hardcode held-out answers, lookup tables, or task-specific regexes that only match held-out fixtures.
7. **Scripts beat prose (P vs NP).** Checking an answer is cheaper than finding one. Put mechanical parsing, math reconciliation, schema validation, and formatting rules into `scripts/check.py` (and optional `scripts/render.py`) with crisp `FIX:` diagnostics. Keep `SKILL.md` short (<= 150 lines recommended, hard cap 250 lines).
8. **A check must be able to fail.** Every `scripts/check.py` must have unit tests proving both valid outputs pass and realistic failure modes fail.
9. **Claim only what you ran.** Never edit `docs/SCOREBOARD.md` or `site/catalog.json` by hand; regenerate them via `p90 scoreboard --write` and `p90 build-site`.
10. **Keep `runs/` private.** Raw teacher sessions and local machine paths stay gitignored in `runs/`.
11. **Modality honesty (`*-ocr` / `*-vl-*`).** Never ship text-only JSON/CSV wrappers under `*-ocr` or `Multimodal Vl` skill names when inputs are pre-parsed text strings on text-only `LFM3-1.7B`. Name and scope text-only suites honestly as post-OCR structured audits, or evaluate true `*-ocr`/`*-vl-*` skills on real image inputs with a real VL model.
12. **No new pure 1-key JSON-echo wrappers.** New waves must use realistic messy/unstructured text inputs without a top-level `task_id` giveaway so the `<= 3B` model performs genuine routing and extraction before handing off to `render.py`, and bare baselines must receive fair access to the output schema/contract (`--mode ablation` / `bare_schema`).

## Commands

```sh
# Search existing P90 Certified skills before building
PYTHONPATH=src python3 -m p90 search "<repetitive task>"

# Validate repo structure, manifests, and all skill checkers (no LLM needed)
python3 -m unittest discover -s tests -t .
PYTHONPATH=src python3 -m p90 verify

# Check local model server
PYTHONPATH=src python3 -m p90 check-model --model hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M

# Run bare vs distilled A/B eval on a skill and run P90 Certification gate
PYTHONPATH=src python3 -m p90 eval conventional-commit --mode both --split heldout --seeds 3 --save
PYTHONPATH=src python3 -m p90 certify conventional-commit --write-cert

# Regenerate docs/SCOREBOARD.md and site/catalog.json
PYTHONPATH=src python3 -m p90 scoreboard --write
PYTHONPATH=src python3 -m p90 build-site
```

## Portable P90 skill in every harness

`skill/` is the portable P90 meta-skill. Link it as `P90` where each harness looks for skills:

```sh
# Report only; exit 1 if any link is missing or wrong
PYTHONPATH=src python3 scripts/install_p90_skill.py --check

# Create the six links; never deletes or replaces an existing path
PYTHONPATH=src python3 scripts/install_p90_skill.py --apply
```

Targets and manual commands are in [`docs/HARNESSES.md`](docs/HARNESSES.md). Agents entering this
workspace (Claude Code, Codex, Pi, OMP, OpenCode, and T3 Code sessions that spawn those harnesses)
must search P90 before distilling a new skill: `PYTHONPATH=src python3 -m p90 search "<task>"`.
