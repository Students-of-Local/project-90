# AGENTS.md — Project 90

## Mission

Project 90 tests one hypothesis:

> "My hypothesis is that 90% of repetitive tasks can be done by small models like LFM3 1.7B. And I am currently testing that hypothesis. More about this soon."

We identify the 90% of high-frequency repetitive tasks, use smarter teacher models plus [`skill-distill`](https://github.com/sybil-solutions/skill-distill) to distill each task into a self-contained skill, and hold every skill to a **0-failure bar** on toaster-class models (<= 3B parameters, <= 2.5 GB quantized RAM, CPU-viable).

## Non-negotiable rules

1. **Toaster cap is hard.** Target student models must be **<= 3B parameters** (reference model: `LFM3-1.7B` Q4_K_M, ~1.1 GB). Never "solve" a task by quietly bumping to a 7B, 14B, or cloud model.
2. **Zero failures to ship.** A skill is `draft` until it passes **100% of held-out cases across all seeds (0 failures)** under `p90 eval --mode distilled --split heldout`. Even 1 failure blocks promotion to `verified`.
3. **Measure bare vs. distilled.** Every verified skill must ship both the bare student baseline (no skill, no checker loop) and the distilled result on the exact same held-out split, model, and sampling settings.
4. **Never leak held-out cases into the skill.** `evals/dev.jsonl` is for iteration during `skill-distill`. `evals/heldout.jsonl` is blind grading data. Never hardcode held-out answers, lookup tables, or task-specific regexes that only match held-out fixtures.
5. **Scripts beat prose (P vs NP).** Checking an answer is cheaper than finding one. Put mechanical parsing, math reconciliation, schema validation, and formatting rules into `scripts/check.py` with crisp `FIX:` / `NEXT:` diagnostics. Keep `SKILL.md` short (<= 150 lines recommended, hard cap 250 lines).
6. **A check must be able to fail.** Every `scripts/check.py` must have unit tests proving both valid outputs pass and realistic failure modes fail.
7. **Claim only what you ran.** Never edit `docs/SCOREBOARD.md` by hand; regenerate it from `results/<task>/*.json` using `p90 scoreboard`.
8. **Keep `runs/` private.** Raw teacher sessions and local machine paths stay gitignored in `runs/`.

## Commands

```sh
# Validate repo structure, manifests, and all skill checkers (no LLM needed)
python3 -m unittest discover -s tests -t .
PYTHONPATH=src python3 -m p90 verify

# Check local model server
PYTHONPATH=src python3 -m p90 check-model --model hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M

# Run bare vs distilled A/B eval on a skill
PYTHONPATH=src python3 -m p90 eval conventional-commit --mode both --split heldout --seeds 3

# Regenerate docs/SCOREBOARD.md from checked-in results/
PYTHONPATH=src python3 -m p90 scoreboard --write
```
